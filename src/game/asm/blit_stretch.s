/* rom:0x147FE8..0x148174 -- a picture stretched over a rectangle of a halfword page, texel 0 left
 * undrawn.
 *
 * Argument: r0 the blit (the page, the rectangle, the part of the picture, its texels). Answers 0,
 * -1 for an empty rectangle, -5 when the page's clipping rectangle leaves nothing. Nothing in the
 * cartridge calls it: the renderer draws its scaled pictures with its own copy in IWRAM,
 * render_draw_scaled_picture.s.
 *
 * The steps through the picture come from the table of reciprocals (2^24 / (n + 1)); the rectangle
 * is cut to the page's on its four sides, the picture's start moved by what was cut; then each row
 * writes one texel of two, the low byte of each halfword.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/engine_blits_08147FE8.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            dest
 *   r1            source, skip, x
 *   r2            halfPitch, count
 *   r3            out
 *   r4            perRow, skip, line
 *   r5            v
 *   r6            height
 *   r7            bottom, row
 *   r8            stepU
 *   r9            left
 *   r10           top, texels
 *   r12           width
 *   [sp, #0x0]    blit
 *   [sp, #0x4]    target
 *   [sp, #0x8]    clip
 *   [sp, #0xC]    right
 *   [sp, #0x10]   sourceWidth
 *   [sp, #0x14]   sourceHeight
 *   [sp, #0x18]   u
 *   [sp, #0x1C]   stepV
 *   [sp, #0x20]   shift */

	.syntax unified
	.text
	.thumb
	.global Blit_Stretch
	.type	Blit_Stretch, %function
	.thumb_func
