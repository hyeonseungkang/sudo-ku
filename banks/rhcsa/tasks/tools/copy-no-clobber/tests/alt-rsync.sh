#!/usr/bin/env bash
# Valid alternative: rsync --ignore-existing.
dnf -y -q install rsync
rsync -a --ignore-existing "/srv/$P_WORD-new/"*.conf "/srv/$P_WORD-live/"
