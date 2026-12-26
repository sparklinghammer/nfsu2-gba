/* rom:0x14E85C..0x14E91C -- libgcc's unsigned remainder (__umodsi3);
 * a divisor of 0 calls __div0.
 *
 * Kept in assembly, as libgcc writes it: its L_ name defined before
 * include/libgcc/lib1thumb.asm (agbcc's, unchanged), preprocessed with
 * -undef as assembler-with-cpp and assembled, as agbcc's libgcc/Makefile
 * builds it (scripts/match_functions.py). */
#define L_umodsi3
#include "libgcc/lib1thumb.asm"
