"""Shared helpers for the ARM build service."""
import hashlib, json, os, pathlib, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]


def required_environment(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Missing required environment variable: {name}")
    return value


def digest(path):
    with pathlib.Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(command, *, cwd=ROOT, capture=False):
    return subprocess.run(
        [str(part) for part in command],
        cwd=cwd,
        check=True,
        text=True,
        capture_output=capture,
    )


def load_state(path):
    if not path.exists():
        return {"android": [], "browser": [], "desktop": []}
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def matching_entry(state, target, tag, patch_hash):
    return next(
        (
            entry
            for entry in state.get(target, [])
            if entry.get("tag") == tag and entry.get("patches") == patch_hash
        ),
        None,
    )


def asset_directory(name):
    if name.startswith("bitwarden-patched-desktop-") and not name.endswith("-source.tar.gz"):
        return "desktop"
    if name.endswith(".apk"):
        return "repo"
    if name.endswith(".zip"):
        return "browser"
    if name.endswith("-source.tar.gz"):
        return "source"
    raise SystemExit(f"Unsupported published asset: {name}")


def is_published(entry, published_root):
    if not entry or not published_root.is_dir():
        return False
    for asset in entry.get("assets", []):
        name = asset["name"]
        directory = asset_directory(name)
        path = published_root / directory / name
        if not path.is_file() or path.stat().st_size != asset["size"] or digest(path) != asset["sha256"]:
            return False
    return True
