/* rom:0x14CAB0..0x14CD58 -- a textured polygon cut to the surface's rectangle.
 *
 * Arguments: r0 the rectangle, r1 the polygon, which is pointed at its cut copy. Answers 4 when
 * nothing is left, else 0, which its caller does not read. Render_DrawTexturedPolygon
 * (render_edges.c) calls it when the polygon's clipping flags are not 0.
 *
 * Two passes, one against the left and right sides (flag 1), one against the top and bottom (flag
 * 2). Each hands every edge to Render_ClipEdge in a record on the stack and writes the points kept
 * to the pass's own buffers in IWRAM, gClipPointsA and gClipTexPointsA, then gClipPointsB and
 * gClipTexPointsB; gClipIndices numbers them. A polygon without texture points keeps no point.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_clippoly_0814CAB0.c, the whole routine; the number before a statement is
 * its line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            from, result
 *   r1            fromTex
 *   r4            point
 *   r5            count
 *   r6            polygon
 *   r7            texPoint
 *   r8            outTex
 *   r9            n
 *   r10           out
 *   r12           rect
 *   [sp, #0x4]    firstTex
 *   [sp, #0x8]    first
 *   [sp, #0xC]    pass
 *   [sp, #0x10]   textured
 *   [sp, #0x14]   texPoints
 *   [sp, #0x18]   points
 *   [sp, #0x1C]   texIndices
 *   [sp, #0x20]   indices
 *   [sp, #0x24]   clip
 *   [sp, #0x28]   edge */

	.syntax unified
	.text
	.arm
	.global Render_ClipPolygon
	.type	Render_ClipPolygon, %function
