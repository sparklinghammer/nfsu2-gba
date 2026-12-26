/* rom:0x105C68..0x106E58 -- a car driven for a frame by its player's buttons.
 *
 * Arguments: r0 the world, r1 the entity, r2 the buttons held (gPlayerInputs), r3 the transmission
 * (gCarTransmissions, 0 automatic), [sp] the frame step. Answers 1. RacingCar_Run (car_contacts.c)
 * calls it for each car with a player, this console's and, in a link race, the others'.
 *
 * In order: (1) the buttons newly pressed and the controls they mean (BitTests_Match, one row a
 * transmission, three rows further in a drag); (2) the steering, a drag's lane changes apart; (3)
 * the speed along the heading, with the records of the PLAYER STATS; (4) reverse and first gear of
 * the automatic box, the throttle, the nitrous with its sounds; (5) the yaw damped by the slip
 * (sYawDampingCurve) and the rear tyres' side grip (sRearSideGripCurve); (6) the engine: free in
 * neutral, where its top speed prepares a launch, else tied to the wheels through the gear's
 * ratio; its torque, the brakes and the handbrake turned into each wheel's spin; (7) the sector,
 * the pull and the physics, the righting torque, the other cars and the walls, as in
 * car_drive_to_aim.s; (8) the air's drag, the engine's sound, the burning rubber; (9) the gears,
 * by hand or by Gearbox_Shift, a drag's shift judged by Car_GetShiftHint.
 *
 * The drag is a slip of the original: `v` still holds the way from the car's place to its centre
 * of mass, not its velocity, so the air takes the same from a car that goes sideways or back.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/player_drive_08105C68.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            frames, handbrake
 *   r1            engine
 *   r2            turn
 *   r3            forward, gear
 *   r4            drive, forward, gear
 *   r5            slip, power, back, shift
 *   r6            car
 *   r9            entity
 *   r10           body
 *   [sp, #0x4]    v
 *   [sp, #0x28]   world
 *   [sp, #0x2C]   transmission
 *   [sp, #0x30]   handling
 *   [sp, #0x34]   along
 *   [sp, #0x38]   ratio
 *   [sp, #0x3C]   length
 *   [sp, #0x40]   step
 *   [sp, #0x44]   node
 *   [sp, #0x48]   yaw
 *   [sp, #0x4C]   extra
 *   [sp, #0x50]   automatic
 *   [sp, #0x54]   slipLimit
 *   [sp, #0x58]   pressed */

	.syntax unified
	.text
	.thumb
	.global PlayerCar_Drive
	.type	PlayerCar_Drive, %function
	.thumb_func
