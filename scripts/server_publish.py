"""Publish a rendered site and restore the previous release on failure."""
import pathlib, subprocess, tarfile, tempfile
from server_common import required_environment
from server_site import record_candidate_state, render_site, verify_published


def publish_site(site):
    receiver = pathlib.Path(required_environment("BITWARDEN_RECEIVER"))
    if not receiver.is_file():
        raise SystemExit(f"Deployment receiver not found: {receiver}")
    with tempfile.NamedTemporaryFile(prefix="bitwarden-site-", suffix=".tar.gz") as payload:
        with tarfile.open(fileobj=payload, mode="w:gz") as archive:
            archive.dereference = True
            for name in ("index.html", "style.css", "site.js", "browser.js", "desktop.js", "versions.js",
                         "repository.json", "data", "repo", "browser", "desktop", "source"):
                if (site / name).exists():
                    archive.add(site / name, arcname=name)
        payload.flush()
        payload.seek(0)
        subprocess.run(
            ["runuser", "-u", "bitwarden-deploy", "--", "env",
             "SSH_ORIGINAL_COMMAND=deploy", str(receiver)],
            stdin=payload, check=True,
        )


def restore_site(current, previous):
    pending = current.with_name("rollback")
    pending.unlink(missing_ok=True)
    if previous is not None:
        pending.symlink_to(previous)
        pending.replace(current)
    elif current.is_symlink():
        current.unlink()


def publish_and_verify(site, site_url, state_file, current):
    previous = current.resolve() if current.is_symlink() else None
    try:
        publish_site(site)
        verify_published(site_url, state_file)
    except BaseException:
        restore_site(current, previous)
        raise
