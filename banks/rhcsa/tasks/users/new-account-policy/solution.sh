#!/usr/bin/env bash
mkdir -p /etc/security/pwquality.conf.d
printf 'minlen = %s\ndcredit = -1\n' "$P_MINLEN" > /etc/security/pwquality.conf.d/50-lab.conf
echo "Welcome to node1. Read /etc/motd before you start." > "/etc/skel/$P_WORD-welcome.txt"
