/* NOT MATCHED. Traffic_RunVehicle (rom:0x119BA8, 2,080 bytes), a traffic
 * vehicle's frame; kept so that the next try starts from it, not part of
 * the build. Written on 2026-11-23 (hundred-and-seventy-fourth batch,
 * docs/NFSU2_DECOMPILATION.md). Traffic_Spawn (0x0811959C, the end of
 * traffic.c) is before it, traffic_sector.c's Traffic_FindSector after it.
 *
 * Nothing runs while the traffic's cap (0x030063B0) is 0. By the
 * vehicle's state (+0x4A, tested in the order 1, 0, 3, 2):
 * - 1, driving: its speed is 5, 6 once every 0x0300639C frames while below
 *   the level's top speed (0x030063E0); farther than 0x2000 (squared, in
 *   units of 256) from the player it goes. A turn of 8 frames blends its
 *   heading (+0x18, +0x20) from where it was towards the place aimed at,
 *   and its heading's angle comes from the IWRAM renderer's angle routine
 *   (0x0814D034); then it moves by its heading times its speed; a spin from
 *   a hit (+0x38) turns it and halves, and when spent the speed falls to 1;
 *   otherwise its angle closes on the target by halves. In a lane (+0x9E 1)
 *   it aims at a point of its segment (+0x72, +0x9C) moved by its lane step
 *   (+0x9A, wrapping), set sideways by the lane's offset (0x0878C22C by its
 *   drive's +0x24), once within the level's reach times its speed
 *   (0x030063E4); along the path (2) it aims at the next point and goes past
 *   the last; otherwise it goes on reaching its point. Then its node (the
 *   sector search, Traffic_FindSector, or the one it had), its height, its pitch
 *   to the place ahead in a lane (when its node changes, or first), the
 *   slope ahead (a rise of more than 0x4000 between two places 1/32 of its
 *   heading apart throws it, state 3), and the hits on the cars
 *   (car_wall_hit.c's Entity_BumpCars: when it met one its slot is
 *   kept, else cleared).
 * - 0, new: Entity_PutOnGround sets it up; driving.
 * - 3, thrown: its time (+0x56) runs by 600 / (the frame step / 28); past
 *   500 it goes (past 2,000, or at once without bit 2 of +0x0A), and
 *   farther than 1000 from the player; while it moves it bounces off the
 *   walls (body_walls.c's Body_BounceOffWalls), slides with its speed losing 1/32 a
 *   frame and its spin 1/16, finds its node and height, and hits the cars.
 * - 2, gone: its drive block is given back, its flag 0 cleared, the
 *   entity taken out (World_UnlinkEntity), the vehicles alive (0x03006390)
 *   counted down and its slot of 0x030063C0 emptied.
 * Answers 1 (0xFFFF when its segment is missing). Readings by the code.
 *
 * Not matched: 644 lines of the side-by-side listing; 2,100 bytes against
 * the cartridge's 2,080. The order of the code follows the cartridge; the
 * register allocation does not: the cartridge keeps the entity in r7 and
 * spills the speed, the place it came from, the node, the drive block and
 * a length (sp+4 to sp+20), agbcc keeps the entity in r9 and the drive in
 * sl. Found on the way: the timer counted then read again
 * (`entity->timer++;` and a test of the field), the distance to the player
 * shifted in two steps, the declarations in the cartridge's spill order
 * (667 to 644).
 *
 * Reworked in the four-hundred-and-fifty-first batch (scratch re451.py and
 * re451b.py), with the four-hundred-and-fiftieth's readings of
 * Traffic_Spawn: 577 lines of the side-by-side listing (245 masked), from
 * 633 (276); aligned by difflib, 132 instructions differ
 * with the registers masked and 466 without (170 and 500 before). The
 * lane's next point goes through traffic_sector.c's inline
 * Path_WrapPointIndex, and each point's address is the segment's first
 * point plus the index. The size moves away (2,152 bytes, from 2,100):
 * the entity stays in r9 (the cartridge's r7), so most of its uses take
 * a mov more, and the return to the end becomes a long bl (0x08119BD6).
 * The slots' loop at the end stays a for: the cartridge copies its first
 * turn before the loop (0x0811A380..0x0811A38C) and steps the index, not
 * the address; as a do-while, 2,080 bytes but 663 lines (188 masked
 * aligned). One or two of the point addresses alone: 484 to 534 raw.
 *
 * Reworked in the four-hundred-and-sixty-fifth batch (scratch re465.py
 * to re465c.py): the entity's register. dx and dz served eight sites
 * (the player's distance twice, the aim's reach three times, the three
 * directions normalised over a length); one C variable is one pseudo
 * for agbcc, so the pair lived long, outranked the entity in global.c's
 * order and took r7. With the three normalised directions (the turn's
 * end, the lane's next point, the path's next point) in a pair of their
 * own, dirX and dirZ, the entity is in r7 as in the cartridge and the
 * frame is the cartridge's 36 bytes (40 before): 379 lines of the
 * side-by-side listing (159 masked), from 577 (245); aligned by
 * difflib, 103 instructions differ with the registers masked (132
 * before) and 331 without (466); 2,072 bytes, from 2,152 (the
 * cartridge's 2,080). How the distance sites are shared does not matter
 * (32 groupings, all 103); each direction site alone in a pair does
 * less (111 to 137); the turn's end and the lane's aim offset back in
 * dx and dz give 103 too (323 raw, but 412 lines by address). Left: the
 * drive block goes to r9, where the cartridge spills it (sp+16), and
 * the timer's address (r9 there) is spilled here (sp+20).
 *
 * Reworked in the four-hundred-and-sixty-sixth batch (scratch re466.py):
 * the same reading for the length, used by three turns. The path's
 * turn with a length of its own (pathLength, in its block): aligned by
 * difflib, 101 instructions differ with the registers masked (103
 * before) and 335 without (331); 388 lines of the side-by-side listing
 * (159 masked), 2,076 bytes. The turn's end's length apart does worse
 * (120), the lane's (107). Read, not solved: the drive block. The
 * cartridge spills it (loaded at 0x08119BCA, stored to sp+16, reloaded
 * twelve times) and gives r9 in turn to the timer's address
 * (0x08119BF2) and to later values; here the drive keeps r9 for the
 * whole function and the timer's address is spilled (sp+20).
 *
 * Reworked in the four-hundred-and-seventy-second batch (scratch
 * sweep472b.py, re472.py): the gone test's z (`gapZ`, declared first)
 * is a variable of its own; its x stays the shared dx. Aligned by
 * difflib, 100 instructions differ with the registers masked (101
 * before) and 327 without (335); side by side 380 lines (388); 2,080
 * bytes, the cartridge's size (2,076 before). With the x apart as well
 * at any of its five sites: 100 to 102 and 328 to 339.
 *
 * Four-hundred-and-seventy-eighth batch (two hunks of a Transmuter
 * candidate): the ground's height ahead in a variable of its own
 * before the angle routine's call, and the new car's state set in a
 * `do { } while (0)`, stored through r5 as the cartridge does
 * (`strh r0, [r5, #0]` at 0x0811A198). 95 masked aligned (100), 303
 * raw (327), 352 lines (380), 2,060 bytes (20 short of the cartridge's
 * 2,080). The do-while alone: 100, 319, 372 at 2,080 bytes. Refused
 * from the same candidate: a variable replaced by another, a sum
 * regrouped and `>> 8` written `/ 256` (they change what the code does).
 *
 * Four-hundred-and-seventy-ninth batch: the climb to the ground ahead
 * (`groundAhead - entity->y`) in a variable of its own as well: 93
 * masked aligned (95), 301 raw (303), 347 lines (352), 2,060 bytes.
 *
 * Four-hundred-and-eighty-first batch: the turn's z velocity written
 * `drive->progress * drive->turnZ` (the cartridge reloads the progress
 * at 0x08119CC2 before the turn's z at 0x08119CC4), and the thrown
 * time's step in a variable of its own (`ageStep`): 90 masked aligned
 * (93), 295 raw (301), 339 lines (347), 2,060 bytes. The square root's
 * sum with z first gives 2 raw more but nothing in the cartridge tells
 * the order: left out. Refused: `return 1` moved before the state's
 * store (it would skip it).
 *
 * Four-hundred-and-eighty-third batch: the path length's sum with z
 * first, proposed by Transmuter three times (2 raw fewer), is refused:
 * the cartridge squares x first (`muls r0, r4` at 0x08119E3A, then z at
 * 0x08119E3E), the order the text already has.
 *
 * Reworked in the four-hundred-and-ninety-eighth batch (scratch
 * try498a.py to try498f.py, 246 texts), after Traffic_Spawn matched:
 * the listing read block by block and the frame believed. Aligned by
 * difflib, 47 instructions differ with the registers masked (90) and
 * 256 without (295); side by side 294 lines and 80 masked (339 and
 * 135); 2,080 bytes, the cartridge's size (2,060). The readings: the
 * player through a pointer; the squared distance in a variable handed
 * to Math_Abs and set from it; the segment in its variable before the
 * point; the move's two products made before either store; the three
 * reach tests shifted in a second step; the path's turn through the
 * drive read again into a pointer of its block (mov r9, r0 at
 * 0x08119ED2), with the function's length (sp+20); the turn's end and
 * the path's direction in dx and dz, the lane's direction and the move
 * in dirX and dirZ; the state a 32-bit variable. The path's own length
 * of the 466th batch was a compensation: 80 masked with it here, 47
 * without. Left: the cartridge keeps the distances' x in r5 and z in
 * r4 (r3 and r0 here), spills the segment field's address (sp+32, a
 * frame of 36 bytes for 28 here), keeps a zero in r8 through the
 * lane's and the path's turns (mov r8, r3 at 0x08119E1E), the lane's
 * length in r5 and its z in r6, and shifts the turn's end and the
 * path's direction in place (lsls r4, r4, #12; adds r0, r4, #0).
 * Tried without gain: the lane's length of its block, a zero variable
 * in either turn, the shifts written in place (543 lines), the lane's
 * turn through a pointer of its own (63), the gone test's z back on
 * dz (51, with the state still 16 bits wide: 49 then).
 *
 * Reworked again in the four-hundred-and-ninety-ninth batch (scratch
 * try499a.py to try499g.py, 479 texts). Aligned, 21 instructions
 * differ with the registers masked (47) and 209 without (256); side by
 * side 234 lines and 41 masked (294 and 80); 2,084 bytes for the
 * cartridge's 2,080. The readings: the thrown state's three absolute
 * values are written in line (cmp, bge, negs at 0x0811A232, 0x0811A23E
 * and 0x0811A2D2), where the text called Math_Abs; Ground_GetHeight is
 * declared as track_ground.c defines it, with a 32-bit sector (the
 * sector found ahead is passed as it is, adds r1, r4, #0 at
 * 0x0811A10E); the thrown vehicle's two age tests are two statements
 * with the same body (0x0811A1D8 to 0x0811A1EC); the lane's length is
 * a variable of its block (r5 at 0x08119E46); the turn's end and the
 * path's direction are shifted in place (0x08119D0C, 0x08119F6E). The
 * last two were tried without gain in the batch before: they gain
 * once the calls are right. Left: the cartridge's frame is 36 bytes
 * (32 here): it keeps the path's length in the frame (sp+20) and a
 * zero in r8 through the lane's and the path's turns (the zero is the
 * compiler's, made by the 16-bit store of the point's index; here it
 * is in r6 in the lane and made again along the path); the move's
 * products are in r5 and r4 there, in r4 and r8 here; and the sector
 * search copies two addresses after its call (mov r9, r4; mov r6, sl
 * at 0x0811A014). Tried without gain: the next point's index in a
 * variable of the function, the sector search as an inline function
 * (the same code), 16-bit sectors ahead, lengths of their own at the
 * turn's end and along the path (2,160 bytes), and 384 ways to share
 * the four difference variables between the four sites.
 *
 * To try it: put it in a file of its own at 0x08119BA8 (traffic_sector.c
 * starts at 0x0811A3C8; traffic.c ends where it starts)
 * and run scripts/match_functions.py. */
