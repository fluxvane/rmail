#!/usr/bin/env bash
# Builds Nimbra's APT repository index for a release, signed, from its .deb packages.
#
#   scripts/apt-index.sh <folder with nimbra_<version>_{amd64,arm64}.deb> <output folder>
#
# The repository is nimbra.me/apt: the website serves these files from the newest GitHub
# Release that has them, and sends `pool/` downloads to that release's .deb packages, so
# only the index is made here. Written to the output folder, as the release assets:
#
#   apt-InRelease, apt-Release, apt-Release.gpg, apt-Packages-amd64, apt-Packages-arm64
#
# The signing key comes from NIMBRA_APT_SIGNING_KEY (an armored secret key, the repository
# secret of that name), imported into a GnuPG folder of its own that is deleted after.
# Needs apt-ftparchive (apt-utils) and gpg.
set -euo pipefail

if [ $# -ne 2 ]; then
  echo "usage: $0 <packages folder> <output folder>" >&2
  exit 2
fi
packages="$(cd "$1" && pwd)"
mkdir -p "$2"
out="$(cd "$2" && pwd)"
: "${NIMBRA_APT_SIGNING_KEY:?NIMBRA_APT_SIGNING_KEY is not set}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
umask 077

# The packages where the index says they are (the website redirects that path).
mkdir -p "$work/repo/pool/main/n/nimbra"
for arch in amd64 arm64; do
  found=("$packages"/nimbra_*_"$arch".deb)
  if [ ! -f "${found[0]}" ] || [ "${#found[@]}" -ne 1 ]; then
    echo "need exactly one nimbra_<version>_$arch.deb in $packages" >&2
    exit 1
  fi
  cp "${found[0]}" "$work/repo/pool/main/n/nimbra/"
done

cd "$work/repo"
for arch in amd64 arm64; do
  mkdir -p "dists/stable/main/binary-$arch"
  apt-ftparchive --arch "$arch" packages pool >"dists/stable/main/binary-$arch/Packages"
done
apt-ftparchive \
  -o APT::FTPArchive::Release::Origin=Nimbra \
  -o APT::FTPArchive::Release::Label=Nimbra \
  -o APT::FTPArchive::Release::Suite=stable \
  -o APT::FTPArchive::Release::Codename=stable \
  -o APT::FTPArchive::Release::Components=main \
  -o "APT::FTPArchive::Release::Architectures=amd64 arm64" \
  -o "APT::FTPArchive::Release::Description=Nimbra, a calm, fast email client" \
  release dists/stable >"$work/Release"
mv "$work/Release" dists/stable/Release

# Signed with the release key only, from a GnuPG folder of its own.
export GNUPGHOME="$work/gnupg"
mkdir -p "$GNUPGHOME"
printf '%s\n' "$NIMBRA_APT_SIGNING_KEY" | gpg --batch --quiet --import 2>/dev/null
key="$(gpg --batch --with-colons --list-secret-keys | awk -F: '/^fpr/ {print $10; exit}')"
if [ -z "$key" ]; then
  echo "NIMBRA_APT_SIGNING_KEY holds no secret key" >&2
  exit 1
fi
gpg --batch --yes --local-user "$key" --digest-algo SHA512 --clearsign \
  -o dists/stable/InRelease dists/stable/Release
gpg --batch --yes --local-user "$key" --digest-algo SHA512 --armor --detach-sign \
  -o dists/stable/Release.gpg dists/stable/Release

umask 022
cp dists/stable/InRelease "$out/apt-InRelease"
cp dists/stable/Release "$out/apt-Release"
cp dists/stable/Release.gpg "$out/apt-Release.gpg"
cp dists/stable/main/binary-amd64/Packages "$out/apt-Packages-amd64"
cp dists/stable/main/binary-arm64/Packages "$out/apt-Packages-arm64"
chmod 644 "$out"/apt-*
ls "$out"/apt-*
