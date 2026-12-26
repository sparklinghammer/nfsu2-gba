/* rom:0x12E3C4..0x12EAC8 -- a car set up from its handling record and five
 * scales (Car_SetUpHandling). Written as an attempt in the
 * hundred-and-seventieth batch and matched in the four-hundredth
 * (docs/NFSU2_DECOMPILATION.md).
 *
 * Callers: car_entity.c's Car_SetUpEntity (the other cars, the record of
 * their model or the default one) and player_car.c's Car_GetRatings and
 * PlayerCar_SetUp (the player's car), each with a copy of five scales (20
 * bytes from 0x08756D24 or 0x08756D44, thousandths).
 *
 * The ten parts' levels (the car's +0x3F8) raise the five scales by a
 * percent a level from the table at 0x08784DF8 (ten rows of five); the
 * second and third are then brought 10 % back towards 1000. The car's
 * +0x46C is the record's +0x64 plus 500 for each 33 levels of the fourth
 * part, +0x464 and +0x468 that value less 500/8192 and 2800/8192 of it,
 * +0x470 its reciprocal times +0x64. The eight gears (the record's +0x34)
 * are divided by the third scale (the car's +0x420). The eighteen points
 * of a curve (the record's +0x6C) are scaled by the second scale, 100 more
 * when RACE CONTROLS for this car (0x03005524, through BitTests_ShiftRow) is 2
 * or 4 (the car's +0x47C); the first point after which the curve falls
 * sets +0x474, at most +0x46C less 400. The body is set up at the car's
 * place, its height raised by the second axle's +0x10 less its +0x08,
 * with the record's mass times the first scale (Body_SetUp). The centre
 * (the record's +0x110, or +0x124 when Race_IsDrift holds) goes to the
 * car's +0x450; the four wheels (148 bytes from the car's +0x1A4, two by
 * axle, the right one's x negated) take their place from the axle less
 * the centre, and five words, three of them scaled by the fourth and fifth
 * scales (from the second set, +0x130 and +0x13C, when Race_IsDrift
 * holds, where the fourth scale counts a fortieth); +0x88 is 0x700 and +0x8C
 * its reciprocal, and +0x80 is doubled when 0x0300616C is clear. Readings
 * by the code; what each scale and wheel word stands for is not read.
 *
 * What made it match: the record as two axles of nine words and a second
 * set of three words each, eight bytes between the two centres; each
 * product with the record's word or the table's first
 * (`sPartPercents[i][k] * car->parts[i]`, `tunesB[0].gripFactor *
 * (...)`, `(i - 1) * (... >> 3)`); the curve's next point in a local of
 * the function (not of the loop's block), which gives the cartridge's copy
 * of it into `top`; `i` for the wheels' loop. agbcc hoists the record's
 * field addresses into stack slots as the cartridge does. The curve
 * search is written with `continue` (see the matching note below). */
#include "global.h"
#include "fixed_math.h"

/* One axle of a handling record, nine words: wheels 0 and 1 take the
 * first, wheels 2 and 3 the second, the right wheel with x negated. */
struct Axle
{
    s32 stiffness;              /* +0x00: a wheel's +0x68 */
    s32 damping;                /* +0x04: a wheel's +0x6C */
    s32 radius;                 /* +0x08: a wheel's +0x78; the car stands on the rear one */
    struct Vec3 place;          /* +0x0C: the left wheel's place, from the record's origin */
    s32 driveShare;             /* +0x18: a wheel's +0x70 */
    s32 brakeForce;             /* +0x1C: a wheel's +0x74, scaled by the shape's fifth word */
    s32 gripFactor;             /* +0x20: a wheel's +0x80 and +0x84, scaled by its fourth */
};

/* The same axle's three words a second set has (+0x130, +0x13C). */
struct AxleTune
{
    s32 driveShare;             /* a wheel's +0x70 */
    s32 brakeForce;             /* a wheel's +0x74 */
    s32 gripFactor;             /* a wheel's +0x80 and +0x84 */
};

