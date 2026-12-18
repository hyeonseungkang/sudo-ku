## An ISO image as a local repository

```bash
mkdir /mnt/{{word}}-media
echo '/root/{{word}}-media.iso /mnt/{{word}}-media iso9660 loop,ro 0 0' >> /etc/fstab
systemctl daemon-reload
mount -a; ls /mnt/{{word}}-media           # repodata/ Packages/
```

`/etc/yum.repos.d/{{word}}-media.repo`:

```ini
[{{word}}-media]
name={{word}} installation medium
baseurl=file:///mnt/{{word}}-media
enabled=1
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release
```

```bash
dnf repolist; dnf install -y {{pkg}}
```

A RHEL DVD works the same way, with two repositories: `baseurl=file:///mnt/dvd/BaseOS` and
`file:///mnt/dvd/AppStream`. A physical or virtual DVD drive is mounted from `/dev/sr0` instead
of `-o loop` on an image file.

**Classic mistakes:** `mount -o loop` by hand only (after the reboot the directory is empty and
the repository fails); `baseurl=/mnt/...` without `file://`; a URL that points one level too high
or too low (the directory with `repodata/` is the one to name).

References: RHEL 10 *Managing software with the DNF tool*; `man fstab`, `man dnf.conf`.
