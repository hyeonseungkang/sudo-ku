#!/usr/bin/env bash
# Valid alternative: one nmcli call per setting, applied with "device reapply".
nic="$(ar_lab_nic)"
con="$(nmcli -g GENERAL.CONNECTION device show "$nic")"
nmcli connection modify "$con" +ipv4.addresses "$P_SEC"
nmcli connection modify "$con" ipv6.gateway "${LAB_IPV6_PREFIX}1"
nmcli connection modify "$con" +ipv6.dns "$LAB_UTILITY_IPV6"
nmcli device reapply "$nic" >/dev/null
