#!/usr/bin/env bash
cat > "/usr/local/bin/$P_NAME" <<SCRIPT
#!/bin/bash
read -r -p "Restart $P_SVC? [yes/no] " answer
case "\${answer,,}" in
    yes|y) echo "restarting $P_SVC"; exit 0 ;;
    no|n)  echo "cancelled"; exit 1 ;;
    *)     echo "invalid answer"; exit 2 ;;
esac
SCRIPT
chmod 0755 "/usr/local/bin/$P_NAME"
