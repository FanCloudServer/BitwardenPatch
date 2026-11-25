"""Version metadata shared by local and automated Android builds."""
import re

def set_android_version(src, tag):
    """Use a monotonically increasing upstream version instead of the source tree's placeholder 1."""
    match = re.fullmatch(r"v(\d{4})\.(\d{1,2})\.(\d{1,3})-bwpm", tag)
    if not match:
        raise ValueError(f"Unsupported stable Android tag: {tag}")
    year, month, patch = map(int, match.groups())
    code = year * 100000 + month * 1000 + patch
    if not 1 <= month <= 12 or code * 10 + 9 > 2100000000:
        raise ValueError("Android version code outside supported range")
    path = f"{src}/gradle/libs.versions.toml"
    with open(path, encoding="utf-8") as stream:
        text = stream.read()
    text, count = re.subn(r'appVersionCode = "\d+"', f'appVersionCode = "{code}"', text)
    text, names = re.subn(r'appVersionName = "[^"]+"', f'appVersionName = "{year}.{month}.{patch}"', text)
    if count != 1 or names != 1:
        raise ValueError("Upstream Android version declaration changed")
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(text)

