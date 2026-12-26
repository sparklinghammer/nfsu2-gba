/* rom:0x14E648..0x14E68C -- libgcc's double to unsigned int conversion
 * (__fixunsdfsi), through the software doubles (src/libgcc/dp_bit.c).
 *
 * Built as agbcc's libgcc/Makefile builds each piece of libgcc2: its
 * L_ name defined before include/libgcc/libgcc2.c, preprocessed with
 * -undef and compiled by old_agbcc at -O2 (src/cflags.csv). */
#define L_fixunsdfsi
#include "libgcc/libgcc2.c"
