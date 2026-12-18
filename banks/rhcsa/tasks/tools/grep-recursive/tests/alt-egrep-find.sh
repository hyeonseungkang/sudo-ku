#!/usr/bin/env bash
# Valid alternative: grep -E for the anchored pattern, find + grep -H for the recursive search.
grep -Ei "^($P_KEY)" "/usr/share/doc/lab/$P_WORD-app.conf" > "/root/$P_WORD-$P_KEY.txt"
find "/etc/$P_WORD" -type f -exec grep -H "$P_NEEDLE" {} + > "/root/$P_WORD-search.txt"
