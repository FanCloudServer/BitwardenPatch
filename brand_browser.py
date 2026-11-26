"""Brand browser extensions without relying on a web-store update service."""
import glob
import brand_about
from brand_images import NAME, stamp

FIREFOX_ID = "bitwarden-patched@fancloudserver.github.io"
REPO = "https://github.com/FanCloudServer/BitwardenPatch"
DESCRIPTION = (
    "Unofficial patch of Bitwarden. Source: "
    f"{REPO}. Not affiliated with Bitwarden Inc."
)
MANIFEST_BRANDING = {
    '"author": "Bitwarden Inc."': '"author": "FanCloudServer (unofficial patch)"',
    '"homepage_url": "https://bitwarden.com"': f'"homepage_url": "{REPO}"',
    '"short_name": "Bitwarden"': '"short_name": "BWPatch"',
}


def browser(src, sub):
    brand_about.browser(src, sub)
    sub(src, '"extName"', r'("extName": \{\s*"message": )"[^"]*"', rf'\1"{NAME}"')
    sub(src, '"extDesc"', r'("extDesc": \{\s*"message": )"[^"]*"',
        rf'\1"{DESCRIPTION}"')
    sub(src, '"__firefox__browser_specific_settings"',
        r'("author": "Bitwarden Inc\."|"homepage_url": "https://bitwarden\.com"|'
        r'"short_name": "Bitwarden")',
        lambda match: MANIFEST_BRANDING[match[0]])
    sub(src, '"__firefox__browser_specific_settings"',
        r'"id": "\{446900e4-[^}]*\}"', f'"id": "{FIREFOX_ID}"')
    for path in glob.glob(f"{src}/apps/browser/src/images/icon*.png"):
        stamp(path)
