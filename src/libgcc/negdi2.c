/* rom:0x14E7CC..0x14E7E4 -- libgcc's 64-bit negation (__negdi2), called
 * for a unary minus on a 64-bit value (src/game/engine_wide.c).
 *
 * Built as agbcc's libgcc/Makefile builds each piece of libgcc2: its
 * L_ name defined before include/libgcc/libgcc2.c, preprocessed with
 * -undef and compiled by old_agbcc at -O2 (src/cflags.csv). */
#define L_negdi2
#include "libgcc/libgcc2.c"
