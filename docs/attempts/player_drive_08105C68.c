/* NOT MATCHED. PlayerCar_Drive (rom:0x105C68, 4,592 bytes with its pools),
 * a car driven by its player's buttons; kept so that the next try starts
 * from it, not part of the build. Written on 2026-11-23
 * (hundred-and-seventy-eighth batch, docs/NFSU2_DECOMPILATION.md).
 * car_contacts.c's racing car routine calls it each frame with the car's
 * entry of 0x030059A8 (the buttons, link_session.c copies them) and of
 * 0x03005524 (the transmission, 0 automatic), and the frame step.
 *
 * The buttons newly pressed are kept apart (+0x4C6 the last ones), and
 * each control is a test of BitTests_Match's row (0 accelerate, 1 brake,
 * 4 and 5 gear down and up, 6 handbrake, 7 nitrous; the row is the
 * transmission, three further in a drag). Steering: a drag's lane
 * (ai_steer.c's Car_SteerToLane), else left and right add 0xC800 a frame
 * up to 0x80000 and nothing held centres it; once the race is over
 * (0x03005950) the buttons are 0x20 and the car brakes. The speed along
 * the heading (+0xB8, its size at +0x5C) feeds the PLAYER STATS distance
 * and fastest speed. With the automatic box the brake held below 0x3000
 * engages reverse (gear 0) and the accelerator held there engages first
 * (gear 2); in reverse the brake opens the throttle. The throttle opens
 * by 0x2000 a frame up to 0x9999. Nitrous (not in a drift, above
 * neutral, while +0x4E8 lasts) plays events 0x0A and 0x08. The slip
 * between the velocity's and the heading's angles damps the yaw
 * (0x08787100) and lowers the rear wheels' side grip (0x0878713C). In
 * neutral the engine revs freely by the throttle, and its top sets a
 * launch (+0x45C, 15 frames of low side grip once moving); in gear it
 * follows the wheels through the gear's ratio (+0x420), the difference
 * kept to +-1000 a frame and the rest given back as a drive on the
 * wheels. The torque (car_curves.c's curve, the boost +0x478, halved at
 * the top, the nitrous' +0x4EE) times the throttle, the ratio, the
 * handling record's +0x58 and the drag's shift bonus (+0x440, +0x444)
 * spins the wheels; the engine brakes by +0x470; the handbrake stops the
 * rear wheels and the brake all four. Then, as in ai_drive_08104B80.c:
 * the sector, the pull 0x03006138 and the car's frame, the righting
 * torque, the cars' paths test; a car slower than 0xA0 with no pedal is
 * stopped dead; the walls (car_wall_hit.c's Car_HitWalls), the body moved
 * twice, the place and the six halvings when the sector is lost or the
 * car is more than 0x8000 above the ground. The air drag (the handling
 * record's +0x11C) slows it, the heading is kept, the engine's sound
 * follows its speed (Sound_SetEffectRate with the context's engine sound), and
 * four wheels slipping past 250000 (0x22551 in a drift) burn rubber
 * (PLAYER STATS, the context's +0x3AC flag, event 0x10). Gears: in a
 * drag 4 and 5 shift by hand and shift_hint.c's Car_GetShiftHint judges the
 * shift (a bad one: drive 0xCCC for 150 frames and the gear back; a good
 * one: 0xC000 for 300); with the automatic box gearbox.c's Gearbox_Shift
 * outside reverse; by hand 4 and 5 within reverse and the top gear.
 * Answers 1. Readings by the code.
 *
 * Not matched: 562 lines of the side-by-side listing with registers kept,
 * 74 with registers and stack offsets masked; 4,616 bytes against the
 * cartridge's 4,592. What matches in shape: the buttons and the
 * transmission taken as words (no truncation at the entry), the forward
 * speed's dot product through the car (&car->body), the slow-and-no-
 * accelerator test as a bitwise & of the two conditions, the handbrake's
 * loop indexing the wheels (agbcc strength-reduces it to two pointers),
 * the brake loop through a wheel pointer (not reduced), the engine's
 * sound worked out before the call, and gcse.c's copies of eleven
 * addresses at the end of each branch of the neutral and launch code,
 * which this spelling reproduces. What does not: the brake taken from the
 * test (cmp, beq, movs #1 in the cartridge, the (x | -x) >> 31 idiom
 * here), the retry loops' &move kept in a register here, the side grip's
 * addresses worked out from each other here, register allocation.
 *
 * Reworked in the four-hundred-and-thirty-second batch (2026-12-05,
 * scratch pd432.py to pd432c.py): 528 lines, 178 masked, and the
 * cartridge's 4,592 bytes. The fastest speed is read once into a
 * variable: the cartridge loads car->speed once for the comparison,
 * the store and the division, where reading the field three times
 * reloads it after the store. Of eleven variables tried for it only
 * `tries` gives the size (528 lines): `i`, `gear` and `drive` give
 * 559, a new variable or a block's 599, `rise` 664 and `yaw` 714.
 * Assigning it inside the comparison, either way round, changes
 * nothing. What is left is register allocation from the entry (the
 * buttons in r4 on the cartridge, r7 here) and one stack slot: the
 * cartridge's frame is 140 bytes, 136 here, because it keeps gcse's
 * copy of `&entity->state` (entity + 0x8C) at sp+136 (0x08106356)
 * where this build keeps it in r4.
 *
 * Reworked in the four-hundred-and-sixty-seventh batch (scratch
 * websplit.py, re467.py, re467b.py): each of the four gear blocks (the
 * drag race's down and up, the manual box's down and up) declares a
 * `gear` of its own. Aligned by difflib, 119 instructions differ with
 * the registers masked (120 before) and 421 without (450); 498 lines of
 * the side-by-side listing (176 masked, 178 before), the cartridge's
 * 4,592 bytes. Any split that gives the drag race's gear up its own
 * variable gives these counts; the down blocks alone do not (120).
 * Negative: the fastest speed's block read through the field, a block's
 * `speed`, a `context` copy of gContext or both gives 121 and 4,616 or
 * 4,668 bytes; `tries` stays. Read, not solved: the cartridge loads
 * &gContext into r7 and gContext into r5 before car->speed (0x08105E3A
 * to 0x08105E44), and keeps &gContext in r7 for the gear code
 * (0x08105E7E); here car->speed comes first and &gContext is in r8.
 *
 * Reworked in the four-hundred-and-seventy-fifth batch (scratch
 * permute.py, a permuter of rewrites that keep the meaning): the stopped
 * car's velocity is cleared before its momentum. The cartridge's first
 * copy of sZeroVector goes through the address it keeps at sp+120
 * (0x08106820), the velocity's here; the momentum's came first before.
 * Aligned by difflib, 118 instructions differ with the registers masked
 * (119) and 420 without (421); 497 lines side by side (498), 4,592
 * bytes. The permuter's other 126 single rewrites from there (operands
 * commuted, comparisons flipped, `x op= e` written out or split,
 * neighbouring stores swapped): none lower.
 *
 * Four-hundred-and-eightieth batch (Transmuter, 20 minutes): five
 * signed shifts written as divisions (`>> 12`, `>> 30`, `>> 9`, `>> 10`
 * and `>> 6`) give 92 masked aligned and 325 raw, but 4,664 bytes
 * against the cartridge's 4,592. Refused: a signed division
 * by a power of two compiles to `cmp; bge; adds 2^n-1; asrs`, and the
 * cartridge shifts at once (`asrs r0, r0, #12` at 0x08106312,
 * `asrs r0, r0, #9` at 0x08106552; its `bge` guard absolute values and
 * bounds): the counts fall through a shift elsewhere. A
 * ground height taken out of a `&&` was refused as well (the call
 * would always run).
 *
 * Four-hundred-and-eighty-second batch (Transmuter): the body's pull
 * written `gBodyPull * body->mass`, as the cartridge loads `gBodyPull`
 * (0x08106770) before the mass (0x08106774): 117 masked aligned (118),
 * 418 raw (420), 494 lines (497), 4,592 bytes. Refused from the same
 * candidate: the ground height taken out of its `&&` again.
 *
 * To try it: a file of its own at 0x105C68, after shift_hint.c (it
 * covers 0x105C68..0x106E58, before race_progress.c's Car_SettleInPlace),
 * and scripts/match_functions.py. */
