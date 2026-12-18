#!/usr/bin/env bash
# Common mistake: logger without -p sends with facility "user", which the rule does not match.
echo "local$P_N.*    /var/log/$P_WORD.log" > "/etc/rsyslog.d/$P_WORD.conf"
systemctl restart rsyslog
logger "$P_WORD test message"
sleep 2
