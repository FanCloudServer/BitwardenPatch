#!/usr/bin/env python3
"""Forced SSH command: accept only a validated static repository, then atomically publish it."""
import hashlib, json, os, pathlib, shutil, sys, tarfile, tempfile
BASE = pathlib.Path("/srv/bitwarden-patch")
SITE_URL = "https://app.12200728.xyz/bitwarden"
FINGERPRINT = "23F77F57E73ABE0C188E2D8169D0F4AD1E542CE2A0A81D7C370D411ECB010404"
LIMIT = 1024 * 1024 * 1024

def validate_archive(archive):
    members = archive.getmembers()
    if len(members) > 10000 or sum(item.size for item in members) > LIMIT:
        raise ValueError("Repository archive exceeds limits")
    for item in members:
        path = pathlib.PurePosixPath(item.name)
        if path.is_absolute() or any(part.startswith(".") for part in path.parts):
            raise ValueError("Unsafe archive path")
        if not path.parts or path.parts[0] not in {
            "index.html", "style.css", "site.js", "browser.js",
            "repository.json", "repo", "browser", "data", "source"
        }:
            raise ValueError("Unexpected repository file")
        if not (item.isfile() or item.isdir()):
            raise ValueError("Links and special files are forbidden")
    return members

def validate_site(stage):
    config = json.loads((stage / "repository.json").read_text())
    if config != {"url": SITE_URL + "/repo?fingerprint=" + FINGERPRINT, "fingerprint": FINGERPRINT}:
        raise ValueError("Wrong repository identity")
    if (not (stage / "index.html").is_file()
            or not (stage / "repo/index-v1.jar").is_file()
            or not (stage / "source").is_dir()):
        raise ValueError("Missing page, signed F-Droid index, or corresponding source")
    versions = json.loads((stage / "data/versions.json").read_text())
    if not versions.get("android"):
        raise ValueError("No Android versions in build manifest")
    for target in ("android", "browser"):
        entries = versions.get(target) or []
        if not entries:
            continue
        for asset in entries[0]["assets"]:
            name = asset["name"]
            if not name.endswith((".apk", ".zip", "-source.tar.gz")):
                continue
            directory = ("repo" if name.endswith(".apk")
                         else "browser" if name.endswith(".zip") else "source")
            path = stage / directory / name
            if not path.is_file() or path.stat().st_size != asset["size"]:
                raise ValueError(f"{target} artifact missing from build manifest")
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != asset["sha256"]:
                label = "Source archive" if name.endswith("-source.tar.gz") else f"{target} artifact"
                raise ValueError(f"{label} checksum mismatch")
    browser_entries = versions.get("browser") or []
    if browser_entries:
        zips = [asset for asset in browser_entries[0]["assets"] if asset["name"].endswith(".zip")]
        if len(zips) != 2:
            raise ValueError("Expected Chrome and Firefox browser packages")

def main():
    import fcntl
    if os.environ.get("SSH_ORIGINAL_COMMAND") != "deploy":
        raise SystemExit("Only the deploy command is allowed")
    with (BASE / "deploy.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with tempfile.TemporaryFile() as payload:
            total = 0
            while chunk := sys.stdin.buffer.read(1024 * 1024):
                total += len(chunk)
                if total > LIMIT:
                    raise ValueError("Upload exceeds limit")
                payload.write(chunk)
            payload.seek(0)
            with tempfile.TemporaryDirectory(prefix="release-", dir=BASE / "releases") as directory:
                stage = pathlib.Path(directory)
                with tarfile.open(fileobj=payload, mode="r:gz") as archive:
                    members = validate_archive(archive)
                    archive.extractall(stage, members=members, filter="data")
                validate_site(stage)
                for path in [stage, *stage.rglob("*")]:
                    path.chmod(0o755 if path.is_dir() else 0o644)
                release = stage.with_name(stage.name.replace("release-", "published-", 1))
                stage.rename(release)
            pending = BASE / "next"
            pending.symlink_to(release)
            pending.replace(BASE / "current")
            old = sorted((BASE / "releases").glob("published-*"), key=lambda p: p.stat().st_mtime, reverse=True)
            for path in old[3:]:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
            print("Published validated F-Droid repository:", release.name)

if __name__ == "__main__":
    main()
