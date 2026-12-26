/* rom:0x14E5B0..0x14E644 -- libgcc's signed division (__divsi3),
 * shift and subtract, four bits a step; a divisor of 0 calls __div0.
 *
 * Kept in assembly, as libgcc writes it: its L_ name defined before
 * include/libgcc/lib1thumb.asm (agbcc's, unchanged), preprocessed with
 * -undef as assembler-with-cpp and assembled, as agbcc's libgcc/Makefile
 * builds it (scripts/match_functions.py). */
#define L_divsi3
#include "libgcc/lib1thumb.asm"
