#!/usr/bin/env python3
"""Build, verify, index, and atomically publish one Android release from ARM Linux."""
import argparse, os, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plan import patch_hash
import nano
from server_common import digest, is_published, load_state, matching_entry, required_environment
from server_publish import publish_and_verify, record_candidate_state, render_site
from server_verify import latest_artifact, verify_artifacts


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("tag", nargs="?", help="Build this upstream tag instead of the latest")
    parser.add_argument("--force", action="store_true", help="Rebuild and republish an existing tag")
    parser.add_argument("--site-only", action="store_true", help="Republish current artifacts without compiling")
    args = parser.parse_args()
    if args.site_only and (args.tag or args.force):
        parser.error("--site-only cannot be combined with a tag or --force")
    return args


def refresh_site(state_file, site_url, current):
    site = ROOT / "work" / "site-current"
    shutil.rmtree(site, ignore_errors=True)
    render_site(site, state_file)
    publish_and_verify(site, site_url, state_file, current)


def main():
    args = parse_args()
    if sys.platform != "linux" or os.uname().machine != "aarch64":
        raise SystemExit("server_build.py must run on the ARM Linux build host")
    state_file = pathlib.Path(required_environment("BITWARDEN_STATE_FILE"))
    published_root = pathlib.Path(required_environment("BITWARDEN_PUBLISHED_ROOT"))
    site_url = required_environment("SITE_URL")
    for name in ("ANDROID_HOME", "BITWARDEN_SDK_MAVEN", "KEYSTORE", "KS_PASS"):
        required_environment(name)
    if args.site_only:
        if not state_file.is_file():
            raise SystemExit(f"No published state to refresh: {state_file}")
        refresh_site(state_file, site_url, published_root)
        print("Refreshed the published site from current verified artifacts", flush=True)
        return
    tag = args.tag or nano.latest("android")
    ph = patch_hash()
    existing = matching_entry(load_state(state_file), tag, ph)
    if existing and not args.force and is_published(existing, published_root):
        print(f"{tag} is already built and published (patches {ph})")
        return

    shutil.rmtree(ROOT / "out", ignore_errors=True)
    (ROOT / "out").mkdir()
    print(f"Building {tag} on ARM with patches {ph}", flush=True)
    nano.build("android", tag)
    apk = latest_artifact("bitwarden-patched-android-*-arm64-v8a.apk")
    source = latest_artifact("bitwarden-patched-android-*-source.tar.gz")
    verify_artifacts(apk, source, tag)

    candidate = ROOT / "work" / f"state-{tag}.json"
    candidate.unlink(missing_ok=True)
    record_candidate_state(state_file, candidate, tag, ph)
    site = ROOT / "work" / f"site-{tag}"
    shutil.rmtree(site, ignore_errors=True)
    render_site(site, candidate)
    publish_and_verify(site, site_url, candidate, published_root)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    candidate.replace(state_file)
    print(f"Published {tag}: APK {digest(apk)}, source {digest(source)}", flush=True)


if __name__ == "__main__":
    main()