#include "global.h"
#include "fixed_math.h"

/* A car's rigid body (body_math.c), as far as this file uses it. */
struct Body
{
    s32 mass;                   /* +0x00 */
    u8 unknown_04[0x08 - 0x04];
    struct Vec3 position;       /* +0x08 */
    u8 unknown_14[0x30 - 0x14];
    struct Vec3 momentum;       /* +0x30 */
    u8 unknown_3C[0x48 - 0x3C];
    struct Vec3 angularMomentum;    /* +0x48 */
    struct Vec3 velocity;       /* +0x54 */
    struct Vec3 orientation[3]; /* +0x60: its rows; the second is up, the third ahead */
    u8 unknown_84[0x90 - 0x84];
    struct Vec3 spin;           /* +0x90: its turning speed */
    u8 unknown_9C[0xC4 - 0x9C];
};

/* A wheel, 148 bytes from the car's +0x1A4. */
struct Wheel
{
    u8 unknown_00[0x64];
    s32 spin;                   /* +0x64 */
    u8 unknown_68[0x70 - 0x68];
    s32 driveShare;             /* +0x70: the share of the engine's power its spin takes */
    s32 brakeForce;             /* +0x74 */
    u8 unknown_78[0x7C - 0x78];
    s32 slip;                   /* +0x7C */
    s32 gripFactor;               /* +0x80 */
    s32 sideGripBase;           /* +0x84 */
    u8 unknown_88[0x94 - 0x88];
};

