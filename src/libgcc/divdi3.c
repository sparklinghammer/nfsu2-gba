/* rom:0x14E17C..0x14E5B0 -- libgcc's 64-bit signed division (__divdi3),
 * through its static __udivmoddi4, which counts leading zeros with the
 * table __clz_tab.
 *
 * Built as agbcc's libgcc/Makefile builds each piece of libgcc2: its
 * L_ name defined before include/libgcc/libgcc2.c, preprocessed with
 * -undef and compiled by old_agbcc at -O2 (src/cflags.csv). The
 * static const __clz_tab (256 bytes, .rodata) is where the cartridge
 * keeps it among its data, at 0x0877B734 (src/sections.csv). */
#define L_divdi3
#include "libgcc/libgcc2.c"
