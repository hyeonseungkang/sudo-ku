## SELinux labels for a new home location

```bash
mkdir /{{base}}
semanage fcontext -a -e /home /{{base}}     # label /{{base}} exactly like /home
restorecon -Rv /{{base}}
useradd -m -d /{{base}}/{{user}} {{user}}
restorecon -Rv /{{base}}
ls -Zd /{{base}} /{{base}}/{{user}}; ls -Z /{{base}}/{{user}}/.bashrc
```

An **equivalence** rule (`-e`) applies every rule of `/home` to `/{{base}}`: `home_root_t` for the
directory, `user_home_dir_t` for the home directories, `user_home_t` for their content.

The same result with explicit types:

```bash
semanage fcontext -a -t home_root_t '/{{base}}'
semanage fcontext -a -t user_home_dir_t '/{{base}}/[^/]+'
semanage fcontext -a -t user_home_t '/{{base}}/[^/]+/.+'
```

**Classic mistake:** `chcon -R ...`. The labels are right until the next relabel or
`restorecon`, which puts back `default_t`.

References: RHEL 10 *Using SELinux*; `man semanage-fcontext` (EXAMPLES: `-e`).
