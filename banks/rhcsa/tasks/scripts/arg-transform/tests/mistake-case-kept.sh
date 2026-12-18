#!/usr/bin/env bash
# Common mistake: arguments reversed but not converted to lower case.
cat > "/usr/local/bin/$P_NAME" <<'SCRIPT'
#!/bin/bash
if [ $# -ne 3 ]; then echo "Usage: $(basename "$0") A B C" >&2; exit 1; fi
echo "$3 $2 $1"
SCRIPT
chmod 0755 "/usr/local/bin/$P_NAME"
