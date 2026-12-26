#!/bin/bash
# Build one small static Linux program: Blood emits LLVM IR, clang and lld link it against musl.
# usage: build/link.sh OUT FOLDER ENTRY
# Needs blood 0.0.22, clang, lld and musl-dev.
set -eu
out=$(realpath -m "$1"); dir=$(realpath "$2"); entry=$3
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
(cd "$dir" && blood build "$entry" --emit ir -o "$w/ir")
cflags=$(sed -n 's/^cflags: //p' "$w/ir/MANIFEST.txt" | sed 's/-fPIC/-fno-pic/')
# Without the runtime's crash reporter: it costs seven system calls per start, and a crash of
# these programs is seen by whoever started them.
sed -i '/^@llvm.global_ctors = /d' "$w"/ir/*.ll
# Blood's block cache maps 2 MiB before the first allocation. Settle it as BLOOD_RT_NOCACHE=1 would,
# so blocks are malloc's.
# Blood 0.0.23 emits the same 512 bytes as a zeroed byte array. The flags
# still occupy the first eight bytes. Restore the word initializer before setting them.
if [[ $(blood --version) == "blood 0.0.23 "* ]]; then
  sed -i "s/^@__blood_rt_tls = hidden thread_local(initialexec) global \[512 x i8\] zeroinitializer, align 16$/@__blood_rt_tls = hidden thread_local(initialexec) global { i64, [63 x i64] } { i64 4294967296, [63 x i64] zeroinitializer }, align 16/" "$w"/ir/*-rt.ll
fi
grep -q '^@__blood_rt_tls = .*{ i64 4294967296, ' "$w"/ir/*-rt.ll || { echo "the runtime's thread state moved; check link.sh" >&2; exit 1; }
sed -i '/^@__blood_rt_tls = /s/{ i64 4294967296, /{ i64 6979321856, /' "$w"/ir/*-rt.ll
python3 "$(dirname "$0")/small.py" "$w/ir" $([ "$(basename "$dir")" = src ] || echo all)
mkdir "$w/o"
ls "$w"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang -c '"$cflags"' -flto=full "$1" -o "$2/$(basename "$1").o"' _ {} "$w/o"
m=${MUSL:-/usr/lib/x86_64-linux-musl}
join() { # OUT OBJECTS AND WORDS...
  local to=$1; shift
  clang -O2 -march=x86-64-v3 -flto=full -Wl,-mllvm,-enable-machine-outliner=always -fuse-ld=lld -static -nostdlib -Wl,--gc-sections -Wl,--icf=all -Wl,-O2 -Wl,--build-id=none \
    -Wl,-z,norelro -Wl,-z,noseparate-code "$m/crt1.o" "$m/crti.o" "$@" "$m/libc.a" "$(clang --print-libgcc-file-name)" "$m/crtn.o" -o "$to"
}
join "$w/plain" "$w"/o/*.o -Wl,--lto-obj-path="$w/all.o"
# Once more, without compiling, with the functions that a running machine needs side by side.
# build/order.txt has their names, and build/order.py finds them out.
order=()
if [ "$(basename "$dir")" = src ]; then
  # What the linker took out of several functions (OUTLINED_FUNCTION) lies behind the first that needs it.
  objdump -d --no-show-raw-insn --no-addresses "$w/plain" | python3 -c '
import re, sys
real, parts, now = {}, {}, None
for l in sys.stdin:
    if m := re.match(r"<(.+)>:$", l):
        now = m[1]
        real.setdefault(re.sub(r"_[0-9a-f]{24,}$", "", re.sub(r"\$[0-9a-f]{32}(?=\$|$)", "", now)), []).append(now)
    elif now and (m := re.search(r"<(OUTLINED_FUNCTION_\d+)>", l)): parts.setdefault(now, []).append(m[1])
done = set()
def put(n):
    if n in done: return
    done.add(n); print(n)
    for o in parts.get(n, []): put(o)
for l in open(sys.argv[1]):
    for n in real.get(l.strip(), []): put(n)
' "$(dirname "$0")/order.txt" > "$w/order"
  order=(-Wl,--symbol-ordering-file="$w/order" -Wl,--no-warn-symbol-ordering)
fi
join "$out" "$w/all.o" "${order[@]}" ${STRIP--Wl,-s}