/* A car's handling record, 332 bytes at 0x08784EC0 (gearbox.c). */
struct CarHandling
{
    s32 mass;                   /* +0x000: times the shape's first word / 1000 */
    u8 unknown_004[0x034 - 0x004];
    s32 gears[8];               /* +0x034: a gear's ratio, times 1000 over the shape's third word */
    u8 unknown_054[0x064 - 0x054];
    s32 revRangeBase;           /* +0x064: the engine's speed range before the parts (curveRange) */
    s32 idleSpeed;              /* +0x068 */
    s32 curve[18];              /* +0x06C: times the shape's second word / 1000 */
    u8 unknown_0B4[0x0C4 - 0x0B4];
    s32 inertia;                /* +0x0C4: read by Body_SetUp */
    struct Axle axles[2];       /* +0x0C8 */
    struct Vec3 centre;         /* +0x110 */
    u8 unknown_11C[0x124 - 0x11C];
    struct Vec3 centreB;        /* +0x124: the second set's (Race_IsDrift) */
    struct AxleTune tunesB[2];  /* +0x130 */
    u8 unknown_148[0x14C - 0x148];
};

/* A wheel of a car, 148 bytes (car_physics.c), as far as this file writes it. */
struct Wheel
{
    u8 unknown_00[0x48];
    struct Vec3 place;          /* +0x48: from the car's centre */
    u8 unknown_54[0x68 - 0x54];
    s32 stiffness;              /* +0x68 */
    s32 damping;                /* +0x6C */
    s32 driveShare;             /* +0x70 */
    s32 brakeForce;             /* +0x74 */
    s32 radius;                 /* +0x78 */
    u8 unknown_7C[0x80 - 0x7C];
    s32 gripFactor;             /* +0x80: doubled when 0x0300616C is clear */
    s32 sideGripBase;           /* +0x84 */
    s32 unknown_88;             /* +0x88: 0x700 */
    s32 unknown_8C;             /* +0x8C: its reciprocal */
    u8 unknown_90[0x94 - 0x90];
};

/* A car's state block (race_view.c), as far as this file reads and writes it. */
struct CarState
{
    u8 unknown_000[0x0B4];
    s32 shiftDelay;             /* +0x0B4 */
    u8 unknown_0B8[0x0E0 - 0x0B8];
    u8 body[0x1A4 - 0x0E0];     /* +0x0E0: its rigid body (body_math.c) */
    struct Wheel wheels[4];     /* +0x1A4 */
    u8 unknown_3F4[0x3F8 - 0x3F4];
    s32 parts[10];              /* +0x3F8: the parts' levels */
    s32 gears[8];               /* +0x420 */
    u8 unknown_440[0x450 - 0x440];
    struct Vec3 centre;         /* +0x450 */
    u8 unknown_45C[0x464 - 0x45C];
    s32 upshiftSpeed;           /* +0x464 */
    s32 unknown_468;            /* +0x468 */
    s32 curveRange;             /* +0x46C: the record's +0x64 and the fourth part's level */
    s32 engineBrake;            /* +0x470 */
    s32 shiftSpeed;             /* +0x474 */
    u8 unknown_478[0x47C - 0x478];
    s32 curve[18];              /* +0x47C */
};

struct Entity
{
    u16 number;                 /* +0x00: its index */
    u8 unknown_02[0x0C - 0x02];
    s32 x;                      /* +0x0C */
    s32 y;                      /* +0x10 */
    s32 z;                      /* +0x14 */
    u8 unknown_18[0x2C - 0x18];
    s32 heading;                /* +0x2C */
    u8 unknown_30[0x8C - 0x30];
    struct CarState *car;       /* +0x8C */
};

struct World;

/* Twenty bytes copied from 0x08756D24 or 0x08756D44 by the callers: five
 * scales in thousandths that the parts' levels raise. */
struct Shape
{
    s32 unknown[5];
};

extern const s32 sPartPercents[10][5];      /* each part's percent of a level, by scale */
extern u8 gCarTransmissions[];              /* RACE CONTROLS, by car */
extern s32 gWorldIsRace;

s32 Math_Reciprocal(s32 value);
s32 BitTests_ShiftRow(s32 row);
bool32 Race_IsDrift(void);
void Body_SetUp(void *body, const struct Vec3 *place, s32 angle, const struct CarHandling *model, s32 mass);

#define PARTS           10
#define SCALES          5
#define GEARS           8
#define CURVE_POINTS    18
#define WHEELS          4
#define WHEEL_88        0x700

