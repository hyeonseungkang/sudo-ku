## A VDO logical volume

> **Hint** (not shown during the exam): The VDO tools may need to be installed (package `vdo`).

```bash
dnf install -y vdo                          # vdoformat, used by lvcreate --type vdo
parted {{lab.node1.disk1}} print free        # (or fdisk/gdisk) new 5 GiB partition, type Linux LVM
pvcreate /dev/<new-partition>
vgcreate {{vg}} /dev/<new-partition>
lvcreate --type vdo -l 100%FREE -V {{vsize}}G -n {{lv}} {{vg}}
lvs -o+vdo_compression,vdo_deduplication {{vg}}
mkfs.xfs -K /dev/{{vg}}/{{lv}}             # -K: no discard of the whole virtual size
mkdir /mnt/{{lv}}
echo '/dev/{{vg}}/{{lv}} /mnt/{{lv}} xfs defaults 0 0' >> /etc/fstab
systemctl daemon-reload; mount -a; df -h /mnt/{{lv}}
```

`-l`/`-L` is the **physical** space of the VDO pool, `-V` the **virtual** size the file system
sees. Deduplication and compression let it hold more than the physical space; `vdostats` and
`lvs -o+data_percent` show how full it really is.

**Classic mistakes:** `-L {{vsize}}G` (the physical size, which the volume group does not have);
forgetting the fstab entry.

References: RHEL 10 *Configuring and managing logical volumes* → VDO; `man lvmvdo`.