Render_ClipPolygon:
	/* 154: s32 Render_ClipPolygon(const s32 *rect, struct RenderPolygon *polygon) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	/* 163: s32 pass = 2; */
	mov	r2, #2
	/* 154: s32 Render_ClipPolygon(const s32 *rect, stru ... */
	sub	sp, sp, #0x6c
	/* 166: struct RenderPoint *out = gClipPointsA; */
	ldr	r10, .L0814CD20		/* =gClipPointsA */
	/* 163: s32 pass = 2; */
	str	r2, [sp, #0xc]		/* pass */
	/* 167: struct RenderTexPoint *outTex = gClipTexPointsA; */
	ldr	r8, .L0814CD24		/* =gClipTexPointsA */
	/* 154: s32 Render_ClipPolygon(const s32 *rect, stru ... */
	mov	r6, r1
	/* 171: textured = polygon->texPoints != NULL; */
	ldr	r3, [r6, #4]
	/* 170: edge.flags = 0; */
	sub	r2, r2, #2
	str	r2, [sp, #0x68]
	/* 171: textured = polygon->texPoints != NULL; */
	subs	r3, r3, r2
	movne	r3, #1
	str	r3, [sp, #0x10]		/* textured */
	/* 172: if (textured) */
	cmp	r3, r2
	/* 169: clip = polygon->clip; */
	ldrh	r3, [r6, #0x1a]
	str	r3, [sp, #0x24]		/* clip */
	/* 154: s32 Render_ClipPolygon(const s32 *rect, stru ... */
	mov	r12, r0
	/* 173: edge.flags |= CLIP_TEXTURED; */
	orrne	r3, r2, #1
	strne	r3, [sp, #0x68]
	/* 174: while (--pass != -1) */
	ldr	lr, [sp, #0xc]		/* pass */
	sub	lr, lr, #1
	str	lr, [sp, #0xc]		/* pass */
.L0814CB08:
	/* 181: if (pass == 0) */
	ldr	r1, [sp, #0xc]		/* pass */
	cmp	r1, #0
	bne	.L0814CB24
	/* 183: if (!(clip & CLIP_Y)) */
	ldr	r2, [sp, #0x24]		/* clip */
	tst	r2, #2
	bne	.L0814CB30
	/* 184: return 0; */
	b	.L0814CD48
.L0814CB24:
	/* 186: else if (!(clip & CLIP_X)) */
	ldr	r3, [sp, #0x24]		/* clip */
	tst	r3, #1
	beq	.L0814CD34
.L0814CB30:
	/* 188: indices = polygon->indices; */
	ldr	lr, [r6, #8]
	/* 192: out = gClipPointsB; */
	ldr	r3, .L0814CD28		/* =gClipPointsB */
	/* 188: indices = polygon->indices; */
	str	lr, [sp, #0x20]		/* indices */
	/* 189: firstTex = NULL; */
	mov	r1, #0
	str	r1, [sp, #4]		/* firstTex */
	/* 190: first = &polygon->points[*indices++]; */
	ldr	r1, [sp, #0x20]		/* indices */
	ldrh	r2, [r1], #2
	str	r1, [sp, #0x20]		/* indices */
	/* 191: if (pass == 0) */
	ldr	r1, [sp, #0xc]		/* pass */
	/* 193: if (textured) */
	ldr	lr, .L0814CD2C		/* =gClipIndices */
	/* 191: if (pass == 0) */
	cmp	r1, #0
	/* 190: first = &polygon->points[*indices++]; */
	ldr	r0, [r6]
	/* 191: if (pass == 0) */
	moveq	r10, r3
	/* 193: if (textured) */
	ldr	r3, [sp, #0x10]		/* textured */
	/* 190: first = &polygon->points[*indices++]; */
	add	r2, r0, r2, lsl #2
	str	r2, [sp, #8]		/* first */
	/* 193: if (textured) */
	cmp	r3, #0
	beq	.L0814CBB0
	/* 201: texPoints = polygon->texPoints; */
	ldr	r3, .L0814CD30		/* =gClipTexPointsB */
	/* 199: if (pass == 0) */
	ldr	r2, [sp, #0xc]		/* pass */
	/* 200: outTex = gClipTexPointsB; */
	ldr	r1, [r6, #4]
	/* 199: if (pass == 0) */
	cmp	r2, #0
	moveq	r8, r3
	/* 205: polygon->texPoints = outTex; */
	str	r8, [r6, #4]
	/* 206: firstTex = &texPoints[*list]; */
	ldr	r3, [r6, #0xc]
	str	r1, [sp, #0x14]		/* texPoints */
	ldrh	r2, [r3], #2
	str	r3, [sp, #0x1c]		/* texIndices */
	add	r2, r1, r2, lsl #2
	str	lr, [r6, #0xc]
	mov	r7, r2
	/* 207: texPoint = firstTex; */
	str	r2, [sp, #4]		/* firstTex */
.L0814CBB0:
	/* 210: polygon->points = out; */
	str	r10, [r6]
	/* 213: point = first; */
	ldr	r4, [sp, #8]		/* first */
	/* 214: count = polygon->count; */
	ldr	r5, [r6, #0x14]
	/* 211: polygon->indices = gClipIndices; */
	str	lr, [r6, #8]
	/* 212: n = 0; */
	mov	r9, #0
	/* 209: points = polygon->points; */
	str	r0, [sp, #0x18]		/* points */
	/* 215: for (; count != 0; count--) */
	cmp	r5, r9
	beq	.L0814CD0C
.L0814CBD0:
	/* 221: if (!textured) */
	ldr	r3, [sp, #0x10]		/* textured */
	cmp	r3, #0
	beq	.L0814CD04
	/* 225: if (count == 1) */
	cmp	r5, #1
	/* 223: from = point; */
	mov	r0, r4
	/* 224: fromTex = texPoint; */
	mov	r1, r7
	/* 227: point = first; */
	ldreq	r4, [sp, #8]		/* first */
	/* 228: texPoint = firstTex; */
	ldreq	r7, [sp, #4]		/* firstTex */
	/* 229: the block's end */
	beq	.L0814CC1C
	/* 232: point = &points[*indices++]; */
	ldr	lr, [sp, #0x20]		/* indices */
	ldrh	r3, [lr], #2
	str	lr, [sp, #0x20]		/* indices */
	/* 233: texPoint = &texPoints[*texIndices++]; */
	ldr	lr, [sp, #0x1c]		/* texIndices */
	ldrh	r2, [lr], #2
	str	lr, [sp, #0x1c]		/* texIndices */
	/* 232: point = &points[*indices++]; */
	ldr	lr, [sp, #0x18]		/* points */
	add	r4, lr, r3, lsl #2
	/* 233: texPoint = &texPoints[*texIndices++]; */
	ldr	r3, [sp, #0x14]		/* texPoints */
	add	r7, r3, r2, lsl #2
.L0814CC1C:
	/* 235: edge.u0 = fromTex->u; */
	ldrh	r3, [r1]
	/* 243: if (pass == 0) */
	ldr	lr, [sp, #0xc]		/* pass */
	/* 235: edge.u0 = fromTex->u; */
	str	r3, [sp, #0x30]
	/* 236: edge.v0 = fromTex->v; */
	ldrh	r2, [r1, #2]
	str	r2, [sp, #0x34]
	/* 237: edge.u1 = texPoint->u; */
	ldrh	r3, [r7]
	str	r3, [sp, #0x40]
	/* 238: edge.v1 = texPoint->v; */
	ldrh	r2, [r7, #2]
	str	r2, [sp, #0x44]
	/* 239: edge.x0 = from->x; */
	ldrsh	r3, [r0]
	str	r3, [sp, #0x28]		/* edge */
	/* 240: edge.y0 = from->y; */
	ldrsh	r2, [r0, #2]
	str	r2, [sp, #0x2c]
	/* 241: edge.x1 = point->x; */
	ldrsh	r3, [r4]
	str	r3, [sp, #0x38]
	/* 242: edge.y1 = point->y; */
	ldrsh	r2, [r4, #2]
	str	r2, [sp, #0x3c]
	/* 243: if (pass == 0) */
	cmp	lr, #0
	bne	.L0814CC80
	/* 244: result = Render_ClipEdge(rect[1], rect[3], &edge, 1); */
	ldr	r0, [r12, #4]
	ldr	r1, [r12, #0xc]
	add	r2, sp, #0x28
	str	r12, [sp]
	mov	r3, #1
	b	.L0814CC94
.L0814CC80:
	/* 246: result = Render_ClipEdge(rect[0], rect[2], &edge, 0); */
	ldr	r0, [r12]
	ldr	r1, [r12, #8]
	add	r2, sp, #0x28
	str	r12, [sp]
	mov	r3, #0
.L0814CC94:
	bl	Render_ClipEdge
	ldr	r12, [sp]
	/* 247: if (result == 0) */
	cmp	r0, #0
	beq	.L0814CD04
	/* 249: out->x = edge.x0; */
	ldrh	r1, [sp, #0x28]		/* edge */
	strh	r1, [r10]
	/* 250: out->y = edge.y0; */
	ldrh	r2, [sp, #0x2c]
	strh	r2, [r10, #2]
	/* 251: outTex->u = edge.u0; */
	ldrh	r3, [sp, #0x30]
	strh	r3, [r8]
	/* 253: n++; */
	add	r9, r9, #1
	/* 252: outTex->v = edge.v0; */
	ldrh	lr, [sp, #0x34]
	/* 256: if (result & CLIP_END) */
	tst	r0, #4
	/* 252: outTex->v = edge.v0; */
	strh	lr, [r8, #2]
	/* 254: out++; */
	add	r10, r10, #4
	/* 255: outTex++; */
	add	r8, r8, #4
	/* 256: if (result & CLIP_END) */
	beq	.L0814CD04
	/* 258: out->x = edge.x1; */
	ldrh	r1, [sp, #0x38]
	strh	r1, [r10]
	/* 259: out->y = edge.y1; */
	ldrh	r2, [sp, #0x3c]
	strh	r2, [r10, #2]
	/* 260: outTex->u = edge.u1; */
	ldrh	r3, [sp, #0x40]
	strh	r3, [r8]
	/* 261: outTex->v = edge.v1; */
	ldrh	lr, [sp, #0x44]
	/* 262: n++; */
	add	r9, r9, #1
	/* 261: outTex->v = edge.v1; */
	strh	lr, [r8, #2]
	/* 263: out++; */
	add	r10, r10, #4
	/* 264: outTex++; */
	add	r8, r8, #4
.L0814CD04:
	/* 215: for (; count != 0; count--) */
	subs	r5, r5, #1
	bne	.L0814CBD0
.L0814CD0C:
	/* 267: polygon->count = n; */
	str	r9, [r6, #0x14]
	/* 268: if (n == 0) */
	cmp	r9, #0
	bne	.L0814CD34
	/* 269: return CLIP_EMPTY; */
	mov	r0, #4
	b	.L0814CD4C
.L0814CD20:	.4byte	gClipPointsA
.L0814CD24:	.4byte	gClipTexPointsA
.L0814CD28:	.4byte	gClipPointsB
.L0814CD2C:	.4byte	gClipIndices
.L0814CD30:	.4byte	gClipTexPointsB
.L0814CD34:
	/* 270: the block's end */
	ldr	r1, [sp, #0xc]		/* pass */
	sub	r1, r1, #1
	str	r1, [sp, #0xc]		/* pass */
	cmn	r1, #1
	bne	.L0814CB08
.L0814CD48:
	/* 271: return 0; */
	mov	r0, #0
.L0814CD4C:
	add	sp, sp, #0x6c
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_ClipPolygon, .-Render_ClipPolygon
