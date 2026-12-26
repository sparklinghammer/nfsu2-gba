/* rom:0x149060..0x1495B0 -- a wall segment drawn column by column.
 *
 * Arguments: r0 the drawing (the wall, its two projected ends), r1 the world, r2 the flags (0x80,
 * with a texture), r3 the texture. The ends are swapped when bit 1 of the wall's own flags is set.
 * Answers 0, or -5 when no column is left in the view or one lies too far. Render_DrawSectorWalls
 * (render_walls.c) calls it. It is also the first routine of the block copied to IWRAM: the game
 * finds the others by their distance from it.
 *
 * The two ends give a step a column for the depth's inverse, the depth, the low and high edges
 * and, with a texture, u and v (Render_DivideLong8, Render_DivideLong24). The span is cut to the
 * view's columns; then each column's rows are found and cut, its two texel columns chosen, and
 * Render_DrawColumn draws it (specs/NFSU2_MODEL_FORMAT.md sections 8at and 8au).
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_emitwall_08149060.c, the whole routine; the number before a statement is
 * its line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            index
 *   r4            surface, rows
 *   r5            inverseEnd, v
 *   r6            wall
 *   r7            inverseStart
 *   r8            count
 *   r10           highStart
 *   [sp, #0x0]    row
 *   [sp, #0x8]    columns
 *   [sp, #0xC]    dest
 *   [sp, #0x10]   textured
 *   [sp, #0x14]   mask
 *   [sp, #0x18]   texels
 *   [sp, #0x1C]   heightShift
 *   [sp, #0x20]   dHigh
 *   [sp, #0x24]   dLow
 *   [sp, #0x28]   dDepth
 *   [sp, #0x2C]   dv
 *   [sp, #0x30]   du
 *   [sp, #0x34]   vStart
 *   [sp, #0x38]   uStart
 *   [sp, #0x3C]   depthEnd
 *   [sp, #0x40]   dInverse, lowStart, depthStart
 *   [sp, #0x48]   lowEnd, highEnd
 *   [sp, #0x58]   world */

	.syntax unified
	.text
	.arm
	.global Render_EmitWall
	.type	Render_EmitWall, %function
