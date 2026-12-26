/* rom:0x148174..0x1482F0 -- a picture stretched over a rectangle of a 240 by 160 byte page, texels
 * whose low four bits are 0 left undrawn.
 *
 * Argument: r0 the blit (the page, the rectangle, the part of the picture, its texels). Answers 0,
 * -1 for an empty rectangle, -5 when the screen's edges leave nothing. Nothing in the cartridge
 * calls it.
 *
 * As blit_stretch.s, cut to the screen instead of the page's rectangle. Every texel of the row is
 * written here, as a byte of its own.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/engine_blits_08147FE8.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            dest, row
 *   r1            source, skip, out
 *   r3            skip, count
 *   r4            bottom
 *   r5            height
 *   r6            left, line
 *   r7            v
 *   r8            stepU
 *   r9            top
 *   r10           width
 *   r12           blit, nextRow
 *   [sp, #0x0]    target
 *   [sp, #0x4]    right
 *   [sp, #0x8]    sourceWidth
 *   [sp, #0xC]    sourceHeight
 *   [sp, #0x10]   u
 *   [sp, #0x14]   stepV
 *   [sp, #0x18]   pitch
 *   [sp, #0x1C]   shift
 *   [sp, #0x20]   texels
 *   [sp, #0x24]   perRow
 *   [sp, #0x28]   nextV */

	.syntax unified
	.text
	.thumb
	.global Blit_StretchToBytePage
	.type	Blit_StretchToBytePage, %function
	.thumb_func
