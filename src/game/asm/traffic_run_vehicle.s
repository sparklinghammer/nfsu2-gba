/* rom:0x119BA8..0x11A3C8 -- a traffic vehicle's frame, by its state: driving, new, thrown, gone.
 *
 * Arguments: r0 the world, r1 the vehicle's entity. Answers 1, or 0xFFFF when its segment of path
 * is missing. Nothing calls it by name: it is the traffic's routine in sEntityRoutines, which
 * Traffic_RunVehicles (traffic_tests.c) runs. Nothing is done while gRaceTraffic is 0.
 *
 * Driving (tested first): the speed rises to gTrafficTopSpeed, one step every
 * gTrafficSpeedUpFrames frames; the heading turns over eight frames to the place aimed at, a point
 * of the lane (sTrafficLaneOffsets) or of the path; the height, the pitch and the sector follow, a
 * steep rise ahead throws the vehicle, and Entity_BumpCars tests the hits. New: Entity_PutOnGround
 * sets it on the road. Thrown: it slides and spins, bounces off the walls, and goes once its time
 * is out and the player far. Gone: its drive block is given back and the entity taken out of the
 * world.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/traffic_vehicle_08119BA8.c, the whole routine; the number before a statement is
 * its line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            diff, farHeight
 *   r1            distance, groundAhead, climb, rise
 *   r2            segment, player, half
 *   r4            state, ahead, near, nearHeight
 *   r5            laneLength, far
 *   r7            entity
 *   r8            length
 *   r9            turn
 *   r10           point
 *   [sp, #0x0]    world
 *   [sp, #0x4]    speed
 *   [sp, #0x8]    from
 *   [sp, #0xC]    node
 *   [sp, #0x10]   drive */

	.syntax unified
	.text
	.thumb
	.global Traffic_RunVehicle
	.type	Traffic_RunVehicle, %function
	.thumb_func
