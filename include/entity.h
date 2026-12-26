/* An entity of the race: a car, a traffic vehicle, a thrown object, a
 * trigger, a lamp. 164 bytes; the world's array (struct World, +0x3C) holds
 * the four cars first, then what the track places, then a pool of free ones
 * that entities.c hands out.
 *
 * Some kinds use a few of the last words for something of their own, where a
 * car has its height or its lines: the file that does names them beside its
 * constants (traffic.c, track_routines.c, car_checkpoint.c). */
#ifndef GUARD_ENTITY_H
#define GUARD_ENTITY_H

#define NO_ENTITY       0xFFFF

struct CarState;

/* An entity's state. A routine may read them its own way: for a turning
 * object, 3 is set off again. */
enum
{
    ENTITY_NEW,                 /* its routine sets it up */
    ENTITY_RUNNING,
    ENTITY_FINISHED,            /* a car past its last line */
    ENTITY_THROWN,              /* a vehicle a contact sent flying */
    ENTITY_OUT,                 /* a car out of a lap knock-out */
    ENTITY_PLAYER = 0x100       /* the player's car, running */
};

/* Entity.status. A free entity has none of them. */
#define STATUS_IN_USE   0x001
#define STATUS_RUN      0x002   /* its routine is called every frame (World_RunEntities);
                                   without it, only when the renderer comes to it */
#define STATUS_SHOWN    0x004   /* the renderer may draw it: taken from the car the camera
                                   is in */
#define STATUS_FINDABLE 0x008   /* Entity_FindNearby looks at it */
#define STATUS_PUSHED   0x020   /* Entity_PushPartner damages it; nothing sets it by name */
#define STATUS_LIVE     (STATUS_IN_USE | STATUS_RUN | STATUS_SHOWN)

/* Entity.type, the place of its routine in sEntityRoutines. Only these are ever
 * given: in the tracks' placements, or by the routine that makes the entity. */
enum
{
    TYPE_PLAYER,                /* the player's car, and over a link the others' */
    TYPE_TRACK_PART = 4,        /* one of the track's sectors drawn as an entity (FLAG_SECTOR) */
    TYPE_TRACK_PART_B = 12,     /* the same routine; what tells it from 4 is not known */
    TYPE_EMPTY_CAR = 14,        /* a car's place that nobody takes */
    TYPE_TRIGGER = 16,          /* turns the view to itself as the player comes by */
    TYPE_BURST = 22,            /* the flash where a thrown object ends (Burst_Spawn) */
    TYPE_FINISH_LINE = 28,      /* counts the laps */
    TYPE_CHECKPOINT,
    TYPE_SCENERY = 40,          /* landmarks, lamps, trees */
    TYPE_CAR_ON_PATH,           /* an opponent, or the car shown in the garage */
    TYPE_SPAWN_AHEAD,           /* where traffic appears, ahead of the cars */
    TYPE_GARAGE_PLACE,          /* the garage's other three cars, not shown */
    TYPE_SPAWN = 45,            /* where traffic appears */
    TYPE_THROWN = 51,           /* a thrown object (ThrownObject_Spawn) */
    TYPE_PIECE,                 /* one of the pieces it breaks into */
    TYPE_TRAFFIC = 54,          /* a traffic vehicle */
    TYPE_COUNT = 57
};

/* Entity.flags */
#define FLAG_FOLLOWED   0x01    /* the car the camera follows */
#define FLAG_ALWAYS     0x02    /* drawn at any distance */
#define FLAG_DRAWN      0x04    /* in sight on this frame (Entity_TakeGround clears it) */
#define FLAG_OWN_ATLAS  0x08    /* the car has its own pictures, not its model's page */
#define FLAG_SECTOR     0x10    /* its mesh is a sector of the track, drawn by itself */
#define FLAG_CAR        0x20    /* its transform comes from its body */
#define FLAG_KEEPS_MODEL 0x40   /* beyond 4,096, drawn by its simpler model and not as a picture
                                   (Render_DrawEntities): a player's car in a linked race */

