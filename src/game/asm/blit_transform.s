/* rom:0x148700..0x148884 -- a picture drawn over a rectangle with the rectangle's own steps, so
 * turned or slanted, texel 0 left undrawn.
 *
 * Argument: r0 the blit (the page, the rectangle with its four steps, the part of the picture, its
 * texels). Answers 0, -1 for an empty rectangle, -5 when the page's clipping rectangle leaves
 * nothing. Nothing in the cartridge calls it.
 *
 * The rectangle carries a step in u and in v for each column and for each row; the cuts move the
 * picture's start along both. Each row writes one texel of two, as blit_stretch.s does.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/engine_blits_08147FE8.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            dest, target
 *   r1            source
 *   r2            left
 *   r3            skip
 *   r4            u, out
 *   r5            v
 *   r6            bottom, x
 *   r7            count
 *   r8            top, texels
 *   r9            right, shift
 *   r10           row
 *   r12           height
 *   [sp, #0x0]    blit
 *   [sp, #0x4]    width
 *   [sp, #0x8]    stepUx
 *   [sp, #0xC]    stepVx
 *   [sp, #0x10]   stepUy
 *   [sp, #0x14]   stepVy
 *   [sp, #0x18]   pixels
 *   [sp, #0x1C]   nextU
 *   [sp, #0x20]   nextV
 *   [sp, #0x28]   clip */

	.syntax unified
	.text
	.thumb
	.global Blit_Transform
	.type	Blit_Transform, %function
	.thumb_func
