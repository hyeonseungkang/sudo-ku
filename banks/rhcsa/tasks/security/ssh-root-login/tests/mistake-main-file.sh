#!/usr/bin/env bash
# Common mistake: the main file is read after the drop-in files, so its value is ignored.
echo "PermitRootLogin yes" >> /etc/ssh/sshd_config
systemctl restart sshd
