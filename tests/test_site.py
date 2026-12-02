import importlib
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.modules['pages'] = types.SimpleNamespace(REPO='mkalmousli/BitwardenPatched')
sitegen = importlib.import_module('sitegen')


class IDs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []

    def handle_starttag(self, tag, attrs):
        self.ids.extend(value for key, value in attrs if key == 'id')


class SiteTests(unittest.TestCase):
    def test_ids_are_unique(self):
        parser = IDs()
        parser.feed((ROOT / 'docs/index.html').read_text())
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertIn('downloads', parser.ids)
        self.assertIn('fingerprint', parser.ids)
        self.assertIn('browser', parser.ids)
        self.assertIn('desktop', parser.ids)
        self.assertIn('desktop-panel', parser.ids)
        self.assertIn('versions', parser.ids)

    def test_release_downloads_and_binary_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            old = Path(directory) / 'firefox/bitwarden-patched.xpi'
            old.parent.mkdir()
            old.write_bytes(b'old binary')
            sitegen.fill(directory)
            self.assertFalse(old.exists())
            self.assertEqual((Path(directory) / 'style.css').read_text(),
                             (ROOT / 'docs/style.css').read_text())
            self.assertEqual((Path(directory) / 'site.js').read_text(),
                             (ROOT / 'docs/site.js').read_text())
            self.assertEqual((Path(directory) / 'browser.js').read_text(),
                             (ROOT / 'docs/browser.js').read_text())
            self.assertEqual((Path(directory) / 'desktop.js').read_text(),
                             (ROOT / 'docs/desktop.js').read_text())
            self.assertEqual((Path(directory) / 'versions.js').read_text(),
                             (ROOT / 'docs/versions.js').read_text())
            data = json.loads((Path(directory) / 'data/versions.json').read_text())
            for target, entries in sitegen.STATE.items():
                self.assertEqual(len(data[target]), min(len(entries), sitegen.KEEP))
                for entry in data[target]:
                    for asset in entry['assets']:
                        self.assertIsNone(asset['pages'])
                        self.assertIn('/releases/download/', asset['release_url'])

    def test_desktop_installers_and_their_source_are_published(self):
        installer = 'bitwarden-patched-desktop-v1-windows-x64-Setup-1.exe'
        source = 'bitwarden-patched-desktop-v1-source.tar.gz'
        with tempfile.TemporaryDirectory() as directory:
            root, here = Path(directory), sitegen.HERE
            (root / 'docs').symlink_to(ROOT / 'docs'); (root / 'fingerprint.txt').symlink_to(ROOT / 'fingerprint.txt')
            (root / 'out').mkdir()
            (root / 'out' / installer).write_bytes(b'exe')
            (root / 'out' / source).write_bytes(b'source')
            (root / 'site').mkdir()
            sitegen.__dict__['HERE'] = str(root)
            try: sitegen.fill(str(root / 'site'))
            finally: sitegen.__dict__['HERE'] = here
            self.assertEqual((root / 'site/desktop' / installer).read_bytes(), b'exe')
            self.assertFalse((root / 'site/desktop' / source).exists())
            self.assertEqual((root / 'site/source' / source).read_bytes(), b'source')

    def test_source_files_at_most_100_lines(self):
        extensions = {'.py', '.js', '.cjs', '.css', '.html', '.sh', '.yml', '.yaml'}
        import subprocess
        result = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard'],
                                cwd=ROOT, capture_output=True, text=True)
        if result.returncode == 0:
            paths = result.stdout.splitlines()
        else:
            excluded = {'.git', '.tools', 'out', 'work', '__pycache__'}
            paths = [
                str(path.relative_to(ROOT))
                for path in ROOT.rglob('*')
                if path.is_file() and not excluded.intersection(path.relative_to(ROOT).parts)
            ]
        for path in set(paths):
            file = ROOT / path
            if file.suffix in extensions and file.is_file():
                self.assertLessEqual(len(file.read_text().splitlines()), 100, path)


if __name__ == '__main__':
    unittest.main()
