#!/usr/bin/env bash
# Common mistake: without g only the first occurrence on each line is replaced.
sed "s/$P_OLD/$P_NEW/" "/usr/share/doc/lab/$P_WORD-template.conf" > "/root/$P_WORD.conf"