Blit_Transform:

	/* rom:0x148700 -- the picture drawn over a rectangle of a halfword page with the
	 * rectangle's own steps (a turned or slanted picture), clipped to the page's rectangle;
	 * texel 0 is left undrawn. */
	/* 603: s32 Blit_Transform(struct ScaledBlit *blit) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x2c
	str	r0, [sp]		/* blit */
	/* 605: const struct AffineRect *dest = blit->dest; */
	ldr	r0, [r0, #0xc]
	/* 606: const struct BlitSource *source = &blit->source; */
	ldr	r1, [sp]		/* blit */
	adds	r1, #0x10
	/* 607: s32 left = dest->left; */
	ldr	r2, [r0]
	/* 608: s32 top = dest->top; */
	ldr	r3, [r0, #4]
	mov	r8, r3
	/* 609: s32 right = dest->right; */
	ldr	r7, [r0, #8]
	mov	r9, r7
	/* 610: s32 bottom = dest->bottom; */
	ldr	r6, [r0, #0xc]
	/* 611: s32 width = right - left; */
	mov	r3, r9
	subs	r3, r3, r2
	str	r3, [sp, #4]		/* width */
	/* 612: s32 height = bottom - top; */
	mov	r7, r8
	subs	r7, r6, r7
	mov	r12, r7
	/* 626: if (width == 0 || height == 0) */
	cmp	r3, #0
	beq	.L08148734
	cmp	r7, #0
	bne	.L0814873A
.L08148734:
	/* 627: return BLIT_EMPTY; */
	movs	r0, #1
	rsbs	r0, r0, #0
	b	.L08148874
.L0814873A:
	/* 628: stepUx = dest->stepUx; */
	ldr	r3, [r0, #0x10]
	str	r3, [sp, #8]		/* stepUx */
	/* 629: stepVx = dest->stepVx; */
	ldr	r7, [r0, #0x14]
	str	r7, [sp, #0xc]		/* stepVx */
	/* 630: stepUy = dest->stepUy; */
	ldr	r3, [r0, #0x18]
	str	r3, [sp, #0x10]		/* stepUy */
	/* 631: stepVy = dest->stepVy; */
	ldr	r0, [r0, #0x1c]
	str	r0, [sp, #0x14]		/* stepVy */
	/* 632: v = source->y; */
	ldr	r5, [r1, #4]
	/* 633: u = source->x; */
	ldr	r7, [sp]		/* blit */
	ldr	r4, [r7, #0x10]
	/* 634: target = blit->target; */
	ldr	r0, [r7, #8]
	/* 635: pixels = target->pixels; */
	ldr	r1, [r0]
	str	r1, [sp, #0x18]		/* pixels */
	/* 636: pitch = target->pitch; */
	ldr	r3, [r0, #0xc]
	mov	r10, r3
	/* 637: clip = target->clip; */
	ldr	r0, [r0, #4]
	str	r0, [sp, #0x28]		/* clip */
	/* 638: if (top < clip->top) */
	ldr	r1, [r0, #4]
	cmp	r8, r1
	bge	.L08148788
	/* 640: s32 skip = clip->top - top; */
	mov	r7, r8
	subs	r3, r1, r7
	/* 642: if (bottom < clip->top) */
	cmp	r6, r1
	blt	.L081487FA

	/* matching: the step first. Its product's temporary takes r0, so the step prefers r0 and
	 * passes the preference on to the rectangle, whose last read it is: the rectangle then
	 * takes r0 (0x0814870E) and the blit is read back from the frame for the source
	 * (0x08148710) */
	/* 649: v += stepVy * skip; */
	ldr	r7, [sp, #0x14]		/* stepVy */
	adds	r0, r3, #0
	muls	r0, r7, r0
	mov	r8, r0
	add	r5, r8
	/* 650: u += skip * stepUy; */
	ldr	r7, [sp, #0x10]		/* stepUy */
	adds	r0, r3, #0
	muls	r0, r7, r0
	mov	r8, r0
	add	r4, r8
	/* 651: top = clip->top; */
	mov	r8, r1
	/* 652: height -= skip; */
	mov	r0, r12
	subs	r0, r0, r3
	mov	r12, r0
.L08148788:
	/* 654: if (bottom >= clip->bottom) */
	ldr	r1, [sp, #0x28]		/* clip */
	ldr	r0, [r1, #0xc]
	cmp	r6, r0
	blt	.L0814879C
	/* 656: if (top >= clip->bottom) */
	cmp	r8, r0
	bge	.L081487FA
	/* 658: height -= bottom - clip->bottom; */
	subs	r0, r6, r0
	mov	r3, r12
	subs	r3, r3, r0
	mov	r12, r3
.L0814879C:
	/* 660: if (left < clip->left) */
	ldr	r7, [sp, #0x28]		/* clip */
	ldr	r1, [r7]
	cmp	r2, r1
	bge	.L081487C8
	/* 662: s32 skip = clip->left - left; */
	subs	r3, r1, r2
	/* 664: if (right < clip->left || width == 0) */
	cmp	r9, r1
	blt	.L081487FA
	ldr	r0, [sp, #4]		/* width */
	cmp	r0, #0
	beq	.L081487FA
	/* 666: v += skip * stepVx; */
	ldr	r2, [sp, #0xc]		/* stepVx */
	adds	r0, r3, #0
	muls	r0, r2, r0
	adds	r5, r5, r0
	/* 667: u += skip * stepUx; */
	ldr	r7, [sp, #8]		/* stepUx */
	adds	r0, r3, #0
	muls	r0, r7, r0
	adds	r4, r4, r0
	/* 668: left = clip->left; */
	adds	r2, r1, #0
	/* 669: width -= skip; */
	ldr	r0, [sp, #4]		/* width */
	subs	r0, r0, r3
	str	r0, [sp, #4]		/* width */
.L081487C8:
	/* 671: if (right >= clip->right) */
	ldr	r1, [sp, #0x28]		/* clip */
	ldr	r0, [r1, #8]
	cmp	r9, r0
	blt	.L081487DE
	/* 673: if (left >= clip->right) */
	cmp	r2, r0
	bge	.L081487FA
	/* 675: width -= right - clip->right; */
	mov	r3, r9
	subs	r0, r3, r0
	ldr	r7, [sp, #4]		/* width */
	subs	r7, r7, r0
	str	r7, [sp, #4]		/* width */
.L081487DE:
	/* 677: stepUx <<= 1; */
	ldr	r0, [sp, #8]		/* stepUx */
	lsls	r0, r0, #1
	str	r0, [sp, #8]		/* stepUx */
	/* 678: stepVx <<= 1; */
	ldr	r1, [sp, #0xc]		/* stepVx */
	lsls	r1, r1, #1
	str	r1, [sp, #0xc]		/* stepVx */
	/* 679: width >>= 1; */
	ldr	r3, [sp, #4]		/* width */
	asrs	r3, r3, #1
	str	r3, [sp, #4]		/* width */
	/* 683: if (width <= 0 || height <= 0) */
	cmp	r3, #0
	ble	.L081487FA
	mov	r7, r12
	cmp	r7, #0
	bgt	.L08148800
.L081487FA:
	/* 684: return BLIT_CLIPPED; */
	movs	r0, #5
	rsbs	r0, r0, #0
	b	.L08148874
.L08148800:
	mov	r1, r10

	/* matching: the left edge's half first (see the header) */
	/* 687: row = (u16 *)pixels + ((left >> 1) + top * halfPitch); */
	asrs	r0, r1, #1
	mov	r1, r8
	muls	r1, r0, r1
	asrs	r2, r2, #1
	adds	r1, r1, r2
	lsls	r1, r1, #1
	ldr	r2, [sp, #0x18]		/* pixels */
	adds	r2, r2, r1
	mov	r10, r2
	lsls	r0, r0, #1
	str	r0, [sp, #0x24]
.L08148818:
	/* 690: s32 count = width; */
	ldr	r7, [sp, #4]		/* width */
	/* 691: s32 x = u; */
	adds	r6, r4, #0
	/* 692: s32 shift = blit->rowShift; */
	ldr	r3, [sp]		/* blit */
	ldrh	r3, [r3, #0x24]
	mov	r9, r3
	/* 693: const u8 *texels = blit->texels; */
	ldr	r0, [sp]		/* blit */
	ldr	r0, [r0, #0x28]
	mov	r8, r0
	/* 694: u16 *out = row; */
	mov	r4, r10
	ldr	r2, [sp, #8]		/* stepUx */
	ldr	r3, [sp, #0xc]		/* stepVx */

	/* matching: declared before the steps (see the header) */
	/* 696: s32 nextU = x + stepUy; */
	ldr	r1, [sp, #0x10]		/* stepUy */
	adds	r1, r6, r1
	str	r1, [sp, #0x1c]		/* nextU */
	/* 699: s32 nextV = v + stepVy; */
	ldr	r0, [sp, #0x14]		/* stepVy */
	adds	r0, r5, r0
	str	r0, [sp, #0x20]		/* nextV */
	/* 701: while (count != 0) */
	movs	r1, #1
	rsbs	r1, r1, #0
	add	r12, r1
	cmp	r7, #0
	beq	.L08148864
.L08148844:
	/* 703: u8 texel = *(texels + ((v >> 16) << shift) + (x >> 16)); */
	asrs	r0, r5, #0x10
	mov	r1, r9
	lsls	r0, r1
	asrs	r1, r6, #0x10
	add	r0, r8
	adds	r0, r0, r1
	ldrb	r0, [r0]
	/* 705: if (texel != 0) */
	cmp	r0, #0
	beq	.L08148858
	/* 706: *(u8 *)out = texel; */
	strb	r0, [r4]
.L08148858:
	/* 707: out++; */
	adds	r4, #2
	/* 708: x += du; */
	adds	r6, r6, r2
	/* 709: v += dv; */
	adds	r5, r5, r3
	/* 710: count--; */
	subs	r7, #1
	/* 711: the block's end */
	cmp	r7, #0
	bne	.L08148844
.L08148864:
	/* 712: u = nextU; */
	ldr	r4, [sp, #0x1c]		/* nextU */
	/* 713: v = nextV; */
	ldr	r5, [sp, #0x20]		/* nextV */
	/* 714: row += halfPitch; */
	ldr	r2, [sp, #0x24]
	add	r10, r2
	/* 715: if (--height == 0) */
	mov	r3, r12
	cmp	r3, #0
	bne	.L08148818
	/* 716: return 0; */
	movs	r0, #0
.L08148874:
	/* 718: the function's end */
	add	sp, #0x2c
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r1}
	bx	r1
	.size	Blit_Transform, .-Blit_Transform
