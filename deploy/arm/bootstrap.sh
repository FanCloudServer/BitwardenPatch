#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run as root" >&2
  exit 1
fi

base=/srv/bitwarden-patch-build
export DEBIAN_FRONTEND=noninteractive

dpkg --add-architecture amd64
apt-get update -qq
apt-get install -y --no-install-recommends \
  7zip \
  binfmt-support \
  ca-certificates \
  curl \
  default-jdk-headless \
  fdroidserver \
  git \
  openjdk-21-jdk-headless \
  python3-pil \
  qemu-user \
  qemu-user-binfmt \
  rsync \
  zlib1g:amd64 \
  libc6:amd64 \
  libgcc-s1:amd64 \
  libstdc++6:amd64

systemctl restart systemd-binfmt.service
systemctl restart binfmt-support.service

install -d -m 755 \
  "$base" \
  "$base/cache" \
  "$base/logs" \
  "$base/state" \
  "$base/toolchains" \
  "$base/toolchains/android-sdk" \
  "$base/toolchains/android-sdk/build-tools" \
  "$base/toolchains/android-sdk/licenses" \
  "$base/toolchains/android-sdk/platforms" \
  "$base/work"

printf '%s\n' 24333f8a63b6825ea9c5514f83c2829b004d1fee \
  > "$base/toolchains/android-sdk/licenses/android-sdk-license"
chmod 644 "$base/toolchains/android-sdk/licenses/android-sdk-license"

install_package() {
  local name=$1
  local url=$2
  local sha1=$3
  local destination=$4
  local archive temporary package_dir

  if [[ -d $destination ]]; then
    return
  fi
  archive="$base/cache/$name.zip"
  if [[ ! -f $archive ]]; then
    curl -4 -fsSL --retry 4 --max-time 300 -o "$archive.part" "$url"
    mv "$archive.part" "$archive"
  fi
  printf '%s  %s\n' "$sha1" "$archive" | sha1sum -c -
  temporary=$(mktemp -d)
  trap 'rm -rf "$temporary"' RETURN
  7z x -bd -y -o"$temporary" "$archive" >/dev/null
  package_dir=$(find "$temporary" -mindepth 1 -maxdepth 1 -type d | head -n 1)
  test -n "$package_dir"
  mv "$package_dir" "$destination"
}

install_package \
  platform-37.0_r02 \
  https://dl.google.com/android/repository/platform-37.0_r02.zip \
  ed8ebf7f8822a4de5686d427f237d2fa30ff7410 \
  "$base/toolchains/android-sdk/platforms/android-37.0"

install_package \
  build-tools_r37_linux \
  https://dl.google.com/android/repository/build-tools_r37_linux.zip \
  70954e99f4c3d9d46ee70fa32624672fe7cd6ebe \
  "$base/toolchains/android-sdk/build-tools/37.0.0"

"$base/toolchains/android-sdk/build-tools/37.0.0/aapt2" version
echo "ARM toolchain is ready. Install build.env, signing files, and sdk-maven separately."
