#!/usr/bin/env python3
"""Build, verify, and atomically publish Android and browser releases on ARM."""
import argparse, os, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plan import patch_hash
import nano
from server_browser_verify import verify_browser
from server_common import is_published, load_state, matching_entry, required_environment
from preserve_site import preserve
from server_publish import publish_and_verify
from server_site import record_candidate_state, render_site
from server_verify import latest_artifact, verify_artifacts


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=("all", "android", "browser"), default="all")
    parser.add_argument("--tag", help="Override the selected target's upstream tag")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--site-only", action="store_true")
    args = parser.parse_args()
    if args.tag and args.target == "all":
        parser.error("--tag requires --target android or browser")
    if args.site_only and (args.tag or args.force):
        parser.error("--site-only cannot be combined with a tag or --force")
    return args


def refresh_site(state_file, site_url, current):
    site = ROOT / "work" / "site-current"
    preserve(state_file, ROOT / "out", current)
    shutil.rmtree(site, ignore_errors=True)
    render_site(site, state_file, current)
    publish_and_verify(site, site_url, state_file, current)


def build_target(target, tag, state_file, published_root, site_url, ph, force):
    existing = matching_entry(load_state(state_file), target, tag, ph)
    if existing and not force and is_published(existing, published_root):
        print(f"{tag} is already built and published (patches {ph})")
        return
    shutil.rmtree(ROOT / "out", ignore_errors=True)
    (ROOT / "out").mkdir()
    print(f"Building {target} {tag} on ARM with patches {ph}", flush=True)
    nano.build(target, tag)
    if target == "android":
        apk = latest_artifact("bitwarden-patched-android-*-arm64-v8a.apk")
        source = latest_artifact("bitwarden-patched-android-*-source.tar.gz")
        verify_artifacts(apk, source, tag)
    else:
        chrome = latest_artifact("bitwarden-patched-browser-*-dist-chrome.zip")
        firefox = latest_artifact("bitwarden-patched-browser-*-dist-firefox.zip")
        source = latest_artifact("bitwarden-patched-browser-*-source.tar.gz")
        verify_browser(chrome, firefox, source, tag)
    candidate = ROOT / "work" / f"state-{target}-{tag}.json"
    candidate.unlink(missing_ok=True)
    record_candidate_state(state_file, candidate, target, tag, ph)
    preserve(candidate, ROOT / "out", published_root)
    site = ROOT / "work" / f"site-{target}-{tag}"
    shutil.rmtree(site, ignore_errors=True)
    render_site(site, candidate, published_root)
    publish_and_verify(site, site_url, candidate, published_root)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    candidate.replace(state_file)
    print(f"Published {target} {tag}", flush=True)


def main():
    args = parse_args()
    if sys.platform != "linux" or os.uname().machine != "aarch64":
        raise SystemExit("server_build.py must run on the ARM Linux build host")
    state_file = pathlib.Path(required_environment("BITWARDEN_STATE_FILE"))
    published_root = pathlib.Path(required_environment("BITWARDEN_PUBLISHED_ROOT"))
    site_url = required_environment("SITE_URL")
    for name in ("KEYSTORE", "KS_PASS"):
        required_environment(name)
    if args.site_only:
        if not state_file.is_file():
            raise SystemExit(f"No published state to refresh: {state_file}")
        refresh_site(state_file, site_url, published_root)
        print("Refreshed the published site from current verified artifacts")
        return
    targets = ("android", "browser") if args.target == "all" else (args.target,)
    for target in targets:
        tag = args.tag or nano.latest(target)
        build_target(target, tag, state_file, published_root, site_url, patch_hash(), args.force)


if __name__ == "__main__":
    main()
