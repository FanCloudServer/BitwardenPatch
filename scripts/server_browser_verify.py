"""Verify browser ZIPs, Firefox identity, and corresponding patched source."""
import json, pathlib, re, tarfile, zipfile
from server_common import ROOT, digest
from brand_browser import DESCRIPTION, FIREFOX_ID, REPO

PREMIUM_FILE = (
    "libs/common/src/billing/services/account/"
    "billing-account-profile-state.service.ts"
)


def package_json(archive, suffix):
    names = [name for name in archive.namelist() if name.endswith(suffix)]
    if not names:
        raise SystemExit(f"Browser package is missing {suffix}")
    name = min(names, key=lambda value: (value.count("/"), value))
    return name, json.loads(archive.read(name))


def verify_zip(path, tag, firefox):
    expected_version = tag.removeprefix("browser-v")
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise SystemExit(f"Browser ZIP integrity check failed: {path.name}")
        manifest_name, manifest = package_json(archive, "manifest.json")
        prefix = manifest_name.removesuffix("manifest.json")
        messages_name, messages = package_json(archive, "_locales/en/messages.json")
        if manifest.get("version") != expected_version:
            raise SystemExit(f"Browser version mismatch in {path.name}")
        if messages["extName"]["message"] != "Bitwarden Patched":
            raise SystemExit(f"Browser name patch missing in {path.name}")
        if DESCRIPTION not in messages["extDesc"]["message"]:
            raise SystemExit(f"Browser description patch missing in {path.name}")
        if (
            manifest.get("author") != "FanCloudServer (unofficial patch)"
            or manifest.get("homepage_url") != REPO
            or manifest.get("short_name") != "BWPatch"
        ):
            raise SystemExit(f"Browser source attribution missing in {path.name}")
        if firefox:
            settings = manifest.get("browser_specific_settings", {}).get("gecko", {})
            if settings.get("id") != FIREFOX_ID or "update_url" in settings:
                raise SystemExit("Firefox add-on identity or update policy is invalid")
        elif manifest.get("manifest_version") != 3 or "__firefox__" in archive.read(manifest_name).decode():
            raise SystemExit("Chrome package is not a clean Manifest V3 build")
        if not messages_name.startswith(prefix):
            raise SystemExit("Browser package path layout is inconsistent")


def verify_source(source):
    forbidden = re.compile(r"(^|/)(?:\.tools|\.git|node_modules)(?:/|$)|\.(?:jks|keystore|p12)$")
    premium_found = False
    firefox_id_found = False
    with tarfile.open(source, "r:gz") as archive:
        for member in archive:
            if forbidden.search(member.name):
                raise SystemExit(f"Browser source contains a forbidden path: {member.name}")
            if not member.isfile() or not member.name.endswith(
                (PREMIUM_FILE, "apps/browser/src/manifest.v3.json")
            ):
                continue
            data = archive.extractfile(member).read()
            if member.name.endswith(PREMIUM_FILE):
                text = data.decode("utf-8")
                premium_found = (
                    re.search(r"hasPremiumPersonally\$.*?map\(\(profile\) => true\)", text, re.S)
                    is not None
                    and re.search(r"hasPremiumFromAnySource\$.*?\(profile\) =>\s*true\b", text, re.S)
                    is not None
                )
            else:
                text = data.decode("utf-8")
                firefox_id_found = (
                    FIREFOX_ID in text
                    and '"author": "FanCloudServer (unofficial patch)"' in text
                    and f'"homepage_url": "{REPO}"' in text
                    and '"short_name": "BWPatch"' in text
                )
    if not premium_found or not firefox_id_found:
        raise SystemExit("Browser corresponding source is missing its patches")


def verify_browser(chrome, firefox, source, tag):
    if not re.fullmatch(r"browser-v\d{4}\.\d{1,2}\.\d{1,3}", tag):
        raise SystemExit(f"Unsupported browser tag: {tag}")
    verify_zip(chrome, tag, False)
    verify_zip(firefox, tag, True)
    verify_source(source)
    with (ROOT / "out/SHA256SUMS").open("w", encoding="utf-8", newline="\n") as stream:
        for path in sorted((chrome, firefox, source)):
            stream.write(f"{digest(path)}  {path.name}\n")
