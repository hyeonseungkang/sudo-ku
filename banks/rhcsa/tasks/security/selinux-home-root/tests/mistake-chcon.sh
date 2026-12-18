#!/usr/bin/env bash
# Common mistake: chcon only changes the current labels, not the policy.
mkdir -p "/$P_BASE"
useradd -m -d "/$P_BASE/$P_USER" "$P_USER"
chcon -t home_root_t "/$P_BASE"
chcon -R -t user_home_t "/$P_BASE/$P_USER"
chcon -t user_home_dir_t "/$P_BASE/$P_USER"
