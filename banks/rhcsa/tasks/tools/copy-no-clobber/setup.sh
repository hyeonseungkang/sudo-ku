#!/usr/bin/env bash
new="/srv/$P_WORD-new" live="/srv/$P_WORD-live"
mkdir -p "$new" "$live" /etc/autorelabel
for f in app web db; do printf '# %s defaults (%s)\nport=80%s\n' "$f" "$P_WORD" "${#f}" > "$new/$f.conf"; done
echo "release notes for $P_WORD" > "$new/notes.txt"
echo "# $P_WORD" > "$new/README.md"
printf '# db: local changes\nport=5544\nmax_connections=300\n' > "$live/db.conf"
printf '# site settings for %s\nname=%s\n' "$P_WORD" "$P_WORD" > "$live/site.conf"
(cd "$live" && sha256sum db.conf site.conf) > "/etc/autorelabel/$P_WORD-live.sha256"
