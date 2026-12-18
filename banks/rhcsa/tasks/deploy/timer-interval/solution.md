## An interval timer

`/etc/systemd/system/{{word}}-ping.service`:

```ini
[Unit]
Description={{word}} interval job

[Service]
Type=oneshot
ExecStart=/usr/bin/logger -p user.notice -t {{word}} "interval job"
```

`/etc/systemd/system/{{word}}-ping.timer`:

```ini
[Unit]
Description=Run {{word}}-ping every {{every}} minutes

[Timer]
OnBootSec={{boot}}min
OnUnitActiveSec={{every}}min

[Install]
WantedBy=timers.target
```

```bash
systemctl daemon-reload
systemctl enable --now {{word}}-ping.timer
systemctl list-timers {{word}}-ping.timer
journalctl -t {{word}}                      # after the first run
```

`OnBootSec` and `OnUnitActiveSec` are **monotonic** timers: relative to an event (boot, the last
activation of the unit). `OnCalendar` is for wall-clock times. Times without a unit are seconds
(`OnBootSec=300` = 5 minutes).

**Classic mistakes:** `OnCalendar=*:0/{{every}}` (wall-clock times, not "after the last run");
only `OnUnitActiveSec` (it never fires the first time, because the service has never run); enabling
the service instead of the timer.

References: `man systemd.timer`, `man systemd.time`.
