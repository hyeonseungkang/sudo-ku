#!/usr/bin/env bash
# Common mistake: the service works locally but the firewall blocks other systems.
dnf -y -q install vsftpd
sed -i 's/^anonymous_enable=.*/anonymous_enable=YES/' /etc/vsftpd/vsftpd.conf
echo "$P_WORD release notes" > "/var/ftp/pub/$P_WORD-notes.txt"
systemctl enable --now vsftpd
