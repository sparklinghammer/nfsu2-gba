/* What a car keeps beside its entity (struct Entity's car, entity.h): its
 * controls and gearbox, its laps, its rigid body, its four wheels, and the
 * tuned figures the race set-up works out from the handling record and the
 * parts' levels. 0x4F8 bytes.
 *
 * The units, worked out from the routines and checked on a race watched in an
 * emulator (docs/NFSU2_ENGINE.md, "Car physics"). A place is in 1/256ths, and
 * 80 of its whole units make a metre (UNITS_A_METRE). The game's second is
 * gFrameRate frames: a frame's step is 65536 / gFrameRate and Body_Step runs
 * twice, so a body moves by 32 times its velocity a game second. A velocity
 * is thus 640 a metre a second, and a speed along the heading, kept times 32,
 * is 20480 a metre a second, SPEED_UNIT (race.h) a kilometre an hour. Out of
 * a link race gFrameRate is about 1.56 times the frames really drawn a second
 * (game_frame.c): the world goes by at 0.64 of the speed shown.
 *
 * The y axis points down, so a spring's push is negative and the gravity is not.
 *
 * The forces, in the game's second. A force's unit (a spring's push, a tyre's
 * hold) is 34.13 newtons, so a car's weight is gBodyPull * mass / 2048 of them. An
 * angular velocity is 128 a radian a second and an inertia 75 a kilogram square
 * metre. The engine, the brakes, the yaw's damping and the air's drag are not
 * scaled by the step: they act once a frame, more often when frames are short.
 * Measured by scripts/measure_car_forces.py, and by scripts/predict_car_motion.py in the
 * turns and for the opponents. */
#ifndef GUARD_CAR_STATE_H
#define GUARD_CAR_STATE_H

#include "fixed_math.h"

/* What a contact does to a car. */
#define UNITS_A_METRE   20480           /* a place's 1/256ths in a metre */

#define EVENT_HIT       1
#define EVENT_HARD_HIT  3

struct TrackPoint;

struct Quaternion
{
    s32 x, y, z, w;
};

/* The rigid body, 0xC4 bytes (body_math.c). */
struct RigidBody
{
    s32 mass;                       /* +0x00: three times the kilograms */
    s32 inverseMass;                /* +0x04: 2^24 over it */
    struct Vec3 position;           /* +0x08 */
    u8 unknown_14[0x20 - 0x14];
    struct Quaternion turn;         /* +0x20: the orientation as a quaternion */
    struct Vec3 momentum;           /* +0x30 */
    u8 unknown_3C[0x48 - 0x3C];
    struct Vec3 angularMomentum;    /* +0x48 */
    struct Vec3 velocity;           /* +0x54: momentum * inverseMass; 640 a metre a second */
    Mat3 orientation;               /* +0x60: in 1/4096ths; the third row is ahead */
    u8 unknown_84[0x90 - 0x84];
    struct Vec3 angularVelocity;    /* +0x90: angularMomentum * inverseInertia; 128
                                       a radian a second */
    struct Quaternion spin;         /* +0x9C: half the angular velocity, w = 0 */
    s32 inertia;                    /* +0xAC: 75 times the kilogram square metres */
    s32 inverseInertia;             /* +0xB0: 2^24 over it */
    u8 unknown_B4[0xC0 - 0xB4];
    u32 driveScale;                 /* +0xC0: an opponent's engine force, in 1/256ths */
};

/* A wheel, 0x94 bytes (car_handling.c fills it, car_physics.c runs it). */
struct Wheel
{
    u8 unknown_00[0x0C];
    struct Vec3 contact;            /* +0x0C: where it touches, from the body's centre */
    struct Vec3 offset;             /* +0x18: its place turned with the body */
    u8 unknown_24[0x48 - 0x24];
    struct Vec3 place;              /* +0x48: from the car's centre (the handling record) */
    u8 unknown_54[0x64 - 0x54];
    s32 spin;                       /* +0x64: its rim's speed: 128 times a velocity on the player's
                                       car (Car_RunPhysics), 256 times on an opponent's,
                                       which only has wheels 0 and 2 (Car_ApplyWheelGrip).
                                       The rim answers a force as 85 kg would, an
                                       opponent's as 170 (341 in the first 200 frames) */
    s32 stiffness;                  /* +0x68: the spring's: 2,731 newtons a metre each; a depth
                                       times it / 256 is the push */
    s32 damping;                    /* +0x6C: the damper's: 171 newtons for a metre a second
                                       each; 10 less while the wheel's point rises */
    s32 driveShare;                 /* +0x70: of the engine's force, in 1/4096ths: what the
                                       spin gains a frame */
    s32 brakeForce;                 /* +0x74: what the spin loses a frame while braking: 4096
                                       is 0.05 m/s; four times it by the handbrake */
    s32 radius;                     /* +0x78: 40 cm. The hub's y plus it, less the ground's, is
                                       the depth the spring is pressed by */
    s32 slip;                       /* +0x7C: the squared slip / 256, 0 for none; the slip is a
                                       velocity, 250000 is 12.5 m/s */
    s32 gripFactor;                 /* +0x80: the most the tyre holds, over its push: in 1/4096ths
                                       for the player's, worked out each frame from
                                       sideGripBase, in 1/1024ths for an opponent's, where it
                                       never counts: the limit is always Car_ApplyWheelGrip's
                                       0x8000 */
    s32 sideGripBase;               /* +0x84 */
    s32 unusedValue;                /* +0x88: 0x700 on every wheel; read by nothing */
    s32 unusedInverse;              /* +0x8C: 2^24 over it; read by nothing */
    u32 node;                       /* +0x90: the track's node under it */
};

