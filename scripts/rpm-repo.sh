#!/usr/bin/env bash
# Signs a release's .rpm packages and builds Nimbra's DNF repository index from them.
#
#   scripts/rpm-repo.sh <folder with nimbra-<version>-1.{x86_64,aarch64}.rpm> <output folder>
#
# Run on Fedora (rpmsign, createrepo_c, gpg); the publish job runs it in a fedora container.
# The packages are signed in place, before they are uploaded, so dnf and zypper check them
# (gpgcheck=1). The repository is nimbra.me/rpm/<arch>: the website serves repomd.xml and its
# signature from the newest GitHub Release that has them, and sends the rest (the metadata,
# named by checksum, and the packages) to the release that holds them. Written to the output
# folder, as the release assets:
#
#   rpm-<arch>-repomd.xml, rpm-<arch>-repomd.xml.asc, rpm-<arch>-<checksum>-<kind>.xml.gz
#
# The signing key is the APT repository's, from NIMBRA_APT_SIGNING_KEY (an armored secret
# key), imported into a GnuPG folder of its own that is deleted after.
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

# The release key only, from a GnuPG folder of its own.
export GNUPGHOME="$work/gnupg"
mkdir -m 700 "$GNUPGHOME"
printf '%s\n' "$NIMBRA_APT_SIGNING_KEY" | gpg --batch --quiet --import 2>/dev/null
key="$(gpg --batch --with-colons --list-secret-keys | awk -F: '/^fpr/ {print $10; exit}')"
if [ -z "$key" ]; then
  echo "NIMBRA_APT_SIGNING_KEY holds no secret key" >&2
  exit 1
fi
gpg --batch --armor --export "$key" >"$work/key.asc"
rpm --dbpath "$work/rpmdb" --initdb
rpmkeys --dbpath "$work/rpmdb" --import "$work/key.asc"

for arch in x86_64 aarch64; do
  found=("$packages"/nimbra-*-1."$arch".rpm)
  if [ ! -f "${found[0]}" ] || [ "${#found[@]}" -ne 1 ]; then
    echo "need exactly one nimbra-<version>-1.$arch.rpm in $packages" >&2
    exit 1
  fi
  rpm="${found[0]}"
  rpmsign --addsign --define "_gpg_name $key" --define "_gpg_path $GNUPGHOME" "$rpm" >/dev/null
  # Checked with the key alone, as dnf will.
  rpmkeys --dbpath "$work/rpmdb" --checksig "$rpm" | tee /dev/stderr | awk '/: digests signatures OK$/ {ok = 1} END {exit !ok}'

  repo="$work/repo-$arch"
  mkdir -p "$repo"
  cp "$rpm" "$repo/"
  createrepo_c --quiet --no-database --general-compress-type=gz "$repo"
  gpg --batch --yes --local-user "$key" --digest-algo SHA512 --armor --detach-sign \
    -o "$repo/repodata/repomd.xml.asc" "$repo/repodata/repomd.xml"
  for file in "$repo"/repodata/*; do
    cp "$file" "$out/rpm-$arch-$(basename "$file")"
  done
done

chmod 644 "$out"/rpm-*
ls "$out"/rpm-*
