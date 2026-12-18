#!/usr/bin/env bash
# Common mistake: PASS_MIN_LEN in login.defs, which RHEL ignores for password changes.
sed -i '/^PASS_MIN_LEN/d' /etc/login.defs
echo "PASS_MIN_LEN $P_MINLEN" >> /etc/login.defs
echo "Welcome to node1. Read /etc/motd before you start." > "/etc/skel/$P_WORD-welcome.txt"
