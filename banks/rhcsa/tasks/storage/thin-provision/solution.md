## Thin volumes and renaming

```bash
lvs -a {{vg}}                                  # pool0 (twi-), tmpvol (Vwi-)
grep /srv/{{word}} /etc/fstab                   # mounted by UUID: a rename does not affect it
lvrename {{vg}} tmpvol {{word}}vol
lvextend -L 600M {{vg}}/pool0
lvcreate -V 1G -T {{vg}}/pool0 -n archvol       # thin: virtual size, may exceed the pool
mkfs.xfs /dev/{{vg}}/archvol
mkdir /srv/{{word}}-arch
echo '/dev/{{vg}}/archvol /srv/{{word}}-arch xfs defaults 0 0' >> /etc/fstab
systemctl daemon-reload; mount -a
lvs {{vg}}; df -h /srv/{{word}} /srv/{{word}}-arch
```

A thin volume takes space from the pool only as data is written, so the volumes together can be
larger than the pool (over-provisioning). Watch `Data%` of the pool in `lvs`.

If an fstab entry names the device path (`/dev/{{vg}}/tmpvol`), it must be changed after the
rename or the next boot ends in emergency mode. Mounting by UUID avoids that.

**Classic mistakes:** `lvcreate -L 1G -n archvol {{vg}}` (a normal, thick volume, which does not
even fit); `lvextend` on the thin volume instead of the pool.

References: RHEL 10 *Configuring and managing logical volumes* → thin provisioning; `man lvmthin`.
