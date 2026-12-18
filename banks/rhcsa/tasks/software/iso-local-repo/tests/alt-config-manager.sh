#!/usr/bin/env bash
# Valid alternative: dnf config-manager, then the key and signature settings for that repository.
mkdir -p "/mnt/$P_WORD-media"
echo "/root/$P_WORD-media.iso /mnt/$P_WORD-media auto ro,loop 0 0" >> /etc/fstab
systemctl daemon-reload; mount -a
dnf -q config-manager --add-repo "file:///mnt/$P_WORD-media"
f="$(grep -l "^baseurl=file:///mnt/$P_WORD-media" /etc/yum.repos.d/*.repo)"
id="$(sed -n 's/^\[\(.*\)\]$/\1/p' "$f")"
sed -i "s/^\[$id\]/[$P_WORD-media]/" "$f"
printf 'gpgcheck=1\ngpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release\n' >> "$f"
dnf -y -q install "$P_PKG"
