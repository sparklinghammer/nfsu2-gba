/* rom:0x137CE0..0x1381E8 -- a music channel's row applied: its note started, then its effect, one
 * of ProTracker's sixteen.
 *
 * Arguments: r0 the row's cell (note low, note high, instrument, volume column, effect, value), r1
 * the channel. No answer. Player_DecodeRow calls it for each channel of the row.
 *
 * A note with an instrument starts the sample from its record; a rest that names one changes the
 * sample only; a tone portamento keeps the old note and sets its goal. The effect then goes
 * through the jump table at 0x08137F0C: arpeggio, portamentos, vibrato, volume slide, jumps, the
 * extended set by the value's high half, and the tempo (specs/NFSU2_AUDIO.md sections 73 to 82).
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/sound_apply_08137CE0.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            cell, row
 *   r1            record, period, player, note, index, depth
 *   r2            high, low, player
 *   r3            player
 *   r4            instrument
 *   r5            channel
 *   r6            value
 *   r8            effect
 *   r12           note */

	.syntax unified
	.text
	.thumb
	.global Effect_ApplyRow
	.type	Effect_ApplyRow, %function
	.thumb_func
Effect_ApplyRow:

	/* rom:0x137CE0 -- the row's cell (note low, note high, instrument, volume column,
	 * effect, value) applied to `channel`. */
	/* 378: void Effect_ApplyRow(const u8 *cell, struct SoundChannel *channel) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	adds	r5, r1, #0
	/* 380: u32 instrument = cell[2]; */
	ldrb	r4, [r0, #2]

	/* the low byte read on its own, then the note from its high byte: the cartridge loads
	 * the low byte first (0x08137CEE) and keeps the note in ip from the shifted high byte on
	 * (0x08137CF4) */
	/* 396: low = cell[0]; */
	ldrb	r2, [r0]
	/* 397: note = cell[1] << 8; */
	ldrb	r1, [r0, #1]
	lsls	r1, r1, #8
	mov	r12, r1
	/* 398: note |= low; */
	orrs	r1, r2
	mov	r12, r1

	/* matching: the mask is a 16-bit operation. The cartridge loads REST into r2 and copies
	 * it into r1 before the and (0x08137CFA, 0x08137CFC), and copies it from r2 again for
	 * the tone portamento's test (0x08137D1A): agbcc's load of a 16-bit constant, where a
	 * 32-bit mask uses the loaded register itself */
	/* 404: note = (u16)(note & REST); */
	ldr	r2, .L08137E54		/* =0x1ff */
	adds	r1, r2, #0
	mov	r3, r12
	ands	r3, r1
	mov	r12, r3
	/* 405: effect = cell[4]; */
	ldrb	r7, [r0, #4]
	mov	r8, r7
	/* 406: value = cell[5]; */
	ldrb	r6, [r0, #5]
	/* 407: channel->gainMemory = cell[3]; */
	adds	r1, r5, #0
	adds	r1, #0x8c
	ldrb	r0, [r0, #3]
	str	r0, [r1]
	/* 408: if ((effect & 15) == EFFECT_TONE_PORTAMENTO) */
	movs	r0, #0xf
	ands	r0, r7
	cmp	r0, #3
	bne	.L08137D46

	/* the note is the slide's target, not a new note */
	/* 411: if (note != REST) */
	adds	r1, r2, #0
	cmp	r12, r1
	beq	.L08137D26
	/* 412: channel->portamentoNote = note; */
	adds	r0, r5, #0
	adds	r0, #0x64
	strh	r3, [r0]
.L08137D26:
	/* 413: note = REST; */
	mov	r12, r1
	/* 414: if (instrument != 0) */
	cmp	r4, #0
	beq	.L08137D44
	/* 415: channel->gain = gSoundEngine->instruments[instrument - 1].startGain; */
	ldr	r0, .L08137E58		/* =gSoundEngine */
	ldr	r0, [r0]
	ldr	r1, .L08137E5C		/* =0x179c */
	adds	r0, r0, r1
	ldr	r1, [r0]
	lsls	r0, r4, #1
	adds	r0, r0, r4
	lsls	r0, r0, #2
	adds	r0, r0, r1
	subs	r0, #0xc
	ldrh	r0, [r0, #4]
	str	r0, [r5, #0x18]
.L08137D44:
	/* 416: instrument = 0; */
	movs	r4, #0
.L08137D46:
	/* 418: channel->tickEffect = NO_EFFECT; */
	movs	r0, #1
	rsbs	r0, r0, #0
	str	r0, [r5, #0x48]
	/* 419: channel->vibratoOffset = 0; */
	adds	r0, r5, #0
	adds	r0, #0x54
	movs	r2, #0
	mov	r9, r2
	mov	r3, r9
	strh	r3, [r0]
	mov	r10, r0

	/* matching: a test of the effect whose body is dead. The cartridge copies the effect
	 * into a low register here and compares nothing (mov r7, r8 at 0x08137D5A): the reload
	 * of a comparison removed after registers were handed out. Which comparison stood there,
	 * and what its body set, is not known */
	/* 425: if (effect != 0) */
	mov	r7, r8
	/* 428: if (note != REST) */
	ldr	r0, .L08137E54		/* =0x1ff */
	cmp	r12, r0
	bne	.L08137D64
	b	.L08137E9E
.L08137D64:
	/* 432: if (instrument != 0) */
	adds	r7, r5, #0
	adds	r7, #0x40
	cmp	r4, #0
	beq	.L08137D88

	/* decremented in place, as the cartridge's subs r4, #1 (0x08137D6C, and 0x08137EA2 for a
	 * rest) */
	/* 436: instrument--; */
	subs	r4, #1
	/* 437: channel->effect = instrument; */
	strh	r4, [r7]
	/* 438: channel->gain = gSoundEngine->instruments[channel->effect].startGain; */
	ldr	r1, .L08137E58		/* =gSoundEngine */
	ldr	r0, [r1]
	ldrh	r1, [r7]
	ldr	r2, .L08137E5C		/* =0x179c */
	adds	r0, r0, r2
	ldr	r2, [r0]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	adds	r0, r0, r2
	ldrh	r0, [r0, #4]
	str	r0, [r5, #0x18]
.L08137D88:
	/* 440: record = &gSoundEngine->instruments[channel->effect]; */
	ldr	r4, .L08137E58		/* =gSoundEngine */
	ldr	r3, [r4]
	ldr	r0, .L08137E5C		/* =0x179c */
	adds	r1, r3, r0
	ldrh	r2, [r7]
	lsls	r0, r2, #1
	adds	r0, r0, r2
	lsls	r0, r0, #2
	ldr	r1, [r1]
	adds	r1, r1, r0
	/* 441: channel->sample = (const s8 *)gSoundEngine->samples[channel->effect]; */
	lsls	r2, r2, #2
	movs	r7, #0xbd
	lsls	r7, r7, #5
	adds	r3, r3, r7
	adds	r3, r3, r2
	ldr	r0, [r3]
	str	r0, [r5]
	/* 442: channel->end = 0; */
	mov	r0, r9
	str	r0, [r5, #0xc]
	/* 443: channel->loopEnd = 0; */
	str	r0, [r5, #0x14]
	/* 444: if (record->sampleBytes != 0) */
	ldrh	r0, [r1]
	cmp	r0, #0
	beq	.L08137DBA
	/* 445: channel->end = record->sampleBytes << 12; */
	lsls	r0, r0, #0xc
	str	r0, [r5, #0xc]
.L08137DBA:
	/* 446: channel->loopStart = record->loopStart; */
	ldrh	r0, [r1, #6]
	str	r0, [r5, #0x10]
	/* 447: if (record->loopLength != 0) */
	ldrh	r0, [r1, #8]
	cmp	r0, #0
	beq	.L08137DC8
	/* 448: channel->loopEnd = record->loopLength << 12; */
	lsls	r0, r0, #0xc
	str	r0, [r5, #0x14]
.L08137DC8:
	/* 449: channel->loopStart = record->loopStart; */
	ldrh	r0, [r1, #6]
	str	r0, [r5, #0x10]
	/* 450: channel->fineTune = record->fineTune; */
	ldrh	r0, [r1, #2]
	adds	r2, r5, #0
	adds	r2, #0x44
	strh	r0, [r2]
	/* 451: channel->semitones = record->semitones; */
	ldrh	r0, [r1, #0xa]
	strh	r0, [r5, #0x3c]
	/* 452: channel->pitch = note; */
	adds	r0, r5, #0
	adds	r0, #0x46
	mov	r1, r12
	strh	r1, [r0]
	/* 453: channel->position = 0; */
	mov	r3, r9
	str	r3, [r5, #4]
	/* 454: channel->looping = 0; */
	adds	r0, #0x36
	strh	r3, [r0]
	/* 455: if (effect != EFFECT_TONE_PORTAMENTO) */
	mov	r7, r8
	cmp	r7, #3
	beq	.L08137DF2
	/* 456: channel->slide = 0; */
	adds	r0, #4
	str	r3, [r0]
.L08137DF2:
	/* 457: channel->vibrato = 0; */
	adds	r0, r5, #0
	adds	r0, #0x84
	mov	r1, r9
	str	r1, [r0]
	/* 458: channel->slideMemory = 0; */
	adds	r0, #4
	str	r1, [r0]
	/* 459: channel->vibratoOffset = 0; */
	mov	r3, r10
	strh	r1, [r3]
	/* 460: if (gSoundPlayer->mode != 0) */
	ldr	r0, .L08137E60		/* =gSoundPlayer */
	ldr	r0, [r0]
	ldr	r0, [r0, #4]
	cmp	r0, #0
	beq	.L08137E80

	/* mode B: the step from the period table, or the note table */
	/* 463: if (channel->portamentoOffset != 0 || channel->fineTune != 0) */
	adds	r3, r5, #0
	adds	r3, #0x5e
	movs	r7, #0
	ldrsh	r0, [r3, r7]
	cmp	r0, #0
	bne	.L08137E20
	movs	r1, #0
	ldrsh	r0, [r2, r1]
	cmp	r0, #0
	beq	.L08137E68
.L08137E20:
	/* 465: s32 period = channel->portamentoOffset +
	 * gSoundEngine->periodTable[channel->fineTune + note]; */
	ldr	r1, [r4]
	movs	r7, #0
	ldrsh	r0, [r2, r7]
	add	r0, r12
	ldr	r1, [r1, #0x2c]
	lsls	r0, r0, #1
	adds	r0, r0, r1
	movs	r2, #0
	ldrsh	r1, [r3, r2]
	ldrh	r0, [r0]
	adds	r1, r1, r0
	/* 468: period *= 2; */
	lsls	r1, r1, #1
	/* 469: if (period == 0) */
	cmp	r1, #0
	bne	.L08137E3E
	/* 470: period = 1; */
	movs	r1, #1
.L08137E3E:
	/* 471: channel->step = Div(AMIGA_CLOCK, period); */
	ldr	r0, .L08137E64		/* =0x6c3e1d */
	bl	Div
	str	r0, [r5, #8]
	/* 472: channel->step = Div(channel->step << 12, gSoundEngine->mixRate); */
	lsls	r0, r0, #0xc
	ldr	r1, [r4]
	ldr	r1, [r1, #0x48]
	bl	Div
	str	r0, [r5, #8]
	/* 473: the block's end */
	b	.L08137E8E
.L08137E54:	.4byte	0x000001FF
.L08137E58:	.4byte	gSoundEngine
.L08137E5C:	.4byte	0x0000179C
.L08137E60:	.4byte	gSoundPlayer
.L08137E64:	.4byte	0x006C3E1D
.L08137E68:
	/* 476: channel->step = gSoundEngine->noteTable[note]; */
	ldr	r3, .L08137E7C		/* =gSoundEngine */
	ldr	r0, [r3]
	ldr	r1, [r0, #0x28]
	mov	r4, r12
	lsls	r0, r4, #2
	adds	r0, r0, r1
	ldr	r0, [r0]
	str	r0, [r5, #8]
	/* 478: the block's end */
	b	.L08137E8E
	.2byte	0x0000			/* padding */
.L08137E7C:	.4byte	gSoundEngine
.L08137E80:
	/* 481: Driver_SetModeAPitch(channel); */
	adds	r0, r5, #0
	bl	Driver_SetModeAPitch
	/* 482: channel->portamentoTarget = 0; */
	adds	r0, r5, #0
	adds	r0, #0x94
	mov	r7, r9
	str	r7, [r0]
.L08137E8E:
	/* 484: if (effect != EFFECT_TONE_PORTAMENTO) */
	mov	r0, r8
	cmp	r0, #3
	beq	.L08137EDA
	/* 485: channel->portamentoOffset = 0; */
	adds	r1, r5, #0
	adds	r1, #0x5e
	movs	r0, #0
	strh	r0, [r1]
	/* 486: the block's end */
	b	.L08137EDA
.L08137E9E:
	/* 487: else if (instrument != 0) */
	cmp	r4, #0
	beq	.L08137EDA

	/* a rest that names an instrument changes the sample only */
	/* 490: instrument--; */
	subs	r4, #1
	/* 491: channel->effect = instrument; */
	adds	r3, r5, #0
	adds	r3, #0x40
	strh	r4, [r3]
	/* 492: channel->sample = (const s8 *)gSoundEngine->samples[channel->effect]; */
	ldr	r0, .L08137F00		/* =gSoundEngine */
	ldr	r2, [r0]
	ldrh	r1, [r3]
	lsls	r1, r1, #2
	movs	r4, #0xbd
	lsls	r4, r4, #5
	adds	r0, r2, r4
	adds	r0, r0, r1
	ldr	r0, [r0]
	str	r0, [r5]
	/* 493: channel->gain = gSoundEngine->instruments[channel->effect].startGain; */
	ldrh	r1, [r3]
	ldr	r7, .L08137F04		/* =0x179c */
	adds	r2, r2, r7
	ldr	r2, [r2]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	adds	r0, r0, r2
	ldrh	r0, [r0, #4]
	str	r0, [r5, #0x18]
	/* 494: channel->looping = 0; */
	adds	r0, r5, #0
	adds	r0, #0x7c
	mov	r1, r9
	strh	r1, [r0]
.L08137EDA:
	/* 497: channel->arpeggio1 = 0; */
	adds	r0, r5, #0
	adds	r0, #0x50
	movs	r1, #0
	strh	r1, [r0]
	/* 498: channel->arpeggio2 = 0; */
	adds	r2, r5, #0
	adds	r2, #0x52
	strh	r1, [r2]
	/* 499: switch (effect) */
	adds	r3, r0, #0
	adds	r4, r2, #0
	mov	r2, r8
	cmp	r2, #0xf
	bls	.L08137EF4
	b	.L081381CE
.L08137EF4:
	lsls	r0, r2, #2
	ldr	r1, .L08137F08		/* the jump table */
	adds	r0, r0, r1
	ldr	r0, [r0]
	mov	pc, r0
	.2byte	0x0000			/* padding */
.L08137F00:	.4byte	gSoundEngine
.L08137F04:	.4byte	0x0000179C
.L08137F08:	.4byte	.L08137F0C
.L08137F0C:			/* where the jump goes, by its index */
	.4byte	.L08137F4C
	.4byte	.L08137F60
	.4byte	.L08137F84
	.4byte	.L08137FB8
	.4byte	.L0813803E
	.4byte	.L08138070
	.4byte	.L0813807C
	.4byte	.L081381CE
	.4byte	.L081381CE
	.4byte	.L081381CE
	.4byte	.L08138088
	.4byte	.L0813809E
	.4byte	.L081380DA
	.4byte	.L081380DE
	.4byte	.L0813810C
	.4byte	.L08138178
.L08137F4C:
	/* 502: high = value >> 4; */
	lsrs	r2, r6, #4
	/* 503: value &= 15; */
	movs	r0, #0xf
	ands	r6, r0
	/* 504: channel->tickEffect = effect; */
	mov	r7, r8
	str	r7, [r5, #0x48]
	/* 505: channel->arpeggio1 = high << 3; */
	lsls	r0, r2, #3
	strh	r0, [r3]
	/* 506: channel->arpeggio2 = value << 3; */
	lsls	r0, r6, #3
	strh	r0, [r4]
	/* 507: break; */
	b	.L081381CE
.L08137F60:

	/* the cartridge copies r6 into r2 before the case's first store (0x08137F60; 0x08137F84
	 * and 0x08137FB8 in the next two cases) */
	/* 514: high = value; */
	adds	r2, r6, #0
	/* 515: channel->tickEffect = effect; */
	mov	r0, r8
	str	r0, [r5, #0x48]
	/* 516: player = gSoundPlayer; */
	ldr	r0, .L08137F74		/* =gSoundPlayer */
	ldr	r1, [r0]
	/* 517: if (player->mode != 0) */
	ldr	r0, [r1, #4]
	cmp	r0, #0
	beq	.L08137F78
	/* 519: channel->portamentoStep = -high; */
	rsbs	r0, r2, #0
	/* 520: break; */
	b	.L08137FFA
.L08137F74:	.4byte	gSoundPlayer
.L08137F78:
	/* 522: Effect_SlidePitchUp(player->volumeTick, channel, high); */
	movs	r3, #0x38
	ldrsh	r0, [r1, r3]
	adds	r1, r5, #0
	bl	Effect_SlidePitchUp
	/* 525: return; */
	b	.L08137FAA
.L08137F84:
	/* 531: high = value; */
	adds	r2, r6, #0
	/* 532: channel->tickEffect = effect; */
	mov	r4, r8
	str	r4, [r5, #0x48]
	/* 533: player = gSoundPlayer; */
	ldr	r0, .L08137F9C		/* =gSoundPlayer */
	ldr	r1, [r0]
	/* 534: if (player->mode != 0) */
	ldr	r0, [r1, #4]
	cmp	r0, #0
	beq	.L08137FA0
	/* 536: channel->portamentoStep = high; */
	adds	r0, r5, #0
	adds	r0, #0x62
	strh	r2, [r0]
	/* 537: break; */
	b	.L081381CE
.L08137F9C:	.4byte	gSoundPlayer
.L08137FA0:
	/* 539: Effect_SlidePitchDown(player->volumeTick, channel, high); */
	movs	r7, #0x38
	ldrsh	r0, [r1, r7]
	adds	r1, r5, #0
	bl	Effect_SlidePitchDown
.L08137FAA:
	/* 540: Driver_RecomputeStep(channel); */
	adds	r0, r5, #0
	bl	Driver_RecomputeStep
	/* 541: Channel_RestoreGain(channel); */
	adds	r0, r5, #0
	bl	Channel_RestoreGain
	/* 542: return; */
	b	.L081381D4
.L08137FB8:
	/* 546: high = value; */
	adds	r2, r6, #0
	/* 547: channel->tickEffect = effect; */
	mov	r0, r8
	str	r0, [r5, #0x48]
	/* 548: if (high != 0) */
	cmp	r2, #0
	beq	.L08137FC8
	/* 549: channel->portamentoSpeed = high; */
	adds	r0, r5, #0
	adds	r0, #0x60
	strh	r2, [r0]
.L08137FC8:
	/* 550: if (gSoundPlayer->mode != 0) */
	ldr	r0, .L08137FF0		/* =gSoundPlayer */
	ldr	r0, [r0]
	ldr	r0, [r0, #4]
	cmp	r0, #0
	beq	.L08138008
	/* 552: if (channel->portamentoNote != channel->pitch) */
	adds	r0, r5, #0
	adds	r0, #0x64
	movs	r2, #0
	ldrsh	r1, [r0, r2]
	subs	r0, #0x1e
	ldrh	r0, [r0]
	cmp	r1, r0
	beq	.L08138002
	/* 554: if (channel->portamentoNote > channel->pitch) */
	cmp	r1, r0
	ble	.L08137FF4
	/* 555: channel->portamentoStep = -channel->portamentoSpeed; */
	adds	r0, r5, #0
	adds	r0, #0x60
	ldrh	r0, [r0]
	rsbs	r0, r0, #0
	b	.L08137FFA
.L08137FF0:	.4byte	gSoundPlayer
.L08137FF4:
	/* 557: channel->portamentoStep = channel->portamentoSpeed; */
	adds	r0, r5, #0
	adds	r0, #0x60
	ldrh	r0, [r0]
.L08137FFA:
	adds	r1, r5, #0
	adds	r1, #0x62
	strh	r0, [r1]
	/* 558: the block's end */
	b	.L081381CE
.L08138002:
	/* 561: channel->portamentoStep = 0; */
	adds	r1, r5, #0
	adds	r1, #0x62
	/* 563: the block's end */
	b	.L0813806A
.L08138008:

	/* mode A: the target as Driver_SetModeAPitch composes a pitch */
	/* 567: s32 note = channel->semitones - 1; */
	movs	r3, #0x3c
	ldrsh	r0, [r5, r3]
	subs	r1, r0, #1
	/* 578: row = note + channel->portamentoNote - 1; */
	adds	r0, r5, #0
	adds	r0, #0x64
	movs	r4, #0
	ldrsh	r0, [r0, r4]
	adds	r0, r1, r0
	subs	r0, #1

	/* matching: the target is stored by the statement that composes it: the cartridge
	 * computes its address (0x0813801A) before the row's truncation (lsls 16, lsrs 10 at
	 * 0x0813801E). The row is set again inside the expression: as a cast alone its
	 * truncation is folded into the 16-bit result's */
	/* 584: channel->portamentoTarget = index = MODE_A_TOP - (row = (u16)row << 6) -
	 * (channel->fineTune >> 1); */
	adds	r2, r5, #0
	adds	r2, #0x94
	lsls	r0, r0, #0x10
	lsrs	r0, r0, #0xa
	movs	r7, #0xee
	lsls	r7, r7, #5
	adds	r1, r7, #0
	subs	r1, r1, r0
	adds	r0, r5, #0
	adds	r0, #0x44
	ldrh	r0, [r0]
	lsls	r0, r0, #0x10
	asrs	r0, r0, #0x11
	subs	r1, r1, r0
	lsls	r1, r1, #0x10
	lsrs	r1, r1, #0x10
	str	r1, [r2]
	/* 586: break; */
	b	.L081381CE
.L0813803E:
	/* 594: high = value >> 4; */
	lsrs	r2, r6, #4
	/* 595: depth = value & 15; */
	movs	r1, #0xf
	ands	r1, r6
	/* 596: channel->tickEffect = effect; */
	mov	r0, r8
	str	r0, [r5, #0x48]
	/* 597: if (high != 0) */
	cmp	r2, #0
	beq	.L08138052
	/* 598: channel->vibratoSpeed = high; */
	adds	r0, r5, #0
	adds	r0, #0x58
	strh	r2, [r0]
.L08138052:
	/* 599: if (depth != 0) */
	cmp	r1, #0
	beq	.L0813805C
	/* 600: channel->vibratoDepth = depth; */
	adds	r0, r5, #0
	adds	r0, #0x56
	strh	r1, [r0]
.L0813805C:
	/* 601: if (high != 0 || depth != 0) */
	cmp	r2, #0
	bne	.L08138066
	cmp	r1, #0
	bne	.L08138066
	b	.L081381CE
.L08138066:
	/* 602: channel->vibratoPosition = 0; */
	adds	r1, r5, #0
	adds	r1, #0x5a
.L0813806A:
	movs	r0, #0
	strh	r0, [r1]
	/* 603: break; */
	b	.L081381CE
.L08138070:
	/* 606: high = value >> 4; */
	lsrs	r2, r6, #4
	/* 607: value &= 15; */
	movs	r0, #0xf
	ands	r6, r0
	/* 608: channel->tickEffect = effect; */
	mov	r1, r8
	str	r1, [r5, #0x48]
	/* 611: break; */
	b	.L08138092
.L0813807C:
	/* 613: high = value >> 4; */
	lsrs	r2, r6, #4
	/* 614: value &= 15; */
	movs	r0, #0xf
	ands	r6, r0
	/* 615: channel->tickEffect = effect; */
	mov	r3, r8
	str	r3, [r5, #0x48]
	/* 618: break; */
	b	.L08138092
.L08138088:
	/* 620: high = value >> 4; */
	lsrs	r2, r6, #4
	/* 621: value &= 15; */
	movs	r0, #0xf
	ands	r6, r0
	/* 622: channel->tickEffect = effect; */
	mov	r4, r8
	str	r4, [r5, #0x48]
.L08138092:
	/* 623: channel->volumeUp = high; */
	adds	r0, r5, #0
	adds	r0, #0x4c
	strh	r2, [r0]
	/* 624: channel->volumeDown = value; */
	adds	r0, #2
	strh	r6, [r0]
	/* 625: break; */
	b	.L081381CE
.L0813809E:
	/* 628: struct SoundPlayer *player = gSoundPlayer; */
	ldr	r0, .L081380B4		/* =gSoundPlayer */
	ldr	r1, [r0]
	/* 630: if (player->leaveLoop != 0) */
	ldr	r0, [r1, #0xc]
	cmp	r0, #0
	beq	.L081380B8
	/* 632: player->row = player->patternRows; */
	ldr	r0, [r1, #8]
	str	r0, [r1, #0x40]
	/* 633: player->leaveLoop = 0; */
	movs	r0, #0
	str	r0, [r1, #0xc]
	/* 634: the block's end */
	b	.L081381CE
	.2byte	0x0000			/* padding */
.L081380B4:	.4byte	gSoundPlayer
.L081380B8:
	/* 635: else if (gSoundEngine->secondPlaying) */
	ldr	r0, .L081380CC		/* =gSoundEngine */
	ldr	r0, [r0]
	adds	r0, #0x54
	ldrb	r0, [r0]
	cmp	r0, #0
	beq	.L081380D0
	/* 637: Player2_End(); */
	bl	Player2_End
	/* 638: the block's end */
	b	.L081381CE
	.2byte	0x0000			/* padding */
.L081380CC:	.4byte	gSoundEngine
.L081380D0:
	/* 641: player->orderIndex = value - 1; */
	subs	r0, r6, #1
	str	r0, [r1, #0x44]
	/* 642: player->row = player->patternRows; */
	ldr	r0, [r1, #8]
	str	r0, [r1, #0x40]
	/* 644: break; */
	b	.L081381CE
.L081380DA:
	/* 647: channel->gain = value; */
	str	r6, [r5, #0x18]
	/* 648: break; */
	b	.L081381CE
.L081380DE:
	/* 651: struct SoundPlayer *player = gSoundPlayer; */
	ldr	r4, .L08138108		/* =gSoundPlayer */
	ldr	r2, [r4]
	/* 653: if (player->patternBroken == 0) */
	adds	r0, r2, #0
	adds	r0, #0x4c
	ldrb	r3, [r0]
	cmp	r3, #0
	bne	.L081381CE
	/* 655: player->row = value; */
	str	r6, [r2, #0x40]
	/* 656: if (++player->orderIndex >= (u32)player->module->orderCount) */
	ldr	r0, [r2, #0x44]
	adds	r0, #1
	str	r0, [r2, #0x44]
	ldr	r1, [r2]
	ldr	r1, [r1, #0x34]
	cmp	r0, r1
	blo	.L081380FE
	/* 657: player->orderIndex = 0; */
	str	r3, [r2, #0x44]
.L081380FE:
	/* 658: gSoundPlayer->patternBroken = 1; */
	ldr	r0, [r4]
	adds	r0, #0x4c
	movs	r1, #1
	strb	r1, [r0]
	/* 660: break; */
	b	.L081381CE
.L08138108:	.4byte	gSoundPlayer
.L0813810C:

	/* all sixteen kinds listed: the compiler balances its tree of tests over the sixteen,
	 * rooted at 0x70 with 0x30, 0x50 and 0x60 under it, and only the tests between empty
	 * cases go (cmp r0, #112 at 0x08138110 first, as the cartridge) */
	/* 667: switch (value & 0xF0) */
	movs	r0, #0xf0
	ands	r0, r6
	cmp	r0, #0x70
	beq	.L081381CE
	cmp	r0, #0x70
	bhi	.L081381CE
	cmp	r0, #0x30
	beq	.L081381CE
	cmp	r0, #0x30
	bls	.L081381CE
	cmp	r0, #0x50
	beq	.L081381CE
	cmp	r0, #0x50
	bls	.L081381CE
	cmp	r0, #0x60
	bne	.L081381CE
	/* 682: if ((value & 15) == 0) */
	movs	r0, #0xf
	ands	r0, r6
	cmp	r0, #0
	bne	.L08138148
	/* 684: channel->loopRow = gSoundPlayer->row - 1; */
	ldr	r0, .L08138144		/* =gSoundPlayer */
	ldr	r0, [r0]
	ldr	r0, [r0, #0x40]
	subs	r0, #1
	adds	r1, r5, #0
	adds	r1, #0x78
	strh	r0, [r1]
	/* 685: the block's end */
	b	.L081381CE
.L08138144:	.4byte	gSoundPlayer
.L08138148:
	/* 688: if (channel->loopCount != 0) */
	adds	r0, r5, #0
	adds	r0, #0x7a
	ldrh	r2, [r0]
	adds	r1, r0, #0
	cmp	r2, #0
	beq	.L0813815A
	/* 689: channel->loopCount--; */
	subs	r0, r2, #1
	strh	r0, [r1]
	b	.L08138160
.L0813815A:
	/* 691: channel->loopCount = value & 15; */
	movs	r0, #0xf
	ands	r6, r0
	strh	r6, [r1]
.L08138160:
	/* 692: if (channel->loopCount != 0) */
	ldrh	r0, [r1]
	cmp	r0, #0
	beq	.L081381CE
	/* 693: gSoundPlayer->row = channel->loopRow; */
	ldr	r0, .L08138174		/* =gSoundPlayer */
	ldr	r1, [r0]
	adds	r0, r5, #0
	adds	r0, #0x78
	ldrh	r0, [r0]
	str	r0, [r1, #0x40]
	/* 715: break; */
	b	.L081381CE
.L08138174:	.4byte	gSoundPlayer
.L08138178:
	/* 718: struct SoundPlayer *player = gSoundPlayer; */
	ldr	r0, .L08138190		/* =gSoundPlayer */
	ldr	r3, [r0]
	/* 720: if (player->tempoFixed == 0) */
	movs	r7, #0x18
	ldrsh	r1, [r3, r7]
	adds	r7, r0, #0
	cmp	r1, #0
	bne	.L081381CE
	/* 727: if (parameter <= MAX_SPEED) */
	adds	r0, r6, #0
	cmp	r0, #0x1f
	bgt	.L08138194
	/* 728: player->speed = parameter; */
	str	r0, [r3, #0x14]
	b	.L08138196
.L08138190:	.4byte	gSoundPlayer
.L08138194:
	/* 730: player->tempo = parameter; */
	str	r0, [r3, #0x3c]
.L08138196:
	/* 731: gSoundPlayer->rowDivisor = Div((gSoundPlayer->tempo * 50) << 16, 125) >> 16; */
	ldr	r0, [r7]
	ldr	r1, [r0, #0x3c]
	movs	r0, #0x32
	muls	r0, r1, r0
	lsls	r0, r0, #0x10
	movs	r1, #0x7d
	bl	Div
	adds	r1, r0, #0
	ldr	r2, [r7]
	asrs	r1, r1, #0x10
	str	r1, [r2, #0x1c]
	/* 732: gSoundPlayer->rowLength = Div(gSoundPlayer->speed * gSoundEngine->mixRate,
	 * gSoundPlayer->rowDivisor); */
	ldr	r4, .L081381E4		/* =gSoundEngine */
	ldr	r0, [r4]
	ldr	r2, [r2, #0x14]
	ldr	r0, [r0, #0x48]
	muls	r0, r2, r0
	bl	Div
	ldr	r1, [r7]
	str	r0, [r1, #0x24]
	/* 734: gSoundPlayer->tickLength = Div(gSoundEngine->mixRate, gSoundPlayer->rowDivisor); */
	ldr	r0, [r4]
	ldr	r0, [r0, #0x48]
	ldr	r1, [r1, #0x1c]
	bl	Div
	ldr	r1, [r7]
	str	r0, [r1, #0x30]
.L081381CE:
	/* 740: Channel_RestoreGain(channel); */
	adds	r0, r5, #0
	bl	Channel_RestoreGain
.L081381D4:
	/* 741: the function's end */
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r0}
	bx	r0
	.2byte	0x0000			/* padding */
.L081381E4:	.4byte	gSoundEngine
	.size	Effect_ApplyRow, .-Effect_ApplyRow
