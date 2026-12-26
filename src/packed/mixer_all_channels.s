/* rom:0x141634..0x1418DC -- mixer 1: every channel of a list mixed at once, run from RAM.
 *
 * Arguments: r0 the list, r1 the buffer, r2 how many samples. Answers the buffer's end. The other
 * registers come back as they were.
 *
 * The game never asks for this mixer (its configuration's mixerKind is always 0), but the
 * cartridge holds it, as the LZ77 stream sMixer1Code. The build assembles this file, packs its
 * 1,004 bytes as the authors' tool did and links the stream (src/packed.csv,
 * scripts/pack_lz77.py). Mixer_Install (sound_tick.c) would unpack it into IWRAM, and
 * Mixer_MixMusic call it once a run.
 *
 * The list: seven words of room, which the routine uses for its own values, then five words a
 * channel: the sample's address, the gain, the position's fraction, the step's fraction and the
 * step's whole part. A gain of 0 is passed over. A gain of 0xFF ends the list, and the word
 * before it is how far back the first channel is from the end of that last entry.
 *
 * It sums all the channels before it cuts the sum to a byte, where mixer 0 cuts each product
 * (specs/NFSU2_AUDIO.md section 47). In order:
 *
 *  1. one sample at a time, until the buffer is on a word;
 *  2. sixteen samples a turn, two sums in a register, four words stored at once;
 *  3. the 4, 8 or 12 samples left in whole words: the same turn, cut short. The routine writes a
 *     branch over one of its own instructions, and a shorter store over .LStore;
 *  4. the last 0 to 3 samples one at a time, then its own instructions put back. Here each read
 *     moves the sample one byte more than the step asks, which the first samples do not.
 *
 * Written by hand in ARM, as the authors did. The additions of a position use the carry: adcs
 * on the fraction, then adcs on the address, which takes the step's whole part and the carry.
 * The assembler warns of mul lr, lr, r4 (its first two registers should differ): it is the
 * cartridge's instruction, and the console's processor gives the product all the same. */

	.syntax unified
	.text
	.arm

	.equ	GAIN_END, 0xFF		/* the gain that ends the list */
	.equ	LIST_FIRST, 0x1C	/* the first channel's place in the list */
	.equ	CHANNEL_BYTES, 20

	/* The seven words of room, from the first channel. */
	.equ	TURNS, -0x1C		/* the turns left in the top byte, over the mask 0x00FF00FF */
	.equ	OUT, -0x18		/* where the next sixteen samples go */
	.equ	TAIL, -0x14		/* the samples after the last whole word */
	.equ	STACK, -0x10		/* the stack pointer, the loop needs its register */
	.equ	WORDS_LEFT, -0x0C	/* the samples left in whole words: 0, 4, 8 or 12 */
	.equ	PATCHED, -0x08		/* the instruction a branch was written over, 0 for none */
	.equ	PATCHED_AT, -0x04	/* and its address */

	/* A channel's words, once the five have been read. */
	.equ	SAMPLE, 0x00 - CHANNEL_BYTES
	.equ	POSITION, 0x08 - CHANNEL_BYTES

	.global	Mixer_MixList
	.type	Mixer_MixList, %function
Mixer_MixList:
	stmfd	sp!, {r1-r12, lr}
	cmp	r2, #0
	beq	.LReturn
	add	r0, r0, #LIST_FIRST

	/* 1. To a word of the buffer. r6 the samples to write, r7 the sum. */
	and	r6, r1, #3
	cmp	r6, #0
	beq	.LOnAWord
	mov	r7, #4
	sub	r6, r7, r6
	cmp	r6, r2
	movgt	r6, r2
	sub	r2, r2, r6
.LHeadSample:
	mov	r7, #0
