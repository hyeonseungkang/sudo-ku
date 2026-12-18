## Default boot kernel

```bash
grubby --default-kernel                 # /boot/vmlinuz-...+debug
grubby --info=ALL | grep -E '^(index|kernel)='
grubby --set-default /boot/vmlinuz-<version>.x86_64      # the entry without +debug
grubby --default-kernel                 # check
```

`grubby --set-default-index=N` (N from `--info=ALL`) does the same. The choice is saved in
`/boot/grub2/grubenv` (`saved_entry`) and applies to every following boot.

When a newer kernel is installed (`dnf update kernel`), it becomes the default automatically
(`UPDATEDEFAULT=yes` in `/etc/sysconfig/kernel`); debug kernels never do.

**Classic mistakes:** `grub2-reboot` (boots that entry **once**); picking the entry in the GRUB
menu by hand (also only once); removing the debug kernel, which the task said to keep.

References: RHEL 10 *Managing, monitoring, and updating the kernel* → "Changing the default boot
entry with grubby"; `man grubby`.
