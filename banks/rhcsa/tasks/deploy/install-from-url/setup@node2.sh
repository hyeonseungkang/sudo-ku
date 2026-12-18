#!/usr/bin/env bash
rpm -q "$P_PKG" >/dev/null 2>&1 && dnf -y -q remove "$P_PKG" >/dev/null
true
