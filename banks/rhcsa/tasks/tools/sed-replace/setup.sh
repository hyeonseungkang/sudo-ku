#!/usr/bin/env bash
mkdir -p /usr/share/doc/lab /etc/autorelabel
t="/usr/share/doc/lab/$P_WORD-template.conf"
cat > "$t" <<CONF
# $P_WORD service configuration
primary = $P_OLD
servers = $P_OLD:8080 $P_OLD:8443 backup.lab.example.com:8080
health_url = https://$P_OLD/health?node=$P_OLD
timeout = 30
# contact the team that runs $P_OLD before a change
retries = 3
CONF
(cd /usr/share/doc/lab && sha256sum "$P_WORD-template.conf") > "/etc/autorelabel/$P_WORD-template.sha256"
