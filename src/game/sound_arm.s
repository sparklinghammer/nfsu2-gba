/* rom:0x141320..0x141584 -- the sound driver's hand-written routines
 * (specs/NFSU2_AUDIO.md section 57): ARM code behind Thumb veneers, each
 * routine on a 16-byte boundary.
 *
 * Driver_StartBothDma, Driver_StartDma1 and Driver_StartDma2 restart
 * direct sound's DMA 1 (0x040000BC, control 0x040000C6) and DMA 2
 * (0x040000C8, control 0x040000D2) from the buffer in r0: each channel is
 * stopped, given its source and started again with 0xB600 (repeat, 32-bit
 * words, sound FIFO timing, enabled). Only the first has a caller. Driver_RestartBothDma
 * does the same for both channels with the source read through
 * gSoundEngine; nothing calls it. The five words after it (0x12345676,
 * 0x00000FFF) are data; the fourth is the mask the routine after them
 * loads. That routine, Mixer_MixChannelInRom, is a second build of mixer
 * 0, not the copy that runs: that one is packed, and its source is
 * src/packed/mixer_one_channel.s. Driver_WaitWhileOnLine and
 * Driver_WaitForLine poll VCOUNT. Runs_WriteWindow, after a bx r3 of its
 * own, writes runs of a byte from (count, value) pairs, cut to a window of
 * 17 bytes; nothing calls it. Two bx r3 stubs call
 * through r3. Kept in assembly: these are hand-written routines, and the
 * cartridge's alignment zeros are written as .align. */

	.syntax unified
	.text

	/* Both direct sound DMAs restarted from the buffer in r0. */
	.thumb
	.global Driver_StartBothDma
	.thumb_func
