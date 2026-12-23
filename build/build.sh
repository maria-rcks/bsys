#!/bin/bash
# Check and build both programs into out/.
set -eu
cd "$(dirname "$0")/.."; mkdir -p out
for d in init src; do (cd $d && blood check >"../out/$d.check" 2>&1) || { cat "out/$d.check"; exit 1; }; done
build/link.sh out/init init init.main >out/init.link 2>&1 & a=$!
build/link.sh out/bsys src bsys.main >out/bsys.link 2>&1 || { cat out/bsys.link; exit 1; }
wait $a || { cat out/init.link; exit 1; }
[ "${BUDGET-yes}" = no ] || build/budget.sh
ls -l out/init out/bsys | awk '{print $5, $9}'