#include "global.h"

/* A vehicle's driving, a block given at its set-up (the entity's +0x8C). */
struct TrafficDrive
{
    s32 aimX;                   /* +0x00: the place it drives to, whole units */
    s32 aimZ;                   /* +0x04 */
    s32 fromX;                  /* +0x08: its heading when the turn began, 4096ths */
    s32 fromZ;                  /* +0x0C */
    s32 turnX;                  /* +0x10: the change of heading over the turn */
    s32 turnZ;                  /* +0x14 */
    s32 progress;               /* +0x18: the turn's part done, 4096ths, 512 a frame */
    s32 turnLeft;               /* +0x1C: frames of the turn left */
    u32 flags;                  /* +0x20: bit 0, its pitch set on this node */
    s32 lane;                   /* +0x24: an index of 0x0878C22C */
};

/* A point of the path, 24 bytes from the world's +0x44. */
struct PathPoint
{
    s32 x;                      /* +0x00 */
    s32 z;                      /* +0x04 */
    u8 unknown_08[0x18 - 0x08];
};

/* A segment of the path, 8 bytes from the world's +0x40. */
struct PathSegment
{
    u16 points;                 /* +0x00: how many */
    u16 flags;                  /* +0x02 */
    s32 firstPoint;             /* +0x04 */
};

