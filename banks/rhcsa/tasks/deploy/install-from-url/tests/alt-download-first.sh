#!/usr/bin/env bash
# Valid alternative: download the file, then install it.
curl -fsSo "/tmp/$P_PKG.rpm" "http://$LAB_UTILITY_FQDN/rpms/$P_PKG.rpm"
dnf -y -q install "/tmp/$P_PKG.rpm"
