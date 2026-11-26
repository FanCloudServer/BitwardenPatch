"""Render, sign, and verify the public static site."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, types
import urllib.parse, urllib.request
from server_common import ROOT, digest, load_state, run

SITE_REPOSITORY = "FanCloudServer/BitwardenPatch"


def record_candidate_state(current, candidate, target, tag, patch_hash):
    candidate.parent.mkdir(parents=True, exist_ok=True)
    if current.exists():
        shutil.copy2(current, candidate)
    else:
        candidate.write_text('{"android": [], "browser": [], "desktop": []}\n', encoding="utf-8")
    environment = os.environ.copy()
    environment["BITWARDEN_STATE_FILE"] = str(candidate)
    subprocess.run(
        [sys.executable, str(ROOT / "state.py"), "record", target, tag, patch_hash],
        cwd=ROOT, env=environment, check=True,
    )


def render_site(site, state_file, baseline=None):
    site.mkdir(parents=True, exist_ok=True)
    if baseline and baseline.is_dir():
        shutil.copytree(baseline, site, dirs_exist_ok=True)
    os.environ["BITWARDEN_STATE_FILE"] = str(state_file)
    sys.modules["pages"] = types.SimpleNamespace(REPO=SITE_REPOSITORY)
    sys.modules.pop("sitegen", None)
    import sitegen
    sitegen.fill(str(site))
    required = [site / "index.html", site / "repository.json", site / "data/versions.json",
                site / "repo/index-v1.jar", site / "style.css", site / "site.js", site / "browser.js"]
    if not all(path.is_file() for path in required):
        raise SystemExit("Generated site is incomplete")
    with tempfile.TemporaryDirectory() as directory:
        policy = pathlib.Path(directory) / "java.security"
        policy.write_text(
            "jdk.jar.disabledAlgorithms=MD2, MD5, DSA, RSA keySize < 1024\n",
            encoding="utf-8",
        )
        verified = run([
            "jarsigner", f"-J-Djava.security.properties={policy}",
            "-verify", "-verbose", "-certs", site / "repo/index-v1.jar",
        ], capture=True)
    if "jar verified" not in (verified.stdout + verified.stderr):
        raise SystemExit("F-Droid repository index signature is invalid")
    certificate = run(["keytool", "-printcert", "-jarfile", site / "repo/index-v1.jar"], capture=True)
    expected = (ROOT / "fingerprint.txt").read_text().strip().lower()
    normalized = certificate.stdout.lower().replace(":", "").replace(" ", "")
    if expected not in normalized:
        raise SystemExit("F-Droid repository index signer fingerprint is invalid")


def download_and_hash(url, expected, expected_size):
    request = urllib.request.Request(url, headers={"User-Agent": "bitwarden-patch-build/1"})
    with urllib.request.urlopen(request, timeout=120) as response, tempfile.NamedTemporaryFile() as output:
        if response.status != 200:
            raise SystemExit(f"Published artifact returned HTTP {response.status}: {url}")
        shutil.copyfileobj(response, output, 1024 * 1024)
        output.flush()
        path = pathlib.Path(output.name)
        if path.stat().st_size != expected_size or digest(path) != expected:
            raise SystemExit(f"Published artifact does not match its checksum: {url}")


def verify_published(site_url, state_file):
    state = load_state(state_file)
    base = site_url.rstrip("/")
    request = urllib.request.Request(
        f"{base}/data/versions.json", headers={"User-Agent": "bitwarden-patch-build/1"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        website = json.load(response)
    for target in ("android", "browser"):
        entries = state.get(target, [])
        if not entries:
            continue
        if not website.get(target) or website[target][0]["tag"] != entries[0]["tag"]:
            raise SystemExit(f"Published {target} metadata does not match the new state")
        for asset in entries[0]["assets"]:
            directory = ("repo" if asset["name"].endswith(".apk")
                         else "browser" if asset["name"].endswith(".zip")
                         else "source")
            path = f"{directory}/{urllib.parse.quote(asset['name'])}"
            download_and_hash(f"{base}/{path}", asset["sha256"], asset["size"])
