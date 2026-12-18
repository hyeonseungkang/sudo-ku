#!/usr/bin/env bash
# Valid alternative: explicit types instead of an equivalence rule.
mkdir -p "/$P_BASE"
semanage fcontext -a -t home_root_t "/$P_BASE"
semanage fcontext -a -t user_home_dir_t "/$P_BASE/[^/]+"
semanage fcontext -a -t user_home_t "/$P_BASE/[^/]+/.+"
useradd -m -d "/$P_BASE/$P_USER" "$P_USER"
restorecon -R "/$P_BASE"
