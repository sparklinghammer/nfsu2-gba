/* rom:0x149728..0x1498F4 -- a sector's points turned into the view.
 *
 * Arguments: r0 the world, r1 unused, r2 the points, r3 how many. Answers 0 when a point is too
 * far (depth 0x6000 or more), 1 when one is near (below 0x200), else 2. Render_DrawBox
 * (render_box.c) calls it.
 *
 * Each point takes two rows of the view's rotation and the translation; its four heights are
 * raised by the edge it lies on. Each projected record then takes the next one's x and depth, the
 * last the first's, so that a wall finds both its ends in one record.
 *
 * The C gives the same instructions in the same order; only registers differ.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_points_08149728.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            z, depth
 *   r1            view
 *   r2            previous, px
 *   r4            point
 *   r5            edge
 *   r6            high
 *   r8            count
 *   [sp, #0x4]    near
 *   [sp, #0x8]    total
 *   [sp, #0xC]    tz
 *   [sp, #0x10]   m8
 *   [sp, #0x14]   m2
 *   [sp, #0x18]   ty
 *   [sp, #0x1C]   tx
 *   [sp, #0x20]   m6
 *   [sp, #0x24]   m0
 *   [sp, #0x28]   world */

	.syntax unified
	.text
	.arm
	.global Render_ViewSectorPoints
	.type	Render_ViewSectorPoints, %function
