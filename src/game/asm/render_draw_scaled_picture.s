/* rom:0x14D67C..0x14D8CC -- a part of a texture stretched over a screen box, texel 0 left undrawn.
 *
 * Arguments: r0 the picture (the box, the surface, the part of the texture), r1 the view that
 * clips it. Answers 0, -1 for an empty box, -5 when nothing is left after the clipping.
 * Render_DrawEntities calls it for what has no model or stands far.
 *
 * The same drawing as blit_stretch.s, in ARM and run from IWRAM.
 *
 * The C differs by two registers only, the destination and the count of the inner loop.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_picture_0814D67C.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            row
 *   r2            at
 *   r3            rect, outside
 *   r4            w
 *   r5            v
 *   r6            left, dest
 *   r7            h
 *   r8            stepU
 *   r9            view, texture
 *   r10           bottom
 *   r12           part, pitch, cut
 *   [sp, #0x0]    cut
 *   [sp, #0x4]    shift
 *   [sp, #0x8]    stepV
 *   [sp, #0xC]    u
 *   [sp, #0x10]   texHeight
 *   [sp, #0x14]   texWidth
 *   [sp, #0x18]   right
 *   [sp, #0x1C]   surface
 *   [sp, #0x20]   picture */

	.syntax unified
	.text
	.arm
	.global Render_DrawScaledPicture
	.type	Render_DrawScaledPicture, %function
