#!/usr/bin/env bash
# Common mistake: without -i the upper- and mixed-case lines are missing.
grep "^$P_KEY" "/usr/share/doc/lab/$P_WORD-app.conf" > "/root/$P_WORD-$P_KEY.txt"
grep -r "$P_NEEDLE" "/etc/$P_WORD" > "/root/$P_WORD-search.txt"
