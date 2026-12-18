#!/usr/bin/env bash
setfacl -x "u:$P_FORMER" "/srv/$P_WORD/plan.txt"
setfacl -m "u:$P_MEMBER1:---" "/srv/$P_WORD/plan.txt"
setfacl -m m::r "/srv/$P_WORD/report.txt"
