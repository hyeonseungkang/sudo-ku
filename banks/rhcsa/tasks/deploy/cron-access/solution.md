## Who may use cron

```bash
echo {{denied}} >> /etc/cron.deny
su - {{denied}} -c 'crontab -l'       # You ({{denied}}) are not allowed to use this program
su - {{other}} -c 'crontab -l'        # no crontab for {{other}}: allowed
```

The rules: if `/etc/cron.allow` exists, **only** the users listed in it (and root) may use
crontab, and `cron.deny` is ignored. Otherwise everybody except the users in `/etc/cron.deny` may.
`/etc/at.allow` and `/etc/at.deny` work the same way for `at`.

**Classic mistake:** creating `/etc/cron.allow` (with the wrong content, or empty): it locks out
every user not listed in it.

References: `man crontab` (FILES / access control).
