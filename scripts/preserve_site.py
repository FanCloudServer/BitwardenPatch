"""Preserve verified artifacts for the other target when CI updates the mixed site."""
import hashlib, json, os, pathlib, shutil, sys, tempfile, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import state
from site_http import open_url


def preserve(base_url, output, state_file, target='browser'):
    suffixes = {
        'android': ('-arm64-v8a.apk', '-source.tar.gz'),
        'browser': ('-dist-chrome.zip', '-dist-firefox.zip', '-source.tar.gz'),
    }
    if target not in suffixes:
        raise ValueError('Unsupported preserved target')
    base_url = base_url.rstrip('/')
    with open_url(base_url + '/data/versions.json', timeout=60) as response:
        published = json.load(response)
    if published.get('repo') != 'FanCloudServer/BitwardenPatch':
        raise ValueError('Unexpected published repository')
    entries = published.get(target, [])
    if target == 'android' and not entries:
        raise ValueError('Published Android release is required for the F-Droid site')
    output.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        for asset in entry['assets']:
            name = asset['name']
            if (pathlib.PurePosixPath(name).name != name or '\\' in name
                    or not name.startswith(f'bitwarden-patched-{target}-')
                    or not name.endswith(suffixes[target])):
                raise ValueError(f'Unexpected {target} asset name')
            directory = 'repo' if name.endswith('.apk') else 'browser' if name.endswith('.zip') else 'source'
            url = base_url + '/' + directory + '/' + urllib.parse.quote(name)
            with tempfile.TemporaryDirectory(dir=output) as temporary:
                downloaded = pathlib.Path(temporary) / name
                with open_url(url, timeout=120) as response, downloaded.open('wb') as stream:
                    shutil.copyfileobj(response, stream)
                with downloaded.open('rb') as stream:
                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                if downloaded.stat().st_size != asset['size'] or digest != asset['sha256']:
                    raise ValueError(f'Published {target} asset checksum mismatch')
                downloaded.replace(output / name)
    current = json.loads(state_file.read_text())
    current[target] = entries
    state_file.write_text(json.dumps(current, indent=2) + '\n')
    print(f'Preserved {len(entries)} {target} release(s) from the ARM website')


if __name__ == '__main__':
    preserve(os.environ['SITE_URL'], ROOT / 'out', state.filename(), sys.argv[1] if len(sys.argv) > 1 else 'browser')
