import io, json
import pathlib
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from brand_browser import DESCRIPTION, FIREFOX_ID, REPO
from server_browser_verify import PREMIUM_FILE, verify_source, verify_zip


class BrowserVerifyTests(unittest.TestCase):
    def package(self, path, firefox=False):
        manifest = {
            "manifest_version": 2 if firefox else 3,
            "version": "2026.9.3",
            "author": "FanCloudServer (unofficial patch)",
            "homepage_url": REPO,
            "short_name": "BWPatch",
        }
        if firefox:
            manifest["browser_specific_settings"] = {"gecko": {"id": FIREFOX_ID}}
        messages = {
            "extName": {"message": "Bitwarden Patched"},
            "extDesc": {"message": DESCRIPTION},
        }
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("_locales/en/messages.json", json.dumps(messages))

    def test_browser_manifests_and_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            chrome, firefox = root / "chrome.zip", root / "firefox.zip"
            self.package(chrome)
            self.package(firefox, True)
            verify_zip(chrome, "browser-v2026.9.3", False)
            verify_zip(firefox, "browser-v2026.9.3", True)

            premium = (
                "hasPremiumPersonally$ map((profile) => true)\n"
                "hasPremiumFromAnySource$ (profile) =>\n  true,\n"
            )
            manifest = {"browser_specific_settings": {"gecko": {"id": FIREFOX_ID}}}
            source = root / "source.tar.gz"
            with tarfile.open(source, "w:gz") as archive:
                data = premium.encode()
                item = tarfile.TarInfo(f"root/{PREMIUM_FILE}")
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
                manifest["author"] = "FanCloudServer (unofficial patch)"
                manifest["homepage_url"] = REPO
                manifest["short_name"] = "BWPatch"
                data = json.dumps(manifest).encode()
                item = tarfile.TarInfo("root/apps/browser/src/manifest.v3.json")
                item.size = len(data)
                archive.addfile(item, io.BytesIO(data))
            verify_source(source)


if __name__ == "__main__":
    unittest.main()
