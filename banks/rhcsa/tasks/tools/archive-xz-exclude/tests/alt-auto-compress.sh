#!/usr/bin/env bash
# Valid alternative: -a (compression from the suffix), absolute path, verbose listing to stdout.
cd /tmp
tar --exclude='*.pdf' -caf "/root/$P_WORD-docs.tar.xz" "/srv/$P_WORD-docs" 2>/dev/null
tar -tf "/root/$P_WORD-docs.tar.xz" > "/root/$P_WORD-docs.list"
