#!/usr/bin/env bash
# Common mistake: mounted by hand only.
dnf -y -q install vdo
part="$(ar_new_partition "$LAB_NODE1_DISK1" 5120 lvm)"
pvcreate -q "$part"; vgcreate -q "$P_VG" "$part"
lvcreate -q -y --type vdo -l 100%FREE -V "${P_VSIZE}G" -n "$P_LV" "$P_VG"
mkfs.xfs -q -K "/dev/$P_VG/$P_LV"
mkdir -p "/mnt/$P_LV"; mount "/dev/$P_VG/$P_LV" "/mnt/$P_LV"
