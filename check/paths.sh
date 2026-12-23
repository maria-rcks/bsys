# Runs inside the test machine (check/vm.sh IMAGES bsys|debian check/paths.sh). What path units do; the
# same questions pass under systemd too.
t() { case $1 in "nothing yet") w="0 0 0 0 0 0 0";; "while the file"*) w="again stopped";; *) w=started;; esac
  got=$(echo "$2" | sed 's/ after [0-9]* ms//'); ms=$(echo "$2" | sed -n 's/.* after \([0-9]*\) ms/ (\1 ms)/p')
  if [ "$got" = "$w" ]; then echo "ok   $1$ms"; else echo "BAD  $1: wanted '$w', got '$2'"; fi; }
D=/run/pt; mkdir -p $D/dir $D/have
unit() { cat > /etc/systemd/system/$1; }
mk() { # NAME SETTING
  printf '[Path]\n%s\nUnit=%s.service\n' "$2" $1 | unit $1.path
  printf '[Unit]\nStartLimitIntervalSec=0\n[Service]\nType=oneshot\nExecStart=/bin/sh -c "echo x >> /run/pt/%s.log; sleep ${HOLD:-0}"\n' $1 | unit $1.service
}
n() { wc -l < $D/$1.log 2>/dev/null || echo 0; }
mk exists "PathExists=$D/flag"; mk deep "PathExists=$D/a/b/c/flag"; mk changed "PathChanged=$D/watched"; mk modified "PathModified=$D/watched2"
mk notempty "DirectoryNotEmpty=$D/dir"; mk glob "PathExistsGlob=$D/have/*.go"; mk mkdir "DirectoryNotEmpty=$D/made
MakeDirectory=yes"
: > $D/watched; : > $D/watched2
systemctl daemon-reload; systemctl start exists.path deep.path changed.path modified.path notempty.path glob.path mkdir.path; sleep 1.5
t "nothing yet" "$(n exists) $(n deep) $(n changed) $(n modified) $(n notempty) $(n glob) $(n mkdir)"
ms_until() { s=$(date +%s%N); eval "$1"; for i in $(seq 200); do [ $(n $2) -gt 0 ] && break; sleep 0.01; done; echo "$([ $(n $2) -gt 0 ] && echo started) after $(( ($(date +%s%N)-s)/1000000 )) ms"; }
t "a file appears" "$(ms_until "touch $D/flag" exists)"; rm $D/flag
t "a file appears three folders down, made one by one" "$(ms_until "mkdir $D/a; sleep 0.7; mkdir $D/a/b; sleep 0.7; mkdir $D/a/b/c; sleep 0.7; touch $D/a/b/c/flag" deep)"; rm -r $D/a
t "a file is written and closed" "$(ms_until "echo y >> $D/watched" changed)"
t "a file is modified" "$(ms_until "echo y >> $D/watched2" modified)"
t "a folder gets a file" "$(ms_until "touch $D/dir/f" notempty)"; rm $D/dir/f
t "a file fits a pattern" "$(ms_until "touch $D/have/one.go" glob)"; rm $D/have/one.go
t "a made folder gets a file" "$(ms_until "touch $D/made/f" mkdir)"; rm $D/made/f
sleep 1.5; a=$(n exists); touch $D/flag; sleep 1.5; b=$(n exists); rm $D/flag; sleep 1; c=$(n exists); sleep 1
t "while the file stays it starts again, after it goes it stops" "$([ $((b-a)) -gt 1 ] && echo again) $([ $(n exists) = $c ] && echo stopped)"
: > $D/atomic; sleep 1; a=$(n changed); echo z > $D/atomic; mv $D/atomic $D/watched; sleep 1; t "a file is replaced by renaming over it" "$([ $(n changed) -gt $a ] && echo started)"
a=$(n changed); echo z >> $D/watched; sleep 1; t "and the new one is watched too" "$([ $(n changed) -gt $a ] && echo started)"
printf '[Path]\nPathExists=/run/pt/other\nUnit=exists.service\n' | unit exists.path; systemctl daemon-reload; sleep 1.5; a=$(n exists); touch $D/other; sleep 1.5; t "a reload changes the path" "$([ $(n exists) -gt $a ] && echo started)"; rm $D/other; sleep 1.5
if pid=$(pgrep -xf '/usr/lib/bsys/bsys manager'); then kill -9 $pid; sleep 1.5; a=$(n exists); touch $D/other; sleep 1.5; t "a new manager after a crash still sees it" "$([ $(n exists) -gt $a ] && echo started)"; rm $D/other; fi
if pgrep -xf '/usr/lib/bsys/bsys manager' >/dev/null; then
  sleep 4; m=/proc/$(pgrep -xf '/usr/lib/bsys/bsys manager')/status; a=$(awk '/^voluntary/ {print $2}' $m); sleep 5; b=$(awk '/^voluntary/ {print $2}' $m)
  if [ $((b - a)) -le 3 ]; then echo "ok   nothing wakes the manager while paths only wait ($((b - a)) times in 5 s)"; else echo "BAD  the manager woke $((b - a)) times in 5 s"; fi
fi
echo "=== end"; sleep 0.5; systemctl poweroff