/* rom:0x12E3C4 -- a car set up from its handling record and five scales.
 * matching: the search for the curve's first falling point keeps its
 * point with `continue` and leaves with a `break` after it. Written with
 * the `break` right after the test (`if (next < top) break; top = next;`),
 * stmt.c's expand_end_loop takes the code from the loop's top to that
 * jump out as the exit test and rolls it to the loop's end: agbcc then
 * copies the point at the loop's top and branches back with bge, and every
 * later pool load moves (8 bytes short, 51 lines). With `continue` the
 * cartridge's loop comes out: the step and the bound at the top, the copy
 * at the end and an unconditional branch back, the literal pool after it
 * (0x0812E5C0). */
void Car_SetUpHandling(struct World *world, struct Entity *entity, struct Shape *shape,
                       const struct CarHandling *handling)
{
    struct CarState *car = entity->car;
    s32 bonus = 0;
    struct Vec3 place;
    s32 i;
    s32 k;
    s32 top;
    s32 next;

    for (i = 0; i < PARTS; i++)
        for (k = 0; k < SCALES; k++)
            shape->unknown[k] += sPartPercents[i][k] * car->parts[i] / 100;
    shape->unknown[2] = (shape->unknown[2] - 1000) * 90 / 100 + 1000;
    shape->unknown[1] = (shape->unknown[1] - 1000) * 90 / 100 + 1000;

    car->curveRange = handling->revRangeBase + car->parts[3] / 33 * 500;
    car->upshiftSpeed = car->curveRange - (car->curveRange * 500 >> 13);
    car->unknown_468 = car->curveRange - (car->curveRange * 2800 >> 13);
    car->engineBrake = Math_Reciprocal(car->curveRange) * handling->revRangeBase >> 12;
    car->shiftDelay = 0;
    for (i = 0; i < GEARS; i++)
        car->gears[i] = handling->gears[i] * 1000 / shape->unknown[2];

    place.x = entity->x;
    place.y = entity->y - handling->axles[1].radius + handling->axles[1].place.y;
    place.z = entity->z;
    i = BitTests_ShiftRow(gCarTransmissions[entity->number]);
    if (i == 2 || i == 4)
        bonus = 100;
    for (i = 0; i < CURVE_POINTS; i++)
        car->curve[i] = (shape->unknown[1] + bonus) * handling->curve[i] / 1000;

    top = car->curve[1];
    for (i = 2; i < CURVE_POINTS; i++)
    {
        next = car->curve[i];
        if (next >= top)
        {
            top = next;
            continue;
        }
        break;
    }
    car->shiftSpeed = (i - 1) * (car->curveRange >> 3) + handling->idleSpeed + (car->curveRange >> 4);
    if (car->shiftSpeed > car->curveRange - 400)
        car->shiftSpeed = car->curveRange - 400;

    Body_SetUp(car->body, &place, entity->heading, handling, handling->mass * shape->unknown[0] / 1000);

    if (!Race_IsDrift())
    {
        car->centre = handling->centre;
        car->wheels[0].driveShare = handling->axles[0].driveShare;
        car->wheels[1].driveShare = handling->axles[0].driveShare;
        car->wheels[2].driveShare = handling->axles[1].driveShare;
        car->wheels[3].driveShare = handling->axles[1].driveShare;
        car->wheels[0].brakeForce = handling->axles[0].brakeForce * shape->unknown[4] / 1000;
        car->wheels[1].brakeForce = handling->axles[0].brakeForce * shape->unknown[4] / 1000;
        car->wheels[2].brakeForce = handling->axles[1].brakeForce * shape->unknown[4] / 1000;
        car->wheels[3].brakeForce = handling->axles[1].brakeForce * shape->unknown[4] / 1000;
        car->wheels[0].gripFactor = handling->axles[0].gripFactor * shape->unknown[3] / 1000;
        car->wheels[1].gripFactor = handling->axles[0].gripFactor * shape->unknown[3] / 1000;
        car->wheels[2].gripFactor = handling->axles[1].gripFactor * shape->unknown[3] / 1000;
        car->wheels[3].gripFactor = handling->axles[1].gripFactor * shape->unknown[3] / 1000;
        car->wheels[0].sideGripBase = handling->axles[0].gripFactor * shape->unknown[3] / 1000;
        car->wheels[1].sideGripBase = handling->axles[0].gripFactor * shape->unknown[3] / 1000;
        car->wheels[2].sideGripBase = handling->axles[1].gripFactor * shape->unknown[3] / 1000;
        car->wheels[3].sideGripBase = handling->axles[1].gripFactor * shape->unknown[3] / 1000;
    }
    else
    {
        car->centre = handling->centreB;
        car->wheels[0].driveShare = handling->tunesB[0].driveShare;
        car->wheels[1].driveShare = handling->tunesB[0].driveShare;
        car->wheels[2].driveShare = handling->tunesB[1].driveShare;
        car->wheels[3].driveShare = handling->tunesB[1].driveShare;
        car->wheels[0].brakeForce = handling->tunesB[0].brakeForce * shape->unknown[4] / 1000;
        car->wheels[1].brakeForce = handling->tunesB[0].brakeForce * shape->unknown[4] / 1000;
        car->wheels[2].brakeForce = handling->tunesB[1].brakeForce * shape->unknown[4] / 1000;
        car->wheels[3].brakeForce = handling->tunesB[1].brakeForce * shape->unknown[4] / 1000;
        car->wheels[0].gripFactor = handling->tunesB[0].gripFactor * ((shape->unknown[3] - 1000) / 40 + 1000) / 1000;
        car->wheels[1].gripFactor = handling->tunesB[0].gripFactor * ((shape->unknown[3] - 1000) / 40 + 1000) / 1000;
        car->wheels[0].sideGripBase = handling->tunesB[0].gripFactor * ((shape->unknown[3] - 1000) / 40 + 1000) / 1000;
        car->wheels[1].sideGripBase = handling->tunesB[0].gripFactor * ((shape->unknown[3] - 1000) / 40 + 1000) / 1000;
        car->wheels[2].sideGripBase = handling->tunesB[1].gripFactor * ((shape->unknown[3] - 1000) / 40 + 1000) / 1000;
        car->wheels[3].sideGripBase = handling->tunesB[1].gripFactor * ((shape->unknown[3] - 1000) / 40 + 1000) / 1000;
    }

    car->wheels[2].place.x = handling->axles[1].place.x;
    car->wheels[2].place.y = handling->axles[1].place.y - car->centre.y;
    car->wheels[2].place.z = handling->axles[1].place.z - car->centre.z;
    car->wheels[3].place.x = -handling->axles[1].place.x;
    car->wheels[3].place.y = handling->axles[1].place.y - car->centre.y;
    car->wheels[3].place.z = handling->axles[1].place.z - car->centre.z;
    car->wheels[0].place.x = handling->axles[0].place.x;
    car->wheels[0].place.y = handling->axles[0].place.y - car->centre.y;
    car->wheels[0].place.z = handling->axles[0].place.z - car->centre.z;
    car->wheels[1].place.x = -handling->axles[0].place.x;
    car->wheels[1].place.y = handling->axles[0].place.y - car->centre.y;
    car->wheels[1].place.z = handling->axles[0].place.z - car->centre.z;
    car->wheels[0].stiffness = handling->axles[0].stiffness;
    car->wheels[1].stiffness = handling->axles[0].stiffness;
    car->wheels[2].stiffness = handling->axles[1].stiffness;
    car->wheels[3].stiffness = handling->axles[1].stiffness;
    car->wheels[0].radius = handling->axles[0].radius;
    car->wheels[1].radius = handling->axles[0].radius;
    car->wheels[2].radius = handling->axles[1].radius;
    car->wheels[3].radius = handling->axles[1].radius;
    car->wheels[0].damping = handling->axles[0].damping;
    car->wheels[1].damping = handling->axles[0].damping;
    car->wheels[2].damping = handling->axles[1].damping;
    car->wheels[3].damping = handling->axles[1].damping;
    for (i = 0; i < WHEELS; i++)
    {
        car->wheels[i].unknown_88 = WHEEL_88;
        car->wheels[i].unknown_8C = Math_Reciprocal(WHEEL_88);
        if (gWorldIsRace == 0)
            car->wheels[i].gripFactor <<= 1;
    }
}
