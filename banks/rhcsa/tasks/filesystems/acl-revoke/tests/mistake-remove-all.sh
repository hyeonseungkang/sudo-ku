#!/usr/bin/env bash
# Common mistake: setfacl -b removes every entry; the member still gets in through the group.
setfacl -b "/srv/$P_WORD/plan.txt"
setfacl -m m::r "/srv/$P_WORD/report.txt"
