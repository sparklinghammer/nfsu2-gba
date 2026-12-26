/* rom:0x136D3C..0x13711C -- the music mixed into the next half of the sound buffer.
 *
 * Arguments: r0 the buffer, r1 the first channel, r2 the last, left out. No answer. Driver_Tick
 * (sound_tick.c) calls it, for the music's channels with mixer 0, for the effects' as well with
 * mixer 1.
 *
 * The half is cut into runs that end at the next row or at the next tick of the effects: each run
 * decodes a row (Player_DecodeRow) or ticks the effects (Player_TickEffects) when its countdown is
 * out, then mixes the channels. Mixer 0 is called once a channel through gSoundEngine, the gain
 * scaled by the music's volume, the master gain and the fade; mixer 1 is called once a run on a
 * list of records (sample, gain, position, step) built at the bottom of the frame, and the
 * channels' positions move on here. The mixers themselves are the two LZ77 streams after
 * syscall_lz77.s, unpacked to IWRAM (specs/NFSU2_AUDIO.md section 37).
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/sound_driver_08135CC8.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r1            end
 *   r2            gain
 *   r4            channel
 *   r6            run
 *   r7            i
 *   r8            record
 *   r9            used
 *   [sp, #0x240]  first
 *   [sp, #0x244]  count
 *   [sp, #0x248]  done
 *   [sp, #0x24C]  out
 *   [sp, #0x250]  position
 *   [sp, #0x254]  last
 *   [sp, #0x258]  list
 *   [sp, #0x25C]  saved */

	.syntax unified
	.text
	.thumb
	.global Mixer_MixMusic
	.type	Mixer_MixMusic, %function
	.thumb_func
