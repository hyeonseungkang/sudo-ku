#!/usr/bin/env bash
cat > "/etc/systemd/system/$P_WORD-ping.service" <<UNIT
[Unit]
Description=$P_WORD interval job

[Service]
Type=oneshot
ExecStart=/usr/bin/logger -p user.notice -t $P_WORD "interval job"
UNIT
cat > "/etc/systemd/system/$P_WORD-ping.timer" <<UNIT
[Unit]
Description=Run $P_WORD-ping every $P_EVERY minutes

[Timer]
OnBootSec=${P_BOOT}min
OnUnitActiveSec=${P_EVERY}min

[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now "$P_WORD-ping.timer"
