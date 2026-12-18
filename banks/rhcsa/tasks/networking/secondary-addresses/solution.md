## Add to an existing connection

```bash
nmcli device                                  # the connection on {{lab.node2.nic}}
nmcli connection modify <conn> +ipv4.addresses {{sec}} \
      ipv6.gateway {{lab.ipv6_prefix}}1 +ipv6.dns {{lab.utility.ipv6}}
nmcli connection up <conn>
ip addr show {{lab.node2.nic}}; ip -6 route; cat /etc/resolv.conf
```

`+property` **adds** a value to a list property (addresses, DNS servers); without the `+` the list
is **replaced**. The gateway is a single value, so it needs no `+`. Nothing changes on the running
interface until the profile is activated again (`nmcli connection up`).

**Classic mistake:** `ipv4.addresses {{sec}}` without `+`. The original address is gone, and so is
SSH access over the lab network.

References: RHEL 10 *Configuring and managing networking*; `man nmcli`, `man nm-settings-nmcli`.
