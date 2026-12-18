#!/usr/bin/env bash
sed "s/$P_OLD/$P_NEW/g" "/usr/share/doc/lab/$P_WORD-template.conf" > "/root/$P_WORD.conf"
