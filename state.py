#!/usr/bin/env python3
"""state.json: what has been built, newest first, last KEEP versions per target.
  state.py record <target> <tag> <patch-hash>   add the files in out/ as a new entry"""
import datetime, glob, hashlib, json, os, pathlib, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = None  # Compatibility override used by targeted tests.
KEEP = 7


def filename():
    if FILE is not None:
        return pathlib.Path(FILE)
    return pathlib.Path(os.environ.get("BITWARDEN_STATE_FILE", f"{HERE}/state.json")).expanduser()


def load():
    path = filename()
    if not path.exists():
        return {"android": [], "browser": [], "desktop": []}
    with path.open() as stream:
        return json.load(stream)


def record(target, tag, ph):
    state = load()
    state.setdefault(target, [])
    assets = [{"name": os.path.basename(f), "size": os.path.getsize(f), "sha256": hashlib.sha256(open(f, "rb").read()).hexdigest()}
              for f in sorted(glob.glob(f"{HERE}/out/*")) if not f.endswith("SHA256SUMS")]
    entry = {"tag": tag, "built": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "patches": ph, "assets": assets}
    state[target] = [entry] + [e for e in state[target] if e["tag"] != tag]
    state[target].sort(key=lambda e: e["built"], reverse=True)
    state[target] = state[target][:KEEP]
    path = filename()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as stream:
        json.dump(state, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    record(*args) if cmd == "record" else sys.exit("usage: state.py record <target> <tag> <patch-hash>")
