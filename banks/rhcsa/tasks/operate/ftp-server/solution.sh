#!/usr/bin/env bash
dnf -y -q install vsftpd
sed -i 's/^anonymous_enable=.*/anonymous_enable=YES/' /etc/vsftpd/vsftpd.conf
grep -q '^anonymous_enable=YES' /etc/vsftpd/vsftpd.conf || echo 'anonymous_enable=YES' >> /etc/vsftpd/vsftpd.conf
echo "$P_WORD release notes" > "/var/ftp/pub/$P_WORD-notes.txt"
systemctl enable --now vsftpd
firewall-cmd -q --permanent --add-service=ftp
firewall-cmd -q --reload
