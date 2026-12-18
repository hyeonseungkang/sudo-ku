## An rsyslog rule

`/etc/rsyslog.d/{{word}}.conf`:

```
local{{n}}.*        /var/log/{{word}}.log
```

```bash
systemctl restart rsyslog
logger -p local{{n}}.{{prio}} "{{word}} test message"
tail /var/log/{{word}}.log
```

A selector is `facility.priority`: `local{{n}}.debug` and `local{{n}}.*` both mean "priority debug
**and higher**", i.e. everything. `*.debug` would send every facility to the file;
`local{{n}}.=debug` would send only debug messages.

**Classic mistakes:** `logger "{{word}} test message"` without `-p` (facility `user`, so the message
does not match the rule); forgetting to restart rsyslog before testing.

References: `man rsyslog.conf` (Selectors), `man logger`.
