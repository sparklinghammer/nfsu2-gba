/* The cars: dressed, driven, bumped and lit. */
#ifndef GUARD_CARS_H
#define GUARD_CARS_H

struct CarHandling;
struct CarState;
struct Entity;
struct PartTrial;
struct PictureEntry;
struct RigidBody;
struct Shape;
struct TrackPoint;
struct Transform;
struct Vec3;
struct World;

/* ---- the variables */

extern s32 gGarageCar;                      /* the car in the garage */
extern s32 gGarageAngle;                    /* the angle it is shown at */
extern s32 gGarageTurnSpeed;                /* the speed it turns at */
extern s32 gGaragePreviewWait;              /* set when it has just changed */
extern s8 gPlayerCars[];                    /* one car a player */
extern s8 gPlayerPaints[];                  /* one paint a player */
extern s8 gPlayerTints[];                   /* one window tint a player */
extern s8 gPlayerNeons[];                   /* one neon colour a player, 1 to 8 when lit */
extern u8 gCarTransmissions[];              /* RACE CONTROLS, one a player: which gearbox */
extern u16 gPlayerInputs[];                 /* one set of buttons a player */
extern s32 gPlayerPaint;                    /* the paint chosen */
extern s32 gWindowTint;                     /* the window tint chosen */
extern u8 *gAtlasBlock[];                   /* the cars' texture atlas */
extern s32 gBodyPull;                       /* the gravity: 20 a metre a second squared */
#define RACE_PULL       1228                /* 61.4 m/s2, six times the earth's */
#define MENU_PULL       716                 /* 35.8, in the menus' world */
extern u32 gDriveScale;                     /* the opponents' engine force, in 1/256ths */
extern s32 gForcedPartLevel;                /* below 0, the first car's ten words are taken */
extern s32 gWorldIsRace;                    /* 1 for a race, 0 for the menus' world */
extern s32 gSkipGrounding;                  /* set, the cars are not put on the ground */
extern s32 gSparksShown;                    /* set, the sparks are drawn */
/* A car's two ends along its heading, 832 and -576.
 * matching: not const; read as a variable, an end is loaded again for each axis. */
extern s32 sCarEnds[2];
/* Banks of sixteen palettes of sixteen colours, one after another (car_colours.c): the
 * race's sprites, then from bank 1 on the paints, which sCarPaints names too. */
extern const u16 sPaintColours[];
extern const u16 sCarPaints[];              /* the 48 paints, 16 colours each */
extern const u16 sNeonPalettes[16][16];     /* the neons, from entry NEON_SHADE on */
#define NEON_SHADE      11
extern const u8 sPartLevelSteps[][4];       /* four steps a part, for its grade */

/* ---- the lanes the opponents drive in */

extern const s32 sLanePositions[16];        /* the lanes' positions across the path */
extern s32 gLanePositions[16];              /* the same as the race has them */
extern s32 gLaneBase;                       /* the four lanes used: from 0 or from 2 */
extern s32 gOtherLaneBase;                  /* the other ones: from 2 or from 0 */
extern s32 gSideLaneStep;                   /* 1 or -1: how the side lanes count */
extern s32 gFramesInAir;                       /* frames since a wheel last touched the ground */
extern s32 gAheadHeading;                   /* the car's heading, from its orientation */

/* ---- ai_lanes.c */

/* The car's lanes for the frame. */
void Car_FindLanes(struct World *world, struct Entity *entity);

/* ---- body_math.c */

/* A rigid body moved on by a step. */
void Body_Step(struct RigidBody *body, s32 step);

/* ---- car_bump.c */

/* Two cars' collision answered at a point. */
void Car_Collide(struct World *world, struct Entity *car, struct Entity *other, struct Vec3 *point,
                 struct Vec3 *normal);

/* ---- car_checkpoint.c */

/* A burst of smoke or sparks spawned over an entity. */
s32 Burst_Spawn(struct World *world, struct Entity *source, u32 kind);

/* ---- car_contacts.c */

/* A racing car's routine each frame. */
s32 RacingCar_Run(struct World *world, struct Entity *entity);

/* ---- car_curves.c */

/* Whether the car burns rubber. */
u8 Car_IsBurningRubber(void *unused, struct Entity *entity);

/* ---- car_dress.c */

/* The rim drawn on both wheels of the atlas. */
void Car_DrawRims(struct World *world, struct Entity *slot);
/* The rim decoded into a block of the car's state, staged onto the grey ramp, and drawn. */
void Car_SetUpRims(struct World *world, struct Entity *slot);
/* The player's car drawn into its atlas. */
void Car_StageAtlas(struct World *world);

/* ---- car_effects.c */

/* The engine's speed against the one to shift at. */
s32 Car_CompareShiftSpeed(struct Entity *entity);
/* Does nothing. */
void Race_SetUpHook(s32 unused);
/* The atlas block freed and forgotten, when there is one. */
void Atlas_Free(void);
/* The player's neons put in the palette. */
void Garage_LoadNeons(void *car);
/* The car's staged rim block given back. */
void Car_FreeRims(struct Entity *entity);

/* ---- car_entity.c */

/* A racing car's entity set up. */
s32 Car_SetUpEntity(struct World *world, struct Entity *entity);

/* ---- car_frame.c */

/* A car's frame of physics. */
void Car_RunPhysics(struct World *world, struct Entity *entity, s32 step);

/* ---- car_handling.c */

/* A car set up from its handling record and five scales. */
void Car_SetUpHandling(struct World *world, struct Entity *entity, struct Shape *shape,
                       const struct CarHandling *handling);

/* ---- car_neons.c */

/* The player's neon byte set, then the neons loaded. */
void Car_CopyNeons(struct World *world, s32 unused);