/* A car's state block, behind its entity's +0x8C. */
struct CarState
{
    s64 heading;                /* +0x000 */
    u8 unknown_008[0x02C - 0x008];
    s32 steering;                  /* +0x02C */
    s32 throttle;               /* +0x030: up to 0x9999 */
    s32 braking;                  /* +0x034 */
    u8 unknown_038[0x054 - 0x038];
    s32 engineSpeed;            /* +0x054 */
    s32 gear;                   /* +0x058: 0 reverse, 1 neutral, 2 the first forward gear */
    s32 speed;                  /* +0x05C */
    u8 unknown_060[0x0A8 - 0x060];
    s32 wheelAngle;              /* +0x0A8 */
    u8 unknown_0AC[0x0B4 - 0x0AC];
    s32 shiftDelay;             /* +0x0B4 */
    s32 along;                  /* +0x0B8: the speed along the heading, signed */
    u8 unknown_0BC[0x0E0 - 0x0BC];
    struct Body body;           /* +0x0E0 */
    struct Wheel wheels[4];     /* +0x1A4 */
    s32 spinSum;                /* +0x3F4 */
    u8 unknown_3F8[0x420 - 0x3F8];
    s32 ratio[8];               /* +0x420: one a gear */
    s32 driveScale;             /* +0x440: 0x8000, more or less after a drag's shift */
    s32 driveTimer;             /* +0x444: frames before it goes back to 0x8000 */
    u8 unknown_448[0x44C - 0x448];
    u16 flameB;                 /* +0x44C: cleared when the gear changes */
    u8 unknown_44E[0x454 - 0x44E];
    s32 centreY;                /* +0x454 */
    s32 centreZ;                /* +0x458 */
    s32 launch;                 /* +0x45C: 15 when the engine hit its top in neutral */
    u32 flags;                  /* +0x460 */
    u8 unknown_464[0x46C - 0x464];
    s32 curveRange;             /* +0x46C: the engine's top speed */
    s32 engineBrake;            /* +0x470 */
    u8 unknown_474[0x478 - 0x474];
    s32 revBoost;               /* +0x478: 0x1000, 0x1800 near half the top speed in neutral */
    s32 curve[10];              /* +0x47C: the torque, nine samples over the engine's speed */
    u8 unknown_4A4[0x4C6 - 0x4A4];
    u16 lastButtons;            /* +0x4C6 */
    u8 unknown_4C8[0x4E8 - 0x4C8];
    s32 nitrousLeft;            /* +0x4E8 */
    u8 unknown_4EC[0x4EE - 0x4EC];
    u16 nitrousPower;           /* +0x4EE: set from the nitrous level (nitrous.c) */
    u8 unknown_4F0;
    u8 nitrous;                 /* +0x4F1: set while the nitrous burns (nitrous.c) */
};

struct Entity
{
    u16 number;                 /* +0x00 */
    u8 unknown_02[0x0C - 0x02];
    struct Vec3 place;          /* +0x0C */
    u8 unknown_18[0x2C - 0x18];
    s32 heading;                /* +0x2C: a turn in its bits 8 to 21 */
    u8 unknown_30[0x78 - 0x30];
    u16 node;                   /* +0x78 */
    u8 unknown_7A[0x89 - 0x7A];
    u8 model;                   /* +0x89 */
    u8 unknown_8A[0x8C - 0x8A];
    struct CarState *state;     /* +0x8C */
    u8 unknown_90[0xA4 - 0x90];
};

struct World
{
    u8 unknown_00[0x3C];
    struct Entity *entities;    /* +0x3C */
    u8 unknown_40[0xEA - 0x40];
    u16 lastSector;             /* +0xEA */
};

