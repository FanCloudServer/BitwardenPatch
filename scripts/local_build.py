"""Build/resume Android locally using project-scoped tools and the owner's stored signing identity."""
import hashlib, json, os, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import android_version, build_targets, nano

os.chdir(ROOT)
tools = ROOT / ".tools"
secrets = pathlib.Path(os.environ["USERPROFILE"]) / ".config/BitwardenPatch"
os.environ.update({
    "JAVA_HOME": str(tools / "jdk"), "ANDROID_HOME": str(tools / "android-sdk"),
    "GRADLE_USER_HOME": str(tools / "gradle-cache"), "NANO_ABI": "arm64-v8a", "NANO_SOURCE": "1",
    "NANO_HEAP": "6g", "NANO_WORKERS": "6",
    "KEYSTORE": str(secrets / "signing.jks"), "KS_PASS": (secrets / "password.txt").read_text(),
    "HTTP_PROXY": "http://127.0.0.1:7890", "HTTPS_PROXY": "http://127.0.0.1:7890",
    "GRADLE_OPTS": "-Dhttp.proxyHost=127.0.0.1 -Dhttp.proxyPort=7890 -Dhttps.proxyHost=127.0.0.1 -Dhttps.proxyPort=7890",
    "GCM_INTERACTIVE": "Never", "GIT_TERMINAL_PROMPT": "0",
})
os.environ["PATH"] = str(tools / "jdk/bin") + os.pathsep + os.environ["PATH"]
if (tools / "sdk-maven").exists():
    os.environ["BITWARDEN_SDK_MAVEN"] = str(tools / "sdk-maven")
    os.environ.setdefault("GITHUB_TOKEN", "local-sdk-cache")
if not os.environ.get("GITHUB_TOKEN"):
    response = subprocess.check_output(["git", "credential", "fill"], input=b"protocol=https\nhost=github.com\n\n")
    credential = dict(line.split("=", 1) for line in response.decode().splitlines() if "=" in line)
    os.environ["GITHUB_TOKEN"] = credential["password"]
tag = sys.argv[1] if len(sys.argv) > 1 else nano.latest("android")
src = ROOT / "work/android"
marker = src / ".bitwardenpatch-prepared"
if not src.exists():
    subprocess.run(["git", "-c", "core.longpaths=true", "clone", "--depth", "1", "--branch", tag,
                    "https://github.com/bitwarden/android.git", str(src)], check=True)
if marker.exists():
    if marker.read_text().strip() != tag:
        raise SystemExit("Prepared checkout is for another version; use a fresh generated checkout")
    print("Resuming prepared Android checkout:", tag, flush=True)
else:
    commits = subprocess.check_output(["git", "rev-parse", "HEAD", f"{tag}^{{commit}}"], cwd=src).decode().splitlines()
    if len(commits) != 2 or commits[0] != commits[1]:
        raise SystemExit("Source tag does not match requested version")
    android_version.set_android_version(str(src), tag)
    build_targets.brand.android(str(src), build_targets.sub)
    build_targets.sub(str(src), "isPremium = profile.hasPremiumPersonally",
        r"isPremium = profile\.hasPremiumPersonally == true \|\|\s*profile\.hasPremiumFromOrganization == true,", "isPremium = true,")
    marker.write_text(tag)
artifacts = build_targets.compile_android(str(src))
nano.collect("android", tag, str(src), artifacts)
print("Local signed APK and corresponding source are in", ROOT / "out", flush=True)
