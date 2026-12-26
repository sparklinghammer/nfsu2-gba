/* rom:0x103BFC..0x103EC4 -- a race's four cars set up in the world's first four entities.
 *
 * Arguments: r0 the world, r1 unused, r2 (onlyPlayer) set to fill the player's entity alone, r3
 * (linkCar) set to dress the player in the link's car. No answer. Called when a race's scene
 * opens, and by the garage.
 *
 * The player's car wears its own atlas (Car_SetUp) and its spoiler, unless the link is up; the
 * opponents take three records of sOpponents in a row, the first picked at random. Each slot's
 * kind goes to gRaceResults, its type says player, opponent or empty, and the neons are loaded
 * last.
 *
 * What the C does not give back is the atlas's address, which the cartridge makes at the top of
 * each turn (0x08103CAC) and agbcc folds into its walk over the entities.
 *
 * Kept in assembly: no C that gives these bytes is known. The C beside the instructions is
 * docs/attempts/race_setup_08103BFC.c, the whole routine; the number before a statement is its
 * line there. Written by scripts/annotate_assembly.py; this comment by hand. */

/* Where the values live, those the C reading settles (its names; a register serves
 * several in turn):
 *   r0            flags
 *   r1            record
 *   r6            slot
 *   r9            i
 *   r10           results
 *   [sp, #0x0]    world
 *   [sp, #0x4]    onlyPlayer
 *   [sp, #0x8]    linkCar
 *   [sp, #0xC]    dressed
 *   [sp, #0x10]   group */

	.syntax unified
	.text
	.thumb
	.global Race_SetUpCars
	.type	Race_SetUpCars, %function
	.thumb_func
