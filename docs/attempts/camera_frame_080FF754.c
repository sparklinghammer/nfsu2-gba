/* NOT MATCHED. Camera_PlaceView (rom:0x0FF754, 2,684 bytes with its pools),
 * the camera of a race and of the garage's showroom; kept so that the next
 * try starts from it, not part of the build. Written on 2026-11-23
 * (hundred-and-seventy-seventh batch, docs/NFSU2_DECOMPILATION.md). Seven
 * entries of the routine table at 0x08786E2C..0x08786E44 point to it (the
 * next one, 0x08786E48, is view_follow.c's routine). It takes the
 * world, the view's transform and a flag set for the garage.
 *
 * In a race, Select held turns the view round (the key is cleared in
 * display state 6), and 0x03005594 with 0x030059CC switch to view 2 behind
 * the followed car (race_camera.c's Camera_PlaceBehindCar, written out here) or
 * back to view 0. While the player car's nitrous burns (+0x4F1) the
 * projection's distance (0x03000080's +0x1C, 150 at rest) shrinks with the
 * angle between the car's heading and its velocity, so the view widens on
 * a straight; otherwise it goes back to 150 by 4 a frame. Outside view 3 a
 * camera more than 1,024 units from the player is put on the player. The
 * view's heading (0x03000210) is the player's in view 0, else the angle
 * from the camera to the player (the IWRAM routine 0x0814D034). In the
 * garage (outside view 4) the heading turns by itself after 0x80 idle
 * frames (0x030060AC), or eases towards the context's +0x47C after 0x200
 * when +0x479 is set; L with the pad turns it and tilts the view
 * (0x0300609C, -0x18000 to -0xA000), R with up and down lowers and raises
 * it (0x03005948, -0x6000 to 0x3000). The view's offset (the tables at
 * 0x08786E4C, 0x08786E7C and 0x08786E64), pulled back by the projection's
 * distance, is turned by the heading into the transform. In the garage the
 * camera circles the car at the tilt's distance; in a race (not views 0
 * and 3, not display state 6) it moves 210/256 of the way to its place,
 * pushed by the walls (collisions.c's Sector_BounceOffWalls) unless the push points away from
 * the player, and its sector is searched (0x081495B0). The sectors ahead of
 * and behind the camera are searched (0x08745D38 turned, World_FindNestedSector when
 * the first is lost), the camera's height eases half way to the ground
 * (Ground_GetHeight) except in view 4. The transform's place is the camera's,
 * 16 above it plus 0x030060B0; the view shakes (0x03005528) by the player
 * car's +0xB8 when Race_IsDrag; the horizon (0x03005878) is kept to
 * +-0x40; the window (0x03005580) is the whole page in a race, 24 lines
 * down and 19 up in the garage, copied to the world's +0x58 and its view
 * box (+0x60) with the sector to draw from (a node's +0x22 may name
 * another), and the screen's centre set (0x03000080's +0x08 and +0x0A).
 * The renderer's routine 0x0814D3EC follows. Entering a covered node (its
 * +0x04) sets the context's +0x751 and plays events 0x1D (nitrous burning)
 * and 0x1A (the context's +0x3AC word for the player); leaving it plays
 * 0x0A and 0x10. Readings by the code.
 *
 * Not matched: 399 lines of the side-by-side listing with registers kept,
 * 117 with registers and stack offsets masked; 2,680 bytes against the
 * cartridge's 2,684, frame 168 bytes against 176. What matches in shape:
 * 24 frame bytes before the view-2 transform that no instruction touches
 * (two vectors, marked), the views tested as view 0 first and then a
 * switch with case 4 apart and case 1 sharing the default (the
 * cartridge's cmp #1, beq, cmp #4, bne), and view 4's limit whose only
 * trace is its two operands (ground less height, and 0x600, computed and
 * never used): written as a local clamped and never read, whose store
 * agbcc's flow pass deletes, the branch left guarding nothing being
 * removed after register allocation (so it seems). What does not:
 * gcse.c's partial redundancy elimination (agbcc runs -fgcse at -O2)
 * inserts the addresses of the world's +0xEA, +0xC0 and +0xC8 at the end
 * of each branch that meets before the sector search, as the cartridge
 * does, but this spelling keeps the first in sl where the cartridge keeps
 * it in a stack slot; and it hoists the addresses of offset and at to the
 * function's entry, which the cartridge does not. With -fno-gcse both go
 * (world+0xEA computed twice instead of four times). Tried without gain:
 * the view-2 block as race_camera.c's inline helper with its own locals
 * (460 lines against 402), the push test's differences in locals.
 *
 * Read in the four-hundred-and-thirty-third batch (2026-12-05), measured
 * at the end of view_follow.c (scratch cam433.py, hostjoin.py): the same
 * 399 lines and 2,680 bytes as alone, View_SetUpOnFollowed unchanged.
 * Nine struct tags, the externs of globals the host declares and the
 * ROUTINE macro clash with the host's, so the measured text renames the
 * tags, reads those globals through a cast and #undefs the macros. The
 * listing shows where the hoisted addresses go: this build keeps
 * `&offset` (sp+76) in r9 and `&at` (sp+88) in sl from the entry, while
 * the cartridge works each out where it is used (`add r1, sp, #76;
 * add r2, sp, #88` at 0x080FF7F8, again at 0x080FFB7E and 0x080FFC0C),
 * which is what reload does for a pseudo equivalent to a frame address
 * that got no hard register. So the original had the same gcse copies
 * but less room for them: register allocation again, not the shape.
 *
 * Reworked in the four-hundred-and-sixty-fourth batch (scratch
 * re464.py): the wall push's test. The cartridge works out
 * move[0] - dx first and spills it (sp+168, 0x080FFD4C), then
 * move[1] - dz into r3 (0x080FFD50), then the player's two
 * differences, then the products: the push's differences are locals
 * made before the test. Written so (pushX, pushZ): 400 lines of the
 * side-by-side listing, from 399; aligned by difflib, 69 instructions
 * differ with the registers masked (71 before) and 299 without (the
 * same); 2,680 bytes and the 168-byte frame unchanged, so the
 * difference still goes to a register, not the cartridge's slot. Also
 * tried: the player's differences as locals too, in four product
 * orders (70 or 71), only the x difference a local (71), the products'
 * operands swapped (79), one product swapped (69).
 *
 * Reworked in the four-hundred-and-seventy-first batch (scratch
 * sweep471.py, re471d.py): the distance test's gap to the player is a
 * pair of its own (gapX, gapZ in the test's block). Aligned by difflib,
 * 68 instructions differ with the registers masked (69 before) and 279
 * without (299); side by side 377 lines (400); 2,684 bytes, the
 * cartridge's size (2,680 before); frame still 168 against 176. The
 * x alone gives 68 and 289, the z alone 73.
 *
 * Four-hundred-and-seventy-seventh batch (one hunk of a Transmuter
 * candidate): `centreY` adds the shift's term first, as the cartridge
 * loads and shifts `gHorizonShift` (0x08100046) before it loads
 * `gHorizonLine` (0x0810004A): 67 masked (68), 273 raw (279), 371
 * lines (377), 2,684 bytes.
 *
 * To try it: append it to src/game/view_follow.c (the file then covers
 * 0x0FF56C..0x1001D0) and run
 * scripts/match_functions.py. */
