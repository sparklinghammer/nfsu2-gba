/* rom:0x0FF754..0x1001D0 -- the camera of a race, or of the garage's showroom, placed for the
 * frame.
 *
 * Arguments: r0 the world, r1 the view's transform to write, r2 set for the garage. No answer.
 * Nothing calls it by name: seven of the eight entries of sViewRoutines point to it, the eighth to
 * view_follow.c's routine.
 *
 * In order: (1) which view, Select held turning it round and gCameraOption with gViewWasNone
 * switching to the view behind the car (Camera_PlaceBehindCar written out in place); (2) the
 * projection's distance in gRaceView, 150 at rest, shortened while the player's nitrous burns; (3)
 * the heading gViewHeading, the player's in view 0, else the angle from the camera to the player,
 * or in the garage the slow turn and the pad's (gGarageTurnSpeed, gViewTilt, gCameraHeight); (4)
 * the place, from the offsets sViewOffsetsX, sViewOffsetsY and sViewOffsetsZ turned by the
 * heading, reached by 210/256 of the way a frame in a race and stopped by the walls
 * (Sector_BounceOffWalls); (5) the sector the view stands in, through the renderer's search in
 * IWRAM; (6) the height eased towards the ground, the shake of a drag race, the horizon; (7) the
 * window drawn into; (8) the sounds of entering and leaving a covered node.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/camera_frame_080FF754.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            pushX, jolt
 *   r1            fov, gapZ, height
 *   r2            pz, gapX, ground
 *   r3            px, body, pushZ
 *   r4            followed, toZ
 *   r5            shake
 *   r6            dz
 *   r7            dx
 *   r8            world
 *   [sp, #0x4C]   offset
 *   [sp, #0x58]   at
 *   [sp, #0x70]   forward
 *   [sp, #0x7C]   move
 *   [sp, #0x84]   view
 *   [sp, #0x88]   garage
 *   [sp, #0x8C]   box
 *   [sp, #0x90]   player
 *   [sp, #0x94]   camX
 *   [sp, #0x98]   camZ
 *   [sp, #0x9C]   behind
 *   [sp, #0xA0]   camY
 *   [sp, #0xA4]   lookBack */

	.syntax unified
	.text
	.thumb
	.global Camera_PlaceView
	.type	Camera_PlaceView, %function
	.thumb_func
