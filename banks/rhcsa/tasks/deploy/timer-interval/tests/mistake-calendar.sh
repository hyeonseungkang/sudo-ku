#!/usr/bin/env bash
# Common mistake: a calendar timer instead of an interval after boot and after the last run.
cat > "/etc/systemd/system/$P_WORD-ping.service" <<UNIT
[Service]
Type=oneshot
ExecStart=/usr/bin/logger -p user.notice -t $P_WORD "interval job"
UNIT
cat > "/etc/systemd/system/$P_WORD-ping.timer" <<UNIT
[Timer]
OnCalendar=*:0/$P_EVERY

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now "$P_WORD-ping.timer"
