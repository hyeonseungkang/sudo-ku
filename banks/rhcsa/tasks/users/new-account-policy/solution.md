## Policies for new passwords and new accounts

`/etc/security/pwquality.conf.d/50-lab.conf` (or the same lines in
`/etc/security/pwquality.conf`):

```ini
minlen = {{minlen}}
dcredit = -1          # negative: at least 1 digit required
```

```bash
echo 'Short1x' | pwscore                 # rejected: too short
echo 'Welcome to node1. Read /etc/motd before you start.' > /etc/skel/{{word}}-welcome.txt
useradd testuser; ls -a ~testuser; userdel -r testuser       # optional test
```

`pam_pwquality` reads these files whenever a password is changed with `passwd`. `useradd` copies
everything in `/etc/skel` into a new home directory.

Mind the credits: with a **positive** `dcredit`, each digit counts as an extra character towards
`minlen`; a **negative** value makes digits mandatory.

**Classic mistake:** `PASS_MIN_LEN` in `/etc/login.defs`. It has no effect on RHEL; the length
check is done by pwquality.

References: `man pwquality.conf`, `man pam_pwquality`, `man useradd` (`/etc/skel`).
