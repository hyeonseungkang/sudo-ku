#!/usr/bin/env bash
# Valid alternative: tr for the case conversion and a loop that builds the reversed list.
cat > "/usr/local/bin/$P_NAME" <<'SCRIPT'
#!/bin/bash
[ "$#" -eq 3 ] || { echo "Usage: ${0##*/} A B C" 1>&2; exit 1; }
out=""
for a in "$@"; do out="$a${out:+ $out}"; done
echo "$out" | tr '[:upper:]' '[:lower:]'
SCRIPT
chmod 0755 "/usr/local/bin/$P_NAME"