#include "global.h"
#include "fixed_math.h"

/* A car's rigid body, as far as this file reads it. */
struct RigidBody
{
    u8 unknown_00[0x54];
    struct Vec3 velocity;       /* +0x54 */
};

/* A car's state block, behind its entity's +0x8C. */
struct CarState
{
    u8 unknown_000[0xB8];
    s32 along;                  /* +0x0B8: the speed along the heading, signed; the view shakes
                                   by its bits 15 and up */
    u8 unknown_0BC[0xE0 - 0xBC];
    struct RigidBody body;      /* +0x0E0 */
    u8 unknown_140[0x4F1 - 0x140];
    u8 nitrous;                 /* +0x4F1: set while the nitrous burns (nitrous.c) */
};

struct Entity
{
    u16 number;                 /* +0x00 */
    u8 unknown_02[0x0C - 0x02];
    s32 x;                      /* +0x0C: in 1/256ths */
    s32 y;                      /* +0x10 */
    s32 z;                      /* +0x14 */
    u8 unknown_18[0x2C - 0x18];
    s32 heading;                /* +0x2C: a turn in its bits 8 to 21 */
    u8 unknown_30[0x78 - 0x30];
    u16 sector;                 /* +0x78 */
    u8 unknown_7A[0x8C - 0x7A];
    struct CarState *car;       /* +0x8C */
    u8 unknown_90[0xA4 - 0x90];
};

