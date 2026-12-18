## Ask and branch on the answer

```bash
#!/bin/bash
read -r -p "Restart {{svc}}? [yes/no] " answer
case "${answer,,}" in
    yes|y) echo "restarting {{svc}}"; exit 0 ;;
    no|n)  echo "cancelled";        exit 1 ;;
    *)     echo "invalid answer";   exit 2 ;;
esac
```

`read -p` prints the question (on standard error, and only when the input is a terminal) and
stores the answer in a variable. `${answer,,}` is the answer in lower case, so one pattern covers
`YES`, `Yes` and `yes`. In `case`, `|` separates alternative patterns and `*` matches anything
else.

**Classic mistakes:** comparing the answer case-sensitively; a missing `;;`; `exit` without a
status.

References: `man bash` (`read`, `case`, Parameter Expansion "Case modification").