Traffic_RunVehicle:

	/* rom:0x119BA8 -- a traffic vehicle's frame, by its state: driving, new, thrown, gone. */
	/* 339: s32 Traffic_RunVehicle(struct World *world, struct Entity *entity) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x24
	str	r0, [sp]		/* world */
	adds	r7, r1, #0

	/* matching: 32 bits wide: as a u16 it is copied to a second register that the cartridge
	 * does not have (after 0x08119BBC) */
	/* 347: s32 state = entity->state; */
	adds	r5, r7, #0
	adds	r5, #0x4a
	ldrh	r4, [r5]
	/* 350: u16 node = entity->node; */
	adds	r0, r7, #0
	adds	r0, #0x78
	ldrh	r0, [r0]
	str	r0, [sp, #0xc]		/* node */
	/* 351: struct TrafficDrive *drive = entity->drive; */
	adds	r6, r7, #0
	adds	r6, #0x8c
	ldr	r0, [r6]
	str	r0, [sp, #0x10]		/* drive */
	/* 367: if (gRaceTraffic == 0) */
	ldr	r0, .L08119C5C		/* =gRaceTraffic */
	ldrb	r0, [r0]
	cmp	r0, #0
	bne	.L08119BD8
	b	.L0811A3B2
.L08119BD8:
	/* 369: if (state == STATE_DRIVING) */
	cmp	r4, #1
	beq	.L08119BDE
	b	.L0811A18A
.L08119BDE:
	/* 371: entity->speed = BASE_SPEED; */
	movs	r0, #5
	str	r0, [r7, #0x24]
	/* 372: entity->timer++; */
	adds	r1, r7, #0
	adds	r1, #0x52
	ldrh	r0, [r1]
	adds	r0, #1
	strh	r0, [r1]
	/* 373: if (entity->timer >= gTrafficSpeedUpFrames) */
	ldrh	r2, [r1]
	ldr	r0, .L08119C60		/* =gTrafficSpeedUpFrames */
	ldr	r0, [r0]
	mov	r9, r1
	cmp	r2, r0
	blo	.L08119C0C
	/* 375: if ((u32)entity->speed < gTrafficTopSpeed) */
	ldr	r0, .L08119C64		/* =gTrafficTopSpeed */
	ldr	r1, [r7, #0x24]
	ldr	r0, [r0]
	cmp	r1, r0
	bhs	.L08119C06
	/* 376: entity->speed++; */
	adds	r0, r1, #1
	str	r0, [r7, #0x24]
.L08119C06:
	/* 377: entity->timer = 0; */
	movs	r0, #0
	mov	r1, r9
	strh	r0, [r1]
.L08119C0C:
	/* 379: speed = entity->speed; */
	ldr	r2, [r7, #0x24]
	str	r2, [sp, #4]		/* speed */

	/* matching: the player through a pointer: the index is multiplied before the entities
	 * are loaded (0x08119C14, 0x08119C1A) */
	/* 382: player = &world->entities[gViewTarget]; */
	ldr	r0, .L08119C68		/* =gViewTarget */
	ldr	r1, [r0]
	movs	r0, #0xa4
	muls	r1, r0, r1
	ldr	r3, [sp]		/* world */
	ldr	r0, [r3, #0x3c]
	adds	r2, r0, r1
	/* 383: dx = (player->x >> 8) - (entity->x >> 8); */
	ldr	r1, [r2, #0xc]
	asrs	r1, r1, #8
	ldr	r0, [r7, #0xc]
	asrs	r0, r0, #8
	subs	r5, r1, r0
	/* 384: dz = (player->z >> 8) - (entity->z >> 8); */
	ldr	r1, [r2, #0x14]
	asrs	r1, r1, #8
	ldr	r0, [r7, #0x14]
	asrs	r0, r0, #8
	subs	r4, r1, r0
	/* 385: dx >>= 8; */
	asrs	r5, r5, #8
	/* 386: dz >>= 8; */
	asrs	r4, r4, #8

	/* matching: the sum is a variable handed to Math_Abs and set from its answer (adds r0,
	 * r1, #0 at 0x08119C40, adds r1, r0, #0 at 0x08119C46; the same at 0x0811A21E in the
	 * thrown state) */
	/* 390: distance = dx * dx + dz * dz; */
	adds	r1, r5, #0
	muls	r1, r5, r1
	adds	r0, r4, #0
	muls	r0, r4, r0
	adds	r1, r1, r0
	/* 391: distance = Math_Abs(distance); */
	adds	r0, r1, #0
	bl	Math_Abs
	adds	r1, r0, #0
	/* 392: if (distance > FAR) */
	movs	r0, #0x80
	lsls	r0, r0, #6
	cmp	r1, r0
	ble	.L08119C6C
.L08119C50:
	/* 394: entity->state = STATE_GONE; */
	adds	r1, r7, #0
	adds	r1, #0x4a
	movs	r0, #2
	strh	r0, [r1]
	/* 395: return 1; */
	b	.L0811A3B2
	.2byte	0x0000			/* padding */
.L08119C5C:	.4byte	gRaceTraffic
.L08119C60:	.4byte	gTrafficSpeedUpFrames
.L08119C64:	.4byte	gTrafficTopSpeed
.L08119C68:	.4byte	gViewTarget
.L08119C6C:

	/* matching: each point's address is the segment's first point plus the index, two
	 * additions (0x08119E08..0x08119E1C), as in Traffic_Spawn matching: the segment in its
	 * variable first: the cartridge loads the world again for the points (0x08119C82) */
	/* 401: segment = &world->segments[entity->segment]; */
	adds	r4, r7, #0
	adds	r4, #0x72
	ldrh	r0, [r4]
	lsls	r0, r0, #3
	ldr	r2, [sp]		/* world */
	ldr	r1, [r2, #0x40]
	adds	r2, r1, r0
	/* 402: point = &world->points[segment->firstPoint] + entity->point; */
	ldr	r1, [r2, #4]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #3
	ldr	r3, [sp]		/* world */
	ldr	r2, [r3, #0x44]
	adds	r2, r2, r0
	adds	r3, r7, #0
	adds	r3, #0x9c
	movs	r0, #0
	ldrsh	r1, [r3, r0]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #3
	adds	r2, r2, r0
	mov	r10, r2
	/* 403: if (drive->turnLeft != 0) */
	ldr	r1, [sp, #0x10]		/* drive */
	ldr	r0, [r1, #0x1c]
	str	r4, [sp, #0x20]
	str	r3, [sp, #0x18]
	cmp	r0, #0
	beq	.L08119D24
	/* 405: drive->progress += TURN_STEP; */
	ldr	r1, [r1, #0x18]
	movs	r2, #0x80
	lsls	r2, r2, #2
	adds	r1, r1, r2
	ldr	r3, [sp, #0x10]		/* drive */
	str	r1, [r3, #0x18]
	/* 406: drive->turnLeft--; */
	subs	r0, #1
	str	r0, [r3, #0x1c]
	/* 407: entity->velocityX = drive->fromX + (drive->turnX * drive->progress >> 12); */
	ldr	r0, [r3, #0x10]
	muls	r0, r1, r0
	asrs	r0, r0, #0xc
	ldr	r1, [r3, #8]
	adds	r1, r1, r0
	str	r1, [r7, #0x18]

	/* matching: the progress written first for z: the cartridge reloads it (ldr r2, [r3,
	 * #24] at 0x08119CC2) before the turn's z (ldr r0, [r3, #20] at 0x08119CC4) */
	/* 411: entity->velocityZ = drive->fromZ + (drive->progress * drive->turnZ >> 12); */
	ldr	r2, [r3, #0x18]
	ldr	r0, [r3, #0x14]
	muls	r0, r2, r0
	asrs	r0, r0, #0xc
	ldr	r2, [r3, #0xc]
	adds	r2, r2, r0
	str	r2, [r7, #0x20]
	/* 412: entity->heading = Iwram_Call2(ANGLE_ROUTINE, entity->velocityX,
	 * entity->velocityZ); */
	ldr	r0, .L08119D58		/* =Render_ArcTangent */
	ldr	r3, .L08119D5C		/* =Render_EmitWall */
	subs	r0, r0, r3
	lsrs	r0, r0, #2
	bl	Iwram_Call2
	strh	r0, [r7, #0x32]
	/* 413: entity->targetHeading = entity->heading; */
	movs	r4, #0x32
	ldrsh	r0, [r7, r4]
	str	r0, [r7, #0x2c]
	/* 414: if (drive->turnLeft == 0) */
	ldr	r1, [sp, #0x10]		/* drive */
	ldr	r0, [r1, #0x1c]
	cmp	r0, #0
	bne	.L08119D24
	/* 416: dx = drive->aimX - (entity->x >> 8); */
	ldr	r0, [r7, #0xc]
	asrs	r0, r0, #8
	ldr	r4, [r1]
	subs	r4, r4, r0
	/* 417: dz = drive->aimZ - (entity->z >> 8); */
	ldr	r0, [r7, #0x14]
	asrs	r0, r0, #8
	ldr	r5, [r1, #4]
	subs	r5, r5, r0
	/* 418: length = Math_SquareRoot(dx * dx + dz * dz); */
	adds	r0, r4, #0
	muls	r0, r4, r0
	adds	r1, r5, #0
	muls	r1, r5, r1
	adds	r0, r0, r1
	bl	Math_SquareRoot
	mov	r8, r0

	/* matching: each difference is shifted in place, then copied for the division (lsls r4,
	 * r4, #12; adds r0, r4, #0 at 0x08119D0C; the same along the path at 0x08119F6E) */
	/* 422: dx <<= 12; */
	lsls	r4, r4, #0xc
	/* 423: entity->velocityX = dx / length; */
	adds	r0, r4, #0
	mov	r1, r8
	bl	__divsi3
	str	r0, [r7, #0x18]
	/* 424: dz <<= 12; */
	lsls	r5, r5, #0xc
	/* 425: entity->velocityZ = dz / length; */
	adds	r0, r5, #0
	mov	r1, r8
	bl	__divsi3
	str	r0, [r7, #0x20]
.L08119D24:

	/* matching: the two velocities are read, then multiplied, then added (0x08119D24 to
	 * 0x08119D38) */
	/* 430: dirX = entity->velocityX; */
	ldr	r5, [r7, #0x18]
	/* 431: dirZ = entity->velocityZ; */
	ldr	r4, [r7, #0x20]
	/* 432: dirX *= speed; */
	ldr	r2, [sp, #4]		/* speed */
	muls	r5, r2, r5
	/* 433: dirZ *= speed; */
	muls	r4, r2, r4
	/* 434: entity->x += dirX; */
	ldr	r0, [r7, #0xc]
	adds	r0, r0, r5
	str	r0, [r7, #0xc]
	/* 435: entity->z += dirZ; */
	ldr	r0, [r7, #0x14]
	adds	r0, r0, r4
	str	r0, [r7, #0x14]
	/* 436: if (entity->spin != 0) */
	ldr	r1, [r7, #0x38]
	cmp	r1, #0
	beq	.L08119D60
	/* 438: entity->heading += entity->spin; */
	ldrh	r0, [r7, #0x32]
	adds	r0, r0, r1
	strh	r0, [r7, #0x32]
	/* 439: entity->spin >>= 1; */
	asrs	r1, r1, #1
	str	r1, [r7, #0x38]
	/* 440: if (entity->spin == 0) */
	cmp	r1, #0
	bne	.L08119D86
	/* 442: entity->speed = 1; */
	movs	r0, #1
	str	r0, [r7, #0x24]
	/* 443: entity->timer = 0; */
	mov	r3, r9
	strh	r1, [r3]
	/* 445: the block's end */
	b	.L08119D86
.L08119D58:	.4byte	Render_ArcTangent
.L08119D5C:	.4byte	Render_EmitWall
.L08119D60:
	/* 446: else if (entity->heading != entity->targetHeading) */
	movs	r4, #0x32
	ldrsh	r0, [r7, r4]
	ldr	r1, [r7, #0x2c]
	cmp	r0, r1
	beq	.L08119D86
	/* 448: s32 diff = entity->heading - entity->targetHeading; */
	subs	r0, r0, r1
	/* 449: s32 half = diff >> 1; */
	asrs	r2, r0, #1
	/* 451: if (diff == 0) */
	cmp	r0, #0
	bne	.L08119D76
	/* 452: entity->heading = entity->targetHeading; */
	strh	r1, [r7, #0x32]
	b	.L08119D86
.L08119D76:
	/* 453: else if (diff < 0) */
	cmp	r0, #0
	bge	.L08119D80
	/* 454: entity->heading += half; */
	ldrh	r0, [r7, #0x32]
	adds	r0, r0, r2
	b	.L08119D84
.L08119D80:
	/* 456: entity->heading -= half; */
	ldrh	r0, [r7, #0x32]
	subs	r0, r0, r2
.L08119D84:
	strh	r0, [r7, #0x32]
.L08119D86:
	/* 459: segment = &world->segments[entity->segment]; */
	ldr	r1, [sp, #0x20]
	ldrh	r0, [r1]
	lsls	r0, r0, #3
	ldr	r2, [sp]		/* world */
	ldr	r1, [r2, #0x40]
	adds	r2, r1, r0
	/* 460: if (segment == NULL) */
	cmp	r2, #0
	bne	.L08119DA0
	/* 461: return NO_SECTOR; */
	ldr	r0, .L08119D9C		/* =0xffff */
	b	.L0811A3B4
	.2byte	0x0000			/* padding */
.L08119D9C:	.4byte	0x0000FFFF
.L08119DA0:
	/* 462: if (entity->mode == MODE_LANE) */
	adds	r0, r7, #0
	adds	r0, #0x9e
	movs	r4, #0
	ldrsh	r3, [r0, r4]
	str	r0, [sp, #0x1c]
	cmp	r3, #1
	beq	.L08119DB0
	b	.L08119EC8
.L08119DB0:

	/* matching: the two differences are shifted in a second step, here and in the two tests
	 * below (asrs r5, r5, #8; asrs r4, r4, #8 at 0x08119DC4, 0x08119EE8 and 0x08119FB6) */
	/* 467: dx = (drive->aimX << 8) - entity->x; */
	ldr	r1, [sp, #0x10]		/* drive */
	ldr	r0, [r1]
	lsls	r0, r0, #8
	ldr	r1, [r7, #0xc]
	subs	r5, r0, r1
	/* 468: dz = (drive->aimZ << 8) - entity->z; */
	ldr	r3, [sp, #0x10]		/* drive */
	ldr	r0, [r3, #4]
	lsls	r0, r0, #8
	ldr	r1, [r7, #0x14]
	subs	r4, r0, r1
	/* 469: dx >>= 8; */
	asrs	r5, r5, #8
	/* 470: dz >>= 8; */
	asrs	r4, r4, #8
	/* 471: if ((u32)((dx * dx + dz * dz) >> 8) < gTrafficAimReach * speed) */
	adds	r0, r5, #0
	muls	r0, r5, r0
	adds	r1, r4, #0
	muls	r1, r4, r1
	adds	r0, r0, r1
	asrs	r1, r0, #8
	ldr	r0, .L08119EC0		/* =gTrafficAimReach */
	ldr	r0, [r0]
	ldr	r4, [sp, #4]		/* speed */
	muls	r0, r4, r0
	cmp	r1, r0
	blo	.L08119DE2
	b	.L08119FDA
.L08119DE2:
	/* 481: from = point; */
	mov	r0, r10
	str	r0, [sp, #8]		/* from */
	/* 482: next = Path_WrapPointIndex(entity->point + entity->laneStep, segment); */
	ldr	r1, [sp, #0x18]
	movs	r3, #0
	ldrsh	r0, [r1, r3]
	adds	r1, r7, #0
	adds	r1, #0x9a
	movs	r4, #0
	ldrsh	r1, [r1, r4]
	adds	r5, r0, r1
	/* 330: if (index >= path->points - 2) */
	ldrh	r1, [r2]
	subs	r0, r1, #2
	cmp	r5, r0
	blt	.L08119E00
	/* 331: index = 0; */
	movs	r5, #0
.L08119E00:
	/* 332: if (index < 0) */
	cmp	r5, #0
	bge	.L08119E08
	/* 333: index += path->points - 2; */
	subs	r0, r5, #2
	adds	r5, r0, r1
.L08119E08:
	/* 483: point = &world->points[segment->firstPoint] + next; */
	ldr	r1, [r2, #4]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #3
	ldr	r2, [sp]		/* world */
	ldr	r1, [r2, #0x44]
	adds	r1, r1, r0
	lsls	r0, r5, #1
	adds	r0, r0, r5
	lsls	r0, r0, #3
	adds	r1, r1, r0
	mov	r10, r1
	/* 484: entity->point = next; */
	movs	r3, #0
	mov	r8, r3
	ldr	r4, [sp, #0x18]
	strh	r5, [r4]
	/* 485: dirX = point->x - from->x; */
	ldr	r1, [r1]
	ldr	r2, [sp, #8]		/* from */
	ldr	r0, [r2]
	subs	r4, r1, r0
	/* 486: dirZ = point->z - from->z; */
	mov	r3, r10
	ldr	r1, [r3, #4]
	ldr	r0, [r2, #4]
	subs	r6, r1, r0
	/* 487: laneLength = Math_SquareRoot(dirX * dirX + dirZ * dirZ); */
	adds	r0, r4, #0
	muls	r0, r4, r0
	adds	r1, r6, #0
	muls	r1, r6, r1
	adds	r0, r0, r1
	bl	Math_SquareRoot
	adds	r5, r0, #0
	/* 488: unitX = (dirX << 12) / laneLength; */
	lsls	r0, r4, #0xc
	adds	r1, r5, #0
	bl	__divsi3
	adds	r4, r0, #0
	/* 489: unitZ = (dirZ << 12) / laneLength; */
	lsls	r0, r6, #0xc
	adds	r1, r5, #0
	bl	__divsi3
	/* 490: drive->aimX = point->x + (unitZ * sTrafficLaneOffsets[drive->lane] >> 8); */
	ldr	r1, .L08119EC4		/* =sTrafficLaneOffsets */
	ldr	r3, [sp, #0x10]		/* drive */
	ldr	r2, [r3, #0x24]
	lsls	r2, r2, #2
	adds	r2, r2, r1
	ldr	r1, [r2]
	muls	r0, r1, r0
	asrs	r0, r0, #8
	mov	r1, r10
	ldr	r3, [r1]
	adds	r3, r3, r0
	ldr	r0, [sp, #0x10]		/* drive */
	str	r3, [r0]
	ldr	r0, [r2]
	/* 491: drive->aimZ = point->z - (sTrafficLaneOffsets[drive->lane] * unitX >> 8); */
	muls	r0, r4, r0
	asrs	r0, r0, #8
	ldr	r1, [r1, #4]
	subs	r1, r1, r0
	ldr	r2, [sp, #0x10]		/* drive */
	str	r1, [r2, #4]
	/* 492: dirX = drive->aimX - from->x; */
	ldr	r4, [sp, #8]		/* from */
	ldr	r0, [r4]
	subs	r4, r3, r0
	ldr	r2, [sp, #8]		/* from */
	/* 493: dirZ = drive->aimZ - from->z; */
	ldr	r0, [r2, #4]
	subs	r6, r1, r0
	/* 494: unitX = (dirX << 12) / laneLength; */
	lsls	r0, r4, #0xc
	adds	r1, r5, #0
	bl	__divsi3
	adds	r4, r0, #0
	/* 495: unitZ = (dirZ << 12) / laneLength; */
	lsls	r0, r6, #0xc
	adds	r1, r5, #0
	bl	__divsi3
	/* 496: drive->fromX = entity->velocityX; */
	ldr	r1, [r7, #0x18]
	ldr	r3, [sp, #0x10]		/* drive */
	str	r1, [r3, #8]
	/* 497: drive->fromZ = entity->velocityZ; */
	ldr	r1, [r7, #0x20]
	str	r1, [r3, #0xc]
	/* 498: drive->turnX = unitX - entity->velocityX; */
	ldr	r1, [r7, #0x18]
	subs	r4, r4, r1
	str	r4, [r3, #0x10]
	/* 499: drive->turnZ = unitZ - entity->velocityZ; */
	ldr	r1, [r7, #0x20]
	subs	r0, r0, r1
	str	r0, [r3, #0x14]
	mov	r4, r8
	/* 500: drive->progress = 0; */
	str	r4, [r3, #0x18]
	/* 501: drive->turnLeft = TURN_FRAMES; */
	movs	r0, #8
	str	r0, [r3, #0x1c]
	/* 503: the block's end */
	b	.L08119FDA
.L08119EC0:	.4byte	gTrafficAimReach
.L08119EC4:	.4byte	sTrafficLaneOffsets
.L08119EC8:
	/* 504: else if (entity->mode == MODE_PATH) */
	cmp	r3, #2
	bne	.L08119FA4

	/* matching: the drive is read again from the entity into r9 (0x08119ED2); the function's
	 * own pointer is in the frame (sp+16), and this turn's length beside it (sp+20) */
	/* 509: struct TrafficDrive *turn = entity->drive; */
	adds	r0, r7, #0
	adds	r0, #0x8c
	ldr	r0, [r0]
	mov	r9, r0
	/* 511: dx = (point->x << 8) - entity->x; */
	mov	r1, r10
	ldr	r0, [r1]
	lsls	r0, r0, #8
	ldr	r1, [r7, #0xc]
	subs	r5, r0, r1
	mov	r4, r10
	/* 512: dz = (point->z << 8) - entity->z; */
	ldr	r0, [r4, #4]
	lsls	r0, r0, #8
	ldr	r1, [r7, #0x14]
	subs	r4, r0, r1
	/* 513: dx >>= 8; */
	asrs	r5, r5, #8
	/* 514: dz >>= 8; */
	asrs	r4, r4, #8
	/* 515: if ((u32)((dx * dx + dz * dz) >> 8) < gTrafficAimReach * speed) */
	adds	r0, r5, #0
	muls	r0, r5, r0
	adds	r1, r4, #0
	muls	r1, r4, r1
	adds	r0, r0, r1
	asrs	r1, r0, #8
	ldr	r0, .L08119F20		/* =gTrafficAimReach */
	ldr	r0, [r0]
	ldr	r4, [sp, #4]		/* speed */
	muls	r0, r4, r0
	cmp	r1, r0
	bhs	.L08119FDA
	/* 519: from = point; */
	mov	r0, r10
	str	r0, [sp, #8]		/* from */
	/* 520: next = entity->point + 1; */
	ldr	r1, [sp, #0x18]
	movs	r4, #0
	ldrsh	r0, [r1, r4]
	adds	r5, r0, #1
	/* 521: if (next >= segment->points) */
	ldrh	r0, [r2]
	cmp	r5, r0
	blt	.L08119F24
	/* 522: entity->state = entity->mode; */
	adds	r0, r7, #0
	adds	r0, #0x4a
	strh	r3, [r0]
	b	.L08119FDA
	.2byte	0x0000			/* padding */
.L08119F20:	.4byte	gTrafficAimReach
.L08119F24:
	/* 525: point = &world->points[segment->firstPoint] + next; */
	ldr	r1, [r2, #4]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #3
	ldr	r2, [sp]		/* world */
	ldr	r1, [r2, #0x44]
	adds	r1, r1, r0
	lsls	r0, r5, #1
	adds	r0, r0, r5
	lsls	r0, r0, #3
	adds	r1, r1, r0
	mov	r10, r1
	/* 526: entity->point = next; */
	movs	r3, #0
	mov	r8, r3
	ldr	r4, [sp, #0x18]
	strh	r5, [r4]
	/* 527: dx = point->x - from->x; */
	ldr	r4, [r1]
	ldr	r1, [sp, #8]		/* from */
	ldr	r0, [r1]
	subs	r4, r4, r0
	/* 528: dz = point->z - from->z; */
	mov	r2, r10
	ldr	r5, [r2, #4]
	ldr	r0, [r1, #4]
	subs	r5, r5, r0
	/* 529: length = Math_SquareRoot(dx * dx + dz * dz); */
	adds	r0, r4, #0
	muls	r0, r4, r0
	adds	r1, r5, #0
	muls	r1, r5, r1
	adds	r0, r0, r1
	bl	Math_SquareRoot
	str	r0, [sp, #0x14]
	/* 530: turn->fromX = entity->velocityX; */
	ldr	r0, [r7, #0x18]
	mov	r3, r9
	str	r0, [r3, #8]
	/* 531: turn->fromZ = entity->velocityZ; */
	ldr	r0, [r7, #0x20]
	str	r0, [r3, #0xc]
	/* 532: dx <<= 12; */
	lsls	r4, r4, #0xc
	/* 533: turn->turnX = dx / length - entity->velocityX; */
	adds	r0, r4, #0
	ldr	r1, [sp, #0x14]
	bl	__divsi3
	ldr	r1, [r7, #0x18]
	subs	r0, r0, r1
	mov	r4, r9
	str	r0, [r4, #0x10]
	/* 534: dz <<= 12; */
	lsls	r5, r5, #0xc
	/* 535: turn->turnZ = dz / length - entity->velocityZ; */
	adds	r0, r5, #0
	ldr	r1, [sp, #0x14]
	bl	__divsi3
	ldr	r1, [r7, #0x20]
	subs	r0, r0, r1
	str	r0, [r4, #0x14]
	/* 536: turn->aimX = point->x; */
	mov	r1, r10
	ldr	r0, [r1]
	str	r0, [r4]
	/* 537: turn->aimZ = point->z; */
	ldr	r0, [r1, #4]
	str	r0, [r4, #4]
	mov	r2, r8
	/* 538: turn->progress = 0; */
	str	r2, [r4, #0x18]
	/* 539: turn->turnLeft = TURN_FRAMES; */
	movs	r0, #8
	str	r0, [r4, #0x1c]
	/* 542: the block's end */
	b	.L08119FDA
.L08119FA4:
	/* 545: dx = (point->x << 8) - entity->x; */
	mov	r3, r10
	ldr	r0, [r3]
	lsls	r0, r0, #8
	ldr	r1, [r7, #0xc]
	subs	r5, r0, r1
	/* 546: gapZ = (point->z << 8) - entity->z; */
	ldr	r0, [r3, #4]
	lsls	r0, r0, #8
	ldr	r1, [r7, #0x14]
	subs	r4, r0, r1
	/* 547: dx >>= 8; */
	asrs	r5, r5, #8
	/* 548: gapZ >>= 8; */
	asrs	r4, r4, #8
	/* 549: if ((u32)((dx * dx + gapZ * gapZ) >> 8) < gTrafficAimReach * speed) */
	adds	r1, r5, #0
	muls	r1, r5, r1
	adds	r0, r4, #0
	muls	r0, r4, r0
	adds	r1, r1, r0
	asrs	r1, r1, #8
	ldr	r0, .L0811A148		/* =gTrafficAimReach */
	ldr	r0, [r0]
	ldr	r4, [sp, #4]		/* speed */
	muls	r0, r4, r0
	cmp	r1, r0
	bhs	.L08119FDA
	/* 550: entity->state = STATE_GONE; */
	adds	r1, r7, #0
	adds	r1, #0x4a
	movs	r0, #2
	strh	r0, [r1]
.L08119FDA:
	/* 553: Sector_RemoveEntity(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Sector_RemoveEntity
	/* 554: world->searchX = entity->x >> 8; */
	ldr	r0, [sp]		/* world */
	adds	r0, #0xc0
	mov	r8, r0
	ldr	r0, [r7, #0xc]
	asrs	r0, r0, #8
	mov	r1, r8
	str	r0, [r1]
	/* 555: world->searchZ = entity->z >> 8; */
	ldr	r2, [sp]		/* world */
	adds	r2, #0xc8
	mov	r10, r2
	ldr	r0, [r7, #0x14]
	asrs	r0, r0, #8
	str	r0, [r2]
	/* 556: world->lastSector = entity->node; */
	adds	r4, r7, #0
	adds	r4, #0x78
	ldrh	r0, [r4]
	ldr	r5, [sp]		/* world */
	adds	r5, #0xea
	strh	r0, [r5]
	/* 557: entity->node = Traffic_FindSector(world); */
	ldr	r0, [sp]		/* world */
	bl	Traffic_FindSector
	strh	r0, [r4]
	/* 558: if (entity->node == NO_SECTOR) */
	lsls	r0, r0, #0x10
	ldr	r1, .L0811A14C		/* =0xffff0000 */
	mov	r9, r4
	mov	r6, r10
	cmp	r0, r1
	bne	.L0811A022
	/* 559: entity->node = node; */
	mov	r3, sp
	ldrh	r3, [r3, #0xc]
	strh	r3, [r4]
.L0811A022:
	/* 560: entity->y = Ground_GetHeight(world, entity->node, entity->x >> 8, entity->z >>
	 * 8); */
	mov	r4, r9
	ldrh	r1, [r4]
	ldr	r2, [r7, #0xc]
	asrs	r2, r2, #8
	ldr	r3, [r7, #0x14]
	asrs	r3, r3, #8
	ldr	r0, [sp]		/* world */
	bl	Ground_GetHeight
	str	r0, [r7, #0x10]
	/* 561: if (entity->node != node || !(drive->flags & 1)) */
	ldrh	r0, [r4]
	ldr	r1, [sp, #0xc]		/* node */
	cmp	r0, r1
	bne	.L0811A04A
	ldr	r2, [sp, #0x10]		/* drive */
	ldr	r0, [r2, #0x20]
	movs	r1, #1
	ands	r0, r1
	cmp	r0, #0
	bne	.L0811A0A0
.L0811A04A:
	/* 563: drive->flags |= 1; */
	ldr	r3, [sp, #0x10]		/* drive */
	ldr	r0, [r3, #0x20]
	movs	r1, #1
	orrs	r0, r1
	str	r0, [r3, #0x20]
	/* 564: if (entity->mode == MODE_LANE) */
	ldr	r4, [sp, #0x1c]
	movs	r1, #0
	ldrsh	r0, [r4, r1]
	cmp	r0, #1
	bne	.L0811A0A0
	/* 566: struct TrafficDrive *ahead = entity->drive; */
	adds	r0, r7, #0
	adds	r0, #0x8c
	ldr	r4, [r0]

	/* the ground's height ahead and the climb to it in variables of their own: the cartridge
	 * subtracts the car's height (0x0811A086..0x0811A08A) before it loads the angle
	 * routine's address (0x0811A08C) */
	/* 571: s32 groundAhead = Ground_GetHeight(world, entity->node, (entity->x + ahead->fromX
	 * + ahead->turnX) >> 8, (entity->z + ahead->fromZ + ahead->turnZ) >> 8); */
	mov	r2, r9
	ldrh	r1, [r2]
	ldr	r2, [r7, #0xc]
	ldr	r0, [r4, #8]
	adds	r2, r2, r0
	ldr	r0, [r4, #0x10]
	adds	r2, r2, r0
	asrs	r2, r2, #8
	ldr	r3, [r7, #0x14]
	ldr	r0, [r4, #0xc]
	adds	r3, r3, r0
	ldr	r0, [r4, #0x14]
	adds	r3, r3, r0
	asrs	r3, r3, #8
	ldr	r0, [sp]		/* world */
	bl	Ground_GetHeight
	adds	r1, r0, #0
	/* 574: s32 climb = groundAhead - entity->y; */
	ldr	r0, [r7, #0x10]
	subs	r1, r1, r0
	/* 576: entity->pitch = -Iwram_Call2(ANGLE_ROUTINE, climb, 0xC00); */
	ldr	r0, .L0811A150		/* =Render_ArcTangent */
	ldr	r2, .L0811A154		/* =Render_EmitWall */
	subs	r0, r0, r2
	lsrs	r0, r0, #2
	movs	r2, #0xc0
	lsls	r2, r2, #4
	bl	Iwram_Call2
	rsbs	r0, r0, #0
	strh	r0, [r7, #0x30]
.L0811A0A0:
	/* 579: Sector_AddEntity(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Sector_AddEntity
	/* 580: if (entity->mode == MODE_LANE) */
	ldr	r3, [sp, #0x1c]
	movs	r4, #0
	ldrsh	r0, [r3, r4]
	cmp	r0, #1
	bne	.L0811A16E
	/* 585: world->searchX = (entity->x + (entity->velocityX << 7)) >> 8; */
	ldr	r1, [r7, #0x18]
	lsls	r1, r1, #7
	ldr	r0, [r7, #0xc]
	adds	r0, r0, r1
	asrs	r0, r0, #8
	mov	r1, r8
	str	r0, [r1]
	/* 586: world->searchZ = (entity->z + (entity->velocityZ << 7)) >> 8; */
	ldr	r1, [r7, #0x20]
	lsls	r1, r1, #7
	ldr	r0, [r7, #0x14]
	adds	r0, r0, r1
	asrs	r0, r0, #8
	str	r0, [r6]
	/* 587: world->lastSector = entity->node; */
	mov	r2, r9
	ldrh	r0, [r2]
	strh	r0, [r5]
	/* 588: near = Traffic_FindSector(world); */
	ldr	r0, [sp]		/* world */
	bl	Traffic_FindSector
	adds	r4, r0, #0
	/* 589: if (near != NO_SECTOR) */
	ldr	r3, .L0811A158		/* =0xffff */
	mov	r9, r3
	cmp	r4, r9
	beq	.L0811A16E
	/* 591: world->searchX += entity->velocityX >> 5; */
	ldr	r1, [r7, #0x18]
	asrs	r1, r1, #5
	mov	r2, r8
	ldr	r0, [r2]
	adds	r0, r0, r1
	str	r0, [r2]
	/* 592: world->searchZ += entity->velocityZ >> 5; */
	ldr	r1, [r7, #0x20]
	asrs	r1, r1, #5
	ldr	r0, [r6]
	adds	r0, r0, r1
	str	r0, [r6]
	/* 593: world->lastSector = near; */
	strh	r4, [r5]
	/* 594: far = Traffic_FindSector(world); */
	ldr	r0, [sp]		/* world */
	bl	Traffic_FindSector
	adds	r5, r0, #0
	/* 595: if (far != NO_SECTOR) */
	cmp	r5, r9
	beq	.L0811A16E
	/* 597: s32 nearHeight = Ground_GetHeight(world, near, world->searchX, world->searchZ); */
	mov	r3, r8
	ldr	r2, [r3]
	ldr	r3, [r6]
	ldr	r0, [sp]		/* world */
	adds	r1, r4, #0
	bl	Ground_GetHeight
	adds	r4, r0, #0
	/* 601: world->searchX -= entity->velocityX >> 5; */
	ldr	r1, [r7, #0x18]
	asrs	r1, r1, #5
	mov	r2, r8
	ldr	r0, [r2]
	subs	r0, r0, r1
	str	r0, [r2]
	/* 602: world->searchZ -= entity->velocityZ >> 5; */
	ldr	r0, [r7, #0x20]
	asrs	r0, r0, #5
	ldr	r3, [r6]
	subs	r3, r3, r0
	str	r3, [r6]
	/* 603: farHeight = Ground_GetHeight(world, far, world->searchX, world->searchZ); */
	ldr	r2, [r2]
	ldr	r0, [sp]		/* world */
	adds	r1, r5, #0
	bl	Ground_GetHeight
	/* 604: rise = nearHeight - farHeight; */
	subs	r1, r4, r0
	/* 605: if (rise >= 0 ? rise > STEEP : farHeight - nearHeight > STEEP) */
	cmp	r1, #0
	blt	.L0811A15C
	movs	r0, #0x80
	lsls	r0, r0, #7
	cmp	r1, r0
	bgt	.L0811A166
	b	.L0811A16E
	.2byte	0x0000			/* padding */
.L0811A148:	.4byte	gTrafficAimReach
.L0811A14C:	.4byte	0xFFFF0000
.L0811A150:	.4byte	Render_ArcTangent
.L0811A154:	.4byte	Render_EmitWall
.L0811A158:	.4byte	0x0000FFFF
.L0811A15C:
	subs	r1, r0, r4
	movs	r0, #0x80
	lsls	r0, r0, #7
	cmp	r1, r0
	ble	.L0811A16E
.L0811A166:
	/* 606: entity->state = STATE_THROWN; */
	adds	r1, r7, #0
	adds	r1, #0x4a
	movs	r0, #3
	strh	r0, [r1]
.L0811A16E:
	/* 610: i = Entity_BumpCars(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Entity_BumpCars
	adds	r1, r0, #0
	/* 611: if (i != 0 && (i & HIT)) */
	cmp	r1, #0
	bne	.L0811A17E
	b	.L0811A33A
.L0811A17E:
	movs	r0, #2
	ands	r0, r1
	cmp	r0, #0
	beq	.L0811A188
	b	.L0811A3B2
.L0811A188:
	/* 614: the block's end */
	b	.L0811A33A
.L0811A18A:
	/* 615: else if (state == STATE_NEW) */
	cmp	r4, #0
	bne	.L0811A1A2
	/* 617: Entity_PutOnGround(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Entity_PutOnGround
	/* 622: entity->state = STATE_DRIVING; */
	movs	r0, #1
	strh	r0, [r5]
	/* 624: entity->line = 0; */
	adds	r0, r7, #0
	adds	r0, #0xa0
	strh	r4, [r0]
	/* 625: the block's end */
	b	.L0811A3B2
.L0811A1A2:
	/* 626: else if (state == STATE_THROWN) */
	cmp	r4, #3
	beq	.L0811A1A8
	b	.L0811A34C
.L0811A1A8:
	/* 628: s32 ageStep = 600 / (gFrameStep / 28); */
	ldr	r0, .L0811A1E0		/* =gFrameStep */
	ldr	r0, [r0]
	movs	r1, #0x1c
	bl	__divsi3
	adds	r1, r0, #0
	movs	r0, #0x96
	lsls	r0, r0, #2
	bl	__divsi3
	/* 630: entity->thrownTime += ageStep; */
	adds	r2, r7, #0
	adds	r2, #0x56
	ldrh	r1, [r2]
	adds	r1, r1, r0
	strh	r1, [r2]

	/* matching: two tests with the same body: the cartridge has the body after the first
	 * (0x0811A1DA) and the second jumps back to it (beq at 0x0811A1EC) */
	/* 634: if (entity->thrownTime > 500) */
	lsls	r1, r1, #0x10
	asrs	r1, r1, #0x10
	movs	r0, #0xfa
	lsls	r0, r0, #1
	cmp	r1, r0
	ble	.L0811A1EE
	/* 636: if (entity->thrownTime > 2000) */
	movs	r0, #0xfa
	lsls	r0, r0, #3
	cmp	r1, r0
	ble	.L0811A1E4
.L0811A1DA:
	/* 638: entity->state = STATE_GONE; */
	movs	r0, #2
	strh	r0, [r5]
	/* 639: return 1; */
	b	.L0811A3B2
.L0811A1E0:	.4byte	gFrameStep
.L0811A1E4:
	/* 641: if (!(entity->flags & 4)) */
	ldrh	r1, [r7, #0xa]
	movs	r0, #4
	ands	r0, r1
	cmp	r0, #0
	beq	.L0811A1DA
.L0811A1EE:
	/* 647: player = &world->entities[gViewTarget]; */
	ldr	r0, .L0811A344		/* =gViewTarget */
	ldr	r1, [r0]
	movs	r0, #0xa4
	muls	r1, r0, r1
	ldr	r3, [sp]		/* world */
	ldr	r0, [r3, #0x3c]
	adds	r2, r0, r1
	/* 648: dx = (player->x >> 8) - (entity->x >> 8); */
	ldr	r1, [r2, #0xc]
	asrs	r1, r1, #8
	ldr	r0, [r7, #0xc]
	asrs	r0, r0, #8
	subs	r5, r1, r0
	/* 649: dz = (player->z >> 8) - (entity->z >> 8); */
	ldr	r1, [r2, #0x14]
	asrs	r1, r1, #8
	ldr	r0, [r7, #0x14]
	asrs	r0, r0, #8
	subs	r4, r1, r0
	/* 650: dx >>= 8; */
	asrs	r5, r5, #8
	/* 651: dz >>= 8; */
	asrs	r4, r4, #8
	/* 652: distance = dx * dx + dz * dz; */
	adds	r1, r5, #0
	muls	r1, r5, r1
	adds	r0, r4, #0
	muls	r0, r4, r0
	adds	r1, r1, r0
	/* 653: distance = Math_Abs(distance); */
	adds	r0, r1, #0
	bl	Math_Abs
	adds	r1, r0, #0
	/* 654: if (distance > THROWN_FAR) */
	movs	r0, #0xfa
	lsls	r0, r0, #2
	cmp	r1, r0
	ble	.L0811A230
	b	.L08119C50
.L0811A230:
	/* 659: if (ABS(entity->velocityX) > 1 || ABS(entity->velocityZ) > 1) */
	ldr	r0, [r7, #0x18]
	cmp	r0, #0
	bge	.L0811A238
	rsbs	r0, r0, #0
.L0811A238:
	cmp	r0, #1
	bgt	.L0811A252
	ldr	r0, [r7, #0x20]
	cmp	r0, #0
	bge	.L0811A244
	rsbs	r0, r0, #0
.L0811A244:
	movs	r4, #0x78
	adds	r4, r4, r7
	mov	r9, r4
	ldr	r5, [sp]		/* world */
	adds	r5, #0xea
	cmp	r0, #1
	ble	.L0811A268
.L0811A252:
	/* 661: world->lastSector = entity->node; */
	adds	r4, r7, #0
	adds	r4, #0x78
	ldrh	r0, [r4]
	ldr	r5, [sp]		/* world */
	adds	r5, #0xea
	strh	r0, [r5]
	/* 662: Body_BounceOffWalls(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Body_BounceOffWalls
	mov	r9, r4
.L0811A268:
	/* 664: entity->x += entity->velocityX; */
	ldr	r0, [r7, #0xc]
	ldr	r1, [r7, #0x18]
	adds	r0, r0, r1
	str	r0, [r7, #0xc]
	/* 665: entity->z += entity->velocityZ; */
	ldr	r0, [r7, #0x14]
	ldr	r2, [r7, #0x20]
	adds	r0, r0, r2
	str	r0, [r7, #0x14]
	/* 666: entity->velocityX -= entity->velocityX >> 5; */
	asrs	r0, r1, #5
	subs	r1, r1, r0
	str	r1, [r7, #0x18]
	/* 667: if (entity->velocityX == -1) */
	movs	r3, #1
	rsbs	r3, r3, #0
	cmp	r1, r3
	bne	.L0811A28A
	/* 668: entity->velocityX = 0; */
	movs	r0, #0
	str	r0, [r7, #0x18]
.L0811A28A:
	/* 669: entity->velocityZ -= entity->velocityZ >> 5; */
	asrs	r0, r2, #5
	subs	r0, r2, r0
	str	r0, [r7, #0x20]
	/* 670: if (entity->velocityZ == -1) */
	cmp	r0, r3
	bne	.L0811A298
	/* 671: entity->velocityZ = 0; */
	movs	r0, #0
	str	r0, [r7, #0x20]
.L0811A298:
	/* 672: world->searchX = entity->x >> 8; */
	ldr	r2, [sp]		/* world */
	adds	r2, #0xc0
	ldr	r0, [r7, #0xc]
	asrs	r0, r0, #8
	str	r0, [r2]
	/* 673: world->searchY = entity->y >> 8; */
	ldr	r1, [sp]		/* world */
	adds	r1, #0xc4
	ldr	r0, [r7, #0x10]
	asrs	r0, r0, #8
	str	r0, [r1]
	/* 674: world->searchZ = entity->z >> 8; */
	ldr	r1, [sp]		/* world */
	adds	r1, #0xc8
	ldr	r0, [r7, #0x14]
	asrs	r0, r0, #8
	str	r0, [r1]
	/* 675: world->lastSector = entity->node; */
	mov	r3, r9
	ldrh	r0, [r3]
	strh	r0, [r5]
	/* 676: if (entity->spin != 0) */
	ldr	r4, [r7, #0x38]
	mov	r8, r2
	adds	r6, r1, #0
	cmp	r4, #0
	beq	.L0811A2E0
	/* 678: entity->heading += entity->spin; */
	ldrh	r0, [r7, #0x32]
	adds	r0, r0, r4
	strh	r0, [r7, #0x32]
	/* 679: entity->spin -= entity->spin >> 4; */
	asrs	r0, r4, #4
	subs	r0, r4, r0
	str	r0, [r7, #0x38]
	/* 680: if (ABS(entity->spin) <= 15) */
	cmp	r0, #0
	bge	.L0811A2D8
	rsbs	r0, r0, #0
.L0811A2D8:
	cmp	r0, #0xf
	bgt	.L0811A2E0
	/* 681: entity->spin = 0; */
	movs	r0, #0
	str	r0, [r7, #0x38]
.L0811A2E0:
	/* 683: node = entity->node; */
	mov	r4, r9
	ldrh	r0, [r4]
	str	r0, [sp, #0xc]		/* node */
	/* 684: Sector_RemoveEntity(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Sector_RemoveEntity
	/* 685: world->searchX = entity->x >> 8; */
	ldr	r0, [r7, #0xc]
	asrs	r0, r0, #8
	mov	r1, r8
	str	r0, [r1]
	/* 686: world->searchZ = entity->z >> 8; */
	ldr	r0, [r7, #0x14]
	asrs	r0, r0, #8
	str	r0, [r6]
	/* 687: world->lastSector = entity->node; */
	ldrh	r0, [r4]
	strh	r0, [r5]
	/* 688: entity->node = Traffic_FindSector(world); */
	ldr	r0, [sp]		/* world */
	bl	Traffic_FindSector
	strh	r0, [r4]
	/* 689: if (entity->node == NO_SECTOR) */
	lsls	r0, r0, #0x10
	ldr	r1, .L0811A348		/* =0xffff0000 */
	cmp	r0, r1
	bne	.L0811A316
	/* 690: entity->node = node; */
	mov	r2, sp
	ldrh	r2, [r2, #0xc]
	strh	r2, [r4]
.L0811A316:
	/* 691: Sector_AddEntity(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Sector_AddEntity
	/* 692: entity->y = Ground_GetHeight(world, entity->node, entity->x >> 8, entity->z >>
	 * 8); */
	mov	r3, r9
	ldrh	r1, [r3]
	ldr	r2, [r7, #0xc]
	asrs	r2, r2, #8
	ldr	r3, [r7, #0x14]
	asrs	r3, r3, #8
	ldr	r0, [sp]		/* world */
	bl	Ground_GetHeight
	str	r0, [r7, #0x10]
	/* 693: Entity_BumpCars(world, entity); */
	ldr	r0, [sp]		/* world */
	adds	r1, r7, #0
	bl	Entity_BumpCars
.L0811A33A:
	/* 694: entity->slot = 0xFF; */
	adds	r1, r7, #0
	adds	r1, #0x88
	movs	r0, #0xff
	strb	r0, [r1]
	/* 695: the block's end */
	b	.L0811A3B2
.L0811A344:	.4byte	gViewTarget
.L0811A348:	.4byte	0xFFFF0000
.L0811A34C:
	/* 696: else if (state == STATE_GONE) */
	cmp	r4, #2
	bne	.L0811A3B2
	/* 698: if (drive != NULL) */
	ldr	r4, [sp, #0x10]		/* drive */
	cmp	r4, #0
	beq	.L0811A360
	adds	r0, r4, #0
	/* 700: Memory_Free(drive); */
	bl	Memory_Free
	/* 701: entity->drive = NULL; */
	movs	r0, #0
	str	r0, [r6]
.L0811A360:
	/* 703: entity->status &= ~1; */
	ldrh	r1, [r7, #8]
	ldr	r0, .L0811A390		/* =0xfffe */
	ands	r0, r1
	strh	r0, [r7, #8]
	/* 704: entity->slot = 0xFF; */
	adds	r1, r7, #0
	adds	r1, #0x88
	movs	r0, #0xff
	strb	r0, [r1]
	/* 705: World_UnlinkEntity(world, entity->number); */
	ldrh	r1, [r7]
	ldr	r0, [sp]		/* world */
	bl	World_UnlinkEntity
	/* 706: gVehiclesAlive--; */
	ldr	r1, .L0811A394		/* =gVehiclesAlive */
	ldrb	r0, [r1]
	subs	r0, #1
	strb	r0, [r1]
	/* 707: for (i = 0; i < SLOTS; i++) */
	movs	r2, #0
	/* 709: if (gTrafficRecords[i] == entity) */
	ldr	r1, .L0811A398		/* =gTrafficRecords */
	ldr	r0, [r1]
	cmp	r0, r7
	bne	.L0811A39C
	/* 711: gTrafficRecords[i] = NULL; */
	str	r2, [r1]
	/* 712: break; */
	b	.L0811A3B2
	.2byte	0x0000			/* padding */
.L0811A390:	.4byte	0x0000FFFE
.L0811A394:	.4byte	gVehiclesAlive
.L0811A398:	.4byte	gTrafficRecords
.L0811A39C:
	/* 707: for (i = 0; i < SLOTS; i++) */
	adds	r2, #1
	cmp	r2, #7
	bgt	.L0811A3B2
	/* 709: if (gTrafficRecords[i] == entity) */
	ldr	r0, .L0811A3C4		/* =gTrafficRecords */
	lsls	r1, r2, #2
	adds	r1, r1, r0
	ldr	r0, [r1]
	cmp	r0, r7
	bne	.L0811A39C
	/* 711: gTrafficRecords[i] = NULL; */
	movs	r0, #0
	str	r0, [r1]
.L0811A3B2:
	/* 716: return 1; */
	movs	r0, #1
.L0811A3B4:
	/* 717: the function's end */
	add	sp, #0x24
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r1}
	bx	r1
.L0811A3C4:	.4byte	gTrafficRecords
	.size	Traffic_RunVehicle, .-Traffic_RunVehicle
