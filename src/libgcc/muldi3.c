/* rom:0x14E75C..0x14E7CC -- libgcc's 64-bit multiplication (__muldi3),
 * which the game's 64-bit products call (src/game/engine_wide.c among
 * them).
 *
 * Built as agbcc's libgcc/Makefile builds each piece of libgcc2: its
 * L_ name defined before include/libgcc/libgcc2.c, preprocessed with
 * -undef and compiled by old_agbcc at -O2 (src/cflags.csv). */
#define L_muldi3
#include "libgcc/libgcc2.c"
