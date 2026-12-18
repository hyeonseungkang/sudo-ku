#!/usr/bin/env bash
cat > "/etc/yum.repos.d/$P_WORD-legacy.repo" <<REPO
[$P_WORD-legacy]
name=Legacy packages ($P_WORD)
baseurl=http://$LAB_UTILITY_FQDN/extras/
enabled=1
gpgcheck=0
REPO
