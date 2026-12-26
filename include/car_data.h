/* The cartridge's tables about the cars: how each looks and handles, where
 * its parts are pasted in its atlas, and the opponents'. */
#ifndef GUARD_CAR_DATA_H
#define GUARD_CAR_DATA_H

#include "fixed_math.h"

/* A car's colours in the palette. */
#define PAINT_FIRST     0xD0
#define NEON_FIRST      0x9B            /* the neons' five entries */
#define NEON_LAST       0x9F
#define NEON_COLOURS    5

/* How a car looks and sounds, 76 bytes. */
struct CarModel
{
    u32 unusedBit;              /* +0x00: 1 << the car; read by nothing */
    u32 unknown_04;             /* +0x04: 0 */
    s16 atlas;                  /* +0x08: its atlas, a picture of the directory */
    s16 paintRow;               /* +0x0A: its first row of paints, in 256-colour blocks */
    u16 raceMesh;               /* +0x0C: its mesh in a race */
    u16 raceDressedMesh;        /* +0x0E: the same with a front bumper */
    u16 garageMesh;             /* +0x10: its mesh in the garage */
    u16 garageDressedMesh;      /* +0x12: the same with a front bumper */
    u32 unknown_14;             /* +0x14: 0 */
    s16 unusedFront[3];         /* +0x18: the place in front that answers pieces, read by
                                   nothing */
    s16 pieces[3];              /* +0x1E: where its pieces are thrown from, x mirrored */
    s16 headLight[3];           /* +0x24: x, y and z */
    s16 tailLight[3];           /* +0x2A */
    s16 secondZ;                /* +0x30: its second object's place, z then y */
    s16 secondY;                /* +0x32 */
    struct Vec3 exhaust;        /* +0x34 */
    s32 engineSound;            /* +0x40: its engine's sound effect */
    s32 otherEngineSound;       /* +0x44 */
    s16 trafficSpeed;           /* +0x48 */
};

/* An axle: each of its wheels takes these (struct Wheel, car_state.h). */
struct Axle
{
    s32 stiffness;              /* +0x00: 2,731 newtons a metre each */
    s32 damping;                /* +0x04: 171 newtons for a metre a second each */
    s32 radius;                 /* +0x08: the car stands on the rear one; 20480 a metre */
    struct Vec3 place;          /* +0x0C: the left wheel's place, from the record's origin */
    s32 driveShare;             /* +0x18: in 1/8192ths between the two axles */
    s32 brakeForce;             /* +0x1C: 4096 takes 4.3 newton seconds a frame */
    s32 gripFactor;             /* +0x20: the most it holds over its push, in 1/4096ths */
};

struct AxleTune
{
    s32 driveShare;             /* +0x00 */
    s32 brakeForce;             /* +0x04 */
    s32 gripFactor;             /* +0x08 */
};