/* A track node (a sector), 48 bytes. */
struct TrackNode
{
    u8 unknown_00[0x04];
    u16 covered;                /* +0x04: set under a roof; the sounds change */
    u8 unknown_06[0x22 - 0x06];
    u16 shown;                  /* +0x22: the sector drawn from it, 0xFFFF for itself */
    u8 unknown_24[0x30 - 0x24];
};

/* What the renderer is told of the view (the world's +0x60). */
struct ViewBox
{
    u16 sector;                 /* +0x00: the sector drawn from */
    s16 left;                   /* +0x02 */
    s16 right;                  /* +0x04 */
    s16 top;                    /* +0x06 */
    s16 bottom;                 /* +0x08 */
    s16 flags;
    s16 kind;
    s16 parent;
};

struct World
{
    u8 unknown_00[0x14];
    struct TrackNode *nodes;    /* +0x14 */
    u8 unknown_18[0x3C - 0x18];
    struct Entity *entities;    /* +0x3C: 164 bytes each */
    u8 unknown_40[0x54 - 0x40];
    struct Transform *view;     /* +0x54 */
    s16 left;                   /* +0x58: the window drawn into */
    s16 right;                  /* +0x5A */
    s16 top;                    /* +0x5C */
    s16 bottom;                 /* +0x5E */
    struct ViewBox *box;        /* +0x60 */
    u8 unknown_64[0xC0 - 0x64];
    s32 searchX;                /* +0xC0: where the sector search looks */
    s32 searchY;                /* +0xC4 */
    s32 searchZ;                /* +0xC8 */
    u8 unknown_CC[0xEA - 0xCC];
    u16 lastSector;             /* +0xEA */
    u8 unknown_EC[0xF0 - 0xEC];
    u16 unusedF0;             /* +0xF0 */
};

struct RaceScreen
{
    u8 unknown_00[0x08];
    s16 centreX;                /* +0x08: the screen's centre */
    s16 centreY;                /* +0x0A */
    u8 unknown_0C[0x1C - 0x0C];
    u32 depth;                  /* +0x1C: the projection's distance, 150 at rest */
};

struct Heading
{
    s32 unknown_00;
    s32 angle;                  /* +0x04: its low 14 bits are a turn */
};

struct Window
{
    s32 left;
    s32 top;                    /* +0x04 */
    s32 right;                  /* +0x08 */
    s32 bottom;                 /* +0x0C */
};

struct DrawPages
{
    s16 width;                  /* +0x00 */
    s16 height;
};

