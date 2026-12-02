"""Fill out/ with the release assets of every target, so building one target still renders the whole site.

Names, sizes and SHA-256 come from state.json (recorded by the build that published them). Files are copied
from a local published site when that is available and downloaded from the GitHub release otherwise.
"""
import hashlib, json, os, pathlib, shutil, sys, tempfile, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts')]
import state

SUFFIXES = {
    'android': ('.apk', '-source.tar.gz'),
    'browser': ('-dist-chrome.zip', '-dist-firefox.zip', '-source.tar.gz'),
    'desktop': ('-source.tar.gz', '.exe', '.dmg', '.zip', '.AppImage', '.deb', '.rpm', '.tar.gz'),
}
DIRECTORIES = {'android': 'repo', 'browser': 'browser', 'desktop': 'desktop'}


def directory(target, name):
    return 'source' if name.endswith('-source.tar.gz') else DIRECTORIES[target]


def digest(path):
    with open(path, 'rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def matches(path, asset):
    path = pathlib.Path(path)
    return path.is_file() and path.stat().st_size == asset['size'] and digest(path) == asset['sha256']


def download(url, path):
    with urllib.request.urlopen(url, timeout=600) as response, open(path, 'wb') as stream:
        shutil.copyfileobj(response, stream, 1024 * 1024)


def preserve(state_file, out, local_root=None, targets=None):
    data = json.loads(pathlib.Path(state_file).read_text())
    repository = os.environ.get('GITHUB_REPOSITORY', 'FanCloudServer/BitwardenPatch')
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    changed = False
    for target, entries in data.items():
        if not entries or (targets and target not in targets):
            continue
        if target not in SUFFIXES:
            raise ValueError(f'Unsupported target: {target}')
        entry = entries[0]
        for asset in entry['assets']:
            name = asset['name']
            if pathlib.PurePosixPath(name).name != name or '\\' in name or not name.endswith(SUFFIXES[target]):
                raise ValueError(f'Unexpected {target} asset: {name}')
            destination = out / name
            if matches(destination, asset):
                continue
            if local_root:
                source = pathlib.Path(local_root) / directory(target, name) / name
                if source.is_file() and source.stat().st_size:
                    # The published site is authoritative for what is already being served: copy its bytes and
                    # update the manifest so versions.json describes the files that will be published.
                    shutil.copy2(source, destination)
                    size, checksum = destination.stat().st_size, digest(destination)
                    if (size, checksum) != (asset["size"], asset["sha256"]):
                        print(f'Adopted published {target} {name}', flush=True)
                        asset["size"], asset["sha256"], changed = size, checksum, True
                    continue
            url = f'https://github.com/{repository}/releases/download/{entry["tag"]}/{urllib.parse.quote(name)}'
            with tempfile.TemporaryDirectory(dir=out) as temporary:
                candidate = pathlib.Path(temporary) / name
                download(url, candidate)
                if not matches(candidate, asset):
                    raise ValueError(f'{target} asset does not match its recorded checksum: {name}')
                candidate.replace(destination)
            print(f'Fetched {target} {name}', flush=True)
    if changed:
        pathlib.Path(state_file).write_text(json.dumps(data, indent=2) + "\n")


if __name__ == '__main__':
    preserve(state.filename(), ROOT / 'out', os.environ.get('BITWARDEN_SITE_LOCAL_ROOT') or None,
             sys.argv[1:] or None)
