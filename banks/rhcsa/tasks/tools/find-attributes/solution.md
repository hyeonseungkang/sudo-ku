## Find by size, age and permission bits

```bash
find /srv/{{word}}-data -type f -size +{{size}}M  > /root/{{word}}-big.txt
find /srv/{{word}}-data -type f -mtime -{{days}}  > /root/{{word}}-recent.txt
find /srv/{{word}}-data -type f -perm -4000       > /root/{{word}}-suid.txt
```

- `-size +NM`: more than N MiB (`-N` less, `N` exactly; units `k`, `M`, `G`).
- `-mtime -N`: modified less than N days ago (`+N` more than N days ago). `-mmin` counts minutes.
- `-perm -4000`: **at least** the SetUID bit, whatever the other bits are (`-perm /u+s` is the
  same). `-perm 4000` without a sign means **exactly** mode 4000 and finds nothing.
- `-type f` excludes directories and symbolic links.

**Classic mistakes:** `-perm 4000` (exact match); `-mtime {{days}}` without a sign; forgetting
`-type f`.

References: `man find` (TESTS: -size, -mtime, -perm).
