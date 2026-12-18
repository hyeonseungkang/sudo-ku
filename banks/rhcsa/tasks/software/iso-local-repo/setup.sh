#!/usr/bin/env bash
# Build a small installation medium: a repository with the package and its signature intact.
rpm -q "$P_PKG" >/dev/null 2>&1 && dnf -y -q remove "$P_PKG" >/dev/null
ar_install xorriso createrepo_c
work="$(mktemp -d)"
mkdir -p "$work/media/Packages"
dnf -q download --destdir "$work/media/Packages" "$P_PKG" >/dev/null
createrepo_c -q "$work/media"
xorriso -as mkisofs -quiet -r -J -V "${P_WORD^^}MEDIA" -o "/root/$P_WORD-media.iso" "$work/media" 2>/dev/null
rm -rf "$work"
