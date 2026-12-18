#!/usr/bin/env bash
# Common mistake: grub2-reboot chooses the entry for the next boot only.
std="$(ls -1 /boot/vmlinuz-* | grep -v -e '+debug' -e rescue | sort -V | tail -1)"
grub2-reboot "$(grubby --info="$std" | sed -n 's/^id=//p' | tr -d '"')"
