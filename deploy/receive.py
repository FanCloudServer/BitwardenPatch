#!/usr/bin/env python3
"""Forced SSH command: accept only a validated static repository, then atomically publish it."""
import hashlib, json, os, pathlib, shutil, sys, tarfile, tempfile
BASE = pathlib.Path("/srv/bitwarden-patch")
SITE_URL = "https://app.12200728.xyz/bitwarden"
FINGERPRINT = "23F77F57E73ABE0C188E2D8169D0F4AD1E542CE2A0A81D7C370D411ECB010404"
LIMIT = 4 * 1024 * 1024 * 1024
NAMES = ("index.html", "style.css", "site.js", "browser.js", "desktop.js", "versions.js",
         "repository.json", "repo", "browser", "desktop", "data", "source")
TARGETS = ("android", "browser", "desktop")


def directory(target, name):
    """Where a target's media lives inside the published site."""
    if name.endswith("-source.tar.gz"):
        return "source"
    return {"android": "repo", "browser": "browser", "desktop": "desktop"}[target]


def validate_archive(archive):
    members = archive.getmembers()
    if len(members) > 50000 or sum(item.size for item in members) > LIMIT:
        raise ValueError("Repository archive exceeds limits")
    for item in members:
        path = pathlib.PurePosixPath(item.name)
        if path.is_absolute() or any(part.startswith(".") for part in path.parts):
            raise ValueError("Unsafe archive path")
        if not path.parts or path.parts[0] not in NAMES:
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
    for target in TARGETS:
        entries = versions.get(target) or []
        if not entries:
            continue
        for asset in entries[0]["assets"]:
            path = stage / directory(target, asset["name"]) / asset["name"]
            label = "Source archive" if asset["name"].endswith("-source.tar.gz") else f"{target} artifact"
            if not path.is_file() or path.stat().st_size != asset["size"]:
                raise ValueError(f"{label} missing from build manifest")
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
                    raise ValueError(f"{label} checksum mismatch")
    browser_entries = versions.get("browser") or []
    if browser_entries and len([a for a in browser_entries[0]["assets"] if a["name"].endswith(".zip")]) != 2:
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
            with tempfile.TemporaryDirectory(prefix="release-", dir=BASE / "releases") as folder:
                stage = pathlib.Path(folder)
                with tarfile.open(fileobj=payload, mode="r:gz") as archive:
                    members = validate_archive(archive)
                    archive.extractall(stage, members=members, filter="data")
                validate_site(stage)
                for path in [stage, *stage.rglob("*")]:
                    path.chmod(0o755 if path.is_dir() else 0o644)
                release = stage.with_name(stage.name.replace("release-", "published-", 1))
                stage.rename(release)
            (BASE / "next").symlink_to(release)
            (BASE / "next").replace(BASE / "current")
            old = sorted((BASE / "releases").glob("published-*"), key=lambda p: p.stat().st_mtime, reverse=True)
            for path in old[3:]:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
            files = [path for path in release.rglob("*") if path.is_file()]
            print(json.dumps({"release": release.name, "assets": len(files),
                "bytes": sum(path.stat().st_size for path in files),
                "versions_sha256": hashlib.sha256((release / "data/versions.json").read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
