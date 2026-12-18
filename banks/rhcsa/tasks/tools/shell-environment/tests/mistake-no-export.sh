#!/usr/bin/env bash
# Common mistake: a shell variable without export is not in the environment of programs.
cat >> "/home/$P_USER/.bashrc" <<RC
alias $P_ALIAS='ls -alF'
HISTFILESIZE=$P_HIST
RC
echo "$P_VAR=$P_VALUE" > "/etc/profile.d/$P_VALUE.sh"
