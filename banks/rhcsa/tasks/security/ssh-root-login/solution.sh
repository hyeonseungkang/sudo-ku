#!/usr/bin/env bash
sed -i 's/^PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config.d/10-hardening.conf
sshd -t
systemctl restart sshd
