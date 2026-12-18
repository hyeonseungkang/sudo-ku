#!/usr/bin/env bash
mkdir -p "/$P_BASE"
semanage fcontext -a -e /home "/$P_BASE"
restorecon -R "/$P_BASE"
useradd -m -d "/$P_BASE/$P_USER" "$P_USER"
restorecon -R "/$P_BASE"