/* How a car handles, 332 bytes. */
struct CarHandling
{
    s32 mass;                   /* +0x000 */
    s32 unusedMass;             /* +0x004: the same; read by nothing, as the other unused
                                   fields: their meaning is read from their values */
    s32 frontAxleDistance;      /* +0x008: from the centre of mass to the front axle, in 1/32768ths
                                   (the shorter one: the centre at +0x110 is ahead of the middle) */
    s32 rearAxleDistance;       /* +0x00C: to the rear axle */
    s32 wheelbase;              /* +0x010: their sum, to a unit */
    s32 unused_014;             /* +0x014: 0.985, 0.99 or 1 in 1/32768ths */
    s32 unused_018;             /* +0x018: 1 */
    s32 unused_01C;             /* +0x01C: 30 */
    s32 unusedRim;              /* +0x020: the rims, 16, 17 or 18 inches in metres */
    s32 unusedProfile;          /* +0x024: the tyres' profile: 40, 42 or 45 */
    s32 unusedFrontShare;       /* +0x028: two negative numbers whose sum is -5 */
    s32 unusedRearShare;        /* +0x02C */
    s32 unused_030;             /* +0x030: 1.78 to 2 */
    s32 gearRatios[8];          /* +0x034: reverse, neutral, then first to sixth, in 1/32768ths */
    s32 gears;                  /* +0x054: the highest gear */
    s32 driveFactor;            /* +0x058: a scale of the drive force */
    s32 unusedPowerRevs;        /* +0x05C: 6,700 to 8,000 a minute */
    s32 unusedTorqueRevs;       /* +0x060: 3,700 to 5,800 */
    s32 revRangeBase;           /* +0x064: the engine's speed range before the parts */
    s32 idleSpeed;              /* +0x068: the lowest engine speed */
    s32 curve[18];              /* +0x06C: the engine's torque at each eighth of its speed
                                   range: about a newton metre each, at 21 frames a
                                   game second; only nine are not 0 */
    s32 unused_0B4;             /* +0x0B4: 1,524 to 1,532 in 1/65536ths */
    s16 ratingA[2];             /* +0x0B8: the second rating's lowest and highest */
    s16 ratingB[2];             /* +0x0BC: the first's */
    s16 ratingC[2];             /* +0x0C0: the third's */
    s32 inertia;                /* +0x0C4: 75 times the kilogram square metres */
    struct Axle axles[2];       /* +0x0C8: the front one, the rear one */
    struct Vec3 centre;         /* +0x110: of mass */
    s32 drag;                   /* +0x11C: the air's: what it takes a frame goes with the
                                   speed's square and along `centre`, not along the
                                   velocity (asm/player_car_drive.s) */
    s32 unused_120;             /* +0x120: 0 */
    struct Vec3 driftCentre;    /* +0x124: the same in a drift race */
    struct AxleTune driftTunes[2];  /* +0x130 */
    s32 yawDamping;             /* +0x148: what is taken off its spin, by sYawDampingCurve
                                   (asm/player_car_drive.s) */
};

/* A place of a car's atlas where a part is pasted, 8 bytes. */
struct PartPlacement
{
    s16 x;                      /* +0x00: -1 for nothing in the atlas */
    s16 y;                      /* +0x02 */
    s16 asset;                  /* +0x04 */
    s16 unknown_06;             /* +0x06: 0 */
};

/* A part's placements among sPartPlacements. */
struct PartChoice
{
    u16 count;                  /* +0x00 */
    u16 first;                  /* +0x02 */
};

/* An opponent, 12 bytes. */
struct Opponent
{
    u16 page;                   /* +0x00: its page, a raw asset */
    u16 mesh;                   /* +0x02: its mesh number */
    u16 car;                    /* +0x04: the car it drives as */
    u16 unknown_06;
    s32 engineSound;            /* +0x08 */
};

/* A car of the career's unfinished shop, 12 bytes. */
struct UndergroundCar
{
    u16 name;                   /* +0x00: a string id */
    u8 unknown_02[0x04 - 0x02];
    u32 price;                  /* +0x04: in points */
    u8 unused_08[0x0A - 0x08];  /* +0x08: 0; the first is answered by a routine that nothing
                                   calls */
    u16 level;                  /* +0x0A: the career level it needs */
};

#define PART_CHOICES        104

extern const struct CarModel sCarModels[];
extern const struct CarHandling sCarHandling[];
extern const s32 sPartPercents[10][5];      /* each part's percent of a level, by scale */
extern const struct PartPlacement sPartPlacements[];
extern const struct PartChoice sPartChoices[][PART_CHOICES];    /* by car */
extern const u8 sUnusedChoiceSteps[8][7];  /* the choices by step; read by nothing */
extern const struct Opponent sOpponents[];
extern const struct UndergroundCar sUndergroundCars[CAR_COUNT];

/* A part tried on the car, by its use (Car_GetRatings, player_car.c). */
struct PartTrial
{
    u8 unknown_00[0x05];
    u8 kind;                    /* +0x05: 21 for a part of the ten */
    s16 slot;                   /* +0x06: from 9 on, an index into sTrialParts (0x0878E644) */
    s32 level;                  /* +0x08 */
};

#endif /* GUARD_CAR_DATA_H */
