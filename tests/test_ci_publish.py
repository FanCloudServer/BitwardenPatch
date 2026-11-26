import hashlib, importlib.util, io, json, pathlib, subprocess, sys, tarfile, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preserve_browser', ROOT / 'scripts/preserve_site.py')
preserve_browser = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preserve_browser)
spec = importlib.util.spec_from_file_location('receiver', ROOT / 'deploy/receive.py')
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)


class CiPublishTests(unittest.TestCase):
    def test_browser_refresh_retains_android_and_verifies_browser_bytes(self):
        name = 'bitwarden-patched-browser-v1-dist-chrome.zip'
        asset = {'name': name, 'size': 3, 'sha256': hashlib.sha256(b'zip').hexdigest()}
        published = {'repo': 'FanCloudServer/BitwardenPatch', 'browser': [{'tag': 'browser-v1', 'assets': [asset]}]}
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            state_file = root / 'state.json'
            initial = {'android': [{'tag': 'android-v2'}], 'browser': []}
            state_file.write_text(json.dumps(initial))
            responses = [io.BytesIO(json.dumps(published).encode()), io.BytesIO(b'bad')]
            with patch.object(preserve_browser.urllib.request, 'urlopen', side_effect=responses):
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    preserve_browser.preserve('https://example.com/bitwarden', root / 'out', state_file)
            self.assertEqual(json.loads(state_file.read_text()), initial)
            self.assertFalse((root / 'out' / name).exists())
            responses = [io.BytesIO(json.dumps(published).encode()), io.BytesIO(b'zip')]
            with patch.object(preserve_browser.urllib.request, 'urlopen', side_effect=responses) as fetch:
                preserve_browser.preserve('https://example.com/bitwarden/', root / 'out', state_file)
            self.assertEqual(fetch.call_args.args[0], 'https://example.com/bitwarden/browser/' + name)
            result = json.loads(state_file.read_text())
            self.assertEqual(result['android'], initial['android'])
            self.assertEqual(result['browser'], published['browser'])
            self.assertEqual((root / 'out' / name).read_bytes(), b'zip')

    @unittest.skipUnless(sys.platform == 'linux', 'GNU tar and filesystem links required')
    def test_deployment_tar_materializes_fdroid_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            repo = root / 'repo'
            repo.mkdir()
            (repo / 'index-v1.jar').write_bytes(b'signed')
            (repo / 'index.jar').hardlink_to(repo / 'index-v1.jar')
            (repo / 'latest.jar').symlink_to('index-v1.jar')
            archive = root / 'site.tar.gz'
            subprocess.run(['tar', '--dereference', '--hard-dereference', '-C', str(root),
                            '-czf', str(archive), 'repo'], check=True)
            with tarfile.open(archive) as payload:
                members = receiver.validate_archive(payload)
                self.assertTrue(all(item.isfile() or item.isdir() for item in members))
                self.assertEqual(payload.extractfile('repo/index.jar').read(), b'signed')
                self.assertEqual(payload.extractfile('repo/latest.jar').read(), b'signed')

    def test_browser_publish_preserves_verified_android(self):
        name = 'bitwarden-patched-android-v1-arm64-v8a.apk'
        asset = {'name': name, 'size': 3, 'sha256': hashlib.sha256(b'apk').hexdigest()}
        published = {'repo': 'FanCloudServer/BitwardenPatch', 'android': [{'tag': 'v1', 'assets': [asset]}]}
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            state_file = root / 'state.json'
            browser = [{'tag': 'browser-v2'}]
            state_file.write_text(json.dumps({'android': [], 'browser': browser}))
            responses = [io.BytesIO(json.dumps(published).encode()), io.BytesIO(b'apk')]
            with patch.object(preserve_browser.urllib.request, 'urlopen', side_effect=responses) as fetch:
                preserve_browser.preserve('https://example.com/bitwarden', root / 'out', state_file, 'android')
            self.assertEqual(fetch.call_args.args[0], 'https://example.com/bitwarden/repo/' + name)
            result = json.loads(state_file.read_text())
            self.assertEqual(result['browser'], browser)
            self.assertEqual(result['android'], published['android'])
            self.assertEqual((root / 'out' / name).read_bytes(), b'apk')


if __name__ == '__main__':
    unittest.main()
