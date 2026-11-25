import pathlib, tempfile, tomllib, unittest
from android_version import set_android_version

class AndroidVersionTests(unittest.TestCase):
    def test_releases_increase_install_version_and_match_tag(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "gradle/libs.versions.toml"
            path.parent.mkdir()
            codes = []
            for tag, name in [("v2026.11.1-bwpm", "2026.11.1"), ("v2026.11.2-bwpm", "2026.11.2"),
                              ("v2026.12.0-bwpm", "2026.12.0"), ("v2027.1.0-bwpm", "2027.1.0")]:
                path.write_text('[versions]\nappVersionCode = "1"\nappVersionName = "placeholder"\n')
                set_android_version(directory, tag)
                versions = tomllib.loads(path.read_text())["versions"]
                self.assertEqual(versions["appVersionName"], name)
                code = int(versions["appVersionCode"]) * 10 + 4
                self.assertLessEqual(code, 2100000000)
                codes.append(code)
            self.assertEqual(codes, sorted(set(codes)))
            self.assertEqual(codes[0], 2026110014)

    def test_unstable_or_invalid_tags_are_rejected(self):
        for tag in ["main", "v2026.11.1-beta-bwpm", "v2026.13.1-bwpm", "v9999.1.0-bwpm"]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                set_android_version("unused", tag)

if __name__ == "__main__":
    unittest.main()
