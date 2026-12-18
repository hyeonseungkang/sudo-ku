## Persistent kernel parameters

```bash
cat > /etc/sysctl.d/90-forwarding.conf <<'CONF'
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 1
CONF
sysctl --system                         # load every sysctl.d file now
sysctl -n net.ipv4.ip_forward net.ipv6.conf.all.forwarding
```

The name of a parameter is its path under `/proc/sys` with dots instead of slashes
(`/proc/sys/net/ipv4/ip_forward`). `systemd-sysctl.service` reads `/etc/sysctl.d/*.conf` (and
`/etc/sysctl.conf`) at every boot.

**Classic mistake:** `sysctl -w net.ipv4.ip_forward=1` or `echo 1 > /proc/sys/...` alone. That
changes the running kernel only and is gone after the reboot.

References: RHEL 10 *Managing, monitoring, and updating the kernel* → configuring kernel
parameters; `man sysctl.d`.
