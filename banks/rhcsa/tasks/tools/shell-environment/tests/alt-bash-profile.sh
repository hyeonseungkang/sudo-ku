#!/usr/bin/env bash
# Valid alternative: the user's ~/.bash_profile, and export in two steps in /etc/profile.d.
cat >> "/home/$P_USER/.bash_profile" <<RC
alias $P_ALIAS="ls -alF"
export HISTFILESIZE=$P_HIST
RC
printf '%s=%s\nexport %s\n' "$P_VAR" "$P_VALUE" "$P_VAR" > /etc/profile.d/lab-env.sh
