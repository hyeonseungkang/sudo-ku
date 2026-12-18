#!/usr/bin/env bash
# Valid alternative: settings in pwquality.conf itself.
printf 'minlen = %s\ndcredit = -1\n' "$P_MINLEN" >> /etc/security/pwquality.conf
echo "Welcome to node1. Read /etc/motd before you start." > "/etc/skel/$P_WORD-welcome.txt"