PlayerCar_Drive:

	/* rom:0x105C68 -- a car driven by its player's buttons for a frame: steering, pedals,
	 * nitrous, engine, wheels, body and gears; answers 1. */
	/* 378: s32 PlayerCar_Drive(struct World *world, struct Entity *entity, u32 buttons, u32
	 * transmission, s32 frames) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x8c
	str	r0, [sp, #0x28]		/* world */
	mov	r9, r1
	adds	r4, r2, #0
	str	r3, [sp, #0x2c]		/* transmission */
	/* 383: const struct CarHandling *handling = &sCarHandling[entity->model]; */
	mov	r0, r9
	adds	r0, #0x89
	ldrb	r1, [r0]
	movs	r0, #0xa6
	lsls	r0, r0, #1
	muls	r1, r0, r1
	ldr	r0, .L08105D70		/* =sCarHandling */
	adds	r1, r1, r0
	str	r1, [sp, #0x30]		/* handling */
	/* 384: struct CarState *car = entity->state; */
	mov	r0, r9
	adds	r0, #0x8c
	ldr	r6, [r0]
	/* 385: struct Body *body = &car->body; */
	movs	r0, #0xe0
	adds	r0, r0, r6
	mov	r10, r0
	/* 390: u16 node = entity->node; */
	mov	r0, r9
	adds	r0, #0x78
	ldrh	r0, [r0]
	str	r0, [sp, #0x44]		/* node */
	/* 392: s32 extra = 0; */
	movs	r1, #0
	str	r1, [sp, #0x4c]		/* extra */
	/* 393: bool32 automatic = FALSE; */
	movs	r2, #0
	str	r2, [sp, #0x50]		/* automatic */
	/* 394: s32 slipLimit = 250000; */
	ldr	r3, .L08105D74		/* =0x3d090 */
	str	r3, [sp, #0x54]		/* slipLimit */
	/* 395: u16 pressed = buttons & ~car->lastButtons; */
	ldr	r5, .L08105D78		/* =0x4c6 */
	adds	r2, r6, r5
	ldrh	r1, [r2]
	adds	r0, r4, #0
	bics	r0, r1
	lsls	r0, r0, #0x10
	lsrs	r0, r0, #0x10
	str	r0, [sp, #0x58]		/* pressed */
	/* 404: car->lastButtons = buttons; */
	strh	r4, [r2]
	/* 405: if (!Race_IsDrag() && !Race_IsDrift() && gPlayerEntity == entity) */
	bl	Race_IsDrag
	cmp	r0, #0
	bne	.L08105CDE
	bl	Race_IsDrift
	cmp	r0, #0
	bne	.L08105CDE
	ldr	r0, .L08105D7C		/* =gPlayerEntity */
	ldr	r0, [r0]
	cmp	r0, r9
	bne	.L08105CDE
	/* 406: Traffic_SpawnByPlayer(world); */
	ldr	r0, [sp, #0x28]		/* world */
	bl	Traffic_SpawnByPlayer
.L08105CDE:
	/* 407: if (!Race_IsDrag() && transmission == 0) */
	bl	Race_IsDrag
	cmp	r0, #0
	bne	.L08105CF0
	ldr	r7, [sp, #0x2c]		/* transmission */
	cmp	r7, #0
	bne	.L08105CF0
	/* 408: automatic = TRUE; */
	movs	r0, #1
	str	r0, [sp, #0x50]		/* automatic */
.L08105CF0:
	/* 409: car->shiftDelay--; */
	adds	r0, r6, #0
	adds	r0, #0xb4
	ldr	r1, [r0]
	subs	r1, #1
	str	r1, [r0]
	/* 410: BitTests_SetRow(automatic, transmission); */
	ldr	r0, [sp, #0x50]		/* automatic */
	ldr	r1, [sp, #0x2c]		/* transmission */
	bl	BitTests_SetRow
	/* 411: step = Math_Reciprocal(frames << 8); */
	ldr	r0, [sp, #0xac]
	lsls	r0, r0, #8
	bl	Math_Reciprocal
	str	r0, [sp, #0x40]		/* step */
	/* 412: if (step > 0xC00) */
	movs	r0, #0xc0
	lsls	r0, r0, #4
	ldr	r1, [sp, #0x40]		/* step */
	cmp	r1, r0
	ble	.L08105D18
	/* 413: step = 0xC00; */
	str	r0, [sp, #0x40]		/* step */
.L08105D18:
	/* 414: ratio = car->ratio[car->gear]; */
	ldr	r1, [r6, #0x58]
	lsls	r1, r1, #2
	movs	r2, #0x84
	lsls	r2, r2, #3
	adds	r0, r6, r2
	adds	r0, r0, r1
	ldr	r0, [r0]
	str	r0, [sp, #0x38]		/* ratio */
	/* 415: car->braking = 0; */
	movs	r3, #0
	str	r3, [r6, #0x34]
	/* 416: car->driveTimer -= gFrameRate; */
	ldr	r5, .L08105D80		/* =0x444 */
	adds	r2, r6, r5
	ldr	r1, .L08105D84		/* =gFrameRate */
	ldr	r0, [r2]
	ldr	r1, [r1]
	subs	r0, r0, r1
	str	r0, [r2]
	/* 417: if (car->driveTimer < 0) */
	cmp	r0, #0
	bge	.L08105D4C
	/* 419: car->driveScale = 0x8000; */
	movs	r7, #0x88
	lsls	r7, r7, #3
	adds	r1, r6, r7
	movs	r0, #0x80
	lsls	r0, r0, #8
	str	r0, [r1]
	/* 420: car->driveTimer = 0; */
	str	r3, [r2]
.L08105D4C:
	/* 423: if (gExitCode == 0) */
	ldr	r0, .L08105D88		/* =gExitCode */
	ldr	r0, [r0]
	cmp	r0, #0
	bne	.L08105DE2
	/* 425: if (Race_IsDrag()) */
	bl	Race_IsDrag
	cmp	r0, #0
	beq	.L08105D8C
	/* 426: car->steering += Car_SteerToLane(world, entity, car, buttons); */
	ldr	r0, [sp, #0x28]		/* world */
	mov	r1, r9
	adds	r2, r6, #0
	adds	r3, r4, #0
	bl	Car_SteerToLane
	ldr	r1, [r6, #0x2c]
	adds	r1, r1, r0
	str	r1, [r6, #0x2c]
	b	.L08105DE8
.L08105D70:	.4byte	sCarHandling
.L08105D74:	.4byte	0x0003D090
.L08105D78:	.4byte	0x000004C6
.L08105D7C:	.4byte	gPlayerEntity
.L08105D80:	.4byte	0x00000444
.L08105D84:	.4byte	gFrameRate
.L08105D88:	.4byte	gExitCode
.L08105D8C:
	/* 429: s32 turn = 0; */
	movs	r2, #0
	/* 431: if (buttons & KEY_LEFT) */
	movs	r0, #0x20
	ands	r0, r4
	cmp	r0, #0
	beq	.L08105DB4
	/* 433: if (car->steering > 0) */
	ldr	r0, [r6, #0x2c]
	cmp	r0, #0
	ble	.L08105D9E
	/* 434: car->steering = 0; */
	str	r2, [r6, #0x2c]
.L08105D9E:
	/* 435: if (car->steering > -0x80000) */
	ldr	r1, [r6, #0x2c]
	ldr	r0, .L08105DAC		/* =0xfff80000 */
	cmp	r1, r0
	ble	.L08105DDA
	/* 436: turn = -0xC800; */
	ldr	r2, .L08105DB0		/* =0xffff3800 */
	/* 437: the block's end */
	b	.L08105DDA
	.2byte	0x0000			/* padding */
.L08105DAC:	.4byte	0xFFF80000
.L08105DB0:	.4byte	0xFFFF3800
.L08105DB4:
	/* 438: else if (buttons & KEY_RIGHT) */
	movs	r0, #0x10
	ands	r0, r4
	cmp	r0, #0
	beq	.L08105DD8
	/* 440: if (car->steering < 0) */
	ldr	r0, [r6, #0x2c]
	cmp	r0, #0
	bge	.L08105DC4
	/* 441: car->steering = 0; */
	str	r2, [r6, #0x2c]
.L08105DC4:
	/* 442: if (car->steering < 0x80000) */
	ldr	r1, [r6, #0x2c]
	ldr	r0, .L08105DD4		/* =0x7ffff */
	cmp	r1, r0
	bgt	.L08105DDA
	/* 443: turn = 0xC800; */
	movs	r2, #0xc8
	lsls	r2, r2, #8
	/* 444: the block's end */
	b	.L08105DDA
	.2byte	0x0000			/* padding */
.L08105DD4:	.4byte	0x0007FFFF
.L08105DD8:
	/* 446: car->steering = 0; */
	str	r2, [r6, #0x2c]
.L08105DDA:
	/* 447: car->steering += turn; */
	ldr	r0, [r6, #0x2c]
	adds	r0, r0, r2
	str	r0, [r6, #0x2c]
	/* 449: the block's end */
	b	.L08105DE8
.L08105DE2:
	/* 452: buttons = KEY_LEFT; */
	movs	r4, #0x20
	/* 453: car->braking = 1; */
	movs	r0, #1
	str	r0, [r6, #0x34]
.L08105DE8:
	/* 456: along = Math_DotVector(&car->body.velocity, &car->body.orientation[2]) << 5; */
	movs	r1, #0x9a
	lsls	r1, r1, #1
	adds	r0, r6, r1
	movs	r2, #0xac
	lsls	r2, r2, #1
	adds	r1, r6, r2
	bl	Math_DotVector
	lsls	r0, r0, #5
	str	r0, [sp, #0x34]		/* along */
	/* 457: car->along = along; */
	adds	r0, r6, #0
	adds	r0, #0xb8
	ldr	r3, [sp, #0x34]		/* along */
	str	r3, [r0]
	/* 458: car->speed = ABS(along); */
	ldr	r0, [sp, #0x34]		/* along */
	cmp	r3, #0
	bge	.L08105E0C
	rsbs	r0, r3, #0
.L08105E0C:
	str	r0, [r6, #0x5c]
	/* 459: if (!Race_IsLinked() && gLinkMode == 0) */
	bl	Race_IsLinked
	cmp	r0, #0
	bne	.L08105E3A
	ldr	r0, .L08105F04		/* =gLinkMode */
	ldr	r0, [r0]
	cmp	r0, #0
	bne	.L08105E3A
	/* 461: gContext->raceDistance += car->speed >> 12; */
	ldr	r0, .L08105F08		/* =gContext */
	ldr	r2, [r0]
	movs	r5, #0xbc
	lsls	r5, r5, #2
	adds	r3, r2, r5
	ldr	r1, [r6, #0x5c]
	asrs	r1, r1, #0xc
	ldr	r0, [r3]
	adds	r0, r0, r1
	str	r0, [r3]
	/* 462: gContext->stats[STAT_DISTANCE] = gContext->raceDistance >> 16; */
	asrs	r0, r0, #0x10
	ldr	r7, .L08105F0C		/* =0x75e */
	adds	r2, r2, r7
	strh	r0, [r2]
.L08105E3A:
	/* 468: if (tries > gContext->raceFastest) */
	ldr	r7, .L08105F08		/* =gContext */
	ldr	r5, [r7]
	movs	r0, #0xbf
	lsls	r0, r0, #2
	adds	r1, r5, r0
	ldr	r2, [r6, #0x5c]
	ldr	r0, [r1]
	cmp	r2, r0
	ble	.L08105E5E
	/* 470: gContext->raceFastest = tries; */
	str	r2, [r1]
	/* 471: gContext->stats[STAT_FASTEST] = tries / 0x2393; */
	ldr	r1, .L08105F10		/* =0x2393 */
	adds	r0, r2, #0
	bl	__divsi3
	movs	r2, #0xec
	lsls	r2, r2, #3
	adds	r1, r5, r2
	strh	r0, [r1]
.L08105E5E:
	/* 474: if (gExitCode == 0) */
	ldr	r0, .L08105F14		/* =gExitCode */
	ldr	r0, [r0]
	lsls	r3, r4, #0x10
	str	r3, [sp, #0x70]
	cmp	r0, #0
	beq	.L08105E6C
	b	.L081060D0
.L08105E6C:
	/* 476: if (!Race_IsDrag() && automatic) */
	bl	Race_IsDrag
	cmp	r0, #0
	beq	.L08105E76
	b	.L08106050
.L08105E76:
	ldr	r5, [sp, #0x50]		/* automatic */
	cmp	r5, #0
	bne	.L08105E7E
	b	.L08106050
.L08105E7E:
	/* 478: if (car->gear == GEAR_REVERSE) */
	ldr	r5, [r6, #0x58]
	cmp	r5, #0
	bne	.L08105F7C
	ldr	r1, [sp, #0x70]
	/* 480: s32 forward = BitTests_Match(buttons, pressed, ACT_ACCELERATE); */
	lsrs	r0, r1, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #0
	bl	BitTests_Match
	adds	r4, r0, #0
	/* 482: if (forward) */
	cmp	r4, #0
	beq	.L08105F2C
	/* 484: if (entity->number == gPlayerIndex) */
	mov	r2, r9
	ldrh	r1, [r2]
	ldr	r2, .L08105F18		/* =gPlayerIndex */
	ldr	r0, [r2]
	cmp	r1, r0
	bne	.L08105EAE
	/* 485: gContext->playerAccelerating = 1; */
	ldr	r0, [r7]
	movs	r3, #0xdb
	lsls	r3, r3, #2
	adds	r0, r0, r3
	movs	r1, #1
	str	r1, [r0]
.L08105EAE:
	/* 486: if (ABS(along) <= 0x2FFF) */
	ldr	r1, [sp, #0x34]		/* along */
	cmp	r1, #0
	bge	.L08105EB6
	rsbs	r1, r1, #0
.L08105EB6:
	ldr	r0, .L08105F1C		/* =0x2fff */
	cmp	r1, r0
	bgt	.L08105EFC
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L08105F20		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08105EFC
	/* 313: if (car->gear != gear) */
	ldr	r0, [r6, #0x58]
	cmp	r0, #2
	beq	.L08105EF8
	/* 315: if (car == gShownScreen.entities[gPlayerIndex].state) */
	ldr	r0, .L08105F24		/* =gShownScreen */
	ldr	r1, [r2]
	ldr	r2, [r0, #0x3c]
	movs	r0, #0xa4
	muls	r0, r1, r0
	adds	r0, r0, r2
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08105EF2
	/* 317: gContext->playerShifted = 1; */
	ldr	r2, [r7]
	movs	r4, #0xd9
	lsls	r4, r4, #2
	adds	r0, r2, r4
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r7, #0xda
	lsls	r7, r7, #2
	adds	r0, r2, r7
	str	r1, [r0]
.L08105EF2:
	/* 320: car->flameB = 0; */
	ldr	r1, .L08105F28		/* =0x44c */
	adds	r0, r6, r1
	strh	r5, [r0]
.L08105EF8:
	/* 322: car->gear = gear; */
	movs	r0, #2
	str	r0, [r6, #0x58]
.L08105EFC:
	/* 488: car->braking = 1; */
	movs	r0, #1
	str	r0, [r6, #0x34]
	/* 489: the block's end */
	b	.L08105F52
	.2byte	0x0000			/* padding */
.L08105F04:	.4byte	gLinkMode
.L08105F08:	.4byte	gContext
.L08105F0C:	.4byte	0x0000075E
.L08105F10:	.4byte	0x00002393
.L08105F14:	.4byte	gExitCode
.L08105F18:	.4byte	gPlayerIndex
.L08105F1C:	.4byte	0x00002FFF
.L08105F20:	.4byte	gRacePhase
.L08105F24:	.4byte	gShownScreen
.L08105F28:	.4byte	0x0000044C
.L08105F2C:
	/* 490: else if (gContext->playerAccelerating && entity->number == gPlayerIndex) */
	ldr	r3, [r7]
	movs	r5, #0xdb
	lsls	r5, r5, #2
	adds	r2, r3, r5
	ldr	r0, [r2]
	cmp	r0, #0
	beq	.L08105F52
	mov	r7, r9
	ldrh	r0, [r7]
	ldr	r1, .L08105F78		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L08105F52
	/* 492: gContext->playerAccelerating = forward; */
	str	r4, [r2]
	/* 493: gContext->playerShifted = 1; */
	movs	r0, #0xd9
	lsls	r0, r0, #2
	adds	r1, r3, r0
	movs	r0, #1
	str	r0, [r1]
.L08105F52:
	/* 495: if (BitTests_Match(buttons, pressed, ACT_BRAKE) && car->braking == 0) */
	ldr	r1, [sp, #0x70]
	lsrs	r0, r1, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #1
	bl	BitTests_Match
	cmp	r0, #0
	bne	.L08105F64
	b	.L081060CC
.L08105F64:
	ldr	r0, [r6, #0x34]
	cmp	r0, #0
	beq	.L08105F6C
	b	.L081060CC
.L08105F6C:
	/* 496: car->throttle += 0x2000; */
	ldr	r0, [r6, #0x30]
	movs	r2, #0x80
	lsls	r2, r2, #6
	adds	r0, r0, r2
	b	.L081060CE
	.2byte	0x0000			/* padding */
.L08105F78:	.4byte	gPlayerIndex
.L08105F7C:
	/* 502: if (BitTests_Match(buttons, pressed, ACT_BRAKE)) */
	ldr	r3, [sp, #0x70]
	lsrs	r4, r3, #0x10
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #1
	bl	BitTests_Match
	cmp	r0, #0
	beq	.L08106000
	/* 504: s32 forward = BitTests_Match(buttons, pressed, ACT_ACCELERATE); */
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #0
	bl	BitTests_Match
	adds	r3, r0, #0
	/* 506: if ((ABS(along) <= 0x2FFF) & !forward) */
	movs	r2, #0
	ldr	r1, [sp, #0x34]		/* along */
	cmp	r1, #0
	bge	.L08105FA4
	rsbs	r1, r1, #0
.L08105FA4:
	ldr	r0, .L08106038		/* =0x2fff */
	cmp	r1, r0
	bgt	.L08105FAC
	movs	r2, #1
.L08105FAC:
	movs	r0, #0
	cmp	r3, #0
	bne	.L08105FB4
	movs	r0, #1
.L08105FB4:
	ands	r2, r0
	cmp	r2, #0
	beq	.L08105FFC

	/* A car's gear set: car_parts.c's Car_SetState, inlined. */
	/* 309: static inline void SetGear(struct CarState *car, s32 gear) { */
	movs	r3, #0
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L0810603C		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08105FFC
	/* 313: if (car->gear != gear) */
	ldr	r0, [r6, #0x58]
	cmp	r0, #0
	beq	.L08105FFA
	/* 315: if (car == gShownScreen.entities[gPlayerInde ... */
	ldr	r1, .L08106040		/* =gShownScreen */
	ldr	r0, .L08106044		/* =gPlayerIndex */
	ldr	r2, [r0]
	ldr	r1, [r1, #0x3c]
	movs	r0, #0xa4
	muls	r0, r2, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08105FF4
	/* 317: gContext->playerShifted = 1; */
	ldr	r2, [r7]
	movs	r4, #0xd9
	lsls	r4, r4, #2
	adds	r0, r2, r4
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r5, #0xda
	lsls	r5, r5, #2
	adds	r0, r2, r5
	str	r1, [r0]
.L08105FF4:
	/* 320: car->flameB = 0; */
	ldr	r7, .L08106048		/* =0x44c */
	adds	r0, r6, r7
	strh	r3, [r0]
.L08105FFA:
	/* 322: car->gear = gear; */
	str	r3, [r6, #0x58]
.L08105FFC:
	/* 508: car->braking = 1; */
	movs	r0, #1
	str	r0, [r6, #0x34]
.L08106000:
	/* 510: Accelerate(entity, car, buttons, pressed); */
	ldr	r1, [sp, #0x70]
	lsrs	r0, r1, #0x10
	/* 357: s32 held = BitTests_Match(buttons, pressed, ACT_ACCELERATE); */
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #0
	bl	BitTests_Match
	adds	r3, r0, #0
	/* 359: if (held) */
	cmp	r3, #0
	beq	.L081060A4
	/* 361: if (entity->number == gPlayerIndex) */
	mov	r2, r9
	ldrh	r0, [r2]
	ldr	r1, .L08106044		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L0810602C
	/* 362: gContext->playerAccelerating = 1; */
	ldr	r0, .L0810604C		/* =gContext */
	ldr	r0, [r0]
	movs	r3, #0xdb
	lsls	r3, r3, #2
	adds	r0, r0, r3
	movs	r1, #1
	str	r1, [r0]
.L0810602C:
	/* 363: car->throttle += 0x2000; */
	ldr	r0, [r6, #0x30]
	movs	r4, #0x80
	lsls	r4, r4, #6
	adds	r0, r0, r4
	/* 364: the block's end */
	b	.L081060CE
	.2byte	0x0000			/* padding */
.L08106038:	.4byte	0x00002FFF
.L0810603C:	.4byte	gRacePhase
.L08106040:	.4byte	gShownScreen
.L08106044:	.4byte	gPlayerIndex
.L08106048:	.4byte	0x0000044C
.L0810604C:	.4byte	gContext
.L08106050:
	/* 515: car->braking = BitTests_Match(buttons, pressed, ACT_BRAKE) ? TRUE : FALSE; */
	lsls	r4, r4, #0x10
	lsrs	r0, r4, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #1
	bl	BitTests_Match
	str	r4, [sp, #0x70]
	cmp	r0, #0
	beq	.L08106064
	movs	r0, #1
.L08106064:
	str	r0, [r6, #0x34]
	ldr	r1, [sp, #0x70]
	lsrs	r0, r1, #0x10
	/* 357: s32 held = BitTests_Match(buttons, pressed, ... */
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #0
	bl	BitTests_Match
	adds	r3, r0, #0
	/* 359: if (held) */
	cmp	r3, #0
	beq	.L081060A4
	/* 361: if (entity->number == gPlayerIndex) */
	mov	r2, r9
	ldrh	r0, [r2]
	ldr	r1, .L0810609C		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L08106092
	/* 362: gContext->playerAccelerating = 1; */
	ldr	r0, .L081060A0		/* =gContext */
	ldr	r0, [r0]
	movs	r3, #0xdb
	lsls	r3, r3, #2
	adds	r0, r0, r3
	movs	r1, #1
	str	r1, [r0]
.L08106092:
	/* 363: car->throttle += 0x2000; */
	ldr	r0, [r6, #0x30]
	movs	r4, #0x80
	lsls	r4, r4, #6
	adds	r0, r0, r4
	/* 364: the block's end */
	b	.L081060CE
.L0810609C:	.4byte	gPlayerIndex
.L081060A0:	.4byte	gContext
.L081060A4:
	/* 367: if (entity->number == gPlayerIndex && gContext->playerAccelerating) */
	mov	r5, r9
	ldrh	r0, [r5]
	ldr	r1, .L08106124		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L081060CC
	ldr	r0, .L08106128		/* =gContext */
	ldr	r2, [r0]
	movs	r7, #0xdb
	lsls	r7, r7, #2
	adds	r1, r2, r7
	ldr	r0, [r1]
	cmp	r0, #0
	beq	.L081060CC
	/* 369: gContext->playerAccelerating = held; */
	str	r3, [r1]
	/* 370: gContext->playerShifted = 1; */
	movs	r0, #0xd9
	lsls	r0, r0, #2
	adds	r1, r2, r0
	movs	r0, #1
	str	r0, [r1]
.L081060CC:
	/* 372: car->throttle = 0; */
	movs	r0, #0
.L081060CE:
	str	r0, [r6, #0x30]
.L081060D0:
	/* 520: if (!Race_IsDrift()) */
	bl	Race_IsDrift
	cmp	r0, #0
	bne	.L0810617E
	/* 522: if (BitTests_Match(buttons, pressed, ACT_NITROUS) && car->nitrousLeft > 1 &&
	 * car->gear > GEAR_NEUTRAL) */
	ldr	r1, [sp, #0x70]
	lsrs	r0, r1, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #7
	bl	BitTests_Match
	cmp	r0, #0
	beq	.L08106130
	movs	r2, #0x9d
	lsls	r2, r2, #3
	adds	r0, r6, r2
	ldr	r0, [r0]
	cmp	r0, #1
	ble	.L08106130
	ldr	r0, [r6, #0x58]
	cmp	r0, #1
	ble	.L08106130
	/* 524: if (!car->nitrous && entity->number == gPlayerIndex) */
	ldr	r3, .L0810612C		/* =0x4f1 */
	adds	r0, r6, r3
	ldrb	r0, [r0]
	cmp	r0, #0
	bne	.L08106118
	mov	r4, r9
	ldrh	r0, [r4]
	ldr	r1, .L08106124		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L08106118
	/* 525: Sound_PlayEvent(0x0A, 1); */
	movs	r0, #0xa
	movs	r1, #1
	bl	Sound_PlayEvent
.L08106118:
	/* 526: car->nitrous = TRUE; */
	ldr	r5, .L0810612C		/* =0x4f1 */
	adds	r1, r6, r5
	movs	r0, #1
	strb	r0, [r1]
	/* 527: the block's end */
	b	.L08106152
	.2byte	0x0000			/* padding */
.L08106124:	.4byte	gPlayerIndex
.L08106128:	.4byte	gContext
.L0810612C:	.4byte	0x000004F1
.L08106130:
	/* 528: else if (car->nitrous) */
	ldr	r7, .L081061F8		/* =0x4f1 */
	adds	r1, r6, r7
	ldrb	r0, [r1]
	cmp	r0, #0
	beq	.L0810617E
	/* 530: car->nitrous = FALSE; */
	movs	r0, #0
	strb	r0, [r1]
	/* 531: if (entity->number == gPlayerIndex) */
	mov	r0, r9
	ldrh	r1, [r0]
	ldr	r0, .L081061FC		/* =gPlayerIndex */
	ldr	r0, [r0]
	cmp	r1, r0
	bne	.L08106152
	/* 532: Sound_PlayEvent(0x08, 1); */
	movs	r0, #8
	movs	r1, #1
	bl	Sound_PlayEvent
.L08106152:
	/* 534: if (car->nitrous && car->nitrousLeft == 0) */
	ldr	r2, .L081061F8		/* =0x4f1 */
	adds	r1, r6, r2
	ldrb	r0, [r1]
	cmp	r0, #0
	beq	.L0810617E
	movs	r3, #0x9d
	lsls	r3, r3, #3
	adds	r0, r6, r3
	ldr	r0, [r0]
	cmp	r0, #0
	bne	.L0810617E
	/* 536: car->nitrous = FALSE; */
	strb	r0, [r1]
	/* 537: if (entity->number == gPlayerIndex) */
	mov	r4, r9
	ldrh	r0, [r4]
	ldr	r1, .L081061FC		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L0810617E
	/* 538: Sound_PlayEvent(0x08, 1); */
	movs	r0, #8
	movs	r1, #1
	bl	Sound_PlayEvent
.L0810617E:
	/* 542: slip = Math_ArcTangent(body->velocity.x, body->velocity.z) -
	 * Math_ArcTangent(body->orientation[2].x, body->orientation[2].z); */
	mov	r5, r10
	ldr	r0, [r5, #0x54]
	ldr	r1, [r5, #0x5c]
	bl	Math_ArcTangent
	adds	r4, r0, #0
	ldr	r0, [r5, #0x78]
	mov	r1, r10
	adds	r1, #0x80
	ldr	r1, [r1]
	bl	Math_ArcTangent
	subs	r5, r4, r0
	/* 544: if (slip > 0x2000) */
	movs	r0, #0x80
	lsls	r0, r0, #6
	cmp	r5, r0
	ble	.L081061A4
	/* 545: slip -= 0x4000; */
	ldr	r7, .L08106200		/* =0xffffc000 */
	adds	r5, r5, r7
.L081061A4:
	/* 546: if (slip < -0x2000) */
	ldr	r0, .L08106204		/* =0xffffe000 */
	cmp	r5, r0
	bge	.L081061B0
	/* 547: slip += 0x4000; */
	movs	r0, #0x80
	lsls	r0, r0, #7
	adds	r5, r5, r0
.L081061B0:
	/* 548: yaw = body->spin.y << 4; */
	mov	r0, r10
	adds	r0, #0x94
	ldr	r0, [r0]
	lsls	r0, r0, #4
	str	r0, [sp, #0x48]		/* yaw */
	/* 549: if (slip * yaw > 0) */
	adds	r1, r0, #0
	adds	r0, r5, #0
	muls	r0, r1, r0
	cmp	r0, #0
	ble	.L08106258
	/* 550: body->angularMomentum.y -= ReadSamples(&sYawDampingCurve, ABS(slip)) *
	 * (handling->yawDamping * yaw >> 12) >> 12; */
	mov	r8, r5
	cmp	r5, #0
	bge	.L081061CE
	rsbs	r2, r5, #0
	mov	r8, r2
.L081061CE:

	/* A curve read at x: curve.c's Curve_Read, inlined. */
	/* 340: static inline s32 ReadSamples(const struct Curve *curve, s32 x) { */
	ldr	r4, .L08106208		/* =sYawDampingCurve */
	/* 342: s32 step = (curve->end - curve->start) / (curve->count - 1); */
	ldr	r0, [r4, #8]
	ldr	r1, [r4, #4]
	subs	r0, r0, r1
	ldr	r1, [r4]
	subs	r1, #1
	bl	__divsi3
	adds	r7, r0, #0
	/* 343: s32 i = (x - curve->start) / step; */
	ldr	r0, [r4, #4]
	mov	r3, r8
	subs	r0, r3, r0
	adds	r1, r7, #0
	bl	__divsi3
	adds	r2, r0, #0
	/* 346: if (i <= 0) */
	cmp	r2, #0
	bgt	.L0810620C
	/* 347: return curve->samples[0]; */
	ldr	r0, [r4, #0xc]
	ldr	r1, [r0]
	b	.L0810623C
.L081061F8:	.4byte	0x000004F1
.L081061FC:	.4byte	gPlayerIndex
.L08106200:	.4byte	0xFFFFC000
.L08106204:	.4byte	0xFFFFE000
.L08106208:	.4byte	sYawDampingCurve
.L0810620C:
	/* 348: if (i >= curve->count) */
	ldr	r0, [r4]
	cmp	r2, r0
	blt	.L0810621E
	/* 349: return curve->samples[curve->count - 1]; */
	ldr	r1, [r4, #0xc]
	lsls	r0, r0, #2
	adds	r0, r0, r1
	subs	r0, #4
	ldr	r1, [r0]
	b	.L0810623C
.L0810621E:
	/* 350: low = curve->samples[i]; */
	ldr	r1, [r4, #0xc]
	lsls	r0, r2, #2
	adds	r0, r0, r1
	ldr	r4, [r0]
	/* 351: return low + ((curve->samples[i + 1] - low) * (x - i * step)) / step; */
	ldr	r1, [r0, #4]
	subs	r1, r1, r4
	adds	r0, r2, #0
	muls	r0, r7, r0
	mov	r2, r8
	subs	r0, r2, r0
	muls	r0, r1, r0
	adds	r1, r7, #0
	bl	__divsi3
	adds	r1, r4, r0
.L0810623C:
	/* 550: body->angularMomentum.y -= ReadSamples(&sYaw ... */
	ldr	r3, [sp, #0x30]		/* handling */
	movs	r4, #0xa4
	lsls	r4, r4, #1
	adds	r0, r3, r4
	ldr	r0, [r0]
	ldr	r7, [sp, #0x48]		/* yaw */
	muls	r0, r7, r0
	asrs	r0, r0, #0xc
	muls	r1, r0, r1
	asrs	r1, r1, #0xc
	mov	r2, r10
	ldr	r0, [r2, #0x4c]
	subs	r0, r0, r1
	str	r0, [r2, #0x4c]
.L08106258:
	/* 552: power = (ABS(slip) * 0x733 + ABS(yaw) * 0x8CD) >> 12; */
	adds	r4, r5, #0
	cmp	r4, #0
	bge	.L08106260
	rsbs	r4, r4, #0
.L08106260:
	ldr	r0, .L0810629C		/* =0x733 */
	muls	r4, r0, r4
	ldr	r1, [sp, #0x48]		/* yaw */
	cmp	r1, #0
	bge	.L0810626C
	rsbs	r1, r1, #0
.L0810626C:
	ldr	r0, .L081062A0		/* =0x8cd */
	muls	r0, r1, r0
	adds	r0, r4, r0
	asrs	r5, r0, #0xc
	/* 340: static inline s32 ReadSamples(const struct C ... */
	ldr	r4, .L081062A4		/* =sRearSideGripCurve */
	/* 342: s32 step = (curve->end - curve->start) / (cu ... */
	ldr	r0, [r4, #8]
	ldr	r1, [r4, #4]
	subs	r0, r0, r1
	ldr	r1, [r4]
	subs	r1, #1
	bl	__divsi3
	adds	r7, r0, #0
	/* 343: s32 i = (x - curve->start) / step; */
	ldr	r0, [r4, #4]
	subs	r0, r5, r0
	adds	r1, r7, #0
	bl	__divsi3
	adds	r2, r0, #0
	/* 346: if (i <= 0) */
	cmp	r2, #0
	bgt	.L081062A8
	/* 347: return curve->samples[0]; */
	ldr	r0, [r4, #0xc]
	ldr	r5, [r0]
	b	.L081062D6
.L0810629C:	.4byte	0x00000733
.L081062A0:	.4byte	0x000008CD
.L081062A4:	.4byte	sRearSideGripCurve
.L081062A8:
	/* 348: if (i >= curve->count) */
	ldr	r0, [r4]
	cmp	r2, r0
	blt	.L081062BA
	/* 349: return curve->samples[curve->count - 1]; */
	ldr	r1, [r4, #0xc]
	lsls	r0, r0, #2
	adds	r0, r0, r1
	subs	r0, #4
	ldr	r5, [r0]
	b	.L081062D6
.L081062BA:
	/* 350: low = curve->samples[i]; */
	ldr	r1, [r4, #0xc]
	lsls	r0, r2, #2
	adds	r0, r0, r1
	ldr	r4, [r0]
	/* 351: return low + ((curve->samples[i + 1] - low) ... */
	ldr	r1, [r0, #4]
	subs	r1, r1, r4
	adds	r0, r2, #0
	muls	r0, r7, r0
	subs	r0, r5, r0
	muls	r0, r1, r0
	adds	r1, r7, #0
	bl	__divsi3
	adds	r5, r4, r0
.L081062D6:
	/* 554: power = ((power - 0x1000) >> 1) + 0x1000; */
	ldr	r3, .L08106394		/* =0xfffff000 */
	adds	r0, r5, r3
	asrs	r0, r0, #1
	movs	r4, #0x80
	lsls	r4, r4, #5
	adds	r5, r0, r4
	/* 555: car->wheels[0].gripFactor = car->wheels[0].sideGripBase; */
	movs	r7, #0x89
	lsls	r7, r7, #2
	adds	r1, r6, r7
	movs	r2, #0x8a
	lsls	r2, r2, #2
	adds	r0, r6, r2
	ldr	r0, [r0]
	str	r0, [r1]
	/* 556: car->wheels[1].gripFactor = car->wheels[1].sideGripBase; */
	movs	r3, #0xae
	lsls	r3, r3, #2
	adds	r1, r6, r3
	movs	r4, #0xaf
	lsls	r4, r4, #2
	adds	r0, r6, r4
	ldr	r0, [r0]
	str	r0, [r1]
	/* 557: car->wheels[3].gripFactor = car->wheels[2].gripFactor =
	 * car->wheels[2].sideGripBase * power >> 12; */
	movs	r7, #0xd3
	lsls	r7, r7, #2
	adds	r1, r6, r7
	movs	r2, #0xd4
	lsls	r2, r2, #2
	adds	r0, r6, r2
	ldr	r0, [r0]
	muls	r0, r5, r0
	asrs	r0, r0, #0xc
	str	r0, [r1]
	movs	r3, #0xf8
	lsls	r3, r3, #2
	adds	r4, r6, r3
	str	r0, [r4]
	/* 558: v = body->velocity; */
	add	r1, sp, #4
	mov	r0, r10
	adds	r0, #0x54
	ldm	r0!, {r2, r5, r7}
	stm	r1!, {r2, r5, r7}
	/* 559: length = Vector_Normalize(&v); */
	add	r0, sp, #4
	bl	Vector_Normalize
	str	r0, [sp, #0x3c]		/* length */
	/* 561: if (car->gear == GEAR_NEUTRAL) */
	ldr	r0, [r6, #0x58]
	mov	r3, r10
	adds	r3, #0x54
	str	r3, [sp, #0x80]
	cmp	r0, #1
	beq	.L0810633E
	b	.L08106470
.L0810633E:
	/* 563: if (car->engineSpeed == car->curveRange) */
	ldr	r4, .L08106398		/* =0x46c */
	adds	r2, r6, r4
	ldr	r1, [r6, #0x54]
	ldr	r0, [r2]
	cmp	r1, r0
	bne	.L081063A0
	/* 564: car->launch = 15; */
	ldr	r5, .L0810639C		/* =0x45c */
	adds	r1, r6, r5
	movs	r0, #0xf
	str	r0, [r1]
	mov	r7, r9
	adds	r7, #0x8c
	str	r7, [sp, #0x88]
	movs	r0, #0x78
	add	r0, r9
	mov	r8, r0
	ldr	r1, [sp, #0x38]		/* ratio */
	asrs	r1, r1, #0x1f
	str	r1, [sp, #0x7c]
	ldr	r2, [sp, #0x28]		/* world */
	adds	r2, #0xea
	str	r2, [sp, #0x60]
	subs	r3, #0x24
	str	r3, [sp, #0x78]
	mov	r4, sp
	adds	r4, #0x1c
	str	r4, [sp, #0x64]
	mov	r5, r9
	adds	r5, #0xc
	str	r5, [sp, #0x68]
	mov	r7, r10
	adds	r7, #0x60
	str	r7, [sp, #0x84]
	mov	r0, r10
	adds	r0, #8
	str	r0, [sp, #0x6c]
	ldr	r1, [sp, #0x3c]		/* length */
	asrs	r1, r1, #3
	str	r1, [sp, #0x74]
	adds	r2, r6, #0
	adds	r2, #0xa8
	str	r2, [sp, #0x5c]
	b	.L081064F0
.L08106394:	.4byte	0xFFFFF000
.L08106398:	.4byte	0x0000046C
.L0810639C:	.4byte	0x0000045C
.L081063A0:
	/* 567: car->launch = 0; */
	ldr	r3, .L081063BC		/* =0x45c */
	adds	r0, r6, r3
	movs	r1, #0
	str	r1, [r0]
	/* 568: if (ABS((car->curveRange >> 1) - car->engineSpeed) <= 0x12B) */
	ldr	r0, [r2]
	asrs	r0, r0, #1
	ldr	r1, [r6, #0x54]
	subs	r2, r0, r1
	cmp	r2, #0
	blt	.L081063C4
	ldr	r0, .L081063C0		/* =0x12b */
	cmp	r2, r0
	ble	.L081063CC
	b	.L08106420
.L081063BC:	.4byte	0x0000045C
.L081063C0:	.4byte	0x0000012B
.L081063C4:
	subs	r1, r1, r0
	ldr	r0, .L0810641C		/* =0x12b */
	cmp	r1, r0
	bgt	.L08106420
.L081063CC:
	/* 569: car->revBoost = 0x1800; */
	movs	r4, #0x8f
	lsls	r4, r4, #3
	adds	r1, r6, r4
	movs	r0, #0xc0
	lsls	r0, r0, #5
	str	r0, [r1]
	mov	r5, r9
	adds	r5, #0x8c
	str	r5, [sp, #0x88]
	movs	r7, #0x78
	add	r7, r9
	mov	r8, r7
	ldr	r0, [sp, #0x38]		/* ratio */
	asrs	r0, r0, #0x1f
	str	r0, [sp, #0x7c]
	ldr	r1, [sp, #0x28]		/* world */
	adds	r1, #0xea
	str	r1, [sp, #0x60]
	mov	r2, r10
	adds	r2, #0x30
	str	r2, [sp, #0x78]
	mov	r3, sp
	adds	r3, #0x1c
	str	r3, [sp, #0x64]
	mov	r4, r9
	adds	r4, #0xc
	str	r4, [sp, #0x68]
	mov	r5, r10
	adds	r5, #0x60
	str	r5, [sp, #0x84]
	mov	r7, r10
	adds	r7, #8
	str	r7, [sp, #0x6c]
	ldr	r0, [sp, #0x3c]		/* length */
	asrs	r0, r0, #3
	str	r0, [sp, #0x74]
	adds	r1, r6, #0
	adds	r1, #0xa8
	str	r1, [sp, #0x5c]
	b	.L081064F0
.L0810641C:	.4byte	0x0000012B
.L08106420:
	/* 571: car->revBoost = 0x1000; */
	movs	r2, #0x8f
	lsls	r2, r2, #3
	adds	r1, r6, r2
	movs	r0, #0x80
	lsls	r0, r0, #5
	str	r0, [r1]
	/* 573: the block's end */
	mov	r3, r9
	adds	r3, #0x8c
	str	r3, [sp, #0x88]
	movs	r4, #0x78
	add	r4, r9
	mov	r8, r4
	ldr	r5, [sp, #0x38]		/* ratio */
	asrs	r5, r5, #0x1f
	str	r5, [sp, #0x7c]
	ldr	r7, [sp, #0x28]		/* world */
	adds	r7, #0xea
	str	r7, [sp, #0x60]
	mov	r0, r10
	adds	r0, #0x30
	str	r0, [sp, #0x78]
	mov	r1, sp
	adds	r1, #0x1c
	str	r1, [sp, #0x64]
	mov	r2, r9
	adds	r2, #0xc
	str	r2, [sp, #0x68]
	mov	r3, r10
	adds	r3, #0x60
	str	r3, [sp, #0x84]
	mov	r4, r10
	adds	r4, #8
	str	r4, [sp, #0x6c]
	ldr	r5, [sp, #0x3c]		/* length */
	asrs	r5, r5, #3
	str	r5, [sp, #0x74]
	adds	r7, r6, #0
	adds	r7, #0xa8
	str	r7, [sp, #0x5c]
	b	.L081064F0
.L08106470:
	/* 574: else if (car->launch != 0) */
	ldr	r0, .L081064D4		/* =0x45c */
	adds	r2, r6, r0
	ldr	r3, [r2]
	mov	r1, r9
	adds	r1, #0x8c
	str	r1, [sp, #0x88]
	movs	r5, #0x78
	add	r5, r9
	mov	r8, r5
	ldr	r7, [sp, #0x38]		/* ratio */
	asrs	r7, r7, #0x1f
	str	r7, [sp, #0x7c]
	ldr	r0, [sp, #0x28]		/* world */
	adds	r0, #0xea
	str	r0, [sp, #0x60]
	mov	r1, r10
	adds	r1, #0x30
	str	r1, [sp, #0x78]
	mov	r5, sp
	adds	r5, #0x1c
	str	r5, [sp, #0x64]
	mov	r7, r9
	adds	r7, #0xc
	str	r7, [sp, #0x68]
	mov	r0, r10
	adds	r0, #0x60
	str	r0, [sp, #0x84]
	subs	r1, #0x28
	str	r1, [sp, #0x6c]
	ldr	r5, [sp, #0x3c]		/* length */
	asrs	r5, r5, #3
	str	r5, [sp, #0x74]
	adds	r7, r6, #0
	adds	r7, #0xa8
	str	r7, [sp, #0x5c]
	cmp	r3, #0
	beq	.L081064F0
	/* 576: if (length > 0x800 || car->engineSpeed <= 0x1387) */
	movs	r0, #0x80
	lsls	r0, r0, #4
	ldr	r1, [sp, #0x3c]		/* length */
	cmp	r1, r0
	bgt	.L081064CC
	ldr	r1, [r6, #0x54]
	ldr	r0, .L081064D8		/* =0x1387 */
	cmp	r1, r0
	bgt	.L081064DC
.L081064CC:
	/* 577: car->launch = 0; */
	movs	r0, #0
	str	r0, [r2]
	b	.L081064F0
	.2byte	0x0000			/* padding */
.L081064D4:	.4byte	0x0000045C
.L081064D8:	.4byte	0x00001387
.L081064DC:
	/* 580: car->launch--; */
	subs	r0, r3, #1
	str	r0, [r2]
	/* 581: for (i = 3; i >= 0; i--) */
	movs	r1, #0x80
	movs	r5, #3
	adds	r0, r4, #0
.L081064E6:
	/* 582: car->wheels[i].gripFactor = 0x80; */
	str	r1, [r0]
	/* 581: for (i = 3; i >= 0; i--) */
	subs	r0, #0x94
	subs	r5, #1
	cmp	r5, #0
	bge	.L081064E6
.L081064F0:
	/* 586: if (car->throttle > 0x9999) */
	ldr	r0, [r6, #0x30]
	ldr	r1, .L0810650C		/* =0x9999 */
	cmp	r0, r1
	ble	.L081064FA
	/* 587: car->throttle = 0x9999; */
	str	r1, [r6, #0x30]
.L081064FA:
	/* 588: if (ratio == 0) */
	ldr	r2, [sp, #0x38]		/* ratio */
	cmp	r2, #0
	bne	.L08106514
	/* 589: rise = (car->throttle << 1) - 300; */
	ldr	r0, [r6, #0x30]
	lsls	r0, r0, #1
	ldr	r3, .L08106510		/* =0xfffffed4 */
	adds	r5, r0, r3
	b	.L0810653E
	.2byte	0x0000			/* padding */
.L0810650C:	.4byte	0x00009999
.L08106510:	.4byte	0xFFFFFED4
.L08106514:
	/* 591: rise = (s32)(((s64)((car->spinSum >> 8) * 0x109A) * ratio) >> 30) / 6 -
	 * car->engineSpeed; */
	movs	r4, #0xfd
	lsls	r4, r4, #2
	adds	r0, r6, r4
	ldr	r0, [r0]
	asrs	r0, r0, #8
	ldr	r1, .L081065C4		/* =0x109a */
	muls	r0, r1, r0
	asrs	r1, r0, #0x1f
	ldr	r2, [sp, #0x38]		/* ratio */
	ldr	r3, [sp, #0x7c]
	bl	__muldi3
	lsls	r3, r1, #2
	lsrs	r2, r0, #0x1e
	adds	r0, r3, #0
	orrs	r0, r2
	movs	r1, #6
	bl	__divsi3
	ldr	r1, [r6, #0x54]
	subs	r5, r0, r1
.L0810653E:
	/* 592: if (rise > 1000) */
	movs	r2, #0xfa
	lsls	r2, r2, #2
	cmp	r5, r2
	ble	.L08106558
	/* 594: extra = (rise - 1000) * (-ratio >> 4) >> 9; */
	ldr	r7, .L081065C8		/* =0xfffffc18 */
	adds	r0, r5, r7
	ldr	r3, [sp, #0x38]		/* ratio */
	rsbs	r1, r3, #0
	asrs	r1, r1, #4
	muls	r0, r1, r0
	asrs	r0, r0, #9
	str	r0, [sp, #0x4c]		/* extra */
	/* 595: rise = 1000; */
	adds	r5, r2, #0
.L08106558:
	/* 597: if (rise < -1000) */
	ldr	r3, .L081065C8		/* =0xfffffc18 */
	cmp	r5, r3
	bge	.L08106570
	/* 599: extra = -((1000 - rise) * (-ratio >> 4) >> 9); */
	subs	r0, r2, r5
	ldr	r4, [sp, #0x38]		/* ratio */
	rsbs	r1, r4, #0
	asrs	r1, r1, #4
	muls	r0, r1, r0
	asrs	r0, r0, #9
	rsbs	r0, r0, #0
	str	r0, [sp, #0x4c]		/* extra */
	/* 600: rise = -1000; */
	adds	r5, r3, #0
.L08106570:
	/* 602: car->engineSpeed += rise; */
	ldr	r0, [r6, #0x54]
	adds	r0, r0, r5
	str	r0, [r6, #0x54]
	/* 603: if (car->engineSpeed > car->curveRange) */
	ldr	r5, .L081065CC		/* =0x46c */
	adds	r1, r6, r5
	ldr	r1, [r1]
	cmp	r0, r1
	ble	.L08106582
	/* 604: car->engineSpeed = car->curveRange; */
	str	r1, [r6, #0x54]
.L08106582:
	/* 605: if (car->engineSpeed < handling->idleSpeed) */
	ldr	r0, [r6, #0x54]
	ldr	r7, [sp, #0x30]		/* handling */
	ldr	r1, [r7, #0x68]
	cmp	r0, r1
	bge	.L0810658E
	/* 606: car->engineSpeed = handling->idleSpeed; */
	str	r1, [r6, #0x54]
.L0810658E:
	/* 607: if (car->revBoost > 0x1000) */
	movs	r0, #0x8f
	lsls	r0, r0, #3
	adds	r2, r6, r0
	ldr	r1, [r2]
	movs	r0, #0x80
	lsls	r0, r0, #5
	cmp	r1, r0
	ble	.L081065A4
	/* 608: car->revBoost -= 0x80; */
	adds	r0, r1, #0
	subs	r0, #0x80
	str	r0, [r2]
.L081065A4:

	/* The car's torque curve read at value: car_curves.c's Car_ReadCurve, inlined. */
	/* 326: static inline s32 ReadCurve(struct Entity *entity, s32 value) { */
	ldr	r7, [r6, #0x54]
	ldr	r1, [sp, #0x88]
	/* 328: struct CarState *car = entity->state; */
	ldr	r4, [r1]
	/* 329: s32 step = car->curveRange >> 3; */
	ldr	r2, .L081065CC		/* =0x46c */
	adds	r0, r4, r2
	ldr	r0, [r0]
	asrs	r5, r0, #3
	/* 330: s32 i = value / step; */
	adds	r0, r7, #0
	adds	r1, r5, #0
	bl	__divsi3
	adds	r2, r0, #0
	/* 333: if (i > CURVE_STEPS) */
	cmp	r2, #8
	ble	.L081065D0
	/* 334: return 0; */
	movs	r4, #0
	b	.L081065F4
.L081065C4:	.4byte	0x0000109A
.L081065C8:	.4byte	0xFFFFFC18
.L081065CC:	.4byte	0x0000046C
.L081065D0:
	/* 335: low = car->curve[i]; */
	lsls	r0, r2, #2
	ldr	r3, .L08106680		/* =0x47c */
	adds	r1, r4, r3
	adds	r0, r1, r0
	ldr	r4, [r0]
	/* 336: return low + ((car->curve[i + 1] - low) * (value - i * step)) / step; */
	adds	r0, r2, #1
	lsls	r0, r0, #2
	adds	r1, r1, r0
	ldr	r1, [r1]
	subs	r1, r1, r4
	adds	r0, r2, #0
	muls	r0, r5, r0
	subs	r0, r7, r0
	muls	r0, r1, r0
	adds	r1, r5, #0
	bl	__divsi3
	adds	r4, r4, r0
.L081065F4:
	/* 609: drive = ReadCurve(entity, car->engineSpeed) * car->revBoost; */
	movs	r5, #0x8f
	lsls	r5, r5, #3
	adds	r0, r6, r5
	ldr	r0, [r0]
	muls	r4, r0, r4
	/* 610: power = drive >> 12; */
	asrs	r5, r4, #0xc
	/* 611: if (car->engineSpeed == car->curveRange) */
	ldr	r7, .L08106684		/* =0x46c */
	adds	r0, r6, r7
	ldr	r7, [r6, #0x54]
	ldr	r0, [r0]
	cmp	r7, r0
	bne	.L0810660E
	/* 612: power = drive >> 13; */
	asrs	r5, r4, #0xd
.L0810660E:
	/* 613: if (car->nitrous) */
	ldr	r1, .L08106688		/* =0x4f1 */
	adds	r0, r6, r1
	ldrb	r0, [r0]
	cmp	r0, #0
	beq	.L08106622
	/* 614: power = power * car->nitrousPower >> 12; */
	ldr	r2, .L0810668C		/* =0x4ee */
	adds	r0, r6, r2
	ldrh	r0, [r0]
	muls	r0, r5, r0
	asrs	r5, r0, #0xc
.L08106622:
	/* 615: drive = ((((s64)(car->throttle * power) * ratio >> 15) * handling->driveFactor >>
	 * 15) * car->driveScale) >> 15; */
	ldr	r0, [r6, #0x30]
	muls	r0, r5, r0
	asrs	r1, r0, #0x1f
	ldr	r2, [sp, #0x38]		/* ratio */
	ldr	r3, [sp, #0x7c]
	bl	__muldi3
	lsls	r3, r1, #0x11
	lsrs	r2, r0, #0xf
	adds	r0, r3, #0
	orrs	r0, r2
	asrs	r1, r1, #0xf
	ldr	r3, [sp, #0x30]		/* handling */
	ldr	r4, [r3, #0x58]
	adds	r2, r4, #0
	asrs	r3, r4, #0x1f
	bl	__muldi3
	lsls	r3, r1, #0x11
	lsrs	r2, r0, #0xf
	adds	r0, r3, #0
	orrs	r0, r2
	asrs	r1, r1, #0xf
	movs	r4, #0x88
	lsls	r4, r4, #3
	adds	r2, r6, r4
	ldr	r4, [r2]
	adds	r2, r4, #0
	asrs	r3, r4, #0x1f
	bl	__muldi3
	lsls	r3, r1, #0x11
	lsrs	r2, r0, #0xf
	adds	r0, r3, #0
	orrs	r0, r2
	adds	r4, r0, #0
	/* 616: if (car->gear > GEAR_NEUTRAL) */
	ldr	r0, [r6, #0x58]
	cmp	r0, #1
	ble	.L08106690
	/* 617: drive -= car->engineBrake * car->engineSpeed; */
	movs	r5, #0x8e
	lsls	r5, r5, #3
	adds	r0, r6, r5
	ldr	r0, [r0]
	muls	r0, r7, r0
	subs	r4, r4, r0
	b	.L081066A0
	.2byte	0x0000			/* padding */
.L08106680:	.4byte	0x0000047C
.L08106684:	.4byte	0x0000046C
.L08106688:	.4byte	0x000004F1
.L0810668C:	.4byte	0x000004EE
.L08106690:
	/* 618: else if (car->gear <= GEAR_REVERSE) */
	cmp	r0, #0
	bgt	.L081066A0
	/* 619: drive += car->engineBrake * car->engineSpeed; */
	movs	r1, #0x8e
	lsls	r1, r1, #3
	adds	r0, r6, r1
	ldr	r0, [r0]
	muls	r0, r7, r0
	adds	r4, r4, r0
.L081066A0:
	/* 620: handbrake = BitTests_Match(buttons, pressed, ACT_HANDBRAKE); */
	ldr	r2, [sp, #0x70]
	lsrs	r0, r2, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #6
	bl	BitTests_Match
	/* 621: drive >>= 10; */
	asrs	r7, r4, #0xa
	/* 622: if (handbrake) */
	cmp	r0, #0
	beq	.L081066F0
	/* 624: for (i = 2; i < 4; i++) */
	movs	r5, #0
	movs	r4, #0xcc
	lsls	r4, r4, #2
	adds	r3, r6, r4
	movs	r0, #0xd0
	lsls	r0, r0, #2
	adds	r4, r6, r0
	movs	r2, #0xf1
	lsls	r2, r2, #2
	adds	r1, r6, r2
.L081066C6:
	/* 626: if (car->wheels[i].spin >= 0) */
	ldr	r2, [r3]
	cmp	r2, #0
	blt	.L081066DA
	/* 628: car->wheels[i].spin -= car->wheels[i].brakeForce << 2; */
	ldr	r0, [r4]
	lsls	r0, r0, #2
	subs	r0, r2, r0
	str	r0, [r3]
	/* 629: if (car->wheels[i].spin < 0) */
	cmp	r0, #0
	bge	.L081066E8
	/* 631: the block's end */
	b	.L081066E6
.L081066DA:
	/* 634: car->wheels[i].spin += car->wheels[i].brakeForce << 2; */
	ldr	r0, [r4]
	lsls	r0, r0, #2
	adds	r0, r2, r0
	str	r0, [r3]
	/* 635: if (car->wheels[i].spin > 0) */
	cmp	r0, #0
	ble	.L081066E8
.L081066E6:
	/* 636: car->wheels[i].spin = 0; */
	str	r5, [r3]
.L081066E8:
	/* 624: for (i = 2; i < 4; i++) */
	adds	r3, #0x94
	adds	r4, #0x94
	cmp	r3, r1
	ble	.L081066C6
.L081066F0:
	movs	r5, #0
	/* 640: power = drive + extra; */
	ldr	r3, [sp, #0x4c]		/* extra */
	adds	r4, r7, r3
	/* 641: for (i = 0; i < 4; i++) */
	movs	r2, #0
.L081066F8:
	/* 643: struct Wheel *wheel = &car->wheels[i]; */
	movs	r0, #0x94
	muls	r0, r5, r0
	movs	r7, #0xd2
	lsls	r7, r7, #1
	adds	r0, r0, r7
	adds	r3, r6, r0
	/* 645: wheel->spin += (wheel->driveShare >> 4) * power >> 8; */
	ldr	r0, [r3, #0x70]
	asrs	r0, r0, #4
	muls	r0, r4, r0
	asrs	r0, r0, #8
	ldr	r1, [r3, #0x64]
	adds	r1, r1, r0
	str	r1, [r3, #0x64]
	/* 646: if (car->braking > 0) */
	ldr	r0, [r6, #0x34]
	cmp	r0, #0
	ble	.L08106734
	/* 648: if (wheel->spin >= 0) */
	cmp	r1, #0
	blt	.L08106728
	/* 650: wheel->spin -= wheel->brakeForce; */
	ldr	r0, [r3, #0x74]
	subs	r0, r1, r0
	str	r0, [r3, #0x64]
	/* 651: if (wheel->spin < 0) */
	cmp	r0, #0
	bge	.L08106734
	/* 653: the block's end */
	b	.L08106732
.L08106728:
	/* 656: wheel->spin += wheel->brakeForce; */
	ldr	r0, [r3, #0x74]
	adds	r0, r1, r0
	str	r0, [r3, #0x64]
	/* 657: if (wheel->spin > 0) */
	cmp	r0, #0
	ble	.L08106734
.L08106732:
	/* 658: wheel->spin = 0; */
	str	r2, [r3, #0x64]
.L08106734:
	/* 641: for (i = 0; i < 4; i++) */
	adds	r5, #1
	cmp	r5, #3
	ble	.L081066F8
	/* 663: world->lastSector = entity->node; */
	mov	r1, r8
	ldrh	r0, [r1]
	ldr	r2, [sp, #0x60]
	strh	r0, [r2]
	/* 664: if ((entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z)) == NO_SECTOR) */
	ldrh	r1, [r1]
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	ldr	r3, [r3, #0x10]
	mov	r4, r9
	ldr	r0, [r4, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x28]		/* world */
	bl	World_FindSectorFrom
	mov	r5, r8
	strh	r0, [r5]
	lsls	r0, r0, #0x10
	ldr	r1, .L08106974		/* =0xffff0000 */
	cmp	r0, r1
	bne	.L08106768
	/* 666: entity->node = node; */
	add	r7, sp, #0x44
	ldrh	r7, [r7]
	strh	r7, [r5]
.L08106768:
	/* 667: gSkipGrounding = 1; */
	ldr	r1, .L08106978		/* =gSkipGrounding */
	movs	r0, #1
	str	r0, [r1]

	/* matching: the pull written first: the cartridge loads gBodyPull (0x08106770) before
	 * the body's mass (0x08106774) */
	/* 670: body->momentum.y += (gBodyPull * body->mass >> 12) * step >> 11; */
	ldr	r0, .L0810697C		/* =gBodyPull */
	ldr	r1, [r0]
	mov	r2, r10
	ldr	r0, [r2]
	muls	r0, r1, r0
	asrs	r0, r0, #0xc
	ldr	r3, [sp, #0x40]		/* step */
	adds	r1, r0, #0
	muls	r1, r3, r1
	asrs	r1, r1, #0xb
	ldr	r0, [r2, #0x34]
	adds	r0, r0, r1
	str	r0, [r2, #0x34]
	/* 671: Car_RunPhysics(world, entity, step); */
	ldr	r0, [sp, #0x28]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x40]		/* step */
	bl	Car_RunPhysics
	/* 672: if (body->orientation[1].y <= 0xF7F) */
	mov	r4, r10
	ldr	r1, [r4, #0x70]
	ldr	r0, .L08106980		/* =0xf7f */
	cmp	r1, r0
	bgt	.L081067DC
	/* 676: Math_CrossVector(&v, &body->orientation[1], &sMinusYAxis); */
	mov	r1, r10
	adds	r1, #0x6c
	ldr	r2, .L08106984		/* =sMinusYAxis */
	add	r0, sp, #4
	bl	Math_CrossVector
	/* 677: back = Math_DotVector(&v, &body->angularMomentum) * 0x1100 >> 12; */
	adds	r4, #0x48
	add	r0, sp, #4
	adds	r1, r4, #0
	bl	Math_DotVector
	lsls	r1, r0, #4
	adds	r1, r1, r0
	lsls	r1, r1, #8
	asrs	r5, r1, #0xc
	/* 678: if (body->orientation[1].y <= 0xDFF) */
	mov	r7, r10
	ldr	r1, [r7, #0x70]
	ldr	r0, .L08106988		/* =0xdff */
	cmp	r1, r0
	bgt	.L081067C8
	/* 679: back -= 0x4000; */
	ldr	r0, .L0810698C		/* =0xffffc000 */
	adds	r5, r5, r0
.L081067C8:
	/* 680: Math_ScaleVector(&v, &v, -back); */
	rsbs	r2, r5, #0
	add	r0, sp, #4
	adds	r1, r0, #0
	bl	Math_ScaleVector
	/* 681: Math_AddVector(&body->angularMomentum, &body->angularMomentum, &v); */
	adds	r0, r4, #0
	adds	r1, r4, #0
	add	r2, sp, #4
	bl	Math_AddVector
.L081067DC:
	/* 683: Car_MeetFollowingCars(world, entity, step); */
	ldr	r0, [sp, #0x28]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x40]		/* step */
	bl	Car_MeetFollowingCars
	/* 684: if (length <= 0x9F && !(car->flags & 1) && !BitTests_Match(buttons, pressed,
	 * ACT_ACCELERATE) && !BitTests_Match(buttons, pressed, ACT_BRAKE)) */
	ldr	r1, [sp, #0x3c]		/* length */
	cmp	r1, #0x9f
	bgt	.L08106862
	movs	r2, #0x8c
	lsls	r2, r2, #3
	adds	r0, r6, r2
	ldr	r0, [r0]
	movs	r1, #1
	ands	r0, r1
	cmp	r0, #0
	bne	.L08106862
	ldr	r3, [sp, #0x70]
	lsrs	r4, r3, #0x10
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #0
	bl	BitTests_Match
	cmp	r0, #0
	bne	.L08106862
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #1
	bl	BitTests_Match
	adds	r3, r0, #0
	cmp	r3, #0
	bne	.L08106862

	/* matching: the velocity cleared first: the cartridge's first copy of sZeroVector goes
	 * through the address kept at sp+120 (0x08106820), which holds the velocity's here */
	/* 690: body->velocity = sZeroVector; */
	ldr	r2, .L08106990		/* =sZeroVector */
	ldr	r1, [sp, #0x78]
	adds	r0, r2, #0
	ldm	r0!, {r4, r5, r7}
	stm	r1!, {r4, r5, r7}
	/* 691: body->momentum = sZeroVector; */
	ldr	r1, [sp, #0x80]
	adds	r0, r2, #0
	ldm	r0!, {r4, r5, r7}
	stm	r1!, {r4, r5, r7}
	/* 692: body->angularMomentum = sZeroVector; */
	mov	r1, r10
	adds	r1, #0x48
	adds	r0, r2, #0
	ldm	r0!, {r4, r5, r7}
	stm	r1!, {r4, r5, r7}
	/* 693: body->spin = sZeroVector; */
	mov	r0, r10
	adds	r0, #0x90
	ldm	r2!, {r1, r4, r5}
	stm	r0!, {r1, r4, r5}
	/* 694: car->wheels[0].spin = 0; */
	movs	r7, #0x82
	lsls	r7, r7, #2
	adds	r0, r6, r7
	str	r3, [r0]
	/* 695: car->wheels[1].spin = 0; */
	movs	r1, #0xa7
	lsls	r1, r1, #2
	adds	r0, r6, r1
	str	r3, [r0]
	/* 696: car->wheels[2].spin = 0; */
	movs	r2, #0xcc
	lsls	r2, r2, #2
	adds	r0, r6, r2
	str	r3, [r0]
	/* 697: car->wheels[3].spin = 0; */
	movs	r4, #0xf1
	lsls	r4, r4, #2
	adds	r0, r6, r4
	str	r3, [r0]
.L08106862:
	/* 699: car->flags &= 8; */
	movs	r5, #0x8c
	lsls	r5, r5, #3
	adds	r2, r6, r5
	ldr	r0, [r2]
	movs	r1, #8
	ands	r0, r1
	str	r0, [r2]
	/* 700: Car_HitWalls(world, entity, step); */
	ldr	r0, [sp, #0x28]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x40]		/* step */
	bl	Car_HitWalls
	/* 701: before = entity->place; */
	ldr	r1, [sp, #0x64]
	ldr	r0, [sp, #0x68]
	ldm	r0!, {r2, r3, r7}
	stm	r1!, {r2, r3, r7}
	/* 702: Body_Step(body, step); */
	mov	r0, r10
	ldr	r1, [sp, #0x40]		/* step */
	bl	Body_Step
	/* 703: Body_Step(body, step); */
	mov	r0, r10
	ldr	r1, [sp, #0x40]		/* step */
	bl	Body_Step
	/* 704: v.x = 0; */
	movs	r0, #0
	str	r0, [sp, #4]		/* v */
	/* 705: v.y = car->centreY; */
	ldr	r4, .L08106994		/* =0x454 */
	adds	r0, r6, r4
	ldr	r0, [r0]
	str	r0, [sp, #8]
	/* 706: v.z = car->centreZ; */
	subs	r5, #8
	adds	r0, r6, r5
	ldr	r0, [r0]
	str	r0, [sp, #0xc]
	/* 707: Math_MulVectorMatrix(&v, &v, (const s32 *)body->orientation); */
	add	r0, sp, #4
	adds	r1, r0, #0
	ldr	r2, [sp, #0x84]
	bl	Math_MulVectorMatrix
	/* 708: Math_SubVector(&entity->place, &body->position, &v); */
	mov	r5, r9
	adds	r5, #0xc
	adds	r0, r5, #0
	ldr	r1, [sp, #0x6c]
	add	r2, sp, #4
	bl	Math_SubVector
	/* 709: world->lastSector = entity->node; */
	mov	r7, r8
	ldrh	r0, [r7]
	ldr	r1, [sp, #0x60]
	strh	r0, [r1]
	/* 710: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r7]
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	ldr	r3, [r3, #0x10]
	mov	r4, r9
	ldr	r0, [r4, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x28]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r7]
	/* 711: if (entity->node != NO_SECTOR) */
	lsls	r0, r0, #0x10
	lsrs	r7, r0, #0x10
	ldr	r0, .L08106998		/* =0xffff */
	cmp	r7, r0
	beq	.L0810699C
	mov	r7, r8
	ldrh	r1, [r7]
	/* 713: if (entity->node != node && body->position.y - Ground_GetHeight(world,
	 * entity->node, body->position.x >> 8, body->position.z >> 8) > 0x8000) */
	ldr	r0, [sp, #0x44]		/* node */
	cmp	r1, r0
	bne	.L081068F2
	b	.L08106A16
.L081068F2:
	mov	r3, r10
	ldr	r2, [r3, #8]
	asrs	r2, r2, #8
	ldr	r3, [r3, #0x10]
	asrs	r3, r3, #8
	ldr	r0, [sp, #0x28]		/* world */
	bl	Ground_GetHeight
	mov	r4, r10
	ldr	r1, [r4, #0xc]
	subs	r1, r1, r0
	movs	r0, #0x80
	lsls	r0, r0, #8
	cmp	r1, r0
	bgt	.L08106912
	b	.L08106A16
.L08106912:
	/* 717: Math_SubVector(&move, &entity->place, &before); */
	add	r4, sp, #0x10
	adds	r0, r4, #0
	adds	r1, r5, #0
	ldr	r2, [sp, #0x64]
	bl	Math_SubVector
	/* 718: tries = 6; */
	movs	r5, #6
	/* 719: while (entity->node != node && tries != 0) */
	ldrh	r0, [r7]
	ldr	r7, [sp, #0x44]		/* node */
	cmp	r0, r7
	beq	.L081069FC
	mov	r4, r8
.L0810692A:
	/* 721: Math_ScaleVector(&move, &move, 0x800); */
	add	r0, sp, #0x10
	adds	r1, r0, #0
	movs	r2, #0x80
	lsls	r2, r2, #4
	bl	Math_ScaleVector
	/* 722: world->lastSector = node; */
	add	r0, sp, #0x44
	ldrh	r1, [r0]
	ldr	r0, [sp, #0x60]
	strh	r1, [r0]
	/* 723: entity->node = node; */
	add	r1, sp, #0x44
	ldrh	r1, [r1]
	strh	r1, [r4]
	/* 724: Math_AddVector(&entity->place, &move, &before); */
	ldr	r0, [sp, #0x68]
	add	r1, sp, #0x10
	ldr	r2, [sp, #0x64]
	bl	Math_AddVector
	/* 725: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r4]
	mov	r3, r9
	ldr	r2, [r3, #0xc]
	ldr	r3, [r3, #0x10]
	mov	r7, r9
	ldr	r0, [r7, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x28]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r4]
	/* 726: tries--; */
	subs	r5, #1
	ldrh	r0, [r4]
	/* 727: the block's end */
	ldr	r1, [sp, #0x44]		/* node */
	cmp	r0, r1
	beq	.L081069FC
	cmp	r5, #0
	bne	.L0810692A
	/* 728: goto moved; */
	b	.L081069FC
.L08106974:	.4byte	0xFFFF0000
.L08106978:	.4byte	gSkipGrounding
.L0810697C:	.4byte	gBodyPull
.L08106980:	.4byte	0x00000F7F
.L08106984:	.4byte	sMinusYAxis
.L08106988:	.4byte	0x00000DFF
.L0810698C:	.4byte	0xFFFFC000
.L08106990:	.4byte	sZeroVector
.L08106994:	.4byte	0x00000454
.L08106998:	.4byte	0x0000FFFF
.L0810699C:
	/* 733: Math_SubVector(&move, &entity->place, &before); */
	add	r4, sp, #0x10
	adds	r0, r4, #0
	adds	r1, r5, #0
	ldr	r2, [sp, #0x64]
	bl	Math_SubVector
	/* 734: tries = 6; */
	movs	r5, #6
	/* 735: while (entity->node == NO_SECTOR && tries != 0) */
	mov	r1, r8
	ldrh	r0, [r1]
	cmp	r0, r7
	bne	.L081069FC
	mov	r4, r8
.L081069B4:
	/* 737: Math_ScaleVector(&move, &move, 0x800); */
	add	r0, sp, #0x10
	adds	r1, r0, #0
	movs	r2, #0x80
	lsls	r2, r2, #4
	bl	Math_ScaleVector
	/* 738: world->lastSector = node; */
	add	r2, sp, #0x44
	ldrh	r3, [r2]
	ldr	r2, [sp, #0x60]
	strh	r3, [r2]
	/* 739: entity->node = node; */
	add	r3, sp, #0x44
	ldrh	r3, [r3]
	strh	r3, [r4]
	/* 740: Math_AddVector(&entity->place, &move, &before); */
	ldr	r0, [sp, #0x68]
	add	r1, sp, #0x10
	ldr	r2, [sp, #0x64]
	bl	Math_AddVector
	/* 741: entity->node = World_FindSectorFrom(world, entity->node, entity->place.x,
	 * entity->place.y, entity->place.z); */
	ldrh	r1, [r4]
	mov	r7, r9
	ldr	r2, [r7, #0xc]
	ldr	r3, [r7, #0x10]
	ldr	r0, [r7, #0x14]
	str	r0, [sp]
	ldr	r0, [sp, #0x28]		/* world */
	bl	World_FindSectorFrom
	strh	r0, [r4]
	/* 742: tries--; */
	subs	r5, #1
	/* 743: the block's end */
	lsls	r0, r0, #0x10
	lsrs	r0, r0, #0x10
	ldr	r1, .L08106AC0		/* =0xffff */
	cmp	r0, r1
	bne	.L081069FC
	cmp	r5, #0
	bne	.L081069B4
.L081069FC:
	/* 745: Math_AddVector(&body->position, &entity->place, &v); */
	ldr	r0, [sp, #0x6c]
	ldr	r1, [sp, #0x68]
	add	r2, sp, #4
	bl	Math_AddVector
	/* 746: if (entity->node == NO_SECTOR) */
	mov	r2, r8
	ldrh	r1, [r2]
	ldr	r0, .L08106AC0		/* =0xffff */
	cmp	r1, r0
	bne	.L08106A16
	/* 747: entity->node = node; */
	add	r3, sp, #0x44
	ldrh	r3, [r3]
	strh	r3, [r2]
.L08106A16:
	/* 753: Math_ScaleVector(&v, &v, (slow * slow >> 16) * handling->drag >> 6);    (not the velocity) */
	ldr	r4, [sp, #0x74]
	adds	r0, r4, #0
	muls	r0, r4, r0
	ldr	r5, [sp, #0x30]		/* handling */
	movs	r7, #0x8e
	lsls	r7, r7, #1
	adds	r1, r5, r7
	asrs	r0, r0, #0x10
	ldr	r1, [r1]
	adds	r2, r1, #0
	muls	r2, r0, r2
	asrs	r2, r2, #6
	add	r0, sp, #4
	adds	r1, r0, #0
	bl	Math_ScaleVector
	/* 755: Math_SubVector(&body->velocity, &body->velocity, &v); */
	ldr	r0, [sp, #0x80]
	adds	r1, r0, #0
	add	r2, sp, #4
	bl	Math_SubVector
	/* 756: Math_ScaleVector(&body->momentum, &body->velocity, body->mass); */
	mov	r0, r10
	ldr	r2, [r0]
	ldr	r0, [sp, #0x78]
	ldr	r1, [sp, #0x80]
	bl	Math_ScaleVector
	/* 757: car->wheelAngle += along; */
	ldr	r1, [sp, #0x5c]
	ldr	r0, [r1]
	ldr	r2, [sp, #0x34]		/* along */
	adds	r0, r0, r2
	str	r0, [r1]
	/* 758: if (entity->number == gPlayerIndex) */
	mov	r3, r9
	ldrh	r1, [r3]
	ldr	r4, .L08106AC4		/* =gPlayerIndex */
	ldr	r0, [r4]
	cmp	r1, r0
	bne	.L08106A68
	/* 759: gPlayerTilt = 0; */
	ldr	r1, .L08106AC8		/* =gPlayerTilt */
	movs	r0, #0
	str	r0, [r1]
.L08106A68:
	/* 760: car->heading = Math_ArcTangent(car->body.orientation[2].x >> 4,
	 * car->body.orientation[2].z >> 4); */
	movs	r5, #0xac
	lsls	r5, r5, #1
	adds	r0, r6, r5
	ldr	r0, [r0]
	asrs	r0, r0, #4
	movs	r7, #0xb0
	lsls	r7, r7, #1
	adds	r1, r6, r7
	ldr	r1, [r1]
	asrs	r1, r1, #4
	bl	Math_ArcTangent
	asrs	r1, r0, #0x1f
	str	r0, [r6]
	str	r1, [r6, #4]
	/* 761: entity->heading = car->heading * 2608 >> 4; */
	ldr	r2, .L08106ACC		/* =0xa30 */
	ldr	r3, .L08106AD0		/* =0x0 */
	bl	__muldi3
	lsls	r3, r1, #0x1c
	lsrs	r2, r0, #4
	adds	r0, r3, #0
	orrs	r0, r2
	mov	r2, r9
	str	r0, [r2, #0x2c]
	/* 762: entity->heading = car->heading << 8; */
	ldr	r0, [r6]
	lsls	r0, r0, #8
	str	r0, [r2, #0x2c]
	/* 763: if (Race_IsDrift()) */
	bl	Race_IsDrift
	cmp	r0, #0
	beq	.L08106AAC
	/* 764: slipLimit = 0x22551; */
	ldr	r3, .L08106AD4		/* =0x22551 */
	str	r3, [sp, #0x54]		/* slipLimit */
.L08106AAC:
	/* 765: if (entity->number == gPlayerIndex) */
	mov	r5, r9
	ldrh	r1, [r5]
	ldr	r0, [r4]
	cmp	r1, r0
	bne	.L08106B0C
	/* 767: s32 engine = car->engineSpeed; */
	ldr	r1, [r6, #0x54]
	/* 769: if (engine < 0) */
	cmp	r1, #0
	bge	.L08106AD8
	/* 770: engine = 0; */
	movs	r1, #0
	b	.L08106AE4
.L08106AC0:	.4byte	0x0000FFFF
.L08106AC4:	.4byte	gPlayerIndex
.L08106AC8:	.4byte	gPlayerTilt
.L08106ACC:	.4byte	0x00000A30
.L08106AD0:	.4byte	0x00000000
.L08106AD4:	.4byte	0x00022551
.L08106AD8:
	/* 771: else if (engine > car->curveRange) */
	ldr	r7, .L08106B9C		/* =0x46c */
	adds	r0, r6, r7
	ldr	r0, [r0]
	cmp	r1, r0
	ble	.L08106AE4
	/* 772: engine = car->curveRange; */
	adds	r1, r0, #0
.L08106AE4:
	/* 773: engine = engine * 700 / car->curveRange + 400; */
	movs	r0, #0xaf
	lsls	r0, r0, #2
	muls	r0, r1, r0
	ldr	r2, .L08106B9C		/* =0x46c */
	adds	r1, r6, r2
	ldr	r1, [r1]
	bl	__divsi3
	movs	r3, #0xc8
	lsls	r3, r3, #1
	adds	r1, r0, r3
	/* 774: Sound_SetEffectRate(gContext->engineSound, engine); */
	ldr	r0, .L08106BA0		/* =gContext */
	ldr	r0, [r0]
	ldr	r4, .L08106BA4		/* =0x373 */
	adds	r0, r0, r4
	ldrb	r0, [r0]
	lsls	r0, r0, #0x18
	asrs	r0, r0, #0x18
	bl	Sound_SetEffectRate
.L08106B0C:
	/* 776: if ((car->wheels[0].slip + car->wheels[1].slip + car->wheels[2].slip +
	 * car->wheels[3].slip) >> 2 > slipLimit) */
	movs	r5, #0x88
	lsls	r5, r5, #2
	adds	r0, r6, r5
	movs	r7, #0xad
	lsls	r7, r7, #2
	adds	r1, r6, r7
	ldr	r0, [r0]
	ldr	r1, [r1]
	adds	r0, r0, r1
	movs	r2, #0xd2
	lsls	r2, r2, #2
	adds	r1, r6, r2
	ldr	r1, [r1]
	adds	r0, r0, r1
	movs	r3, #0xf7
	lsls	r3, r3, #2
	adds	r1, r6, r3
	ldr	r1, [r1]
	adds	r0, r0, r1
	asrs	r0, r0, #2
	ldr	r4, [sp, #0x54]		/* slipLimit */
	cmp	r0, r4
	ble	.L08106BB4
	/* 778: gContext->raceRubber++; */
	ldr	r0, .L08106BA0		/* =gContext */
	ldr	r2, [r0]
	adds	r5, #0xd8
	adds	r1, r2, r5
	ldr	r0, [r1]
	adds	r0, #1
	str	r0, [r1]
	/* 779: gContext->stats[STAT_RUBBER] = gContext->raceRubber >> 6; */
	asrs	r0, r0, #6
	ldr	r7, .L08106BA8		/* =0x766 */
	adds	r1, r2, r7
	strh	r0, [r1]
	/* 780: if (gContext->burningRubber[entity->number] == 0) */
	mov	r1, r9
	ldrh	r0, [r1]
	lsls	r0, r0, #2
	subs	r3, #0x30
	adds	r2, r2, r3
	adds	r2, r2, r0
	ldr	r0, [r2]
	cmp	r0, #0
	bne	.L08106B78
	/* 782: gContext->burningRubber[entity->number] = 1; */
	movs	r0, #1
	str	r0, [r2]
	/* 783: if (entity->number == gPlayerIndex) */
	ldrh	r1, [r1]
	ldr	r0, .L08106BAC		/* =gPlayerIndex */
	ldr	r0, [r0]
	cmp	r1, r0
	bne	.L08106BDA
	/* 784: Sound_PlayEvent(0x10, 1); */
	movs	r0, #0x10
	movs	r1, #1
	bl	Sound_PlayEvent
.L08106B78:
	/* 786: if (entity->number == gPlayerIndex) */
	mov	r4, r9
	ldrh	r0, [r4]
	ldr	r1, .L08106BAC		/* =gPlayerIndex */
	ldr	r1, [r1]
	cmp	r0, r1
	bne	.L08106BDA
	/* 787: Sound_SetEffectRate(0x10, car->speed / 5000 + 2000); */
	ldr	r0, [r6, #0x5c]
	ldr	r1, .L08106BB0		/* =0x1388 */
	bl	__divsi3
	adds	r1, r0, #0
	movs	r5, #0xfa
	lsls	r5, r5, #3
	adds	r1, r1, r5
	movs	r0, #0x10
	bl	Sound_SetEffectRate
	/* 788: the block's end */
	b	.L08106BDA
.L08106B9C:	.4byte	0x0000046C
.L08106BA0:	.4byte	gContext
.L08106BA4:	.4byte	0x00000373
.L08106BA8:	.4byte	0x00000766
.L08106BAC:	.4byte	gPlayerIndex
.L08106BB0:	.4byte	0x00001388
.L08106BB4:
	/* 791: gContext->burningRubber[entity->number] = 0; */
	ldr	r0, .L08106D2C		/* =gContext */
	ldr	r1, [r0]
	mov	r7, r9
	ldrh	r0, [r7]
	lsls	r0, r0, #2
	movs	r2, #0xeb
	lsls	r2, r2, #2
	adds	r1, r1, r2
	adds	r1, r1, r0
	movs	r0, #0
	str	r0, [r1]
	/* 792: if (entity->number == gPlayerIndex) */
	ldrh	r1, [r7]
	ldr	r0, .L08106D30		/* =gPlayerIndex */
	ldr	r0, [r0]
	cmp	r1, r0
	bne	.L08106BDA
	/* 793: Sound_StopEffect(0x10); */
	movs	r0, #0x10
	bl	Sound_StopEffect
.L08106BDA:
	/* 796: if (Race_IsDrag()) */
	bl	Race_IsDrag
	cmp	r0, #0
	bne	.L08106BE4
	b	.L08106D48
.L08106BE4:

	/* matching: each gear block has a `gear` of its own; one variable for the four blocks
	 * gives 120 instructions apart, against 119 */
	/* 800: if (BitTests_Match(buttons, pressed, ACT_GEAR_DOWN)) */
	ldr	r3, [sp, #0x70]
	lsrs	r0, r3, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #4
	bl	BitTests_Match
	cmp	r0, #0
	beq	.L08106C40
	/* 802: s32 gear = car->gear - 1; */
	ldr	r1, [r6, #0x58]
	subs	r3, r1, #1
	/* 804: if (gear < 0) */
	cmp	r3, #0
	bge	.L08106BFE
	/* 805: gear = 0; */
	movs	r3, #0
.L08106BFE:
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L08106D34		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08106C40
	/* 313: if (car->gear != gear) */
	cmp	r1, r3
	beq	.L08106C3E
	/* 315: if (car == gShownScreen.entities[gPlayerInde ... */
	ldr	r1, .L08106D38		/* =gShownScreen */
	ldr	r0, .L08106D30		/* =gPlayerIndex */
	ldr	r2, [r0]
	ldr	r1, [r1, #0x3c]
	movs	r0, #0xa4
	muls	r0, r2, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08106C36
	/* 317: gContext->playerShifted = 1; */
	ldr	r0, .L08106D2C		/* =gContext */
	ldr	r2, [r0]
	movs	r4, #0xd9
	lsls	r4, r4, #2
	adds	r0, r2, r4
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r5, #0xda
	lsls	r5, r5, #2
	adds	r0, r2, r5
	str	r1, [r0]
.L08106C36:
	/* 320: car->flameB = 0; */
	ldr	r7, .L08106D3C		/* =0x44c */
	adds	r1, r6, r7
	movs	r0, #0
	strh	r0, [r1]
.L08106C3E:
	/* 322: car->gear = gear; */
	str	r3, [r6, #0x58]
.L08106C40:
	/* 808: if (BitTests_Match(buttons, pressed, ACT_GEAR_UP)) */
	ldr	r1, [sp, #0x70]
	lsrs	r0, r1, #0x10
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #5
	bl	BitTests_Match
	cmp	r0, #0
	bne	.L08106C52
	b	.L08106E30
.L08106C52:
	/* 810: s32 gear = car->gear + 1; */
	ldr	r1, [r6, #0x58]
	adds	r4, r1, #1
	/* 812: if (gear <= handling->gears) */
	ldr	r2, [sp, #0x30]		/* handling */
	ldr	r0, [r2, #0x54]
	cmp	r4, r0
	ble	.L08106C60
	b	.L08106E30
.L08106C60:
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L08106D34		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08106CA2
	/* 313: if (car->gear != gear) */
	cmp	r1, r4
	beq	.L08106CA0
	/* 315: if (car == gShownScreen.entities[gPlayerInde ... */
	ldr	r1, .L08106D38		/* =gShownScreen */
	ldr	r0, .L08106D30		/* =gPlayerIndex */
	ldr	r2, [r0]
	ldr	r1, [r1, #0x3c]
	movs	r0, #0xa4
	muls	r0, r2, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08106C98
	/* 317: gContext->playerShifted = 1; */
	ldr	r0, .L08106D2C		/* =gContext */
	ldr	r2, [r0]
	movs	r3, #0xd9
	lsls	r3, r3, #2
	adds	r0, r2, r3
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r5, #0xda
	lsls	r5, r5, #2
	adds	r0, r2, r5
	str	r1, [r0]
.L08106C98:
	/* 320: car->flameB = 0; */
	ldr	r7, .L08106D3C		/* =0x44c */
	adds	r1, r6, r7
	movs	r0, #0
	strh	r0, [r1]
.L08106CA0:
	/* 322: car->gear = gear; */
	str	r4, [r6, #0x58]
.L08106CA2:
	/* 817: shift = Car_GetShiftHint(world, entity, transmission); */
	ldr	r0, [sp, #0x28]		/* world */
	mov	r1, r9
	ldr	r2, [sp, #0x2c]		/* transmission */
	bl	Car_GetShiftHint
	adds	r5, r0, #0
	/* 818: if (shift == -1) */
	movs	r0, #1
	rsbs	r0, r0, #0
	cmp	r5, r0
	bne	.L08106D0E
	/* 820: car->driveScale = 0xCCC; */
	movs	r0, #0x88
	lsls	r0, r0, #3
	adds	r1, r6, r0
	ldr	r0, .L08106D40		/* =0xccc */
	str	r0, [r1]
	/* 821: car->driveTimer = 150; */
	ldr	r2, .L08106D44		/* =0x444 */
	adds	r1, r6, r2
	movs	r0, #0x96
	str	r0, [r1]
	/* 309: static inline void SetGear(struct CarState * ... */
	subs	r3, r4, #1
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L08106D34		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08106D0E
	/* 313: if (car->gear != gear) */
	ldr	r0, [r6, #0x58]
	cmp	r0, r3
	beq	.L08106D0C
	/* 315: if (car == gShownScreen.entities[gPlayerInde ... */
	ldr	r1, .L08106D38		/* =gShownScreen */
	ldr	r0, .L08106D30		/* =gPlayerIndex */
	ldr	r2, [r0]
	ldr	r1, [r1, #0x3c]
	movs	r0, #0xa4
	muls	r0, r2, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08106D04
	/* 317: gContext->playerShifted = 1; */
	ldr	r0, .L08106D2C		/* =gContext */
	ldr	r2, [r0]
	movs	r4, #0xd9
	lsls	r4, r4, #2
	adds	r0, r2, r4
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r7, #0xda
	lsls	r7, r7, #2
	adds	r0, r2, r7
	str	r1, [r0]
.L08106D04:
	/* 320: car->flameB = 0; */
	ldr	r0, .L08106D3C		/* =0x44c */
	adds	r1, r6, r0
	movs	r0, #0
	strh	r0, [r1]
.L08106D0C:
	/* 322: car->gear = gear; */
	str	r3, [r6, #0x58]
.L08106D0E:
	/* 824: if (shift == 1) */
	cmp	r5, #1
	beq	.L08106D14
	b	.L08106E30
.L08106D14:
	/* 826: car->driveScale = 0xC000; */
	movs	r2, #0x88
	lsls	r2, r2, #3
	adds	r1, r6, r2
	movs	r0, #0xc0
	lsls	r0, r0, #8
	str	r0, [r1]
	/* 827: car->driveTimer = 300; */
	ldr	r3, .L08106D44		/* =0x444 */
	adds	r1, r6, r3
	movs	r0, #0x96
	lsls	r0, r0, #1
	str	r0, [r1]
	/* 831: the block's end */
	b	.L08106E30
.L08106D2C:	.4byte	gContext
.L08106D30:	.4byte	gPlayerIndex
.L08106D34:	.4byte	gRacePhase
.L08106D38:	.4byte	gShownScreen
.L08106D3C:	.4byte	0x0000044C
.L08106D40:	.4byte	0x00000CCC
.L08106D44:	.4byte	0x00000444
.L08106D48:
	/* 832: else if (automatic) */
	ldr	r4, [sp, #0x50]		/* automatic */
	cmp	r4, #0
	beq	.L08106D5E
	/* 834: if (car->gear != GEAR_REVERSE) */
	ldr	r0, [r6, #0x58]
	cmp	r0, #0
	beq	.L08106E30
	/* 835: Gearbox_Shift(world, entity); */
	ldr	r0, [sp, #0x28]		/* world */
	mov	r1, r9
	bl	Gearbox_Shift
	/* 836: the block's end */
	b	.L08106E30
.L08106D5E:
	/* 837: else if (BitTests_Match(buttons, pressed, ACT_GEAR_DOWN)) */
	ldr	r5, [sp, #0x70]
	lsrs	r4, r5, #0x10
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #4
	bl	BitTests_Match
	adds	r5, r0, #0
	cmp	r5, #0
	beq	.L08106DD4
	/* 839: s32 gear = car->gear - 1; */
	ldr	r1, [r6, #0x58]
	subs	r3, r1, #1
	/* 841: if (gear < 0) */
	cmp	r3, #0
	bge	.L08106D7C
	/* 842: gear = 0; */
	movs	r3, #0
.L08106D7C:
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L08106DC0		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08106E30
	/* 313: if (car->gear != gear) */
	cmp	r1, r3
	beq	.L08106E2E
	/* 315: if (car == gShownScreen.entities[gPlayerInde ... */
	ldr	r1, .L08106DC4		/* =gShownScreen */
	ldr	r0, .L08106DC8		/* =gPlayerIndex */
	ldr	r2, [r0]
	ldr	r1, [r1, #0x3c]
	movs	r0, #0xa4
	muls	r0, r2, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08106DB4
	/* 317: gContext->playerShifted = 1; */
	ldr	r0, .L08106DCC		/* =gContext */
	ldr	r2, [r0]
	movs	r7, #0xd9
	lsls	r7, r7, #2
	adds	r0, r2, r7
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r4, #0xda
	lsls	r4, r4, #2
	adds	r0, r2, r4
	str	r1, [r0]
.L08106DB4:
	/* 320: car->flameB = 0; */
	ldr	r5, .L08106DD0		/* =0x44c */
	adds	r0, r6, r5
	add	r7, sp, #0x50
	ldrh	r7, [r7]
	strh	r7, [r0]
	/* 844: the block's end */
	b	.L08106E2E
.L08106DC0:	.4byte	gRacePhase
.L08106DC4:	.4byte	gShownScreen
.L08106DC8:	.4byte	gPlayerIndex
.L08106DCC:	.4byte	gContext
.L08106DD0:	.4byte	0x0000044C
.L08106DD4:
	/* 845: else if (BitTests_Match(buttons, pressed, ACT_GEAR_UP)) */
	adds	r0, r4, #0
	ldr	r1, [sp, #0x58]		/* pressed */
	movs	r2, #5
	bl	BitTests_Match
	cmp	r0, #0
	beq	.L08106E30
	/* 847: s32 gear = car->gear + 1; */
	ldr	r1, [r6, #0x58]
	adds	r3, r1, #1
	/* 849: if (gear > handling->gears) */
	ldr	r2, [sp, #0x30]		/* handling */
	ldr	r0, [r2, #0x54]
	cmp	r3, r0
	ble	.L08106DF0
	/* 850: gear = handling->gears; */
	adds	r3, r0, #0
.L08106DF0:
	/* 311: if (gRacePhase == SCREEN_RESULTS) */
	ldr	r0, .L08106E44		/* =gRacePhase */
	ldr	r0, [r0]
	cmp	r0, #0xb
	beq	.L08106E30
	/* 313: if (car->gear != gear) */
	cmp	r1, r3
	beq	.L08106E2E
	/* 315: if (car == gShownScreen.entities[gPlayerInde ... */
	ldr	r1, .L08106E48		/* =gShownScreen */
	ldr	r0, .L08106E4C		/* =gPlayerIndex */
	ldr	r2, [r0]
	ldr	r1, [r1, #0x3c]
	movs	r0, #0xa4
	muls	r0, r2, r0
	adds	r0, r0, r1
	adds	r0, #0x8c
	ldr	r0, [r0]
	cmp	r6, r0
	bne	.L08106E28
	/* 317: gContext->playerShifted = 1; */
	ldr	r0, .L08106E50		/* =gContext */
	ldr	r2, [r0]
	movs	r4, #0xd9
	lsls	r4, r4, #2
	adds	r0, r2, r4
	movs	r1, #1
	str	r1, [r0]
	/* 318: gContext->playerChangedGear = 1; */
	movs	r7, #0xda
	lsls	r7, r7, #2
	adds	r0, r2, r7
	str	r1, [r0]
.L08106E28:
	/* 320: car->flameB = 0; */
	ldr	r1, .L08106E54		/* =0x44c */
	adds	r0, r6, r1
	strh	r5, [r0]
.L08106E2E:
	/* 322: car->gear = gear; */
	str	r3, [r6, #0x58]
.L08106E30:
	/* 853: return 1; */
	movs	r0, #1
	/* 854: the function's end */
	add	sp, #0x8c
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r1}
	bx	r1
	.2byte	0x0000			/* padding */
.L08106E44:	.4byte	gRacePhase
.L08106E48:	.4byte	gShownScreen
.L08106E4C:	.4byte	gPlayerIndex
.L08106E50:	.4byte	gContext
.L08106E54:	.4byte	0x0000044C
	.size	PlayerCar_Drive, .-PlayerCar_Drive
