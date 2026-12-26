/* rom:0x14E140..0x14E17C -- libgcc's fifteen indirect-call thunks,
 * _call_via_r0 to _call_via_lr (bx rN; nop): agbcc calls a function
 * pointer through the one of its register. The runtime layer's first
 * routines.
 *
 * Kept in assembly, as libgcc writes it: its L_ name defined before
 * include/libgcc/lib1thumb.asm (agbcc's, unchanged), preprocessed with
 * -undef as assembler-with-cpp and assembled, as agbcc's libgcc/Makefile
 * builds it (scripts/match_functions.py). */
#define L_call_via_rX
#include "libgcc/lib1thumb.asm"
