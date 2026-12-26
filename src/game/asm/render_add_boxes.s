/* rom:0x14B500..0x14B8F8 -- the screen boxes seen through a box: one for each opening of its
 * sector.
 *
 * Arguments: r0 the world, r1 the box's sector, r2 where the next box goes (moved past those
 * written), r3 the box, [sp] the count of boxes, [sp, #4] set for the first box, whose openings
 * may have their ends in either order. Answers the new count. Render_ListBoxes (render_boxlist.c)
 * calls it.
 *
 * Each edge of the sector that opens on another is projected: its two ends turned into the view,
 * cut at the near plane, divided into columns. When the columns overlap the box, a box is written
 * for the sector across, with the same rows and one level more, and noted in the group table
 * (eight bytes a sector: a count, then up to seven numbers). The walk stops at the first edge too
 * far away.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_addboxes_0814B500.c, the whole routine; the number before a statement is
 * its line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            view
 *   r1            group, i
 *   r2            other
 *   r3            z, swap
 *   r4            near
 *   r7            px0
 *   r8            x1
 *   r9            world
 *   r10           add
 *   [sp, #0x4]    clip
 *   [sp, #0x8]    first, centre
 *   [sp, #0xC]    across
 *   [sp, #0x10]   point
 *   [sp, #0x14]   points
 *   [sp, #0x18]   point0
 *   [sp, #0x1C]   tz
 *   [sp, #0x20]   m8
 *   [sp, #0x24]   m2
 *   [sp, #0x28]   tx
 *   [sp, #0x2C]   m6
 *   [sp, #0x30]   m0
 *   [sp, #0x34]   focal
 *   [sp, #0x38]   box
 *   [sp, #0x3C]   next
 *   [sp, #0x60]   count */

	.syntax unified
	.text
	.arm
	.global Render_AddBoxes
	.type	Render_AddBoxes, %function
