#!/usr/bin/env bash
# Valid alternative: symbolic -perm, -mmin, and a relative start directory printed as full paths.
cd "/srv/$P_WORD-data"
find "$PWD" -type f -size "+${P_SIZE}M" -print > "/root/$P_WORD-big.txt"
find "$PWD" -type f -mmin "-$((P_DAYS * 1440))" > "/root/$P_WORD-recent.txt"
find "$PWD" -type f -perm /u=s > "/root/$P_WORD-suid.txt"
