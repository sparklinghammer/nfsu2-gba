/* rom:0x14B8F8..0x14BB00 -- the next edge of one side of a floor's or a ceiling's polygon.
 *
 * Arguments: r0 the side, r1 (reversed) and r2 (left), which together give the direction round the
 * polygon. Answers 1, or 0 when no edge is left or the polygon is under the view. Render_DrawFlat
 * (render_floor.c) calls it for both sides and draws the rows between them.
 *
 * The points are gone through until one lies lower than the side. The edge's start, its steps a
 * row in x, u, v and the depth's inverse, and its first row are then written, the start moved down
 * to the view's top when the edge begins above it.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_flatside_0814B8F8.c, the whole routine; the number before a statement is
 * its line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r1            cut
 *   r3            inverse
 *   r4            index
 *   r5            side
 *   r6            from
 *   r7            to
 *   r8            inverseDepth
 *   r9            v
 *   r10           x
 *   r12           left
 *   [sp, #0x0]    u
 *   [sp, #0x4]    top
 *   [sp, #0x8]    surface
 *   [sp, #0xC]    y
 *   [sp, #0x10]   edges
 *   [sp, #0x14]   height */

	.syntax unified
	.text
	.arm
	.global Render_NextFlatEdge
	.type	Render_NextFlatEdge, %function
