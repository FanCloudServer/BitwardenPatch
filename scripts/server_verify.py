"""Verify signed APK, ABI, identity, and corresponding source."""
import glob, pathlib, re, tarfile, zipfile
from server_common import ROOT, digest, required_environment, run

APP_ID = "com.fan.bitwarden.patched"
ABI = "arm64-v8a"


def build_tool(name):
    candidates = sorted((pathlib.Path(required_environment("ANDROID_HOME")) / "build-tools").glob(f"*/{name}"))
    if not candidates:
        raise SystemExit(f"Android build-tool not found: {name}")
    return candidates[-1]


def expected_version_code(tag):
    match = re.fullmatch(r"v(\d{4})\.(\d{1,2})\.(\d{1,3})-bwpm", tag)
    if not match:
        raise SystemExit(f"Unsupported Android tag: {tag}")
    year, month, patch = map(int, match.groups())
    return year * 100000 + month * 1000 + patch


def latest_artifact(pattern):
    matches = sorted(glob.glob(str(ROOT / "out" / pattern)))
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one artifact matching {pattern}, found {len(matches)}")
    return pathlib.Path(matches[0])


def verify_apk(apk, tag):
    output = run([build_tool("aapt2"), "dump", "badging", apk], capture=True).stdout
    version = tag.removeprefix("v").removesuffix("-bwpm")
    package = re.search(
        rf"package: name='{re.escape(APP_ID)}' versionCode='{expected_version_code(tag) * 10 + 4}' "
        rf"versionName='{re.escape(version)}'",
        output,
    )
    if not package or f"native-code: '{ABI}'" not in output:
        raise SystemExit("APK identity or ABI does not match the release")
    with zipfile.ZipFile(apk) as archive:
        if archive.testzip() is not None:
            raise SystemExit("APK ZIP integrity check failed")
        abis = {entry.split("/")[1] for entry in archive.namelist() if entry.startswith("lib/")}
        if abis != {ABI}:
            raise SystemExit(f"Unexpected APK native ABIs: {sorted(abis)}")
    signature = run(
        [build_tool("apksigner"), "verify", "--verbose", "--print-certs", apk],
        capture=True,
    ).stdout
    fingerprint = (ROOT / "fingerprint.txt").read_text().strip().lower()
    if "Verifies" not in signature or fingerprint not in signature.lower():
        raise SystemExit("APK signature did not match fingerprint.txt")


def verify_source(source):
    premium = "app/src/main/kotlin/com/x8bit/bitwarden/data/auth/repository/util/"
    premium += "UserStateJsonExtensions.kt"
    forbidden = re.compile(r"(^|/)(?:\.tools|\.git|user\.properties)(?:/|$)|\.(?:jks|keystore|p12)$")
    upstream_debug_keystores = {
        ("keystores", "debug-bwa.keystore"),
        ("keystores", "debug.keystore"),
    }
    found = False
    application_id_found = False
    with tarfile.open(source, "r:gz") as archive:
        for member in archive:
            path = pathlib.PurePosixPath(member.name)
            if tuple(path.parts[-2:]) not in upstream_debug_keystores and forbidden.search(member.name):
                raise SystemExit(f"Source archive contains a forbidden path: {member.name}")
            if member.name.endswith("/app/build.gradle.kts"):
                text = archive.extractfile(member).read().decode("utf-8")
                application_id_found = f'applicationId = "{APP_ID}"' in text
            if member.name.endswith(premium):
                text = archive.extractfile(member).read().decode("utf-8")
                if "isPremium = true," not in text:
                    raise SystemExit("Corresponding source does not contain the Premium patch")
                found = True
    if not found:
        raise SystemExit("Corresponding source does not contain the patched production file")
    if not application_id_found:
        raise SystemExit("Corresponding source does not contain the patched application ID")


def verify_artifacts(apk, source, tag):
    verify_apk(apk, tag)
    verify_source(source)
    with (ROOT / "out/SHA256SUMS").open("w", encoding="utf-8", newline="\n") as stream:
        for path in sorted([apk, source]):
            stream.write(f"{digest(path)}  {path.name}\n")
