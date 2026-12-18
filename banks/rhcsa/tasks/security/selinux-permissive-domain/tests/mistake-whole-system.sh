#!/usr/bin/env bash
# Common mistake: the whole system in permissive mode instead of one domain.
sed -i 's/^SELINUX=.*/SELINUX=permissive/' /etc/selinux/config
setenforce 0