struct Entity
{
    u16 number;                 /* +0x00 */
    u8 unknown_02[0x08 - 0x02];
    u16 status;                 /* +0x08: bit 0 cleared when it goes */
    u16 flags;                  /* +0x0A: bit 2 keeps a thrown vehicle longer */
    s32 x;                      /* +0x0C: in 1/256ths */
    s32 y;                      /* +0x10 */
    s32 z;                      /* +0x14 */
    s32 velocityX;              /* +0x18: a unit heading in 4096ths, times the speed */
    u8 unknown_1C[0x20 - 0x1C];
    s32 velocityZ;              /* +0x20 */
    s32 speed;                  /* +0x24: 5, 6 now and then */
    u8 unknown_28[0x2C - 0x28];
    s32 targetHeading;          /* +0x2C */
    s16 pitch;                  /* +0x30 */
    s16 heading;                /* +0x32 */
    u8 unknown_34[0x38 - 0x34];
    s32 spin;                   /* +0x38: a turn given by a hit, halved each frame */
    u8 unknown_3C[0x4A - 0x3C];
    u16 state;                  /* +0x4A: 0 new, 1 driving, 2 gone, 3 thrown */
    u8 unknown_4C[0x52 - 0x4C];
    u16 timer;                  /* +0x52: frames since its last speed-up */
    u8 unknown_54[0x56 - 0x54];
    s16 thrownTime;             /* +0x56 */
    u8 unknown_58[0x72 - 0x58];
    u16 segment;                /* +0x72: its segment of the path */
    u8 unknown_74[0x78 - 0x74];
    u16 node;                   /* +0x78: the track's node it is on */
    u8 unknown_7A[0x88 - 0x7A];
    u8 slot;                    /* +0x88: its transform slot, 0xFF for none */
    u8 unknown_89[0x8C - 0x89];
    struct TrafficDrive *drive; /* +0x8C */
    u8 unknown_90[0x9A - 0x90];
    s16 laneStep;               /* +0x9A: the points it moves on along its lane */
    s16 point;                  /* +0x9C: its point in the segment */
    s16 mode;                   /* +0x9E: 1 in a lane, 2 along the path */
    s16 line;             /* +0xA0 */
    u8 unknown_A2[0xA4 - 0xA2];
};

