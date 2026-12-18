## Replace text with sed

```bash
sed 's/{{old}}/{{new}}/g' /usr/share/doc/lab/{{word}}-template.conf > /root/{{word}}.conf
diff /usr/share/doc/lab/{{word}}-template.conf /root/{{word}}.conf
```

`s/old/new/` replaces the **first** match on each line; the `g` flag replaces all of them. Writing
to a new file with `>` leaves the template alone (`sed -i` would change it in place).

In a regular expression `.` matches any character; to match only a dot, escape it
(`s/legacy01\.lab\.example\.com/.../g`). Here both spellings give the same result.

**Classic mistakes:** no `g` (lines with two occurrences keep one); `sed -i` on the template.

References: `man sed`, `info sed` (The "s" Command).
