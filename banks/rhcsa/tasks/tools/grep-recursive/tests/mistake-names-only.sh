#!/usr/bin/env bash
# Common mistake: -l prints only the names of the files.
grep -i "^$P_KEY" "/usr/share/doc/lab/$P_WORD-app.conf" > "/root/$P_WORD-$P_KEY.txt"
grep -rl "$P_NEEDLE" "/etc/$P_WORD" > "/root/$P_WORD-search.txt"
