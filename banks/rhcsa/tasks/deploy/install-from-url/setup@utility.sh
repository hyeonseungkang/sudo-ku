#!/usr/bin/env bash
# Publish one package of the RHEL media under a stable name.
f="$(find /var/www/html/rhel10/BaseOS/Packages /var/www/html/rhel10/AppStream/Packages \
      -maxdepth 1 -name "$P_PKG-[0-9]*.rpm" | sort -V | tail -1)"
test -n "$f"
install -d -m 0755 /var/www/html/rpms
install -m 0644 "$f" "/var/www/html/rpms/$P_PKG.rpm"
restorecon -F "/var/www/html/rpms/$P_PKG.rpm"