extern s32 gPlayerIndex;                    /* the player's index */
extern struct Entity *gPlayerEntity;        /* the player's entity */
extern s32 gRacePhase;                      /* the display's state */
extern u16 gKeysHeld;                       /* the buttons held */
extern s32 gCameraOption;                   /* the view to go back to: 0 none, 1 behind the car */
extern s32 gViewWasNone;
extern s32 gViewMode;                       /* the view: 0 none, 1 to 6 behind a car, 7 an entity */
extern s32 gViewTarget;                     /* the car the view follows */
extern s32 gViewOffsetY;
extern s32 gCameraX;                        /* the camera's x */
extern s32 gCameraZ;                        /* the camera's z */
extern s32 gCameraHeight;                   /* the camera's height */
extern s32 gHorizonLine;                    /* the horizon's line */
extern u32 gGarageTurnSpeed;                /* the frames since a button moved the garage's view */
extern s32 gViewTilt;                       /* the view's tilt */
extern s32 gHorizonShift;
extern s32 gCameraMoveX;                    /* the camera's last move: x */
extern s32 gCameraMoveZ;                    /* z */
extern u16 gCameraSector;                   /* the camera's sector */
extern s32 gGarageAngle;                    /* an angle */
extern s16 gViewShake[2];                   /* a shake of the view: x, then y */
extern struct RaceScreen gRaceView;
extern struct Heading gViewHeading;
extern struct Window gRaceWindow;
extern struct DrawPages gDrawPages;
extern const s32 sViewOffsetsX[];           /* each view's offset x, whole units */
extern const s32 sViewOffsetsY[];
extern const s32 sViewOffsetsZ[];           /* each view's offset z */
extern const struct Vec3 sCameraSearchAhead;
extern const u8 Render_EmitWall[];          /* the IWRAM renderer, in the cartridge */
extern const u8 Render_ArcTangent[];        /* one of its routines: an angle from two sides */
extern const u8 Render_FindSector[];        /* another: the sector search */
extern const u8 Render_ListBoxes[];

s32 Iwram_Call2(u32 routine, s32 a, s32 b);
u32 Render_CallIwram(u32 routine, struct World *world);
s32 Angle_ShortestTurn(s32 from, s32 to);
s32 Math_Abs(s32 angle);
s32 Math_Sin(s32 angle);
s32 Math_Cos(s32 angle);
bool32 Sector_BounceOffWalls(struct World *world, s32 x, s32 z, s32 height, s32 *move);
u32 World_FindNestedSector(struct World *world, u32 sector, s32 x, s32 y, s32 z);
s32 Ground_GetHeight(struct World *world, u32 sector, s32 x, s32 z);
bool32 Race_IsDrag(void);
u32 Random_Next(void);
void Sound_PlayEvent(s32 event, s32 unknown1);

#define ROUTINE(r)      (((u32)(r) - (u32)Render_EmitWall) >> 2)
#define NO_SECTOR       0xFFFF
#define KEY_SELECT      0x004
#define KEY_RIGHT       0x010
#define KEY_LEFT        0x020
#define KEY_UP          0x040
#define KEY_DOWN        0x080
#define KEY_R           0x100
#define KEY_L           0x200
#define DEPTH_REST      150

/* rom:0x0FF754 -- the camera of a race (garage clear) or of the garage's
 * showroom (garage set): the view's heading, place and transform, the
 * sector it stands in, the window drawn into and the covered nodes' sounds. */