/* ---- car_physics.c */

/* The body's velocity and angular velocity from its momentum and angular momentum. */
void Body_UpdateVelocities(struct RigidBody *body);

/* ---- car_repaint.c */

/* The garage preview's car brought up to date, unless a screen fade runs (answering 0). */
s32 GaragePreview_Update(struct World *world, s32 force);
void Car_Redress(struct World *world, s32 force);

/* ---- car_setup.c */

/* A player's car set up in the world. */
s32 Car_SetUp(struct World *world, s32 player);

/* ---- car_tint.c */

/* The car's two window colours (palette entries TINT_ENTRY_A and TINT_ENTRY_B). */
void Car_TintWindows(struct World *world, struct Entity *car, bool32 inGarage);

/* ---- car_wall_push.c */

/* The car pushed off the walls' corners near it. */
bool32 Car_PushOffCorners(struct World *world, struct Entity *entity);
/* A car against the walls of its node, at a place (x, z, y). */
bool32 Car_BounceOffWalls(struct World *world, struct Entity *entity, s32 x, s32 z, s32 y);

/* ---- entity_ground.c */

/* Count corners of a car turned by its heading and put on the ground. */
void Car_PutCornersOnGround(struct World *world, struct Entity *entity, struct Vec3 *corners,
                            u16 *sectors, s32 count);
s32 Car_SettleOnGround(struct World *world, struct Entity *entity, struct Vec3 *corners,
                       u16 *sectors, s32 count, s32 step);
void Car_BuildTransform(struct World *world, struct Entity *entity, struct Vec3 *corners,
                        u16 *sectors, s32 count, struct Transform *view, struct Transform *ground,
                        s32 across, s32 along);

/* ---- garage_preview.c */

/* The garage's car drawn with the profile tried on. */
void GaragePreview_Draw(void);

/* ---- gearbox.c */

/* The gear changed when the delay has run out. */
void Gearbox_Shift(void *unused, struct Entity *entity);

/* ---- legal_screen.c */

/* The garage set up. */
void Garage_SetUp(struct World *world);
/* The garage's frame drawn. */
void Garage_DrawFrame(struct World *world);

/* ---- nitrous.c */

/* A car's nitrous set up from its part's level (full in the race modes 8 to 12). */
void Nitrous_SetUp(struct Entity *unused, struct CarState *car);
/* The engine's heat raised or let fall. */
void Car_HeatEngine(struct World *world, struct Entity *entity, u8 quiet);
/* A frame of nitrous burnt, counted on the race screen. */
void Nitrous_Burn(struct World *world, struct Entity *entity);

/* ---- part_grade.c */

/* Grades each part slot of the current car against the table. */
s32 Car_GradeParts(void);

/* ---- path_lines.c */

/* A car's lines, laps, stage and distance in the lap brought up to date from its move. */
void Car_UpdateLapProgress(struct World *world, struct Entity *entity);

/* ---- player_car.c */

/* The three ratings into *first, *second and *third, with trial's part (or none) on the car. */
void Car_GetRatings(struct World *world, const struct PartTrial *trial, s32 *first, s32 *second,
                    s32 *third);
/* The player's car's entity set up. */
s32 PlayerCar_SetUp(struct World *world, struct Entity *entity);

/* ---- projected_effects.c */

/* A glow of size at point (in transform's frame). */
void Glow_Draw(struct World *world, struct Entity *entity, struct Transform *transform,
               struct Vec3 *point, s32 size, s32 frame, s32 kind);
/* A car's head lamps (facing the view) or, while it brakes, its rear lamps, as two glows each. */
void Car_DrawLamps(struct World *world, struct Entity *entity, s32 angle, s32 other, s32 size);
/* A car's exhaust flames. */
void Car_DrawExhaustFlames(struct World *world, struct Entity *entity, s32 angle, s32 other,
                           s32 size);

/* ---- race_cars.c */

/* A picture record drawn turned by the IWRAM routine at Render_ModelEnd (0x0814CED0). */
void Picture_DrawTurned(struct World *world, const struct PictureEntry *picture,
                        const struct Transform *transform, s32 index);
/* The unit normal of the plane through three of the walls' points. */
void Walls_PlaneNormal(struct World *world, const struct TrackPoint *a, const struct TrackPoint *b,
                       const struct TrackPoint *c, s16 *normal);

/* ---- race_progress.c */

/* The car's body run twenty steps where it stands, the entity following it. */
void Car_SettleInPlace(struct World *world, struct Entity *entity);

/* ---- rain.c */

/* A glow drawn at a transform's origin. */
s32 Glow_DrawAtOrigin(struct World *world, struct Entity *entity, struct Transform *transform,
                      s32 size, s32 frame, s32 kind);

/* ---- track_walls.c */

/* A driven car led along the path. */
s32 Car_FollowPath(struct World *world, struct Entity *entity, s32 limit);

/* ---- wall_ahead.c */

/* The first wall ahead of the car within 100 of the place three units ahead. */
struct TrackPoint *Car_FindWallAhead(struct World *world, struct Entity *entity);

/* ---- the cars' settings (src/data/car_driving.c, opponents.c, car_lookups.c) */

extern const struct Vec3 sZeroVector;
extern const s32 sLaneCentres[4];           /* four of sLanePositions */
extern const s32 sLaneValues[];             /* one value a lane */
extern const u8 sOpponentPaintRows[];       /* a car's paint row for the opponents */
extern const s32 sCarBoxCorners[];          /* the cars' box, for Box_HitsSegment */
extern const s32 sTrialParts[];             /* a trial's slot, from 9, to a part */

#endif /* GUARD_CARS_H */
