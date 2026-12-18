#!/usr/bin/env bash
# Common mistake: -perm 4000 matches only files whose mode is exactly 4000.
d="/srv/$P_WORD-data"
find "$d" -type f -size "+${P_SIZE}M" > "/root/$P_WORD-big.txt"
find "$d" -type f -mtime "-$P_DAYS" > "/root/$P_WORD-recent.txt"
find "$d" -type f -perm 4000 > "/root/$P_WORD-suid.txt"
