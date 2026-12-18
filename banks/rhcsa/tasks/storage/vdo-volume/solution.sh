#!/usr/bin/env bash
dnf -y -q install vdo
part="$(ar_new_partition "$LAB_NODE1_DISK1" 5120 lvm)"
pvcreate -q "$part"; vgcreate -q "$P_VG" "$part"
lvcreate -q -y --type vdo -l 100%FREE -V "${P_VSIZE}G" -n "$P_LV" "$P_VG"
mkfs.xfs -q -K "/dev/$P_VG/$P_LV"
mkdir -p "/mnt/$P_LV"
echo "/dev/$P_VG/$P_LV /mnt/$P_LV xfs defaults 0 0" >> /etc/fstab
systemctl daemon-reload; mount "/mnt/$P_LV"
