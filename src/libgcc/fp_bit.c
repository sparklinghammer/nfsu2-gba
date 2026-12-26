/* rom:0x14F6B8..0x150004 -- libgcc's software floats (fp-bit), the
 * single-precision twin of src/libgcc/dp_bit.c, with the widening to a
 * double at its end.
 *
 * Built exactly as agbcc's libgcc/Makefile builds fp-bit.o: the two lines
 * below put before include/libgcc/fp-bit.c, preprocessed with -undef and
 * compiled by old_agbcc at -O2 (src/cflags.csv). makenan()'s static NaN
 * lives at 0x03000028, after the doubles' (src/sections.csv). */
#define FLOAT
#define FLOAT_BIT_ORDER_MISMATCH
#include "libgcc/fp-bit.c"
