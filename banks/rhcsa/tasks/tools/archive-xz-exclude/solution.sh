#!/usr/bin/env bash
tar -cJf "/root/$P_WORD-docs.tar.xz" --exclude='*.pdf' -C /srv "$P_WORD-docs"
tar -tJf "/root/$P_WORD-docs.tar.xz" > "/root/$P_WORD-docs.list"
