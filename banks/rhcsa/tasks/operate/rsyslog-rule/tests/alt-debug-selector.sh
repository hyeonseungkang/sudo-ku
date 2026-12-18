#!/usr/bin/env bash
# Valid alternative: .debug selector, rule in the main configuration file, logger with a tag.
echo "local$P_N.debug    -/var/log/$P_WORD.log" >> /etc/rsyslog.conf
systemctl restart rsyslog
logger -t lab -p "local$P_N.$P_PRIO" "$P_WORD test message"
sleep 2
