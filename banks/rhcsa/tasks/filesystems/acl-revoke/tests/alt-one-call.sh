#!/usr/bin/env bash
# Valid alternative: several ACL changes in one setfacl call per file.
setfacl -x "u:$P_FORMER" -m "u:$P_MEMBER1:0" "/srv/$P_WORD/plan.txt"
setfacl -n -m m::r-- "/srv/$P_WORD/report.txt"
