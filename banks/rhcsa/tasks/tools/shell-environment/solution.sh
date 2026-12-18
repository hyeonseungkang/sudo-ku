#!/usr/bin/env bash
cat >> "/home/$P_USER/.bashrc" <<RC
alias $P_ALIAS='ls -alF'
HISTFILESIZE=$P_HIST
RC
echo "export $P_VAR=$P_VALUE" > "/etc/profile.d/$P_VALUE.sh"
