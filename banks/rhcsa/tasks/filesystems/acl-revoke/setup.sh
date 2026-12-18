#!/usr/bin/env bash
ar_install acl
getent group "$P_GROUP" >/dev/null || groupadd "$P_GROUP"
for u in "$P_MEMBER1" "$P_MEMBER2"; do ar_user "$u" "Lab-$RANDOM-pw" -G "$P_GROUP"; done
for u in "$P_FORMER" "$P_AUDITOR"; do ar_user "$u" "Lab-$RANDOM-pw"; done
install -d -m 0755 "/srv/$P_WORD"
echo "$P_WORD plan: phase 1, phase 2" > "/srv/$P_WORD/plan.txt"
echo "$P_WORD report: all figures checked" > "/srv/$P_WORD/report.txt"
chown "root:$P_GROUP" "/srv/$P_WORD/plan.txt"; chmod 0660 "/srv/$P_WORD/plan.txt"
chown root:root "/srv/$P_WORD/report.txt"; chmod 0640 "/srv/$P_WORD/report.txt"
setfacl -m "u:$P_FORMER:rw" "/srv/$P_WORD/plan.txt"
setfacl -m "u:$P_AUDITOR:rw" "/srv/$P_WORD/report.txt"