Camera_PlaceView:

	/* rom:0x0FF754 -- the camera of a race (garage clear) or of the garage's showroom
	 * (garage set): the view's heading, place and transform, the sector it stands in, the
	 * window drawn into and the covered nodes' sounds. */
	/* 284: void Camera_PlaceView(struct World *world, struct Transform *view, s32 garage) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0xb0
	mov	r8, r0
	str	r1, [sp, #0x84]		/* view */
	str	r2, [sp, #0x88]		/* garage */
	/* 293: struct CarState *car = world->entities[gPlayerIndex].car; */
	ldr	r0, .L080FF818		/* =gPlayerIndex */
	ldr	r0, [r0]
	mov	r2, r8
	ldr	r1, [r2, #0x3c]
	movs	r3, #0xa4
	muls	r0, r3, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r5, [r0]
	/* 294: struct ViewBox *box = world->box; */
	ldr	r4, [r2, #0x60]
	str	r4, [sp, #0x8c]		/* box */
	/* 295: struct Entity *player = gPlayerEntity; */
	ldr	r0, .L080FF81C		/* =gPlayerEntity */
	ldr	r0, [r0]
	str	r0, [sp, #0x90]		/* player */
	/* 301: bool32 lookBack = FALSE; */
	movs	r6, #0
	str	r6, [sp, #0xa4]		/* lookBack */
	/* 309: if (garage == 0) */
	ldr	r0, [sp, #0x88]		/* garage */
	cmp	r0, #0
	bne	.L080FF864
	/* 311: if (gRacePhase == 6) */
	ldr	r0, .L080FF820		/* =gRacePhase */
	ldr	r0, [r0]
	ldr	r7, .L080FF824		/* =gKeysHeld */
	cmp	r0, #6
	bne	.L080FF79E
	/* 312: gKeysHeld &= ~KEY_SELECT; */
	ldrh	r1, [r7]
	ldr	r0, .L080FF828		/* =0xfffb */
	ands	r0, r1
	strh	r0, [r7]
.L080FF79E:
	/* 313: if (gKeysHeld & KEY_SELECT) */
	ldrh	r1, [r7]
	movs	r0, #4
	ands	r0, r1
	cmp	r0, #0
	beq	.L080FF7AC
	/* 314: lookBack = TRUE; */
	movs	r1, #1
	str	r1, [sp, #0xa4]		/* lookBack */
.L080FF7AC:
	/* 315: if (gCameraOption == 0 && gViewWasNone != 0) */
	ldr	r0, .L080FF82C		/* =gCameraOption */
	ldr	r1, [r0]
	adds	r2, r0, #0
	cmp	r1, #0
	bne	.L080FF854
	ldr	r1, .L080FF830		/* =gViewWasNone */
	ldr	r0, [r1]
	cmp	r0, #0
	beq	.L080FF854
	/* 319: gViewWasNone = garage; */
	ldr	r2, [sp, #0x88]		/* garage */
	str	r2, [r1]
	/* 320: gViewMode = 2; */
	ldr	r1, .L080FF834		/* =gViewMode */
	movs	r0, #2
	str	r0, [r1]
	/* 321: followed = &world->entities[gViewTarget]; */
	ldr	r0, .L080FF838		/* =gViewTarget */
	ldr	r0, [r0]
	muls	r0, r3, r0
	mov	r3, r8
	ldr	r4, [r3, #0x3c]
	adds	r4, r4, r0
	/* 322: offset.x = sViewOffsetsX[gViewMode] << 8; */
	ldr	r0, .L080FF83C		/* =sViewOffsetsX */
	ldr	r0, [r0, #8]
	lsls	r0, r0, #8
	str	r0, [sp, #0x4c]		/* offset */
	/* 323: offset.z = sViewOffsetsZ[gViewMode] << 8; */
	ldr	r0, .L080FF840		/* =sViewOffsetsZ */
	ldr	r0, [r0, #8]
	lsls	r0, r0, #8
	str	r0, [sp, #0x54]
	/* 324: gViewOffsetY = sViewOffsetsY[gViewMode]; */
	ldr	r1, .L080FF844		/* =gViewOffsetY */
	ldr	r0, .L080FF848		/* =sViewOffsetsY */
	ldr	r0, [r0, #8]
	str	r0, [r1]
	/* 325: Matrix_TurnY(&turn, followed->heading >> 8); */
	ldr	r1, [r4, #0x2c]
	asrs	r1, r1, #8
	add	r0, sp, #0x1c
	bl	Matrix_TurnY
	add	r0, sp, #0x1c
	add	r1, sp, #0x4c
	add	r2, sp, #0x58
	/* 326: Math_TransformVector(&turn, &offset, &at); */
	bl	Math_TransformVector
	/* 327: gCameraX = followed->x + at.x; */
	ldr	r2, .L080FF84C		/* =gCameraX */
	ldr	r0, [r4, #0xc]
	ldr	r1, [sp, #0x58]		/* at */
	adds	r0, r0, r1
	str	r0, [r2]
	/* 328: gCameraZ = followed->z + at.z; */
	ldr	r2, .L080FF850		/* =gCameraZ */
	ldr	r0, [r4, #0x14]
	ldr	r1, [sp, #0x60]
	adds	r0, r0, r1
	str	r0, [r2]
	/* 329: the block's end */
	b	.L080FF864
	.2byte	0x0000			/* padding */
.L080FF818:	.4byte	gPlayerIndex
.L080FF81C:	.4byte	gPlayerEntity
.L080FF820:	.4byte	gRacePhase
.L080FF824:	.4byte	gKeysHeld
.L080FF828:	.4byte	0x0000FFFB
.L080FF82C:	.4byte	gCameraOption
.L080FF830:	.4byte	gViewWasNone
.L080FF834:	.4byte	gViewMode
.L080FF838:	.4byte	gViewTarget
.L080FF83C:	.4byte	sViewOffsetsX
.L080FF840:	.4byte	sViewOffsetsZ
.L080FF844:	.4byte	gViewOffsetY
.L080FF848:	.4byte	sViewOffsetsY
.L080FF84C:	.4byte	gCameraX
.L080FF850:	.4byte	gCameraZ
.L080FF854:
	/* 330: else if (gCameraOption == 1) */
	ldr	r1, [r2]
	cmp	r1, #1
	bne	.L080FF864
	/* 332: gViewWasNone = 1; */
	ldr	r0, .L080FF8C4		/* =gViewWasNone */
	str	r1, [r0]
	/* 333: gViewMode = 0; */
	ldr	r1, .L080FF8C8		/* =gViewMode */
	movs	r0, #0
	str	r0, [r1]
.L080FF864:
	/* 337: if (car->nitrous) */
	ldr	r4, .L080FF8CC		/* =0x4f1 */
	adds	r0, r5, r4
	ldrb	r0, [r0]
	cmp	r0, #0
	beq	.L080FF8E4
	/* 339: struct RigidBody *body = &car->body; */
	adds	r3, r5, #0
	adds	r3, #0xe0
	/* 341: heading = world->entities[gPlayerIndex].heading >> 8; */
	ldr	r0, .L080FF8D0		/* =gPlayerIndex */
	ldr	r1, [r0]
	mov	r5, r8
	ldr	r2, [r5, #0x3c]
	movs	r0, #0xa4
	muls	r0, r1, r0
	adds	r0, r0, r2
	ldr	r4, [r0, #0x2c]
	asrs	r4, r4, #8
	/* 342: fov = (0x800 - Math_Abs(Angle_ShortestTurn(heading,
	 * Iwram_Call2(ROUTINE(Render_ArcTangent), body->velocity.x >> 8, body->velocity.z >>
	 * 8)))) >> 5; */
	ldr	r0, .L080FF8D4		/* =Render_ArcTangent */
	ldr	r1, .L080FF8D8		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	ldr	r1, [r3, #0x54]
	asrs	r1, r1, #8
	ldr	r2, [r3, #0x5c]
	asrs	r2, r2, #8
	bl	Iwram_Call2
	adds	r1, r0, #0
	adds	r0, r4, #0
	bl	Angle_ShortestTurn
	bl	Math_Abs
	movs	r1, #0x80
	lsls	r1, r1, #4
	subs	r1, r1, r0
	asrs	r1, r1, #5
	/* 346: if (fov < 0) */
	cmp	r1, #0
	bge	.L080FF8B2
	/* 347: fov = 0; */
	movs	r1, #0
.L080FF8B2:
	ldr	r2, .L080FF8DC		/* =gRaceView */
	/* 348: fov = DEPTH_REST - fov; */
	movs	r0, #0x96
	subs	r1, r0, r1
	/* 349: if (gRaceView.depth > fov) */
	ldr	r0, [r2, #0x1c]
	cmp	r0, r1
	bls	.L080FF8E0
	/* 350: gRaceView.depth -= 4; */
	subs	r0, #4
	str	r0, [r2, #0x1c]
	b	.L080FF8F8
.L080FF8C4:	.4byte	gViewWasNone
.L080FF8C8:	.4byte	gViewMode
.L080FF8CC:	.4byte	0x000004F1
.L080FF8D0:	.4byte	gPlayerIndex
.L080FF8D4:	.4byte	Render_ArcTangent
.L080FF8D8:	.4byte	Render_EmitWall
.L080FF8DC:	.4byte	gRaceView
.L080FF8E0:
	/* 352: gRaceView.depth = fov; */
	str	r1, [r2, #0x1c]
	/* 353: the block's end */
	b	.L080FF8F8
.L080FF8E4:
	/* 354: else if (gRaceView.depth < DEPTH_REST) */
	ldr	r1, .L080FF8F0		/* =gRaceView */
	ldr	r0, [r1, #0x1c]
	cmp	r0, #0x95
	bhi	.L080FF8F4
	/* 355: gRaceView.depth += 4; */
	adds	r0, #4
	b	.L080FF8F6
.L080FF8F0:	.4byte	gRaceView
.L080FF8F4:
	/* 357: gRaceView.depth = DEPTH_REST; */
	movs	r0, #0x96
.L080FF8F6:
	str	r0, [r1, #0x1c]
.L080FF8F8:
	/* 359: if (gViewMode != 3) */
	ldr	r0, .L080FF9B0		/* =gViewMode */
	ldr	r0, [r0]
	cmp	r0, #3
	beq	.L080FF93E

	/* matching: the gap to the player is a pair of its own; dx and dz here give 69
	 * instructions apart and 2,680 bytes, against 68 and the cartridge's 2,684 */
	/* 364: s32 gapX = (player->x >> 8) - (gCameraX >> 8); */
	ldr	r6, [sp, #0x90]		/* player */
	ldr	r4, [r6, #0xc]
	asrs	r2, r4, #8
	ldr	r6, .L080FF9B4		/* =gCameraX */
	ldr	r0, [r6]
	asrs	r0, r0, #8
	subs	r2, r2, r0
	/* 365: s32 gapZ = (player->z >> 8) - (gCameraZ >> 8); */
	ldr	r0, [sp, #0x90]		/* player */
	ldr	r3, [r0, #0x14]
	asrs	r1, r3, #8
	ldr	r5, .L080FF9B8		/* =gCameraZ */
	ldr	r0, [r5]
	asrs	r0, r0, #8
	subs	r1, r1, r0
	/* 367: if (gapX * gapX + gapZ * gapZ > 0x100000) */
	adds	r0, r2, #0
	muls	r0, r2, r0
	adds	r2, r1, #0
	muls	r2, r1, r2
	adds	r1, r2, #0
	adds	r0, r0, r1
	movs	r1, #0x80
	lsls	r1, r1, #0xd
	cmp	r0, r1
	ble	.L080FF93E
	/* 369: gCameraX = player->x; */
	str	r4, [r6]
	/* 370: gCameraZ = player->z; */
	str	r3, [r5]
	/* 371: gCameraSector = player->sector; */
	ldr	r0, .L080FF9BC		/* =gCameraSector */
	ldr	r1, [sp, #0x90]		/* player */
	adds	r1, #0x78
	ldrh	r1, [r1]
	strh	r1, [r0]
.L080FF93E:
	/* 375: camX = gCameraX >> 8; */
	ldr	r0, .L080FF9B4		/* =gCameraX */
	ldr	r1, .L080FF9B8		/* =gCameraZ */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0x94]		/* camX */
	/* 376: camZ = gCameraZ >> 8; */
	ldr	r0, [r1]
	asrs	r0, r0, #8
	str	r0, [sp, #0x98]		/* camZ */
	/* 377: px = player->x >> 8; */
	ldr	r3, [sp, #0x90]		/* player */
	ldr	r0, [r3, #0xc]
	asrs	r3, r0, #8
	/* 378: camY = player->y >> 8; */
	ldr	r4, [sp, #0x90]		/* player */
	ldr	r0, [r4, #0x10]
	asrs	r0, r0, #8
	str	r0, [sp, #0xa0]		/* camY */
	/* 379: pz = player->z >> 8; */
	ldr	r0, [r4, #0x14]
	asrs	r2, r0, #8
	ldr	r6, .L080FF9C0		/* =gCameraHeight */
	/* 380: if (garage != 0) */
	ldr	r5, [sp, #0x88]		/* garage */
	cmp	r5, #0
	bne	.L080FF96A
	b	.L080FFB14
.L080FF96A:
	/* 382: if (gViewMode != 4) */
	ldr	r0, .L080FF9B0		/* =gViewMode */
	ldr	r0, [r0]
	cmp	r0, #4
	bne	.L080FF974
	b	.L080FFB08
.L080FF974:
	/* 384: gHorizonLine = 0; */
	ldr	r1, .L080FF9C4		/* =gHorizonLine */
	movs	r0, #0
	str	r0, [r1]
	/* 385: gGarageTurnSpeed++; */
	ldr	r1, .L080FF9C8		/* =gGarageTurnSpeed */
	ldr	r0, [r1]
	adds	r2, r0, #1
	str	r2, [r1]
	/* 386: if (gContext->levelsShown) */
	ldr	r0, .L080FF9CC		/* =gContext */
	ldr	r3, [r0]
	ldr	r4, .L080FF9D0		/* =0x479 */
	adds	r0, r3, r4
	ldrb	r0, [r0]
	adds	r4, r1, #0
	cmp	r0, #0
	beq	.L080FF9DC
	/* 388: if (gGarageTurnSpeed > 0x200) */
	movs	r0, #0x80
	lsls	r0, r0, #2
	ldr	r5, .L080FF9D4		/* =gViewHeading */
	cmp	r2, r0
	bls	.L080FF9E8
	/* 389: gViewHeading.angle += (u32)(gContext->garageRowTurn - gViewHeading.angle) >> 3; */
	ldr	r1, .L080FF9D8		/* =0x47c */
	adds	r0, r3, r1
	ldr	r0, [r0]
	ldr	r1, [r5, #4]
	subs	r0, r0, r1
	lsrs	r0, r0, #3
	adds	r1, r1, r0
	str	r1, [r5, #4]
	/* 390: the block's end */
	b	.L080FF9E8
	.2byte	0x0000			/* padding */
.L080FF9B0:	.4byte	gViewMode
.L080FF9B4:	.4byte	gCameraX
.L080FF9B8:	.4byte	gCameraZ
.L080FF9BC:	.4byte	gCameraSector
.L080FF9C0:	.4byte	gCameraHeight
.L080FF9C4:	.4byte	gHorizonLine
.L080FF9C8:	.4byte	gGarageTurnSpeed
.L080FF9CC:	.4byte	gContext
.L080FF9D0:	.4byte	0x00000479
.L080FF9D4:	.4byte	gViewHeading
.L080FF9D8:	.4byte	0x0000047C
.L080FF9DC:
	/* 391: else if (gGarageTurnSpeed > 0x80) */
	ldr	r5, .L080FFAD8		/* =gViewHeading */
	cmp	r2, #0x80
	bls	.L080FF9E8
	/* 392: gViewHeading.angle -= 0x80; */
	ldr	r0, [r5, #4]
	subs	r0, #0x80
	str	r0, [r5, #4]
.L080FF9E8:
	/* 393: if (gKeysHeld & KEY_L) */
	ldr	r1, .L080FFADC		/* =gKeysHeld */
	ldrh	r2, [r1]
	movs	r0, #0x80
	lsls	r0, r0, #2
	ands	r0, r2
	adds	r7, r1, #0
	cmp	r0, #0
	beq	.L080FFA68
	/* 395: if (gKeysHeld & KEY_LEFT) */
	movs	r0, #0x20
	ands	r0, r2
	cmp	r0, #0
	beq	.L080FFA0C
	/* 397: gViewHeading.angle -= 0x100; */
	ldr	r0, [r5, #4]
	ldr	r2, .L080FFAE0		/* =0xffffff00 */
	adds	r0, r0, r2
	str	r0, [r5, #4]
	/* 398: gGarageTurnSpeed = 0; */
	movs	r0, #0
	str	r0, [r4]
.L080FFA0C:
	/* 400: if (gKeysHeld & KEY_RIGHT) */
	ldrh	r1, [r7]
	movs	r0, #0x10
	ands	r0, r1
	adds	r2, r1, #0
	cmp	r0, #0
	beq	.L080FFA26
	/* 402: gViewHeading.angle += 0x100; */
	ldr	r0, [r5, #4]
	movs	r3, #0x80
	lsls	r3, r3, #1
	adds	r0, r0, r3
	str	r0, [r5, #4]
	/* 403: gGarageTurnSpeed = 0; */
	movs	r0, #0
	str	r0, [r4]
.L080FFA26:
	/* 405: if (gKeysHeld & KEY_UP) */
	movs	r0, #0x40
	ands	r0, r2
	ldr	r3, .L080FFAE4		/* =gViewTilt */
	cmp	r0, #0
	beq	.L080FFA3E
	/* 407: gViewTilt += 0x1000; */
	ldr	r0, [r3]
	movs	r5, #0x80
	lsls	r5, r5, #5
	adds	r0, r0, r5
	str	r0, [r3]
	/* 408: gGarageTurnSpeed = 0; */
	movs	r0, #0
	str	r0, [r4]
.L080FFA3E:
	/* 410: if (gKeysHeld & KEY_DOWN) */
	movs	r0, #0x80
	ands	r0, r1
	cmp	r0, #0
	beq	.L080FFA52
	/* 412: gViewTilt -= 0x1000; */
	ldr	r0, [r3]
	ldr	r1, .L080FFAE8		/* =0xfffff000 */
	adds	r0, r0, r1
	str	r0, [r3]
	/* 413: gGarageTurnSpeed = 0; */
	movs	r0, #0
	str	r0, [r4]
.L080FFA52:
	/* 415: if (gViewTilt > -0xA000) */
	adds	r2, r3, #0
	ldr	r0, [r2]
	ldr	r1, .L080FFAEC		/* =0xffff6000 */
	cmp	r0, r1
	ble	.L080FFA5E
	/* 416: gViewTilt = -0xA000; */
	str	r1, [r2]
.L080FFA5E:
	/* 417: if (gViewTilt < -0x18000) */
	ldr	r0, [r3]
	ldr	r1, .L080FFAF0		/* =0xfffe8000 */
	cmp	r0, r1
	bge	.L080FFA68
	/* 418: gViewTilt = -0x18000; */
	str	r1, [r3]
.L080FFA68:
	/* 420: gViewHeading.angle &= 0x3FFF; */
	ldr	r2, .L080FFAD8		/* =gViewHeading */
	ldr	r0, [r2, #4]
	ldr	r1, .L080FFAF4		/* =0x3fff */
	ands	r0, r1
	str	r0, [r2, #4]
	/* 421: if (gKeysHeld & KEY_R) */
	ldrh	r1, [r7]
	movs	r0, #0x80
	lsls	r0, r0, #1
	ands	r0, r1
	cmp	r0, #0
	beq	.L080FFB6C
	/* 423: if (gKeysHeld & KEY_UP) */
	movs	r0, #0x40
	ands	r0, r1
	cmp	r0, #0
	beq	.L080FFA92
	/* 425: gCameraHeight -= 0x800; */
	ldr	r0, [r6]
	ldr	r2, .L080FFAF8		/* =0xfffff800 */
	adds	r0, r0, r2
	str	r0, [r6]
	/* 426: gGarageTurnSpeed = 0; */
	movs	r0, #0
	str	r0, [r4]
.L080FFA92:
	/* 428: if (gKeysHeld & KEY_DOWN) */
	ldrh	r1, [r7]
	movs	r0, #0x80
	ands	r0, r1
	cmp	r0, #0
	beq	.L080FFAAA
	/* 430: gCameraHeight += 0x800; */
	ldr	r0, [r6]
	movs	r3, #0x80
	lsls	r3, r3, #4
	adds	r0, r0, r3
	str	r0, [r6]
	/* 431: gGarageTurnSpeed = 0; */
	movs	r0, #0
	str	r0, [r4]
.L080FFAAA:
	/* 433: if (gCameraHeight < -0x6000) */
	adds	r1, r6, #0
	ldr	r0, [r1]
	ldr	r2, .L080FFAFC		/* =0xffffa000 */
	cmp	r0, r2
	bge	.L080FFAB6
	/* 434: gCameraHeight = -0x6000; */
	str	r2, [r1]
.L080FFAB6:
	/* 435: if (gCameraHeight > 0x3000) */
	ldr	r0, [r1]
	movs	r2, #0xc0
	lsls	r2, r2, #6
	cmp	r0, r2
	ble	.L080FFAC2
	/* 436: gCameraHeight = 0x3000; */
	str	r2, [r1]
.L080FFAC2:
	/* 437: gHorizonShift = (gCameraHeight - 0x1800) * 2 / 3; */
	ldr	r4, .L080FFB00		/* =gHorizonShift */
	ldr	r0, [r6]
	ldr	r5, .L080FFB04		/* =0xffffe800 */
	adds	r0, r0, r5
	lsls	r0, r0, #1
	movs	r1, #3
	bl	__divsi3
	str	r0, [r4]
	/* 439: the block's end */
	b	.L080FFB6C
	.2byte	0x0000			/* padding */
.L080FFAD8:	.4byte	gViewHeading
.L080FFADC:	.4byte	gKeysHeld
.L080FFAE0:	.4byte	0xFFFFFF00
.L080FFAE4:	.4byte	gViewTilt
.L080FFAE8:	.4byte	0xFFFFF000
.L080FFAEC:	.4byte	0xFFFF6000
.L080FFAF0:	.4byte	0xFFFE8000
.L080FFAF4:	.4byte	0x00003FFF
.L080FFAF8:	.4byte	0xFFFFF800
.L080FFAFC:	.4byte	0xFFFFA000
.L080FFB00:	.4byte	gHorizonShift
.L080FFB04:	.4byte	0xFFFFE800
.L080FFB08:
	/* 441: gHorizonLine = 0; */
	ldr	r1, .L080FFB10		/* =gHorizonLine */
	movs	r0, #0
	str	r0, [r1]
	/* 442: the block's end */
	b	.L080FFB6C
.L080FFB10:	.4byte	gHorizonLine
.L080FFB14:
	/* 445: if (gViewMode == 0) */
	ldr	r0, .L080FFB28		/* =gViewMode */
	ldr	r0, [r0]
	cmp	r0, #0
	bne	.L080FFB30
	/* 446: gViewHeading.angle = player->heading >> 8; */
	ldr	r1, .L080FFB2C		/* =gViewHeading */
	ldr	r6, [sp, #0x90]		/* player */
	ldr	r0, [r6, #0x2c]
	asrs	r0, r0, #8
	b	.L080FFB6A
	.2byte	0x0000			/* padding */
.L080FFB28:	.4byte	gViewMode
.L080FFB2C:	.4byte	gViewHeading
.L080FFB30:
	/* 447: else switch (gViewMode) */
	cmp	r0, #1
	beq	.L080FFB54
	cmp	r0, #4
	bne	.L080FFB54
	/* 450: gViewHeading.angle = Iwram_Call2(ROUTINE(Render_ArcTangent), px - camX, pz -
	 * camZ); */
	ldr	r0, .L080FFB4C		/* =Render_ArcTangent */
	ldr	r1, .L080FFB50		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	ldr	r6, [sp, #0x94]		/* camX */
	subs	r1, r3, r6
	ldr	r3, [sp, #0x98]		/* camZ */
	subs	r2, r2, r3
	/* 451: break; */
	b	.L080FFB64
	.2byte	0x0000			/* padding */
.L080FFB4C:	.4byte	Render_ArcTangent
.L080FFB50:	.4byte	Render_EmitWall
.L080FFB54:
	/* 454: gViewHeading.angle = Iwram_Call2(ROUTINE(Render_ArcTangent), px - camX, pz -
	 * camZ); */
	ldr	r0, .L080FFBAC		/* =Render_ArcTangent */
	ldr	r1, .L080FFBB0		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	ldr	r4, [sp, #0x94]		/* camX */
	subs	r1, r3, r4
	ldr	r5, [sp, #0x98]		/* camZ */
	subs	r2, r2, r5
.L080FFB64:
	bl	Iwram_Call2
	ldr	r1, .L080FFBB4		/* =gViewHeading */
.L080FFB6A:
	str	r0, [r1, #4]
.L080FFB6C:
	/* 459: if (lookBack) */
	ldr	r6, [sp, #0xa4]		/* lookBack */
	cmp	r6, #0
	beq	.L080FFBC8
	/* 461: gViewHeading.angle += 0x2000; */
	ldr	r1, .L080FFBB4		/* =gViewHeading */
	ldr	r0, [r1, #4]
	movs	r2, #0x80
	lsls	r2, r2, #6
	adds	r0, r0, r2
	str	r0, [r1, #4]
	add	r3, sp, #0x4c
	/* 462: offset.x = -sViewOffsetsX[gViewMode] << 8; */
	ldr	r1, .L080FFBB8		/* =sViewOffsetsX */
	ldr	r0, .L080FFBBC		/* =gViewMode */
	ldr	r2, [r0]
	lsls	r2, r2, #2
	adds	r1, r2, r1
	ldr	r0, [r1]
	rsbs	r0, r0, #0
	lsls	r0, r0, #8
	str	r0, [sp, #0x4c]		/* offset */
	ldr	r0, .L080FFBC0		/* =sViewOffsetsZ */
	adds	r2, r2, r0
	ldr	r1, [r2]
	lsls	r1, r1, #8
	/* 463: offset.z = ((0x80 - gRaceView.depth) << 9) - (sViewOffsetsZ[gViewMode] << 8); */
	ldr	r0, .L080FFBC4		/* =gRaceView */
	ldr	r2, [r0, #0x1c]
	movs	r0, #0x80
	subs	r0, r0, r2
	lsls	r0, r0, #9
	subs	r0, r0, r1
	str	r0, [r3, #8]
	/* 464: the block's end */
	b	.L080FFBF0
	.2byte	0x0000			/* padding */
.L080FFBAC:	.4byte	Render_ArcTangent
.L080FFBB0:	.4byte	Render_EmitWall
.L080FFBB4:	.4byte	gViewHeading
.L080FFBB8:	.4byte	sViewOffsetsX
.L080FFBBC:	.4byte	gViewMode
.L080FFBC0:	.4byte	sViewOffsetsZ
.L080FFBC4:	.4byte	gRaceView
.L080FFBC8:
	add	r3, sp, #0x4c
	/* 467: offset.x = sViewOffsetsX[gViewMode] << 8; */
	ldr	r2, .L080FFC7C		/* =sViewOffsetsX */
	ldr	r0, .L080FFC80		/* =gViewMode */
	ldr	r1, [r0]
	lsls	r1, r1, #2
	adds	r2, r1, r2
	ldr	r0, [r2]
	lsls	r0, r0, #8
	str	r0, [sp, #0x4c]		/* offset */
	/* 468: offset.z = (sViewOffsetsZ[gViewMode] << 8) + ((0x80 - gRaceView.depth) << 9); */
	ldr	r0, .L080FFC84		/* =sViewOffsetsZ */
	adds	r1, r1, r0
	ldr	r1, [r1]
	lsls	r1, r1, #8
	ldr	r0, .L080FFC88		/* =gRaceView */
	ldr	r2, [r0, #0x1c]
	movs	r0, #0x80
	subs	r0, r0, r2
	lsls	r0, r0, #9
	adds	r1, r1, r0
	str	r1, [r3, #8]
.L080FFBF0:
	adds	r6, r3, #0
	/* 470: gViewOffsetY = sViewOffsetsY[gViewMode]; */
	ldr	r2, .L080FFC8C		/* =gViewOffsetY */
	ldr	r1, .L080FFC90		/* =sViewOffsetsY */
	ldr	r5, .L080FFC80		/* =gViewMode */
	ldr	r0, [r5]
	lsls	r0, r0, #2
	adds	r0, r0, r1
	ldr	r0, [r0]
	str	r0, [r2]
	/* 471: Matrix_TurnY(view, gViewHeading.angle); */
	ldr	r7, .L080FFC94		/* =gViewHeading */
	ldr	r1, [r7, #4]
	ldr	r0, [sp, #0x84]		/* view */
	bl	Matrix_TurnY
	add	r4, sp, #0x58
	/* 472: Math_TransformVector(view, &offset, &at); */
	ldr	r0, [sp, #0x84]		/* view */
	adds	r1, r6, #0
	adds	r2, r4, #0
	bl	Math_TransformVector
	/* 473: camX += at.x >> 8; */
	ldr	r2, [sp, #0x58]		/* at */
	asrs	r0, r2, #8
	ldr	r3, [sp, #0x94]		/* camX */
	adds	r3, r3, r0
	str	r3, [sp, #0x94]		/* camX */
	/* 474: camZ += at.z >> 8; */
	ldr	r3, [r4, #8]
	asrs	r0, r3, #8
	ldr	r4, [sp, #0x98]		/* camZ */
	adds	r4, r4, r0
	str	r4, [sp, #0x98]		/* camZ */
	/* 476: if (garage != 0) */
	ldr	r6, [sp, #0x88]		/* garage */
	cmp	r6, #0
	beq	.L080FFCA4
	/* 478: gCameraX = player->x + (Math_Sin(gViewHeading.angle) * gViewTilt >> 14); */
	ldr	r6, .L080FFC98		/* =gCameraX */
	ldr	r0, [r7, #4]
	bl	Math_Sin
	ldr	r4, .L080FFC9C		/* =gViewTilt */
	ldr	r1, [r4]
	muls	r1, r0, r1
	asrs	r1, r1, #0xe
	ldr	r2, [sp, #0x90]		/* player */
	ldr	r0, [r2, #0xc]
	adds	r0, r0, r1
	str	r0, [r6]
	/* 479: gCameraZ = player->z + (Math_Cos(gViewHeading.angle) * gViewTilt >> 14) + 0x2000; */
	ldr	r5, .L080FFCA0		/* =gCameraZ */
	ldr	r0, [r7, #4]
	bl	Math_Cos
	ldr	r1, [r4]
	muls	r0, r1, r0
	asrs	r0, r0, #0xe
	ldr	r3, [sp, #0x90]		/* player */
	ldr	r1, [r3, #0x14]
	adds	r1, r1, r0
	movs	r4, #0x80
	lsls	r4, r4, #6
	adds	r1, r1, r4
	str	r1, [r5]
	/* 480: camX = gCameraX >> 8; */
	ldr	r0, [r6]
	asrs	r0, r0, #8
	str	r0, [sp, #0x94]		/* camX */
	/* 481: camZ = gCameraZ >> 8; */
	asrs	r1, r1, #8
	str	r1, [sp, #0x98]		/* camZ */
	/* 482: the block's end */
	mov	r5, r8
	adds	r5, #0xea
	str	r5, [sp, #0xac]
	subs	r5, #0x2a
	b	.L080FFCD0
	.2byte	0x0000			/* padding */
.L080FFC7C:	.4byte	sViewOffsetsX
.L080FFC80:	.4byte	gViewMode
.L080FFC84:	.4byte	sViewOffsetsZ
.L080FFC88:	.4byte	gRaceView
.L080FFC8C:	.4byte	gViewOffsetY
.L080FFC90:	.4byte	sViewOffsetsY
.L080FFC94:	.4byte	gViewHeading
.L080FFC98:	.4byte	gCameraX
.L080FFC9C:	.4byte	gViewTilt
.L080FFCA0:	.4byte	gCameraZ
.L080FFCA4:
	/* 483: else if (gViewMode == 0) */
	ldr	r0, [r5]
	cmp	r0, #0
	bne	.L080FFCE4
	/* 485: gCameraX = player->x + at.x; */
	ldr	r1, .L080FFCD8		/* =gCameraX */
	ldr	r6, [sp, #0x90]		/* player */
	ldr	r0, [r6, #0xc]
	adds	r0, r0, r2
	str	r0, [r1]
	/* 486: gCameraZ = player->z + at.z; */
	ldr	r1, .L080FFCDC		/* =gCameraZ */
	ldr	r0, [r6, #0x14]
	adds	r0, r0, r3
	str	r0, [r1]
	/* 487: gCameraSector = player->sector; */
	ldr	r1, .L080FFCE0		/* =gCameraSector */
	adds	r0, r6, #0
	adds	r0, #0x78
	ldrh	r0, [r0]
	strh	r0, [r1]
	/* 488: the block's end */
	mov	r0, r8
	adds	r0, #0xea
	str	r0, [sp, #0xac]
	mov	r5, r8
	adds	r5, #0xc0
.L080FFCD0:
	mov	r7, r8
	adds	r7, #0xc8
	b	.L080FFDD0
	.2byte	0x0000			/* padding */
.L080FFCD8:	.4byte	gCameraX
.L080FFCDC:	.4byte	gCameraZ
.L080FFCE0:	.4byte	gCameraSector
.L080FFCE4:
	/* 489: else if (gViewMode != 3) */
	mov	r1, r8
	adds	r1, #0xea
	str	r1, [sp, #0xac]
	mov	r5, r8
	adds	r5, #0xc0
	mov	r7, r8
	adds	r7, #0xc8
	cmp	r0, #3
	beq	.L080FFDD0
	/* 491: s32 toX = player->x + at.x; */
	ldr	r4, [sp, #0x90]		/* player */
	ldr	r0, [r4, #0xc]
	adds	r2, r0, r2
	/* 492: s32 toZ = player->z + at.z; */
	ldr	r0, [r4, #0x14]
	adds	r4, r0, r3
	/* 494: if (gRacePhase != 6) */
	ldr	r0, .L080FFE94		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #6
	beq	.L080FFDD0
	/* 496: dx = (toX - gCameraX) * 210 >> 8; */
	ldr	r5, .L080FFE98		/* =gCameraX */
	mov	r9, r5
	ldr	r6, .L080FFE9C		/* =gCameraZ */
	mov	r10, r6
	ldr	r1, [r5]
	subs	r0, r2, r1
	movs	r3, #0xd2
	muls	r0, r3, r0
	asrs	r7, r0, #8
	/* 497: dz = (toZ - gCameraZ) * 210 >> 8; */
	ldr	r2, [r6]
	subs	r0, r4, r2
	muls	r0, r3, r0
	asrs	r6, r0, #8
	/* 498: move[0] = dx; */
	str	r7, [sp, #0x7c]		/* move */
	/* 499: move[1] = dz; */
	add	r5, sp, #0x7c
	str	r6, [r5, #4]
	/* 500: if (Sector_BounceOffWalls(world, (gCameraX + move[0]) >> 8, (gCameraZ + dz) >> 8,
	 * gCameraHeight >> 8, move)) */
	ldr	r0, [sp, #0x7c]		/* move */
	adds	r1, r1, r0
	asrs	r1, r1, #8
	adds	r2, r2, r6
	asrs	r2, r2, #8
	ldr	r0, .L080FFEA0		/* =gCameraHeight */
	ldr	r3, [r0]
	asrs	r3, r3, #8
	str	r5, [sp]
	mov	r0, r8
	bl	Sector_BounceOffWalls
	cmp	r0, #0
	beq	.L080FFD7A

	/* matching: the push's two differences come first, as the cartridge works them out
	 * (move[0] - dx spilled at 0x080FFD4C, move[1] - dz in r3 at 0x080FFD50) before the
	 * player's */
	/* 506: s32 pushX = move[0] - dx; */
	ldr	r0, [sp, #0x7c]		/* move */
	mov	r12, r0
	mov	r1, r12
	subs	r1, r1, r7
	str	r1, [sp, #0xa8]
	/* 507: s32 pushZ = move[1] - dz; */
	ldr	r5, [r5, #4]
	subs	r3, r5, r6
	/* 509: if (pushX * ((player->x - gCameraX) >> 8) + pushZ * ((player->z - gCameraZ) >> 8)
	 * > 0) */
	ldr	r4, [sp, #0x90]		/* player */
	ldr	r2, [r4, #0xc]
	mov	r1, r9
	ldr	r0, [r1]
	subs	r2, r2, r0
	asrs	r2, r2, #8
	ldr	r1, [r4, #0x14]
	mov	r4, r10
	ldr	r0, [r4]
	subs	r1, r1, r0
	asrs	r1, r1, #8
	ldr	r4, [sp, #0xa8]
	adds	r0, r4, #0
	muls	r0, r2, r0
	muls	r1, r3, r1
	adds	r0, r0, r1
	cmp	r0, #0
	ble	.L080FFD7A
	/* 512: dx = move[0]; */
	mov	r7, r12
	/* 513: dz = move[1]; */
	adds	r6, r5, #0
.L080FFD7A:
	/* 516: gCameraMoveX = dx; */
	ldr	r0, .L080FFEA4		/* =gCameraMoveX */
	str	r7, [r0]
	/* 517: gCameraMoveZ = dz; */
	ldr	r0, .L080FFEA8		/* =gCameraMoveZ */
	str	r6, [r0]
	/* 518: gCameraX += dx; */
	ldr	r0, .L080FFE98		/* =gCameraX */
	ldr	r1, [r0]
	adds	r1, r1, r7
	str	r1, [r0]
	/* 519: gCameraZ += dz; */
	ldr	r2, .L080FFE9C		/* =gCameraZ */
	ldr	r0, [r2]
	adds	r0, r0, r6
	str	r0, [r2]
	/* 520: world->lastSector = gCameraSector; */
	ldr	r5, .L080FFEAC		/* =gCameraSector */
	mov	r9, r5
	ldrh	r2, [r5]
	mov	r6, r8
	adds	r6, #0xea
	strh	r2, [r6]
	/* 521: world->searchX = gCameraX >> 8; */
	mov	r5, r8
	adds	r5, #0xc0
	asrs	r1, r1, #8
	str	r1, [r5]
	/* 522: world->searchZ = gCameraZ >> 8; */
	mov	r4, r8
	adds	r4, #0xc8
	asrs	r0, r0, #8
	str	r0, [r4]
	/* 523: if (Render_CallIwram(ROUTINE(Render_FindSector), world) == NO_SECTOR) */
	ldr	r0, .L080FFEB0		/* =Render_FindSector */
	ldr	r1, .L080FFEB4		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	mov	r1, r8
	bl	Render_CallIwram
	ldr	r1, .L080FFEB8		/* =0xffff */
	str	r6, [sp, #0xac]
	adds	r7, r4, #0
	cmp	r0, r1
	bne	.L080FFDD0
	/* 524: gCameraSector = player->sector; */
	ldr	r0, [sp, #0x90]		/* player */
	adds	r0, #0x78
	ldrh	r0, [r0]
	mov	r6, r9
	strh	r0, [r6]
.L080FFDD0:
	/* 528: ahead = sCameraSearchAhead; */
	add	r1, sp, #0x64
	adds	r2, r1, #0
	ldr	r0, .L080FFEBC		/* =sCameraSearchAhead */
	ldm	r0!, {r3, r4, r6}
	stm	r2!, {r3, r4, r6}
	/* 529: Matrix_RotateVector(view, &ahead, &forward); */
	add	r4, sp, #0x70
	ldr	r0, [sp, #0x84]		/* view */
	adds	r2, r4, #0
	bl	Matrix_RotateVector
	/* 530: world->lastSector = gCameraSector; */
	ldr	r0, .L080FFEAC		/* =gCameraSector */
	mov	r10, r0
	ldrh	r0, [r0]
	ldr	r1, [sp, #0xac]
	strh	r0, [r1]
	/* 531: world->searchX = (gCameraX >> 8) + forward.x; */
	ldr	r0, .L080FFE98		/* =gCameraX */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	ldr	r1, [sp, #0x70]		/* forward */
	adds	r0, r0, r1
	str	r0, [r5]
	/* 532: world->searchZ = (gCameraZ >> 8) + forward.z; */
	ldr	r0, .L080FFE9C		/* =gCameraZ */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	ldr	r1, [r4, #8]
	adds	r0, r0, r1
	str	r0, [r7]
	/* 533: sector = Render_CallIwram(ROUTINE(Render_FindSector), world); */
	ldr	r0, .L080FFEB0		/* =Render_FindSector */
	ldr	r1, .L080FFEB4		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	mov	r1, r8
	bl	Render_CallIwram
	/* 534: if (sector == NO_SECTOR) */
	mov	r9, r0
	ldr	r6, .L080FFEB8		/* =0xffff */
	cmp	r9, r6
	bne	.L080FFE3A
	/* 536: sector = World_FindNestedSector(world, gCameraSector, world->searchX, 0,
	 * world->searchZ); */
	mov	r2, r10
	ldrh	r1, [r2]
	ldr	r2, [r5]
	ldr	r0, [r7]
	str	r0, [sp]
	mov	r0, r8
	movs	r3, #0
	bl	World_FindNestedSector
	mov	r9, r0
	/* 537: if (sector == NO_SECTOR) */
	cmp	r9, r6
	bne	.L080FFE3A
	/* 538: sector = gCameraSector; */
	mov	r3, r10
	ldrh	r3, [r3]
	mov	r9, r3
.L080FFE3A:
	/* 540: world->searchX = (gCameraX >> 8) - forward.x; */
	ldr	r0, .L080FFE98		/* =gCameraX */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	ldr	r1, [sp, #0x70]		/* forward */
	subs	r0, r0, r1
	str	r0, [r5]
	/* 541: world->searchZ = (gCameraZ >> 8) - forward.z; */
	ldr	r0, .L080FFE9C		/* =gCameraZ */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	ldr	r1, [r4, #8]
	subs	r0, r0, r1
	str	r0, [r7]
	/* 542: behind = Render_CallIwram(ROUTINE(Render_FindSector), world); */
	ldr	r0, .L080FFEB0		/* =Render_FindSector */
	ldr	r1, .L080FFEB4		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	mov	r1, r8
	bl	Render_CallIwram
	str	r0, [sp, #0x9c]		/* behind */
	/* 543: if (gViewMode != 0) */
	ldr	r4, .L080FFEC0		/* =gViewMode */
	ldr	r0, [r4]
	cmp	r0, #0
	beq	.L080FFECC
	/* 545: s32 ground = Ground_GetHeight(world, gCameraSector, camX, camZ); */
	ldr	r0, .L080FFEAC		/* =gCameraSector */
	ldrh	r1, [r0]
	mov	r0, r8
	ldr	r2, [sp, #0x94]		/* camX */
	ldr	r3, [sp, #0x98]		/* camZ */
	bl	Ground_GetHeight
	adds	r2, r0, #0
	/* 546: s32 height = gCameraHeight; */
	ldr	r3, .L080FFEA0		/* =gCameraHeight */
	ldr	r1, [r3]
	/* 548: if (garage == 0) */
	ldr	r5, [sp, #0x88]		/* garage */
	cmp	r5, #0
	bne	.L080FFECC
	/* 550: if (gViewMode == 4) */
	ldr	r0, [r4]
	cmp	r0, #4
	bne	.L080FFEC4
	/* 552: s32 rise = ground - height; */
	subs	r0, r2, r1

	/* matching: the cartridge computes the two operands of this limit and nothing else; its
	 * result is never used. */
	/* 556: if (rise > 0x600) */
	movs	r1, #0xc0
	lsls	r1, r1, #3
	/* 558: the block's end */
	b	.L080FFECC
	.2byte	0x0000			/* padding */
.L080FFE94:	.4byte	gRacePhase
.L080FFE98:	.4byte	gCameraX
.L080FFE9C:	.4byte	gCameraZ
.L080FFEA0:	.4byte	gCameraHeight
.L080FFEA4:	.4byte	gCameraMoveX
.L080FFEA8:	.4byte	gCameraMoveZ
.L080FFEAC:	.4byte	gCameraSector
.L080FFEB0:	.4byte	Render_FindSector
.L080FFEB4:	.4byte	Render_EmitWall
.L080FFEB8:	.4byte	0x0000FFFF
.L080FFEBC:	.4byte	sCameraSearchAhead
.L080FFEC0:	.4byte	gViewMode
.L080FFEC4:
	/* 560: gCameraHeight = height + ((ground - height) >> 1); */
	subs	r0, r2, r1
	asrs	r0, r0, #1
	adds	r1, r1, r0
	str	r1, [r3]
.L080FFECC:
	/* 563: if (garage != 0) */
	ldr	r6, [sp, #0x88]		/* garage */
	cmp	r6, #0
	beq	.L080FFEE0
	/* 564: camY = gCameraHeight >> 8; */
	ldr	r0, .L080FFEDC		/* =gCameraHeight */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0xa0]		/* camY */
	b	.L080FFEF0
.L080FFEDC:	.4byte	gCameraHeight
.L080FFEE0:
	/* 567: camX = gCameraX >> 8; */
	ldr	r0, .L080FFF14		/* =gCameraX */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0x94]		/* camX */
	/* 568: camZ = gCameraZ >> 8; */
	ldr	r0, .L080FFF18		/* =gCameraZ */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0x98]		/* camZ */
.L080FFEF0:
	/* 570: if (garage == 0 && lookBack) */
	ldr	r0, [sp, #0x88]		/* garage */
	cmp	r0, #0
	bne	.L080FFF1C
	ldr	r1, [sp, #0xa4]		/* lookBack */
	cmp	r1, #0
	beq	.L080FFF1C
	/* 572: camX = gCameraX >> 8; */
	ldr	r0, .L080FFF14		/* =gCameraX */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0x94]		/* camX */
	ldr	r6, [sp, #0xa0]		/* camY */
	adds	r6, #0x10
	/* 573: camZ = gCameraZ >> 8; */
	ldr	r0, .L080FFF18		/* =gCameraZ */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	str	r0, [sp, #0x98]		/* camZ */
	b	.L080FFF20
	.2byte	0x0000			/* padding */
.L080FFF14:	.4byte	gCameraX
.L080FFF18:	.4byte	gCameraZ
.L080FFF1C:
	ldr	r6, [sp, #0xa0]		/* camY */
	adds	r6, #0x10
.L080FFF20:
	/* 576: gGarageAngle = -gViewHeading.angle & 0x3FFF; */
	ldr	r2, .L080FFF60		/* =gGarageAngle */
	ldr	r0, .L080FFF64		/* =gViewHeading */
	ldr	r1, [r0, #4]
	rsbs	r1, r1, #0
	ldr	r0, .L080FFF68		/* =0x3fff */
	ands	r1, r0
	str	r1, [r2]
	/* 577: Matrix_TurnY(view, gGarageAngle); */
	ldr	r0, [sp, #0x84]		/* view */
	bl	Matrix_TurnY
	/* 579: s32 shake = player->car->along >> 15; */
	ldr	r4, [sp, #0x90]		/* player */
	adds	r4, #0x8c
	ldr	r0, [r4]
	adds	r0, #0xb8
	ldr	r0, [r0]
	asrs	r5, r0, #0xf
	/* 582: if (Race_IsDrag()) */
	bl	Race_IsDrag
	mov	r10, r4
	cmp	r0, #0
	beq	.L080FFF70
	/* 583: jolt = ((s32)(Random_Next() - 0x3FFF) * shake * 3) >> 20; */
	bl	Random_Next
	ldr	r2, .L080FFF6C		/* =0xffffc001 */
	adds	r0, r0, r2
	adds	r1, r0, #0
	muls	r1, r5, r1
	lsls	r0, r1, #1
	adds	r0, r0, r1
	asrs	r0, r0, #0x14
	b	.L080FFF72
	.2byte	0x0000			/* padding */
.L080FFF60:	.4byte	gGarageAngle
.L080FFF64:	.4byte	gViewHeading
.L080FFF68:	.4byte	0x00003FFF
.L080FFF6C:	.4byte	0xFFFFC001
.L080FFF70:
	/* 585: jolt = 0; */
	movs	r0, #0
.L080FFF72:
	/* 586: gViewShake[0] = jolt; */
	ldr	r2, .L080FFFB4		/* =gViewShake */
	strh	r0, [r2]
	/* 587: gViewShake[1] = jolt; */
	strh	r0, [r2, #2]
	/* 589: view->x = -camX; */
	ldr	r3, [sp, #0x94]		/* camX */
	rsbs	r0, r3, #0
	ldr	r4, [sp, #0x84]		/* view */
	str	r0, [r4, #0x24]
	/* 590: view->y = -(camY + 16) - (gViewOffsetY >> 8); */
	rsbs	r1, r6, #0
	ldr	r0, .L080FFFB8		/* =gViewOffsetY */
	ldr	r0, [r0]
	asrs	r0, r0, #8
	subs	r1, r1, r0
	str	r1, [r4, #0x28]
	/* 591: view->z = -camZ; */
	ldr	r5, [sp, #0x98]		/* camZ */
	rsbs	r0, r5, #0
	str	r0, [r4, #0x2c]
	/* 592: if (gViewMode != 0) */
	ldr	r0, .L080FFFBC		/* =gViewMode */
	ldr	r1, [r0]
	mov	r12, r0
	ldr	r6, .L080FFFC0		/* =gHorizonLine */
	adds	r4, r2, #0
	cmp	r1, #0
	beq	.L080FFFA4
	/* 593: gHorizonLine = 0; */
	movs	r0, #0
	str	r0, [r6]
.L080FFFA4:
	/* 594: if (gHorizonLine < -0x40) */
	ldr	r0, [r6]
	movs	r1, #0x40
	rsbs	r1, r1, #0
	cmp	r0, r1
	bge	.L080FFFC4
	/* 595: gHorizonLine = -0x40; */
	str	r1, [r6]
	b	.L080FFFCC
	.2byte	0x0000			/* padding */
.L080FFFB4:	.4byte	gViewShake
.L080FFFB8:	.4byte	gViewOffsetY
.L080FFFBC:	.4byte	gViewMode
.L080FFFC0:	.4byte	gHorizonLine
.L080FFFC4:
	/* 596: else if (gHorizonLine > 0x40) */
	cmp	r0, #0x40
	ble	.L080FFFCC
	/* 597: gHorizonLine = 0x40; */
	movs	r0, #0x40
	str	r0, [r6]
.L080FFFCC:
	/* 598: world->view = view; */
	ldr	r0, [sp, #0x84]		/* view */
	mov	r1, r8
	str	r0, [r1, #0x54]
	/* 599: world->unusedF0 = 0; */
	mov	r0, r8
	adds	r0, #0xf0
	movs	r2, #0
	strh	r2, [r0]
	/* 600: gRaceWindow.top = 0; */
	ldr	r0, .L08100000		/* =gRaceWindow */
	str	r2, [r0, #4]
	/* 601: if (garage != 0) */
	adds	r3, r0, #0
	ldr	r5, [sp, #0x88]		/* garage */
	cmp	r5, #0
	beq	.L08100008
	/* 603: gRaceWindow.left = 0; */
	str	r2, [r3]
	/* 604: gRaceWindow.top = 24; */
	movs	r0, #0x18
	str	r0, [r3, #4]
	/* 605: gRaceWindow.right = gDrawPages.width - 1; */
	ldr	r1, .L08100004		/* =gDrawPages */
	movs	r2, #0
	ldrsh	r0, [r1, r2]
	subs	r0, #1
	str	r0, [r3, #8]
	/* 606: gRaceWindow.bottom = gDrawPages.height - 19; */
	movs	r5, #2
	ldrsh	r0, [r1, r5]
	subs	r0, #0x13
	/* 607: the block's end */
	b	.L0810001A
	.2byte	0x0000			/* padding */
.L08100000:	.4byte	gRaceWindow
.L08100004:	.4byte	gDrawPages
.L08100008:
	/* 610: gRaceWindow.left = garage; */
	ldr	r0, [sp, #0x88]		/* garage */
	str	r0, [r3]
	/* 611: gRaceWindow.right = gDrawPages.width; */
	ldr	r1, .L0810013C		/* =gDrawPages */
	movs	r2, #0
	ldrsh	r0, [r1, r2]
	str	r0, [r3, #8]
	/* 612: gRaceWindow.bottom = gDrawPages.height - 1; */
	movs	r5, #2
	ldrsh	r0, [r1, r5]
	subs	r0, #1
.L0810001A:
	str	r0, [r3, #0xc]
	adds	r7, r1, #0
	/* 614: box->left = gRaceWindow.left; */
	adds	r1, r3, #0
	ldr	r0, [r1]
	movs	r2, #0
	ldr	r5, [sp, #0x8c]		/* box */
	strh	r0, [r5, #2]
	/* 615: box->right = gRaceWindow.right; */
	ldr	r0, [r1, #8]
	strh	r0, [r5, #4]
	/* 616: box->top = gRaceWindow.top; */
	ldr	r0, [r1, #4]
	strh	r0, [r5, #6]
	/* 617: box->bottom = gRaceWindow.bottom; */
	ldr	r0, [r1, #0xc]
	strh	r0, [r5, #8]
	/* 618: box->flags = 0; */
	strh	r2, [r5, #0xa]
	/* 619: box->kind = 0; */
	strh	r2, [r5, #0xc]
	/* 620: box->parent = 0; */
	strh	r2, [r5, #0xe]

	/* matching: the shift's term first: the cartridge loads and shifts gHorizonShift
	 * (0x08100046) before it loads gHorizonLine (0x0810004A) */
	/* 623: gRaceView.centreY = ((gRaceWindow.bottom - gRaceWindow.top) >> 1) +
	 * ((gHorizonShift >> 8) + gHorizonLine); */
	ldr	r5, .L08100140		/* =gRaceView */
	ldr	r2, [r1, #0xc]
	ldr	r0, [r1, #4]
	subs	r2, r2, r0
	asrs	r2, r2, #1
	ldr	r0, .L08100144		/* =gHorizonShift */
	ldr	r1, [r0]
	asrs	r1, r1, #8
	ldr	r0, [r6]
	adds	r0, r0, r1
	adds	r2, r2, r0
	strh	r2, [r5, #0xa]
	/* 625: if (gViewMode == 0) */
	mov	r6, r12
	ldr	r0, [r6]
	cmp	r0, #0
	bne	.L08100060
	/* 626: gRaceView.centreY += 8; */
	adds	r0, r2, #0
	adds	r0, #8
	strh	r0, [r5, #0xa]
.L08100060:
	/* 627: gRaceView.centreX = (gDrawPages.width >> 1) + gViewShake[0]; */
	ldrh	r0, [r7]
	lsls	r0, r0, #0x10
	asrs	r0, r0, #0x11
	ldrh	r1, [r4]
	adds	r0, r0, r1
	strh	r0, [r5, #8]
	/* 628: gRaceView.centreY += gViewShake[1]; */
	ldrh	r0, [r4, #2]
	ldrh	r2, [r5, #0xa]
	adds	r0, r0, r2
	strh	r0, [r5, #0xa]
	/* 629: world->left = gRaceWindow.left; */
	ldr	r1, [r3]
	mov	r0, r8
	adds	r0, #0x58
	strh	r1, [r0]
	/* 630: world->right = gRaceWindow.right; */
	ldr	r0, [r3, #8]
	mov	r1, r8
	adds	r1, #0x5a
	strh	r0, [r1]
	/* 631: world->top = gRaceWindow.top; */
	ldr	r1, [r3, #4]
	mov	r0, r8
	adds	r0, #0x5c
	strh	r1, [r0]
	/* 632: world->bottom = gRaceWindow.bottom; */
	ldr	r0, [r3, #0xc]
	mov	r2, r8
	adds	r2, #0x5e
	strh	r0, [r2]
	/* 633: if (sector == NO_SECTOR) */
	ldr	r2, .L08100148		/* =0xffff */
	cmp	r9, r2
	bne	.L0810009E
	/* 634: sector = behind; */
	ldr	r3, [sp, #0x9c]		/* behind */
	mov	r9, r3
.L0810009E:
	/* 635: gCameraSector = sector; */
	ldr	r6, .L0810014C		/* =gCameraSector */
	mov	r4, r9
	strh	r4, [r6]
	/* 636: box->sector = sector; */
	ldr	r5, [sp, #0x8c]		/* box */
	strh	r4, [r5]
	/* 637: if (world->nodes[sector].shown != NO_SECTOR) */
	mov	r0, r8
	ldr	r1, [r0, #0x14]
	mov	r3, r9
	lsls	r0, r3, #1
	add	r0, r9
	lsls	r0, r0, #4
	adds	r0, r0, r1
	ldrh	r0, [r0, #0x22]
	cmp	r0, r2
	beq	.L081000BE
	/* 638: box->sector = world->nodes[sector].shown; */
	strh	r0, [r5]
.L081000BE:
	/* 639: Render_CallIwram(ROUTINE(Render_ListBoxes), world); */
	ldr	r0, .L08100150		/* =Render_ListBoxes */
	ldr	r1, .L08100154		/* =Render_EmitWall */
	subs	r0, r0, r1
	lsrs	r0, r0, #2
	mov	r1, r8
	bl	Render_CallIwram
	/* 641: gContext->lastAltEventSounds = gContext->altEventSounds; */
	ldr	r5, .L08100158		/* =gContext */
	ldr	r0, [r5]
	ldr	r4, .L0810015C		/* =0x751 */
	adds	r1, r0, r4
	ldrb	r1, [r1]
	ldr	r2, .L08100160		/* =0x752 */
	adds	r0, r0, r2
	strb	r1, [r0]
	/* 642: if (world->nodes[gCameraSector].covered) */
	ldrh	r1, [r6]
	mov	r3, r8
	ldr	r2, [r3, #0x14]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #4
	adds	r0, r0, r2
	ldrh	r0, [r0, #4]
	cmp	r0, #0
	beq	.L08100168
	/* 644: gContext->altEventSounds = 1; */
	ldr	r0, [r5]
	adds	r0, r0, r4
	movs	r1, #1
	strb	r1, [r0]
	/* 645: if (gContext->lastAltEventSounds == 0) */
	ldr	r0, [r5]
	adds	r4, #1
	adds	r0, r0, r4
	ldrb	r0, [r0]
	cmp	r0, #0
	bne	.L081001B2
	/* 647: if (player->car->nitrous) */
	mov	r6, r10
	ldr	r0, [r6]
	ldr	r1, .L08100164		/* =0x4f1 */
	adds	r0, r0, r1
	ldrb	r0, [r0]
	cmp	r0, #0
	beq	.L0810011A
	/* 648: Sound_PlayEvent(0x1D, 1); */
	movs	r0, #0x1d
	movs	r1, #1
	bl	Sound_PlayEvent
.L0810011A:
	/* 649: if (gContext->burningRubber[player->number]) */
	ldr	r0, [r5]
	ldr	r2, [sp, #0x90]		/* player */
	ldrh	r1, [r2]
	lsls	r1, r1, #2
	movs	r3, #0xeb
	lsls	r3, r3, #2
	adds	r0, r0, r3
	adds	r0, r0, r1
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L081001B2
	/* 650: Sound_PlayEvent(0x1A, 1); */
	movs	r0, #0x1a
	movs	r1, #1
	bl	Sound_PlayEvent
	/* 652: the block's end */
	b	.L081001B2
	.2byte	0x0000			/* padding */
.L0810013C:	.4byte	gDrawPages
.L08100140:	.4byte	gRaceView
.L08100144:	.4byte	gHorizonShift
.L08100148:	.4byte	0x0000FFFF
.L0810014C:	.4byte	gCameraSector
.L08100150:	.4byte	Render_ListBoxes
.L08100154:	.4byte	Render_EmitWall
.L08100158:	.4byte	gContext
.L0810015C:	.4byte	0x00000751
.L08100160:	.4byte	0x00000752
.L08100164:	.4byte	0x000004F1
.L08100168:
	/* 655: gContext->altEventSounds = 0; */
	ldr	r0, [r5]
	ldr	r4, .L081001C4		/* =0x751 */
	adds	r0, r0, r4
	movs	r1, #0
	strb	r1, [r0]
	/* 656: if (gContext->lastAltEventSounds == 1) */
	ldr	r0, [r5]
	ldr	r6, .L081001C8		/* =0x752 */
	adds	r0, r0, r6
	ldrb	r0, [r0]
	cmp	r0, #1
	bne	.L081001B2
	/* 658: if (player->car->nitrous) */
	mov	r1, r10
	ldr	r0, [r1]
	ldr	r2, .L081001CC		/* =0x4f1 */
	adds	r0, r0, r2
	ldrb	r0, [r0]
	cmp	r0, #0
	beq	.L08100194
	/* 659: Sound_PlayEvent(0x0A, 1); */
	movs	r0, #0xa
	movs	r1, #1
	bl	Sound_PlayEvent
.L08100194:
	/* 660: if (gContext->burningRubber[player->number]) */
	ldr	r0, [r5]
	ldr	r3, [sp, #0x90]		/* player */
	ldrh	r1, [r3]
	lsls	r1, r1, #2
	movs	r4, #0xeb
	lsls	r4, r4, #2
	adds	r0, r0, r4
	adds	r0, r0, r1
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L081001B2
	/* 661: Sound_PlayEvent(0x10, 1); */
	movs	r0, #0x10
	movs	r1, #1
	bl	Sound_PlayEvent
.L081001B2:
	/* 664: the function's end */
	add	sp, #0xb0
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r0}
	bx	r0
	.2byte	0x0000			/* padding */
.L081001C4:	.4byte	0x00000751
.L081001C8:	.4byte	0x00000752
.L081001CC:	.4byte	0x000004F1
	.size	Camera_PlaceView, .-Camera_PlaceView
