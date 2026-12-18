## Aliases and environment variables

One user, in `~{{user}}/.bashrc` (read by every interactive shell; login shells read
`~/.bash_profile`, which on RHEL reads `~/.bashrc`):

```bash
alias {{alias}}='ls -alF'
HISTFILESIZE={{hist}}
```

Every user, in a new file `/etc/profile.d/{{value}}.sh` (read by every login shell):

```bash
export {{var}}={{value}}
```

```bash
su - {{user}} -c 'alias; echo $HISTFILESIZE; printenv {{var}}'
```

`export` puts the variable into the **environment**, so programs started from the shell see it
(`printenv`, `env`). A plain `{{var}}={{value}}` is only a shell variable. `HISTSIZE` is the number
of commands kept in memory, `HISTFILESIZE` the number of lines kept in `~/.bash_history`.

**Classic mistakes:** the alias in `/etc/bashrc` (every user gets it); the variable without
`export`; editing `/etc/profile` itself (works, but a package update can replace it; use
`/etc/profile.d/`).

References: `man bash` (INVOCATION, Shell Variables, `export`, `alias`).
