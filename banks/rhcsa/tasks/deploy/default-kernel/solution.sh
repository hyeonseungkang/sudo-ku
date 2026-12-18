#!/usr/bin/env bash
std="$(ls -1 /boot/vmlinuz-* | grep -v -e '+debug' -e rescue | sort -V | tail -1)"
grubby --set-default "$std" >/dev/null
