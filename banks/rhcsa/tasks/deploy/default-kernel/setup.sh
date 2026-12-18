#!/usr/bin/env bash
ar_install kernel-debug
debug="$(ls -1 /boot/vmlinuz-*+debug | sort -V | tail -1)"
grubby --set-default "$debug" >/dev/null
