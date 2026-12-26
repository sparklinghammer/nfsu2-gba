/* rom:0x14AA98..0x14AFA8 -- the entities of a sector drawn, the farthest first.
 *
 * Arguments: r0 the world, r1 the screen box being drawn. No answer. Render_DrawBox (render_box.c)
 * calls it.
 *
 * The list that Render_AddEntities filled is sorted by distance. An entity is then turned into the
 * view: a portal nearer than 13,999 draws its own box with Render_DrawBox; any other nearer than
 * 9,999 and tall enough to reach the box is marked drawn, then drawn as a scaled picture when it
 * has no model or stands beyond 4,096 (Render_DrawScaledPicture), else as one or two models
 * (Render_ModelEnd). The box clips the drawing, unless the entity asks for the whole screen.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/render_entities_0814AA98.c, the whole routine; the number before a statement is
 * its line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            right, size, sb
 *   r1            x, left
 *   r2            y, second
 *   r3            scale, part
 *   r4            sprite
 *   r5            flags, kind, i
 *   r6            world
 *   r7            entity
 *   r8            bottom, n
 *   r9            width
 *   r10           height
 *   r12           index, z, lod, part
 *   [sp, #0x0]    screen
 *   [sp, #0x4]    sr
 *   [sp, #0x8]    depth
 *   [sp, #0xC]    py
 *   [sp, #0x10]   px
 *   [sp, #0x14]   view
 *   [sp, #0x18]   focal
 *   [sp, #0x1C]   centreY
 *   [sp, #0x20]   centreX
 *   [sp, #0x24]   box
 *   [sp, #0x28]   shape
 *   [sp, #0x48]   draw */

	.syntax unified
	.text
	.arm
	.global Render_DrawEntities
	.type	Render_DrawEntities, %function
