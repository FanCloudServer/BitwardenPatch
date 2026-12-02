import hashlib, importlib.util, json, pathlib, subprocess, sys, tarfile, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('preserve', ROOT / 'scripts/preserve_site.py')
preserve = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preserve)
spec = importlib.util.spec_from_file_location('receiver', ROOT / 'deploy/receive.py')
receiver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(receiver)

INSTALLER = 'bitwarden-patched-desktop-v1-windows-x64-Setup-1.exe'
SOURCE = 'bitwarden-patched-desktop-v1-source.tar.gz'


def asset(name, content):
    return {'name': name, 'size': len(content), 'sha256': hashlib.sha256(content).hexdigest()}


class CiPublishTests(unittest.TestCase):
    def state(self, root, files, target='desktop'):
        path = root / 'state.json'
        path.write_text(json.dumps({target: [{'tag': f'{target}-v1', 'assets': [
            asset(name, content) for name, content in files.items()]}]}))
        return path

    def test_missing_installer_is_downloaded_and_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            state = self.state(root, {INSTALLER: b'exe'})
            with patch.object(preserve, 'download',
                              side_effect=lambda url, path: pathlib.Path(path).write_bytes(b'exe')) as fetch:
                preserve.preserve(state, root / 'out')
            self.assertEqual(fetch.call_args.args[0],
                             f'https://github.com/FanCloudServer/BitwardenPatch/releases/download/desktop-v1/{INSTALLER}')
            self.assertEqual((root / 'out' / INSTALLER).read_bytes(), b'exe')

    def test_checksum_mismatch_leaves_nothing_behind(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            state = self.state(root, {INSTALLER: b'exe'})
            with patch.object(preserve, 'download',
                              side_effect=lambda url, path: pathlib.Path(path).write_bytes(b'bad')):
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    preserve.preserve(state, root / 'out')
            self.assertFalse((root / 'out' / INSTALLER).exists())

    def test_local_published_copy_is_preferred_over_the_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            state = self.state(root, {SOURCE: b'stale'})
            (root / 'current/source').mkdir(parents=True)
            (root / 'current/source' / SOURCE).write_bytes(b'source')
            with patch.object(preserve, 'download', side_effect=AssertionError('network used')):
                preserve.preserve(state, root / 'out', root / 'current')
            self.assertEqual((root / 'out' / SOURCE).read_bytes(), b'source')
            manifest = json.loads(state.read_text())['desktop'][0]['assets'][0]
            self.assertEqual(manifest['size'], len(b'source'))
            self.assertEqual(manifest['sha256'], hashlib.sha256(b'source').hexdigest())

    def test_assets_already_in_out_are_not_fetched_again(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / 'out').mkdir()
            (root / 'out' / INSTALLER).write_bytes(b'exe')
            state = self.state(root, {INSTALLER: b'exe'})
            with patch.object(preserve, 'download', side_effect=AssertionError('network used')):
                preserve.preserve(state, root / 'out')
            self.assertEqual((root / 'out' / INSTALLER).read_bytes(), b'exe')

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


if __name__ == '__main__':
    unittest.main()