Render_NextFlatEdge:
	/* 111: s32 Render_NextFlatEdge(struct FlatSide *side, s32 reversed, s32 left) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	sub	sp, sp, #0x18
	mov	r5, r0
	/* 114: s32 index = side->index; */
	ldr	r4, [r5, #8]
	/* 115: const struct FlatPoint *points = side->points; */
	ldr	lr, [r5, #0x28]
	/* 116: const struct FlatPoint *to = &points[index]; */
	add	r3, r4, r4, lsl #1
	add	r7, lr, r3, lsl #3
	/* 129: if (to->y >= side->bottom) */
	ldr	r0, [r7, #4]
	ldr	r3, [r5, #0x34]
	/* 117: s32 height = 0; */
	mov	r12, #0
	str	r12, [sp, #0x14]	/* height */
	/* 118: s32 edges = side->edges; */
	ldr	r12, [r5, #0x20]
	str	r12, [sp, #0x10]	/* edges */
	/* 129: if (to->y >= side->bottom) */
	cmp	r0, r3
	/* 122: const struct FlatSurface *surface = side->surface; */
	ldr	r0, [r5, #0x44]
	str	r0, [sp, #8]		/* surface */
	/* 123: s32 top = side->top; */
	ldr	r3, [r5, #0x30]
	str	r3, [sp, #4]		/* top */
	/* 111: s32 Render_NextFlatEdge(struct FlatSide *sid ... */
	mov	r12, r2
	/* 129: if (to->y >= side->bottom) */
	blt	.L0814B950
.L0814B948:
	/* 130: return 0; */
	mov	r0, #0
	b	.L0814BAEC
.L0814B950:
	/* 133: if (reversed) */
	cmp	r1, #0
	beq	.L0814B964
	/* 135: if (left) */
	cmp	r12, #0
	bne	.L0814B97C
	/* 147: the block's end */
	b	.L0814B96C
.L0814B964:
	/* 150: if (left) */
	cmp	r12, #0
	beq	.L0814B97C
.L0814B96C:
	/* 153: if (index < 0) */
	subs	r4, r4, #1
	/* 154: index += side->count; */
	ldrmi	r3, [r5, #0x2c]
	addmi	r4, r4, r3
	/* 155: the block's end */
	b	.L0814B990
.L0814B97C:
	/* 159: if (index >= side->count) */
	ldr	r2, [r5, #0x2c]
	/* 158: index++; */
	add	r4, r4, #1
	/* 160: index -= side->count; */
	rsb	r3, r2, r4
	/* 159: if (index >= side->count) */
	cmp	r4, r2
	movhs	r4, r3
.L0814B990:
	/* 163: if (--edges < 0) */
	ldr	r0, [sp, #0x10]		/* edges */
	subs	r0, r0, #1
	str	r0, [sp, #0x10]		/* edges */
	bmi	.L0814B948
	/* 165: from = to; */
	mov	r6, r7
	/* 166: to = &points[index]; */
	add	r3, r4, r4, lsl #1
	add	r7, lr, r3, lsl #3
	/* 167: if (to->y < top) */
	ldr	r0, [r7, #4]
	ldr	r2, [sp, #4]		/* top */
	cmp	r0, r2
	/* 168: height = 0; */
	movlt	r3, #0
	strlt	r3, [sp, #0x14]		/* height */
	/* 170: height = to->y - from->y; */
	ldrge	r3, [r6, #4]
	rsbge	r0, r3, r0
	strge	r0, [sp, #0x14]		/* height */
	/* 171: } while (height <= 0); */
	ldr	r0, [sp, #0x14]		/* height */
	cmp	r0, #0
	ble	.L0814B950
	ldr	r10, [r6]
	/* 173: inverse = sReciprocals[height] >> 8; */
	ldr	r1, .L0814BAF0		/* =sReciprocals */
	/* 172: x = from->x; */
	ldr	r2, [r7]
	/* 173: inverse = sReciprocals[height] >> 8; */
	ldr	r3, [r1, r0, lsl #2]
	/* 174: side->dx = (to->x - x) * inverse; */
	rsb	r2, r10, r2
	asr	r3, r3, #8
	mul	r1, r3, r2
	ldr	r2, [r6, #4]
	str	r2, [sp, #0xc]		/* y */
	str	r1, [r5, #0x10]
	/* 176: u = from->u; */
	ldr	r3, [r6, #0x10]
	str	r3, [sp]		/* u */
	/* 177: side->du = Render_DivideLong24(to->u - u, height); */
	ldr	r0, [r7, #0x10]
	ldr	r1, [sp, #0x14]		/* height */
	rsb	r0, r3, r0
	bl	Render_DivideLong24
	str	r0, [r5, #0x14]
	/* 178: v = from->v; */
	ldr	r9, [r6, #0x14]
	/* 179: side->dv = Render_DivideLong24(to->v - v, height); */
	ldr	r0, [r7, #0x14]
	ldr	r1, [sp, #0x14]		/* height */
	rsb	r0, r9, r0
	bl	Render_DivideLong24
	str	r0, [r5, #0x18]
	/* 180: inverseDepth = from->inverseDepth; */
	ldr	r8, [r6, #0xc]
	/* 181: side->dInverseDepth = Render_DivideLong24(to->inverseDepth - inverseDepth,
	 * height); */
	ldr	r0, [r7, #0xc]
	ldr	r1, [sp, #0x14]		/* height */
	rsb	r0, r8, r0
	bl	Render_DivideLong24
	str	r0, [r5, #0x1c]

	/* matching: the cut is the else arm, the other arm a dead store that keeps a label at
	 * the cut's start until reload (see above). */
	/* 185: if (from->y >= top) */
	ldr	r12, [sp, #4]		/* top */
	ldr	r3, [r6, #4]
	/* 182: x <<= 16; */
	lsl	r10, r10, #0x10
	/* 185: if (from->y >= top) */
	cmp	r3, r12
	bge	.L0814BAA0
	/* 189: cut = top - from->y; */
	ldr	r2, [sp, #4]		/* top */
	rsb	r1, r3, r2
	/* 190: inverseDepth += side->dInverseDepth * cut; */
	mla	r8, r1, r0, r8
	/* 191: x += side->dx * cut; */
	ldr	r3, [r5, #0x10]
	mla	r10, r1, r3, r10
	/* 192: u += side->du * cut; */
	ldr	r2, [r5, #0x14]
	ldr	r3, [sp]		/* u */
	mla	r3, r1, r2, r3
	/* 193: y = top; */
	ldr	r12, [sp, #4]		/* top */
	str	r12, [sp, #0xc]		/* y */
	ldr	r0, [sp, #0x14]		/* height */
	/* 192: u += side->du * cut; */
	str	r3, [sp]		/* u */
	/* 195: v += side->dv * cut; */
	ldr	r3, [r5, #0x18]
	/* 194: height -= cut; */
	rsb	r0, r1, r0
	str	r0, [sp, #0x14]		/* height */
	/* 195: v += side->dv * cut; */
	mla	r9, r1, r3, r9
.L0814BAA0:
	/* 197: side->edges = edges; */
	ldr	r1, [sp, #0x10]		/* edges */
	str	r1, [r5, #0x20]
	/* 198: side->index = index; */
	str	r4, [r5, #8]
	/* 199: side->x = x; */
	str	r10, [r5]
	ldr	r2, [sp, #0xc]		/* y */
	str	r2, [r5, #0xc]
	/* 200: side->row = surface->pixels + surface->pitch * y; */
	ldr	r12, [sp, #8]		/* surface */
	ldr	r1, [sp, #0xc]		/* y */
	ldr	r3, [r12, #0xc]
	ldr	r2, [r12]
	mla	r1, r3, r1, r2
	/* 202: side->u = u; */
	ldr	r0, [sp]		/* u */
	str	r0, [r5, #0x38]
	/* 203: side->v = v; */
	str	r9, [r5, #0x3c]
	/* 204: side->inverseDepth = inverseDepth; */
	str	r8, [r5, #0x40]
	/* 205: side->height = height; */
	ldr	r2, [sp, #0x14]		/* height */
	str	r2, [r5, #4]
	/* 206: return 1; */
	mov	r0, #1
	/* 200: side->row = surface->pixels + surface->pitch ... */
	str	r1, [r5, #0x24]
.L0814BAEC:
	/* 206: return 1; */
	b	.L0814BAF4
.L0814BAF0:	.4byte	sReciprocals
.L0814BAF4:
	add	sp, sp, #0x18
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_NextFlatEdge, .-Render_NextFlatEdge