void Camera_PlaceView(struct World *world, struct Transform *view, s32 garage)
{
    struct Vec3 spare[2];       /* matching: sp+0x04..0x1C, no instruction touches them */
    struct Transform turn;
    struct Vec3 offset;
    struct Vec3 at;
    struct Vec3 ahead;
    struct Vec3 forward;
    s32 move[2];
    struct CarState *car = world->entities[gPlayerIndex].car;
    struct ViewBox *box = world->box;
    struct Entity *player = gPlayerEntity;
    s32 camX;
    s32 camZ;
    s32 sector;
    s32 behind;
    s32 camY;
    bool32 lookBack = FALSE;
    s32 px;
    s32 pz;
    s32 dx;
    s32 dz;
    s32 fov;
    s32 heading;

    if (garage == 0)
    {
        if (gRacePhase == 6)
            gKeysHeld &= ~KEY_SELECT;
        if (gKeysHeld & KEY_SELECT)
            lookBack = TRUE;
        if (gCameraOption == 0 && gViewWasNone != 0)
        {
            struct Entity *followed;

            gViewWasNone = garage;
            gViewMode = 2;
            followed = &world->entities[gViewTarget];
            offset.x = sViewOffsetsX[gViewMode] << 8;
            offset.z = sViewOffsetsZ[gViewMode] << 8;
            gViewOffsetY = sViewOffsetsY[gViewMode];
            Matrix_TurnY(&turn, followed->heading >> 8);
            Math_TransformVector(&turn, &offset, &at);
            gCameraX = followed->x + at.x;
            gCameraZ = followed->z + at.z;
        }
        else if (gCameraOption == 1)
        {
            gViewWasNone = 1;
            gViewMode = 0;
        }
    }

    if (car->nitrous)
    {
        struct RigidBody *body = &car->body;

        heading = world->entities[gPlayerIndex].heading >> 8;
        fov = (0x800 - Math_Abs(Angle_ShortestTurn(heading, Iwram_Call2(ROUTINE(Render_ArcTangent),
                                                                        body->velocity.x >> 8,
                                                                        body->velocity.z >> 8))))
            >> 5;
        if (fov < 0)
            fov = 0;
        fov = DEPTH_REST - fov;
        if (gRaceView.depth > fov)
            gRaceView.depth -= 4;
        else
            gRaceView.depth = fov;
    }
    else if (gRaceView.depth < DEPTH_REST)
        gRaceView.depth += 4;
    else
        gRaceView.depth = DEPTH_REST;

    if (gViewMode != 3)
    {
        /* matching: the gap to the player is a pair of its own; dx and dz
         * here give 69 instructions apart and 2,680 bytes, against 68 and
         * the cartridge's 2,684 */
        s32 gapX = (player->x >> 8) - (gCameraX >> 8);
        s32 gapZ = (player->z >> 8) - (gCameraZ >> 8);

        if (gapX * gapX + gapZ * gapZ > 0x100000)
        {
            gCameraX = player->x;
            gCameraZ = player->z;
            gCameraSector = player->sector;
        }
    }

    camX = gCameraX >> 8;
    camZ = gCameraZ >> 8;
    px = player->x >> 8;
    camY = player->y >> 8;
    pz = player->z >> 8;
    if (garage != 0)
    {
        if (gViewMode != 4)
        {
            gHorizonLine = 0;
            gGarageTurnSpeed++;
            if (gContext->levelsShown)
            {
                if (gGarageTurnSpeed > 0x200)
                    gViewHeading.angle += (u32)(gContext->garageRowTurn - gViewHeading.angle) >> 3;
            }
            else if (gGarageTurnSpeed > 0x80)
                gViewHeading.angle -= 0x80;
            if (gKeysHeld & KEY_L)
            {
                if (gKeysHeld & KEY_LEFT)
                {
                    gViewHeading.angle -= 0x100;
                    gGarageTurnSpeed = 0;
                }
                if (gKeysHeld & KEY_RIGHT)
                {
                    gViewHeading.angle += 0x100;
                    gGarageTurnSpeed = 0;
                }
                if (gKeysHeld & KEY_UP)
                {
                    gViewTilt += 0x1000;
                    gGarageTurnSpeed = 0;
                }
                if (gKeysHeld & KEY_DOWN)
                {
                    gViewTilt -= 0x1000;
                    gGarageTurnSpeed = 0;
                }
                if (gViewTilt > -0xA000)
                    gViewTilt = -0xA000;
                if (gViewTilt < -0x18000)
                    gViewTilt = -0x18000;
            }
            gViewHeading.angle &= 0x3FFF;
            if (gKeysHeld & KEY_R)
            {
                if (gKeysHeld & KEY_UP)
                {
                    gCameraHeight -= 0x800;
                    gGarageTurnSpeed = 0;
                }
                if (gKeysHeld & KEY_DOWN)
                {
                    gCameraHeight += 0x800;
                    gGarageTurnSpeed = 0;
                }
                if (gCameraHeight < -0x6000)
                    gCameraHeight = -0x6000;
                if (gCameraHeight > 0x3000)
                    gCameraHeight = 0x3000;
                gHorizonShift = (gCameraHeight - 0x1800) * 2 / 3;
            }
        }
        else
            gHorizonLine = 0;
    }
    else
    {
        if (gViewMode == 0)
            gViewHeading.angle = player->heading >> 8;
        else switch (gViewMode)
        {
        case 4:
            gViewHeading.angle = Iwram_Call2(ROUTINE(Render_ArcTangent), px - camX, pz - camZ);
            break;
        case 1:
        default:
            gViewHeading.angle = Iwram_Call2(ROUTINE(Render_ArcTangent), px - camX, pz - camZ);
            break;
        }
    }

    if (lookBack)
    {
        gViewHeading.angle += 0x2000;
        offset.x = -sViewOffsetsX[gViewMode] << 8;
        offset.z = ((0x80 - gRaceView.depth) << 9) - (sViewOffsetsZ[gViewMode] << 8);
    }
    else
    {
        offset.x = sViewOffsetsX[gViewMode] << 8;
        offset.z = (sViewOffsetsZ[gViewMode] << 8) + ((0x80 - gRaceView.depth) << 9);
    }
    gViewOffsetY = sViewOffsetsY[gViewMode];
    Matrix_TurnY(view, gViewHeading.angle);
    Math_TransformVector(view, &offset, &at);
    camX += at.x >> 8;
    camZ += at.z >> 8;

    if (garage != 0)
    {
        gCameraX = player->x + (Math_Sin(gViewHeading.angle) * gViewTilt >> 14);
        gCameraZ = player->z + (Math_Cos(gViewHeading.angle) * gViewTilt >> 14) + 0x2000;
        camX = gCameraX >> 8;
        camZ = gCameraZ >> 8;
    }
    else if (gViewMode == 0)
    {
        gCameraX = player->x + at.x;
        gCameraZ = player->z + at.z;
        gCameraSector = player->sector;
    }
    else if (gViewMode != 3)
    {
        s32 toX = player->x + at.x;
        s32 toZ = player->z + at.z;

        if (gRacePhase != 6)
        {
            dx = (toX - gCameraX) * 210 >> 8;
            dz = (toZ - gCameraZ) * 210 >> 8;
            move[0] = dx;
            move[1] = dz;
            if (Sector_BounceOffWalls(world, (gCameraX + move[0]) >> 8, (gCameraZ + dz) >> 8,
                             gCameraHeight >> 8, move))
            {
                /* matching: the push's two differences come first, as the
                   cartridge works them out (move[0] - dx spilled at 0x080FFD4C,
                   move[1] - dz in r3 at 0x080FFD50) before the player's */
                s32 pushX = move[0] - dx;
                s32 pushZ = move[1] - dz;

                if (pushX * ((player->x - gCameraX) >> 8)
                    + pushZ * ((player->z - gCameraZ) >> 8) > 0)
                {
                    dx = move[0];
                    dz = move[1];
                }
            }
            gCameraMoveX = dx;
            gCameraMoveZ = dz;
            gCameraX += dx;
            gCameraZ += dz;
            world->lastSector = gCameraSector;
            world->searchX = gCameraX >> 8;
            world->searchZ = gCameraZ >> 8;
            if (Render_CallIwram(ROUTINE(Render_FindSector), world) == NO_SECTOR)
                gCameraSector = player->sector;
        }
    }

    ahead = sCameraSearchAhead;
    Matrix_RotateVector(view, &ahead, &forward);
    world->lastSector = gCameraSector;
    world->searchX = (gCameraX >> 8) + forward.x;
    world->searchZ = (gCameraZ >> 8) + forward.z;
    sector = Render_CallIwram(ROUTINE(Render_FindSector), world);
    if (sector == NO_SECTOR)
    {
        sector = World_FindNestedSector(world, gCameraSector, world->searchX, 0, world->searchZ);
        if (sector == NO_SECTOR)
            sector = gCameraSector;
    }
    world->searchX = (gCameraX >> 8) - forward.x;
    world->searchZ = (gCameraZ >> 8) - forward.z;
    behind = Render_CallIwram(ROUTINE(Render_FindSector), world);
    if (gViewMode != 0)
    {
        s32 ground = Ground_GetHeight(world, gCameraSector, camX, camZ);
        s32 height = gCameraHeight;

        if (garage == 0)
        {
            if (gViewMode == 4)
            {
                s32 rise = ground - height;

                /* matching: the cartridge computes the two operands of
                 * this limit and nothing else; its result is never used. */
                if (rise > 0x600)
                    rise = 0x600;
            }
            else
                gCameraHeight = height + ((ground - height) >> 1);
        }
    }
    if (garage != 0)
        camY = gCameraHeight >> 8;
    else
    {
        camX = gCameraX >> 8;
        camZ = gCameraZ >> 8;
    }
    if (garage == 0 && lookBack)
    {
        camX = gCameraX >> 8;
        camZ = gCameraZ >> 8;
    }

    gGarageAngle = -gViewHeading.angle & 0x3FFF;
    Matrix_TurnY(view, gGarageAngle);
    {
        s32 shake = player->car->along >> 15;
        s16 jolt;

        if (Race_IsDrag())
            jolt = ((s32)(Random_Next() - 0x3FFF) * shake * 3) >> 20;
        else
            jolt = 0;
        gViewShake[0] = jolt;
        gViewShake[1] = jolt;
    }
    view->x = -camX;
    view->y = -(camY + 16) - (gViewOffsetY >> 8);
    view->z = -camZ;
    if (gViewMode != 0)
        gHorizonLine = 0;
    if (gHorizonLine < -0x40)
        gHorizonLine = -0x40;
    else if (gHorizonLine > 0x40)
        gHorizonLine = 0x40;
    world->view = view;
    world->unusedF0 = 0;
    gRaceWindow.top = 0;
    if (garage != 0)
    {
        gRaceWindow.left = 0;
        gRaceWindow.top = 24;
        gRaceWindow.right = gDrawPages.width - 1;
        gRaceWindow.bottom = gDrawPages.height - 19;
    }
    else
    {
        gRaceWindow.left = garage;
        gRaceWindow.right = gDrawPages.width;
        gRaceWindow.bottom = gDrawPages.height - 1;
    }
    box->left = gRaceWindow.left;
    box->right = gRaceWindow.right;
    box->top = gRaceWindow.top;
    box->bottom = gRaceWindow.bottom;
    box->flags = 0;
    box->kind = 0;
    box->parent = 0;
    /* matching: the shift's term first: the cartridge loads and shifts
       gHorizonShift (0x08100046) before it loads gHorizonLine (0x0810004A) */
    gRaceView.centreY = ((gRaceWindow.bottom - gRaceWindow.top) >> 1)
                              + ((gHorizonShift >> 8) + gHorizonLine);
    if (gViewMode == 0)
        gRaceView.centreY += 8;
    gRaceView.centreX = (gDrawPages.width >> 1) + gViewShake[0];
    gRaceView.centreY += gViewShake[1];
    world->left = gRaceWindow.left;
    world->right = gRaceWindow.right;
    world->top = gRaceWindow.top;
    world->bottom = gRaceWindow.bottom;
    if (sector == NO_SECTOR)
        sector = behind;
    gCameraSector = sector;
    box->sector = sector;
    if (world->nodes[sector].shown != NO_SECTOR)
        box->sector = world->nodes[sector].shown;
    Render_CallIwram(ROUTINE(Render_ListBoxes), world);

    gContext->lastAltEventSounds = gContext->altEventSounds;
    if (world->nodes[gCameraSector].covered)
    {
        gContext->altEventSounds = 1;
        if (gContext->lastAltEventSounds == 0)
        {
            if (player->car->nitrous)
                Sound_PlayEvent(0x1D, 1);
            if (gContext->burningRubber[player->number])
                Sound_PlayEvent(0x1A, 1);
        }
    }
    else
    {
        gContext->altEventSounds = 0;
        if (gContext->lastAltEventSounds == 1)
        {
            if (player->car->nitrous)
                Sound_PlayEvent(0x0A, 1);
            if (gContext->burningRubber[player->number])
                Sound_PlayEvent(0x10, 1);
        }
    }
}
