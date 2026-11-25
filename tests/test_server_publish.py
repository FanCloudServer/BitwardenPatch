import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from server_publish import restore_site


class ServerPublishTests(unittest.TestCase):
    def test_restore_site_rolls_back_or_removes_new_link(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            old = root / "old"
            new = root / "new"
            old.mkdir()
            new.mkdir()
            current = root / "current"
            current.symlink_to(new, target_is_directory=True)

            restore_site(current, old)
            self.assertEqual(current.resolve(), old)

            current.unlink()
            current.symlink_to(new, target_is_directory=True)
            restore_site(current, None)
            self.assertFalse(current.is_symlink())


if __name__ == "__main__":
    unittest.main()
