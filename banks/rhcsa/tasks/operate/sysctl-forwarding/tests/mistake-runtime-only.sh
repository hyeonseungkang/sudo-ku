#!/usr/bin/env bash
# Common mistake: changing the running kernel only (lost at the reboot).
sysctl -q -w net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1
