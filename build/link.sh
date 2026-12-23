#!/bin/bash
# Build one small static Linux program: Blood emits LLVM IR, clang and lld link it against musl.
# usage: build/link.sh OUT FOLDER ENTRY
# Needs blood 0.0.19, clang, lld and musl-dev.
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
grep -q '^@__blood_rt_tls = .*{ i64 4294967296, ' "$w"/ir/*-rt.ll || { echo "the runtime's thread state moved; check link.sh" >&2; exit 1; }
sed -i '/^@__blood_rt_tls = /s/{ i64 4294967296, /{ i64 6979321856, /' "$w"/ir/*-rt.ll
mkdir "$w/o"
ls "$w"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang -c '"$cflags"' -flto=full "$1" -o "$2/$(basename "$1").o"' _ {} "$w/o"
m=${MUSL:-/usr/lib/x86_64-linux-musl}
clang -O2 -march=x86-64-v3 -flto=full -fuse-ld=lld -static -nostdlib -Wl,--gc-sections -Wl,-O2 ${STRIP--Wl,-s} -Wl,--build-id=none \
  -Wl,-z,norelro -Wl,-z,noseparate-code "$m/crt1.o" "$m/crti.o" "$w"/o/*.o "$m/libc.a" "$(clang --print-libgcc-file-name)" "$m/crtn.o" -o "$out"
