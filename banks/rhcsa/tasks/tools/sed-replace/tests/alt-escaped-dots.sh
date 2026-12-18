#!/usr/bin/env bash
# Valid alternative: copy first, then sed -i with escaped dots and another delimiter.
cp "/usr/share/doc/lab/$P_WORD-template.conf" "/root/$P_WORD.conf"
sed -i "s|${P_OLD//./\\.}|$P_NEW|g" "/root/$P_WORD.conf"
