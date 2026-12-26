/* rom:0x150038..0x150098 -- newlib's memcpy: a word at a time while both
 * pointers are aligned and at least 16 bytes remain, then bytes.
 *
 * Built as agbcc's libc/Makefile builds its newlib: its preprocessor
 * macros (include/libc/newlib_build.h), newlib's source unchanged
 * (include/libc/string/memcpy.c), -undef, and old_agbcc at -O2 with
 * -fno-builtin (src/cflags.csv). */
#include "libc/newlib_build.h"
#include "libc/string/memcpy.c"
