#!/usr/bin/env bash
cat > /etc/sysctl.d/90-forwarding.conf <<'CONF'
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 1
CONF
sysctl -q --system
