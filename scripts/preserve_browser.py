"""Carry ARM's verified browser releases into an Android-only CI site refresh."""
import hashlib, json, os, pathlib, shutil, sys, tempfile, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import state


def preserve(base_url, output, state_file):
    base_url = base_url.rstrip('/')
    with urllib.request.urlopen(base_url + '/data/versions.json', timeout=60) as response:
        published = json.load(response)
    if published.get('repo') != 'FanCloudServer/BitwardenPatch':
        raise ValueError('Unexpected published repository')
    entries = published.get('browser', [])
    output.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        for asset in entry['assets']:
            name = asset['name']
            if (pathlib.PurePosixPath(name).name != name or '\\' in name
                    or not name.startswith('bitwarden-patched-browser-')
                    or not name.endswith(('-dist-chrome.zip', '-dist-firefox.zip', '-source.tar.gz'))):
                raise ValueError('Unexpected browser asset name')
            directory = 'browser' if name.endswith('.zip') else 'source'
            url = base_url + '/' + directory + '/' + urllib.parse.quote(name)
            with tempfile.TemporaryDirectory(dir=output) as temporary:
                downloaded = pathlib.Path(temporary) / name
                with urllib.request.urlopen(url, timeout=120) as response, downloaded.open('wb') as stream:
                    shutil.copyfileobj(response, stream)
                with downloaded.open('rb') as stream:
                    digest = hashlib.file_digest(stream, 'sha256').hexdigest()
                if downloaded.stat().st_size != asset['size'] or digest != asset['sha256']:
                    raise ValueError('Published browser asset checksum mismatch')
                downloaded.replace(output / name)
    current = json.loads(state_file.read_text())
    current['browser'] = entries
    state_file.write_text(json.dumps(current, indent=2) + '\n')
    print(f'Preserved {len(entries)} browser release(s) from the ARM website')


if __name__ == '__main__':
    preserve(os.environ['SITE_URL'], ROOT / 'out', state.filename())