Render_ViewSectorPoints:
	/* 152: s32 Render_ViewSectorPoints(struct RenderWorld *world, s32 unused, const struct
	 * RenderVertex *point, s32 count) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	sub	sp, sp, #0x2c
	str	r0, [sp, #0x28]		/* world */
	/* 154: const struct RenderView *view = world->view; */
	ldr	r1, [r0, #0x54]
	/* 155: struct RenderProjected *out = world->projected; */
	ldr	lr, [r0, #0x68]
	/* 156: s32 m0 = view->m[0]; */
	ldr	r0, [r1]
	str	r0, [sp, #0x24]		/* m0 */
	/* 157: s32 m6 = view->m[6]; */
	ldr	r0, [r1, #0x18]
	str	r0, [sp, #0x20]		/* m6 */
	/* 158: s32 tx = view->translation[0]; */
	ldr	r0, [r1, #0x24]
	str	r0, [sp, #0x1c]		/* tx */
	/* 152: s32 Render_ViewSectorPoints(struct RenderWor ... */
	mov	r4, r2
	/* 159: s32 ty = view->translation[1]; */
	ldr	r2, [r1, #0x28]
	str	r2, [sp, #0x18]		/* ty */
	/* 152: s32 Render_ViewSectorPoints(struct RenderWor ... */
	mov	r8, r3
	/* 160: s32 m2 = view->m[2]; */
	ldr	r3, [r1, #8]
	str	r3, [sp, #0x14]		/* m2 */
	/* 164: s32 near = 0; */
	mov	r0, #0
	str	r0, [sp, #4]		/* near */
	/* 161: s32 m8 = view->m[8]; */
	ldr	r2, [r1, #0x20]
	str	r2, [sp, #0x10]		/* m8 */
	/* 162: s32 tz = view->translation[2]; */
	ldr	r1, [r1, #0x2c]
	str	r1, [sp, #0xc]		/* tz */
	/* 163: s32 total = count; */
	str	r8, [sp, #8]		/* total */
	/* 167: for (; count != 0; count--) */
	cmp	r8, r0
	beq	.L0814989C
	mov	r3, #0xff00
	add	r3, r3, #0xff
	mov	r9, #0x5f00
	add	r9, r9, #0xff
	mov	r10, #0x1fc
	add	r10, r10, #3
	str	r3, [sp]
.L081497AC:
	/* 176: if (point->edge == NONE) */
	ldrh	r3, [r4, #0x2a]
	ldr	r0, [sp]
	cmp	r3, r0
	/* 177: edge = NULL; */
	moveq	r5, #0
	/* 179: edge = &world->edges[point->edge]; */
	ldrne	r1, [sp, #0x28]		/* world */
	ldrhne	r2, [r4, #0x2a]
	ldrne	r3, [r1, #0x18]
	addne	r5, r3, r2, lsl #5
	/* 180: low = ty; */
	ldr	r6, [sp, #0x18]		/* ty */
	/* 181: x = point->x + tx; */
	ldm	r4, {r2, r3}
	ldr	r0, [sp, #0x1c]		/* tx */
	/* 184: if (edge != NULL) */
	cmp	r5, #0
	/* 183: z = point->z + tz; */
	ldr	r1, [sp, #0xc]		/* tz */
	/* 182: high = ty; */
	mov	r7, r6
	/* 181: x = point->x + tx; */
	add	r12, r2, r0
	/* 183: z = point->z + tz; */
	add	r0, r3, r1
	/* 184: if (edge != NULL) */
	beq	.L08149810
	/* 186: low += edge->low; */
	ldrsh	r3, [r5]
	/* 187: z += edge->z; */
	ldrsh	r2, [r5, #2]
	/* 188: x += edge->x; */
	ldrsh	r1, [r5, #8]
	/* 186: low += edge->low; */
	add	r12, r12, r3
	/* 187: z += edge->z; */
	add	r0, r0, r2
	/* 189: high += edge->high; */
	ldrsh	r3, [r5, #0xa]
	/* 188: x += edge->x; */
	add	r7, r6, r1
	/* 189: high += edge->high; */
	add	r6, r6, r3
.L08149810:
	/* 192: px = (x * m0 + z * m6) >> 14; */
	ldr	r3, [sp, #0x20]		/* m6 */
	mul	r3, r0, r3
	/* 191: depth = (x * m2 + z * m8) >> 14; */
	ldr	r1, [sp, #0x10]		/* m8 */
	mul	r1, r0, r1
	/* 192: px = (x * m0 + z * m6) >> 14; */
	ldr	r2, [sp, #0x24]		/* m0 */
	mla	r2, r12, r2, r3
	/* 191: depth = (x * m2 + z * m8) >> 14; */
	ldr	r0, [sp, #0x14]		/* m2 */
	mla	r0, r12, r0, r1
	/* 192: px = (x * m0 + z * m6) >> 14; */
	asr	r2, r2, #0xe
	/* 193: out->x = px; */
	strh	r2, [lr]
	/* 194: out->height08 = point->height08 + low; */
	ldrh	r3, [r4, #8]
	add	r3, r3, r7
	strh	r3, [lr, #8]
	/* 195: out->height0C = point->height0A + high; */
	ldrh	r2, [r4, #0xa]
	add	r2, r2, r6
	strh	r2, [lr, #0xc]
	/* 196: out->height0A = point->height0C + low; */
	ldrh	r3, [r4, #0xc]
	add	r3, r3, r7
	strh	r3, [lr, #0xa]
	/* 197: out->height0E = point->height0E + high; */
	ldrh	r2, [r4, #0xe]
	/* 191: depth = (x * m2 + z * m8) >> 14; */
	asr	r0, r0, #0xe
	/* 197: out->height0E = point->height0E + high; */
	add	r2, r2, r6
	strh	r2, [lr, #0xe]
	/* 198: if (depth >= FAR_DEPTH) */
	cmp	r0, r9
	/* 199: return 0; */
	movgt	r0, #0
	bgt	.L081498E8
	/* 200: if (depth <= NEAR_DEPTH - 1) */
	ldr	r2, [sp, #4]		/* near */
	cmp	r0, r10
	movle	r2, #1
	str	r2, [sp, #4]		/* near */
	/* 204: point++; */
	add	r4, r4, #0x44
	/* 202: out->depth = depth; */
	strh	r0, [lr, #4]
	/* 167: for (; count != 0; count--) */
	subs	r8, r8, #1
	/* 203: out++; */
	add	lr, lr, #0x34
	/* 167: for (; count != 0; count--) */
	bne	.L081497AC
.L0814989C:

	/* Each record learns its successor's x and depth, the last the first's. */
	/* 208: count = total; */
	ldr	r8, [sp, #8]		/* total */
	/* 209: previous = out - 1; */
	sub	r2, lr, #0x34
	/* 210: out -= count; */
	add	r3, r8, r8, lsl #1
	add	r3, r8, r3, lsl #2
	sub	lr, lr, r3, lsl #2
	/* 211: for (; count != 0; count--) */
	cmp	r8, #0
	beq	.L081498D8
.L081498B8:
	/* 213: previous->nextX = out->x; */
	ldrh	r3, [lr]
	strh	r3, [r2, #2]
	/* 214: previous->nextDepth = out->depth; */
	ldrh	r0, [lr, #4]
	strh	r0, [r2, #6]
	/* 211: for (; count != 0; count--) */
	subs	r8, r8, #1
	/* 215: previous = out; */
	mov	r2, lr
	/* 216: out++; */
	add	lr, lr, #0x34
	/* 211: for (; count != 0; count--) */
	bne	.L081498B8
.L081498D8:
	/* 218: return near ? 1 : 2; */
	ldr	r1, [sp, #4]		/* near */
	cmp	r1, #0
	moveq	r0, #2
	movne	r0, #1
.L081498E8:
	add	sp, sp, #0x2c
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_ViewSectorPoints, .-Render_ViewSectorPoints