.LHeadChannel:
	ldr	r3, [r0], #4		/* the sample */
	ldr	r4, [r0], #4		/* the gain */
	ldr	r8, [r0], #4		/* the position's fraction */
	ldr	r9, [r0], #4		/* the step's */
	ldr	r10, [r0], #4		/* and its whole part */
	cmp	r4, #0
	beq	.LHeadChannel
	cmp	r4, #GAIN_END
	beq	.LHeadWrite
	ldrsb	lr, [r3]
	adcs	r8, r8, r9
	adcs	r3, r3, r10
	mlane	r7, lr, r4, r7		/* always: an address is never 0 */
	str	r3, [r0, #SAMPLE]
	str	r8, [r0, #POSITION]
	b	.LHeadChannel
.LHeadWrite:
	mov	r7, r7, lsr #8
	strb	r7, [r1], #1
	sub	r0, r0, r3		/* back to the first channel */
	subs	r6, r6, #1
	bgt	.LHeadSample

	/* 2. Sixteen samples a turn. */
.LOnAWord:
	cmp	r2, #0
	beq	.LReturn
	and	r6, r2, #3
	str	r6, [r0, #TAIL]
	sub	r2, r2, r6
	mov	lr, r2
	mov	r2, r2, lsr #4
	sub	lr, lr, r2, lsl #4
	str	sp, [r0, #STACK]
	str	lr, [r0, #WORDS_LEFT]
	mov	r6, #0
	str	r6, [r0, #PATCHED]
	str	r6, [r0, #PATCHED_AT]
	str	r1, [r0, #OUT]
	sub	r2, r2, #1		/* the turns less one in the top byte, 0x00FF00FF below */
	mov	r2, r2, lsl #24
	add	r2, r2, #0xFF
	add	r2, r2, r2, lsl #16
	str	r2, [r0, #TURNS]
	mov	lr, r2, lsr #24
	and	lr, lr, #0xFF
	cmp	lr, #0xFF		/* no turn at all */
	beq	.LTurnsDone

	/* The sixteen sums, 16 bits each, two a register: r6 samples 0 and 2, r7 1 and 3, r8 4 and 6,
	 * r9 5 and 7, r10 8 and 10, r11 9 and 11, r12 12 and 14, sp 13 and 15. */
.LTurn:
	mov	r6, #0
	mov	r7, #0
	mov	r8, #0
	mov	r9, #0
	mov	r10, #0
	mov	r11, #0
	mov	r12, #0
	mov	sp, #0
	ldr	r3, [r0], #4		/* the sample */
	ldr	r4, [r0], #4		/* the gain */
	ldr	r1, [r0], #4		/* the position's fraction */
	ldr	r5, [r0], #4		/* the step's */
	ldr	r2, [r0], #4		/* and its whole part */
	cmp	r4, #0
	beq	.LTurnNext
.LTurnChannel:
	ldrsb	lr, [r3]		/* sample 0 */
	mlane	r6, lr, r4, r6
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 1 */
	mlane	r7, lr, r4, r7
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 2 */
	mul	lr, lr, r4
	add	r6, r6, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 3 */
	mul	lr, lr, r4
	add	r7, r7, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
.LAfter4:
	ldrsb	lr, [r3]		/* sample 4 */
	mlane	r8, lr, r4, r8
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 5 */
	mlane	r9, lr, r4, r9
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 6 */
	mul	lr, lr, r4
	adds	r8, r8, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 7 */
	mul	lr, lr, r4
	add	r9, r9, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
.LAfter8:
	ldrsb	lr, [r3]		/* sample 8 */
	mlane	r10, lr, r4, r10
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 9 */
	mlane	r11, lr, r4, r11
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 10 */
	mul	lr, lr, r4
	add	r10, r10, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 11 */
	mul	lr, lr, r4
	add	r11, r11, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
.LAfter12:
	ldrsb	lr, [r3]		/* sample 12 */
	mlane	r12, lr, r4, r12
	adds	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 13 */
	mlane	sp, lr, r4, sp
	adcs	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 14 */
	mul	lr, lr, r4
	add	r12, r12, lr, lsl #16
	adds	r1, r1, r5
	adcs	r3, r3, r2
	ldrsb	lr, [r3]		/* sample 15 */
	mul	lr, lr, r4
	add	sp, sp, lr, lsl #16
	adcs	r1, r1, r5
	adcs	r3, r3, r2
.LTurnKeep:
	str	r3, [r0, #SAMPLE]
	str	r1, [r0, #POSITION]
.LTurnNext:
	ldr	r3, [r0], #4
	ldr	r4, [r0], #4
	ldr	r1, [r0], #4
	ldr	r5, [r0], #4
	ldr	r2, [r0], #4
	cmp	r4, #0
	beq	.LTurnNext
	cmp	r4, #GAIN_END
	beq	.LTurnWrite
	b	.LTurnChannel
.LTurnWrite:				/* each sum's high byte, four to a word */
	sub	r0, r0, r3
	ldr	r2, [r0, #TURNS]
	and	r6, r2, r6, lsr #8
	and	r7, r2, r7, lsr #8
	add	r6, r6, r7, lsl #8
	and	r8, r2, r8, lsr #8
	and	r9, r2, r9, lsr #8
	add	r7, r8, r9, lsl #8
	and	r10, r2, r10, lsr #8
	and	r11, r2, r11, lsr #8
	add	r8, r10, r11, lsl #8
	and	r12, r2, r12, lsr #8
	and	sp, r2, sp, lsr #8
	add	r9, r12, sp, lsl #8
	ldr	r1, [r0, #OUT]
.LStore:
	stmia	r1!, {r6-r9}		/* step 3 writes a shorter one here */
	str	r1, [r0, #OUT]
	subs	r2, r2, #0x01000000
	str	r2, [r0, #TURNS]
	bgt	.LTurn
.LTurnsDone:
	ldr	lr, [r0, #WORDS_LEFT]
	cmp	lr, #0
	bne	.LShortTurn

	/* 4. The last samples, as the first ones. */
	ldr	r6, [r0, #TAIL]
	cmp	r6, #0
	beq	.LPutBack
.LTailSample:
	mov	r7, #0
.LTailChannel:
	ldr	r3, [r0], #4
	ldr	r4, [r0], #4
	ldr	r8, [r0], #4
	ldr	r9, [r0], #4
	ldr	r10, [r0], #4
	cmp	r4, #0
	beq	.LTailChannel
	cmp	r4, #GAIN_END
	beq	.LTailWrite
	ldrsb	lr, [r3], #1
	adcs	r8, r8, r9
	adcs	r3, r3, r10
	mlane	r7, lr, r4, r7
	str	r3, [r0, #SAMPLE]
	str	r8, [r0, #POSITION]
	b	.LTailChannel
.LTailWrite:
	mov	r7, r7, lsr #8
	strb	r7, [r1], #1
	sub	r0, r0, r3
	subs	r6, r6, #1
	bgt	.LTailSample

.LPutBack:
	ldr	lr, [r0, #PATCHED]
	cmp	lr, #0
	beq	.LPutStoreBack
	ldr	r12, [r0, #PATCHED_AT]
	str	lr, [r12]
	b	.LPutStoreBack

	/* 3. One more turn for the 4, 8 or 12 samples left in whole words. */
.LShortTurn:
	mov	r2, #0xFF
	add	r2, r2, r2, lsl #16	/* the mask, and no turn after this one */
	mov	r10, pc
.LHere:
	add	r8, pc, #.LCutAt - .LHere - 8	/* the table, in words */
	mov	lr, lr, lsr #2
	add	r6, r8, lr, lsl #2
	ldr	r11, [r6]
	sub	r9, r10, r11		/* the instruction after the last sample wanted */
	ldr	r11, [r6, #.LCutBranch - .LCutAt]
	ldr	r7, [r9]
	str	r11, [r9]		/* a branch to .LTurnKeep over it */
	str	r7, [r0, #PATCHED]
	str	r9, [r0, #PATCHED_AT]
	add	r8, r8, #.LStores - .LCutAt
	add	r6, r8, lr, lsl #2
	ldr	r7, [r6]
	adr	r9, .LStore
	str	r7, [r9]		/* and 1, 2 or 3 words stored */
	mov	lr, #0
	str	lr, [r0, #WORDS_LEFT]
	b	.LTurn

.LPutStoreBack:
	adr	r8, .LStores
	adr	r9, .LStore
	ldr	r7, [r8]
	str	r7, [r9]
	ldr	sp, [r0, #STACK]
.LReturn:
	mov	r0, r1
	ldmfd	sp!, {r1-r12, lr}
	bx	lr

	/* By the words left, 1 to 3: how far before .LHere + 4 the branch goes ... */
.LCutAt:
	.word	0
	.word	.LHere + 4 - .LAfter4
	.word	.LHere + 4 - .LAfter8
	.word	.LHere + 4 - .LAfter12
	/* ... the branch, which reaches .LTurnKeep from there and not from here ... */
.LCutBranch:
	.word	0
	b	. + (.LTurnKeep - .LAfter4)
	b	. + (.LTurnKeep - .LAfter8)
	b	. + (.LTurnKeep - .LAfter12)
	/* ... and the store, the first one for a whole turn. */
.LStores:
	stmia	r1!, {r6-r9}
	str	r6, [r1], #4
	stmia	r1!, {r6-r7}
	stmia	r1!, {r6-r8}
	.size	Mixer_MixList, .-Mixer_MixList