Render_DrawEntities:
	/* 251: void Render_DrawEntities(struct RenderWorld *world, struct RenderBox *box) { */
	push	{r4, r5, r6, r7, r8, r9, r10, lr}
	/* 274: u32 index = gDrawListFirst; */
	ldr	r3, .L0814AE50		/* =gDrawListFirst */
	/* 251: void Render_DrawEntities(struct RenderWorld ... */
	sub	sp, sp, #0x8c
	mov	r6, r0
	/* 276: centreX = world->screen->centreX; */
	ldr	r2, [r6, #0x50]
	/* 274: u32 index = gDrawListFirst; */
	ldr	r12, [r3]
	/* 276: centreX = world->screen->centreX; */
	ldrsh	r0, [r2, #8]
	str	r0, [sp, #0x20]		/* centreX */
	/* 277: centreY = world->screen->centreY; */
	ldrsh	r4, [r2, #0xa]
	str	r4, [sp, #0x1c]		/* centreY */
	/* 278: focal = world->screen->focal; */
	ldr	r2, [r2, #0x1c]
	str	r2, [sp, #0x18]		/* focal */
	/* 279: view = world->view; */
	ldr	r0, [r6, #0x54]
	/* 280: while (index != NONE) */
	mov	r3, #0xff00
	/* 279: view = world->view; */
	str	r0, [sp, #0x14]		/* view */
	/* 280: while (index != NONE) */
	add	r3, r3, #0xff
	/* 251: void Render_DrawEntities(struct RenderWorld ... */
	str	r1, [sp, #0x24]		/* box */
	/* 280: while (index != NONE) */
	cmp	r12, r3
	beq	.L0814AF9C
.L0814AAE4:
	/* 282: struct RenderEntity *entity = &world->entities[index]; */
	add	r3, r12, r12, lsl #2
	ldr	r2, [r6, #0x3c]
	add	r3, r12, r3, lsl #3
	add	r7, r2, r3, lsl #2
	/* 283: u32 flags = entity->flags; */
	ldrh	r5, [r7, #0xa]
	/* 288: if (flags & 1) */
	tst	r5, #1
	beq	.L0814AB30
	/* 290: world->screen->rect->left = world->screenLeft; */
	ldr	r1, [r6, #0x50]
	ldrsh	r3, [r6, #0x58]
	/* 293: world->right = world->screenRight; */
	ldrh	r4, [r6, #0x5a]
	/* 290: world->screen->rect->left = world->screenLeft; */
	ldr	r2, [r1, #4]
	/* 293: world->right = world->screenRight; */
	strh	r4, [r6, #0xe4]
	/* 290: world->screen->rect->left = world->screenLeft; */
	str	r3, [r2]
	/* 292: world->left = world->screenLeft; */
	ldrh	r3, [r6, #0x58]
	strh	r3, [r6, #0xe2]
	/* 294: world->screen->rect->right = world->screenRight; */
	ldrsh	r3, [r6, #0x5a]
	str	r3, [r2, #8]
	/* 291: screen = world->screen; */
	str	r1, [sp]		/* screen */
	/* 295: the block's end */
	b	.L0814AB60
.L0814AB30:
	/* 299: world->screen->rect->left = box->left; */
	ldr	r12, [sp, #0x24]	/* box */
	ldr	r2, [r6, #0x50]
	ldrsh	r3, [r12, #2]
	/* 298: world->left = box->left; */
	ldrh	r0, [r12, #2]
	/* 299: world->screen->rect->left = box->left; */
	ldr	r1, [r2, #4]
	/* 298: world->left = box->left; */
	strh	r0, [r6, #0xe2]
	/* 299: world->screen->rect->left = box->left; */
	str	r3, [r1]
	/* 301: world->right = box->right; */
	ldrh	r3, [r12, #4]
	strh	r3, [r6, #0xe4]
	/* 300: world->screen->rect->right = box->right; */
	ldrsh	r3, [r12, #4]
	/* 302: screen = world->screen; */
	str	r2, [sp]		/* screen */
	/* 300: world->screen->rect->right = box->right; */
	str	r3, [r1, #8]
.L0814AB60:
	/* 305: z = view->t[2] + (entity->z >> 8); */
	ldr	r4, [sp, #0x14]		/* view */
	ldr	r2, [r7, #0x14]
	ldr	r12, [r4, #0x2c]
	/* 306: px = (x * view->m[0] + z * view->m[6]) >> 14; */
	ldr	r3, [r4, #0x18]
	/* 305: z = view->t[2] + (entity->z >> 8); */
	add	r12, r12, r2, asr #8
	/* 306: px = (x * view->m[0] + z * view->m[6]) >> 14; */
	mul	lr, r3, r12
	/* 304: x = view->t[0] + (entity->x >> 8); */
	ldr	r0, [r7, #0xc]
	ldr	r1, [r4, #0x24]
	/* 306: px = (x * view->m[0] + z * view->m[6]) >> 14; */
	ldr	r2, [r4]
	/* 304: x = view->t[0] + (entity->x >> 8); */
	add	r1, r1, r0, asr #8
	/* 306: px = (x * view->m[0] + z * view->m[6]) >> 14; */
	mla	r4, r2, r1, lr
	/* 310: depth = (x * view->m[2] + z * view->m[8]) >> 14; */
	ldr	r0, [sp, #0x14]		/* view */
	ldr	r3, [r0, #0x20]
	mul	r0, r3, r12
	ldr	r3, [sp, #0x14]		/* view */
	ldr	r2, [r3, #8]
	mla	r3, r2, r1, r0
	/* 309: top = world->top; */
	ldrh	lr, [r6, #0xe6]
	/* 307: left = world->left; */
	ldrh	r1, [r6, #0xe2]
	/* 308: right = world->right; */
	ldrh	r0, [r6, #0xe4]
	/* 312: py = view->t[1] + (entity->y >> 8); */
	ldr	r2, [r7, #0x10]
	/* 306: px = (x * view->m[0] + z * view->m[6]) >> 14; */
	asr	r4, r4, #0xe
	str	r4, [sp, #0x10]		/* px */
	/* 312: py = view->t[1] + (entity->y >> 8); */
	ldr	r4, [sp, #0x14]		/* view */
	/* 310: depth = (x * view->m[2] + z * view->m[8]) >> ... */
	asr	r12, r3, #0xe
	/* 312: py = view->t[1] + (entity->y >> 8); */
	ldr	r3, [r4, #0x28]
	/* 311: lod = depth; */
	str	r12, [sp, #8]		/* depth */
	/* 313: bottom = world->bottom; */
	ldrh	r8, [r6, #0xe8]
	/* 312: py = view->t[1] + (entity->y >> 8); */
	add	r2, r3, r2, asr #8
	str	r2, [sp, #0xc]		/* py */
	/* 314: if (flags & 16) */
	tst	r5, #0x10
	beq	.L0814AC30
	/* 316: if ((u32)depth <= 13999) */
	mov	r3, #0x3680
	add	r3, r3, #0x2f
	cmp	r12, r3
	bhi	.L0814AF88
	/* 318: draw.box.kind = 0; */
	mov	r12, #0
	strh	r12, [sp, #0x54]
	/* 319: draw.box.flags = 0; */
	strh	r12, [sp, #0x52]
	/* 320: draw.box.parent = NONE; */
	mvn	r2, #0
	strh	r2, [sp, #0x56]
	/* 321: draw.box.sector = entity->kind; */
	ldrh	r3, [r7, #0x36]
	strh	r3, [sp, #0x48]		/* draw */
	/* 322: draw.box.left = left; */
	strh	r1, [sp, #0x4a]
	/* 323: draw.box.right = right; */
	strh	r0, [sp, #0x4c]
	/* 324: draw.box.top = top; */
	strh	lr, [sp, #0x4e]
	/* 326: Render_DrawBox(world, &draw.box, 0); */
	mov	r2, #0
	/* 325: draw.box.bottom = bottom; */
	strh	r8, [sp, #0x50]
	/* 326: Render_DrawBox(world, &draw.box, 0); */
	mov	r0, r6
	add	r1, sp, #0x48
	bl	Render_DrawBox
	/* 328: the block's end */
	b	.L0814AF88
.L0814AC30:
	/* 329: else if ((u32)depth <= 9999) */
	mov	r3, #0x2700
	add	r3, r3, #0xf
	cmp	r12, r3
	bhi	.L0814AF88
	/* 331: s32 scale = sReciprocals[depth] * focal >> 8; */
	ldr	r1, .L0814AE54		/* =sReciprocals */
	ldr	r3, [sp, #0x18]		/* focal */
	ldr	r2, [r1, r12, lsl #2]
	mul	r3, r2, r3
	/* 333: s32 y = centreY + (scale * py >> 16); */
	ldr	r2, [sp, #0xc]		/* py */
	/* 331: s32 scale = sReciprocals[depth] * focal >> 8; */
	asr	r3, r3, #8
	/* 333: s32 y = centreY + (scale * py >> 16); */
	mul	r2, r3, r2
	ldr	r4, [sp, #0x1c]		/* centreY */
	/* 332: s32 size = (scale << 9) >> 16; */
	lsl	r3, r3, #9
	asr	r0, r3, #0x10
	/* 333: s32 y = centreY + (scale * py >> 16); */
	add	r2, r4, r2, asr #16
	/* 335: if (y > (s32)(top - size) && y < (s32)(bottom + size)) */
	rsb	r3, r0, lr
	cmp	r2, r3
	mov	lr, r1
	ble	.L0814AF88
	add	r3, r8, r0
	cmp	r2, r3
	bge	.L0814AF88
	/* 337: struct RenderSprite *sprite = &world->sprites[entity->sprite]; */
	ldrh	r3, [r7, #0x48]
	ldr	r1, [r6, #0x24]
	/* 342: if (flags & 2) */
	tst	r5, #2
	/* 341: entity->flags |= 4; */
	ldrh	r2, [r7, #0xa]
	/* 342: if (flags & 2) */
	movne	r12, #0
	/* 344: if (entity->kind != 0 && lod > 4096) */
	ldrsh	r0, [r7, #0x36]
	/* 337: struct RenderSprite *sprite = &world->sprite ... */
	add	r3, r3, r3, lsl #3
	add	r4, r1, r3, lsl #2
	/* 341: entity->flags |= 4; */
	orr	r2, r2, #4
	strh	r2, [r7, #0xa]
	/* 344: if (entity->kind != 0 && lod > 4096) */
	cmp	r0, #0
	cmpne	r12, #0x1000
	ble	.L0814ACC8
	/* 346: if (flags & 64) */
	tst	r5, #0x40
	/* 347: lod = 512; */
	movne	r12, #0x200
	/* 349: sprite++; */
	addeq	r4, r4, #0x24
.L0814ACC8:
	/* 351: sprite += entity->frame + (entity->animationTime >> 8); */
	ldrh	r3, [r7, #0x46]
	ldrh	r2, [r7, #0x44]
	/* 354: if (flags & 8) */
	tst	r5, #8
	/* 352: kind = entity->kind; */
	ldrsh	r5, [r7, #0x36]
	/* 353: scaled = entity->scale; */
	ldrsh	r0, [r7, #0x70]
	/* 351: sprite += entity->frame + (entity->animation ... */
	add	r3, r3, r2, lsr #8
	add	r3, r3, r3, lsl #3
	add	r4, r4, r3, lsl #2
	/* 354: if (flags & 8) */
	beq	.L0814AD0C
	/* 356: texture = entity->texture; */
	ldr	r1, [r7, #0x84]
	str	r1, [sp, #4]		/* sr */
	/* 357: if (lod > 4096) */
	cmp	r12, #0x1000
	/* 358: texture += sprite[-1].width * sprite[-1].height; */
	ldrhgt	r2, [r4, #-0x18]
	ldrhgt	r3, [r4, #-0x16]
	mlagt	r1, r3, r2, r1
	strgt	r1, [sp, #4]		/* sr */
	/* 359: the block's end */
	b	.L0814AD1C
.L0814AD0C:
	/* 361: texture = world->texels + sprite->offset; */
	ldr	r2, [r6, #4]
	ldr	r3, [r4, #8]
	add	r2, r2, r3
	str	r2, [sp, #4]		/* sr */
.L0814AD1C:
	/* 362: if (kind == 0 || lod > 4096) */
	cmp	r12, #0x1000
	movle	r3, #0
	movgt	r3, #1
	cmp	r5, #0
	moveq	r3, #1
	cmp	r3, #0
	beq	.L0814AE58
	/* 364: s32 width = sprite->width; */
	ldrh	r9, [r4, #0xc]
	/* 365: s32 halfWidth = scaled * width; */
	mul	r1, r0, r9
	/* 366: s32 s = sReciprocals[depth] * focal >> 8; */
	ldr	r2, [sp, #8]		/* depth */
	ldr	r3, [lr, r2, lsl #2]
	ldr	r2, [sp, #0x18]		/* focal */
	mul	r2, r3, r2
	ldrh	r10, [r4, #0xe]
	mul	r3, r0, r10
	/* 368: s32 sl = centreX + ((px - (halfWidth >> 9)) * s >> 16); */
	ldr	r12, [sp, #0x10]	/* px */
	sub	lr, r12, r1, asr #9
	/* 366: s32 s = sReciprocals[depth] * focal >> 8; */
	asr	r2, r2, #8
	/* 368: s32 sl = centreX + ((px - (halfWidth >> 9)) ... */
	mul	lr, r2, lr
	/* 370: s32 sr = centreX + ((px + (halfWidth >> 9)) * s >> 16); */
	add	r8, r12, r1, asr #9
	/* 369: s32 tall = scaled * height; */
	mul	r12, r2, r8
	/* 371: s32 st = centreY + ((py - ((tall >> 9) << 1)) * s >> 16); */
	ldr	r0, [sp, #0xc]		/* py */
	asr	r3, r3, #9
	sub	r1, r0, r3, lsl #1
	mul	r1, r2, r1
	/* 372: s32 sb = centreY + (py * s >> 16); */
	mul	r0, r2, r0
	/* 376: if (sprite->smallWidth != 0 || sprite->smallHeight != 0) */
	ldrh	r3, [r4, #0x1a]
	cmp	r3, #0
	/* 368: s32 sl = centreX + ((px - (halfWidth >> 9)) ... */
	ldr	r3, [sp, #0x20]		/* centreX */
	/* 370: s32 sr = centreX + ((px + (halfWidth >> 9)) ... */
	add	r8, r3, r12, asr #16
	/* 371: s32 st = centreY + ((py - ((tall >> 9) << 1) ... */
	ldr	r12, [sp, #0x1c]	/* centreY */
	/* 368: s32 sl = centreX + ((px - (halfWidth >> 9)) ... */
	add	lr, r3, lr, asr #16
	/* 371: s32 st = centreY + ((py - ((tall >> 9) << 1) ... */
	add	r1, r12, r1, asr #16
	ldr	r2, [sp]		/* screen */
	/* 372: s32 sb = centreY + (py * s >> 16); */
	add	r0, r12, r0, asr #16
	str	r2, [sp, #0x50]
	/* 373: struct RenderPart *part = &draw.picture.part; */
	add	r12, sp, #0x58
	/* 376: if (sprite->smallWidth != 0 || sprite->small ... */
	bne	.L0814ADC0
	ldrh	r3, [r4, #0x1c]
	cmp	r3, #0
	beq	.L0814ADC8
.L0814ADC0:
	/* 378: width = sprite->smallWidth; */
	ldrh	r9, [r4, #0x1a]
	/* 379: height = sprite->smallHeight; */
	ldrh	r10, [r4, #0x1c]
.L0814ADC8:
	/* 381: if (depth >= 4096 && kind == 0 && !(sprite->flags & 16)) */
	ldr	r2, [sp, #8]		/* depth */
	cmp	r2, #0x1000
	blt	.L0814AE04
	cmp	r5, #0
	bne	.L0814AE04
	ldrh	r3, [r4, #2]
	tst	r3, #0x10
	bne	.L0814AE04
	/* 383: sprite++; */
	add	r4, r4, #0x24
	/* 386: texture = world->texels + sprite->offset; */
	ldr	r2, [r6, #4]
	/* 384: width >>= 2; */
	asr	r9, r9, #2
	/* 386: texture = world->texels + sprite->offset; */
	ldr	r3, [r4, #8]
	/* 385: height >>= 2; */
	asr	r10, r10, #2
	/* 386: texture = world->texels + sprite->offset; */
	add	r2, r2, r3
	str	r2, [sp, #4]		/* sr */
.L0814AE04:
	/* 388: draw.picture.shift = sprite->shift; */
	ldrb	r3, [r4, #0x1e]
	strh	r3, [sp, #0x6c]
	/* 389: draw.picture.rect = &shape.rect; */
	add	r2, sp, #0x28
	str	r2, [sp, #0x54]
	str	lr, [sp, #0x28]		/* shape */
	/* 390: shape.rect.left = sl; */
	str	r1, [sp, #0x2c]
	/* 391: shape.rect.top = st; */
	str	r8, [sp, #0x30]
	/* 392: shape.rect.right = sr; */
	ldr	r3, [sp, #4]		/* sr */
	/* 393: shape.rect.bottom = sb; */
	str	r0, [sp, #0x34]
	/* 392: shape.rect.right = sr; */
	str	r3, [sp, #0x70]
	/* 395: part->u = 0; */
	mov	r0, #0
	str	r0, [r12]
	/* 396: part->v = 0; */
	stmib	r12, {r0, r9, r10}
	/* 399: draw.picture.textureHeight = sprite->height; */
	ldrh	r4, [r4, #0xe]
	/* 400: Render_DrawScaledPicture(&draw.picture, world); */
	mov	r1, r6
	/* 399: draw.picture.textureHeight = sprite->height; */
	strh	r4, [sp, #0x6e]
	/* 400: Render_DrawScaledPicture(&draw.picture, world); */
	add	r0, sp, #0x48
	bl	Render_DrawScaledPicture
	/* 401: the block's end */
	b	.L0814AF88
.L0814AE50:	.4byte	gDrawListFirst
.L0814AE54:	.4byte	sReciprocals
.L0814AE58:
	/* 405: u32 part = entity->part; */
	ldrb	r3, [r7, #0x88]
	/* 407: if (lod >= 512) */
	cmp	r12, #0x200
	addge	r5, r5, #1
	/* 409: if (part != 255) */
	cmp	r3, #0xff
	beq	.L0814AF88
	/* 411: s32 second = entity->second; */
	ldrsh	r2, [r7, #0x64]
	/* 413: if (second != 0) */
	cmp	r2, #0
	beq	.L0814AECC
	/* 415: if (second < 0) */
	bge	.L0814AEA4
	/* 417: shape.list.models[0] = -second; */
	rsb	r3, r2, #0
	strh	r3, [sp, #0x28]		/* shape */
	/* 418: shape.list.models[1] = kind - 1; */
	sub	r2, r5, #1
	strh	r2, [sp, #0x2a]
	/* 419: shape.list.parts[0] = entity->part + 1; */
	ldrb	r3, [r7, #0x88]
	add	r3, r3, #1
	strh	r3, [sp, #0x2c]
	/* 420: shape.list.parts[1] = entity->part; */
	ldrb	r2, [r7, #0x88]
	strh	r2, [sp, #0x2e]
	/* 421: the block's end */
	b	.L0814AEC4
.L0814AEA4:
	/* 424: shape.list.models[0] = kind - 1; */
	sub	r3, r5, #1
	strh	r3, [sp, #0x28]		/* shape */
	/* 425: shape.list.models[1] = second; */
	strh	r2, [sp, #0x2a]
	/* 426: shape.list.parts[0] = entity->part; */
	ldrb	r2, [r7, #0x88]
	strh	r2, [sp, #0x2c]
	/* 427: shape.list.parts[1] = entity->part + 1; */
	ldrb	r3, [r7, #0x88]
	add	r3, r3, #1
	strh	r3, [sp, #0x2e]
.L0814AEC4:
	/* 429: n = 2; */
	mov	r8, #2
	/* 430: the block's end */
	b	.L0814AEE0
.L0814AECC:
	/* 433: shape.list.models[0] = kind - 1; */
	sub	r3, r5, #1
	strh	r3, [sp, #0x28]		/* shape */
	/* 434: shape.list.parts[0] = entity->part; */
	ldrb	r2, [r7, #0x88]
	/* 435: n = 1; */
	mov	r8, #1
	/* 434: shape.list.parts[0] = entity->part; */
	strh	r2, [sp, #0x2c]
.L0814AEE0:
	ldm	sp, {r1, r2}
	/* 438: draw.model.texture = texture; */
	str	r1, [sp, #0x50]
	/* 437: draw.model.screen = screen; */
	str	r2, [sp, #0x7c]
	/* 439: draw.model.points = world->modelPoints; */
	ldr	r3, [r6, #0x80]
	str	r3, [sp, #0x58]
	/* 440: draw.model.projected = world->modelProjected; */
	ldr	r2, [r6, #0xa0]
	str	r2, [sp, #0x78]
	/* 441: draw.model.indices = world->modelIndices; */
	ldr	r3, [r6, #0x84]
	str	r3, [sp, #0x68]
	/* 442: draw.model.texIndices = world->modelTexIndices; */
	ldr	r2, [r6, #0x88]
	str	r2, [sp, #0x6c]
	/* 443: draw.model.texPoints = world->modelTexPoints; */
	ldr	r3, [r6, #0x90]
	str	r3, [sp, #0x5c]
	/* 444: draw.model.sizes = world->modelSizes; */
	ldr	r2, [r6, #0x9c]
	str	r2, [sp, #0x74]
	/* 445: draw.model.widthShift = sprite->shift; */
	ldrb	r3, [r4, #0x1e]
	strh	r3, [sp, #0x80]
	ldr	r3, [sp, #0x18]		/* focal */
	/* 446: draw.model.focal = focal; */
	str	r3, [sp, #0x88]
	/* 447: draw.model.textureHeight = sprite->height; */
	ldrh	r4, [r4, #0xe]
	/* 448: for (i = 0; i < n; i++) */
	mov	r5, #0
	/* 447: draw.model.textureHeight = sprite->height; */
	strh	r4, [sp, #0x82]
	/* 448: for (i = 0; i < n; i++) */
	cmp	r5, r8
	bge	.L0814AF88
.L0814AF40:
	/* 450: draw.model.part = world->parts + shape.list.parts[i] * 48; */
	lsl	r0, r5, #1
	add	r2, sp, #0x2c
	ldrh	r3, [r2, r0]
	ldr	r1, [r6, #0xfc]
	add	r3, r3, r3, lsl #1
	add	r1, r1, r3, lsl #4
	str	r1, [sp, #0x84]
	/* 451: draw.model.model = world->models + shape.list.models[i] * 40; */
	add	r3, sp, #0x28
	ldrh	r2, [r3, r0]
	/* 448: for (i = 0; i < n; i++) */
	add	r5, r5, #1
	/* 451: draw.model.model = world->models + shape.lis ... */
	ldr	r3, [r6, #0x7c]
	add	r2, r2, r2, lsl #2
	add	r3, r3, r2, lsl #3
	str	r3, [sp, #0x54]
	/* 452: Render_ModelEnd(&draw.model); */
	add	r0, sp, #0x48
	bl	Render_ModelEnd
	/* 448: for (i = 0; i < n; i++) */
	cmp	r5, r8
	blt	.L0814AF40
.L0814AF88:
	/* 459: the block's end */
	mov	r3, #0xff00
	/* 458: index = entity->nextDrawn; */
	ldrh	r12, [r7, #4]
	/* 459: the block's end */
	add	r3, r3, #0xff
	cmp	r12, r3
	bne	.L0814AAE4
.L0814AF9C:
	/* 460: the function's end */
	add	sp, sp, #0x8c
	pop	{r4, r5, r6, r7, r8, r9, r10, lr}
	bx	lr
	.size	Render_DrawEntities, .-Render_DrawEntities
