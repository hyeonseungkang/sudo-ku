#!/usr/bin/env bash
# Valid alternative: a drop-in file that sorts before the hardening file.
echo "PermitRootLogin yes" > /etc/ssh/sshd_config.d/05-root.conf
chmod 0600 /etc/ssh/sshd_config.d/05-root.conf
systemctl restart sshd