Blit_StretchToBytePage:

	/* rom:0x148174 -- the picture stretched over a rectangle of a 240 by 160 byte page;
	 * texels whose low four bits are 0 are left undrawn. */
	/* 488: s32 Blit_StretchToBytePage(struct ScaledBlit *blit) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x30
	mov	r12, r0
	/* 490: struct Surface *target = blit->target; */
	ldr	r0, [r0, #8]
	str	r0, [sp]		/* target */
	/* 491: const struct ClipRect *dest = blit->dest; */
	mov	r1, r12
	ldr	r0, [r1, #0xc]
	/* 492: const struct BlitSource *source = &blit->source; */
	adds	r1, #0x10
	/* 493: s32 left = dest->left; */
	ldr	r6, [r0]
	/* 494: s32 top = dest->top; */
	ldr	r2, [r0, #4]
	mov	r9, r2
	/* 495: s32 right = dest->right; */
	ldr	r3, [r0, #8]
	str	r3, [sp, #4]		/* right */
	/* 496: s32 bottom = dest->bottom; */
	ldr	r4, [r0, #0xc]
	/* 497: s32 width = right - left; */
	subs	r3, r3, r6
	mov	r10, r3
	/* 498: s32 height = bottom - top; */
	subs	r5, r4, r2
	/* 499: u32 sourceWidth = source->width; */
	ldr	r7, [r1, #8]
	str	r7, [sp, #8]		/* sourceWidth */
	/* 500: u32 sourceHeight = source->height; */
	ldr	r0, [r1, #0xc]
	str	r0, [sp, #0xc]		/* sourceHeight */
	/* 511: if (width == 0 || height == 0) */
	cmp	r3, #0
	beq	.L081481AE
	cmp	r5, #0
	bne	.L081481B4
.L081481AE:
	/* 512: return BLIT_EMPTY; */
	movs	r0, #1
	rsbs	r0, r0, #0
	b	.L081482DE
.L081481B4:
	/* 513: v = source->y << 16; */
	ldr	r0, [r1, #4]
	lsls	r7, r0, #0x10
	/* 514: u = source->x << 16; */
	mov	r1, r12
	ldr	r0, [r1, #0x10]
	lsls	r0, r0, #0x10
	str	r0, [sp, #0x10]		/* u */

	/* matching: three statements (see the header) */
	/* 516: stepU = sReciprocals[width]; */
	ldr	r1, .L08148270		/* =sReciprocals */
	mov	r2, r10
	lsls	r2, r2, #2
	str	r2, [sp, #0x2c]
	adds	r0, r2, r1
	ldr	r0, [r0]
	/* 517: stepU >>= 8; */
	asrs	r0, r0, #8
	mov	r8, r0
	/* 518: stepU *= sourceWidth; */
	ldr	r0, [sp, #8]		/* sourceWidth */
	mov	r3, r8
	muls	r3, r0, r3
	mov	r8, r3
	/* 519: perRow = sReciprocals[height] >> 8; */
	lsls	r0, r5, #2
	adds	r0, r0, r1
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0x24]		/* perRow */
	/* 520: stepV = sourceHeight * perRow; */
	ldr	r3, [sp, #0xc]		/* sourceHeight */
	adds	r2, r3, #0
	muls	r2, r0, r2
	str	r2, [sp, #0x14]		/* stepV */
	/* 521: if (top < 0) */
	mov	r1, r9
	cmp	r1, #0
	bge	.L08148208
	/* 523: s32 skip = -top; */
	rsbs	r1, r1, #0
	/* 525: if (bottom < 0) */
	cmp	r4, #0
	blt	.L08148268
	/* 527: v += sourceHeight * skip * perRow; */
	ldr	r2, [sp, #0xc]		/* sourceHeight */
	adds	r0, r2, #0
	muls	r0, r1, r0
	ldr	r3, [sp, #0x24]		/* perRow */
	muls	r0, r3, r0
	adds	r7, r7, r0
	/* 528: top = 0; */
	movs	r0, #0
	mov	r9, r0
	/* 529: height -= skip; */
	subs	r5, r5, r1
.L08148208:
	/* 531: if (bottom >= SCREEN_HEIGHT) */
	cmp	r4, #0x9f
	ble	.L08148218
	/* 533: if (top >= SCREEN_HEIGHT) */
	mov	r1, r9
	cmp	r1, #0x9f
	bgt	.L08148268
	/* 535: height -= bottom - SCREEN_HEIGHT; */
	adds	r0, r5, #0
	adds	r0, #0xa0
	subs	r5, r0, r4
.L08148218:
	/* 537: if (left < 0) */
	cmp	r6, #0
	bge	.L0814824A
	/* 539: s32 skip = -left; */
	rsbs	r3, r6, #0
	/* 541: if (right < 0 || width == 0) */
	ldr	r2, [sp, #4]		/* right */
	cmp	r2, #0
	blt	.L08148268
	mov	r4, r10
	cmp	r4, #0
	beq	.L08148268
	/* 543: u += sourceWidth * skip * (sReciprocals[width] >> 8); */
	ldr	r0, [sp, #8]		/* sourceWidth */
	adds	r1, r0, #0
	muls	r1, r3, r1
	ldr	r2, [sp, #0x2c]
	ldr	r4, .L08148270		/* =sReciprocals */
	adds	r0, r2, r4
	ldr	r0, [r0]
	asrs	r0, r0, #8
	muls	r0, r1, r0
	ldr	r1, [sp, #0x10]		/* u */
	adds	r1, r1, r0
	str	r1, [sp, #0x10]		/* u */
	/* 544: left = 0; */
	movs	r6, #0
	/* 545: width -= skip; */
	mov	r2, r10
	subs	r2, r2, r3
	mov	r10, r2
.L0814824A:
	/* 547: if (right >= SCREEN_WIDTH) */
	ldr	r3, [sp, #4]		/* right */
	cmp	r3, #0xef
	ble	.L0814825E
	/* 549: if (left >= SCREEN_WIDTH) */
	cmp	r6, #0xef
	bgt	.L08148268
	/* 551: width -= right - SCREEN_WIDTH; */
	mov	r0, r10
	adds	r0, #0xf0
	ldr	r4, [sp, #4]		/* right */
	subs	r4, r0, r4
	mov	r10, r4
.L0814825E:
	/* 553: if (width <= 0 || height <= 0) */
	mov	r0, r10
	cmp	r0, #0
	ble	.L08148268
	cmp	r5, #0
	bgt	.L08148274
.L08148268:
	/* 554: return BLIT_CLIPPED; */
	movs	r0, #5
	rsbs	r0, r0, #0
	b	.L081482DE
	.2byte	0x0000			/* padding */
.L08148270:	.4byte	sReciprocals
.L08148274:
	/* 556: pitch = target->pitch; */
	ldr	r1, [sp]		/* target */
	ldr	r1, [r1, #0xc]
	str	r1, [sp, #0x18]		/* pitch */
	/* 557: row = target->pixels + (top * pitch + left); */
	mov	r0, r9
	muls	r0, r1, r0
	adds	r0, r0, r6
	ldr	r2, [sp]		/* target */
	ldr	r1, [r2]
	adds	r0, r1, r0
	/* 558: shift = blit->rowShift; */
	mov	r3, r12
	ldrh	r3, [r3, #0x24]
	str	r3, [sp, #0x1c]		/* shift */
	/* 559: texels = blit->texels; */
	mov	r4, r12
	ldr	r4, [r4, #0x28]
	str	r4, [sp, #0x20]		/* texels */
.L08148292:
	/* 562: u8 *out = row; */
	adds	r1, r0, #0
	/* 563: s32 count = width; */
	mov	r3, r10
	/* 564: const u8 *line = texels + ((v >> 16) << shift); */
	asrs	r0, r7, #0x10
	ldr	r2, [sp, #0x1c]		/* shift */
	lsls	r0, r2
	ldr	r4, [sp, #0x20]		/* texels */
	adds	r6, r4, r0
	/* 565: u32 x = u; */
	ldr	r4, [sp, #0x10]		/* u */
	/* 566: s32 nextV = v + stepV; */
	ldr	r0, [sp, #0x14]		/* stepV */
	adds	r0, r7, r0
	str	r0, [sp, #0x28]		/* nextV */
	/* 567: u8 *nextRow = row + pitch; */
	ldr	r2, [sp, #0x18]		/* pitch */
	adds	r2, r2, r1
	mov	r12, r2
	/* 569: height--; */
	subs	r5, #1
	/* 570: while (count != 0) */
	cmp	r3, #0
	beq	.L081482D4
	movs	r7, #0xf
	mov	r9, r7
.L081482B8:
	/* 572: u8 texel = line[x >> 16]; */
	lsrs	r0, r4, #0x10
	adds	r0, r6, r0
	ldrb	r2, [r0]
	/* 574: if (texel & 0xF) */
	adds	r0, r2, #0
	mov	r7, r9
	ands	r0, r7
	cmp	r0, #0
	beq	.L081482CA
	/* 575: *out = texel; */
	strb	r2, [r1]
.L081482CA:
	/* 576: out++; */
	adds	r1, #1
	/* 577: x += stepU; */
	add	r4, r8
	/* 578: count--; */
	subs	r3, #1
	/* 579: the block's end */
	cmp	r3, #0
	bne	.L081482B8
.L081482D4:
	/* 580: v = nextV; */
	ldr	r7, [sp, #0x28]		/* nextV */
	/* 581: row = nextRow; */
	mov	r0, r12
	/* 582: } while (height != 0); */
	cmp	r5, #0
	bne	.L08148292
	/* 583: return 0; */
	movs	r0, #0
.L081482DE:
	/* 584: the function's end */
	add	sp, #0x30
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r1}
	bx	r1
	.2byte	0x0000			/* padding */
	.size	Blit_StretchToBytePage, .-Blit_StretchToBytePage
