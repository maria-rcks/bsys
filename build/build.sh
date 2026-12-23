#!/bin/bash
# Check and build both programs, and the module for PAM, into out/. The module needs libpam0g-dev.
set -eu
cd "$(dirname "$0")/.."; mkdir -p out
# The first time, Blood gets its package xz from the net. After that this needs no net.
(cd src && blood pkg fetch >../out/fetch 2>&1) || true
for d in init src pam; do (cd $d && blood check >"../out/$d.check" 2>&1) || { cat "out/$d.check"; [ $d != src ] || cat out/fetch; exit 1; }; done
build/link.sh out/init init init.main >out/init.link 2>&1 & a=$!
build/link.sh out/bsys src bsys.main >out/bsys.link 2>&1 || { cat out/bsys.link; exit 1; }
(cd pam && blood build . --emit cdylib --opt z -o ../out/pam_bsys.so) >out/pam.link 2>&1 || { cat out/pam.link; exit 1; }
strip out/pam_bsys.so; python3 build/stay.py out/pam_bsys.so
wait $a || { cat out/init.link; exit 1; }
[ "${BUDGET-yes}" = no ] || build/budget.sh
ls -l out/init out/bsys out/pam_bsys.so | awk '{print $5, $9}'