Driver_StartBothDma:
	bx	pc
	.align	2, 0
	.arm
	stmfd	sp!, {r0-r12}
	mov	r5, #0x04000000		/* the I/O registers */
	mov	r4, #0
	mov	r6, #0xB600		/* repeat, 32-bit, sound FIFO timing, enabled */
	strh	r4, [r5, #0xC6]		/* DMA 1 stopped */
	str	r0, [r5, #0xBC]		/* its source */
	strh	r6, [r5, #0xC6]		/* and started */
	strh	r4, [r5, #0xD2]		/* DMA 2 the same */
	str	r0, [r5, #0xC8]
	strh	r6, [r5, #0xD2]
	ldmfd	sp!, {r0-r12}
	bx	lr
	.size	Driver_StartBothDma, .-Driver_StartBothDma
	.align	4, 0

	/* A call through the function pointer in r3: the driver's own _call_via_r3. */
	.thumb
	.global Driver_CallViaR3
	.thumb_func
Driver_CallViaR3:
	bx	r3			/* a call through r3 */
	.size	Driver_CallViaR3, .-Driver_CallViaR3
	.align	4, 0

	/* DMA 1 alone restarted from the buffer in r0. Nothing calls it. */
	.thumb
	.global Driver_StartDma1
	.thumb_func
Driver_StartDma1:
	bx	pc
	.align	2, 0
	.arm
	stmfd	sp!, {r0-r12}
	mov	r5, #0x04000000
	mov	r4, #0
	mov	r6, #0xB600
	strh	r4, [r5, #0xC6]
	str	r0, [r5, #0xBC]
	strh	r6, [r5, #0xC6]
	ldmfd	sp!, {r0-r12}
	bx	lr
	.size	Driver_StartDma1, .-Driver_StartDma1
	.align	4, 0

	/* DMA 2 alone restarted from the buffer in r0. Nothing calls it. */
	.thumb
	.global Driver_StartDma2
	.thumb_func
Driver_StartDma2:
	bx	pc
	.align	2, 0
	.arm
	stmfd	sp!, {r0-r12}
	mov	r5, #0x04000000
	mov	r4, #0
	mov	r6, #0xB600
	strh	r4, [r5, #0xD2]
	str	r0, [r5, #0xC8]
	strh	r6, [r5, #0xD2]
	ldmfd	sp!, {r0-r12}
	bx	lr
	.size	Driver_StartDma2, .-Driver_StartDma2
	.align	4, 0

	/* rom:0x1413D0 -- direct sound's two DMAs restarted from the engine's buffer handed over
	 * next. No arguments. It opens with the bx pc of a Thumb veneer, but in ARM code: entered at
	 * its label it would jump over the stmfd, and its ldmfd would then take four words too many.
	 * Nothing calls it. */
	.arm
	.global	Driver_RestartBothDma
	.type	Driver_RestartBothDma, %function
Driver_RestartBothDma:
	bx	pc
	stmfd	sp!, {r0-r3}
	ldr	r0, .LEngine
	ldr	r0, [r0]
	ldr	r1, [r0, #8]		/* currentBuffer, 0 or 1 */
	ldr	r0, [r0, r1, lsl #2]	/* buffers[currentBuffer] */
	mov	r2, #0x04000000
	mov	r1, #0
	mov	r3, #0xB600
	strh	r1, [r2, #0xC6]
	str	r0, [r2, #0xBC]
	strh	r3, [r2, #0xC6]
	strh	r1, [r2, #0xD2]
	str	r0, [r2, #0xC8]
	strh	r3, [r2, #0xD2]
	ldmfd	sp!, {r0-r3}
	bx	lr
	.size	Driver_RestartBothDma, .-Driver_RestartBothDma

	.word	0x12345676
	.word	0x12345676
	.word	0x12345676
.LFractionMask:
	.word	0x00000FFF
	.word	0x12345676

	/* rom:0x141428 -- one channel's samples added to the buffer, the copy of mixer 0 that never
	 * runs: r0 the channel, r1 the buffer, r2 how many samples. Its instructions are those of
	 * src/packed/mixer_one_channel.s, where they are explained, but for the mask loaded into r11,
	 * which nothing reads. */
	.global	Mixer_MixChannelInRom
	.type	Mixer_MixChannelInRom, %function
Mixer_MixChannelInRom:
	stmfd	sp!, {r1-r12}
	stmfd	sp!, {r0}
	ldr	r10, [r0, #0x0C]
	tst	r10, r10
	beq	.LMixSilent
	ldr	r9, [r0, #0x18]
	ldr	r3, [r0]
	ldr	r4, [r0, #0x04]
	ldr	r5, [r0, #0x08]
	ldr	r11, .LFractionMask
	ldr	r12, [r0, #0x10]
	ldr	r0, [r0, #0x14]
.LMixTest:
	cmp	r4, r10
	bge	.LMixLoopEnd
.LMixSample:
	mov	r6, r4, asr #12
	add	r4, r4, r5
	ldrsb	r7, [r3, r6]
	ldrsb	r8, [r1]
	mul	r7, r9, r7
	add	r7, r8, r7, asr #8
	strb	r7, [r1], #1
	subs	r2, r2, #1
	bne	.LMixTest
.LMixDone:
	ldmfd	sp!, {r0}
	str	r3, [r0]
	str	r4, [r0, #0x04]
	str	r10, [r0, #0x0C]
	str	r12, [r0, #0x10]
	ldmfd	sp!, {r1-r12}
	bx	lr
.LMixSilent:
	ldmfd	sp!, {r0}
	ldmfd	sp!, {r1-r12}
	bx	lr
.LMixLoopEnd:
	add	r3, r3, r12
	mov	r12, #0
	sub	r4, r4, r10
	mov	r10, r0
	tst	r10, r10
	beq	.LMixDone
	b	.LMixSample
	.size	Mixer_MixChannelInRom, .-Mixer_MixChannelInRom
.LEngine:
	.word	0x030065D0		/* gSoundEngine */

	/* Waits while the screen is drawing the line in r0. Nothing calls it. */
	.thumb
	.global Driver_WaitWhileOnLine
	.thumb_func
Driver_WaitWhileOnLine:
	push	{r0, r1, r5}
	ldr	r5, .LIoBase
.LStillOnLine:
	ldrh	r1, [r5, #0x06]		/* VCOUNT */
	cmp	r1, r0
	beq	.LStillOnLine
	pop	{r0, r1, r5}
	bx	lr
	.size	Driver_WaitWhileOnLine, .-Driver_WaitWhileOnLine

	/* Waits until the screen draws the line in r0. Nothing calls it. */
	.global Driver_WaitForLine
	.thumb_func
Driver_WaitForLine:
	push	{r0, r1, r5}
	ldr	r5, .LIoBase
.LNotYetOnLine:
	ldrh	r1, [r5, #0x06]
	cmp	r1, r0
	bne	.LNotYetOnLine
	pop	{r0, r1, r5}
	bx	lr
.LIoBase:
	.word	0x04000000
	.size	Driver_WaitForLine, .-Driver_WaitForLine

	bx	r3			/* into the ARM routine below */
	.align	2, 0

	/* rom:0x1414F0 -- a line unpacked from its runs, cut to a window of 17 bytes: r0 the (count,
	 * value) pairs, r1 where the line's first byte in the window goes, r2 where the window starts
	 * in the line. A count of 0 ends the runs; a value of 0 is passed over, the bytes under it
	 * kept. Nothing calls it. */
	.arm
	.global	Runs_WriteWindow
	.type	Runs_WriteWindow, %function
Runs_WriteWindow:
	stmfd	sp!, {r0-r12}
	mov	r11, #0
	mov	r5, #0
	mov	r8, r2
	add	r8, r2, #17
	ldrb	r3, [r0], #1
.LRunNext:
	cmp	r3, r11
	beq	.LRunsDone
	ldrb	r4, [r0], #1
	cmp	r4, r11
	beq	.LRunSkip
	add	r6, r5, r3
	cmp	r2, r6
	bge	.LRunSkip
	cmp	r2, r5
	blt	.LRunInside
	sub	r7, r2, r5
	add	r1, r1, r7
	sub	r3, r3, r7
	mov	r5, r2
.LRunInside:
	cmp	r6, r8
	blt	.LRunWrite
	sub	r10, r6, r8
	sub	r3, r3, r10
.LRunWrite:
	mov	r9, r3
.LRunByte:
	strb	r4, [r1], #1
	subs	r9, r9, #1
	bne	.LRunByte
	sub	r1, r1, r3
.LRunSkip:
	add	r1, r1, r3
	add	r5, r5, r3
	cmp	r5, r8
	bge	.LRunsDone
	ldrb	r3, [r0], #1
	b	.LRunNext
.LRunsDone:
	ldmfd	sp!, {r0-r12}
	bx	lr
	.size	Runs_WriteWindow, .-Runs_WriteWindow
