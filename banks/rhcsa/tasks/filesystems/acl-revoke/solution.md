## Revoke, deny and limit with ACLs

```bash
getfacl /srv/{{word}}/plan.txt /srv/{{word}}/report.txt
setfacl -x u:{{former}} /srv/{{word}}/plan.txt         # remove one entry
setfacl -m u:{{member1}}:--- /srv/{{word}}/plan.txt    # deny one user
setfacl -m m::r /srv/{{word}}/report.txt               # mask: upper limit
getfacl /srv/{{word}}/report.txt                       # user:{{auditor}}:rw-  #effective:r--
```

Access is checked in this order: owner, **named users**, then the owning and named groups, then
others; the first category that matches decides. So `u:{{member1}}:---` takes away the access
that `{{member1}}` would otherwise get through the group `{{group}}`.

The **mask** limits every named user, the owning group and every named group (not the owner and
not others). It changes the effective rights without touching the entries.

**Classic mistakes:** `setfacl -b` (removes every ACL entry, including the one you add for
`{{member1}}`); `chmod g-w` or `chmod 0640` (changes the permission bits the task said to keep, and
on a file with an ACL it sets the mask); `setfacl -m u:{{auditor}}:r` (changes the entry instead of
limiting it).

Note: `setfacl -m` recalculates the mask unless you pass `-n`; set the mask **last**, or check it
with `getfacl` afterwards.

References: `man acl` (ACCESS CHECK ALGORITHM), `man setfacl`.
