/* rom:0x14158C..0x141634 -- mixer 0: one channel's samples added to the buffer, run from RAM.
 *
 * Arguments: r0 the channel (struct SoundChannel, sound_driver.h), r1 the buffer, r2 how many
 * samples, above 0. Every register comes back as it was.
 *
 * This is the mixer the game uses. The cartridge holds it as an LZ77 stream, sMixer0Code: the
 * build assembles this file, packs its 160 bytes as the authors' tool did and links the stream
 * (src/packed.csv, scripts/pack_lz77.py). Mixer_Install (sound_tick.c) unpacks it into the
 * sound's work buffer in IWRAM, 0x03005B10, and keeps its address in gSoundEngine->mixer;
 * Mixer_MixMusic calls it there once a channel, Mixer_MixEffects once an effect.
 *
 * Each sample is the channel's byte at its position, times the gain, over 256, added to the
 * buffer's byte. Nothing stops the sum at 127: it wraps (specs/NFSU2_AUDIO.md section 37). At
 * the end the channel goes back to its loop, or stops when it has none.
 *
 * sound_arm.s holds the same routine unpacked, Mixer_MixChannelInRom, one instruction apart; nothing
 * calls it. Written by hand in ARM, as the authors did. */

	.syntax unified
	.text
	.arm

	.equ	SAMPLE, 0x00		/* struct SoundChannel: where the samples are */
	.equ	POSITION, 0x04		/* the position among them, 12 bits of fraction */
	.equ	STEP, 0x08		/* added for each sample written */
	.equ	END, 0x0C		/* the position's limit; 0, the channel is silent */
	.equ	LOOP_START, 0x10	/* added to SAMPLE at the first limit */
	.equ	LOOP_END, 0x14		/* the limit from then on; 0, no loop */
	.equ	GAIN, 0x18

/* r0 the limit after a loop, r1 the buffer, r2 the samples left, r3 the samples, r4 the position,
 * r5 the step, r6 to r8 the sample being made, r9 the gain, r10 the limit, r12 the loop's start. */
	.global	Mixer_MixChannel
	.type	Mixer_MixChannel, %function
Mixer_MixChannel:
	stmfd	sp!, {r1-r12}
	stmfd	sp!, {r0}
	ldr	r10, [r0, #END]
	tst	r10, r10
	beq	.LSilent
	ldr	r9, [r0, #GAIN]
	ldr	r3, [r0, #SAMPLE]
	ldr	r4, [r0, #POSITION]
	ldr	r5, [r0, #STEP]
	mvn	r11, #0			/* never read: the copy in the cartridge loads a mask here */
	ldr	r12, [r0, #LOOP_START]
	ldr	r0, [r0, #LOOP_END]
.LNext:
	cmp	r4, r10
	bge	.LAtTheEnd
.LMix:
	mov	r6, r4, asr #12		/* the position's whole part */
	add	r4, r4, r5
	ldrsb	r7, [r3, r6]
	ldrsb	r8, [r1]
	mul	r7, r9, r7
	add	r7, r8, r7, asr #8
	strb	r7, [r1], #1
	subs	r2, r2, #1
	bne	.LNext
.LDone:					/* the channel kept where the mixing stopped */
	ldmfd	sp!, {r0}
	str	r3, [r0, #SAMPLE]
	str	r4, [r0, #POSITION]
	str	r10, [r0, #END]
	str	r12, [r0, #LOOP_START]
	ldmfd	sp!, {r1-r12}
	bx	lr
.LSilent:
	ldmfd	sp!, {r0}
	ldmfd	sp!, {r1-r12}
	bx	lr
.LAtTheEnd:				/* on to the loop: from now on SAMPLE is its start */
	add	r3, r3, r12
	mov	r12, #0
	sub	r4, r4, r10
	mov	r10, r0
	tst	r10, r10
	beq	.LDone			/* no loop: END is 0, silent from now on */
	b	.LMix
	.size	Mixer_MixChannel, .-Mixer_MixChannel
