#!/usr/bin/env bash
# Common mistake: the at access file instead of the cron one.
echo "$P_DENIED" >> /etc/at.deny
