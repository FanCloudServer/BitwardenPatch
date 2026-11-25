"""Restore CI signing key and refuse an unexpected certificate before any build."""
import base64, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from signing import verify

key = pathlib.Path(os.environ["RUNNER_TEMP"]) / "bitwarden-patch.jks"
password = os.environ.get("KS_PASS", "")
encoded = os.environ.get("KEYSTORE_B64", "")
if not password or not encoded:
    raise SystemExit("Missing KEYSTORE_B64 or KS_PASS repository secrets")
key.write_bytes(base64.b64decode(encoded.strip(), validate=True))
key.chmod(0o600)
actual = verify(key, (ROOT / "fingerprint.txt").read_text())
with open(os.environ["GITHUB_ENV"], "a") as output:
    output.write(f"KEYSTORE={key}\nKS_PASS={password}\n")
print(f"Verified signing certificate SHA-256: {actual}")
