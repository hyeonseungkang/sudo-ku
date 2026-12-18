#!/usr/bin/env bash
# Valid alternative: by index, as listed by grubby --info=ALL.
# awk reads to the end (no early exit): an early exit would kill grubby with SIGPIPE under pipefail.
info="$(grubby --info=ALL)"
idx="$(awk -F= '/^index=/{i=$2} /^kernel=/{k=$2; gsub(/"/, "", k); if (k !~ /debug|rescue/ && idx == "") idx=i} END {print idx}' <<<"$info")"
test -n "$idx"
grubby --set-default-index="$idx" >/dev/null
