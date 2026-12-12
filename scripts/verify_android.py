"""Verify the package identity, certificate, ABI and source before publication."""
import sys
from server_verify import latest_artifact, verify_artifacts

if __name__ == "__main__":
    verify_artifacts(latest_artifact("*.apk"), latest_artifact("*-source.tar.gz"), sys.argv[1])
