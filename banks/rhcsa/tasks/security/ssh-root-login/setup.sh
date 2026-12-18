#!/usr/bin/env bash
rm -f /etc/ssh/sshd_config.d/01-permitrootlogin.conf
ar_write /etc/ssh/sshd_config.d/10-hardening.conf 0600 <<'CONF'
# Site hardening: root logs in with SSH keys only.
PermitRootLogin prohibit-password
CONF
systemctl restart sshd
