import hashlib, importlib.util, io, json, pathlib, shutil, tarfile, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("receiver", ROOT / "deploy/receive.py")
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)

class DeploymentTests(unittest.TestCase):
    def archive(self, name, kind=tarfile.REGTYPE, size=0):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w") as archive:
            item = tarfile.TarInfo(name)
            item.type, item.size, item.linkname = kind, size, "/etc/passwd"
            archive.addfile(item, io.BytesIO(b"x" * size) if size else None)
        stream.seek(0)
        return tarfile.open(fileobj=stream)

    def test_archive_rejects_escape_links_hidden_and_unexpected_files(self):
        for name, kind in [("../outside", tarfile.REGTYPE), ("/etc/passwd", tarfile.REGTYPE),
                           ("repo/link", tarfile.SYMTYPE), ("repo/link", tarfile.LNKTYPE),
                           ("repo/.hidden", tarfile.REGTYPE), ("config.yml", tarfile.REGTYPE)]:
            with self.subTest(name=name, kind=kind), self.archive(name, kind) as archive:
                with self.assertRaises(ValueError):
                    receiver.validate_archive(archive)
        with self.archive("repo/app.apk") as archive:
            self.assertEqual(len(receiver.validate_archive(archive)), 1)
        for name in ("style.css", "site.js", "browser.js", "desktop.js", "versions.js", "desktop/app.exe"):
            with self.subTest(allowed=name), self.archive(name) as archive:
                self.assertEqual(len(receiver.validate_archive(archive)), 1)

    def prepare(self, directory):
        stage = pathlib.Path(directory)
        (stage / "repo").mkdir()
        (stage / "data").mkdir()
        (stage / "source").mkdir()
        (stage / "desktop").mkdir()
        (stage / "index.html").write_text("page")
        (stage / "repo/index-v1.jar").write_bytes(b"signed-index-fixture")
        (stage / "source/test-source.tar.gz").write_bytes(b"source")
        (stage / "repository.json").write_text(json.dumps({
            "url": receiver.SITE_URL + "/repo?fingerprint=" + receiver.FINGERPRINT,
            "fingerprint": receiver.FINGERPRINT,
        }))
        (stage / "repo/test.apk").write_bytes(b"apk")
        (stage / "desktop/test-setup.exe").write_bytes(b"exe")
        (stage / "data/versions.json").write_text(json.dumps({
            "generated": "2026-11-26T00:00:00Z",
            "repo": "FanCloudServer/BitwardenPatch",
            "android": [{"assets": [{
                "name": "test.apk", "size": 3, "sha256": hashlib.sha256(b"apk").hexdigest()
            }, {
                "name": "test-source.tar.gz", "size": 6,
                "sha256": hashlib.sha256(b"source").hexdigest(),
            }]}],
            "browser": [],
            "desktop": [{"assets": [{
                "name": "test-setup.exe", "size": 3, "sha256": hashlib.sha256(b"exe").hexdigest()
            }]}],
        }))
        return stage

    def test_manifest_integrity_and_repository_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = self.prepare(directory)
            receiver.validate_site(stage)
            (stage / "repo/test.apk").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "checksum"):
                receiver.validate_site(stage)
            (stage / "repo/test.apk").write_bytes(b"apk")
            (stage / "repository.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "identity"):
                receiver.validate_site(stage)

    def test_desktop_installer_is_required_and_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = self.prepare(directory)
            receiver.validate_site(stage)
            (stage / "desktop/test-setup.exe").write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "desktop artifact checksum"):
                receiver.validate_site(stage)
            (stage / "desktop/test-setup.exe").unlink()
            with self.assertRaisesRegex(ValueError, "desktop artifact missing"):
                receiver.validate_site(stage)

    def test_corresponding_source_matches_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = self.prepare(directory)
            source = stage / "source/test-source.tar.gz"
            receiver.validate_site(stage)
            source.write_bytes(b"tamper")
            with self.assertRaisesRegex(ValueError, "Source archive checksum"):
                receiver.validate_site(stage)
            shutil.rmtree(stage / "source")
            with self.assertRaisesRegex(ValueError, "corresponding source"):
                receiver.validate_site(stage)

if __name__ == "__main__":
    unittest.main()
