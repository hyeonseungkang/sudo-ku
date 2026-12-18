#!/usr/bin/env bash
# Valid alternative: enabled=0 in the repository file.
sed -i 's/^enabled=.*/enabled=0/' "/etc/yum.repos.d/$P_WORD-legacy.repo"
