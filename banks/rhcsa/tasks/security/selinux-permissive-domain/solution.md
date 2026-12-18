## A permissive domain

```bash
semanage permissive -a {{domain}}
semanage permissive -l                 # Customized Permissive Types: {{domain}}
getenforce                             # still Enforcing
```

Processes in `{{domain}}` are no longer blocked, but their denials are still logged
(`ausearch -m AVC -c <command>`); every other domain stays enforced. The setting is stored in the
policy, so it survives reboots. `semanage permissive -d {{domain}}` undoes it.

**Classic mistake:** `setenforce 0` or `SELINUX=permissive`: that makes the whole system
permissive.

References: RHEL 10 *Using SELinux* → permissive domains; `man semanage-permissive`.
