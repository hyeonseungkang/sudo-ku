#!/usr/bin/env bash
# Common mistake: cron.allow with root only locks out every other user too.
echo root > /etc/cron.allow
