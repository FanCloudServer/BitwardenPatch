"""Cache the pinned official SDK with short-lived CI authentication, outside the source tree."""
import base64, hashlib, json, os, pathlib, re, shutil, sys, urllib.error, urllib.request
import xml.etree.ElementTree as xml
import zipfile

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def validate(directory, version):
    stem = directory / f"sdk-android-{version}"
    xml.parse(str(stem) + ".pom")
    metadata = json.loads(pathlib.Path(str(stem) + ".module").read_text())
    expected = {"group": "com.bitwarden", "module": "sdk-android", "version": version}
    if any(metadata.get("component", {}).get(key) != value for key, value in expected.items()):
        raise ValueError("SDK component identity mismatch")
    archive_path = pathlib.Path(str(stem) + ".aar")
    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    declared = {file["sha256"] for variant in metadata["variants"] for file in variant.get("files", [])
                if file["name"] == archive_path.name and "sha256" in file}
    if digest not in declared:
        raise ValueError("SDK AAR does not match its official module checksum")
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None or "classes.jar" not in archive.namelist():
            raise ValueError("SDK AAR is incomplete")
    return digest

def ensure(version, root, token=None):
    if not re.fullmatch(r"[A-Za-z0-9.-]+", version):
        raise ValueError("Invalid SDK version")
    directory = pathlib.Path(root) / "com/bitwarden/sdk-android" / version
    try:
        validate(directory, version)
        return directory
    except (OSError, ValueError, KeyError, xml.ParseError, zipfile.BadZipFile):
        pass
    if not token or token == "local-sdk-cache":
        raise RuntimeError("Fetch this SDK version with the SDK-cache Actions workflow first")
    directory.mkdir(parents=True, exist_ok=True)
    auth = "Basic " + base64.b64encode(("x-access-token:" + token).encode()).decode()
    api = urllib.request.build_opener(NoRedirect())
    for extension in ("pom", "module", "aar"):
        path = directory / f"sdk-android-{version}.{extension}"
        request = urllib.request.Request(f"https://maven.pkg.github.com/bitwarden/sdk/com/bitwarden/sdk-android/{version}/{path.name}",
                                         headers={"Authorization": auth})
        try:
            try:
                response = api.open(request, timeout=60)
            except urllib.error.HTTPError as redirect:
                if redirect.code not in (301, 302, 303, 307, 308):
                    raise RuntimeError(f"Official SDK repository returned HTTP {redirect.code}") from None
                response = urllib.request.urlopen(redirect.headers["Location"], timeout=60)
            temporary = path.with_suffix(path.suffix + ".part")
            with response, temporary.open("wb") as output:
                shutil.copyfileobj(response, output, 1024 * 1024)
            temporary.replace(path)
        except (urllib.error.URLError, OSError):
            raise RuntimeError("Official SDK dependency download failed") from None
    digest = validate(directory, version)
    print(f"Verified official SDK {version}, AAR SHA-256: {digest}", flush=True)
    return directory

if __name__ == "__main__":
    ensure(sys.argv[1], sys.argv[2], os.environ.get("PACKAGE_TOKEN") or os.environ.get("GITHUB_TOKEN"))
