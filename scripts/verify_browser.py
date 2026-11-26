"""Verify the three browser build outputs before CI uploads or publishes them."""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
from server_browser_verify import verify_browser


def one(suffix):
    paths = list((ROOT / 'out').glob('bitwarden-patched-browser-*' + suffix))
    if len(paths) != 1:
        raise SystemExit(f'Expected one browser {suffix} artifact, found {len(paths)}')
    return paths[0]


if __name__ == '__main__':
    verify_browser(one('-dist-chrome.zip'), one('-dist-firefox.zip'), one('-source.tar.gz'), sys.argv[1])
    print('Verified Chromium / Firefox manifests, ZIP integrity, patched source, and SHA256SUMS')
