#!/usr/bin/env bash
echo "local$P_N.*    /var/log/$P_WORD.log" > "/etc/rsyslog.d/$P_WORD.conf"
systemctl restart rsyslog
logger -p "local$P_N.$P_PRIO" "$P_WORD test message"
sleep 2