/* A car's handling record, 332 bytes at 0x08784EC0. */
struct CarHandling
{
    u8 unknown_00[0x54];
    s32 gears;                  /* +0x54: the highest gear */
    s32 driveFactor;            /* +0x58 */
    u8 unknown_5C[0x68 - 0x5C];
    s32 idleSpeed;              /* +0x68: the engine's lowest speed */
    u8 unknown_6C[0x11C - 0x6C];
    s32 drag;                   /* +0x11C */
    u8 unknown_120[0x148 - 0x120];
    s32 yawDamping;             /* +0x148 */
};

/* A curve of evenly spaced samples (curve.c). */
struct Curve
{
    s32 count;
    s32 start;
    s32 end;
    const s32 *samples;
};

extern const struct CarHandling sCarHandling[];
extern s32 gRacePhase;                      /* the display's state */
extern s32 gPlayerIndex;                    /* the player's index */
extern struct World gShownScreen;
extern struct Entity *gPlayerEntity;        /* the player's entity */
extern s32 gFrameRate;                      /* a frame step of its own */
extern s32 gExitCode;                       /* the front end's exit code */
extern s32 gLinkMode;                       /* 1 or 2 in a link game */
extern s32 gSkipGrounding;                  /* set, the cars are not put on the ground */
extern s32 gBodyPull;                       /* a pull on the body */
extern s32 gPlayerTilt;
extern const struct Vec3 sMinusYAxis;
extern const struct Vec3 sZeroVector;           /* a vector of zeros */
extern const struct Curve sYawDampingCurve;     /* the yaw damping against the slip */
extern const struct Curve sRearSideGripCurve;   /* the rear wheels' side grip against the slide */

bool32 Race_IsDrag(void);
bool32 Race_IsLinked(void);
bool32 Race_IsDrift(void);
s32 Traffic_SpawnByPlayer(struct World *world);
void BitTests_SetRow(bool32 unused, s32 row);
bool32 BitTests_Match(u16 buttons, u16 pressed, u16 test);
s32 Math_Reciprocal(s32 value);
s32 Car_SteerToLane(struct World *world, struct Entity *entity, struct CarState *car, u32 keys);
s32 Math_ArcTangent(s32 y, s32 x);
s32 Vector_Normalize(struct Vec3 *v);
void Sound_PlayEvent(s32 event, s32 unknown1);
u16 World_FindSectorFrom(struct World *world, u32 node, s32 x, s32 y, s32 z);
void Car_RunPhysics(struct World *world, struct Entity *entity, s32 step);
void Car_MeetFollowingCars(struct World *world, struct Entity *entity, s32 step);
void Car_HitWalls(struct World *world, struct Entity *entity, s32 step);
void Body_Step(struct Body *body, s32 step);
s32 Ground_GetHeight(struct World *world, u32 node, s32 x, s32 z);
void Sound_SetEffectRate(s32 id, s32 value);
void Sound_StopEffect(s32 id);
s32 Car_GetShiftHint(struct World *world, struct Entity *entity, bool32 force);
void Gearbox_Shift(struct World *world, struct Entity *entity);

#define SCREEN_RESULTS  11
#define CURVE_STEPS     8
#define NO_SECTOR       0xFFFF
#define KEY_RIGHT       0x10
#define KEY_LEFT        0x20
#define GEAR_REVERSE    0
#define GEAR_NEUTRAL    1
#define GEAR_FIRST      2
#define ACT_ACCELERATE  0           /* the tests of BitTests_Match's row */
#define ACT_BRAKE       1
#define ACT_GEAR_DOWN   4
#define ACT_GEAR_UP     5
#define ACT_HANDBRAKE   6
#define ACT_NITROUS     7
#define ABS(x)          ((x) < 0 ? -(x) : (x))

/* A car's gear set: car_parts.c's Car_SetState, inlined. */
static inline void SetGear(struct CarState *car, s32 gear)
{
    if (gRacePhase == SCREEN_RESULTS)
        return;
    if (car->gear != gear)
    {
        if (car == gShownScreen.entities[gPlayerIndex].state)
        {
            gContext->playerShifted = 1;
            gContext->playerChangedGear = 1;
        }
        car->flameB = 0;
    }
    car->gear = gear;
}

