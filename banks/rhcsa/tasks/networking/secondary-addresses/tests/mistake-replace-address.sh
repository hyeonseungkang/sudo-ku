#!/usr/bin/env bash
# Common mistake: ipv4.addresses without "+" replaces the primary address.
nic="$(ar_lab_nic)"
con="$(nmcli -g GENERAL.CONNECTION device show "$nic")"
nmcli connection modify "$con" ipv4.addresses "$P_SEC" ipv6.gateway "${LAB_IPV6_PREFIX}1" +ipv6.dns "$LAB_UTILITY_IPV6"
