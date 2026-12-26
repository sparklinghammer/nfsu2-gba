/* NOT MATCHED. Car_DriveToAim (rom:0x104B80, 2,588 bytes with its pools),
 * a driven car's step; kept so that the next try starts from it, not part
 * of the build. Written on 2026-11-23 (hundred-and-seventy-sixth batch,
 * reworked in the hundred-and-eighty-seventh and -eighth,
 * docs/NFSU2_DECOMPILATION.md).
 * track_walls.c's Car_FollowPath calls it once or twice a frame as
 * (world, entity, 0, 1, frames), after it has
 * set the angle to aim at (+0xAC) and the turn ahead (+0xB0).
 *
 * The step is the reciprocal of the frames (capped at 0xC00). The heading
 * is read from the body's third row (Math_ArcTangent) and kept; a car gone
 * (state 2) is slowed and put back in its own lane. The speed along the
 * heading (the velocity dotted with the third row, times 32) and the turn
 * to the aimed angle (Angle_ShortestTurn) are worked out. Above 0x20000: the car
 * brakes before a turn ahead (two regimes, past 0x900 and past 0x400, the
 * momentum scaled down), changes lane every 0x80 frames (+0x4F4, bit 5 of
 * +0xDC), up or down by the race counter's low bit, refused when another
 * car holds that lane and the gate test (Race_IsDrag) is on, not in
 * race mode 13; past 0xC00 of turn ahead it takes lane 2; +0x4C8 counts the
 * frames +0x460's bit 4 is set. Below: +0x4C8 counted and the car coasts.
 * The turn is clamped to a quarter turn and times 350 is the steer. The
 * throttle is 0x9999, 0x2666 when slow and steering hard, 0x4CCC when the
 * rear wheels slip past 250000; catch_up.c's CatchUp_ScaleSpeed and
 * ai_driver.c's Opponent_CheckCarsAhead adjust it against the player's lap
 * distance. A positive answer is scaled by the drive force at the wheels'
 * spin (the context's curve at +0x28C, car_curves.c's Curve_Read), cut on
 * track 0x21 above 0x80000; a negative one brakes. Each wheel's spin
 * (+0x64) takes its grip times the drive, the brake brings it towards 0.
 * The sector is looked up (World_FindSectorFrom), then on the ground's flag
 * (0x0300616C) clear: the pull 0x03006138 and the car's frame
 * (src/game/car_frame.c); set: the ground's height (Ground_GetHeight) less
 * 0x1520, a fall at nine times the mass or src/game/car_physics.c's
 * routine. A car leaning past 0xF7F (the up row's y) is turned back
 * (0x08786F50), harder past 0xDFF. The walls three units ahead
 * (car_wall_push.c's Car_BounceOffWalls), the body moved by twice the step
 * (Body_Step); on the ground, the height set, the up row taken from the
 * sector's normal (Sector_GetGroundNormal), the rows rebuilt (Vector_Normalize) and the
 * quaternion made again (Quat_FromMatrix). The entity's place is the body's
 * less its centre (+0x454, +0x458) turned; when the sector is lost, or the
 * car is more than 0x8000 above the ground of a new one, the move is
 * halved up to six times. Bit 2 of +0x08: car_bump.c's Car_MeetFollowingCars test.
 * Answers 1. Readings by the code.
 *
 * Not matched: 443 lines of the side-by-side listing with registers
 * kept, 63 with registers and stack offsets masked; the cartridge's 2,588
 * bytes and its 140-byte frame. The hundred-and-eighty-seventh batch
 * brought it there from 1,107 and 249 lines (2,496 bytes, frame 132):
 *  - the lane change and the lane-2 test belong inside "if (value > 0)":
 *    gcse.c's partial redundancy elimination (PRE) copies the twelve
 *    addresses the code after the branches uses (the wheelAngle distance,
 *    both lap distances, the body's +0xC0, the world's +0xEA, the body's
 *    position and rows, the force vector, the entity's place, twice the
 *    step) into stack slots at the end of the blocks that reach that code;
 *    agbcc's -dG dump ("PRE/HOIST: end of bb N") put three of its four
 *    copy points where the cartridge has them, and the fourth, before
 *    "if (value > 0)", showed that its other branch goes straight to the
 *    +0x460 test;
 *  - the braking sums as the cartridge orders them: a "limit" local for
 *    0xB0000 or 0x1B0000 and "bend" made positive less 0x122BE0 before it
 *    is taken from the value (written inline, agbcc reassociates both and
 *    loads the negated constants from the pool);
 *  - lane is s16 (the step is done as (lane << 16) + 0x10000), +0xDC is s8
 *    (its bit 5 is cleared with -33, not 0xDF), the entity's +0x24 is one
 *    s64 (two zero registers stored), the turn is clamped by an
 *    if / else if, the heading is read through the car (car + 0x158, not
 *    body + 0x78);
 *  - the throttle answer of the two catch-up routines ("drive") is kept
 *    apart from the power the wheels get, the engine speed is a local, the
 *    ground normal is negated from the body's row it was stored in, and
 *    both sector retries are for loops (tries counted down to 0 after the
 *    lookup).
 * The hundred-and-eighty-eighth batch (63 masked lines, 443 kept): the
 * cartridge keeps the torque that turns a leaning car back and the
 * wheels' shift in r6, a call-saved register, although neither crosses a
 * call; each is therefore a variable that does elsewhere, the braking
 * value (r6 too): one "value" serves all three, and the lap gap has its
 * own local.
 * What does not match: the registers. The cartridge keeps the angle in
 * r4, the early sector address (entity + 0x78) in r5, the braking value in
 * r6, the car in r7, the body in r8 and the entity in r9; agbcc gives the
 * value r5, the car r6 and the entity r7, and every later use differs.
 * scripts/replay_global_alloc.py replays global.c's allocation from the
 * -dl/-dg dumps (77 of this file's 84 allocnos as agbcc places them, all
 * the long-lived ones) and shows what order the cartridge's registers
 * need: the angle, then the sector address, then the value, before the
 * car, and the body before the entity. global.c sorts by
 * floor(log2(uses)) * uses / live insns: the value (18 over 141) and the
 * car (70 over 830) come out at 5,106 and 5,060, the angle at 2,545 and the
 * sector address at 625 (4 uses over 128 insns), so with this program's
 * pseudos and conflicts that order cannot come; something in the
 * original's pseudos or conflicts is still different. Sharing "value"
 * with the retry counters, the catch-up answer or the lap gap, in 40
 * combinations, does not bring it either. Two
 * reloads of the entity's sector after a lookup, in the retry where the
 * sector is not the old one, are also the cartridge's alone: agbcc reuses
 * the value it stored; casts of either side, the comparison's operand
 * order, the lookup's return type (u16, u32, s32) and an assignment in
 * the condition do not bring them.
 *
 * Read in the four-hundred-and-thirty-first batch (2026-12-05), measured
 * at the end of catch_up.c (scratch ai431.py, ai431b.py): the same 443
 * lines and 2,588 bytes, Race_BracketPhase unchanged. The host defines
 * its own `struct CarState` and `struct Entity`, so the measured text
 * renames this file's tags and drops its CatchUp_ScaleSpeed prototype.
 * The stack shows one more difference: the wheel loop's invariant
 * `power >> 8` (moved out by loop.c, regno 494 here, left on the stack
 * by global.c) sits at sp+76 on the cartridge, below the slots of the
 * PRE copies (sp+80 to sp+96), and at sp+96 here, above them (sp+76
 * to sp+92): the slots are handed out in another order, so the
 * original's pseudo for it was not this one. The shift written outside
 * the loop (`power >>= 8` before or after the shift count, or in the
 * drive branch): 892 or 893 lines.
 *
 * Reworked in the four-hundred-and-sixty-ninth batch (scratch
 * declclimb.py, sweep469.py, re469.py): the declarations' order, searched
 * by moving each scalar to every other place. `power` declared first and
 * `along` after `player` give, aligned by difflib, 72 instructions
 * differing with the registers masked (81 before) and 378 without (388);
 * 433 lines of the side-by-side listing (118 masked, 130 before), the
 * cartridge's 2,588 bytes and 140-byte frame. `power` first alone gives
 * 76; `power` and `along` both first, either way round, 82 and 86; a
 * third round of moves finds nothing better than 72.
 *
 * Four-hundred-and-seventy-eighth batch (one hunk of a Transmuter
 * candidate): the wheel's spin multiplies `(power >> 8)` by the share,
 * in that order. The cartridge's `muls r0, r4` at 0x081051AA takes the
 * share in r0 and the shifted power kept at sp+76; the other order
 * turned the whole loop's allocation. 44 masked aligned (72), 353 raw
 * (378), 408 lines side by side (433), 2,588 bytes, the cartridge's
 * size. Refused from the same candidate: the third component's
 * negation moved before the others (45 masked, 331 raw, 2,584 bytes),
 * since the cartridge negates z after x and y.
 *
 * Four-hundred-and-seventy-ninth batch: the two sums passed to
 * `Car_BounceOffWalls` written with the place first; the cartridge adds the
 * tripled heading into the register that holds the place
 * (`adds r2, r2, r0` at 0x08105304, `adds r3, r3, r0` at 0x08105312).
 * 44 masked aligned (44), 349 raw (353), 404 lines (408), 2,588 bytes.
 * The x sum alone: 351 and 406; the z sum alone: 353 and 415. Refused
 * from the same candidate: stores of the ground normal reordered (45
 * masked), and a negation inserted without its removal (meaning
 * changed).
 *
 * Six-hundred-and-seventh batch: the steering and the drops' drift are the car's
 * (+0x2C and +0x24 from r7), where this reading wrote the entity's heading and speed.
 * Compiled alone, aligned by difflib: 152 instructions differ with the registers
 * masked (176 before) and 467 without (507). Not measured again after catch_up.c.
 *
 * To try it: put it at the end of src/game/catch_up.c, after
 * Race_BracketPhase (the file then ends at 0x10559C, where
 * ai_lanes.c starts) and run scripts/match_functions.py. */
