## An xz archive with exclusions

```bash
tar -cJf /root/{{word}}-docs.tar.xz --exclude='*.pdf' -C /srv {{word}}-docs
tar -tJf /root/{{word}}-docs.tar.xz > /root/{{word}}-docs.list
```

Compression options: `-z` gzip (`.tar.gz`), `-j` bzip2 (`.tar.bz2`), `-J` xz (`.tar.xz`); or
`-a` to pick it from the file name. Quote the pattern (`'*.pdf'`), otherwise the shell may expand
it to matching files in the current directory before tar sees it.

`-C /srv` stores the paths as `{{word}}-docs/...`; without it tar stores `srv/{{word}}-docs/...`
(and removes the leading `/`). Both are correct here.

**Classic mistakes:** `-z` with a `.tar.xz` name (the name does not choose the compression);
`--exclude=*.pdf` unquoted.

References: `man tar`.
