/* rom:0x104B80..0x10559C -- a driven car's frame: an opponent, or the player's car led along the
 * path, steers to the place it aims at, then moves.
 *
 * Arguments: r0 the world, r1 the entity, r2 (coast) set to let the car run on without its engine,
 * r3 unused, [sp] the frame step. Answers 1. Car_FollowPath (track_walls.c) calls it once a frame
 * in a race, twice with half the step elsewhere, once it has set the angle to aim at and the turn
 * ahead.
 *
 * In order: (1) the heading from the body's third row, the speed along it, the turn left to the
 * aimed angle; (2) the choice of driving: brake before a turn ahead, change lane every 0x80 frames
 * when the lane is free; (3) the steering and the throttle, adjusted against the player's lap
 * distance (CatchUp_ScaleSpeed, Opponent_CheckCarsAhead); (4) the drive force read from the
 * engine's curve and shared between the wheels; (5) the sector found again, then the pull and the
 * car's physics in a race, or the ground's height elsewhere; (6) a car that leans too far turned
 * back upright; (7) the walls and the cars behind; (8) the body moved, and the move halved up to
 * six times when it would leave the sectors.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/ai_drive_08104B80.c, the whole routine; the number before a statement is its line
 * there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            frames, bend, normal
 *   r1            limit, other, rpm
 *   r2            ahead, count, wheel
 *   r3            k
 *   r4            power, angle, gap, curve
 *   r6            drive, value, tries
 *   r7            car
 *   r9            entity
 *   [sp, #0x8]    force
 *   [sp, #0x2C]   world
 *   [sp, #0x30]   coast
 *   [sp, #0x34]   player
 *   [sp, #0x38]   along
 *   [sp, #0x3C]   step
 *   [sp, #0x40]   node
 *   [sp, #0x44]   height
 *   [sp, #0x48]   turn */

	.syntax unified
	.text
	.thumb
	.global Car_DriveToAim
	.type	Car_DriveToAim, %function
	.thumb_func
