#!/usr/bin/env bash
# Sizes and ages are never on a unit boundary, so find's rounding gives the same answer as the
# exact comparison. The expected lists are recorded at setup time (ages grow while the exam runs).
python3 - "/srv/$P_WORD-data" "$P_SIZE" "$P_DAYS" "/etc/autorelabel/$P_WORD-find" <<'PY'
import os, sys, time
root, size, days, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
MiB, now = 1048576, time.time()
files = [  # path, size in MiB, age in days, mode
    ("reports/q1.csv", 0.5, 0.5, 0o644), ("reports/q2.csv", 1.5, 1.5, 0o644),
    ("reports/archive/2024.tar", 12.5, 40.5, 0o640), ("bin/tool-a", 3.5, 2.5, 0o4755),
    ("bin/tool-b", 0.2, 9.5, 0o2755), ("bin/tool-c", 0.1, 4.5, 0o4750),
    ("bin/helper", 0.1, 20.5, 0o755), ("media/video.mp4", 20.5, 5.5, 0o644),
    ("media/thumb.png", 0.3, 0.5, 0o644), ("logs/app.log", 7.5, 0.5, 0o640),
    ("logs/old.log", 9.5, 15.5, 0o640), ("tmp/shared.dat", 6.5, 6.5, 0o1755),
    ("tmp/runner", 2.5, 3.5, 0o4711),
]
big, recent, suid = [], [], []
for rel, mib, age, mode in files:
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as fh:
        fh.truncate(int(mib * MiB))
    os.chmod(p, mode)
    t = now - age * 86400
    os.utime(p, (t, t))
    if mib > size: big.append(p)
    if age < days: recent.append(p)
    if mode & 0o4000: suid.append(p)
os.symlink("video.mp4", os.path.join(root, "media/latest.mp4"))
os.makedirs(os.path.dirname(out), exist_ok=True)
for name, lst in (("big", big), ("recent", recent), ("suid", suid)):
    with open(f"{out}-{name}", "w") as fh:
        fh.write("".join(f"{x}\n" for x in lst))
PY
