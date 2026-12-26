/* rom:0x14CD58..0x14CED0 -- a model's points turned, moved and projected.
 *
 * Argument: r0 the drawing of the model (its points, its rotation, its place, the view). Answers 0
 * as soon as a point is behind the eye or too far, else 1. Render_ModelEnd calls it before it
 * draws the faces.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_model_0814CD58.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            draw
 *   r2            model, y
 *   r3            transform, scale
 *   r5            point
 *   r6            out
 *   r7            i
 *   r8            count
 *   r9            centreX
 *   r10           centreY
 *   [sp, #0x0]    focal
 *   [sp, #0x4]    t2
 *   [sp, #0x8]    t1
 *   [sp, #0xC]    t0
 *   [sp, #0x10]   m8
 *   [sp, #0x14]   m7
 *   [sp, #0x18]   m6
 *   [sp, #0x1C]   m5
 *   [sp, #0x20]   m4
 *   [sp, #0x24]   m3
 *   [sp, #0x28]   m2
 *   [sp, #0x2C]   m1
 *   [sp, #0x30]   m0 */

	.syntax unified
	.text
	.arm
	.global Render_ModelBegin
	.type	Render_ModelBegin, %function
Render_ModelBegin:
	/* 95: s32 Render_ModelBegin(const struct ModelDraw *draw) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	sub	sp, sp, #0x34
	/* 97: s16 *out = draw->projected; */
	ldr	r6, [r0, #0x30]
	/* 98: const struct RenderModel *model = draw->model; */
	ldr	r2, [r0, #0xc]
	/* 99: const struct RenderTransform *transform = draw->transform; */
	ldr	r3, [r0, #0x3c]
	/* 101: const s16 *point = &draw->points[model->firstPoint * 3]; */
	ldr	r12, [r0, #0x10]
	/* 100: s32 count = model->pointCount; */
	ldrh	r8, [r2, #0x24]
	/* 101: const s16 *point = &draw->points[model->firs ... */
	ldr	r1, [r2]
	/* 102: s32 m0 = transform->m[0]; */
	ldr	r2, [r3]
	str	r2, [sp, #0x30]		/* m0 */
	/* 103: s32 m1 = transform->m[1]; */
	ldr	r2, [r3, #4]
	str	r2, [sp, #0x2c]		/* m1 */
	/* 104: s32 m2 = transform->m[2]; */
	ldr	r2, [r3, #8]
	str	r2, [sp, #0x28]		/* m2 */
	/* 105: s32 m3 = transform->m[3]; */
	ldr	r2, [r3, #0xc]
	str	r2, [sp, #0x24]		/* m3 */
	/* 106: s32 m4 = transform->m[4]; */
	ldr	r2, [r3, #0x10]
	str	r2, [sp, #0x20]		/* m4 */
	/* 107: s32 m5 = transform->m[5]; */
	ldr	r2, [r3, #0x14]
	str	r2, [sp, #0x1c]		/* m5 */
	/* 108: s32 m6 = transform->m[6]; */
	ldr	r2, [r3, #0x18]
	str	r2, [sp, #0x18]		/* m6 */
	/* 109: s32 m7 = transform->m[7]; */
	ldr	r2, [r3, #0x1c]
	str	r2, [sp, #0x14]		/* m7 */
	/* 110: s32 m8 = transform->m[8]; */
	ldr	r2, [r3, #0x20]
	str	r2, [sp, #0x10]		/* m8 */
	/* 111: s32 t0 = transform->translation[0]; */
	ldr	r2, [r3, #0x24]
	str	r2, [sp, #0xc]		/* t0 */
	/* 112: s32 t1 = transform->translation[1]; */
	ldr	r2, [r3, #0x28]
	str	r2, [sp, #8]		/* t1 */
	/* 113: s32 t2 = transform->translation[2]; */
	ldr	r3, [r3, #0x2c]
	str	r3, [sp, #4]		/* t2 */
	/* 114: s32 focal = draw->focal; */
	ldr	r3, [r0, #0x40]
	str	r3, [sp]		/* focal */
	/* 119: for (i = 0; i < count; i++) */
	mov	r7, #0
	/* 115: s32 centreX = draw->screen->centreX; */
	ldr	r3, [r0, #8]
	/* 101: const s16 *point = &draw->points[model->firs ... */
	add	r1, r1, r1, lsl #1
	/* 115: s32 centreX = draw->screen->centreX; */
	ldrsh	r9, [r3, #8]
	/* 101: const s16 *point = &draw->points[model->firs ... */
	add	r5, r12, r1, lsl #1
	/* 116: s32 centreY = draw->screen->centreY; */
	ldrsh	r10, [r3, #0xa]
	/* 119: for (i = 0; i < count; i++) */
	cmp	r7, r8
	bhs	.L0814CEB8
.L0814CE00:
	/* 122: s32 y = point[1]; */
	ldrsh	r2, [r5, #2]
	/* 126: px = t0 + ((x * m0 + y * m3 + z * m6) >> 14); */
	ldr	r3, [sp, #0x24]		/* m3 */
	mul	r3, r2, r3
	ldr	r12, [sp, #0x1c]	/* m5 */
	mul	r12, r2, r12
	/* 121: s32 x = point[0]; */
	ldrsh	r1, [r5]
	/* 126: px = t0 + ((x * m0 + y * m3 + z * m6) >> 14); */
	ldr	r0, [sp, #0x30]		/* m0 */
	mla	r0, r1, r0, r3
	ldr	r4, [sp, #0x18]		/* m6 */
	ldrsh	r3, [r5, #4]
	mla	r4, r3, r4, r0
	/* 127: py = t1 + ((x * m1 + y * m4 + z * m7) >> 14); */
	ldr	r0, [sp, #0x20]		/* m4 */
	mul	r0, r2, r0
	/* 128: pz = t2 + ((x * m2 + y * m5 + z * m8) >> 14); */
	ldr	lr, [sp, #0x2c]		/* m1 */
	mla	lr, r1, lr, r0
	/* 127: py = t1 + ((x * m1 + y * m4 + z * m7) >> 14); */
	ldr	r2, [sp, #0x28]		/* m2 */
	mla	r2, r1, r2, r12
	/* 128: pz = t2 + ((x * m2 + y * m5 + z * m8) >> 14); */
	ldr	r0, [sp, #0x14]		/* m7 */
	mla	r0, r3, r0, lr
	/* 127: py = t1 + ((x * m1 + y * m4 + z * m7) >> 14); */
	ldr	r1, [sp, #0x10]		/* m8 */
	mla	r1, r3, r1, r2
	/* 128: pz = t2 + ((x * m2 + y * m5 + z * m8) >> 14); */
	ldr	r12, [sp, #4]		/* t2 */
	add	r3, r12, r1, asr #14
	ldr	r2, [sp, #0xc]		/* t0 */
	/* 129: if ((u32)pz > FAR_AWAY) */
	cmp	r3, #0x6000
	/* 127: py = t1 + ((x * m1 + y * m4 + z * m7) >> 14); */
	ldr	r12, [sp, #8]		/* t1 */
	/* 126: px = t0 + ((x * m0 + y * m3 + z * m6) >> 14); */
	add	r1, r2, r4, asr #14
	/* 127: py = t1 + ((x * m1 + y * m4 + z * m7) >> 14); */
	add	r0, r12, r0, asr #14
	/* 130: return 0; */
	movhi	r0, #0
	bhi	.L0814CEBC
	/* 131: scale = sReciprocals[pz] * focal >> 8; */
	ldr	r12, .L0814CEC0		/* =sReciprocals */
	ldr	r2, [r12, r3, lsl #2]
	ldr	r3, [sp]		/* focal */
	mul	r3, r2, r3
	asr	r3, r3, #8
	/* 132: out[0] = centreX + (scale * px >> 16); */
	mul	r2, r3, r1
	/* 133: out[1] = centreY + (scale * py >> 16); */
	mul	r1, r3, r0
	/* 135: point += 3; */
	add	r5, r5, #6
	/* 119: for (i = 0; i < count; i++) */
	add	r7, r7, #1
	/* 132: out[0] = centreX + (scale * px >> 16); */
	add	r2, r9, r2, asr #16
	strh	r2, [r6]
	/* 133: out[1] = centreY + (scale * py >> 16); */
	add	r1, r10, r1, asr #16
	strh	r1, [r6, #2]
	/* 119: for (i = 0; i < count; i++) */
	cmp	r7, r8
	/* 134: out += 2; */
	add	r6, r6, #4
	/* 119: for (i = 0; i < count; i++) */
	blo	.L0814CE00
.L0814CEB8:
	/* 137: return 1; */
	mov	r0, #1
.L0814CEBC:
	b	.L0814CEC4
.L0814CEC0:	.4byte	sReciprocals
.L0814CEC4:
	add	sp, sp, #0x34
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_ModelBegin, .-Render_ModelBegin