/* Where a car is in its lap: lineFlags (+0x0DC) by its bits. */
struct LapFlags
{
    u8 stage:2;                     /* 1 once past the first lines, 2 near the last */
    u8 onCheckpoint:1;
    u8 unknown_3:1;
    u8 onLine:1;                    /* on the finish line */
    u8 sameLane:1;                  /* the car followed is in its lane (ai_driver.c) */
    u8 unknown_6:2;
} __attribute__((packed));

#define LAP_FLAGS(car)  ((struct LapFlags *)&(car)->lineFlags)

/* CarState's flags, set by a contact and read by the AI's steering. */
#define CAR_TOUCHED         0x01        /* by any contact; the lane is looked for again */
#define CAR_WALL_LEFT       0x02        /* a side wall: the AI steers a lane up */
#define CAR_WALL_RIGHT      0x04        /* and a lane down */
#define CAR_FIND_LANE       0x08
#define CAR_AT_WALL         0x10

/* CarState's contactFlags, set by a hard contact; any ends a drag. */
#define CONTACT_WALL        0x01
#define CONTACT_CAR         0x02
#define CONTACT_ENTITY      0x04        /* Car_PushBody */
#define CONTACT_ANY         (CONTACT_WALL | CONTACT_CAR | CONTACT_ENTITY)

/* CarState's ten parts: each the points of a group of packages
 * (Car_LoadPerformance), in an order of their own. */
enum
{
    PART_CHASSIS,
    PART_DRIVETRAIN,
    PART_NITROUS,
    PART_ENGINE,
    PART_TURBO,
    PART_SUSPENSION,
    PART_BRAKES,
    PART_EXHAUST,
    PART_TIRES,
    PART_CONTROLS,
    PART_COUNT
};