#include "global.h"
#include "fixed_math.h"

/* A rigid body (body_math.c), as far as this file reads and writes it. */
struct RigidBody
{
    s32 mass;                   /* +0x00 */
    s32 inverseMass;            /* +0x04 */
    struct Vec3 position;       /* +0x08 */
    u8 unknown_14[0x20 - 0x14];
    s32 rotation[4];            /* +0x20: its quaternion */
    struct Vec3 momentum;       /* +0x30 */
    u8 unknown_3C[0x48 - 0x3C];
    struct Vec3 angularMomentum;    /* +0x48 */
    struct Vec3 velocity;       /* +0x54 */
    struct Vec3 orientation[3]; /* +0x60: its rows; the second is up, the third ahead */
    u8 unknown_84[0xC0 - 0x84];
    s32 driveScale;             /* +0xC0: a wheel's drive scale */
};

/* A wheel of a car, 148 bytes from the car's +0x1A4. */
struct Wheel
{
    u8 unknown_00[0x64];
    s32 spin;                   /* +0x64 */
    u8 unknown_68[0x70 - 0x68];
    s32 driveShare;             /* +0x70: the share of the engine's power its spin takes */
    u8 unknown_74[0x7C - 0x74];
    s32 slip;                   /* +0x7C */
    u8 unknown_80[0x94 - 0x80];
};