struct Entity
{
    u16 number;                 /* +0x00: its own index in the array; 0 to 3 are the cars */
    u16 next;                   /* +0x02: the next entity in its sector, 0xFFFF for none */
    u16 nextDrawn;              /* +0x04: the next in the list to draw, 0xFFFF for none
                                   (render_entities.c) */
    u16 sourceEntity;           /* +0x06: the entity it came from */
    u16 status;                 /* +0x08: STATUS_ bits */
    u16 flags;                  /* +0x0A: FLAG_ bits */
    s32 x;                      /* +0x0C: its place, in 1/256ths */
    s32 y;                      /* +0x10 */
    s32 z;                      /* +0x14 */
    s32 velocityX;              /* +0x18 */
    s32 velocityY;              /* +0x1C */
    s32 velocityZ;              /* +0x20 */
    s32 speed;                  /* +0x24: a traffic vehicle's speed (traffic_car.c), 0 for a
                                   car; above 127, the lamps are drawn smaller */
    s32 distance;               /* +0x28: from the view, as the list to draw is sorted by it
                                   (render_entities.c) */
    s32 heading;                /* +0x2C: a turn in its bits 8 to 21 */
    s16 pitch;                  /* +0x30 */
    s16 yaw;                    /* +0x32 */
    u8 unknown_34[0x36 - 0x34];
    s16 mesh;                   /* +0x36: its mesh, 0 for none; or its sector (FLAG_SECTOR) */
    s32 turning;                /* +0x38 */
    u8 unknown_3C[0x40 - 0x3C];
    u16 unusedCopiedA;          /* +0x40: copied with the mesh by Entity_CopyMotionMarked;
                                   read by nothing */
    u16 unusedCopiedB;          /* +0x42: the same */
    u16 animationTime;          /* +0x44: in 256ths of a picture frame */
    u16 frame;                  /* +0x46: added to its picture's number (the renderer) */
    u16 picture;                /* +0x48: its picture, 0 for none; a car's, its atlas or
                                   page */
    u16 state;                  /* +0x4A: its routine's state; a car's is 0 before its set-up,
                                   1 racing, 2 once finished, 4 out; a vehicle's 3 once
                                   thrown */
    u16 unusedCleared;          /* +0x4C: cleared when a car is set up; read by nothing */
    u16 type;                   /* +0x4E: picks its routine */
    u8 unknown_50[0x52 - 0x50];
    u16 spawnCleared;           /* +0x52: cleared as a traffic vehicle is spawned */
    u8 unknown_54[0x56 - 0x54];
    u16 thrownTime;             /* +0x56: cleared when it is thrown */
    u8 unknown_58[0x5E - 0x58];
    s16 push;                   /* +0x5E: the push it gives what it hits (Entity_NoteDamage) */
    s16 pendingDamage;          /* +0x60: noted, not yet counted */
    u8 unknown_62[0x64 - 0x62];
    s16 spoiler;                /* +0x64: the spoiler's mesh, 0 for none; negative while the
                                   headlights show, positive from behind */
    u8 unknown_66[0x68 - 0x66];
    u16 unusedPair[2];          /* +0x68: the same number twice, 0 to 271, in the tracks' lists;
                                   nothing read so far looks at them */
    s16 health;                 /* +0x6C */
    s16 unusedHealth;           /* +0x6E: as health, 256, in the tracks' lists */
    u16 scale;                  /* +0x70: its picture's size on the ground, 1600 for a car
                                   (the renderer) */
    u16 segment;                /* +0x72: its segment of the path */
    u16 lastSegment;            /* +0x74: the path's last segment */
    u16 period;                 /* +0x76: frames from one point to the next */
    u16 sector;                 /* +0x78: the sector it stands in, 0xFFFF for none */
    u16 viewYaw;                /* +0x7A: its yaw seen from the view, a half turn back */
    u16 model;                  /* +0x7C: a traffic vehicle's; 1 and 3 have a reach
                                   (Entity_BumpCars) */
    u16 copyOf;                 /* +0x7E: the entity it was copied from */
    u16 partnerKey;             /* +0x80: a key to another entity */
    u8 unknown_82[0x84 - 0x82];
    u8 *atlas;                  /* +0x84: the player's atlas block (car_dress.c) */
    u8 ground;                  /* +0x88: its ground record, 0xFF for none */
    u8 carModel;                /* +0x89: its car, an index of the handling records */
    u8 unknown_8A[0x8C - 0x8A];
    struct CarState *car;       /* +0x8C: a car's state; another kind's block, freed with it */
    s16 step;                   /* +0x90: its point in the segment */
    s16 point;                  /* +0x92: the point it drives to, in that segment */
    u16 timer;                  /* +0x94 */
    u8 unknown_96[0x98 - 0x96];
    s16 height[2];              /* +0x98: both set to its height, in whole units */
    s16 altLine;                /* +0x9C: its line in the second set */
    s16 forward;                /* +0x9E: set when the last line crossed was ahead */
    s16 line;                   /* +0xA0: its line in the main set */
    u8 unknown_A2[0xA4 - 0xA2];
};

#endif /* GUARD_ENTITY_H */