struct CarState
{
    s64 heading;                    /* +0x000: the entity's heading, 2608ths of a turn's 2^15 */
    s32 x;                          /* +0x008: the entity's place as the frame began */
    s32 z;                          /* +0x00C */
    s32 unusedHeading;              /* +0x010: the entity's heading as an opponent's frame
                                       began; read by nothing */
    s32 fall[4];                    /* +0x014: each wheel's falling speed */
    s64 rainDrift;                  /* +0x024: the drops' drift as rain.c reads it; nothing
                                       ever sets it but to 0 */
    s32 steering;                   /* +0x02C: an angle in its high bits; cleared on the lane's
                                       side */
    s32 throttle;                   /* +0x030: 0 to 0x9999, in 1/32768ths of the engine's
                                       force */
    s32 braking;                    /* +0x034: lights the rear lamps */
    s32 tiltX;                      /* +0x038: the body's tilt about x, smoothed, within
                                       +-0x10000 */
    s32 tiltZ;                      /* +0x03C: and about z, within +-0xF844 */
    s32 frontLoad;                  /* +0x040: the weight the front axle carries at rest */
    s32 rearLoad;                   /* +0x044: the weight the rear axle carries */
    u8 unknown_048[0x054 - 0x048];
    s32 engineSpeed;                /* +0x054: turns a minute */
    s32 gear;                       /* +0x058: 0 reverse, 1 neutral, 2 the first forward gear
                                       (Hud_SetGear draws 0 and 1 as R and N) */
    s32 speed;                      /* +0x05C: along without its sign; SPEED_UNIT a km/h */
    s32 wheelsOnGround;             /* +0x060: Car_SettleOnGround's answer; 4 at the start */
    s32 groundHeight[4];            /* +0x064: the body over each corner */
    s32 spring[4];                  /* +0x074: the spring's speed at each corner */
    s32 wheelHeight[4];             /* +0x084 */
    u8 unknown_094[0x0A4 - 0x094];
    u8 *rims;                       /* +0x0A4: the rim's staged 40 x 40 block, allocated by
                                       car_dress.c */
    s32 wheelAngle;                 /* +0x0A8: the wheels' angle, 0x4000 a turn in its bits 8
                                       up */
    s32 steerAngle;                 /* +0x0AC: the angle to the point aimed at */
    s32 turn;                       /* +0x0B0: the path's turn ahead, scaled */
    s32 shiftDelay;                 /* +0x0B4: frames before the gear may change again */
    s32 along;                      /* +0x0B8: the speed along the heading, signed: 32 times
                                       the velocity */
    u8 unknown_0BC[0x0C0 - 0x0BC];
    s32 place;                      /* +0x0C0: 1 for the first (Race_KeepCarPlace); 0 until it
                                       is ranked */
    s32 lapDistance;                /* +0x0C4: its distance in the lap (car_transform.c) */
    s32 unusedMaximum;              /* +0x0C8: 0x7FFFFFFF at the start; read by nothing */
    u32 bestLap;                    /* +0x0CC: in frames, 0 for none yet */
    u32 lapStart;                   /* +0x0D0: the frame the lap began */
    s32 result;                     /* +0x0D4: its race time, in frames (race_time.c); its
                                       distance run while race_progress.c ranks the cars */
    s16 lane;                       /* +0x0D8: the lane it drives in: 0 to 4, 2 the middle */
    u16 unusedZero;                 /* +0x0DA: 0; read by nothing */
    s8 lineFlags;                   /* +0x0DC: bits 0-1 the lap's stage, bit 2 on the
                                       checkpoint, bit 4 on the finish line,
                                       bit 5 in the lane of the car followed */
    s8 lapsLeft;                    /* +0x0DD: 0 once it has finished (race_time.c) */
    s8 lapsForPlace;                /* +0x0DE: the laps left as places count them: lapsLeft,
                                       given back on the line */
    struct RigidBody body;          /* +0x0E0 */
    struct Wheel wheels[4];         /* +0x1A4 */
    s32 spinSum;                    /* +0x3F4: the wheels' spin summed */
    s32 parts[PART_COUNT];          /* +0x3F8: the parts' levels, 0 to 100 (PART_*); the
                                       engine's, above 63, gives the car's other engine
                                       sound */
    s32 ratio[8];                   /* +0x420: one a gear: the engine's turns for a wheel's, in
                                       1/32768ths */
    s32 driveScale;                 /* +0x440: a scale of the engine's force, in 1/32768ths:
                                       0x8000, but after a drag's shift 0xC000 (a good
                                       one) or 0xCCC */
    s32 driveTimer;                 /* +0x444: 300 after a good shift, 150 after a bad one;
                                       gFrameRate less a frame, then driveScale goes back
                                       to 0x8000 */
    s32 laneBit;                    /* +0x448: 1 << lane */
    u16 flameB;                     /* +0x44C: a flame's frame in 256ths, 0xFFFF when out;
                                       cleared when the gear changes */
    s16 flameA;                     /* +0x44E: the same, for the looping flame */
    struct Vec3 centre;             /* +0x450: the entity's point, from the body */
    s32 launch;                     /* +0x45C: the player's launch frames (player_drive); while
                                       set, only first shifts up */
    u32 flags;                      /* +0x460: CAR_*; bit 4 also while the AI drive counts
                                       stuckFrames */
    s32 upshiftSpeed;               /* +0x464: the engine speed to shift up at */
    s32 unusedDownshiftSpeed;       /* +0x468: the top engine speed less 2800/8192 of it; read
                                       by nothing (Gearbox_Shift compares forces) */
    s32 curveRange;                 /* +0x46C: the top engine speed; eight samples of the
                                       curve span it (car_curves.c) */
    s32 engineBrake;                /* +0x470 */
    s32 shiftSpeed;                 /* +0x474: compared with engineSpeed */
    s32 revBoost;                   /* +0x478: the engine's force in 1/4096ths: 0x1000, but
                                       0x1800 from a start near half the top speed; it falls
                                       by 0x80 a frame */
    s32 curve[18];                  /* +0x47C */
    u8 unknown_4C4[0x4C6 - 0x4C4];
    u16 lastButtons;                /* +0x4C6: the player's buttons a frame earlier */
    s32 stuckFrames;                /* +0x4C8: past 150 the car is put back on its path */
    s32 checkpointDistance;         /* +0x4CC: lapDistance as it came onto the checkpoint */
    s32 lineDistance;               /* +0x4D0: lapDistance as it came onto the finish line; 1 at
                                       the start */
    u32 contactFlags;               /* +0x4D4: CONTACT_* */
    s32 laneReached;                /* +0x4D8: the lane last reached, from sLaneValues */
    s32 targetLane;                 /* +0x4DC: the lane it drives to, one of the sixteen */
    struct TrackPoint *wall;        /* +0x4E0: the wall ahead (wall_ahead.c), kept */
    u32 heat;                       /* +0x4E4: the engine's heat; the race is lost at 0x6FFFF */
    s32 nitrousLeft;                /* +0x4E8 */
    u16 nitrousDrain;               /* +0x4EC: what a frame of it burns */
    u16 nitrousPower;               /* +0x4EE */
    u8 heatRise;                    /* +0x4F0: 6; the heat's rise above the limit, times 2^17
                                       over the rate */
    u8 nitrous;                     /* +0x4F1: set while the nitrous burns */
    u16 heatFallRate;               /* +0x4F2: how fast the heat falls */
    u16 laneTimer;                  /* +0x4F4: a random value, 0 to 15 */
};

#endif /* GUARD_CAR_STATE_H */