Render_EmitWall:
	/* 123: s32 Render_EmitWall(const struct WallDraw *draw, const struct WallWorld *world,
	 * u32 flags, const struct WallTexture *texture) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	sub	sp, sp, #0xe0
	mov	lr, r0
	/* 150: const struct WallSurface *surface = draw->surface; */
	add	r4, lr, #8
	ldm	r4, {r4, r6}
	/* 157: dest = surface->pixels; */
	ldr	r0, [r4]
	ldrh	r12, [r6]
	str	r0, [sp, #0xc]		/* dest */
	/* 159: left = (s16)wall->x0 >> 1; */
	lsl	r12, r12, #0x10
	ldrsh	r0, [r6, #2]
	asr	r12, r12, #0x11
	add	r0, r0, #1
	/* 123: s32 Render_EmitWall(const struct WallDraw *d ... */
	str	r12, [sp, #0x54]
	/* 159: left = (s16)wall->x0 >> 1; */
	asr	r0, r0, #1
	str	r0, [sp, #0x50]
	str	r1, [sp, #0x58]		/* world */
	rsb	r8, r12, r0
	/* 163: columns = (const u8 *)(world->texels + texture->columns); */
	ldr	r0, [r1]
	ldr	r1, [r3, #4]
	and	r2, r2, #0x80
	/* 161: textured = flags & 0x80; */
	str	r2, [sp, #0x10]		/* textured */
	/* 162: texels = draw->texels; */
	ldr	r2, [lr, #0x28]
	str	r2, [sp, #0x18]		/* texels */
	/* 163: columns = (const u8 *)(world->texels + textu ... */
	add	r0, r0, r1
	str	r0, [sp, #8]		/* columns */
	/* 164: if (count <= 1) */
	cmp	r8, #1
	ble	.L08149340
	/* 166: column.pitch = surface->pitch >> 1; */
	ldr	r3, [r4, #0xc]
	/* 171: span.textured = textured; */
	ldr	r12, [sp, #0x10]	/* textured */
	/* 166: column.pitch = surface->pitch >> 1; */
	lsr	r3, r3, #1
	str	r3, [sp, #0x64]
	/* 167: column.shading = surface->shading; */
	ldr	r2, [r4, #0x14]
	str	r2, [sp, #0x68]
	/* 168: heightShift = draw->heightShift; */
	ldrh	r3, [lr, #0x26]
	str	r3, [sp, #0x1c]		/* heightShift */
	/* 169: column.mask = (1 << heightShift) - 1; */
	mov	r2, #1
	lsl	r3, r2, r3
	sub	r3, r3, #1
	str	r3, [sp, #0x88]
	/* 170: mask = (1 << draw->widthShift) - 1; */
	ldrh	r3, [lr, #0x24]
	/* 172: if (wall->flags & 2) */
	ldrh	r1, [r6, #0x30]
	/* 170: mask = (1 << draw->widthShift) - 1; */
	lsl	r2, r2, r3
	/* 171: span.textured = textured; */
	str	r12, [sp, #0xdc]
	/* 170: mask = (1 << draw->widthShift) - 1; */
	sub	r2, r2, #1
	str	r2, [sp, #0x14]		/* mask */
	/* 172: if (wall->flags & 2) */
	tst	r1, #2
	beq	.L08149160
	/* 174: inverseStart = wall->inverse1; */
	ldrsh	r7, [r6, #6]
	/* 176: depthStart = wall->depth1; */
	ldr	lr, [r6, #0x14]
	/* 175: inverseEnd = wall->inverse0; */
	ldrsh	r5, [r6, #4]
	/* 176: depthStart = wall->depth1; */
	str	lr, [sp, #0x40]
	/* 178: depthEnd = wall->depth0; */
	ldr	r0, [r6, #0x10]
	str	r0, [sp, #0x3c]		/* depthEnd */
	/* 177: highEnd = wall->high0 << 14; */
	ldrsh	r3, [r6, #0xa]
	/* 179: lowEnd = wall->low0 << 14; */
	ldrsh	r2, [r6, #8]
	ldrsh	r1, [r6, #0xe]
	/* 177: highEnd = wall->high0 << 14; */
	lsl	r2, r2, #0xe
	str	r2, [sp, #0x48]		/* lowEnd, highEnd */
	/* 179: lowEnd = wall->low0 << 14; */
	lsl	r9, r3, #0xe
	/* 181: highStart = wall->high1 << 14; */
	ldrsh	r3, [r6, #0xc]
	/* 180: lowStart = wall->low1 << 14; */
	lsl	r3, r3, #0xe
	str	r3, [sp, #0x44]
	/* 181: highStart = wall->high1 << 14; */
	lsl	r10, r1, #0xe
	/* 182: the block's end */
	b	.L081491A0
.L08149160:
	ldrsh	r7, [r6, #4]
	/* 186: depthStart = wall->depth0; */
	ldr	r1, [r6, #0x10]
	/* 185: inverseEnd = wall->inverse1; */
	ldrsh	r5, [r6, #6]
	/* 186: depthStart = wall->depth0; */
	str	r1, [sp, #0x40]
	/* 187: depthEnd = wall->depth1; */
	ldr	r2, [r6, #0x14]
	str	r2, [sp, #0x3c]		/* depthEnd */
	/* 189: lowStart = wall->low0 << 14; */
	ldrsh	r3, [r6, #8]
	/* 190: lowEnd = wall->low1 << 14; */
	ldrsh	r2, [r6, #0xa]
	/* 191: highStart = wall->high0 << 14; */
	ldrsh	r1, [r6, #0xc]
	/* 190: lowEnd = wall->low1 << 14; */
	lsl	r2, r2, #0xe
	str	r2, [sp, #0x48]		/* lowEnd, highEnd */
	lsl	r9, r3, #0xe
	/* 192: highEnd = wall->high1 << 14; */
	ldrsh	r3, [r6, #0xe]
	/* 191: highStart = wall->high0 << 14; */
	lsl	r10, r1, #0xe
	/* 192: highEnd = wall->high1 << 14; */
	lsl	r3, r3, #0xe
	str	r3, [sp, #0x44]
.L081491A0:
	/* 194: depthStart = Render_DivideLong8(depthStart, inverseStart); */
	ldr	r0, [sp, #0x40]
	mov	r1, r7
	bl	Render_DivideLong8
	str	r0, [sp, #0x40]
	/* 195: depthEnd = Render_DivideLong8(depthEnd, inverseEnd); */
	ldr	r0, [sp, #0x3c]		/* depthEnd */
	mov	r1, r5
	bl	Render_DivideLong8
	str	r0, [sp, #0x3c]		/* depthEnd */
	/* 196: dDepth = Render_DivideLong24(depthEnd - depthStart, count); */
	ldr	r3, [sp, #0x40]
	mov	r1, r8
	rsb	r0, r3, r0
	bl	Render_DivideLong24
	/* 197: if (textured) */
	ldr	r12, [sp, #0x10]	/* textured */
	/* 196: dDepth = Render_DivideLong24(depthEnd - dept ... */
	str	r0, [sp, #0x28]		/* dDepth */
	/* 197: if (textured) */
	cmp	r12, #0
	beq	.L08149240
	/* 199: uStart = Render_DivideLong8(wall->u0, inverseStart); */
	ldr	r0, [r6, #0x18]
	mov	r1, r7
	bl	Render_DivideLong8
	str	r0, [sp, #0x38]		/* uStart */
	/* 200: vStart = Render_DivideLong8(wall->v0, inverseStart); */
	ldr	r0, [r6, #0x1c]
	mov	r1, r7
	bl	Render_DivideLong8
	str	r0, [sp, #0x34]		/* vStart */
	/* 201: du = Render_DivideLong24(Render_DivideLong8(wall->u1, inverseEnd) - uStart,
	 * count); */
	ldr	r0, [r6, #0x20]
	mov	r1, r5
	bl	Render_DivideLong8
	ldr	lr, [sp, #0x38]		/* uStart */
	mov	r1, r8
	rsb	r0, lr, r0
	bl	Render_DivideLong24
	str	r0, [sp, #0x30]		/* du */
	/* 202: dv = Render_DivideLong24(Render_DivideLong8(wall->v1, inverseEnd) - vStart,
	 * count); */
	ldr	r0, [r6, #0x24]
	mov	r1, r5
	bl	Render_DivideLong8
	ldr	r1, [sp, #0x34]		/* vStart */
	rsb	r0, r1, r0
	mov	r1, r8
	bl	Render_DivideLong24
	str	r0, [sp, #0x2c]		/* dv */
.L08149240:
	/* 204: inverseStart = sReciprocals[inverseStart] << 8; */
	ldr	r4, .L08149480		/* =sReciprocals */
	ldr	r2, [r4, r7, lsl #2]
	/* 206: dInverse = Render_DivideLong24(inverseEnd - inverseStart, count); */
	mov	r1, r8
	/* 205: inverseEnd = sReciprocals[inverseEnd] << 8; */
	ldr	r3, [r4, r5, lsl #2]
	/* 204: inverseStart = sReciprocals[inverseStart] << 8; */
	lsl	r7, r2, #8
	/* 205: inverseEnd = sReciprocals[inverseEnd] << 8; */
	lsl	r5, r3, #8
	/* 206: dInverse = Render_DivideLong24(inverseEnd - ... */
	rsb	r0, r7, r5
	bl	Render_DivideLong24
	str	r0, [sp, #0x4c]
	/* 207: dLow = Render_DivideLong24(lowEnd - lowStart, count); */
	ldr	r2, [sp, #0x48]		/* lowEnd, highEnd */
	mov	r1, r8
	rsb	r0, r9, r2
	bl	Render_DivideLong24
	str	r0, [sp, #0x24]		/* dLow */
	ldr	r3, [sp, #0x44]
	/* 208: dHigh = Render_DivideLong24(highEnd - highStart, count); */
	mov	r1, r8
	rsb	r0, r10, r3
	bl	Render_DivideLong24
	/* 209: if (left < world->left >> 1) */
	ldr	r12, [sp, #0x58]	/* world */
	ldrh	r3, [r12, #0xe2]
	ldr	lr, [sp, #0x54]
	lsr	r3, r3, #1
	/* 208: dHigh = Render_DivideLong24(highEnd - highSt ... */
	str	r0, [sp, #0x20]		/* dHigh */
	/* 209: if (left < world->left >> 1) */
	cmp	lr, r3
	bge	.L08149308
	ldr	r0, [sp, #0x50]
	rsb	r2, lr, r3
	/* 214: if (right < edge) */
	cmp	r0, r3
	blt	.L08149340
	ldr	r1, [sp, #0x28]		/* dDepth */
	/* 218: inverseStart += cut * dInverse; */
	ldr	r12, [sp, #0x40]
	mla	r1, r2, r1, r12
	/* 219: lowStart += cut * dLow; */
	ldr	lr, [sp, #0x4c]
	mla	r7, r2, lr, r7
	ldr	r0, [sp, #0x24]		/* dLow */
	mla	r9, r2, r0, r9
	str	r1, [sp, #0x40]
	/* 220: highStart += cut * dHigh; */
	ldr	r1, [sp, #0x20]		/* dHigh */
	mla	r10, r2, r1, r10
	/* 221: uStart += cut * du; */
	ldr	r12, [sp, #0x30]	/* du */
	ldr	lr, [sp, #0x38]		/* uStart */
	mla	r12, r2, r12, lr
	str	r3, [sp, #0x54]
	ldr	r0, [sp, #0x50]
	/* 222: count = right - edge; */
	rsb	r8, r3, r0
	/* 224: vStart += cut * dv; */
	ldr	r3, [sp, #0x34]		/* vStart */
	ldr	r1, [sp, #0x2c]		/* dv */
	mla	r1, r2, r1, r3
	str	r12, [sp, #0x38]	/* uStart */
	str	r1, [sp, #0x34]		/* vStart */
.L08149308:
	/* 226: if (right > world->right >> 1) */
	ldr	r12, [sp, #0x58]	/* world */
	ldrh	r3, [r12, #0xe4]
	ldr	lr, [sp, #0x50]
	lsr	r3, r3, #1
	cmp	lr, r3
	ble	.L08149338
	ldr	r0, [sp, #0x54]
	/* 230: if (left > edge) */
	cmp	r0, r3
	bgt	.L08149340
	str	r3, [sp, #0x50]
	ldr	r1, [sp, #0x54]
	/* 233: count = edge - left; */
	rsb	r8, r1, r3
.L08149338:
	/* 235: if (count <= 1) */
	cmp	r8, #1
	bgt	.L08149348
.L08149340:
	/* 268: return -5; */
	mvn	r0, #4
	b	.L081495A4
.L08149348:
	ldr	r2, [sp, #0x54]
	ldr	r3, [sp, #0x50]
	/* 238: span.right = right; */
	str	r8, [sp, #0x98]
	/* 239: span.count = count; */
	str	r7, [sp, #0x9c]
	/* 240: span.inverseStart = inverseStart; */
	str	r5, [sp, #0xa0]
	/* 241: span.dDepth = dDepth; */
	ldr	r12, [sp, #0x4c]
	/* 242: span.inverseEnd = inverseEnd; */
	str	r9, [sp, #0xa8]
	/* 243: span.dInverse = dInverse; */
	ldr	lr, [sp, #0x48]		/* lowEnd, highEnd */
	/* 244: span.highStart = highStart; */
	str	r10, [sp, #0xb0]
	/* 245: span.lowEnd = lowEnd; */
	ldr	r0, [sp, #0x44]
	/* 246: span.depthStart = depthStart; */
	ldr	r1, [sp, #0x40]
	/* 245: span.lowEnd = lowEnd; */
	str	r2, [sp, #0x90]
	/* 246: span.depthStart = depthStart; */
	str	r3, [sp, #0x94]
	/* 247: span.highEnd = highEnd; */
	str	r12, [sp, #0xa4]
	/* 248: span.lowStart = lowStart; */
	str	lr, [sp, #0xac]
	/* 249: span.depthEnd = depthEnd; */
	str	r0, [sp, #0xb4]
	/* 250: span.uStart = uStart; */
	str	r1, [sp, #0xb8]
	ldr	r2, [sp, #0x3c]		/* depthEnd */
	ldr	r3, [sp, #0x38]		/* uStart */
	/* 251: span.vStart = vStart; */
	ldr	r12, [sp, #0x34]	/* vStart */
	/* 252: span.du = du; */
	add	r0, sp, #0x2c
	ldm	r0, {r0, lr}
	/* 254: span.dLow = dLow; */
	ldr	r1, [sp, #0x24]		/* dLow */
	/* 251: span.vStart = vStart; */
	str	r2, [sp, #0xbc]
	/* 252: span.du = du; */
	str	r3, [sp, #0xc0]
	str	r12, [sp, #0xc4]
	str	lr, [sp, #0xc8]
	str	r0, [sp, #0xcc]
	/* 253: span.dv = dv; */
	str	r1, [sp, #0xd4]
	ldr	r2, [sp, #0x20]		/* dHigh */
	/* 256: dest += left; */
	ldr	r3, [sp, #0xc]		/* dest */
	/* 255: span.dHigh = dHigh; */
	ldr	r12, [sp, #0x54]
	/* 254: span.dLow = dLow; */
	str	r2, [sp, #0xd8]
	/* 256: dest += left; */
	add	r3, r3, r12, lsl #1
	str	r3, [sp, #0xc]		/* dest */
	ldr	lr, [sp, #0x28]		/* dDepth */
	/* 255: span.dHigh = dHigh; */
	str	lr, [sp, #0xd0]
	/* 257: for (; count != 0; count--) */
	cmp	r8, #0
	beq	.L081495A0
.L081493E4:
	/* 259: s32 rows = ((highStart + 0x3FFF) >> 14) - (lowStart >> 14); */
	add	r3, r10, #0x3fc0
	add	r3, r3, #0x3f
	asr	r2, r9, #0xe
	rsb	r4, r2, r3, asr #14
	str	r9, [sp, #4]
	/* 260: s32 index = inverseStart >> 12; */
	asr	r0, r7, #0xc
	ldr	r1, [sp, #0x4c]
	/* 267: if ((u32)index >= 0x6000) */
	cmp	r0, #0x6000
	/* 266: row = lowStart >> 14; */
	str	r2, [sp]		/* row */
	add	r3, r7, r1, asr #1
	/* 261: s32 mid = (inverseStart + (dInverse >> 1)) >> 12; */
	asr	r12, r3, #0xc
	/* 267: if ((u32)index >= 0x6000) */
	bhs	.L08149340
	/* 269: column.nearColumn = sReciprocals[index] * (depthStart >> 4) >> 23; */
	ldr	r2, .L08149480		/* =sReciprocals */
	ldr	lr, [sp, #0x40]
	ldr	r0, [r2, r0, lsl #2]
	asr	r3, lr, #4
	mul	r1, r0, r3
	ldr	r12, [r2, r12, lsl #2]
	/* 270: column.farColumn = sReciprocals[mid] * ((depthStart + (dDepth >> 1)) >> 4) >> 23; */
	ldr	r2, [sp, #0x28]		/* dDepth */
	add	r3, lr, r2, asr #1
	asr	r3, r3, #4
	mul	r2, r12, r3
	/* 269: column.nearColumn = sReciprocals[index] * (d ... */
	asr	r1, r1, #0x17
	str	r1, [sp, #0x78]
	/* 271: if (textured) */
	ldr	r3, [sp, #0x10]		/* textured */
	/* 270: column.farColumn = sReciprocals[mid] * ((dep ... */
	asr	r2, r2, #0x17
	str	r2, [sp, #0x7c]
	/* 271: if (textured) */
	cmp	r3, #0
	beq	.L08149484
	/* 273: v = sReciprocals[index] * (uStart >> 4) >> 8; */
	ldr	r12, [sp, #0x38]	/* uStart */
	asr	r3, r12, #4
	mul	r2, r0, r3
	/* 274: step = Render_DivideLong24((vStart * sReciprocals[index] >> 12) - v, rows); */
	ldr	lr, [sp, #0x34]		/* vStart */
	mul	r0, lr, r0
	mov	r1, r4
	/* 273: v = sReciprocals[index] * (uStart >> 4) >> 8; */
	asr	r5, r2, #8
	/* 274: step = Render_DivideLong24((vStart * sRecipr ... */
	rsb	r0, r5, r0, asr #12
	bl	Render_DivideLong24
	/* 275: the block's end */
	b	.L08149498
.L08149480:	.4byte	sReciprocals
.L08149484:
	/* 278: v = wall->u0 << 8; */
	ldr	r3, [r6, #0x18]
	/* 279: step = Render_DivideLong16(wall->v0, rows); */
	mov	r1, r4
	ldr	r0, [r6, #0x1c]
	/* 278: v = wall->u0 << 8; */
	lsl	r5, r3, #8
	/* 279: step = Render_DivideLong16(wall->v0, rows); */
	bl	Render_DivideLong16
.L08149498:
	mov	r12, r0
	/* 281: if (lowStart < world->top << 14) */
	ldr	r0, [sp, #0x58]		/* world */
	ldrh	r3, [r0, #0xe6]
	lsl	r0, r3, #0xe
	cmp	r9, r0
	bge	.L081494C4
	/* 286: cut = (top >> 14) - row; */
	ldr	r1, [sp]		/* row */
	str	r0, [sp, #4]
	rsb	r3, r1, r0, lsr #14
	/* 287: rows -= cut; */
	rsb	r4, r3, r4
	/* 288: v += step * cut; */
	mla	r5, r12, r3, r5
.L081494C4:
	/* 290: if (highStart >= world->bottom << 14) */
	ldr	r2, [sp, #0x58]		/* world */
	ldrh	r0, [r2, #0xe8]
	cmp	r10, r0, lsl #14
	subge	r2, r4, #1
	/* 291: rows = rows - 1 - ((highStart >> 14) - world->bottom); */
	rsbge	r3, r0, r10, asr #14
	rsbge	r4, r3, r2
	/* 292: if (rows > 0) */
	cmp	r4, #0
	ble	.L08149544
	ldr	r3, [sp, #0x78]
	/* 294: column.nearLine = (const u8 *)(texels + (columns[column.nearColumn & mask] <<
	 * heightShift)); */
	ldr	lr, [sp, #0x14]		/* mask */
	ldr	r0, [sp, #8]		/* columns */
	ldr	r1, [sp, #0x7c]
	and	r3, r3, lr
	ldrb	r2, [r0, r3]
	add	r0, sp, #0x14
	ldm	r0, {r0, r3, lr}
	add	r2, r3, r2, lsl lr
	str	r2, [sp, #0x6c]
	/* 295: column.farLine = (const u8 *)(texels + (columns[column.farColumn & mask] <<
	 * heightShift)); */
	ldr	r2, [sp, #8]		/* columns */
	and	r1, r1, r0
	ldr	r0, [sp, #0x18]		/* texels */
	ldrb	r3, [r2, r1]
	add	r3, r0, r3, lsl lr
	/* 296: column.step = step; */
	str	r3, [sp, #0x70]
	ldr	r1, [sp, #4]
	/* 297: column.top = top; */
	str	r12, [sp, #0x74]
	/* 295: column.farLine = (const u8 *)(texels + (colu ... */
	add	r0, sp, #0x5c
	str	r1, [sp, #0x60]
	/* 298: Render_DrawColumn(&column, dest, v, rows); */
	mov	r2, r5
	ldr	r1, [sp, #0xc]		/* dest */
	mov	r3, r4
	bl	Render_DrawColumn
.L08149544:
	/* 300: inverseStart += dInverse; */
	ldr	r2, [sp, #0x40]
	/* 302: lowStart += dLow; */
	ldr	r3, [sp, #0x28]		/* dDepth */
	ldr	r12, [sp, #0x38]	/* uStart */
	ldr	lr, [sp, #0x30]		/* du */
	/* 303: uStart += du; */
	ldr	r0, [sp, #0x34]		/* vStart */
	ldr	r1, [sp, #0x2c]		/* dv */
	/* 302: lowStart += dLow; */
	add	r2, r2, r3
	str	r2, [sp, #0x40]
	add	r12, r12, lr
	str	r12, [sp, #0x38]	/* uStart */
	/* 303: uStart += du; */
	add	r0, r0, r1
	str	r0, [sp, #0x34]		/* vStart */
	/* 304: vStart += dv; */
	ldr	r2, [sp, #0xc]		/* dest */
	ldr	r3, [sp, #0x24]		/* dLow */
	/* 305: dest++; */
	ldr	r12, [sp, #0x20]	/* dHigh */
	/* 257: for (; count != 0; count--) */
	subs	r8, r8, #1
	/* 306: highStart += dHigh; */
	ldr	lr, [sp, #0x4c]
	add	r2, r2, #2
	/* 304: vStart += dv; */
	add	r9, r9, r3
	/* 305: dest++; */
	add	r10, r10, r12
	str	r2, [sp, #0xc]		/* dest */
	/* 306: highStart += dHigh; */
	add	r7, r7, lr
	/* 257: for (; count != 0; count--) */
	bne	.L081493E4
.L081495A0:
	/* 308: return 0; */
	mov	r0, #0
.L081495A4:
	add	sp, sp, #0xe0
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_EmitWall, .-Render_EmitWall