Render_DrawScaledPicture:
	/* 134: s32 Render_DrawScaledPicture(const struct RenderPicture *picture, const struct
	 * RenderClip *view) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	sub	sp, sp, #0x24
	str	r0, [sp, #0x20]		/* picture */
	/* 136: const struct RenderRect *rect = picture->rect; */
	ldr	r3, [r0, #0xc]
	/* 138: s32 left = rect->left; */
	ldr	r6, [r3]
	/* 139: s32 right = rect->right; */
	ldr	r2, [r3, #8]
	/* 140: s32 top = rect->top; */
	ldr	lr, [r3, #4]
	/* 139: s32 right = rect->right; */
	str	r2, [sp, #0x18]		/* right */
	/* 141: s32 bottom = rect->bottom; */
	ldr	r10, [r3, #0xc]
	/* 137: const struct RenderSurface *surface = picture->surface; */
	ldr	r3, [r0, #8]
	str	r3, [sp, #0x1c]		/* surface */
	/* 142: const struct RenderPart *part = &picture->part; */
	add	r12, r0, #0x10
	/* 158: if (right == left || bottom == top) */
	ldr	r3, [sp, #0x18]		/* right */
	/* 143: s32 w = right - left; */
	rsb	r4, r6, r2
	/* 145: s32 texWidth = part->width; */
	ldr	r2, [r12, #8]
	str	r2, [sp, #0x14]		/* texWidth */
	/* 134: s32 Render_DrawScaledPicture(const struct Re ... */
	mov	r9, r1
	/* 146: s32 texHeight = part->height; */
	ldr	r2, [r12, #0xc]
	/* 144: s32 h = bottom - top; */
	rsb	r7, lr, r10
	/* 146: s32 texHeight = part->height; */
	str	r2, [sp, #0x10]		/* texHeight */
	/* 158: if (right == left || bottom == top) */
	cmp	r10, lr
	cmpne	r3, r6
	/* 159: return -1; */
	mvneq	r0, #0
	beq	.L0814D8C0
	/* 160: stepU = (sReciprocals[w] >> 8) * texWidth; */
	ldr	r1, .L0814D828		/* =sReciprocals */
	lsl	r0, r4, #2
	ldr	r3, [r1, r0]
	ldr	r8, [sp, #0x14]		/* texWidth */
	asr	r3, r3, #8
	mul	r8, r3, r8
	/* 161: stepV = (sReciprocals[h] >> 8) * texHeight; */
	ldr	r2, [r1, r7, lsl #2]
	ldr	r3, [sp, #0x10]		/* texHeight */
	asr	r2, r2, #8
	mul	r3, r2, r3
	str	r3, [sp, #8]		/* stepV */
	/* 162: v = part->v << 16; */
	ldr	r3, [r12, #4]
	/* 163: u = part->u << 16; */
	ldr	r12, [sp, #0x20]	/* picture */
	/* 164: stepU <<= 1; */
	lsl	r8, r8, #1
	/* 163: u = part->u << 16; */
	ldr	r2, [r12, #0x10]
	/* 162: v = part->v << 16; */
	lsl	r5, r3, #0x10
	/* 165: if (top < view->top) */
	ldrh	r3, [r9, #0xe6]
	/* 163: u = part->u << 16; */
	lsl	r2, r2, #0x10
	str	r2, [sp, #0xc]		/* u */
	/* 165: if (top < view->top) */
	cmp	lr, r3
	bge	.L0814D774
	/* 167: s32 cut = view->top - top; */
	rsb	lr, lr, r3
	str	lr, [sp]		/* cut */
	/* 169: if (bottom < view->top) */
	cmp	r10, r3
	blt	.L0814D820
	/* 177: v += texHeight * cut * (sReciprocals[n] >> 8); */
	ldr	r1, [sp, #0x10]		/* texHeight */
	ldr	r2, [sp]		/* cut */
	mul	r1, r2, r1
	/* 171: top = view->top; */
	mov	lr, r3
	/* 177: v += texHeight * cut * (sReciprocals[n] >> 8); */
	cmp	r7, #0
	ldr	r12, .L0814D828		/* =sReciprocals */
	moveq	r2, #4
	lslne	r2, r7, #2
	ldr	r3, [r12, r2]
	/* 179: h -= cut; */
	ldr	r2, [sp]		/* cut */
	/* 177: v += texHeight * cut * (sReciprocals[n] >> 8); */
	asr	r3, r3, #8
	mla	r5, r3, r1, r5
	/* 179: h -= cut; */
	rsb	r7, r2, r7
.L0814D774:
	/* 181: if (bottom >= view->bottom) */
	ldrh	r3, [r9, #0xe8]
	cmp	r10, r3
	blt	.L0814D790
	/* 183: if (top >= view->bottom) */
	cmp	lr, r3
	bge	.L0814D820
	/* 185: h -= bottom - view->bottom; */
	rsb	r3, r3, r10
	rsb	r7, r3, r7
.L0814D790:
	/* 187: if (left < view->left) */
	ldrh	r1, [r9, #0xe2]
	cmp	r6, r1
	bge	.L0814D7E8
	/* 193: if (right < view->left) */
	ldr	r12, [sp, #0x18]	/* right */
	/* 191: s32 outside = w == 0; */
	cmp	r4, #0
	movne	r3, #0
	moveq	r3, #1
	/* 193: if (right < view->left) */
	cmp	r12, r1
	movlt	r3, #1
	/* 195: if (outside) */
	cmp	r3, #0
	/* 189: s32 cut = view->left - left; */
	rsb	r12, r6, r1
	/* 195: if (outside) */
	bne	.L0814D820
	/* 199: u += texWidth * cut * (sReciprocals[w] >> 8); */
	ldr	r2, [sp, #0x14]		/* texWidth */
	mul	r2, r12, r2
	/* 198: left = view->left; */
	mov	r6, r1
	/* 199: u += texWidth * cut * (sReciprocals[w] >> 8); */
	ldr	r1, .L0814D828		/* =sReciprocals */
	ldr	r3, [r1, r0]
	/* 200: w -= cut; */
	rsb	r4, r12, r4
	/* 199: u += texWidth * cut * (sReciprocals[w] >> 8); */
	ldr	r12, [sp, #0xc]		/* u */
	asr	r3, r3, #8
	mla	r12, r3, r2, r12
	str	r12, [sp, #0xc]		/* u */
.L0814D7E8:
	/* 202: if (right >= view->right) */
	ldrh	r1, [r9, #0xe4]
	ldr	r2, [sp, #0x18]		/* right */
	cmp	r2, r1
	blt	.L0814D80C
	/* 204: if (left >= view->right) */
	cmp	r6, r1
	bge	.L0814D820
	/* 206: w -= right - view->right; */
	ldr	r12, [sp, #0x18]	/* right */
	rsb	r3, r1, r12
	rsb	r4, r3, r4
.L0814D80C:
	/* 208: w >>= 1; */
	asr	r4, r4, #1
	/* 209: w++; */
	add	r4, r4, #1
	/* 210: if (!(w > 0 && h > 0)) */
	cmp	r7, #0
	cmpgt	r4, #0
	bgt	.L0814D82C
.L0814D820:
	/* 211: return -5; */
	mvn	r0, #4
	b	.L0814D8C0
.L0814D828:	.4byte	sReciprocals
.L0814D82C:
	/* 212: pitch = surface->pitch >> 1; */
	ldr	r1, [sp, #0x1c]		/* surface */
	ldr	r3, [r1, #0xc]
	/* 213: dest = surface->pixels + (pitch * top + (left >> 1)); */
	asr	r2, r6, #1
	/* 212: pitch = surface->pitch >> 1; */
	lsr	r12, r3, #1
	/* 213: dest = surface->pixels + (pitch * top + (lef ... */
	mla	r1, lr, r12, r2
	ldr	r2, [sp, #0x1c]		/* surface */
	ldr	r3, [r2]
	/* 214: shift = picture->shift; */
	ldr	r2, [sp, #0x20]		/* picture */
	ldrh	r2, [r2, #0x24]
	str	r2, [sp, #4]		/* shift */
	/* 215: texture = picture->texture; */
	ldr	r2, [sp, #0x20]		/* picture */
	/* 216: for (; h != 0; h--) */
	cmp	r7, #0
	/* 215: texture = picture->texture; */
	ldr	r9, [r2, #0x28]
	/* 213: dest = surface->pixels + (pitch * top + (lef ... */
	add	r6, r3, r1, lsl #1
	/* 216: for (; h != 0; h--) */
	beq	.L0814D8BC
	lsl	r10, r12, #1
.L0814D86C:
	/* 219: u16 *p = dest; */
	mov	r12, r6
	/* 221: const u8 *row = texture + ((v >> 16) << shift); */
	ldr	r1, [sp, #4]		/* shift */
	asr	r3, r5, #0x10
	add	r0, r9, r3, lsl r1
	/* 223: for (; n != 0; n--) */
	ldr	r3, [sp, #8]		/* stepV */
	subs	lr, r4, #0
	/* 218: u32 at = u; */
	ldr	r2, [sp, #0xc]		/* u */
	/* 223: for (; n != 0; n--) */
	add	r5, r5, r3
	sub	r3, r7, #1
	beq	.L0814D8B0
.L0814D894:
	/* 225: u8 texel = row[at >> 16]; */
	ldrb	r1, [r0, r2, lsr #16]
	/* 227: if (texel != 0) */
	cmp	r1, #0
	/* 228: *(u8 *)p = texel; */
	strbne	r1, [r12]
	/* 229: p++; */
	add	r12, r12, #2
	/* 230: at += stepU; */
	add	r2, r2, r8
	/* 223: for (; n != 0; n--) */
	subs	lr, lr, #1
	bne	.L0814D894
.L0814D8B0:
	/* 232: dest += pitch; */
	add	r6, r6, r10
	/* 216: for (; h != 0; h--) */
	subs	r7, r3, #0
	bne	.L0814D86C
.L0814D8BC:
	/* 235: return 0; */
	mov	r0, #0
.L0814D8C0:
	add	sp, sp, #0x24
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_DrawScaledPicture, .-Render_DrawScaledPicture
