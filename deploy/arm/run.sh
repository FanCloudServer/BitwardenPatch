#!/usr/bin/env bash
set -euo pipefail

config=/etc/bitwarden-patch-build/build.env
if [[ ! -r $config ]]; then
  echo "Missing $config" >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$config"

: "${BITWARDEN_SOURCE:?}"
: "${BITWARDEN_STATE_FILE:?}"
: "${BITWARDEN_PUBLISHED_ROOT:?}"
: "${BITWARDEN_RECEIVER:?}"
: "${BITWARDEN_SDK_MAVEN:?}"
: "${ANDROID_HOME:?}"
: "${ANDROID_USER_HOME:?}"
: "${GRADLE_USER_HOME:?}"
: "${JAVA_HOME:?}"
: "${KEYSTORE_FILE:?}"
: "${KS_PASS_FILE:?}"
: "${SITE_URL:?}"

export ANDROID_HOME ANDROID_USER_HOME GRADLE_USER_HOME JAVA_HOME
export BITWARDEN_SDK_MAVEN BITWARDEN_STATE_FILE BITWARDEN_PUBLISHED_ROOT
export BITWARDEN_RECEIVER SITE_URL
export KEYSTORE="$KEYSTORE_FILE"
export KS_PASS
KS_PASS=$(tr -d '\r\n' < "$KS_PASS_FILE")
export NANO_ABI=arm64-v8a
export NANO_SOURCE=1
export NANO_HEAP=${NANO_HEAP:-10g}
export NANO_WORKERS=${NANO_WORKERS:-4}
export PYTHONUNBUFFERED=1
export GIT_TERMINAL_PROMPT=0
export PATH="$JAVA_HOME/bin:/srv/bitwarden-patch-build/toolchains/node/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export NPM_CONFIG_CACHE=/srv/bitwarden-patch-build/cache/npm
export TMPDIR=/srv/bitwarden-patch-build/work/tmp
export HOME=/srv/bitwarden-patch-build/work/home
unset ANDROID_PREFS_ROOT

install -d -m 700 "$TMPDIR" "$HOME" "$ANDROID_USER_HOME" "$NPM_CONFIG_CACHE"
cd "$BITWARDEN_SOURCE"
if [[ -x work/android/gradlew ]]; then
  (cd work/android && ./gradlew --stop >/dev/null 2>&1 || true)
fi
exec flock -w 900 /srv/bitwarden-patch-build/build.lock \
  python3 -u scripts/server_build.py "$@"
