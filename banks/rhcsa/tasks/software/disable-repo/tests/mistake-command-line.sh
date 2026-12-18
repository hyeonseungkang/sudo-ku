#!/usr/bin/env bash
# Common mistake: --disablerepo affects one command only.
dnf -q --disablerepo="$P_WORD-legacy" repolist >/dev/null
