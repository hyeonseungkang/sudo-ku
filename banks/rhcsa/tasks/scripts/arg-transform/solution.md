## Reorder and transform arguments

```bash
#!/bin/bash
if [ $# -ne 3 ]; then
    echo "Usage: $(basename "$0") A B C" >&2
    exit 1
fi
echo "${3,,} ${2,,} ${1,,}"
```

`$1`, `$2`, `$3` are the arguments in order and `$#` is their number. Bash parameter expansion
changes case: `${1,,}` all lower case, `${1^^}` all upper case, `${1^}` first letter upper.
`tr '[:upper:]' '[:lower:]'` does the same from a pipe.

**Classic mistakes:** the usage message on standard output; `exit` without a status (exits 0).

References: `man bash` (Positional Parameters, Parameter Expansion "Case modification").