/* A car's state block, behind its entity's +0x8C. */
struct CarState
{
    s64 heading;                /* +0x000 */
    s32 x;                      /* +0x008: where it was */
    s32 z;                      /* +0x00C */
    s32 unusedHeading;          /* +0x010 */
    u8 unknown_014[0x024 - 0x014];
    s64 rainDrift;              /* +0x024 */
    s32 steering;               /* +0x02C */
    u32 throttle;               /* +0x030: 0x9999, less in tight turns or slides, 0 when coasting */
    s32 braking;                  /* +0x034 */
    u8 unknown_038[0x05C - 0x038];
    s32 speed;                  /* +0x05C: along its heading, 32 times */
    u8 unknown_060[0x0A8 - 0x060];
    s32 wheelAngle;              /* +0x0A8 */
    s32 steerAngle;            /* +0x0AC */
    s32 turn;              /* +0x0B0: the path's turn ahead (Car_FollowPath) */
    u8 unknown_0B4[0x0C4 - 0x0B4];
    s32 lapDistance;            /* +0x0C4 */
    u8 unknown_0C8[0x0D8 - 0x0C8];
    s16 lane;                   /* +0x0D8 */
    u8 unknown_0DA[0x0DC - 0x0DA];
    s8 lineFlags;               /* +0x0DC: bit 5, a lane change wanted */
    u8 unknown_0DD[0x0E0 - 0x0DD];
    struct RigidBody body;      /* +0x0E0 */
    struct Wheel wheels[4];     /* +0x1A4 */
    s32 spinSum;                /* +0x3F4 */
    u8 unknown_3F8[0x454 - 0x3F8];
    s32 centreY;                /* +0x454 */
    s32 centreZ;                /* +0x458 */
    s32 launch;            /* +0x45C */
    u32 flags;                  /* +0x460: bit 4 counted by +0x4C8 */
    u8 unknown_464[0x4C8 - 0x464];
    s32 stuckFrames;            /* +0x4C8 */
    u8 unknown_4CC[0x4F4 - 0x4CC];
    u16 laneTimer;              /* +0x4F4 */
};

