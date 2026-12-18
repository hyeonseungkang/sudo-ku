#!/usr/bin/env bash
# Valid alternative: time spans in seconds (a plain number and the "s" suffix), minimal unit files.
cat > "/etc/systemd/system/$P_WORD-ping.service" <<UNIT
[Service]
Type=oneshot
ExecStart=/usr/bin/logger -p user.notice -t $P_WORD "interval job"
UNIT
cat > "/etc/systemd/system/$P_WORD-ping.timer" <<UNIT
[Timer]
OnBootSec=$((P_BOOT * 60))
OnUnitActiveSec=$((P_EVERY * 60))s

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now "$P_WORD-ping.timer"