Race_SetUpCars:

	/* rom:0x103BFC -- the race's cars set up in world's first four slots: the player's car
	 * dressed and its atlas worn, the opponents a run of three records picked at random.
	 * With onlyPlayer set, the player's slot alone; with linkCar set, the player wears the
	 * link's car. */
	/* 373: void Race_SetUpCars(struct RaceWorld *world, s32 unused, bool32 onlyPlayer,
	 * bool32 linkCar) { */
	push	{r4, r5, r6, r7, lr}
	mov	r7, r10
	mov	r6, r9
	mov	r5, r8
	push	{r5, r6, r7}
	sub	sp, #0x14
	str	r0, [sp]		/* world */
	str	r2, [sp, #4]		/* onlyPlayer */
	str	r3, [sp, #8]		/* linkCar */
	/* 385: Random_Seed(gFrameCount); */
	ldr	r0, .L08103C3C		/* =gFrameCount */
	ldr	r0, [r0]
	bl	Random_Seed
	/* 386: group = Random_Next() % GROUPS * 3; */
	bl	Random_Next
	movs	r1, #6
	bl	__umodsi3
	lsls	r1, r0, #1
	adds	r1, r1, r0
	str	r1, [sp, #0x10]		/* group */
	/* 387: if (Race_IsLinked() || gLinkMode) */
	bl	Race_IsLinked
	cmp	r0, #0
	bne	.L08103C36
	ldr	r0, .L08103C40		/* =gLinkMode */
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L08103C44
.L08103C36:
	/* 388: dressed = FALSE; */
	movs	r0, #0
	b	.L08103C4C
	.2byte	0x0000			/* padding */
.L08103C3C:	.4byte	gFrameCount
.L08103C40:	.4byte	gLinkMode
.L08103C44:
	/* 390: dressed = Car_SetUp(world, 0); */
	ldr	r0, [sp]		/* world */
	movs	r1, #0
	bl	Car_SetUp
.L08103C4C:
	str	r0, [sp, #0xc]		/* dressed */
	/* 363: for (i = 0; i < PLAYERS; i++) */
	movs	r4, #0
	ldr	r6, .L08103D18		/* =sCarModels */
	movs	r5, #0xd0
.L08103C54:
	/* 364: Palette_CopyToShadow(PAINT_FIRST + i * 16,
	 * &sPaintColours[(sCarModels[gPlayerCars[i]].paintRow << 8) + (gPlayerPaints[i] << 4)],
	 * 16); */
	ldr	r7, .L08103D1C		/* =gPlayerCars */
	adds	r0, r4, r7
	movs	r1, #0
	ldrsb	r1, [r0, r1]
	movs	r0, #0x4c
	muls	r0, r1, r0
	adds	r0, r0, r6
	movs	r2, #0xa
	ldrsh	r1, [r0, r2]
	lsls	r1, r1, #8
	ldr	r0, .L08103D20		/* =gPlayerPaints */
	adds	r0, r4, r0
	ldrb	r0, [r0]
	lsls	r0, r0, #0x18
	asrs	r0, r0, #0x18
	lsls	r0, r0, #4
	adds	r1, r1, r0
	lsls	r1, r1, #1
	ldr	r0, .L08103D24		/* =sPaintColours */
	adds	r1, r1, r0
	adds	r0, r5, #0
	movs	r2, #0x10
	bl	Palette_CopyToShadow
	/* 363: for (i = 0; i < PLAYERS; i++) */
	adds	r5, #0x10
	adds	r4, #1
	cmp	r4, #0
	ble	.L08103C54
	/* 392: for (slot = world->entities, i = 0, results = gRaceResults; i < SLOTS; slot++,
	 * results++, i++) */
	ldr	r0, [sp]		/* world */
	ldr	r6, [r0, #0x3c]
	movs	r1, #0
	mov	r9, r1
	ldr	r2, .L08103D28		/* =sOpponents */
	mov	r8, r2
	adds	r3, r6, #0
	adds	r3, #0xa
	adds	r5, r6, #0
	adds	r5, #0x48
	ldr	r0, .L08103D2C		/* =gRaceResults */
	mov	r10, r0
	ldr	r7, .L08103D1C		/* =gPlayerCars */
	movs	r1, #0x89
	adds	r1, r1, r6
	mov	r12, r1
.L08103CAC:
	adds	r2, r6, #0
	adds	r2, #0x84
	/* 402: if (onlyPlayer && i != gPlayerIndex) */
	adds	r4, r6, #0
	adds	r4, #0x89
	ldr	r0, [sp, #4]		/* onlyPlayer */
	cmp	r0, #0
	beq	.L08103CC4
	ldr	r1, .L08103D30		/* =gPlayerIndex */
	ldr	r0, [r1]
	cmp	r9, r0
	beq	.L08103CC4
	b	.L08103E92
.L08103CC4:
	/* 404: if (results[SLOTS * 3] != EMPTY_SLOT) */
	mov	r1, r10
	ldrb	r0, [r1, #0xc]
	cmp	r0, #0xff
	bne	.L08103CCE
	b	.L08103E88
.L08103CCE:
	/* 406: slot->atlas = NULL; */
	movs	r0, #0
	str	r0, [r5, #0x3c]
	/* 407: slot->flags &= ~SLOT_ATLAS; */
	ldrh	r0, [r3]
	ldr	r1, .L08103D34		/* =0xfff7 */
	ands	r1, r0
	strh	r1, [r3]
	/* 408: if (i == gPlayerIndex) */
	ldr	r1, .L08103D30		/* =gPlayerIndex */
	ldr	r0, [r1]
	cmp	r9, r0
	beq	.L08103CE4
	b	.L08103DF8
.L08103CE4:
	/* 410: if (linkCar) */
	ldr	r0, [sp, #8]		/* linkCar */
	cmp	r0, #0
	beq	.L08103D3C
	/* 412: slot->car = sOpponents[gLinkCarChoice].car; */
	ldr	r2, .L08103D38		/* =gLinkCarChoice */
	ldr	r1, [r2]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r0, [r0, #4]
	mov	r1, r12
	strb	r0, [r1]
	/* 413: slot->mesh = sOpponents[gLinkCarChoice].mesh; */
	ldr	r1, [r2]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r1, [r0, #2]
	strh	r1, [r3, #0x2c]
	/* 414: slot->page = sOpponents[gLinkCarChoice].page; */
	ldrh	r0, [r0]
	strh	r0, [r3, #0x3e]
	/* 415: slot->flags |= SLOT_PAGE; */
	ldrh	r0, [r3]
	movs	r2, #2
	orrs	r0, r2
	/* 416: the block's end */
	b	.L08103E58
	.2byte	0x0000			/* padding */
.L08103D18:	.4byte	sCarModels
.L08103D1C:	.4byte	gPlayerCars
.L08103D20:	.4byte	gPlayerPaints
.L08103D24:	.4byte	sPaintColours
.L08103D28:	.4byte	sOpponents
.L08103D2C:	.4byte	gRaceResults
.L08103D30:	.4byte	gPlayerIndex
.L08103D34:	.4byte	0x0000FFF7
.L08103D38:	.4byte	gLinkCarChoice
.L08103D3C:
	/* 417: else if (gLinkMode) */
	ldr	r0, .L08103D80		/* =gLinkMode */
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L08103D84
	/* 419: slot->car = sOpponents[gPlayerCars[i]].car; */
	movs	r1, #0
	ldrsb	r1, [r7, r1]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r0, [r0, #4]
	mov	r1, r12
	strb	r0, [r1]
	/* 420: slot->mesh = sOpponents[gPlayerCars[i]].mesh; */
	movs	r1, #0
	ldrsb	r1, [r7, r1]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r0, [r0, #2]
	strh	r0, [r3, #0x2c]
	/* 421: slot->page = sOpponents[gPlayerCars[i]].page; */
	movs	r1, #0
	ldrsb	r1, [r7, r1]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r0, [r0]
	strh	r0, [r3, #0x3e]
	/* 422: slot->flags |= SLOT_PAGE; */
	ldrh	r0, [r3]
	movs	r2, #2
	orrs	r0, r2
	/* 423: the block's end */
	b	.L08103E58
	.2byte	0x0000			/* padding */
.L08103D80:	.4byte	gLinkMode
.L08103D84:
	/* 426: slot->car = gPlayerCars[0]; */
	ldr	r1, .L08103DB0		/* =gPlayerCars */
	ldrb	r0, [r1]
	mov	r1, r12
	strb	r0, [r1]
	/* 427: *atlas = gAtlasBlock; */
	ldr	r0, .L08103DB4		/* =gAtlasBlock */
	ldr	r0, [r0]
	str	r0, [r2]
	/* 428: slot->flags |= SLOT_ATLAS; */
	ldrh	r0, [r3]
	movs	r1, #8
	orrs	r0, r1
	strh	r0, [r3]
	/* 429: if (dressed) */
	ldr	r2, [sp, #0xc]		/* dressed */
	cmp	r2, #0
	beq	.L08103DBC
	mov	r0, r12
	/* 430: slot->mesh = sCarModels[slot->car].dressedMesh; */
	ldrb	r1, [r0]
	movs	r0, #0x4c
	muls	r0, r1, r0
	ldr	r1, .L08103DB8		/* =sCarModels */
	adds	r0, r0, r1
	ldrh	r0, [r0, #0xe]
	b	.L08103DCA
.L08103DB0:	.4byte	gPlayerCars
.L08103DB4:	.4byte	gAtlasBlock
.L08103DB8:	.4byte	sCarModels
.L08103DBC:
	/* 432: slot->mesh = sCarModels[slot->car].mesh; */
	mov	r2, r12
	ldrb	r1, [r2]
	movs	r0, #0x4c
	muls	r0, r1, r0
	ldr	r1, .L08103DEC		/* =sCarModels */
	adds	r0, r0, r1
	ldrh	r0, [r0, #0xc]
.L08103DCA:
	strh	r0, [r3, #0x2c]
	/* 433: if (gCarProfiles[gGarageCar].partLevels[SPOILER - 1]) */
	ldr	r0, .L08103DF0		/* =gGarageCar */
	ldr	r1, [r0]
	ldr	r0, .L08103DF4		/* =gCarProfiles */
	ldr	r2, [r0]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r1, r0, #4
	adds	r0, r0, r1
	adds	r1, r0, r2
	movs	r0, #4
	ldrsb	r0, [r1, r0]
	cmp	r0, #0
	beq	.L08103E5A
	/* 434: slot->spoiler = gCarProfiles[gGarageCar].partLevels[SPOILER - 1] + SPOILER_FIRST; */
	adds	r0, #0x2a
	strh	r0, [r5, #0x1c]
	/* 436: the block's end */
	b	.L08103E5A
.L08103DEC:	.4byte	sCarModels
.L08103DF0:	.4byte	gGarageCar
.L08103DF4:	.4byte	gCarProfiles
.L08103DF8:
	/* 437: else if (gLinkMode) */
	ldr	r0, .L08103E30		/* =gLinkMode */
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L08103E34
	/* 443: slot->car = sOpponents[gPlayerCars[i]].car; */
	movs	r1, #0
	ldrsb	r1, [r7, r1]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r0, [r0, #4]
	mov	r2, r12
	strb	r0, [r2]
	/* 444: slot->mesh = sOpponents[gPlayerCars[i]].mesh; */
	movs	r1, #0
	ldrsb	r1, [r7, r1]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r0, [r0, #2]
	strh	r0, [r3, #0x2c]
	/* 445: slot->page = sOpponents[gPlayerCars[i]].page; */
	movs	r1, #0
	ldrsb	r1, [r7, r1]
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	/* 449: the block's end */
	b	.L08103E4E
.L08103E30:	.4byte	gLinkMode
.L08103E34:

	/* two statements: as one, the sum is an induction variable loop.c reduces, where the
	 * cartridge works it out here from group on the stack (0x08103E34) */
	/* 455: s32 record = group - 1; */
	ldr	r1, [sp, #0x10]		/* group */
	subs	r1, #1
	/* 458: record += i; */
	add	r1, r9
	/* 460: gPlayerCars[i] = record; */
	strb	r1, [r7]
	/* 461: slot->car = sOpponents[record].car; */
	lsls	r0, r1, #1
	adds	r0, r0, r1
	lsls	r0, r0, #2
	add	r0, r8
	ldrh	r1, [r0, #4]
	mov	r2, r12
	strb	r1, [r2]
	/* 462: slot->mesh = sOpponents[record].mesh; */
	ldrh	r1, [r0, #2]
	strh	r1, [r3, #0x2c]
.L08103E4E:
	/* 463: slot->page = sOpponents[record].page; */
	ldrh	r0, [r0]
	strh	r0, [r3, #0x3e]
	/* 464: flags = slot->flags; */
	ldrh	r0, [r3]
	/* 465: flags |= SLOT_PAGE; */
	movs	r1, #2
	orrs	r0, r1
.L08103E58:
	/* 466: slot->flags = flags; */
	strh	r0, [r3]
.L08103E5A:
	/* 468: slot->scale = 1600; */
	movs	r1, #0
	movs	r0, #0xc8
	lsls	r0, r0, #3
	strh	r0, [r5, #0x28]
	/* 469: *results = slot->car; */
	ldrb	r0, [r4]
	mov	r2, r10
	strb	r0, [r2]
	/* 470: if (i == gPlayerIndex || gLinkMode) */
	ldr	r2, .L08103E7C		/* =gPlayerIndex */
	ldr	r0, [r2]
	cmp	r9, r0
	beq	.L08103E78
	ldr	r0, .L08103E80		/* =gLinkMode */
	ldr	r0, [r0]
	cmp	r0, #0
	beq	.L08103E84
.L08103E78:
	/* 471: slot->type = TYPE_PLAYER; */
	strh	r1, [r5, #6]
	b	.L08103E92
.L08103E7C:	.4byte	gPlayerIndex
.L08103E80:	.4byte	gLinkMode
.L08103E84:
	/* 473: slot->type = TYPE_OPPONENT; */
	movs	r0, #0x29
	/* 474: the block's end */
	b	.L08103E90
.L08103E88:
	/* 477: slot->flags = 0; */
	movs	r0, #0
	strh	r0, [r3]
	/* 483: slot->status = 0; */
	strh	r0, [r6, #8]
	/* 485: slot->type = TYPE_EMPTY; */
	movs	r0, #0xe
.L08103E90:
	strh	r0, [r5, #6]
.L08103E92:
	/* 392: for (slot = world->entities, i = 0, results ... */
	adds	r3, #0xa4
	adds	r5, #0xa4
	movs	r1, #0xa4
	add	r12, r1
	adds	r6, #0xa4
	movs	r2, #1
	add	r10, r2
	adds	r7, #1
	add	r9, r2
	mov	r0, r9
	cmp	r0, #3
	bgt	.L08103EAC
	b	.L08103CAC
.L08103EAC:
	/* 488: Garage_LoadNeons(world); */
	ldr	r0, [sp]		/* world */
	bl	Garage_LoadNeons
	/* 489: the function's end */
	add	sp, #0x14
	pop	{r3, r4, r5}
	mov	r8, r3
	mov	r9, r4
	mov	r10, r5
	pop	{r4, r5, r6, r7}
	pop	{r0}
	bx	r0
	.2byte	0x0000			/* padding */
	.size	Race_SetUpCars, .-Race_SetUpCars
