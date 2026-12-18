#!/usr/bin/env bash
# Common mistake: the alias in /etc/bashrc is for every user.
echo "alias $P_ALIAS='ls -alF'" >> /etc/bashrc
echo "HISTFILESIZE=$P_HIST" >> "/home/$P_USER/.bashrc"
echo "export $P_VAR=$P_VALUE" > "/etc/profile.d/$P_VALUE.sh"
