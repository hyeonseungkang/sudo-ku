#!/usr/bin/env bash
# Common mistake: gzip compression under an .xz name.
tar -czf "/root/$P_WORD-docs.tar.xz" --exclude='*.pdf' -C /srv "$P_WORD-docs"
tar -tzf "/root/$P_WORD-docs.tar.xz" > "/root/$P_WORD-docs.list"
