/* rom:0x148F7C..0x149060 -- the engine's small ARM library, copied to
 * IWRAM as one block of 0xE4 bytes by engine_calls.c's Iwram_InstallCode and
 * called there through pointers (specs/NFSU2_MODEL_FORMAT.md section 8ce):
 * Iwram_Divide is the division every DIVIDE(n, d) of the game goes
 * through ([0x030066F4], the remainder stored through r2), Iwram_Copy32
 * and Iwram_Fill32 move or set memory 32 bytes at a time ([0x03006700],
 * [0x030066FC]). Hand-written; kept in assembly with its two slips: the
 * divisor's sign taken from the numerator (rsblt r1, r0), and the early
 * return of the copy and the fill for fewer than 32 bytes, which leaves
 * the seven registers they pushed on the stack. */

	.syntax unified
	.text
	.arm

/* The game's signed division, run in IWRAM: r0 the numerator, r1 the
 * divisor, r2 where the remainder goes. Answers the quotient, by shifts and subtractions, its sign the operands'. */
	.global Iwram_Divide
	.type	Iwram_Divide, %function
Iwram_Divide:
	stmfd	sp!, {r1-r8}
	mov	r6, r0
	mov	r7, r1
	mov	r8, r2
	eor	r2, r0, r1		/* the quotient's sign */
	cmp	r0, #0
	rsblt	r0, r0, #0
	cmp	r1, #0
	rsblt	r1, r0, #0		/* sic: r0, not r1 */
	mov	r3, #1
.LDivideShift:
	cmp	r1, #0x80000000
	cmpcc	r1, r0
	movcc	r1, r1, lsl #1
	movcc	r3, r3, lsl #1
	bcc	.LDivideShift
	mov	r4, #0
.LDivideSubtract:
	cmp	r0, r1
	subcs	r0, r0, r1
	addcs	r4, r4, r3
	movs	r3, r3, lsr #1
	movne	r1, r1, lsr #1
	bne	.LDivideSubtract
	mul	r7, r4, r7
	sub	r6, r6, r7		/* the remainder: numerator - quotient * divisor */
	str	r6, [r8]
	cmp	r2, #0
	rsblt	r4, r4, #0
	mov	r0, r4
	ldmfd	sp!, {r1-r8}
	bx	lr
	.size	Iwram_Divide, .-Iwram_Divide

/* Memory copied 32 bytes at a time, run in IWRAM: r0 the destination,
 * r1 the source, r2 the bytes (a rest under 32 is left out). */
	.global Iwram_Copy32
	.type	Iwram_Copy32, %function
Iwram_Copy32:
	stmfd	sp!, {r4-r10}
	mov	r2, r2, lsr #5
	cmp	r2, #0
	bxeq	lr			/* sic: r4-r10 left on the stack */
.LCopyRun:
	ldmia	r1!, {r3-r10}
	stmia	r0!, {r3-r10}
	subs	r2, r2, #1
	bne	.LCopyRun
	ldmfd	sp!, {r4-r10}
	bx	lr
	.size	Iwram_Copy32, .-Iwram_Copy32

/* Memory filled 32 bytes at a time, run in IWRAM: r0 the destination,
 * r1 the word to repeat, r2 the bytes. */
	.global Iwram_Fill32
	.type	Iwram_Fill32, %function
Iwram_Fill32:
	stmfd	sp!, {r4-r10}
	mov	r2, r2, lsr #5
	cmp	r2, #0
	bxeq	lr			/* sic: r4-r10 left on the stack */
	mov	r3, r1
	mov	r4, r1
	mov	r5, r1
	mov	r6, r1
	mov	r7, r1
	mov	r8, r1
	mov	r9, r1
	mov	r10, r1
.LFillRun:
	stmia	r0!, {r3-r10}
	subs	r2, r2, #1
	bne	.LFillRun
	ldmfd	sp!, {r4-r10}
	bx	lr
	.size	Iwram_Fill32, .-Iwram_Fill32