Render_AddBoxes:
	/* 126: u32 Render_AddBoxes(struct RenderBoxWorld *world, u32 group, struct RenderBox
	 * **next, struct RenderBox *box, u32 count, s32 first) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	sub	sp, sp, #0x40
	mov	r9, r0
	/* 128: s32 focal = world->screen->focal; */
	ldr	r12, [r9, #0x50]
	/* 129: const struct RenderView *view = world->view; */
	ldr	r0, [r9, #0x54]
	/* 128: s32 focal = world->screen->focal; */
	ldr	r12, [r12, #0x1c]
	str	r12, [sp, #0x34]	/* focal */
	/* 130: s32 m0 = view->m[0]; */
	ldr	r5, [r0]
	str	r5, [sp, #0x30]		/* m0 */
	/* 131: s32 m6 = view->m[6]; */
	ldr	r12, [r0, #0x18]
	str	r12, [sp, #0x2c]	/* m6 */
	/* 132: s32 tx = view->t[0]; */
	ldr	r5, [r0, #0x24]
	str	r5, [sp, #0x28]		/* tx */
	/* 136: struct RenderNode *node = &world->nodes[group]; */
	ldr	lr, [r9, #0x14]
	/* 133: s32 m2 = view->m[2]; */
	ldr	r12, [r0, #8]
	/* 136: struct RenderNode *node = &world->nodes[group]; */
	add	r1, r1, r1, lsl #1
	/* 133: s32 m2 = view->m[2]; */
	str	r12, [sp, #0x24]	/* m2 */
	/* 136: struct RenderNode *node = &world->nodes[group]; */
	lsl	r1, r1, #4
	/* 134: s32 m8 = view->m[8]; */
	ldr	r5, [r0, #0x20]
	/* 136: struct RenderNode *node = &world->nodes[group]; */
	add	r4, lr, r1
	/* 142: if (node->ceiling == 0) */
	ldrh	r12, [r4, #8]
	/* 134: s32 m8 = view->m[8]; */
	str	r5, [sp, #0x20]		/* m8 */
	/* 135: s32 tz = view->t[2]; */
	ldr	r0, [r0, #0x2c]
	str	r0, [sp, #0x1c]		/* tz */
	/* 126: u32 Render_AddBoxes(struct RenderBoxWorld *w ... */
	str	r2, [sp, #0x3c]		/* next */
	/* 138: struct RenderVertex *point0 = &world->points[node->first]; */
	ldrh	r2, [lr, r1]
	/* 126: u32 Render_AddBoxes(struct RenderBoxWorld *w ... */
	str	r3, [sp, #0x38]		/* box */
	/* 138: struct RenderVertex *point0 = &world->points ... */
	ldr	r3, [r9, #0x10]
	cmp	r12, #0
	/* 137: s32 points = node->count; */
	ldrh	r12, [r4, #2]
	/* 138: struct RenderVertex *point0 = &world->points ... */
	add	r2, r2, r2, lsl #4
	/* 137: s32 points = node->count; */
	str	r12, [sp, #0x14]	/* points */
	/* 138: struct RenderVertex *point0 = &world->points ... */
	add	r2, r3, r2, lsl #2
	str	r2, [sp, #0x18]		/* point0 */
	ldrh	r3, [r4, #4]
	ldr	r0, [sp, #0x3c]		/* next */
	mov	r1, #0
	ldr	r10, [r0]
	/* 142: if (node->ceiling == 0) */
	cmp	r3, r1
	/* 143: world->noCeiling = 1; */
	moveq	r2, #1
	strheq	r2, [r9, #0xf6]
	/* 145: world->left = box->low; */
	ldr	r3, [sp, #0x38]		/* box */
	ldrh	r3, [r3, #2]
	strh	r3, [r9, #0xe2]
	/* 146: world->right = box->high; */
	ldr	r5, [sp, #0x38]		/* box */
	ldrh	r5, [r5, #4]
	strh	r5, [r9, #0xe4]
	/* 147: world->top = box->top; */
	ldr	r12, [sp, #0x38]	/* box */
	ldrh	r12, [r12, #6]
	strh	r12, [r9, #0xe6]
	/* 148: world->bottom = box->bottom; */
	ldr	r0, [sp, #0x38]		/* box */
	ldrh	r0, [r0, #8]
	strh	r0, [r9, #0xe8]
	b	.L0814B8D4
.L0814B5D8:
	/* 151: struct RenderVertex *point = &point0[i]; */
	add	r3, r1, r1, lsl #4
	lsl	r0, r3, #2
	ldr	r3, [sp, #0x18]		/* point0 */
	add	r3, r3, r0
	str	r3, [sp, #0x10]		/* point */
	/* 156: if (across == NONE) */
	mov	r2, #0xff00
	/* 152: u32 across = point->across; */
	ldrh	r5, [r3, #0x30]
	/* 156: if (across == NONE) */
	add	r2, r2, #0xff
	/* 152: u32 across = point->across; */
	str	r5, [sp, #0xc]		/* across */
	/* 156: if (across == NONE) */
	add	r1, r1, #1
	str	r1, [sp]
	cmp	r5, r2
	beq	.L0814B8D0
	/* 158: z = point->z + tz; */
	ldr	r3, [r3, #4]
	ldr	r12, [sp, #0x1c]	/* tz */
	ldr	r2, [sp, #0x2c]		/* m6 */
	add	r3, r3, r12
	mul	r2, r3, r2
	ldr	r1, [sp, #0x20]		/* m8 */
	/* 160: depth0 = x * m2 + z * m8; */
	mul	r1, r3, r1
	ldr	r5, [sp, #0x18]		/* point0 */
	/* 159: x = point->x + tx; */
	ldr	r12, [sp, #0x28]	/* tx */
	ldr	r3, [r5, r0]
	ldr	lr, [sp, #0x24]		/* m2 */
	add	r3, r3, r12
	mla	lr, r3, lr, r1
	/* 160: depth0 = x * m2 + z * m8; */
	ldr	r12, [sp, #0x30]	/* m0 */
	mla	r12, r3, r12, r2
	/* 161: px0 = x * m0 + z * m6; */
	ldr	r0, [sp, #0x10]		/* point */
	ldr	r1, [sp]
	/* 162: if (i + 1 < points) */
	ldr	r3, [sp, #0x14]		/* points */
	mov	r2, r5
	ldr	r5, [sp, #0x1c]		/* tz */
	cmp	r1, r3
	addlo	r2, r0, #0x44
	/* 166: z = other->z + tz; */
	ldr	r3, [r2, #4]
	/* 168: px1 = x * m0 + z * m6; */
	ldr	r1, [sp, #0x2c]		/* m6 */
	/* 166: z = other->z + tz; */
	add	r3, r3, r5
	mul	r1, r3, r1
	ldr	r0, [sp, #0x20]		/* m8 */
	/* 168: px1 = x * m0 + z * m6; */
	mul	r0, r3, r0
	/* 167: x = other->x + tx; */
	ldr	r3, [r2]
	ldr	r2, [sp, #0x28]		/* tx */
	add	r3, r3, r2
	/* 168: px1 = x * m0 + z * m6; */
	ldr	r2, [sp, #0x30]		/* m0 */
	mla	r2, r3, r2, r1
	/* 169: depth1 = m2 * x + z * m8; */
	ldr	r5, [sp, #0x24]		/* m2 */
	mla	r3, r5, r3, r0
	/* 172: depth0 >>= 14; */
	asr	r8, r2, #0xe
	/* 173: centre = world->screen->centre; */
	ldr	r2, [r9, #0x50]
	/* 171: px0 >>= 14; */
	asr	r7, r12, #0xe
	/* 173: centre = world->screen->centre; */
	ldrsh	r12, [r2, #8]
	str	r12, [sp, #8]		/* first, centre */
	ldr	r4, [r2, #0x10]
	/* 175: depth1 >>= 14; */
	asr	r5, lr, #0xe
	asr	r6, r3, #0xe
	/* 176: if (depth1 > 0x6000 || depth0 > 0x6000) */
	cmp	r6, #0x6000
	movle	r3, #0
	movgt	r3, #1
	/* 178: if (depth1 < near && depth0 < near) */
	cmp	r5, #0x6000
	movgt	r3, #1
	cmp	r3, #0
	bne	.L0814B8E0
	cmp	r6, r4
	cmplt	r5, r4
	blt	.L0814B8D0
	/* 180: clip = 0; */
	str	r3, [sp, #4]		/* clip */
	/* 181: if (depth0 < near) */
	cmp	r5, r4
	bge	.L0814B718
	/* 184: px0 += Render_DivideLong24((near - depth0) * (px1 - px0), depth1 - depth0); */
	rsb	r2, r5, r4
	rsb	r3, r7, r8
	mul	r0, r2, r3
	/* 183: clip |= 8; */
	ldr	r2, [sp, #4]		/* clip */
	rsb	r1, r5, r6
	orr	r2, r2, #8
	str	r2, [sp, #4]		/* clip */
	/* 185: depth0 = near; */
	mov	r5, r4
	/* 184: px0 += Render_DivideLong24((near - depth0) * ... */
	bl	Render_DivideLong24
	add	r7, r7, r0
	/* 186: the block's end */
	b	.L0814B748
.L0814B718:
	/* 187: else if (depth1 < near) */
	cmp	r6, r4
	bge	.L0814B748
	/* 190: px1 -= Render_DivideLong24((near - depth1) * (px1 - px0), depth0 - depth1); */
	rsb	r2, r6, r4
	rsb	r3, r7, r8
	mul	r0, r2, r3
	/* 189: clip |= 16; */
	ldr	r3, [sp, #4]		/* clip */
	/* 190: px1 -= Render_DivideLong24((near - depth1) * ... */
	rsb	r1, r6, r5
	/* 189: clip |= 16; */
	orr	r3, r3, #0x10
	str	r3, [sp, #4]		/* clip */
	/* 191: depth1 = near; */
	mov	r6, r4
	/* 190: px1 -= Render_DivideLong24((near - depth1) * ... */
	bl	Render_DivideLong24
	rsb	r8, r0, r8
.L0814B748:
	/* 193: x0 = centre + (((sReciprocals[depth0] * focal) >> 7) * (px0 >> 1) >> 16); */
	ldr	r0, .L0814B854		/* =sReciprocals */
	ldr	r1, [sp, #0x34]		/* focal */
	ldr	r3, [r0, r5, lsl #2]
	mul	r1, r3, r1
	/* 194: x1 = centre + (((sReciprocals[depth1] * focal) >> 7) * (px1 >> 1) >> 16); */
	ldr	r2, [r0, r6, lsl #2]
	ldr	r3, [sp, #0x34]		/* focal */
	mul	r3, r2, r3
	asr	r0, r7, #1
	/* 193: x0 = centre + (((sReciprocals[depth0] * foca ... */
	asr	r1, r1, #7
	mul	r12, r1, r0
	/* 194: x1 = centre + (((sReciprocals[depth1] * foca ... */
	asr	r2, r8, #1
	asr	r3, r3, #7
	mul	r1, r3, r2
	/* 193: x0 = centre + (((sReciprocals[depth0] * foca ... */
	ldr	r5, [sp, #0x64]
	/* 195: if (first && x0 > x1) */
	ldr	r0, [sp, #8]		/* first, centre */
	cmp	r5, #0
	/* 193: x0 = centre + (((sReciprocals[depth0] * foca ... */
	add	r7, r0, r12, asr #16
	/* 194: x1 = centre + (((sReciprocals[depth1] * foca ... */
	add	r8, r0, r1, asr #16
	beq	.L0814B7A4
	/* 195: if (first && x0 > x1) */
	cmp	r7, r8
	/* 197: s32 swap = x0; */
	movgt	r3, r7
	/* 199: x0 = x1; */
	movgt	r7, r8
	/* 200: x1 = swap; */
	movgt	r8, r3
.L0814B7A4:
	/* 202: if (x0 >= x1) */
	cmp	r7, r8
	bge	.L0814B8D0
	/* 204: if (!(x1 >= world->left && x0 < world->right)) */
	ldrh	r3, [r9, #0xe2]
	ldrh	r2, [r9, #0xe4]
	cmp	r8, r3
	movlt	r3, #0
	movge	r3, #1
	cmp	r7, r2
	movge	r3, #0
	cmp	r3, #0
	beq	.L0814B8D0
	/* 206: add->flags = box->flags & 0x80; */
	ldr	r1, [sp, #0x38]		/* box */
	ldrh	r3, [r1, #0xa]
	and	r2, r3, #0x80
	strh	r2, [r10, #0xa]
	/* 207: if (point->flags & 0x800) */
	ldr	r5, [sp, #0x10]		/* point */
	ldrh	r3, [r5, #0x2e]
	tst	r3, #0x800
	beq	.L0814B7F8
	mov	r12, #0x80
	strh	r12, [r10, #0xa]
.L0814B7F8:
	/* 209: if (clip & 8) */
	ldr	r0, [sp, #4]		/* clip */
	tst	r0, #8
	ldrhne	r1, [r9, #0x58]
	strhne	r1, [r10, #2]
	bne	.L0814B824
	/* 211: else if (x0 < box->low) */
	ldr	r2, [sp, #0x38]		/* box */
	ldrsh	r3, [r2, #2]
	cmp	r7, r3
	ldrhlt	r3, [r2, #2]
	strhlt	r3, [r10, #2]
	strhge	r7, [r10, #2]
.L0814B824:
	/* 215: if (clip & 16) */
	ldr	r5, [sp, #4]		/* clip */
	tst	r5, #0x10
	/* 216: add->high = world->screenRight; */
	ldrhne	r12, [r9, #0x5a]
	strhne	r12, [r10, #4]
	bne	.L0814B85C
	/* 217: else if (x1 > box->high) */
	ldr	r0, [sp, #0x38]		/* box */
	ldrsh	r3, [r0, #4]
	cmp	r8, r3
	ble	.L0814B858
	/* 218: add->high = box->high; */
	ldrh	r1, [r0, #4]
	strh	r1, [r10, #4]
	b	.L0814B85C
.L0814B854:	.4byte	sReciprocals
.L0814B858:
	/* 220: add->high = x1; */
	strh	r8, [r10, #4]
.L0814B85C:
	/* 221: add->group = across; */
	ldr	r2, [sp, #0xc]		/* across */
	strh	r2, [r10]
	/* 222: add->top = world->screenTop; */
	ldrh	r3, [r9, #0x5c]
	strh	r3, [r10, #6]
	/* 223: add->bottom = world->screenBottom; */
	ldrh	r5, [r9, #0x5e]
	strh	r5, [r10, #8]
	/* 224: add->kind = box->kind + 1; */
	ldr	r12, [sp, #0x38]	/* box */
	ldrh	r3, [r12, #0xc]
	add	r3, r3, #1
	strh	r3, [r10, #0xc]
	/* 226: u8 *slots = &world->groups[across * 8]; */
	ldr	r0, [sp, #0xc]		/* across */
	ldr	r2, [r9, #0x64]
	lsl	r1, r0, #3
	/* 227: u8 n = ++slots[0]; */
	ldrb	r3, [r2, r1]
	add	r3, r3, #1
	strb	r3, [r2, r1]
	and	r2, r3, #0xff
	/* 229: if (n <= 7) */
	cmp	r2, #7
	bgt	.L0814B8C0
	/* 230: world->groups[across * 8 + n] = (add - world->boxes); */
	ldr	r3, [r9, #0x60]
	add	r1, r1, r2
	ldr	r2, [r9, #0x64]
	rsb	r3, r3, r10
	asr	r3, r3, #4
	strb	r3, [r2, r1]
.L0814B8C0:
	/* 233: count++; */
	ldr	r1, [sp, #0x60]		/* count */
	/* 232: add++; */
	add	r10, r10, #0x10
	/* 233: count++; */
	add	r1, r1, #1
	str	r1, [sp, #0x60]		/* count */
.L0814B8D0:
	/* 234: the block's end */
	ldr	r1, [sp]
.L0814B8D4:
	ldr	r2, [sp, #0x14]		/* points */
	cmp	r1, r2
	bne	.L0814B5D8
.L0814B8E0:
	/* 235: *next = add; */
	ldr	r3, [sp, #0x3c]		/* next */
	/* 236: return count; */
	ldr	r0, [sp, #0x60]		/* count */
	/* 235: *next = add; */
	str	r10, [r3]
	add	sp, sp, #0x40
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_AddBoxes, .-Render_AddBoxes
