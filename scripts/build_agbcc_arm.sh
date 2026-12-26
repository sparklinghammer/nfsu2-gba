#!/bin/bash
# Build agbcc's ARM compiler (agbcc_arm) from a copy of the unmodified
# source tree, the way agbcc's own build.sh does (configure --target=arm-elf,
# make cc1), for the ARM routines written in C (docs/NFSU2_DECOMPILATION.md,
# seventy-fourth batch). The Thumb compilers built by scripts/build_agbcc.sh
# are left in place: this script adds agbcc_arm beside them.
#
# Under Windows, run it with MSYS2's bash, from anywhere:
#   MSYSTEM=MINGW64 /c/msys64/usr/bin/bash.exe -l "<project>/scripts/build_agbcc_arm.sh"
# The sources are taken from tools/agbcc, or from $AGBCC_SOURCE; the compiler and
# the configure and make logs go to tools/agbcc_build, or to $AGBCC_BUILD.
set -e
export PATH="/mingw64/bin:/usr/bin:$PATH"
export LC_ALL=C LANG=C
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${AGBCC_SOURCE:-$ROOT/tools/agbcc}"
OUT="${AGBCC_BUILD:-$ROOT/tools/agbcc_build}"

[ -d "$SRC/gcc_arm" ] || { echo "no agbcc source tree at $SRC" >&2; exit 1; }
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
WORK="$OUT/arm"
rm -rf "$WORK"
mkdir -p "$WORK"
cp -r "$SRC/gcc_arm" "$SRC/libiberty" "$SRC/include" "$WORK/"
cp "$SRC/config.if" "$SRC/config.sub" "$SRC/install.sh" "$WORK/"
cd "$WORK/gcc_arm"
rm -f config.status config.cache
CC=gcc ./configure --target=arm-elf --host=i386-linux-gnu > "$OUT/configure_agbcc_arm.log" 2>&1
make cc1 CC=gcc > "$OUT/build_agbcc_arm.log" 2>&1 || { tail -20 "$OUT/build_agbcc_arm.log" >&2; exit 1; }
if [ -f cc1.exe ]; then cp cc1.exe "$OUT/agbcc_arm.exe"; else cp cc1 "$OUT/agbcc_arm"; fi
ls -la "$OUT"/*agbcc*