Car_DriveToAim:

	/* rom:0x104B80 -- a driven car's step: speed, lane, throttle, wheels, physics and the
	 * sector it ends in; answers 1. */
	/* 291: s32 Car_DriveToAim(struct World *world, struct Entity *entity, s32 coast, s32
	 * unused, s32 frames) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x8c
	str	r0, [sp, #0x2c]		/* world */
	mov	r9, r1
	str	r2, [sp, #0x30]		/* coast */
	ldr	r0, [sp, #0xac]
	/* 297: struct CarState *car = entity->car; */
	adds	r1, #0x8c
	ldr	r7, [r1]
	/* 298: struct CarState *player = world->entities[gPlayerIndex].car; */
	ldr	r1, .L08104D7C		/* =gPlayerIndex */
	ldr	r2, [r1]
	ldr	r1, [sp, #0x2c]		/* world */
	ldr	r3, [r1, #0x3c]
	movs	r1, #0xa4
	muls	r1, r2, r1
	adds	r1, r1, r3
	adds	r1, #0x8c
	ldr	r1, [r1]
	str	r1, [sp, #0x34]		/* player */
	/* 305: u16 node = entity->node; */
	movs	r2, #0xe0
	adds	r2, r2, r7
	mov	r8, r2
	mov	r5, r9
	adds	r5, #0x78
	ldrh	r3, [r5]
	str	r3, [sp, #0x40]		/* node */
	/* 318: step = Math_Reciprocal(frames << 8); */
	lsls	r0, r0, #8
	bl	Math_Reciprocal
	str	r0, [sp, #0x3c]		/* step */
	/* 319: if (step > 0xC00) */
	movs	r0, #0xc0
	lsls	r0, r0, #4
	ldr	r4, [sp, #0x3c]		/* step */
	cmp	r4, r0
	ble	.L08104BCE
	/* 320: step = 0xC00; */
	str	r0, [sp, #0x3c]		/* step */
.L08104BCE:
	/* 321: car->x = entity->place.x; */
	mov	r1, r9
	ldr	r0, [r1, #0xc]
	str	r0, [r7, #8]
	/* 322: car->z = entity->place.z; */
	ldr	r0, [r1, #0x14]
	str	r0, [r7, #0xc]
	/* 323: car->unusedHeading = entity->heading; */
	ldr	r0, [r1, #0x2c]
	str	r0, [r7, #0x10]

	/* matching: read through the car (car + 0x158), not through body */
	/* 325: car->heading = Math_ArcTangent(car->body.orientation[2].x >> 4,
	 * car->body.orientation[2].z >> 4); */
	movs	r2, #0xac
	lsls	r2, r2, #1
	adds	r0, r7, r2
	ldr	r0, [r0]
	asrs	r0, r0, #4
	movs	r3, #0xb0
	lsls	r3, r3, #1
	adds	r1, r7, r3
	ldr	r1, [r1]
	asrs	r1, r1, #4
	bl	Math_ArcTangent
	asrs	r1, r0, #0x1f
	str	r0, [r7]
	str	r1, [r7, #4]
	/* 326: entity->heading = car->heading * 2608 >> 4; */
	ldr	r2, .L08104D80		/* =0xa30 */
	ldr	r3, .L08104D84		/* =0x0 */
	bl	__muldi3
	lsls	r3, r1, #0x1c
	lsrs	r2, r0, #4
	adds	r0, r3, #0
	orrs	r0, r2
	mov	r4, r9
	str	r0, [r4, #0x2c]
	/* 327: entity->heading = car->heading << 8; */
	ldr	r0, [r7]
	lsls	r0, r0, #8
	str	r0, [r4, #0x2c]
	/* 328: car->braking = 0; */
	movs	r0, #0
	str	r0, [r7, #0x34]
	/* 329: angle = entity->heading >> 8; */
	ldr	r1, [r4, #0x2c]
	asrs	r4, r1, #8
	/* 330: if (angle < 0) */
	cmp	r4, #0
	bge	.L08104C26
	/* 331: angle += 0x4000; */
	movs	r0, #0x80
	lsls	r0, r0, #7
	adds	r4, r4, r0
.L08104C26:
	/* 332: angle &= 0x3FFF; */
	ldr	r0, .L08104D88		/* =0x3fff */
	ands	r4, r0
	/* 333: car->heading = (entity->heading << 7) / 2608; */
	lsls	r0, r1, #7
	movs	r1, #0xa3
	lsls	r1, r1, #4
	bl	__divsi3
	asrs	r1, r0, #0x1f
	str	r0, [r7]
	str	r1, [r7, #4]
	/* 334: if (entity->state == STATE_GONE) */
	mov	r0, r9
	adds	r0, #0x4a
	ldrh	r1, [r0]
	str	r0, [sp, #0x64]
	cmp	r1, #2
	bne	.L08104C64
	/* 336: entity->velocityX = entity->velocityX * 250 >> 8; */
	mov	r1, r9
	ldr	r0, [r1, #0x18]
	movs	r1, #0xfa
	muls	r0, r1, r0
	asrs	r0, r0, #8
	mov	r2, r9
	str	r0, [r2, #0x18]
	/* 337: entity->velocityZ = entity->velocityZ * 250 >> 8; */
	ldr	r0, [r2, #0x20]
	muls	r0, r1, r0
	asrs	r0, r0, #8
	str	r0, [r2, #0x20]
	/* 338: car->lane = entity->number; */
	ldrh	r1, [r2]
	adds	r0, r7, #0
	adds	r0, #0xd8
	strh	r1, [r0]
.L08104C64:
	/* 340: along = Math_DotVector(&body->velocity, &body->orientation[2]) << 5; */
	movs	r3, #0x9a
	lsls	r3, r3, #1
	adds	r0, r7, r3
	movs	r2, #0xac
	lsls	r2, r2, #1
	adds	r1, r7, r2
	bl	Math_DotVector
	lsls	r0, r0, #5
	str	r0, [sp, #0x38]		/* along */
	/* 341: car->speed = along < 0 ? -along : along; */
	cmp	r0, #0
	bge	.L08104C7E
	rsbs	r0, r0, #0
.L08104C7E:
	str	r0, [r7, #0x5c]
	/* 342: turn = Angle_ShortestTurn(angle, car->steerAngle); */
	adds	r0, r7, #0
	adds	r0, #0xac
	ldr	r1, [r0]
	adds	r0, r4, #0
	bl	Angle_ShortestTurn
	str	r0, [sp, #0x48]		/* turn */
	/* 344: if ((along < 0 ? -along : along) > 0x20000) */
	ldr	r1, [sp, #0x38]		/* along */
	cmp	r1, #0
	bge	.L08104C96
	rsbs	r1, r1, #0
.L08104C96:
	movs	r0, #0x80
	lsls	r0, r0, #0xa
	cmp	r1, r0
	bgt	.L08104CA0
	b	.L08104FE2
.L08104CA0:
	/* 346: value = 0x10000 - car->launch; */
	ldr	r3, .L08104D8C		/* =0x45c */
	adds	r0, r7, r3
	ldr	r1, [r0]
	movs	r0, #0x80
	lsls	r0, r0, #9
	subs	r6, r0, r1
	/* 347: if (value > 0) */
	mov	r10, r5
	adds	r4, r7, #0
	adds	r4, #0xa8
	str	r4, [sp, #0x70]
	ldr	r5, [sp, #0x34]		/* player */
	adds	r5, #0xc4
	str	r5, [sp, #0x7c]
	adds	r0, r7, #0
	adds	r0, #0xc4
	str	r0, [sp, #0x78]
	movs	r1, #0xd0
	lsls	r1, r1, #1
	adds	r1, r7, r1
	str	r1, [sp, #0x80]
	ldr	r2, [sp, #0x2c]		/* world */
	adds	r2, #0xea
	str	r2, [sp, #0x50]
	movs	r3, #0xb0
	lsls	r3, r3, #1
	adds	r3, r7, r3
	str	r3, [sp, #0x6c]
	mov	r4, sp
	adds	r4, #0x20
	str	r4, [sp, #0x54]
	mov	r5, r9
	adds	r5, #0xc
	str	r5, [sp, #0x58]
	ldr	r0, [sp, #0x3c]		/* step */
	lsls	r0, r0, #1
	str	r0, [sp, #0x60]
	movs	r1, #0xa0
	lsls	r1, r1, #1
	adds	r1, r7, r1
	str	r1, [sp, #0x68]
	adds	r2, r7, #0
	adds	r2, #0xe8
	str	r2, [sp, #0x5c]
	cmp	r6, #0
	bgt	.L08104CFC
	b	.L08104FA4
.L08104CFC:
	/* 349: s32 ahead = car->turn; */
	adds	r0, r7, #0
	adds	r0, #0xb0
	ldr	r2, [r0]
	/* 351: if ((ahead < 0 ? -ahead : ahead) > 0x400) */
	adds	r1, r2, #0
	str	r0, [sp, #0x74]
	cmp	r2, #0
	bge	.L08104D0C
	rsbs	r1, r2, #0
.L08104D0C:
	movs	r0, #0x80
	lsls	r0, r0, #3
	cmp	r1, r0
	ble	.L08104DDC
	/* 353: if ((ahead < 0 ? -ahead : ahead) > 0x900) */
	adds	r1, r2, #0
	cmp	r2, #0
	bge	.L08104D1C
	rsbs	r1, r2, #0
.L08104D1C:
	movs	r0, #0x90
	lsls	r0, r0, #4
	cmp	r1, r0
	ble	.L08104D94
	/* 355: s32 limit = gWorldIsRace ? 0x1B0000 : 0xB0000; */
	ldr	r0, .L08104D90		/* =gWorldIsRace */
	ldr	r0, [r0]
	movs	r1, #0xb0
	lsls	r1, r1, #0xc
	cmp	r0, #0
	beq	.L08104D34
	movs	r1, #0xd8
	lsls	r1, r1, #0xd
.L08104D34:
	/* 357: value = (value + limit - ((ahead < 0 ? -ahead : ahead) << 7)) * 14 >> 3; */
	adds	r1, r6, r1
	adds	r0, r2, #0
	cmp	r2, #0
	bge	.L08104D3E
	rsbs	r0, r2, #0
.L08104D3E:
	lsls	r0, r0, #7
	subs	r0, r1, r0
	lsls	r1, r0, #3
	subs	r1, r1, r0
	lsls	r1, r1, #1
	asrs	r6, r1, #3
	/* 358: if (value < car->speed) */
	ldr	r0, [r7, #0x5c]
	cmp	r6, r0
	bge	.L08104DDC
	mov	r4, r8
	/* 360: Math_ScaleVector(&force, &body->momentum, ((ahead < 0 ? -ahead : ahead) >> 2) +
	 * 0x80); */
	adds	r4, #0x30
	adds	r0, r2, #0
	cmp	r2, #0
	bge	.L08104D5C
	rsbs	r0, r2, #0
.L08104D5C:
	asrs	r2, r0, #2
	adds	r2, #0x80
	add	r0, sp, #8
	adds	r1, r4, #0
	bl	Math_ScaleVector
	/* 361: Math_SubVector(&body->momentum, &body->momentum, &force); */
	adds	r0, r4, #0
	adds	r1, r4, #0
	add	r2, sp, #8
	bl	Math_SubVector
	/* 362: car->braking = (car->speed - value) >> 2; */
	ldr	r0, [r7, #0x5c]
	subs	r0, r0, r6
	asrs	r0, r0, #2
	/* 364: the block's end */
	b	.L08104DDA
	.2byte	0x0000			/* padding */
.L08104D7C:	.4byte	gPlayerIndex
.L08104D80:	.4byte	0x00000A30
.L08104D84:	.4byte	0x00000000
.L08104D88:	.4byte	0x00003FFF
.L08104D8C:	.4byte	0x0000045C
.L08104D90:	.4byte	gWorldIsRace
.L08104D94:
	/* 367: s32 bend = ahead * 3 << 6; */
	lsls	r0, r2, #1
	adds	r0, r0, r2
	lsls	r0, r0, #6
	/* 369: bend = (bend < 0 ? -bend : bend) - 0x122BE0; */
	cmp	r0, #0
	bge	.L08104DA0
	rsbs	r0, r0, #0
.L08104DA0:
	ldr	r3, .L08104E90		/* =0xffedd420 */
	adds	r0, r0, r3
	/* 370: value = (value - bend) * 17 >> 3; */
	subs	r0, r6, r0
	lsls	r1, r0, #4
	adds	r1, r1, r0
	asrs	r6, r1, #3
	/* 371: if (value < car->speed) */
	ldr	r0, [r7, #0x5c]
	cmp	r6, r0
	bge	.L08104DDC
	mov	r4, r8
	/* 373: Math_ScaleVector(&force, &body->momentum, ((ahead < 0 ? -ahead : ahead) >> 6) +
	 * 0x40); */
	adds	r4, #0x30
	adds	r0, r2, #0
	cmp	r0, #0
	bge	.L08104DBE
	rsbs	r0, r0, #0
.L08104DBE:
	asrs	r2, r0, #6
	adds	r2, #0x40
	add	r0, sp, #8
	adds	r1, r4, #0
	bl	Math_ScaleVector
	/* 374: Math_SubVector(&body->momentum, &body->momentum, &force); */
	adds	r0, r4, #0
	adds	r1, r4, #0
	add	r2, sp, #8
	bl	Math_SubVector
	/* 375: car->braking = (car->speed - value) >> 3; */
	ldr	r0, [r7, #0x5c]
	subs	r0, r0, r6
	asrs	r0, r0, #3
.L08104DDA:
	str	r0, [r7, #0x34]
.L08104DDC:
	/* 379: if (entity->state != STATE_GONE && (turn < 0 ? -turn : turn) <= 0x7FF) */
	ldr	r4, [sp, #0x64]
	ldrh	r0, [r4]
	movs	r5, #0x78
	add	r5, r9
	mov	r10, r5
	adds	r1, r7, #0
	adds	r1, #0xa8
	str	r1, [sp, #0x70]
	ldr	r2, [sp, #0x34]		/* player */
	adds	r2, #0xc4
	str	r2, [sp, #0x7c]
	adds	r3, r7, #0
	adds	r3, #0xc4
	str	r3, [sp, #0x78]
	mov	r4, r8
	adds	r4, #0xc0
	str	r4, [sp, #0x80]
	ldr	r5, [sp, #0x2c]		/* world */
	adds	r5, #0xea
	str	r5, [sp, #0x50]
	mov	r1, r8
	adds	r1, #0x80
	str	r1, [sp, #0x6c]
	mov	r2, sp
	adds	r2, #0x20
	str	r2, [sp, #0x54]
	mov	r3, r9
	adds	r3, #0xc
	str	r3, [sp, #0x58]
	ldr	r4, [sp, #0x3c]		/* step */
	lsls	r4, r4, #1
	str	r4, [sp, #0x60]
	mov	r5, r8
	adds	r5, #0x60
	str	r5, [sp, #0x68]
	subs	r1, #0x78
	str	r1, [sp, #0x5c]
	cmp	r0, #2
	bne	.L08104E2C
	b	.L08104F7A
.L08104E2C:
	ldr	r1, [sp, #0x48]		/* turn */
	cmp	r1, #0
	bge	.L08104E34
	rsbs	r1, r1, #0
.L08104E34:
	ldr	r0, .L08104E94		/* =0x7ff */
	cmp	r1, r0
	ble	.L08104E3C
	b	.L08104F7A
.L08104E3C:
	/* 381: if (gRaceMode != MODE_13) */
	ldr	r0, .L08104E98		/* =gRaceMode */
	ldr	r0, [r0]
	cmp	r0, #0xd
	bne	.L08104E46
	b	.L08104F76
.L08104E46:
	/* 383: if (++car->laneTimer > 0x80) */
	ldr	r2, .L08104E9C		/* =0x4f4 */
	adds	r1, r7, r2
	ldrh	r0, [r1]
	adds	r0, #1
	strh	r0, [r1]
	lsls	r0, r0, #0x10
	lsrs	r0, r0, #0x10
	adds	r5, r7, #0
	adds	r5, #0xdc
	cmp	r0, #0x80
	bls	.L08104E64
	/* 384: car->lineFlags |= 0x20; */
	ldrb	r0, [r5]
	movs	r1, #0x20
	orrs	r0, r1
	strb	r0, [r5]
.L08104E64:
	/* 385: if (car->lineFlags & 0x20) */
	ldrb	r1, [r5]
	movs	r0, #0x20
	ands	r0, r1
	cmp	r0, #0
	bne	.L08104E70
	b	.L08104F76
.L08104E70:
	/* 387: s16 lane = car->lane; */
	adds	r2, r7, #0
	adds	r2, #0xd8
	ldrh	r6, [r2]
	/* 389: if (gFramesSinceRaceStart & 1) */
	ldr	r0, .L08104EA0		/* =gFramesSinceRaceStart */
	ldr	r0, [r0]
	movs	r1, #1
	ands	r0, r1
	str	r2, [sp, #0x84]
	cmp	r0, #0
	beq	.L08104EAA
	/* 390: lane++; */
	lsls	r0, r6, #0x10
	movs	r3, #0x80
	lsls	r3, r3, #9
	adds	r0, r0, r3
	b	.L08104EB0
	.2byte	0x0000			/* padding */
.L08104E90:	.4byte	0xFFEDD420
.L08104E94:	.4byte	0x000007FF
.L08104E98:	.4byte	gRaceMode
.L08104E9C:	.4byte	0x000004F4
.L08104EA0:	.4byte	gFramesSinceRaceStart
.L08104EA4:
	/* 406: lane = car->lane; */
	ldr	r4, [sp, #0x84]
	ldrh	r6, [r4]
	/* 407: break; */
	b	.L08104F5A
.L08104EAA:
	/* 392: lane--; */
	lsls	r0, r6, #0x10
	ldr	r1, .L08104FC4		/* =0xffff0000 */
	adds	r0, r0, r1
.L08104EB0:
	lsrs	r6, r0, #0x10
	/* 393: if (lane > LANES_LAST) */
	lsls	r0, r6, #0x10
	asrs	r0, r0, #0x10
	cmp	r0, #4
	ble	.L08104EBC
	/* 394: lane = 3; */
	movs	r6, #3
.L08104EBC:
	/* 395: if (lane < 0) */
	lsls	r0, r6, #0x10
	cmp	r0, #0
	bge	.L08104EC4
	/* 396: lane = 1; */
	movs	r6, #1
.L08104EC4:
	/* 397: if (Race_IsDrag()) */
	bl	Race_IsDrag
	movs	r2, #0x78
	add	r2, r9
	mov	r10, r2
	adds	r3, r7, #0
	adds	r3, #0xa8
	str	r3, [sp, #0x70]
	ldr	r4, [sp, #0x34]		/* player */
	adds	r4, #0xc4
	str	r4, [sp, #0x7c]
	adds	r1, r7, #0
	adds	r1, #0xc4
	str	r1, [sp, #0x78]
	mov	r2, r8
	adds	r2, #0xc0
	str	r2, [sp, #0x80]
	ldr	r3, [sp, #0x2c]		/* world */
	adds	r3, #0xea
	str	r3, [sp, #0x50]
	mov	r4, r8
	adds	r4, #0x80
	str	r4, [sp, #0x6c]
	mov	r1, sp
	adds	r1, #0x20
	str	r1, [sp, #0x54]
	mov	r2, r9
	adds	r2, #0xc
	str	r2, [sp, #0x58]
	ldr	r3, [sp, #0x3c]		/* step */
	lsls	r3, r3, #1
	str	r3, [sp, #0x60]
	subs	r4, #0x20
	str	r4, [sp, #0x68]
	mov	r1, r8
	adds	r1, #8
	str	r1, [sp, #0x5c]
	cmp	r0, #0
	beq	.L08104F5A
	/* 399: s32 count = gOpponentCount; */
	ldr	r0, .L08104FC8		/* =gOpponentCount */
	ldr	r2, [r0]
	/* 400: struct Entity *other = &world->entities[gPlayerIndex] + 1; */
	ldr	r0, .L08104FCC		/* =gPlayerIndex */
	ldr	r1, [r0]
	movs	r0, #0xa4
	muls	r1, r0, r1
	ldr	r3, [sp, #0x2c]		/* world */
	ldr	r0, [r3, #0x3c]
	adds	r0, r0, r1
	adds	r1, r0, #0
	adds	r1, #0xa4
	/* 402: while (count-- != 0) */
	adds	r0, r2, #0
	subs	r2, #1
	cmp	r0, #0
	beq	.L08104F5A
	mov	r4, r9
	ldrh	r4, [r4]
	mov	r12, r4
	lsls	r0, r6, #0x10
	asrs	r3, r0, #0x10
.L08104F3A:
	/* 404: if (entity->number != other->number && lane == other->car->lane) */
	ldrh	r0, [r1]
	cmp	r12, r0
	beq	.L08104F50
	adds	r0, r1, #0
	adds	r0, #0x8c
	ldr	r0, [r0]
	adds	r0, #0xd8
	movs	r4, #0
	ldrsh	r0, [r0, r4]
	cmp	r3, r0
	beq	.L08104EA4
.L08104F50:
	/* 409: other++; */
	adds	r1, #0xa4
	/* 410: the block's end */
	adds	r0, r2, #0
	subs	r2, #1
	cmp	r0, #0
	bne	.L08104F3A
.L08104F5A:
	/* 412: car->lane = lane; */
	ldr	r0, [sp, #0x84]
	strh	r6, [r0]
	/* 413: car->lineFlags &= ~0x20; */
	ldrb	r1, [r5]
	movs	r0, #0x21
	rsbs	r0, r0, #0
	ands	r0, r1
	strb	r0, [r5]
	/* 414: car->laneTimer = gFramesSinceRaceStart & 7; */
	ldr	r0, .L08104FD0		/* =gFramesSinceRaceStart */
	ldr	r0, [r0]
	movs	r1, #7
	ands	r0, r1
	ldr	r2, .L08104FD4		/* =0x4f4 */
	adds	r1, r7, r2
	strh	r0, [r1]
.L08104F76:
	/* 417: coast = TRUE; */
	movs	r3, #1
	str	r3, [sp, #0x30]		/* coast */
.L08104F7A:
	/* 419: if ((car->turn < 0 ? -car->turn : car->turn) > 0xC00 && entity->state !=
	 * STATE_GONE && !Race_IsDrag()) */
	ldr	r4, [sp, #0x74]
	ldr	r1, [r4]
	cmp	r1, #0
	bge	.L08104F84
	rsbs	r1, r1, #0
.L08104F84:
	movs	r0, #0xc0
	lsls	r0, r0, #4
	cmp	r1, r0
	ble	.L08104FA4
	ldr	r5, [sp, #0x64]
	ldrh	r0, [r5]
	cmp	r0, #2
	beq	.L08104FA4
	bl	Race_IsDrag
	cmp	r0, #0
	bne	.L08104FA4
	/* 421: car->lane = 2; */
	adds	r1, r7, #0
	adds	r1, #0xd8
	movs	r0, #2
	strh	r0, [r1]
.L08104FA4:
	/* 423: if (car->flags & 0x10) */
	movs	r1, #0x8c
	lsls	r1, r1, #3
	adds	r0, r7, r1
	ldr	r1, [r0]
	movs	r0, #0x10
	ands	r1, r0
	cmp	r1, #0
	beq	.L08104FD8
	/* 424: car->stuckFrames++; */
	movs	r2, #0x99
	lsls	r2, r2, #3
	adds	r1, r7, r2
	ldr	r0, [r1]
	adds	r0, #1
	str	r0, [r1]
	b	.L0810503C
	.2byte	0x0000			/* padding */
.L08104FC4:	.4byte	0xFFFF0000
.L08104FC8:	.4byte	gOpponentCount
.L08104FCC:	.4byte	gPlayerIndex
.L08104FD0:	.4byte	gFramesSinceRaceStart
.L08104FD4:	.4byte	0x000004F4
.L08104FD8:
	/* 426: car->stuckFrames = 0; */
	movs	r3, #0x99
	lsls	r3, r3, #3
	adds	r0, r7, r3
	str	r1, [r0]
	/* 427: the block's end */
	b	.L0810503C
.L08104FE2:
	/* 430: car->stuckFrames++; */
	movs	r4, #0x99
	lsls	r4, r4, #3
	adds	r1, r7, r4
	ldr	r0, [r1]
	adds	r0, #1
	str	r0, [r1]
	/* 431: coast = TRUE; */
	movs	r0, #1
	str	r0, [sp, #0x30]		/* coast */
	mov	r10, r5
	adds	r1, r7, #0
	adds	r1, #0xa8
	str	r1, [sp, #0x70]
	ldr	r2, [sp, #0x34]		/* player */
	adds	r2, #0xc4
	str	r2, [sp, #0x7c]
	adds	r3, r7, #0
	adds	r3, #0xc4
	str	r3, [sp, #0x78]
	movs	r4, #0xd0
	lsls	r4, r4, #1
	adds	r4, r7, r4
	str	r4, [sp, #0x80]
	ldr	r5, [sp, #0x2c]		/* world */
	adds	r5, #0xea
	str	r5, [sp, #0x50]
	movs	r0, #0xb0
	lsls	r0, r0, #1
	adds	r0, r7, r0
	str	r0, [sp, #0x6c]
	mov	r1, sp
	adds	r1, #0x20
	str	r1, [sp, #0x54]
	mov	r2, r9
	adds	r2, #0xc
	str	r2, [sp, #0x58]
	ldr	r3, [sp, #0x3c]		/* step */
	lsls	r3, r3, #1
	str	r3, [sp, #0x60]
	movs	r4, #0xa0
	lsls	r4, r4, #1
	adds	r4, r7, r4
	str	r4, [sp, #0x68]
	adds	r5, r7, #0
	adds	r5, #0xe8
	str	r5, [sp, #0x5c]
.L0810503C:
	/* 434: if (turn < -0x1000) */
	ldr	r0, .L08105144		/* =0xfffff000 */
	ldr	r1, [sp, #0x48]		/* turn */
	cmp	r1, r0
	blt	.L0810504E
	/* 436: else if (turn > 0x1000) */
	movs	r0, #0x80
	lsls	r0, r0, #5
	ldr	r2, [sp, #0x48]		/* turn */
	cmp	r2, r0
	ble	.L08105050
.L0810504E:
	/* 437: turn = 0x1000; */
	str	r0, [sp, #0x48]		/* turn */
.L08105050:
	/* 438: car->steering = turn * 350; */
	movs	r0, #0xaf
	lsls	r0, r0, #1
	ldr	r3, [sp, #0x48]		/* turn */
	muls	r0, r3, r0
	str	r0, [r7, #0x2c]
	/* 439: if (car->braking == 0) */
	ldr	r0, [r7, #0x34]
	cmp	r0, #0
	bne	.L08105064
	/* 440: coast = TRUE; */
	movs	r4, #1
	str	r4, [sp, #0x30]		/* coast */
.L08105064:
	/* 441: if (entity->state == STATE_GONE) */
	ldr	r5, [sp, #0x64]
	ldrh	r0, [r5]
	cmp	r0, #2
	bne	.L0810507E
	/* 443: car->steering = 0; */
	movs	r0, #0
	str	r0, [r7, #0x2c]
	/* 444: car->rainDrift = 0; */
	movs	r0, #0
	movs	r1, #0
	str	r0, [r7, #0x24]
	str	r1, [r7, #0x28]
	/* 445: coast = FALSE; */
	str	r0, [sp, #0x30]		/* coast */
	/* 446: car->braking = 1; */
	movs	r0, #1
	str	r0, [r7, #0x34]
.L0810507E:
	/* 448: car->wheelAngle += along; */
	ldr	r1, [sp, #0x70]
	ldr	r0, [r1]
	ldr	r2, [sp, #0x38]		/* along */
	adds	r0, r0, r2
	str	r0, [r1]
	/* 449: if (coast & 1) */
	movs	r0, #1
	ldr	r3, [sp, #0x30]		/* coast */
	ands	r0, r3
	cmp	r0, #0
	beq	.L081050CE
	/* 451: car->throttle = 0x9999; */
	ldr	r0, .L08105148		/* =0x9999 */
	str	r0, [r7, #0x30]
	/* 452: if (car->speed <= 0x7FFF && (car->steering < 0 ? -car->steering : car->steering)
	 * > 0x40000) */
	ldr	r1, [r7, #0x5c]
	ldr	r0, .L0810514C		/* =0x7fff */
	cmp	r1, r0
	bgt	.L081050B2
	ldr	r1, [r7, #0x2c]
	cmp	r1, #0
	bge	.L081050A6
	rsbs	r1, r1, #0
.L081050A6:
	movs	r0, #0x80
	lsls	r0, r0, #0xb
	cmp	r1, r0
	ble	.L081050B2
	/* 453: car->throttle = 0x2666; */
	ldr	r0, .L08105150		/* =0x2666 */
	str	r0, [r7, #0x30]
.L081050B2:
	/* 454: if ((car->wheels[2].slip + car->wheels[3].slip) >> 1 > 250000) */
	movs	r4, #0xd2
	lsls	r4, r4, #2
	adds	r0, r7, r4
	movs	r5, #0xf7
	lsls	r5, r5, #2
	adds	r1, r7, r5
	ldr	r0, [r0]
	ldr	r1, [r1]
	adds	r0, r0, r1
	asrs	r0, r0, #1
	ldr	r1, .L08105154		/* =0x3d090 */
	cmp	r0, r1
	ble	.L081050D0
	/* 455: car->throttle = 0x4CCC; */
	ldr	r0, .L08105158		/* =0x4ccc */
.L081050CE:
	/* 458: car->throttle = 0; */
	str	r0, [r7, #0x30]
.L081050D0:
	/* 460: gap = player->lapDistance - car->lapDistance; */
	ldr	r0, [sp, #0x7c]
	ldr	r4, [r0]
	ldr	r1, [sp, #0x78]
	ldr	r0, [r1]
	subs	r4, r4, r0
	/* 461: drive = CatchUp_ScaleSpeed(world, player, entity, car, car->throttle, gap); */
	ldr	r0, [r7, #0x30]
	str	r0, [sp]
	str	r4, [sp, #4]
	ldr	r0, [sp, #0x2c]		/* world */
	ldr	r1, [sp, #0x34]		/* player */
	mov	r2, r9
	adds	r3, r7, #0
	bl	CatchUp_ScaleSpeed
	adds	r6, r0, #0
	/* 462: drive = Opponent_CheckCarsAhead(world, player, entity, car, drive, gap); */
	str	r6, [sp]
	str	r4, [sp, #4]
	ldr	r0, [sp, #0x2c]		/* world */
	ldr	r1, [sp, #0x34]		/* player */
	mov	r2, r9
	adds	r3, r7, #0
	bl	Opponent_CheckCarsAhead
	adds	r6, r0, #0
	/* 463: if (drive >= 0) */
	cmp	r6, #0
	blt	.L08105168
	/* 465: s32 rpm = (car->spinSum >> 8) * 0x109A; */
	movs	r2, #0xfd
	lsls	r2, r2, #2
	adds	r0, r7, r2
	ldr	r0, [r0]
	asrs	r0, r0, #8
	ldr	r1, .L0810515C		/* =0x109a */
	muls	r1, r0, r1
	/* 466: s32 curve = Curve_Read((u8 *)gContext + 0x28C, rpm >> 8); */
	ldr	r0, .L08105160		/* =gContext */
	ldr	r0, [r0]
	movs	r3, #0xa3
	lsls	r3, r3, #2
	adds	r0, r0, r3
	asrs	r1, r1, #8
	bl	Curve_Read
	adds	r4, r0, #0
	/* 468: if (gTrackGroup == TRACK_33 && car->speed > 0x80000) */
	ldr	r0, .L08105164		/* =gTrackGroup */
	ldr	r0, [r0]
	cmp	r0, #0x21
	bne	.L08105138
	ldr	r1, [r7, #0x5c]
	movs	r0, #0x80
	lsls	r0, r0, #0xc
	cmp	r1, r0
	ble	.L08105138
	/* 469: drive = 0; */
	movs	r6, #0
.L08105138:
	/* 470: power = drive * (curve >> 15); */
	asrs	r0, r4, #0xf
	adds	r4, r6, #0
	muls	r4, r0, r4
	/* 471: brake = car->braking; */
	ldr	r5, [r7, #0x34]
	/* 472: the block's end */
	b	.L08105180
	.2byte	0x0000			/* padding */
.L08105144:	.4byte	0xFFFFF000
.L08105148:	.4byte	0x00009999
.L0810514C:	.4byte	0x00007FFF
.L08105150:	.4byte	0x00002666
.L08105154:	.4byte	0x0003D090
.L08105158:	.4byte	0x00004CCC
.L0810515C:	.4byte	0x0000109A
.L08105160:	.4byte	gContext
.L08105164:	.4byte	gTrackGroup
.L08105168:
	/* 475: power = 0; */
	movs	r4, #0
	movs	r5, #0
	/* 477: if (!Race_IsDrag() || car->speed > 0x100000) */
	bl	Race_IsDrag
	cmp	r0, #0
	beq	.L0810517E
	ldr	r1, [r7, #0x5c]
	movs	r0, #0x80
	lsls	r0, r0, #0xd
	cmp	r1, r0
	ble	.L08105180
.L0810517E:
	/* 478: brake = -drive; */
	rsbs	r5, r6, #0
.L08105180:
	/* 480: value = gWorldIsRace ? 8 : 12; */
	ldr	r0, .L081051D0		/* =gWorldIsRace */
	ldr	r0, [r0]
	movs	r6, #0xc
	cmp	r0, #0
	beq	.L0810518C
	movs	r6, #8
.L0810518C:
	/* 481: for (k = 0; k < 4; k++) */
	movs	r3, #0
	asrs	r4, r4, #8
	str	r4, [sp, #0x4c]
	lsls	r4, r5, #2
	str	r4, [sp, #0x88]
	mov	r12, r3
.L08105198:
	/* 483: struct Wheel *wheel = &car->wheels[k]; */
	movs	r0, #0x94
	muls	r0, r3, r0
	movs	r1, #0xd2
	lsls	r1, r1, #1
	adds	r0, r0, r1
	adds	r2, r7, r0

	/* matching: the power written first: the cartridge multiplies the share in r0 by the
	 * shifted power kept at sp+76 (muls r0, r4 at 0x081051AA) */
	/* 488: wheel->spin += ((power >> 8) * (wheel->driveShare >> 4) >> value) *
	 * body->driveScale >> 8; */
	ldr	r0, [r2, #0x70]
	asrs	r0, r0, #4
	ldr	r4, [sp, #0x4c]
	muls	r0, r4, r0
	asrs	r0, r6
	ldr	r4, [sp, #0x80]
	ldr	r1, [r4]
	muls	r0, r1, r0
	asrs	r0, r0, #8
	ldr	r1, [r2, #0x64]
	adds	r0, r1, r0
	str	r0, [r2, #0x64]
	/* 489: if (brake > 0) */
	cmp	r5, #0
	ble	.L081051E2
	/* 491: if (wheel->spin >= 0) */
	cmp	r0, #0
	blt	.L081051D4
	/* 493: wheel->spin -= brake << 2; */
	ldr	r1, [sp, #0x88]
	subs	r0, r0, r1
	str	r0, [r2, #0x64]
	/* 494: if (wheel->spin < 0) */
	cmp	r0, #0
	bge	.L081051E2
	/* 496: the block's end */
	b	.L081051DE
.L081051D0:	.4byte	gWorldIsRace
.L081051D4:
	/* 499: wheel->spin += brake << 2; */
	ldr	r1, [sp, #0x88]
	adds	r0, r0, r1
	str	r0, [r2, #0x64]
	/* 500: if (wheel->spin > 0) */
	cmp	r0, #0
	ble	.L081051E2
.L081051DE:
	/* 501: wheel->spin = 0; */
	mov	r4, r12
	str	r4, [r2, #0x64]
.L081051E2:
	/* 481: for (k = 0; k < 4; k++) */
	adds	r3, #1
	cmp	r3, #3
	ble	.L08105198
	/* 506: world->lastSector = entity->node; */
	mov	r5, r10
	ldrh	r0, [r5]
	ldr	r1, [sp, #0x50]
	strh	r0, [r1]
	/* 507: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r5]
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	ldr	r3, [r3, #0x10]
	mov	r4, r9
	ldr	r0, [r4, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r5]
	/* 508: if (entity->node == NO_SECTOR) */
	lsls	r0, r0, #0x10
	ldr	r1, .L08105244		/* =0xffff0000 */
	cmp	r0, r1
	bne	.L08105214
	/* 509: entity->node = node; */
	add	r0, sp, #0x40
	ldrh	r0, [r0]
	strh	r0, [r5]
.L08105214:
	/* 510: if (gWorldIsRace == 0) */
	ldr	r0, .L08105248		/* =gWorldIsRace */
	ldr	r0, [r0]
	cmp	r0, #0
	bne	.L08105250
	/* 512: body->momentum.y += (gBodyPull * body->mass >> 12) * step >> 11; */
	ldr	r0, .L0810524C		/* =gBodyPull */
	ldr	r1, [r0]
	mov	r2, r8
	ldr	r0, [r2]
	muls	r0, r1, r0
	asrs	r0, r0, #0xc
	ldr	r3, [sp, #0x3c]		/* step */
	adds	r1, r0, #0
	muls	r1, r3, r1
	asrs	r1, r1, #0xb
	ldr	r0, [r2, #0x34]
	adds	r0, r0, r1
	str	r0, [r2, #0x34]
	/* 513: Car_RunPhysics(world, entity, step); */
	ldr	r0, [sp, #0x2c]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x3c]		/* step */
	bl	Car_RunPhysics
	/* 514: the block's end */
	b	.L081052A4
	.2byte	0x0000			/* padding */
.L08105244:	.4byte	0xFFFF0000
.L08105248:	.4byte	gWorldIsRace
.L0810524C:	.4byte	gBodyPull
.L08105250:
	/* 517: height = Ground_GetHeight(world, entity->node, body->position.x >> 8,
	 * body->position.z >> 8) - body->position.y - GROUND_OFFSET; */
	mov	r4, r10
	ldrh	r1, [r4]
	mov	r5, r8
	ldr	r2, [r5, #8]
	asrs	r2, r2, #8
	ldr	r3, [r5, #0x10]
	asrs	r3, r3, #8
	ldr	r0, [sp, #0x2c]		/* world */
	bl	Ground_GetHeight
	ldr	r1, [r5, #0xc]
	subs	r0, r0, r1
	ldr	r1, .L08105290		/* =0xffffeae0 */
	adds	r1, r0, r1
	str	r1, [sp, #0x44]		/* height */
	/* 519: if (height > 0x1000) */
	movs	r0, #0x80
	lsls	r0, r0, #5
	cmp	r1, r0
	ble	.L08105294
	/* 520: body->momentum.y += (body->mass * 9 << 7 >> 12) * step >> 11; */
	ldr	r1, [r5]
	lsls	r0, r1, #3
	adds	r0, r0, r1
	lsls	r0, r0, #7
	asrs	r0, r0, #0xc
	ldr	r2, [sp, #0x3c]		/* step */
	adds	r1, r0, #0
	muls	r1, r2, r1
	asrs	r1, r1, #0xb
	ldr	r0, [r5, #0x34]
	adds	r0, r0, r1
	str	r0, [r5, #0x34]
	b	.L081052A4
.L08105290:	.4byte	0xFFFFEAE0
.L08105294:
	/* 523: Car_ApplyWheelGrip(world, entity, step); */
	ldr	r0, [sp, #0x2c]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x3c]		/* step */
	bl	Car_ApplyWheelGrip
	/* 524: body->momentum.y = 0; */
	movs	r0, #0
	mov	r3, r8
	str	r0, [r3, #0x34]
.L081052A4:
	mov	r4, r8
	/* 527: if (body->orientation[1].y <= 0xF7F) */
	ldr	r1, [r4, #0x70]
	ldr	r0, .L081054D0		/* =0xf7f */
	cmp	r1, r0
	bgt	.L081052EE
	mov	r1, r8
	/* 529: Math_CrossVector(&force, &body->orientation[1], &sMinusYAxis); */
	adds	r1, #0x6c
	ldr	r2, .L081054D4		/* =sMinusYAxis */
	add	r0, sp, #8
	bl	Math_CrossVector
	/* 530: value = Math_DotVector(&force, &body->angularMomentum) * 0x1100 >> 12; */
	adds	r4, #0x48
	add	r0, sp, #8
	adds	r1, r4, #0
	bl	Math_DotVector
	lsls	r1, r0, #4
	adds	r1, r1, r0
	lsls	r1, r1, #8
	asrs	r6, r1, #0xc
	mov	r5, r8
	/* 531: if (body->orientation[1].y <= 0xDFF) */
	ldr	r1, [r5, #0x70]
	ldr	r0, .L081054D8		/* =0xdff */
	cmp	r1, r0
	bgt	.L081052DA
	/* 532: value -= 0x4000; */
	ldr	r0, .L081054DC		/* =0xffffc000 */
	adds	r6, r6, r0
.L081052DA:
	/* 533: Math_ScaleVector(&force, &force, -value); */
	rsbs	r2, r6, #0
	add	r0, sp, #8
	adds	r1, r0, #0
	bl	Math_ScaleVector
	/* 534: Math_AddVector(&body->angularMomentum, &body->angularMomentum, &force); */
	adds	r0, r4, #0
	adds	r1, r4, #0
	add	r2, sp, #8
	bl	Math_AddVector
.L081052EE:
	/* 536: car->flags = 0; */
	movs	r1, #0x8c
	lsls	r1, r1, #3
	adds	r0, r7, r1
	movs	r4, #0
	str	r4, [r0]
	mov	r2, r8

	/* matching: the place written first in both sums: the cartridge adds the tripled heading
	 * into the register holding the place (adds r2, r2, r0 at 0x08105304, adds r3, r3, r0 at
	 * 0x08105312) */
	/* 540: Car_BounceOffWalls(world, entity, (entity->place.x + body->orientation[2].x * 3)
	 * >> 8, (entity->place.z + body->orientation[2].z * 3) >> 8, entity->place.y >> 8); */
	ldr	r1, [r2, #0x78]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	adds	r2, r2, r0
	asrs	r2, r2, #8
	ldr	r5, [sp, #0x6c]
	ldr	r1, [r5]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	ldr	r3, [r3, #0x14]
	adds	r3, r3, r0
	asrs	r3, r3, #8
	mov	r1, r9
	ldr	r0, [r1, #0x10]
	asrs	r0, r0, #8
	str	r0, [sp]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	Car_BounceOffWalls
	/* 542: before = entity->place; */
	ldr	r1, [sp, #0x54]
	ldr	r0, [sp, #0x58]
	ldm	r0!, {r2, r3, r5}
	stm	r1!, {r2, r3, r5}
	mov	r0, r8
	/* 543: Body_Step(body, step * 2); */
	ldr	r1, [sp, #0x60]
	bl	Body_Step
	/* 544: if (gWorldIsRace != 0) */
	ldr	r0, .L081054E0		/* =gWorldIsRace */
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L081053D8
	/* 548: if (height <= 0x1000) */
	movs	r6, #0x80
	lsls	r6, r6, #5
	ldr	r0, [sp, #0x44]		/* height */
	cmp	r0, r6
	bgt	.L08105362
	/* 549: body->position.y = Ground_GetHeight(world, entity->node, body->position.x >> 8,
	 * body->position.z >> 8) - GROUND_OFFSET; */
	mov	r2, r10
	ldrh	r1, [r2]
	mov	r3, r8
	ldr	r2, [r3, #8]
	asrs	r2, r2, #8
	ldr	r3, [r3, #0x10]
	asrs	r3, r3, #8
	ldr	r0, [sp, #0x2c]		/* world */
	bl	Ground_GetHeight
	ldr	r5, .L081054E4		/* =0xffffeae0 */
	adds	r0, r0, r5
	mov	r1, r8
	str	r0, [r1, #0xc]
.L08105362:
	mov	r2, r8
	/* 551: body->angularMomentum.x = 0; */
	str	r4, [r2, #0x48]
	/* 552: body->angularMomentum.z = 0; */
	str	r4, [r2, #0x50]
	/* 553: Sector_GetGroundNode(world, entity->node); */
	mov	r3, r10
	ldrh	r1, [r3]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	Sector_GetGroundNode
	mov	r4, r10
	/* 554: normal = Sector_GetGroundNormal(world, entity->node); */
	ldrh	r1, [r4]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	Sector_GetGroundNormal
	/* 555: body->orientation[1].x = normal[0]; */
	movs	r5, #0
	ldrsh	r2, [r0, r5]
	mov	r1, r8
	str	r2, [r1, #0x6c]
	/* 556: body->orientation[1].y = normal[1]; */
	movs	r3, #2
	ldrsh	r1, [r0, r3]
	mov	r4, r8
	str	r1, [r4, #0x70]
	/* 557: body->orientation[1].z = normal[2]; */
	movs	r5, #4
	ldrsh	r3, [r0, r5]
	str	r3, [r4, #0x74]
	/* 558: if (body->orientation[1].y < 0) */
	cmp	r1, #0
	bge	.L081053A2
	/* 560: body->orientation[1].x = -body->orientation[1].x; */
	rsbs	r0, r2, #0
	str	r0, [r4, #0x6c]
	/* 561: body->orientation[1].y = -body->orientation[1].y; */
	rsbs	r0, r1, #0
	str	r0, [r4, #0x70]
	/* 562: body->orientation[1].z = -body->orientation[1].z; */
	rsbs	r0, r3, #0
	str	r0, [r4, #0x74]
.L081053A2:
	mov	r1, r8
	/* 564: if (body->orientation[1].y == 0) */
	ldr	r0, [r1, #0x70]
	cmp	r0, #0
	bne	.L081053AC
	/* 565: body->orientation[1].y = FX_ONE; */
	str	r6, [r1, #0x70]
.L081053AC:
	mov	r5, r8
	/* 566: Math_CrossVector(&body->orientation[0], &body->orientation[1],
	 * &body->orientation[2]); */
	adds	r5, #0x6c
	mov	r4, r8
	adds	r4, #0x78
	ldr	r0, [sp, #0x68]
	adds	r1, r5, #0
	adds	r2, r4, #0
	bl	Math_CrossVector
	/* 567: Vector_Normalize(&body->orientation[0]); */
	ldr	r0, [sp, #0x68]
	bl	Vector_Normalize
	/* 568: Math_CrossVector(&body->orientation[2], &body->orientation[0],
	 * &body->orientation[1]); */
	adds	r0, r4, #0
	ldr	r1, [sp, #0x68]
	adds	r2, r5, #0
	bl	Math_CrossVector
	mov	r0, r8
	/* 569: Quat_FromMatrix(body->rotation, body->orientation); */
	adds	r0, #0x20
	ldr	r1, [sp, #0x68]
	bl	Quat_FromMatrix
.L081053D8:
	/* 571: force.x = 0; */
	movs	r0, #0
	str	r0, [sp, #8]		/* force */
	/* 572: force.y = car->centreY; */
	ldr	r2, .L081054E8		/* =0x454 */
	adds	r0, r7, r2
	ldr	r0, [r0]
	str	r0, [sp, #0xc]
	/* 573: force.z = car->centreZ; */
	movs	r3, #0x8b
	lsls	r3, r3, #3
	adds	r0, r7, r3
	ldr	r0, [r0]
	str	r0, [sp, #0x10]
	/* 574: Math_MulVectorMatrix(&force, &force, (const s32 *)body->orientation); */
	add	r0, sp, #8
	adds	r1, r0, #0
	ldr	r2, [sp, #0x68]
	bl	Math_MulVectorMatrix
	/* 575: Math_SubVector(&entity->place, &body->position, &force); */
	ldr	r0, [sp, #0x58]
	ldr	r1, [sp, #0x5c]
	add	r2, sp, #8
	bl	Math_SubVector
	/* 576: world->lastSector = entity->node; */
	mov	r4, r10
	ldrh	r0, [r4]
	ldr	r5, [sp, #0x50]
	strh	r0, [r5]
	/* 577: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r4]
	mov	r7, r9
	ldr	r2, [r7, #0xc]
	ldr	r3, [r7, #0x10]
	ldr	r0, [r7, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r4]
	/* 578: if (entity->node != NO_SECTOR) */
	lsls	r0, r0, #0x10
	lsrs	r5, r0, #0x10
	ldr	r0, .L081054EC		/* =0xffff */
	cmp	r5, r0
	beq	.L081054F0
	ldrh	r1, [r4]
	/* 580: if (entity->node != node && body->position.y - Ground_GetHeight(world,
	 * entity->node, body->position.x >> 8, body->position.z >> 8) > 0x8000) */
	ldr	r0, [sp, #0x40]		/* node */
	cmp	r1, r0
	bne	.L08105432
	b	.L08105570
.L08105432:
	mov	r3, r8
	ldr	r2, [r3, #8]
	asrs	r2, r2, #8
	ldr	r3, [r3, #0x10]
	asrs	r3, r3, #8
	ldr	r0, [sp, #0x2c]		/* world */
	bl	Ground_GetHeight
	mov	r4, r8
	ldr	r1, [r4, #0xc]
	subs	r1, r1, r0
	movs	r0, #0x80
	lsls	r0, r0, #8
	cmp	r1, r0
	bgt	.L08105452
	b	.L08105570
.L08105452:
	/* 586: Math_SubVector(&move, &entity->place, &before); */
	add	r4, sp, #0x14
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]
	ldr	r2, [sp, #0x54]
	bl	Math_SubVector
	/* 587: for (tries = 6; entity->node != node && tries != 0; tries--) */
	movs	r6, #6
	mov	r5, r10
	ldrh	r0, [r5]
	adds	r1, r4, #0
	ldr	r7, [sp, #0x40]		/* node */
	cmp	r0, r7
	beq	.L081054B4
.L0810546C:
	/* 589: Math_ScaleVector(&move, &move, 0x800); */
	adds	r0, r4, #0
	adds	r1, r4, #0
	movs	r2, #0x80
	lsls	r2, r2, #4
	bl	Math_ScaleVector
	/* 590: world->lastSector = node; */
	add	r0, sp, #0x40
	ldrh	r1, [r0]
	ldr	r0, [sp, #0x50]
	strh	r1, [r0]
	/* 591: entity->node = node; */
	add	r1, sp, #0x40
	ldrh	r1, [r1]
	strh	r1, [r5]
	/* 592: Math_AddVector(&entity->place, &move, &before); */
	ldr	r0, [sp, #0x58]
	adds	r1, r4, #0
	ldr	r2, [sp, #0x54]
	bl	Math_AddVector
	/* 593: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r5]
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	ldr	r3, [r3, #0x10]
	mov	r7, r9
	ldr	r0, [r7, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r5]
	/* 587: for (tries = 6; entity->node != node && trie ... */
	subs	r6, #1
	ldrh	r0, [r5]
	ldr	r1, [sp, #0x40]		/* node */
	cmp	r0, r1
	beq	.L081054B4
	cmp	r6, #0
	bne	.L0810546C
.L081054B4:
	/* 595: Math_AddVector(&body->position, &entity->place, &force); */
	ldr	r0, [sp, #0x5c]
	ldr	r1, [sp, #0x58]
	add	r2, sp, #8
	bl	Math_AddVector
	/* 596: if (entity->node == NO_SECTOR) */
	mov	r2, r10
	ldrh	r1, [r2]
	ldr	r0, .L081054EC		/* =0xffff */
	cmp	r1, r0
	bne	.L08105570
	/* 597: entity->node = node; */
	add	r3, sp, #0x40
	ldrh	r3, [r3]
	strh	r3, [r2]
	/* 599: the block's end */
	b	.L08105570
.L081054D0:	.4byte	0x00000F7F
.L081054D4:	.4byte	sMinusYAxis
.L081054D8:	.4byte	0x00000DFF
.L081054DC:	.4byte	0xFFFFC000
.L081054E0:	.4byte	gWorldIsRace
.L081054E4:	.4byte	0xFFFFEAE0
.L081054E8:	.4byte	0x00000454
.L081054EC:	.4byte	0x0000FFFF
.L081054F0:
	/* 604: Math_SubVector(&move, &entity->place, &before); */
	add	r4, sp, #0x14
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]
	ldr	r2, [sp, #0x54]
	bl	Math_SubVector
	/* 605: for (tries = 6; entity->node == NO_SECTOR && tries != 0; tries--) */
	movs	r6, #6
	mov	r7, r10
	ldrh	r0, [r7]
	adds	r1, r4, #0
	cmp	r0, r5
	bne	.L08105566
	mov	r5, r10
	mov	r8, r0
.L0810550C:
	/* 607: Math_ScaleVector(&move, &move, 0x800); */
	adds	r0, r4, #0
	adds	r1, r4, #0
	movs	r2, #0x80
	lsls	r2, r2, #4
	bl	Math_ScaleVector
	/* 608: world->lastSector = node; */
	add	r0, sp, #0x40
	ldrh	r1, [r0]
	ldr	r0, [sp, #0x50]
	strh	r1, [r0]
	/* 609: entity->node = node; */
	add	r1, sp, #0x40
	ldrh	r1, [r1]
	strh	r1, [r5]
	/* 610: Math_AddVector(&entity->place, &move, &before); */
	ldr	r0, [sp, #0x58]
	adds	r1, r4, #0
	ldr	r2, [sp, #0x54]
	bl	Math_AddVector
	/* 611: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r5]
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	ldr	r3, [r3, #0x10]
	mov	r7, r9
	ldr	r0, [r7, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x2c]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r5]
	/* 605: for (tries = 6; entity->node == NO_SECTOR && ... */
	subs	r6, #1
	lsls	r0, r0, #0x10
	lsrs	r0, r0, #0x10
	cmp	r0, r8
	bne	.L08105566
	cmp	r6, #0
	bne	.L0810550C
	/* 613: if (entity->node == NO_SECTOR) */
	mov	r0, r10
	ldrh	r1, [r0]
	ldr	r0, .L08105598		/* =0xffff */
	cmp	r1, r0
	bne	.L08105566
	/* 614: entity->node = node; */
	add	r1, sp, #0x40
	ldrh	r2, [r1]
	mov	r1, r10
	strh	r2, [r1]
.L08105566:
	/* 615: Math_AddVector(&body->position, &entity->place, &force); */
	ldr	r0, [sp, #0x5c]
	ldr	r1, [sp, #0x58]
	add	r2, sp, #8
	bl	Math_AddVector
.L08105570:
	/* 617: if (entity->status & 4) */
	mov	r2, r9
	ldrh	r1, [r2, #8]
	movs	r0, #4
	ands	r0, r1
	cmp	r0, #0
	beq	.L08105586
	/* 618: Car_MeetFollowingCars(world, entity, step); */
	ldr	r0, [sp, #0x2c]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x3c]		/* step */
	bl	Car_MeetFollowingCars
.L08105586:
	/* 619: return 1; */
	movs	r0, #1
	/* 620: the function's end */
	add	sp, #0x8c
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r1}
	bx	r1
.L08105598:	.4byte	0x0000FFFF
	.size	Car_DriveToAim, .-Car_DriveToAim
