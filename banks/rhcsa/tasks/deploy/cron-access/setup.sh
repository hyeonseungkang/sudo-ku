#!/usr/bin/env bash
ar_user "$P_DENIED" "Lab-$RANDOM-pw"
ar_user "$P_OTHER" "Lab-$RANDOM-pw"
rm -f /etc/cron.allow
touch /etc/cron.deny
