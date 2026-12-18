#!/usr/bin/env bash
# Valid alternative: /etc/sysctl.conf instead of a drop-in file.
printf 'net.ipv4.ip_forward=1\nnet.ipv6.conf.all.forwarding=1\n' >> /etc/sysctl.conf
sysctl -q -p
