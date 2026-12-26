/* rom:0x150004..0x150038 -- libgcc's 64-bit logical shift right, which the
 * software doubles call (src/libgcc/dp_bit.c).
 *
 * Built as agbcc's libgcc/Makefile builds each piece of libgcc2: its
 * L_ name defined before include/libgcc/libgcc2.c (agbcc's libgcc2.c
 * unchanged), preprocessed with -undef and compiled by old_agbcc at -O2
 * (src/cflags.csv). */
#define L_lshrdi3
#include "libgcc/libgcc2.c"
