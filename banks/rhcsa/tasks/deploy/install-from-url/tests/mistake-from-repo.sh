#!/usr/bin/env bash
# Common mistake: installing the package from a repository instead of the given file.
dnf -y -q --nogpgcheck --repofrompath="media,http://$LAB_UTILITY_FQDN/rhel10/BaseOS" \
  --repofrompath="media2,http://$LAB_UTILITY_FQDN/rhel10/AppStream" --repo=media --repo=media2 install "$P_PKG"
