## Install from a URL

```bash
dnf install -y http://{{lab.utility_fqdn}}/rpms/{{pkg}}.rpm
rpm -q {{pkg}}
```

`dnf install` accepts a package name, a local file (`./file.rpm`) or a URL. Dependencies are
resolved from the configured repositories.

References: RHEL 10 *Managing software with the DNF tool*; `man dnf` (install).