struct Entity
{
    u16 number;                 /* +0x00 */
    u8 unknown_02[0x08 - 0x02];
    u16 status;                 /* +0x08: bit 2, its paths tested against the cars */
    u8 unknown_0A[0x0C - 0x0A];
    struct Vec3 place;          /* +0x0C */
    s32 velocityX;              /* +0x18 */
    u8 unknown_1C[0x20 - 0x1C];
    s32 velocityZ;              /* +0x20 */
    u8 unknown_24[0x2C - 0x24];
    s32 heading;                /* +0x2C */
    u8 unknown_30[0x4A - 0x30];
    u16 state;                  /* +0x4A */
    u8 unknown_4C[0x78 - 0x4C];
    u16 node;                   /* +0x78 */
    u8 unknown_7A[0x8C - 0x7A];
    struct CarState *car;       /* +0x8C */
    u8 unknown_90[0xA4 - 0x90];
};

struct World
{
    u8 unknown_00[0x3C];
    struct Entity *entities;    /* +0x3C */
    u8 unknown_40[0xEA - 0x40];
    u16 lastSector;             /* +0xEA */
};

extern s32 gPlayerIndex;                    /* the player's index */
extern s32 gWorldIsRace;
extern s32 gRaceMode;                       /* the race mode */
extern s32 gFramesSinceRaceStart;           /* the race counter */
extern s32 gOpponentCount;                  /* the cars racing, less one */
extern s32 gTrackGroup;                     /* the track */
extern s32 gBodyPull;                       /* a pull on the body */
extern const struct Vec3 sMinusYAxis;

s32 Math_Reciprocal(s32 value);
s32 Math_ArcTangent(s32 y, s32 x);
s32 Angle_ShortestTurn(s32 from, s32 to);
bool32 Race_IsDrag(void);
s32 CatchUp_ScaleSpeed(struct World *world, struct CarState *player, struct Entity *entity, struct CarState *car,
                 s32 throttle, s32 gap);
s32 Opponent_CheckCarsAhead(struct World *world, struct CarState *player, struct Entity *entity, struct CarState *car,
                 s32 value, s32 gap);
s32 Curve_Read(void *curve, s32 value);
u16 World_FindSectorFrom(struct World *world, u32 node, s32 x, s32 y, s32 z);
void Car_RunPhysics(struct World *world, struct Entity *entity, s32 step);
s32 Ground_GetHeight(struct World *world, u32 node, s32 x, s32 z);
void Car_ApplyWheelGrip(struct World *world, struct Entity *entity, s32 step);
void Car_BounceOffWalls(struct World *world, struct Entity *entity, s32 x, s32 z, s32 y);
void Body_Step(struct RigidBody *body, s32 step);
void Sector_GetGroundNode(struct World *world, u32 node);
s16 *Sector_GetGroundNormal(struct World *world, u32 node);
void Vector_Normalize(struct Vec3 *row);
void Quat_FromMatrix(s32 *quaternion, const struct Vec3 *m);
void Car_MeetFollowingCars(struct World *world, struct Entity *entity, s32 step);

