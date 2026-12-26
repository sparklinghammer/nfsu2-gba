/* rom:0x14E644..0x14E648 -- libgcc's __div0, the routine the
 * divisions call for a divisor of 0: it returns at once.
 *
 * Kept in assembly, as libgcc writes it: its L_ name defined before
 * include/libgcc/lib1thumb.asm (agbcc's, unchanged), preprocessed with
 * -undef as assembler-with-cpp and assembled, as agbcc's libgcc/Makefile
 * builds it (scripts/match_functions.py). */
#define L_dvmd_tls
#include "libgcc/lib1thumb.asm"