Blit_Stretch:

	/* rom:0x147FE8 -- the picture stretched over a rectangle of a halfword page, clipped to
	 * the page's rectangle; texel 0 is left undrawn. */
	/* 388: s32 Blit_Stretch(struct ScaledBlit *blit) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x28
	str	r0, [sp]		/* blit */
	/* 390: struct Surface *target = blit->target; */
	ldr	r0, [r0, #8]
	str	r0, [sp, #4]		/* target */
	/* 391: const struct ClipRect *clip = target->clip; */
	ldr	r1, [r0, #4]
	str	r1, [sp, #8]		/* clip */
	/* 392: const struct ClipRect *dest = blit->dest; */
	ldr	r2, [sp]		/* blit */
	ldr	r0, [r2, #0xc]
	/* 393: const struct BlitSource *source = &blit->source; */
	adds	r1, r2, #0
	adds	r1, #0x10
	/* 394: s32 left = dest->left; */
	ldr	r3, [r0]
	mov	r9, r3
	/* 395: s32 top = dest->top; */
	ldr	r7, [r0, #4]
	mov	r10, r7
	/* 396: s32 right = dest->right; */
	ldr	r2, [r0, #8]
	str	r2, [sp, #0xc]		/* right */
	/* 397: s32 bottom = dest->bottom; */
	ldr	r7, [r0, #0xc]
	/* 398: s32 width = right - left; */
	subs	r2, r2, r3
	mov	r12, r2
	/* 399: s32 height = bottom - top; */
	mov	r3, r10
	subs	r6, r7, r3
	/* 400: u32 sourceWidth = source->width; */
	ldr	r0, [r1, #8]
	str	r0, [sp, #0x10]		/* sourceWidth */
	/* 401: u32 sourceHeight = source->height; */
	ldr	r2, [r1, #0xc]
	str	r2, [sp, #0x14]		/* sourceHeight */
	/* 412: if (width == 0 || height == 0) */
	mov	r3, r12
	cmp	r3, #0
	beq	.L0814802E
	cmp	r6, #0
	bne	.L08148034
.L0814802E:
	/* 413: return BLIT_EMPTY; */
	movs	r0, #1
	rsbs	r0, r0, #0
	b	.L08148164
.L08148034:
	/* 414: v = source->y << 16; */
	ldr	r0, [r1, #4]
	lsls	r5, r0, #0x10
	/* 415: u = source->x << 16; */
	ldr	r1, [sp]		/* blit */
	ldr	r0, [r1, #0x10]
	lsls	r0, r0, #0x10
	str	r0, [sp, #0x18]		/* u */

	/* matching: three statements (see the header) */
	/* 417: stepU = sReciprocals[width] >> 8; */
	ldr	r1, .L08148100		/* =sReciprocals */
	mov	r3, r12
	lsls	r2, r3, #2
	adds	r0, r2, r1
	ldr	r0, [r0]
	asrs	r0, r0, #8
	/* 418: stepU *= sourceWidth; */
	ldr	r3, [sp, #0x10]		/* sourceWidth */
	muls	r0, r3, r0
	/* 419: stepU *= 2; */
	lsls	r0, r0, #1
	mov	r8, r0
	/* 420: perRow = sReciprocals[height] >> 8; */
	lsls	r0, r6, #2
	adds	r0, r0, r1
	ldr	r0, [r0]
	asrs	r4, r0, #8
	/* 421: stepV = sourceHeight * perRow; */
	ldr	r3, [sp, #0x14]		/* sourceHeight */
	adds	r0, r3, #0
	muls	r0, r4, r0
	str	r0, [sp, #0x1c]		/* stepV */
	/* 422: if (top < clip->top) */
	ldr	r0, [sp, #8]		/* clip */
	ldr	r3, [r0, #4]
	str	r2, [sp, #0x24]
	cmp	r10, r3
	bge	.L08148084
	/* 424: s32 skip = clip->top - top; */
	mov	r2, r10
	subs	r1, r3, r2
	/* 426: if (bottom < clip->top) */
	cmp	r7, r3
	blt	.L081480F8
	/* 428: v += sourceHeight * skip * perRow; */
	ldr	r2, [sp, #0x14]		/* sourceHeight */
	adds	r0, r2, #0
	muls	r0, r1, r0
	muls	r0, r4, r0
	adds	r5, r5, r0
	/* 429: top = clip->top; */
	mov	r10, r3
	/* 430: height -= skip; */
	subs	r6, r6, r1
.L08148084:
	/* 432: if (bottom >= clip->bottom) */
	ldr	r3, [sp, #8]		/* clip */
	ldr	r0, [r3, #0xc]
	cmp	r7, r0
	blt	.L08148094
	/* 434: if (top >= clip->bottom) */
	cmp	r10, r0
	bge	.L081480F8
	/* 436: height -= bottom - clip->bottom; */
	subs	r0, r7, r0
	subs	r6, r6, r0
.L08148094:
	/* 438: if (left < clip->left) */
	ldr	r7, [sp, #8]		/* clip */
	ldr	r3, [r7]
	cmp	r9, r3
	bge	.L081480CC
	/* 440: s32 skip = clip->left - left; */
	mov	r0, r9
	subs	r4, r3, r0
	/* 442: if (right < clip->left || width == 0) */
	ldr	r1, [sp, #0xc]		/* right */
	cmp	r1, r3
	blt	.L081480F8
	mov	r2, r12
	cmp	r2, #0
	beq	.L081480F8
	/* 444: u += sourceWidth * skip * (sReciprocals[width] >> 8); */
	ldr	r7, [sp, #0x10]		/* sourceWidth */
	adds	r1, r7, #0
	muls	r1, r4, r1
	ldr	r2, [sp, #0x24]
	ldr	r7, .L08148100		/* =sReciprocals */
	adds	r0, r2, r7
	ldr	r0, [r0]
	asrs	r0, r0, #8
	muls	r0, r1, r0
	ldr	r1, [sp, #0x18]		/* u */
	adds	r1, r1, r0
	str	r1, [sp, #0x18]		/* u */
	/* 445: left = clip->left; */
	mov	r9, r3
	/* 446: width -= skip; */
	mov	r2, r12
	subs	r2, r2, r4
	mov	r12, r2
.L081480CC:
	/* 448: if (right >= clip->right) */
	ldr	r3, [sp, #8]		/* clip */
	ldr	r0, [r3, #8]
	ldr	r7, [sp, #0xc]		/* right */
	cmp	r7, r0
	blt	.L081480E4
	/* 450: if (left >= clip->right) */
	cmp	r9, r0
	bge	.L081480F8
	/* 452: width -= right - clip->right; */
	ldr	r1, [sp, #0xc]		/* right */
	subs	r0, r1, r0
	mov	r2, r12
	subs	r2, r2, r0
	mov	r12, r2
.L081480E4:
	/* 454: width >>= 1; */
	mov	r3, r12
	asrs	r3, r3, #1
	mov	r12, r3
	/* 455: width++; */
	movs	r7, #1
	add	r12, r7
	/* 456: if (width <= 0 || height <= 0) */
	mov	r0, r12
	cmp	r0, #0
	ble	.L081480F8
	cmp	r6, #0
	bgt	.L08148104
.L081480F8:
	/* 457: return BLIT_CLIPPED; */
	movs	r0, #5
	rsbs	r0, r0, #0
	b	.L08148164
	.2byte	0x0000			/* padding */
.L08148100:	.4byte	sReciprocals
.L08148104:
	/* 459: halfPitch = target->pitch >> 1; */
	ldr	r1, [sp, #4]		/* target */
	ldr	r2, [r1, #0xc]
	lsrs	r2, r2, #1
	/* 460: row = (u16 *)target->pixels + (top * halfPitch + (left >> 1)); */
	mov	r0, r10
	muls	r0, r2, r0
	mov	r3, r9
	asrs	r1, r3, #1
	adds	r0, r0, r1
	lsls	r0, r0, #1
	ldr	r7, [sp, #4]		/* target */
	ldr	r1, [r7]
	adds	r7, r1, r0
	/* 461: shift = blit->rowShift; */
	ldr	r0, [sp]		/* blit */
	ldrh	r0, [r0, #0x24]
	str	r0, [sp, #0x20]		/* shift */
	/* 462: texels = blit->texels; */
	ldr	r1, [sp]		/* blit */
	ldr	r1, [r1, #0x28]
	mov	r10, r1
	/* 463: do */
	lsls	r2, r2, #1
	mov	r9, r2
.L0814812C:
	/* 465: u16 *out = row; */
	adds	r3, r7, #0
	/* 466: s32 count = width; */
	mov	r2, r12
	/* 467: const u8 *line = texels + ((v >> 16) << shift); */
	asrs	r0, r5, #0x10
	ldr	r1, [sp, #0x20]		/* shift */
	lsls	r0, r1
	mov	r1, r10
	adds	r4, r1, r0
	/* 468: u32 x = u; */
	ldr	r1, [sp, #0x18]		/* u */
	/* 470: while (count != 0) */
	ldr	r0, [sp, #0x1c]		/* stepV */
	adds	r5, r5, r0
	subs	r6, #1
	cmp	r2, #0
	beq	.L0814815C
.L08148146:
	/* 472: u8 texel = line[x >> 16]; */
	lsrs	r0, r1, #0x10
	adds	r0, r4, r0
	ldrb	r0, [r0]
	/* 474: if (texel != 0) */
	cmp	r0, #0
	beq	.L08148152
	/* 475: *(u8 *)out = texel; */
	strb	r0, [r3]
.L08148152:
	/* 476: out++; */
	adds	r3, #2
	/* 477: x += stepU; */
	add	r1, r8
	/* 478: count--; */
	subs	r2, #1
	/* 479: the block's end */
	cmp	r2, #0
	bne	.L08148146
.L0814815C:
	/* 480: row += halfPitch; */
	add	r7, r9
	/* 482: } while (--height != 0); */
	cmp	r6, #0
	bne	.L0814812C
	/* 483: return 0; */
	movs	r0, #0
.L08148164:
	/* 484: the function's end */
	add	sp, #0x28
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r1}
	bx	r1
	.size	Blit_Stretch, .-Blit_Stretch
