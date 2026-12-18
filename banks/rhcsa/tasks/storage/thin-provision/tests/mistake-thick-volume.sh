#!/usr/bin/env bash
# Common mistake: a regular (thick) logical volume instead of a thin volume in the pool.
lvrename -q "$P_VG" tmpvol "${P_WORD}vol"
lvextend -q -L 600M "$P_VG/pool0"
lvcreate -q -y -L 320M -n archvol "$P_VG"
mkfs.xfs -q "/dev/$P_VG/archvol"
mkdir -p "/srv/$P_WORD-arch"
echo "/dev/$P_VG/archvol /srv/$P_WORD-arch xfs defaults 0 0" >> /etc/fstab
systemctl daemon-reload; mount "/srv/$P_WORD-arch"
