/* rom:0x14E91C..0x14F6B8 -- libgcc's software doubles (dp-bit): packing and
 * unpacking, add, subtract, multiply, divide, the comparisons, the
 * conversions to and from int, negation, and the narrowing to a float.
 *
 * Built exactly as agbcc's libgcc/Makefile builds dp-bit.o: the two lines
 * below put before fp-bit's source (include/libgcc/fp-bit.c, agbcc's
 * libgcc/fp-bit-base.c unchanged), preprocessed with -undef and compiled
 * by old_agbcc at -O2 without the game's options (src/cflags.csv). The
 * NaN that makenan() keeps in a static lives at 0x03000010
 * (src/sections.csv). Every function lands where the cartridge has it, in
 * the source's order (docs/NFSU2_DECOMPILATION.md, hundred-and-fifty-fourth
 * batch). */
#define FLOAT_BIT_ORDER_MISMATCH
#define FLOAT_WORD_ORDER_MISMATCH
#include "libgcc/fp-bit.c"
