#!/usr/bin/env bash
# Common mistake: mounting the image by hand only; after the reboot the repository is empty.
mkdir -p "/mnt/$P_WORD-media"
mount -o loop,ro "/root/$P_WORD-media.iso" "/mnt/$P_WORD-media"
printf '[%s-media]\nname=media\nbaseurl=file:///mnt/%s-media\ngpgcheck=1\ngpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release\n' \
  "$P_WORD" "$P_WORD" > "/etc/yum.repos.d/$P_WORD-media.repo"
dnf -y -q install "$P_PKG"