/* The car's torque curve read at value: car_curves.c's Car_ReadCurve, inlined. */
static inline s32 ReadCurve(struct Entity *entity, s32 value)
{
    struct CarState *car = entity->state;
    s32 step = car->curveRange >> 3;
    s32 i = value / step;
    s32 low;

    if (i > CURVE_STEPS)
        return 0;
    low = car->curve[i];
    return low + ((car->curve[i + 1] - low) * (value - i * step)) / step;
}

/* A curve read at x: curve.c's Curve_Read, inlined. */
static inline s32 ReadSamples(const struct Curve *curve, s32 x)
{
    s32 step = (curve->end - curve->start) / (curve->count - 1);
    s32 i = (x - curve->start) / step;
    s32 low;

    if (i <= 0)
        return curve->samples[0];
    if (i >= curve->count)
        return curve->samples[curve->count - 1];
    low = curve->samples[i];
    return low + ((curve->samples[i + 1] - low) * (x - i * step)) / step;
}

/* The accelerator: the throttle opened while it is held. */
static inline void Accelerate(struct Entity *entity, struct CarState *car, u16 buttons, u16 pressed)
{
    s32 held = BitTests_Match(buttons, pressed, ACT_ACCELERATE);

    if (held)
    {
        if (entity->number == gPlayerIndex)
            gContext->playerAccelerating = 1;
        car->throttle += 0x2000;
    }
    else
    {
        if (entity->number == gPlayerIndex && gContext->playerAccelerating)
        {
            gContext->playerAccelerating = held;
            gContext->playerShifted = 1;
        }
        car->throttle = 0;
    }
}

/* rom:0x105C68 -- a car driven by its player's buttons for a frame:
 * steering, pedals, nitrous, engine, wheels, body and gears; answers 1. */
