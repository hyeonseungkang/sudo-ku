## Disable a repository

```bash
dnf repolist --all
dnf config-manager --set-disabled {{word}}-legacy     # writes enabled=0 into the .repo file
dnf repolist --disabled
```

Editing `/etc/yum.repos.d/{{word}}-legacy.repo` and setting `enabled=0` is the same thing.
`dnf config-manager --set-enabled {{word}}-legacy` switches it on again.

**Classic mistakes:** deleting the `.repo` file (the task keeps it); `dnf --disablerepo=...` on
the command line, which only affects that one command.

References: RHEL 10 *Managing software with the DNF tool*; `man dnf.conf` (`enabled`).
