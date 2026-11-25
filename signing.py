"""Verify the persistent signing certificate without exposing a keystore password in arguments."""
import hashlib, subprocess

def verify(path, expected):
    certificate = subprocess.check_output([
        "keytool", "-exportcert", "-keystore", str(path), "-alias", "nanowarden", "-storepass:env", "KS_PASS",
    ], stderr=subprocess.PIPE)
    actual = hashlib.sha256(certificate).hexdigest().upper()
    if actual != expected.strip().upper():
        raise SystemExit("Signing certificate does not match fingerprint.txt")
    return actual
