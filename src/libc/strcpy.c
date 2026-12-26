/* rom:0x1500EC..0x150138 -- newlib's strcpy: a word at a time while both
 * pointers are aligned and no byte of the word is zero, then bytes. The
 * cartridge's last function; the game's own byte copy is util.c's
 * Text_Copy.
 *
 * Built as agbcc's libc/Makefile builds its newlib: its preprocessor
 * macros (include/libc/newlib_build.h), newlib's source unchanged
 * (include/libc/string/strcpy.c), -undef, and old_agbcc at -O2 with
 * -fno-builtin (src/cflags.csv). */
#include "libc/newlib_build.h"
#include "libc/string/strcpy.c"