struct World
{
    u8 unknown_00[0x3C];
    struct Entity *entities;    /* +0x3C */
    struct PathSegment *segments;   /* +0x40 */
    struct PathPoint *points;   /* +0x44 */
    u8 unknown_48[0xC0 - 0x48];
    s32 searchX;                /* +0xC0: where the sector search looks */
    s32 searchY;                /* +0xC4 */
    s32 searchZ;                /* +0xC8 */
    u8 unknown_CC[0xEA - 0xCC];
    u16 lastSector;             /* +0xEA */
};

extern u8 gRaceTraffic;                     /* the traffic's cap (traffic.c) */
extern u32 gTrafficSpeedUpFrames;           /* the frames between speed-ups (the level's +0x14) */
extern u32 gTrafficTopSpeed;                /* the top speed (the level's +0x18) */
extern u32 gTrafficAimReach;                /* a point's reach, times the speed (the level's +0x0C) */
extern s32 gViewTarget;                     /* the player's entity */
extern u8 gVehiclesAlive;                   /* the vehicles alive */
extern struct Entity *gTrafficRecords[8];   /* the vehicles, by slot */
extern s32 gFrameStep;                      /* the frame's step */
extern const s32 sTrafficLaneOffsets[];     /* a lane's offset from the path, by lane */
extern const u8 Render_EmitWall[];          /* the IWRAM renderer, in the cartridge */
extern const u8 Render_ArcTangent[];        /* one of its routines: an angle from two sides */

