## Copy without overwriting

```bash
cp -n /srv/{{word}}-new/*.conf /srv/{{word}}-live/
ls -l /srv/{{word}}-live/
```

`-n` (`--no-clobber`) skips every destination file that already exists. Newer coreutils also
offer `--update=none`, which does the same; `rsync --ignore-existing` too.

**Classic mistakes:** plain `cp` (overwrites `db.conf`); `cp -i` in a script (it asks, and with no
answer it does not overwrite but the task can't be done unattended); `cp -r` of the whole
directory (copies `notes.txt` and `README.md` too).

References: `man cp`.
