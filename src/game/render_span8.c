/* rom:0x14DFB0..0x14E0DC -- a textured span of the ARM renderer written two
 * texels at a time. ARM C, compiled as render_reciprocal.c is
 * (src/cflags.csv); the body is inline assembly.
 *
 * The cartridge's routine is an asm statement in a C function: its three
 * operands come in sl, lr and ip, the registers left by a clobber list of
 * r0 to r9, and the compiler's frame saves r4 to r9, sl and lr only. The
 * body also uses sl and r11 (fp), which it does not declare: r11 is a
 * register agbcc_arm never gives to a variable. Its pool of five addresses
 * sits inside it, in an order of its own. */
#include "global.h"
#include "render.h"

/* rom:0x14DFB0 -- count texels of texture written to dest, a byte each.
 * Video memory takes no byte writes, so an odd dest starts with a halfword
 * read back, the texels then go in pairs, and an odd last one is merged
 * with the byte after it.
 *
 * r0 is the texel's address, r1 the destination, r8 the count. The
 * fractions of u and v are kept in the top bytes of r4 and r6 and stepped
 * by r3 and r5: the carry of u's goes into the address with its whole step
 * (r2: du plus dv rows), the carry of v's adds one row (r7). */
void Render_DrawSpan8(const u8 *texture, u8 *dest, s32 count)
{
    asm("mov r0, %0\n"
        "mov r9, %1\n"
        "mov r8, %2\n"
        "ldr r1, .Lspan8_u\n"
        "ldr r1, [r1]\n"
        "ldr r2, .Lspan8_v\n"
        "ldr r2, [r2]\n"
        "ldr r7, .Lspan8_shift\n"
        "ldr r7, [r7]\n"
        "mov r4, r2, asr #8\n"              /* the texel at (u, v) */
        "add r0, r0, r4, lsl r7\n"
        "add r0, r0, r1, asr #8\n"
        "mov r4, r1, lsl #24\n"             /* the fractions */
        "mov r6, r2, lsl #24\n"
        "ldr r1, .Lspan8_du\n"
        "ldr r1, [r1]\n"
        "ldr r2, .Lspan8_dv\n"
        "ldr r2, [r2]\n"
        "mov r3, r1, lsl #24\n"             /* the fractions' steps */
        "mov r5, r2, lsl #24\n"
        "mov r1, r1, asr #8\n"
        "mov r2, r2, asr #8\n"
        "add r2, r1, r2, lsl r7\n"          /* the whole step */
        "mov r1, #1\n"
        "mov r7, r1, lsl r7\n"              /* a row */
        "mov r1, r9\n"
        "tst r1, #1\n"
        "beq .Lspan8_even\n"
        "bic r1, r1, #1\n"                  /* an odd start: the byte before it kept */
        "ldrh r9, [r1]\n"
        "and r9, r9, #0xFF\n"
        "ldrb r10, [r0]\n"
        "orr r9, r9, r10, lsl #8\n"
        "strh r9, [r1], #2\n"
        "adds r4, r4, r3\n"
        "adc r0, r0, r2\n"
        "adds r6, r6, r5\n"
        "addcs r0, r0, r7\n"
        "subs r8, r8, #1\n"
        "beq .Lspan8_end\n"
        ".Lspan8_even:\n"
        "movs r11, r8, lsr #1\n"            /* the pairs */
        "beq .Lspan8_last\n"
        ".Lspan8_pair:\n"
        "ldrb r9, [r0]\n"
        "adds r4, r4, r3\n"
        "adc r0, r0, r2\n"
        "adds r6, r6, r5\n"
        "addcs r0, r0, r7\n"
        "ldrb r10, [r0]\n"
        "adds r4, r4, r3\n"
        "adc r0, r0, r2\n"
        "adds r6, r6, r5\n"
        "addcs r0, r0, r7\n"
        "orr r9, r9, r10, lsl #8\n"
        "strh r9, [r1], #2\n"
        "subs r11, r11, #1\n"
        "bne .Lspan8_pair\n"
        ".Lspan8_last:\n"
        "ands r8, r8, #1\n"
        "beq .Lspan8_end\n"
        "ldrb r9, [r0]\n"                   /* one left: the byte after it kept */
        "ldrh r10, [r1]\n"
        "and r10, r10, #0xFF00\n"
        "orr r9, r9, r10\n"
        "strh r9, [r1]\n"
        "b .Lspan8_end\n"
        ".Lspan8_shift: .word gTextureRowShift\n"
        ".Lspan8_u:     .word gSpanU\n"
        ".Lspan8_v:     .word gSpanV\n"
        ".Lspan8_du:    .word gSpanDu\n"
        ".Lspan8_dv:    .word gSpanDv\n"
        ".Lspan8_end:\n"
        :
        : "r" (texture), "r" (dest), "r" (count)
        : "r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9");
}
