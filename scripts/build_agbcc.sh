#!/bin/bash
# Build agbcc's two Thumb compilers (agbcc, old_agbcc) from a copy of the
# unmodified source tree, for scripts/match_functions.py (stage 4 of the
# decompilation, docs/NFSU2_DECOMPILATION.md). Only the compilers are built:
# the game's code is matched with agbcc, and libgcc/libc are not needed.
#
# Under Windows, run it with MSYS2's bash, from anywhere:
#   MSYSTEM=MINGW64 /c/msys64/usr/bin/bash.exe -l "<project>/scripts/build_agbcc.sh"
# The sources are taken from tools/agbcc, or from $AGBCC_SOURCE; the compilers and
# the make logs go to tools/agbcc_build, or to $AGBCC_BUILD, where
# scripts/tool_paths.py looks for them.
set -e
export PATH="/mingw64/bin:/usr/bin:$PATH"
export LC_ALL=C LANG=C
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${AGBCC_SOURCE:-$ROOT/tools/agbcc}"
OUT="${AGBCC_BUILD:-$ROOT/tools/agbcc_build}"

[ -d "$SRC/gcc" ] || { echo "no agbcc source tree at $SRC" >&2; exit 1; }
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
rm -rf "$OUT/gcc" "$OUT/include" "$OUT/ginclude" "$OUT/libc"
cp -r "$SRC/gcc" "$SRC/include" "$SRC/ginclude" "$SRC/libc" "$OUT/"
cd "$OUT"

build() {   # build <make target> <binary>
    make -C gcc clean > /dev/null 2>&1 || true
    make -C gcc $1 -j1 CC=gcc > "build_$2.log" 2>&1 || { tail -20 "build_$2.log" >&2; exit 1; }
    mv "gcc/$2.exe" . 2>/dev/null || mv "gcc/$2" .
}
build old old_agbcc
build "" agbcc
ls -la "$OUT"/*agbcc*