/* matching: the thrown state takes its absolute values in line (cmp r0, #0;
 * bge; negs r0, r0 at 0x0811A232, 0x0811A23E and 0x0811A2D2); the two
 * distances go through Math_Abs (bl at 0x08119C42 and 0x0811A220). */
#define ABS(x)          ((x) < 0 ? -(x) : (x))
s32 Math_Abs(s32 value);        /* an absolute value (engine_vector.c) */
s32 Math_SquareRoot(s32 value); /* a square root */
s32 Iwram_Call2(u32 routine, s32 a, s32 b);
void Sector_RemoveEntity(struct World *world, struct Entity *entity);
void Sector_AddEntity(struct World *world, struct Entity *entity);
u32 Traffic_FindSector(struct World *world);
/* as track_ground.c defines it: with a 16-bit sector here the sectors found
 * ahead are extended, and the cartridge passes them as they are (adds r1,
 * r4, #0 at 0x0811A10E) */
s32 Ground_GetHeight(struct World *world, u32 sector, s32 x, s32 z);
s32 Entity_BumpCars(struct World *world, struct Entity *entity);
void Entity_PutOnGround(struct World *world, struct Entity *entity);
bool32 Body_BounceOffWalls(struct World *world, struct Entity *entity);   /* body_walls.c */
void Memory_Free(void *block);
void World_UnlinkEntity(struct World *world, u32 index);

#define ANGLE_ROUTINE   (((u32)Render_ArcTangent - (u32)Render_EmitWall) >> 2)
#define NO_SECTOR       0xFFFF
#define STATE_NEW       0
#define STATE_DRIVING   1
#define STATE_GONE      2
#define STATE_THROWN    3
#define MODE_LANE       1
#define MODE_PATH       2
#define BASE_SPEED      5
#define FAR             0x2000
#define THROWN_FAR      1000
#define TURN_FRAMES     8
#define TURN_STEP       0x200
#define STEEP           0x4000
#define SLOTS           8
#define HIT             2

/* rom:0x11A4E4 -- a path's point index wrapped: a copy of traffic_sector.c's
 * inline function.  matching: the lane's next point is its parameter, wrapped
 * and copied back (the sum at 0x08119DF4, the wrap to
 * 0x08119E06), below zero as (index - 2) + points. */
inline s32 Path_WrapPointIndex(s32 index, const struct PathSegment *path)
{
    if (index >= path->points - 2)
        index = 0;
    if (index < 0)
        index += path->points - 2;
    return index;
}

/* rom:0x119BA8 -- a traffic vehicle's frame, by its state: driving, new,
 * thrown, gone. */
