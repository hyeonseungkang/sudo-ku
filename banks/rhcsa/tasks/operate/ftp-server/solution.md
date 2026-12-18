## Anonymous FTP with vsftpd

```bash
dnf install -y vsftpd
vim /etc/vsftpd/vsftpd.conf                  # anonymous_enable=YES (RHEL ships NO)
echo '{{word}} release notes' > /var/ftp/pub/{{word}}-notes.txt
systemctl enable --now vsftpd
firewall-cmd --permanent --add-service=ftp; firewall-cmd --reload
# from node1:
curl ftp://{{lab.node2.fqdn}}/pub/{{word}}-notes.txt
```

Anonymous users are placed in `/var/ftp` (the home directory of the `ftp` user), so the file is
`pub/{{word}}-notes.txt` for them. Files in `/var/ftp` get the SELinux type
`public_content_t`, which vsftpd may read. Uploads would need `public_content_rw_t` and the boolean
`ftpd_anon_write` (`ftpd_full_access` for local users writing anywhere).

The firewalld `ftp` service also loads the FTP connection-tracking helper, which passive-mode data
connections need; opening port 21/tcp alone is not enough.

**Classic mistakes:** forgetting `anonymous_enable=YES`; opening only port 21; `systemctl start`
without `enable`.

References: `man vsftpd.conf`, `man ftpd_selinux`, `man firewall-cmd`.
