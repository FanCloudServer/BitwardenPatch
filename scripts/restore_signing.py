"""Restore CI signing key and refuse an unexpected certificate before any build."""
import base64, hashlib, os, pathlib, subprocess

key = pathlib.Path(os.environ["RUNNER_TEMP"]) / "bitwarden-patch.jks"
password = os.environ.get("KS_PASS", "")
encoded = os.environ.get("KEYSTORE_B64", "")
if not password or not encoded:
    raise SystemExit("Missing KEYSTORE_B64 or KS_PASS repository secrets")
key.write_bytes(base64.b64decode(encoded.strip(), validate=True))
key.chmod(0o600)
certificate = subprocess.check_output([
    "keytool", "-exportcert", "-keystore", str(key), "-alias", "nanowarden",
    "-storepass:env", "KS_PASS",
])
expected = pathlib.Path("fingerprint.txt").read_text().strip().upper()
actual = hashlib.sha256(certificate).hexdigest().upper()
if actual != expected:
    raise SystemExit("Signing certificate does not match fingerprint.txt")
with open(os.environ["GITHUB_ENV"], "a") as output:
    output.write(f"KEYSTORE={key}\nKS_PASS={password}\n")
print(f"Verified signing certificate SHA-256: {actual}")