s32 Traffic_RunVehicle(struct World *world, struct Entity *entity)
{
    /* matching: the gone test's z is its own, declared first; its x stays
     * the shared dx (101 instructions apart with dz, 100 with gapZ; the
     * pair apart, 102) */
    s32 gapZ;
    /* matching: 32 bits wide: as a u16 it is copied to a second register
       that the cartridge does not have (after 0x08119BBC) */
    s32 state = entity->state;
    s32 speed;
    struct PathPoint *from;
    u16 node = entity->node;
    struct TrafficDrive *drive = entity->drive;
    s32 length;
    s32 dx;
    s32 dz;
    /* matching: a second pair, for the lane's direction and the move's two
       products; the turn's end and the path's direction are in dx and dz.
       With one pair for all, the pair outranks the entity, which the
       cartridge keeps in r7 (0x08119BB6) */
    s32 dirX;
    s32 dirZ;
    struct PathSegment *segment;
    struct PathPoint *point;
    struct Entity *player;
    s32 distance;
    s32 i;

    if (gRaceTraffic == 0)
        return 1;
    if (state == STATE_DRIVING)
    {
        entity->speed = BASE_SPEED;
        entity->timer++;
        if (entity->timer >= gTrafficSpeedUpFrames)
        {
            if ((u32)entity->speed < gTrafficTopSpeed)
                entity->speed++;
            entity->timer = 0;
        }
        speed = entity->speed;
        /* matching: the player through a pointer: the index is multiplied
           before the entities are loaded (0x08119C14, 0x08119C1A) */
        player = &world->entities[gViewTarget];
        dx = (player->x >> 8) - (entity->x >> 8);
        dz = (player->z >> 8) - (entity->z >> 8);
        dx >>= 8;
        dz >>= 8;
        /* matching: the sum is a variable handed to Math_Abs and set from
           its answer (adds r0, r1, #0 at 0x08119C40, adds r1, r0, #0 at
           0x08119C46; the same at 0x0811A21E in the thrown state) */
        distance = dx * dx + dz * dz;
        distance = Math_Abs(distance);
        if (distance > FAR)
        {
            entity->state = STATE_GONE;
            return 1;
        }
        /* matching: each point's address is the segment's first point plus the
           index, two additions (0x08119E08..0x08119E1C), as in Traffic_Spawn */
        /* matching: the segment in its variable first: the cartridge loads
           the world again for the points (0x08119C82) */
        segment = &world->segments[entity->segment];
        point = &world->points[segment->firstPoint] + entity->point;
        if (drive->turnLeft != 0)
        {
            drive->progress += TURN_STEP;
            drive->turnLeft--;
            entity->velocityX = drive->fromX + (drive->turnX * drive->progress >> 12);
            /* matching: the progress written first for z: the cartridge
               reloads it (ldr r2, [r3, #24] at 0x08119CC2) before the
               turn's z (ldr r0, [r3, #20] at 0x08119CC4) */
            entity->velocityZ = drive->fromZ + (drive->progress * drive->turnZ >> 12);
            entity->heading = Iwram_Call2(ANGLE_ROUTINE, entity->velocityX, entity->velocityZ);
            entity->targetHeading = entity->heading;
            if (drive->turnLeft == 0)
            {
                dx = drive->aimX - (entity->x >> 8);
                dz = drive->aimZ - (entity->z >> 8);
                length = Math_SquareRoot(dx * dx + dz * dz);
                /* matching: each difference is shifted in place, then copied
                   for the division (lsls r4, r4, #12; adds r0, r4, #0 at
                   0x08119D0C; the same along the path at 0x08119F6E) */
                dx <<= 12;
                entity->velocityX = dx / length;
                dz <<= 12;
                entity->velocityZ = dz / length;
            }
        }
        /* matching: the two velocities are read, then multiplied, then added
           (0x08119D24 to 0x08119D38) */
        dirX = entity->velocityX;
        dirZ = entity->velocityZ;
        dirX *= speed;
        dirZ *= speed;
        entity->x += dirX;
        entity->z += dirZ;
        if (entity->spin != 0)
        {
            entity->heading += entity->spin;
            entity->spin >>= 1;
            if (entity->spin == 0)
            {
                entity->speed = 1;
                entity->timer = 0;
            }
        }
        else if (entity->heading != entity->targetHeading)
        {
            s32 diff = entity->heading - entity->targetHeading;
            s32 half = diff >> 1;

            if (diff == 0)
                entity->heading = entity->targetHeading;
            else if (diff < 0)
                entity->heading += half;
            else
                entity->heading -= half;
        }

        segment = &world->segments[entity->segment];
        if (segment == NULL)
            return NO_SECTOR;
        if (entity->mode == MODE_LANE)
        {
            /* matching: the two differences are shifted in a second step, here
               and in the two tests below (asrs r5, r5, #8; asrs r4, r4, #8 at
               0x08119DC4, 0x08119EE8 and 0x08119FB6) */
            dx = (drive->aimX << 8) - entity->x;
            dz = (drive->aimZ << 8) - entity->z;
            dx >>= 8;
            dz >>= 8;
            if ((u32)((dx * dx + dz * dz) >> 8) < gTrafficAimReach * speed)
            {
                s32 next;
                /* matching: the lane's length is its own (adds r5, r0, #0 at
                   0x08119E46); the function's is the turn's end's and the
                   path's */
                s32 laneLength;
                s32 unitX;
                s32 unitZ;

                from = point;
                next = Path_WrapPointIndex(entity->point + entity->laneStep, segment);
                point = &world->points[segment->firstPoint] + next;
                entity->point = next;
                dirX = point->x - from->x;
                dirZ = point->z - from->z;
                laneLength = Math_SquareRoot(dirX * dirX + dirZ * dirZ);
                unitX = (dirX << 12) / laneLength;
                unitZ = (dirZ << 12) / laneLength;
                drive->aimX = point->x + (unitZ * sTrafficLaneOffsets[drive->lane] >> 8);
                drive->aimZ = point->z - (sTrafficLaneOffsets[drive->lane] * unitX >> 8);
                dirX = drive->aimX - from->x;
                dirZ = drive->aimZ - from->z;
                unitX = (dirX << 12) / laneLength;
                unitZ = (dirZ << 12) / laneLength;
                drive->fromX = entity->velocityX;
                drive->fromZ = entity->velocityZ;
                drive->turnX = unitX - entity->velocityX;
                drive->turnZ = unitZ - entity->velocityZ;
                drive->progress = 0;
                drive->turnLeft = TURN_FRAMES;
            }
        }
        else if (entity->mode == MODE_PATH)
        {
            /* matching: the drive is read again from the entity into r9
               (0x08119ED2); the function's own pointer is in the frame
               (sp+16), and this turn's length beside it (sp+20) */
            struct TrafficDrive *turn = entity->drive;

            dx = (point->x << 8) - entity->x;
            dz = (point->z << 8) - entity->z;
            dx >>= 8;
            dz >>= 8;
            if ((u32)((dx * dx + dz * dz) >> 8) < gTrafficAimReach * speed)
            {
                s32 next;

                from = point;
                next = entity->point + 1;
                if (next >= segment->points)
                    entity->state = entity->mode;
                else
                {
                    point = &world->points[segment->firstPoint] + next;
                    entity->point = next;
                    dx = point->x - from->x;
                    dz = point->z - from->z;
                    length = Math_SquareRoot(dx * dx + dz * dz);
                    turn->fromX = entity->velocityX;
                    turn->fromZ = entity->velocityZ;
                    dx <<= 12;
                    turn->turnX = dx / length - entity->velocityX;
                    dz <<= 12;
                    turn->turnZ = dz / length - entity->velocityZ;
                    turn->aimX = point->x;
                    turn->aimZ = point->z;
                    turn->progress = 0;
                    turn->turnLeft = TURN_FRAMES;
                }
            }
        }
        else
        {
            dx = (point->x << 8) - entity->x;
            gapZ = (point->z << 8) - entity->z;
            dx >>= 8;
            gapZ >>= 8;
            if ((u32)((dx * dx + gapZ * gapZ) >> 8) < gTrafficAimReach * speed)
                entity->state = STATE_GONE;
        }

        Sector_RemoveEntity(world, entity);
        world->searchX = entity->x >> 8;
        world->searchZ = entity->z >> 8;
        world->lastSector = entity->node;
        entity->node = Traffic_FindSector(world);
        if (entity->node == NO_SECTOR)
            entity->node = node;
        entity->y = Ground_GetHeight(world, entity->node, entity->x >> 8, entity->z >> 8);
        if (entity->node != node || !(drive->flags & 1))
        {
            drive->flags |= 1;
            if (entity->mode == MODE_LANE)
            {
                struct TrafficDrive *ahead = entity->drive;
                /* the ground's height ahead and the climb to it in variables
                   of their own: the cartridge subtracts the car's height
                   (0x0811A086..0x0811A08A) before it loads the angle
                   routine's address (0x0811A08C) */
                s32 groundAhead = Ground_GetHeight(world, entity->node,
                                                   (entity->x + ahead->fromX + ahead->turnX) >> 8,
                                                   (entity->z + ahead->fromZ + ahead->turnZ) >> 8);
                s32 climb = groundAhead - entity->y;

                entity->pitch = -Iwram_Call2(ANGLE_ROUTINE, climb, 0xC00);
            }
        }
        Sector_AddEntity(world, entity);
        if (entity->mode == MODE_LANE)
        {
            u32 near;
            u32 far;

            world->searchX = (entity->x + (entity->velocityX << 7)) >> 8;
            world->searchZ = (entity->z + (entity->velocityZ << 7)) >> 8;
            world->lastSector = entity->node;
            near = Traffic_FindSector(world);
            if (near != NO_SECTOR)
            {
                world->searchX += entity->velocityX >> 5;
                world->searchZ += entity->velocityZ >> 5;
                world->lastSector = near;
                far = Traffic_FindSector(world);
                if (far != NO_SECTOR)
                {
                    s32 nearHeight = Ground_GetHeight(world, near, world->searchX, world->searchZ);
                    s32 farHeight;
                    s32 rise;

                    world->searchX -= entity->velocityX >> 5;
                    world->searchZ -= entity->velocityZ >> 5;
                    farHeight = Ground_GetHeight(world, far, world->searchX, world->searchZ);
                    rise = nearHeight - farHeight;
                    if (rise >= 0 ? rise > STEEP : farHeight - nearHeight > STEEP)
                        entity->state = STATE_THROWN;
                }
            }
        }
        i = Entity_BumpCars(world, entity);
        if (i != 0 && (i & HIT))
            return 1;
        entity->slot = 0xFF;
    }
    else if (state == STATE_NEW)
    {
        Entity_PutOnGround(world, entity);
        /* matching: the state set in a do-while (0), the shape of a
           statement macro: the cartridge stores it through the address
           kept in r5 (strh r0, [r5, #0] at 0x0811A198) */
        do {
            entity->state = STATE_DRIVING;
        } while (0);
        entity->line = 0;
    }
    else if (state == STATE_THROWN)
    {
        s32 ageStep = 600 / (gFrameStep / 28);

        entity->thrownTime += ageStep;
        /* matching: two tests with the same body: the cartridge has the body
           after the first (0x0811A1DA) and the second jumps back to it
           (beq at 0x0811A1EC) */
        if (entity->thrownTime > 500)
        {
            if (entity->thrownTime > 2000)
            {
                entity->state = STATE_GONE;
                return 1;
            }
            if (!(entity->flags & 4))
            {
                entity->state = STATE_GONE;
                return 1;
            }
        }
        player = &world->entities[gViewTarget];
        dx = (player->x >> 8) - (entity->x >> 8);
        dz = (player->z >> 8) - (entity->z >> 8);
        dx >>= 8;
        dz >>= 8;
        distance = dx * dx + dz * dz;
        distance = Math_Abs(distance);
        if (distance > THROWN_FAR)
        {
            entity->state = STATE_GONE;
            return 1;
        }
        if (ABS(entity->velocityX) > 1 || ABS(entity->velocityZ) > 1)
        {
            world->lastSector = entity->node;
            Body_BounceOffWalls(world, entity);
        }
        entity->x += entity->velocityX;
        entity->z += entity->velocityZ;
        entity->velocityX -= entity->velocityX >> 5;
        if (entity->velocityX == -1)
            entity->velocityX = 0;
        entity->velocityZ -= entity->velocityZ >> 5;
        if (entity->velocityZ == -1)
            entity->velocityZ = 0;
        world->searchX = entity->x >> 8;
        world->searchY = entity->y >> 8;
        world->searchZ = entity->z >> 8;
        world->lastSector = entity->node;
        if (entity->spin != 0)
        {
            entity->heading += entity->spin;
            entity->spin -= entity->spin >> 4;
            if (ABS(entity->spin) <= 15)
                entity->spin = 0;
        }
        node = entity->node;
        Sector_RemoveEntity(world, entity);
        world->searchX = entity->x >> 8;
        world->searchZ = entity->z >> 8;
        world->lastSector = entity->node;
        entity->node = Traffic_FindSector(world);
        if (entity->node == NO_SECTOR)
            entity->node = node;
        Sector_AddEntity(world, entity);
        entity->y = Ground_GetHeight(world, entity->node, entity->x >> 8, entity->z >> 8);
        Entity_BumpCars(world, entity);
        entity->slot = 0xFF;
    }
    else if (state == STATE_GONE)
    {
        if (drive != NULL)
        {
            Memory_Free(drive);
            entity->drive = NULL;
        }
        entity->status &= ~1;
        entity->slot = 0xFF;
        World_UnlinkEntity(world, entity->number);
        gVehiclesAlive--;
        for (i = 0; i < SLOTS; i++)
        {
            if (gTrafficRecords[i] == entity)
            {
                gTrafficRecords[i] = NULL;
                break;
            }
        }
    }
    return 1;
}
