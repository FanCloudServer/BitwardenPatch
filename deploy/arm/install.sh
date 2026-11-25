#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run as root" >&2
  exit 1
fi

source_dir=${1:-/srv/bitwarden-patch-build/source}
if [[ ! -f $source_dir/scripts/server_build.py ]]; then
  echo "Project snapshot not found at $source_dir" >&2
  exit 1
fi

install -Dm755 "$source_dir/deploy/arm/run.sh" /usr/local/libexec/bitwarden-patch-build-run
install -Dm644 "$source_dir/deploy/arm/bitwarden-patch-build.service" \
  /etc/systemd/system/bitwarden-patch-build.service
install -Dm644 "$source_dir/deploy/arm/bitwarden-patch-build.timer" \
  /etc/systemd/system/bitwarden-patch-build.timer
install -d -m 700 /etc/bitwarden-patch-build
if [[ ! -f /etc/bitwarden-patch-build/build.env ]]; then
  install -Dm600 "$source_dir/deploy/arm/build.env.example" \
    /etc/bitwarden-patch-build/build.env
fi

systemctl daemon-reload
if [[ -f /etc/bitwarden-patch-build/signing.jks &&
      -f /etc/bitwarden-patch-build/password.txt &&
      -d /srv/bitwarden-patch-build/cache/sdk-maven/com/bitwarden ]]; then
  systemctl enable --now bitwarden-patch-build.timer
else
  echo "Unit installed. Add signing files and sdk-maven before enabling the timer." >&2
fi
