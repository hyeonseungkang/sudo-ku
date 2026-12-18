## Case-insensitive and recursive grep

```bash
grep -i '^{{key}}' /usr/share/doc/lab/{{word}}-app.conf > /root/{{word}}-{{key}}.txt
grep -r '{{needle}}' /etc/{{word}} > /root/{{word}}-search.txt
```

- `^` anchors the pattern to the start of the line; `-i` ignores case.
- `-r` searches every file under a directory and prefixes each match with the file name
  (`-h` would drop it, `-l` prints only the file names, `-n` adds line numbers).

**Classic mistakes:** forgetting `-i` (misses `{{key}}` in capitals); no `^` (also matches the
indented and commented lines); `grep -rl` (file names only).

References: `man grep`.
