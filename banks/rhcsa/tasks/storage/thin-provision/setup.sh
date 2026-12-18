#!/usr/bin/env bash
ar_install device-mapper-persistent-data
part="$(ar_new_partition "$LAB_NODE2_DISK1" 1000 lvm)"
pvcreate -q "$part"; vgcreate -q "$P_VG" "$part"
lvcreate -q -y --type thin-pool -L 300M -n pool0 "$P_VG"
lvcreate -q -y -V 400M -T "$P_VG/pool0" -n tmpvol
mkfs.xfs -q "/dev/$P_VG/tmpvol"
mkdir -p "/srv/$P_WORD"
echo "UUID=$(blkid -s UUID -o value "/dev/$P_VG/tmpvol") /srv/$P_WORD xfs defaults 0 0" >> /etc/fstab
systemctl daemon-reload; mount "/srv/$P_WORD"
ar_fill "/srv/$P_WORD" "$P_WORD"
