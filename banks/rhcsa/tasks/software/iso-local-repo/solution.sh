#!/usr/bin/env bash
mkdir -p "/mnt/$P_WORD-media"
echo "/root/$P_WORD-media.iso /mnt/$P_WORD-media iso9660 loop,ro 0 0" >> /etc/fstab
systemctl daemon-reload; mount "/mnt/$P_WORD-media"
cat > "/etc/yum.repos.d/$P_WORD-media.repo" <<REPO
[$P_WORD-media]
name=$P_WORD installation medium
baseurl=file:///mnt/$P_WORD-media
enabled=1
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release
REPO
dnf -y -q install "$P_PKG"