s32 PlayerCar_Drive(struct World *world, struct Entity *entity, u32 buttons, u32 transmission, s32 frames)
{
    struct Vec3 v;
    struct Vec3 move;
    struct Vec3 before;
    const struct CarHandling *handling = &sCarHandling[entity->model];
    struct CarState *car = entity->state;
    struct Body *body = &car->body;
    s32 along;
    s32 ratio;
    s32 length;
    s32 step;
    u16 node = entity->node;
    s32 yaw;
    s32 extra = 0;
    bool32 automatic = FALSE;
    s32 slipLimit = 250000;
    u16 pressed = buttons & ~car->lastButtons;
    s32 slip;
    s32 rise;
    s32 power;
    s32 drive;
    s32 i;
    s32 tries;
    bool32 handbrake;

    car->lastButtons = buttons;
    if (!Race_IsDrag() && !Race_IsDrift() && gPlayerEntity == entity)
        Traffic_SpawnByPlayer(world);
    if (!Race_IsDrag() && transmission == 0)
        automatic = TRUE;
    car->shiftDelay--;
    BitTests_SetRow(automatic, transmission);
    step = Math_Reciprocal(frames << 8);
    if (step > 0xC00)
        step = 0xC00;
    ratio = car->ratio[car->gear];
    car->braking = 0;
    car->driveTimer -= gFrameRate;
    if (car->driveTimer < 0)
    {
        car->driveScale = 0x8000;
        car->driveTimer = 0;
    }

    if (gExitCode == 0)
    {
        if (Race_IsDrag())
            car->steering += Car_SteerToLane(world, entity, car, buttons);
        else
        {
            s32 turn = 0;

            if (buttons & KEY_LEFT)
            {
                if (car->steering > 0)
                    car->steering = 0;
                if (car->steering > -0x80000)
                    turn = -0xC800;
            }
            else if (buttons & KEY_RIGHT)
            {
                if (car->steering < 0)
                    car->steering = 0;
                if (car->steering < 0x80000)
                    turn = 0xC800;
            }
            else
                car->steering = 0;
            car->steering += turn;
        }
    }
    else
    {
        buttons = KEY_LEFT;
        car->braking = 1;
    }

    along = Math_DotVector(&car->body.velocity, &car->body.orientation[2]) << 5;
    car->along = along;
    car->speed = ABS(along);
    if (!Race_IsLinked() && gLinkMode == 0)
    {
        gContext->raceDistance += car->speed >> 12;
        gContext->stats[STAT_DISTANCE] = gContext->raceDistance >> 16;
    }
    /* matching: the speed is read once into the retries' counter; the
     * cartridge compares, stores and divides that one load
     * (0x08105E44 to 0x08105E50), and only this variable gives its size */
    tries = car->speed;
    if (tries > gContext->raceFastest)
    {
        gContext->raceFastest = tries;
        gContext->stats[STAT_FASTEST] = tries / 0x2393;
    }

    if (gExitCode == 0)
    {
        if (!Race_IsDrag() && automatic)
        {
            if (car->gear == GEAR_REVERSE)
            {
                s32 forward = BitTests_Match(buttons, pressed, ACT_ACCELERATE);

                if (forward)
                {
                    if (entity->number == gPlayerIndex)
                        gContext->playerAccelerating = 1;
                    if (ABS(along) <= 0x2FFF)
                        SetGear(car, GEAR_FIRST);
                    car->braking = 1;
                }
                else if (gContext->playerAccelerating && entity->number == gPlayerIndex)
                {
                    gContext->playerAccelerating = forward;
                    gContext->playerShifted = 1;
                }
                if (BitTests_Match(buttons, pressed, ACT_BRAKE) && car->braking == 0)
                    car->throttle += 0x2000;
                else
                    car->throttle = 0;
            }
            else
            {
                if (BitTests_Match(buttons, pressed, ACT_BRAKE))
                {
                    s32 forward = BitTests_Match(buttons, pressed, ACT_ACCELERATE);

                    if ((ABS(along) <= 0x2FFF) & !forward)
                        SetGear(car, GEAR_REVERSE);
                    car->braking = 1;
                }
                Accelerate(entity, car, buttons, pressed);
            }
        }
        else
        {
            car->braking = BitTests_Match(buttons, pressed, ACT_BRAKE) ? TRUE : FALSE;
            Accelerate(entity, car, buttons, pressed);
        }
    }

    if (!Race_IsDrift())
    {
        if (BitTests_Match(buttons, pressed, ACT_NITROUS) && car->nitrousLeft > 1 && car->gear > GEAR_NEUTRAL)
        {
            if (!car->nitrous && entity->number == gPlayerIndex)
                Sound_PlayEvent(0x0A, 1);
            car->nitrous = TRUE;
        }
        else if (car->nitrous)
        {
            car->nitrous = FALSE;
            if (entity->number == gPlayerIndex)
                Sound_PlayEvent(0x08, 1);
        }
        if (car->nitrous && car->nitrousLeft == 0)
        {
            car->nitrous = FALSE;
            if (entity->number == gPlayerIndex)
                Sound_PlayEvent(0x08, 1);
        }
    }

    slip = Math_ArcTangent(body->velocity.x, body->velocity.z)
         - Math_ArcTangent(body->orientation[2].x, body->orientation[2].z);
    if (slip > 0x2000)
        slip -= 0x4000;
    if (slip < -0x2000)
        slip += 0x4000;
    yaw = body->spin.y << 4;
    if (slip * yaw > 0)
        body->angularMomentum.y -= ReadSamples(&sYawDampingCurve, ABS(slip)) * (handling->yawDamping * yaw >> 12)
                                 >> 12;
    power = (ABS(slip) * 0x733 + ABS(yaw) * 0x8CD) >> 12;
    power = ReadSamples(&sRearSideGripCurve, power);
    power = ((power - 0x1000) >> 1) + 0x1000;
    car->wheels[0].gripFactor = car->wheels[0].sideGripBase;
    car->wheels[1].gripFactor = car->wheels[1].sideGripBase;
    car->wheels[3].gripFactor = car->wheels[2].gripFactor = car->wheels[2].sideGripBase * power >> 12;
    v = body->velocity;
    length = Vector_Normalize(&v);

    if (car->gear == GEAR_NEUTRAL)
    {
        if (car->engineSpeed == car->curveRange)
            car->launch = 15;
        else
        {
            car->launch = 0;
            if (ABS((car->curveRange >> 1) - car->engineSpeed) <= 0x12B)
                car->revBoost = 0x1800;
            else
                car->revBoost = 0x1000;
        }
    }
    else if (car->launch != 0)
    {
        if (length > 0x800 || car->engineSpeed <= 0x1387)
            car->launch = 0;
        else
        {
            car->launch--;
            for (i = 3; i >= 0; i--)
                car->wheels[i].gripFactor = 0x80;
        }
    }

    if (car->throttle > 0x9999)
        car->throttle = 0x9999;
    if (ratio == 0)
        rise = (car->throttle << 1) - 300;
    else
        rise = (s32)(((s64)((car->spinSum >> 8) * 0x109A) * ratio) >> 30) / 6 - car->engineSpeed;
    if (rise > 1000)
    {
        extra = (rise - 1000) * (-ratio >> 4) >> 9;
        rise = 1000;
    }
    if (rise < -1000)
    {
        extra = -((1000 - rise) * (-ratio >> 4) >> 9);
        rise = -1000;
    }
    car->engineSpeed += rise;
    if (car->engineSpeed > car->curveRange)
        car->engineSpeed = car->curveRange;
    if (car->engineSpeed < handling->idleSpeed)
        car->engineSpeed = handling->idleSpeed;
    if (car->revBoost > 0x1000)
        car->revBoost -= 0x80;
    drive = ReadCurve(entity, car->engineSpeed) * car->revBoost;
    power = drive >> 12;
    if (car->engineSpeed == car->curveRange)
        power = drive >> 13;
    if (car->nitrous)
        power = power * car->nitrousPower >> 12;
    drive = ((((s64)(car->throttle * power) * ratio >> 15) * handling->driveFactor >> 15) * car->driveScale) >> 15;
    if (car->gear > GEAR_NEUTRAL)
        drive -= car->engineBrake * car->engineSpeed;
    else if (car->gear <= GEAR_REVERSE)
        drive += car->engineBrake * car->engineSpeed;
    handbrake = BitTests_Match(buttons, pressed, ACT_HANDBRAKE);
    drive >>= 10;
    if (handbrake)
    {
        for (i = 2; i < 4; i++)
        {
            if (car->wheels[i].spin >= 0)
            {
                car->wheels[i].spin -= car->wheels[i].brakeForce << 2;
                if (car->wheels[i].spin < 0)
                    car->wheels[i].spin = 0;
            }
            else
            {
                car->wheels[i].spin += car->wheels[i].brakeForce << 2;
                if (car->wheels[i].spin > 0)
                    car->wheels[i].spin = 0;
            }
        }
    }
    power = drive + extra;
    for (i = 0; i < 4; i++)
    {
        struct Wheel *wheel = &car->wheels[i];

        wheel->spin += (wheel->driveShare >> 4) * power >> 8;
        if (car->braking > 0)
        {
            if (wheel->spin >= 0)
            {
                wheel->spin -= wheel->brakeForce;
                if (wheel->spin < 0)
                    wheel->spin = 0;
            }
            else
            {
                wheel->spin += wheel->brakeForce;
                if (wheel->spin > 0)
                    wheel->spin = 0;
            }
        }
    }

    world->lastSector = entity->node;
    if ((entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z))
        == NO_SECTOR)
        entity->node = node;
    gSkipGrounding = 1;
    /* matching: the pull written first: the cartridge loads gBodyPull
       (0x08106770) before the body's mass (0x08106774) */
    body->momentum.y += (gBodyPull * body->mass >> 12) * step >> 11;
    Car_RunPhysics(world, entity, step);
    if (body->orientation[1].y <= 0xF7F)
    {
        s32 back;

        Math_CrossVector(&v, &body->orientation[1], &sMinusYAxis);
        back = Math_DotVector(&v, &body->angularMomentum) * 0x1100 >> 12;
        if (body->orientation[1].y <= 0xDFF)
            back -= 0x4000;
        Math_ScaleVector(&v, &v, -back);
        Math_AddVector(&body->angularMomentum, &body->angularMomentum, &v);
    }
    Car_MeetFollowingCars(world, entity, step);
    if (length <= 0x9F && !(car->flags & 1) && !BitTests_Match(buttons, pressed, ACT_ACCELERATE)
        && !BitTests_Match(buttons, pressed, ACT_BRAKE))
    {
        /* matching: the velocity cleared first: the cartridge's first copy of
           sZeroVector goes through the address kept at sp+120 (0x08106820),
           which holds the velocity's here */
        body->velocity = sZeroVector;
        body->momentum = sZeroVector;
        body->angularMomentum = sZeroVector;
        body->spin = sZeroVector;
        car->wheels[0].spin = 0;
        car->wheels[1].spin = 0;
        car->wheels[2].spin = 0;
        car->wheels[3].spin = 0;
    }
    car->flags &= 8;
    Car_HitWalls(world, entity, step);
    before = entity->place;
    Body_Step(body, step);
    Body_Step(body, step);
    v.x = 0;
    v.y = car->centreY;
    v.z = car->centreZ;
    Math_MulVectorMatrix(&v, &v, (const s32 *)body->orientation);
    Math_SubVector(&entity->place, &body->position, &v);
    world->lastSector = entity->node;
    entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
    if (entity->node != NO_SECTOR)
    {
        if (entity->node != node
            && body->position.y - Ground_GetHeight(world, entity->node, body->position.x >> 8, body->position.z >> 8)
               > 0x8000)
        {
            Math_SubVector(&move, &entity->place, &before);
            tries = 6;
            while (entity->node != node && tries != 0)
            {
                Math_ScaleVector(&move, &move, 0x800);
                world->lastSector = node;
                entity->node = node;
                Math_AddVector(&entity->place, &move, &before);
                entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
                tries--;
            }
            goto moved;
        }
    }
    else
    {
        Math_SubVector(&move, &entity->place, &before);
        tries = 6;
        while (entity->node == NO_SECTOR && tries != 0)
        {
            Math_ScaleVector(&move, &move, 0x800);
            world->lastSector = node;
            entity->node = node;
            Math_AddVector(&entity->place, &move, &before);
            entity->node = World_FindSectorFrom(world, entity->node, entity->place.x, entity->place.y, entity->place.z);
            tries--;
        }
    moved:
        Math_AddVector(&body->position, &entity->place, &v);
        if (entity->node == NO_SECTOR)
            entity->node = node;
    }

    {
        s32 slow = length >> 3;

        Math_ScaleVector(&v, &v, (slow * slow >> 16) * handling->drag >> 6);    /* not the velocity */
    }
    Math_SubVector(&body->velocity, &body->velocity, &v);
    Math_ScaleVector(&body->momentum, &body->velocity, body->mass);
    car->wheelAngle += along;
    if (entity->number == gPlayerIndex)
        gPlayerTilt = 0;
    car->heading = Math_ArcTangent(car->body.orientation[2].x >> 4, car->body.orientation[2].z >> 4);
    entity->heading = car->heading * 2608 >> 4;
    entity->heading = car->heading << 8;
    if (Race_IsDrift())
        slipLimit = 0x22551;
    if (entity->number == gPlayerIndex)
    {
        s32 engine = car->engineSpeed;

        if (engine < 0)
            engine = 0;
        else if (engine > car->curveRange)
            engine = car->curveRange;
        engine = engine * 700 / car->curveRange + 400;
        Sound_SetEffectRate(gContext->engineSound, engine);
    }
    if ((car->wheels[0].slip + car->wheels[1].slip + car->wheels[2].slip + car->wheels[3].slip) >> 2 > slipLimit)
    {
        gContext->raceRubber++;
        gContext->stats[STAT_RUBBER] = gContext->raceRubber >> 6;
        if (gContext->burningRubber[entity->number] == 0)
        {
            gContext->burningRubber[entity->number] = 1;
            if (entity->number == gPlayerIndex)
                Sound_PlayEvent(0x10, 1);
        }
        if (entity->number == gPlayerIndex)
            Sound_SetEffectRate(0x10, car->speed / 5000 + 2000);
    }
    else
    {
        gContext->burningRubber[entity->number] = 0;
        if (entity->number == gPlayerIndex)
            Sound_StopEffect(0x10);
    }

    if (Race_IsDrag())
    {
        /* matching: each gear block has a `gear` of its own; one variable
         * for the four blocks gives 120 instructions apart, against 119 */
        if (BitTests_Match(buttons, pressed, ACT_GEAR_DOWN))
        {
            s32 gear = car->gear - 1;

            if (gear < 0)
                gear = 0;
            SetGear(car, gear);
        }
        if (BitTests_Match(buttons, pressed, ACT_GEAR_UP))
        {
            s32 gear = car->gear + 1;

            if (gear <= handling->gears)
            {
                s32 shift;

                SetGear(car, gear);
                shift = Car_GetShiftHint(world, entity, transmission);
                if (shift == -1)
                {
                    car->driveScale = 0xCCC;
                    car->driveTimer = 150;
                    SetGear(car, gear - 1);
                }
                if (shift == 1)
                {
                    car->driveScale = 0xC000;
                    car->driveTimer = 300;
                }
            }
        }
    }
    else if (automatic)
    {
        if (car->gear != GEAR_REVERSE)
            Gearbox_Shift(world, entity);
    }
    else if (BitTests_Match(buttons, pressed, ACT_GEAR_DOWN))
    {
        s32 gear = car->gear - 1;

        if (gear < 0)
            gear = 0;
        SetGear(car, gear);
    }
    else if (BitTests_Match(buttons, pressed, ACT_GEAR_UP))
    {
        s32 gear = car->gear + 1;

        if (gear > handling->gears)
            gear = handling->gears;
        SetGear(car, gear);
    }
    return 1;
}
