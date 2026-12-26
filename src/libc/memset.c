/* rom:0x150098..0x1500EC -- newlib's memset: a word at a time while the
 * pointer is aligned and at least 16 bytes remain, then bytes.
 *
 * Built as agbcc's libc/Makefile builds its newlib: its preprocessor
 * macros (include/libc/newlib_build.h), newlib's source unchanged
 * (include/libc/string/memset.c), -undef, and old_agbcc at -O2 with
 * -fno-builtin (src/cflags.csv). */
#include "libc/newlib_build.h"
#include "libc/string/memset.c"