Mixer_MixMusic:

	/* rom:0x136D3C -- the music mixed into the next half, in runs that end at the next row
	 * or the next effects tick: each run decodes a row or ticks the effects when their
	 * countdown is out, then mixes the channels from `first`. With mixer 0 the mixer is
	 * called once a channel, its gain scaled by the music volume, the master gain and the
	 * fade; with mixer 1 each channel adds a record (sample, gain, position, step) to a list
	 * the mixer reads once for the run, and the channels' positions move on here (spec
	 * section 37). */
	/* 152: void Mixer_MixMusic(s8 *buffer, s32 first, s32 count) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	ldr	r4, .L08136DD0		/* =0xfffffda0 */
	add	sp, r4
	str	r1, [sp, #0x240]	/* first */
	str	r2, [sp, #0x244]	/* count */
	/* 173: gSoundMixedRuns++; */
	ldr	r2, .L08136DD4		/* =gSoundMixedRuns */
	ldr	r1, [r2]
	adds	r1, #1
	str	r1, [r2]
	/* 174: list = records; */
	mov	r1, sp
	str	r1, [sp, #0x258]	/* list */
	/* 175: position = 0; */
	movs	r2, #0
	str	r2, [sp, #0x250]	/* position */
	/* 176: out = buffer; */
	str	r0, [sp, #0x24c]	/* out */
	/* 177: done = 0; */
	movs	r3, #0
	str	r3, [sp, #0x248]	/* done */
	/* 178: while (done < gSoundEngine->bufferLength) */
	ldr	r2, .L08136DD8		/* =gSoundEngine */
	ldr	r0, [r2]
	ldr	r5, .L08136DDC		/* =0x1bd0 */
	adds	r0, r0, r5
	ldr	r0, [r0]
	ldr	r1, .L08136DE0		/* =gSoundPlayer */
	cmp	r3, r0
	blt	.L08136D76
	b	.L081370DE
.L08136D76:
	/* 180: if (gSoundEngine->musicPlaying != 0) */
	ldr	r2, [r2]
	ldr	r3, .L08136DE4		/* =0x1bbc */
	adds	r0, r2, r3
	movs	r5, #0
	ldrsh	r0, [r0, r5]
	cmp	r0, #0
	beq	.L08136DE8
	/* 182: if (gSoundPlayer->rowCountdown == 0) */
	ldr	r4, .L08136DE0		/* =gSoundPlayer */
	ldr	r0, [r4]
	ldr	r0, [r0, #0x20]
	cmp	r0, #0
	bne	.L08136D98
	/* 184: Player_DecodeRow(); */
	bl	Player_DecodeRow
	/* 185: gSoundPlayer->rowCountdown = gSoundPlayer->rowLength; */
	ldr	r1, [r4]
	ldr	r0, [r1, #0x24]
	str	r0, [r1, #0x20]
.L08136D98:
	/* 187: if (gSoundPlayer->tickCountdown == 0) */
	ldr	r0, [r4]
	ldr	r0, [r0, #0x2c]
	cmp	r0, #0
	bne	.L08136DAA
	/* 189: Player_TickEffects(); */
	bl	Player_TickEffects
	/* 190: gSoundPlayer->tickCountdown = gSoundPlayer->tickLength; */
	ldr	r1, [r4]
	ldr	r0, [r1, #0x30]
	str	r0, [r1, #0x2c]
.L08136DAA:
	/* 192: if (gSoundPlayer->rowCountdown < gSoundPlayer->tickCountdown) */
	ldr	r0, [r4]
	ldr	r1, [r0, #0x20]
	ldr	r6, [r0, #0x2c]
	cmp	r1, r6
	bge	.L08136DB6
	/* 193: run = gSoundPlayer->rowCountdown; */
	adds	r6, r1, #0
.L08136DB6:
	/* 196: if (position + run > gSoundEngine->bufferLength) */
	ldr	r0, [sp, #0x250]	/* position */
	adds	r2, r0, r6
	ldr	r1, .L08136DD8		/* =gSoundEngine */
	ldr	r0, [r1]
	ldr	r3, .L08136DDC		/* =0x1bd0 */
	adds	r0, r0, r3
	ldr	r0, [r0]
	adds	r1, r4, #0
	cmp	r2, r0
	ble	.L08136DEE
	ldr	r5, [sp, #0x250]	/* position */
	/* 197: run = gSoundEngine->bufferLength - position; */
	subs	r6, r0, r5
	/* 198: the block's end */
	b	.L08136DEE
.L08136DD0:	.4byte	0xFFFFFDA0
.L08136DD4:	.4byte	gSoundMixedRuns
.L08136DD8:	.4byte	gSoundEngine
.L08136DDC:	.4byte	0x00001BD0
.L08136DE0:	.4byte	gSoundPlayer
.L08136DE4:	.4byte	0x00001BBC
.L08136DE8:
	/* 200: run = gSoundEngine->bufferLength; */
	ldr	r3, .L08136E98		/* =0x1bd0 */
	adds	r0, r2, r3
	ldr	r6, [r0]
.L08136DEE:
	/* 201: used = MIX_LIST_FIRST; */
	movs	r5, #7
	mov	r9, r5
	/* 202: if (first < gSoundPlayer->channelCount) */
	ldr	r1, [r1]
	ldr	r2, .L08136E9C		/* =0xb9c */
	adds	r0, r1, r2
	ldr	r2, [r0]
	ldr	r3, [sp, #0x240]	/* first */
	cmp	r3, r2
	blt	.L08136E02
	b	.L081370A8
.L08136E02:
	/* 204: channel = &gSoundPlayer->channels[first]; */
	movs	r0, #0x98
	muls	r0, r3, r0
	adds	r0, #0x54
	adds	r4, r1, r0
	/* 205: last = count; */
	ldr	r5, [sp, #0x244]	/* count */
	str	r5, [sp, #0x254]	/* last */
	/* 206: if (first + count > gSoundPlayer->channelCount) */
	adds	r0, r3, r5
	cmp	r0, r2
	ble	.L08136E1E
	/* 207: last = gSoundPlayer->musicChannels - first; */
	ldr	r2, .L08136EA0		/* =0xb94 */
	adds	r0, r1, r2
	ldr	r0, [r0]
	subs	r0, r0, r3
	str	r0, [sp, #0x254]	/* last */
.L08136E1E:

	/* matching: the channel is stepped before the counter, as the cartridge's loop tail
	 * reads (adds r4, #152, then adds r7, #1) here and in the loop below */
	/* 212: for (i = first; i < last; channel++, i++) */
	ldr	r7, [sp, #0x240]	/* first */
	ldr	r3, [sp, #0x254]	/* last */
	cmp	r7, r3
	blt	.L08136E28
	b	.L08136FA8
.L08136E28:
	movs	r5, #0
	mov	r10, r5
	ldr	r0, [sp, #0x258]	/* list */
	adds	r0, #0x1c
	mov	r8, r0
.L08136E32:
	/* 214: if (channel->sample == NULL) */
	ldr	r2, [r4]
	cmp	r2, #0
	bne	.L08136E3A
	b	.L08136F9C
.L08136E3A:
	/* 216: if (gSoundEngine->mixerKind == 0) */
	ldr	r1, .L08136EA4		/* =gSoundEngine */
	mov	r12, r1
	ldr	r3, [r1]
	ldr	r5, .L08136EA8		/* =0x1bf4 */
	adds	r0, r3, r5
	ldr	r1, [r0]
	cmp	r1, #0
	bne	.L08136EB4
	/* 218: if (channel->end <= 2) */
	ldr	r0, [r4, #0xc]
	cmp	r0, #2
	bhi	.L08136E52
	b	.L08136F9C
.L08136E52:
	/* 220: saved = channel->gain; */
	ldr	r0, [r4, #0x18]
	str	r0, [sp, #0x25c]	/* saved */
	/* 221: gain = (gSoundEngine->musicVolume * saved) >> 6; */
	ldr	r2, .L08136EAC		/* =0x1bac */
	adds	r0, r3, r2
	ldr	r0, [r0]
	ldr	r5, [sp, #0x25c]	/* saved */
	muls	r0, r5, r0
	asrs	r2, r0, #6
	/* 222: gain = (gSoundEngine->masterGain * gain) >> 6; */
	ldr	r5, .L08136EB0		/* =0x1ba8 */
	adds	r0, r3, r5
	ldr	r0, [r0]
	muls	r0, r2, r0
	asrs	r2, r0, #6
	/* 223: gain = (gSoundEngine->fade * gain) >> 6; */
	ldr	r0, [r3, #0x50]
	muls	r0, r2, r0
	asrs	r2, r0, #6
	/* 224: channel->gain = gain; */
	str	r2, [r4, #0x18]
	/* 225: if (gain < 0) */
	cmp	r2, #0
	bge	.L08136E7A
	/* 226: channel->gain = 0; */
	str	r1, [r4, #0x18]
.L08136E7A:
	/* 227: if (channel->gain != 0) */
	ldr	r0, [r4, #0x18]
	cmp	r0, #0
	beq	.L08136E90
	/* 228: ((MixChannelFunc)gSoundEngine->mixer)(channel, out, run); */
	mov	r1, r12
	ldr	r0, [r1]
	ldr	r3, [r0, #0x38]
	adds	r0, r4, #0
	ldr	r1, [sp, #0x24c]	/* out */
	adds	r2, r6, #0
	bl	Driver_CallViaR3
.L08136E90:
	/* 229: channel->gain = saved; */
	ldr	r2, [sp, #0x25c]	/* saved */
	str	r2, [r4, #0x18]
	/* 230: the block's end */
	b	.L08136F9C
	.2byte	0x0000			/* padding */
.L08136E98:	.4byte	0x00001BD0
.L08136E9C:	.4byte	0x00000B9C
.L08136EA0:	.4byte	0x00000B94
.L08136EA4:	.4byte	gSoundEngine
.L08136EA8:	.4byte	0x00001BF4
.L08136EAC:	.4byte	0x00001BAC
.L08136EB0:	.4byte	0x00001BA8
.L08136EB4:
	/* 231: else if (gSoundEngine->mixerKind == 1) */
	cmp	r1, #1
	bne	.L08136F9C
	/* 233: *record++ = (u32)(channel->sample + (channel->position >> 12)); */
	ldr	r0, [r4, #4]
	lsrs	r0, r0, #0xc
	adds	r0, r2, r0
	mov	r3, r8
	adds	r3, #4
	mov	r8, r3
	subs	r3, #4
	stm	r3!, {r0}
	/* 234: used++; */
	movs	r5, #1
	add	r9, r5
	/* 235: if (channel->end <= 1) */
	ldr	r0, [r4, #0xc]
	cmp	r0, #1
	bhi	.L08136ED6
	/* 236: channel->gain = 0; */
	mov	r0, r10
	str	r0, [r4, #0x18]
.L08136ED6:
	/* 237: if (channel->end == 0 || channel->gain == 0) */
	ldr	r0, [r4, #0xc]
	cmp	r0, #0
	beq	.L08136EE2
	ldr	r2, [r4, #0x18]
	cmp	r2, #0
	bne	.L08136EFA
.L08136EE2:
	/* 239: *record++ = 0; */
	mov	r1, r10
	mov	r2, r8
	stm	r2!, {r1}
	/* 240: *record++ = 0; */
	stm	r2!, {r1}
	/* 241: *record++ = 0; */
	stm	r2!, {r1}
	/* 242: *record++ = 0; */
	adds	r2, #4
	mov	r8, r2
	subs	r2, #4
	stm	r2!, {r1}
	/* 243: used += 4; */
	movs	r3, #4
	add	r9, r3
	/* 244: the block's end */
	b	.L08136F74
.L08136EFA:
	/* 248: if (i < gSoundPlayer->musicChannels) */
	ldr	r5, .L08136F24		/* =gSoundPlayer */
	ldr	r0, [r5]
	ldr	r1, .L08136F28		/* =0xb94 */
	adds	r0, r0, r1
	ldr	r0, [r0]
	cmp	r7, r0
	bge	.L08136F34
	/* 250: gain = (gSoundEngine->musicVolume * gain) >> 6; */
	mov	r3, r12
	ldr	r1, [r3]
	ldr	r5, .L08136F2C		/* =0x1bac */
	adds	r0, r1, r5
	ldr	r0, [r0]
	muls	r0, r2, r0
	asrs	r2, r0, #6
	/* 251: gain = (gSoundEngine->masterGain * gain) >> 6; */
	ldr	r3, .L08136F30		/* =0x1ba8 */
	adds	r0, r1, r3
	ldr	r0, [r0]
	muls	r0, r2, r0
	asrs	r2, r0, #6
	/* 252: gain = (gSoundEngine->fade * gain) >> 6; */
	ldr	r0, [r1, #0x50]
	/* 253: the block's end */
	b	.L08136F48
.L08136F24:	.4byte	gSoundPlayer
.L08136F28:	.4byte	0x00000B94
.L08136F2C:	.4byte	0x00001BAC
.L08136F30:	.4byte	0x00001BA8
.L08136F34:
	/* 256: gain = (gSoundEngine->effectsVolume * gain) >> 6; */
	mov	r5, r12
	ldr	r1, [r5]
	ldr	r3, .L081370F4		/* =0x1bb0 */
	adds	r0, r1, r3
	ldr	r0, [r0]
	muls	r0, r2, r0
	asrs	r2, r0, #6
	/* 257: gain = (gSoundEngine->masterGain * gain) >> 6; */
	ldr	r5, .L081370F8		/* =0x1ba8 */
	adds	r1, r1, r5
	ldr	r0, [r1]
.L08136F48:
	muls	r0, r2, r0
	asrs	r2, r0, #6
	/* 259: *record++ = gain; */
	mov	r0, r8
	adds	r0, #4
	mov	r8, r0
	subs	r0, #4
	stm	r0!, {r2}
	/* 260: *record++ = channel->position << 20; */
	ldr	r0, [r4, #4]
	lsls	r0, r0, #0x14
	mov	r1, r8
	stm	r1!, {r0}
	/* 261: *record++ = channel->step << 20; */
	ldr	r0, [r4, #8]
	lsls	r0, r0, #0x14
	stm	r1!, {r0}
	/* 262: *record++ = channel->step >> 12; */
	ldr	r0, [r4, #8]
	lsrs	r0, r0, #0xc
	adds	r1, #4
	mov	r8, r1
	subs	r1, #4
	stm	r1!, {r0}
	/* 263: used += 4; */
	movs	r2, #4
	add	r9, r2
.L08136F74:
	/* 265: if (channel->end != 0 && channel->gain != 0) */
	ldr	r3, [r4, #0xc]
	cmp	r3, #0
	beq	.L08136F9C
	ldr	r0, [r4, #0x18]
	cmp	r0, #0
	beq	.L08136F9C
	/* 267: end = channel->position + channel->step * run; */
	ldr	r2, [r4, #8]
	adds	r0, r2, #0
	muls	r0, r6, r0
	ldr	r1, [r4, #4]
	adds	r1, r1, r0
	/* 268: if (end > channel->end - 0x1000) */
	ldr	r5, .L081370FC		/* =0xfffff000 */
	adds	r0, r3, r5
	cmp	r1, r0
	bls	.L08136F9C
	/* 269: run -= Div(end - channel->end, channel->step); */
	subs	r0, r1, r3
	adds	r1, r2, #0
	bl	Div
	subs	r6, r6, r0
.L08136F9C:
	/* 212: for (i = first; i < last; channel++, i++) */
	adds	r4, #0x98
	adds	r7, #1
	ldr	r0, [sp, #0x254]	/* last */
	cmp	r7, r0
	bge	.L08136FA8
	b	.L08136E32
.L08136FA8:
	/* 274: if (position + run > gSoundEngine->bufferLength) */
	ldr	r2, [sp, #0x250]	/* position */
	adds	r1, r2, r6
	ldr	r3, .L08137100		/* =gSoundEngine */
	ldr	r2, [r3]
	ldr	r5, .L08137104		/* =0x1bd0 */
	adds	r0, r2, r5
	ldr	r0, [r0]
	cmp	r1, r0
	ble	.L08136FBE
	/* 275: run = gSoundEngine->bufferLength - position; */
	ldr	r1, [sp, #0x250]	/* position */
	subs	r6, r0, r1
.L08136FBE:
	/* 276: if (gSoundEngine->musicPlaying != 0) */
	ldr	r3, .L08137108		/* =0x1bbc */
	adds	r0, r2, r3
	movs	r5, #0
	ldrsh	r0, [r0, r5]
	cmp	r0, #0
	beq	.L08136FDE
	/* 278: if (run > gSoundPlayer->rowCountdown) */
	ldr	r0, .L0813710C		/* =gSoundPlayer */
	ldr	r1, [r0]
	ldr	r0, [r1, #0x20]
	cmp	r6, r0
	ble	.L08136FD6
	/* 279: run = gSoundPlayer->rowCountdown; */
	adds	r6, r0, #0
.L08136FD6:
	/* 280: if (run > gSoundPlayer->tickCountdown) */
	ldr	r0, [r1, #0x2c]
	cmp	r6, r0
	ble	.L08136FDE
	/* 281: run = gSoundPlayer->tickCountdown; */
	adds	r6, r0, #0
.L08136FDE:
	/* 283: if (gSoundEngine->mixerKind == 1 && used != MIX_LIST_FIRST) */
	ldr	r1, .L08137100		/* =gSoundEngine */
	ldr	r2, [r1]
	ldr	r3, .L08137110		/* =0x1bf4 */
	adds	r0, r2, r3
	ldr	r0, [r0]
	cmp	r0, #1
	bne	.L081370A8
	mov	r5, r9
	cmp	r5, #7
	beq	.L081370A8
	/* 285: list[used] = (used - 2) * 4; */
	lsls	r1, r5, #2
	ldr	r0, [sp, #0x258]	/* list */
	adds	r1, r1, r0
	mov	r0, r9
	subs	r0, #2
	lsls	r0, r0, #2
	str	r0, [r1]
	/* 286: used++; */
	movs	r1, #1
	add	r9, r1
	/* 287: list[used] = 0xFF; */
	mov	r3, r9
	lsls	r0, r3, #2
	ldr	r5, [sp, #0x258]	/* list */
	adds	r0, r0, r5
	movs	r1, #0xff
	str	r1, [r0]
	/* 288: used++; */
	movs	r0, #1
	add	r9, r0
	/* 289: list[used] = 0; */
	mov	r1, r9
	lsls	r0, r1, #2
	adds	r0, r0, r5
	movs	r1, #0
	str	r1, [r0]
	/* 290: used++; */
	movs	r3, #1
	add	r9, r3
	/* 291: list[used] = 0; */
	mov	r5, r9
	lsls	r0, r5, #2
	ldr	r3, [sp, #0x258]	/* list */
	adds	r0, r0, r3
	str	r1, [r0]
	/* 292: used++; */
	movs	r5, #1
	add	r9, r5
	/* 293: list[used] = 0; */
	mov	r3, r9
	lsls	r0, r3, #2
	ldr	r5, [sp, #0x258]	/* list */
	adds	r0, r0, r5
	str	r1, [r0]
	/* 294: if (run > 0) */
	cmp	r6, #0
	ble	.L08137058
	/* 296: gSoundEngine->mixBuffer = out; */
	ldr	r1, .L08137114		/* =0x1c04 */
	adds	r0, r2, r1
	ldr	r3, [sp, #0x24c]	/* out */
	str	r3, [r0]
	ldr	r5, .L08137118		/* =0x1c08 */
	/* 297: gSoundEngine->mixSamples = run; */
	adds	r0, r2, r5
	str	r6, [r0]
	/* 298: ((MixListFunc)gSoundEngine->mixer)(records, out, run); */
	ldr	r3, [r2, #0x38]
	mov	r0, sp
	ldr	r1, [sp, #0x24c]	/* out */
	adds	r2, r6, #0
	bl	Driver_CallViaR3
.L08137058:
	/* 300: channel = &gSoundPlayer->channels[first]; */
	movs	r0, #0x98
	ldr	r1, [sp, #0x240]	/* first */
	muls	r0, r1, r0
	adds	r0, #0x54
	ldr	r2, .L0813710C		/* =gSoundPlayer */
	ldr	r1, [r2]
	adds	r4, r1, r0
	ldr	r7, [sp, #0x240]	/* first */
	/* 301: for (i = first; i < last; channel++, i++) */
	ldr	r3, [sp, #0x254]	/* last */
	cmp	r7, r3
	bge	.L081370A8
	subs	r7, r3, r7
.L08137070:
	/* 303: if (channel->end != 0 || channel->gain != 0) */
	ldr	r2, [r4, #0xc]
	cmp	r2, #0
	bne	.L0813707C
	ldr	r0, [r4, #0x18]
	cmp	r0, #0
	beq	.L081370A0
.L0813707C:
	/* 305: channel->position += channel->step * run; */
	ldr	r0, [r4, #8]
	adds	r1, r0, #0
	muls	r1, r6, r1
	ldr	r0, [r4, #4]
	adds	r0, r0, r1
	str	r0, [r4, #4]
	subs	r3, r0, r2
	/* 306: if (channel->position >= channel->end) */
	cmp	r0, r2
	blo	.L081370A0
	/* 308: channel->sample += channel->loopStart; */
	ldr	r0, [r4]
	ldr	r1, [r4, #0x10]
	adds	r0, r0, r1
	str	r0, [r4]
	/* 309: channel->position -= channel->end; */
	str	r3, [r4, #4]
	/* 310: channel->end = channel->loopEnd; */
	ldr	r0, [r4, #0x14]
	str	r0, [r4, #0xc]
	/* 311: channel->loopStart = 0; */
	movs	r0, #0
	str	r0, [r4, #0x10]
.L081370A0:
	/* 301: for (i = first; i < last; channel++, i++) */
	adds	r4, #0x98
	subs	r7, #1
	cmp	r7, #0
	bne	.L08137070
.L081370A8:
	ldr	r5, [sp, #0x24c]	/* out */
	adds	r5, r5, r6
	/* 316: out += run; */
	str	r5, [sp, #0x24c]	/* out */
	ldr	r0, [sp, #0x250]	/* position */
	adds	r0, r0, r6
	/* 317: position += run; */
	str	r0, [sp, #0x250]	/* position */
	ldr	r1, [sp, #0x248]	/* done */
	adds	r1, r1, r6
	/* 318: done += run; */
	str	r1, [sp, #0x248]	/* done */
	/* 319: gSoundPlayer->rowCountdown -= run; */
	ldr	r2, .L0813710C		/* =gSoundPlayer */
	ldr	r1, [r2]
	ldr	r0, [r1, #0x20]
	subs	r0, r0, r6
	str	r0, [r1, #0x20]
	/* 320: gSoundPlayer->tickCountdown -= run; */
	ldr	r0, [r1, #0x2c]
	subs	r0, r0, r6
	str	r0, [r1, #0x2c]
	/* 321: the block's end */
	ldr	r2, .L08137100		/* =gSoundEngine */
	ldr	r0, [r2]
	ldr	r3, .L08137104		/* =0x1bd0 */
	adds	r0, r0, r3
	ldr	r0, [r0]
	ldr	r1, .L0813710C		/* =gSoundPlayer */
	ldr	r5, [sp, #0x248]	/* done */
	cmp	r5, r0
	bge	.L081370DE
	b	.L08136D76
.L081370DE:
	/* 322: the function's end */
	movs	r3, #0x98
	lsls	r3, r3, #2
	add	sp, r3
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r0}
	bx	r0
	.2byte	0x0000			/* padding */
.L081370F4:	.4byte	0x00001BB0
.L081370F8:	.4byte	0x00001BA8
.L081370FC:	.4byte	0xFFFFF000
.L08137100:	.4byte	gSoundEngine
.L08137104:	.4byte	0x00001BD0
.L08137108:	.4byte	0x00001BBC
.L0813710C:	.4byte	gSoundPlayer
.L08137110:	.4byte	0x00001BF4
.L08137114:	.4byte	0x00001C04
.L08137118:	.4byte	0x00001C08
	.size	Mixer_MixMusic, .-Mixer_MixMusic
