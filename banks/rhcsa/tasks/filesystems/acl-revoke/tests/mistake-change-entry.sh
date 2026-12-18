#!/usr/bin/env bash
# Common mistake: rewriting the auditor's entry instead of setting the mask.
setfacl -x "u:$P_FORMER" "/srv/$P_WORD/plan.txt"
setfacl -m "u:$P_MEMBER1:---" "/srv/$P_WORD/plan.txt"
setfacl -m "u:$P_AUDITOR:r" "/srv/$P_WORD/report.txt"
