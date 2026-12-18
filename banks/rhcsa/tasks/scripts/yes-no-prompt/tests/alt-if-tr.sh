#!/usr/bin/env bash
# Valid alternative: echo -n for the question, tr for the case, if/elif instead of case.
cat > "/usr/local/bin/$P_NAME" <<SCRIPT
#!/bin/bash
echo -n "Restart $P_SVC? [yes/no] "
read ans
ans=\$(echo "\$ans" | tr 'A-Z' 'a-z')
if [ "\$ans" = yes ] || [ "\$ans" = y ]; then
    echo "restarting $P_SVC"
elif [ "\$ans" = no ] || [ "\$ans" = n ]; then
    echo "cancelled"; exit 1
else
    echo "invalid answer"; exit 2
fi
SCRIPT
chmod 0755 "/usr/local/bin/$P_NAME"
