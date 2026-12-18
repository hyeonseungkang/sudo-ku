#!/usr/bin/env bash
d="/srv/$P_WORD-docs"
mkdir -p "$d/manuals" "$d/images" "$d/notes" /etc/autorelabel
for f in index.txt manuals/install.txt manuals/install.pdf manuals/admin.pdf images/diagram.png \
         images/diagram.pdf notes/todo.md notes/meeting.txt guide.pdf; do
  for i in $(seq 1 50); do echo "$P_WORD $f line $i"; done > "$d/$f"
done
printf '%s\n' index.txt manuals/install.txt images/diagram.png notes/todo.md notes/meeting.txt \
  > "/etc/autorelabel/$P_WORD-docs.members"
