import hashlib, json, pathlib, tempfile, unittest, zipfile
from sdk_cache import ensure, validate

class SdkCacheTests(unittest.TestCase):
    def prepare(self, directory):
        version = "4.0.0-test"
        root = pathlib.Path(directory) / "com/bitwarden/sdk-android" / version
        root.mkdir(parents=True)
        stem = root / f"sdk-android-{version}"
        pathlib.Path(str(stem) + ".pom").write_text("<project/>")
        aar = pathlib.Path(str(stem) + ".aar")
        with zipfile.ZipFile(aar, "w") as archive:
            archive.writestr("classes.jar", b"test-fixture")
        digest = hashlib.sha256(aar.read_bytes()).hexdigest()
        module = {"component": {"group": "com.bitwarden", "module": "sdk-android", "version": version},
                  "variants": [{"files": [{"name": aar.name, "sha256": digest}]}]}
        pathlib.Path(str(stem) + ".module").write_text(json.dumps(module))
        return root, version, aar, digest

    def test_valid_official_cache_needs_no_credential(self):
        with tempfile.TemporaryDirectory() as directory:
            root, version, aar, digest = self.prepare(directory)
            self.assertEqual(validate(root, version), digest)
            self.assertEqual(ensure(version, directory), root)
            aar.write_bytes(aar.read_bytes() + b"tampered")
            with self.assertRaisesRegex(ValueError, "checksum"):
                validate(root, version)

    def test_redirect_html_cannot_be_used_as_dependency(self):
        with tempfile.TemporaryDirectory() as directory:
            root, version, _, _ = self.prepare(directory)
            (root / f"sdk-android-{version}.pom").write_text('<a href="temporary-download">Found</a>.')
            with self.assertRaisesRegex(RuntimeError, "SDK-cache"):
                ensure(version, directory)

if __name__ == "__main__":
    unittest.main()