#define NO_SECTOR       0xFFFF
#define STATE_GONE      2
#define MODE_13         13
#define LANES_LAST      4
#define GROUND_OFFSET   0x1520
#define TRACK_33        0x21

/* rom:0x104B80 -- a driven car's step: speed, lane, throttle, wheels, physics
 * and the sector it ends in; answers 1. */
s32 Car_DriveToAim(struct World *world, struct Entity *entity, s32 coast, s32 unused, s32 frames)
{
    /* matching: the declarations' order; power first and along after the
     * player give 72 instructions apart, power and along at their uses' place
     * 81 (agbcc numbers its pseudos in this order and breaks ties by it) */
    s32 power;
    struct CarState *car = entity->car;
    struct CarState *player = world->entities[gPlayerIndex].car;
    s32 along;
    struct RigidBody *body = &car->body;
    struct Vec3 force;
    struct Vec3 move;
    struct Vec3 before;
    s32 step;
    u16 node = entity->node;
    s32 height;
    s32 turn;
    s32 drive;
    s32 brake;
    s32 angle;
    /* matching: one variable for the braking target, the wheels' shift and the
     * turning-back torque: the cartridge keeps all three in r6, and the shift and
     * the torque cross no call, so alone they would not get a call-saved register */
    s32 value;
    s32 gap;
    s32 k;

    step = Math_Reciprocal(frames << 8);
    if (step > 0xC00)
        step = 0xC00;
    car->x = entity->place.x;
    car->z = entity->place.z;
    car->unusedHeading = entity->heading;
    /* matching: read through the car (car + 0x158), not through body */
    car->heading = Math_ArcTangent(car->body.orientation[2].x >> 4, car->body.orientation[2].z >> 4);
    entity->heading = car->heading * 2608 >> 4;
    entity->heading = car->heading << 8;
    car->braking = 0;
    angle = entity->heading >> 8;
    if (angle < 0)
        angle += 0x4000;
    angle &= 0x3FFF;
    car->heading = (entity->heading << 7) / 2608;
    if (entity->state == STATE_GONE)
    {
        entity->velocityX = entity->velocityX * 250 >> 8;
        entity->velocityZ = entity->velocityZ * 250 >> 8;
        car->lane = entity->number;
    }
    along = Math_DotVector(&body->velocity, &body->orientation[2]) << 5;
    car->speed = along < 0 ? -along : along;
    turn = Angle_ShortestTurn(angle, car->steerAngle);

    if ((along < 0 ? -along : along) > 0x20000)
    {
        value = 0x10000 - car->launch;
        if (value > 0)
        {
            s32 ahead = car->turn;

            if ((ahead < 0 ? -ahead : ahead) > 0x400)
            {
                if ((ahead < 0 ? -ahead : ahead) > 0x900)
                {
                    s32 limit = gWorldIsRace ? 0x1B0000 : 0xB0000;

                    value = (value + limit - ((ahead < 0 ? -ahead : ahead) << 7)) * 14 >> 3;
                    if (value < car->speed)
                    {
                        Math_ScaleVector(&force, &body->momentum, ((ahead < 0 ? -ahead : ahead) >> 2) + 0x80);
                        Math_SubVector(&body->momentum, &body->momentum, &force);
                        car->braking = (car->speed - value) >> 2;
                    }
                }
                else
                {
                    s32 bend = ahead * 3 << 6;

                    bend = (bend < 0 ? -bend : bend) - 0x122BE0;
                    value = (value - bend) * 17 >> 3;
                    if (value < car->speed)
                    {
                        Math_ScaleVector(&force, &body->momentum, ((ahead < 0 ? -ahead : ahead) >> 6) + 0x40);
                        Math_SubVector(&body->momentum, &body->momentum, &force);
                        car->braking = (car->speed - value) >> 3;
                    }
                }
            }
            if (entity->state != STATE_GONE && (turn < 0 ? -turn : turn) <= 0x7FF)
            {
                if (gRaceMode != MODE_13)
                {
                    if (++car->laneTimer > 0x80)
                        car->lineFlags |= 0x20;
                    if (car->lineFlags & 0x20)
                    {
                        s16 lane = car->lane;

                        if (gFramesSinceRaceStart & 1)
                            lane++;
                        else
                            lane--;
                        if (lane > LANES_LAST)
                            lane = 3;
                        if (lane < 0)
                            lane = 1;
                        if (Race_IsDrag())
                        {
                            s32 count = gOpponentCount;
                            struct Entity *other = &world->entities[gPlayerIndex] + 1;

                            while (count-- != 0)
                            {
                                if (entity->number != other->number && lane == other->car->lane)
                                {
                                    lane = car->lane;
                                    break;
                                }
                                other++;
                            }
                        }
                        car->lane = lane;
                        car->lineFlags &= ~0x20;
                        car->laneTimer = gFramesSinceRaceStart & 7;
                    }
                }
                coast = TRUE;
            }
            if ((car->turn < 0 ? -car->turn : car->turn) > 0xC00 && entity->state != STATE_GONE
                && !Race_IsDrag())
                car->lane = 2;
        }
        if (car->flags & 0x10)
            car->stuckFrames++;
        else
            car->stuckFrames = 0;
    }
    else
    {
        car->stuckFrames++;
        coast = TRUE;
    }

    if (turn < -0x1000)
        turn = -0x1000;
    else if (turn > 0x1000)
        turn = 0x1000;
    car->steering = turn * 350;
    if (car->braking == 0)
        coast = TRUE;
    if (entity->state == STATE_GONE)
    {
        car->steering = 0;
        car->rainDrift = 0;
        coast = FALSE;
        car->braking = 1;
    }
    car->wheelAngle += along;
    if (coast & 1)
    {
        car->throttle = 0x9999;
        if (car->speed <= 0x7FFF && (car->steering < 0 ? -car->steering : car->steering) > 0x40000)
            car->throttle = 0x2666;
        if ((car->wheels[2].slip + car->wheels[3].slip) >> 1 > 250000)
            car->throttle = 0x4CCC;
    }
    else
        car->throttle = 0;

    gap = player->lapDistance - car->lapDistance;
    drive = CatchUp_ScaleSpeed(world, player, entity, car, car->throttle, gap);
    drive = Opponent_CheckCarsAhead(world, player, entity, car, drive, gap);
    if (drive >= 0)
    {
        s32 rpm = (car->spinSum >> 8) * 0x109A;
        s32 curve = Curve_Read((u8 *)gContext + 0x28C, rpm >> 8);

        if (gTrackGroup == TRACK_33 && car->speed > 0x80000)
            drive = 0;
        power = drive * (curve >> 15);
        brake = car->braking;
    }
    else
    {
        power = 0;
        brake = 0;
        if (!Race_IsDrag() || car->speed > 0x100000)
            brake = -drive;
    }
    value = gWorldIsRace ? 8 : 12;
    for (k = 0; k < 4; k++)
    {
        struct Wheel *wheel = &car->wheels[k];

        /* matching: the power written first: the cartridge multiplies the
           share in r0 by the shifted power kept at sp+76 (muls r0, r4 at
           0x081051AA) */
        wheel->spin += ((power >> 8) * (wheel->driveShare >> 4) >> value) * body->driveScale >> 8;
        if (brake > 0)
        {
            if (wheel->spin >= 0)
            {
                wheel->spin -= brake << 2;
                if (wheel->spin < 0)
                    wheel->spin = 0;
            }
            else
            {
                wheel->spin += brake << 2;
                if (wheel->spin > 0)
                    wheel->spin = 0;
            }
        }
    }

    world->lastSector = entity->node;
    entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
    if (entity->node == NO_SECTOR)
        entity->node = node;
    if (gWorldIsRace == 0)
    {
        body->momentum.y += (gBodyPull * body->mass >> 12) * step >> 11;
        Car_RunPhysics(world, entity, step);
    }
    else
    {
        height = Ground_GetHeight(world, entity->node, body->position.x >> 8, body->position.z >> 8) - body->position.y
               - GROUND_OFFSET;
        if (height > 0x1000)
            body->momentum.y += (body->mass * 9 << 7 >> 12) * step >> 11;
        else
        {
            Car_ApplyWheelGrip(world, entity, step);
            body->momentum.y = 0;
        }
    }
    if (body->orientation[1].y <= 0xF7F)
    {
        Math_CrossVector(&force, &body->orientation[1], &sMinusYAxis);
        value = Math_DotVector(&force, &body->angularMomentum) * 0x1100 >> 12;
        if (body->orientation[1].y <= 0xDFF)
            value -= 0x4000;
        Math_ScaleVector(&force, &force, -value);
        Math_AddVector(&body->angularMomentum, &body->angularMomentum, &force);
    }
    car->flags = 0;
    /* matching: the place written first in both sums: the cartridge adds
       the tripled heading into the register holding the place (adds r2,
       r2, r0 at 0x08105304, adds r3, r3, r0 at 0x08105312) */
    Car_BounceOffWalls(world, entity, (entity->place.x + body->orientation[2].x * 3) >> 8,
                 (entity->place.z + body->orientation[2].z * 3) >> 8, entity->place.y >> 8);
    before = entity->place;
    Body_Step(body, step * 2);
    if (gWorldIsRace != 0)
    {
        s16 *normal;

        if (height <= 0x1000)
            body->position.y = Ground_GetHeight(world, entity->node, body->position.x >> 8, body->position.z >> 8)
                             - GROUND_OFFSET;
        body->angularMomentum.x = 0;
        body->angularMomentum.z = 0;
        Sector_GetGroundNode(world, entity->node);
        normal = Sector_GetGroundNormal(world, entity->node);
        body->orientation[1].x = normal[0];
        body->orientation[1].y = normal[1];
        body->orientation[1].z = normal[2];
        if (body->orientation[1].y < 0)
        {
            body->orientation[1].x = -body->orientation[1].x;
            body->orientation[1].y = -body->orientation[1].y;
            body->orientation[1].z = -body->orientation[1].z;
        }
        if (body->orientation[1].y == 0)
            body->orientation[1].y = FX_ONE;
        Math_CrossVector(&body->orientation[0], &body->orientation[1], &body->orientation[2]);
        Vector_Normalize(&body->orientation[0]);
        Math_CrossVector(&body->orientation[2], &body->orientation[0], &body->orientation[1]);
        Quat_FromMatrix(body->rotation, body->orientation);
    }
    force.x = 0;
    force.y = car->centreY;
    force.z = car->centreZ;
    Math_MulVectorMatrix(&force, &force, (const s32 *)body->orientation);
    Math_SubVector(&entity->place, &body->position, &force);
    world->lastSector = entity->node;
    entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
    if (entity->node != NO_SECTOR)
    {
        if (entity->node != node
            && body->position.y - Ground_GetHeight(world, entity->node, body->position.x >> 8, body->position.z >> 8)
               > 0x8000)
        {
            s32 tries;

            Math_SubVector(&move, &entity->place, &before);
            for (tries = 6; entity->node != node && tries != 0; tries--)
            {
                Math_ScaleVector(&move, &move, 0x800);
                world->lastSector = node;
                entity->node = node;
                Math_AddVector(&entity->place, &move, &before);
                entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
            }
            Math_AddVector(&body->position, &entity->place, &force);
            if (entity->node == NO_SECTOR)
                entity->node = node;
        }
    }
    else
    {
        s32 tries;

        Math_SubVector(&move, &entity->place, &before);
        for (tries = 6; entity->node == NO_SECTOR && tries != 0; tries--)
        {
            Math_ScaleVector(&move, &move, 0x800);
            world->lastSector = node;
            entity->node = node;
            Math_AddVector(&entity->place, &move, &before);
            entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
        }
        if (entity->node == NO_SECTOR)
            entity->node = node;
        Math_AddVector(&body->position, &entity->place, &force);
    }
    if (entity->status & 4)
        Car_MeetFollowingCars(world, entity, step);
    return 1;
}
