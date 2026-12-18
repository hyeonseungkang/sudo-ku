## Root login over SSH

```bash
sshd -T | grep -i permitrootlogin            # prohibit-password: keys only
grep -ri permitrootlogin /etc/ssh/sshd_config /etc/ssh/sshd_config.d/
vim /etc/ssh/sshd_config.d/10-hardening.conf # PermitRootLogin yes
sshd -t && systemctl restart sshd
sshd -T | grep -i permitrootlogin            # yes
```

`/etc/ssh/sshd_config` includes `/etc/ssh/sshd_config.d/*.conf` **at the top**, and for most
options sshd uses the **first** value it reads. So a setting in a drop-in file beats the same
setting further down in the main file. `sshd -T` prints the configuration that is in effect.

`PermitRootLogin` values: `yes`, `prohibit-password` (keys only, the RHEL default), `no`.

**Classic mistake:** adding `PermitRootLogin yes` at the end of `/etc/ssh/sshd_config`; the
drop-in file still wins.

References: `man sshd_config` (`Include`, `PermitRootLogin`), `man sshd` (`-T`).
