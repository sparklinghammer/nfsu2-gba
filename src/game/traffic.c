/* rom:0x119284..0x119BA8 -- the traffic: its level's numbers set at the
 * start of a race, the spawn points that call the spawner, and the
 * spawner itself.
 *
 * Read alive in specs/NFSU2_MODEL_FORMAT.md, section 8db: the level at
 * gTrafficLevel (0x03000078) picks a row of eight words at sTrafficLevels
 * (rom:0x78C190) (the cap, the reach squared, the timer reload, and five
 * more); a spawn point is a placement of type 42 or 45 whose mesh number (90
 * or 91) is never drawn. The live count is gVehiclesAlive (0x03006390), the
 * cap gRaceTraffic (0x030063B0).
 *
 * The spawner's history is in docs/NFSU2_DECOMPILATION.md (batches 175 to
 * 497); traffic_vehicle_08119BA8.c's frame drives what it makes. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "memory.h"
#include "race.h"
#include "track.h"
#include "game_state.h"
#include "iwram_routines.h"
#include "link_exchange.h"

/* A vehicle's driving, a block given at its set-up (the entity's car). */
struct TrafficDrive
{
    s32 aimX;                   /* +0x00: the place it drives to, whole units */
    s32 aimZ;                   /* +0x04 */
    s32 fromX;                  /* +0x08: its heading when a turn began */
    s32 fromZ;                  /* +0x0C */
    s32 turnX;                  /* +0x10: the change of heading over a turn */
    s32 turnZ;                  /* +0x14 */
    s32 progress;               /* +0x18 */
    s32 turnLeft;               /* +0x1C */
    u32 flags;                  /* +0x20 */
    s32 lane;                   /* +0x24: an index of sTrafficLaneOffsets (0x0878C22C) */
};

extern u8 gVehiclesAlive;                   /* the vehicles alive */
extern u8 gPlayerSpawnTimer;                /* frames to the next spawn by the player */
extern s32 gUnusedTrafficFour;
extern u32 gSpawnReach;                     /* the reach */
extern s32 gSpawnReload;                    /* the timer reload */
extern s32 gTrafficAimReach;
extern s32 gTrafficUnusedRange;             /* a level's unusedRange: written here, read by
                                               nothing */
extern s32 gTrafficSpeedUpFrames;
extern s32 gTrafficTopSpeed;
extern u32 gVehicleKinds;                   /* the kinds of vehicle drawn from */
extern u8 gSpawnInReach;                    /* a spawn point was in reach this frame */

s32 Iwram_Call2(u32 routine, s32 a, s32 b);
u32 Traffic_Spawn(struct World *world, struct Entity *source, u32 kind);

#define NO_VEHICLE      0xFFFF
#define NO_SLOT         0xFF
#define FIRST_SPAWN     0x60
#define KIND_COUNT      7
#define PLAYER_SPAWNS   4       /* the player spawns traffic while fewer are alive */
#define SLOTS           8       /* the vehicles' slots */

/* The kinds of spawn, Traffic_Spawn's third argument. */
#define FROM_POINT      0       /* at a spawn point, at half speed */
#define FROM_PLAYER     1       /* on the path ahead of or behind the player */
#define FROM_POINT_FAST 2       /* at a spawn point of type 42 */

#define SPAWN_DISTANCE  0x18FFFFF   /* squared, whole units: past it from the player */
#define CLEAR_DISTANCE  0x8FFFF     /* squared, 1/256ths: nothing nearer */

/* The words a traffic vehicle or its spawn point keeps of its own, where a
 * car has its height and its lines (entity.h). */
#define laneStep            height[1]
#define vehiclePoint        altLine     /* its point in its segment */
#define vehicleKind         forward     /* the kind it was spawned with */
#define spawnTimer          line        /* a spawn point's frames to the next spawn */

/* A path's point index wrapped: traffic_sector.c's inline function
 * (rom:0x11A4E4), inlined three times in the spawner.
 * matching: each wrap is the inline's parameter, tested and copied back to
 * the variable (adds r2, r7, #1 ... mov r9, r2 at 0x08119664..0x08119678;
 * the same at 0x08119722 and 0x08119882), and the wrap below zero is
 * (index - 2) + points (subs r0, r2, #2; adds r2, r0, r3 at 0x08119674).
 * Static here: its one copy out of line is traffic_sector.c's. */
static inline s32 Path_WrapPointIndex(s32 index, const struct PathSegment *path)
{
    if (index >= path->points - 2)
        index = 0;
    if (index < 0)
        index += path->points - 2;
    return index;
}

/* rom:0x119284 -- the level's numbers taken from its row (level 4 and
 * above take level 3's), the reach doubled in the races Race_IsDrag
 * picks, and no traffic in a link race or when Race_IsDrift says so. */
void Traffic_SetUpLevels(void)
{
    u32 level;
    s32 i;

    gVehiclesAlive = 0;
    gPlayerSpawnTimer = FIRST_SPAWN;
    for (i = 0; i < SLOTS; i++)
        gTrafficRecords[i] = NULL;
    gUnusedTrafficFour = 4;
    level = gTrafficLevel;
    if (level > 4)
        level = 3;
    gSpawnReach = sTrafficLevels[level].reach;
    if (Race_IsDrag())
        gSpawnReach *= 2;
    gSpawnReload = sTrafficLevels[level].reload;
    gTrafficAimReach = sTrafficLevels[level].aimReach;
    gTrafficUnusedRange = sTrafficLevels[level].unusedRange;
    gTrafficSpeedUpFrames = sTrafficLevels[level].speedUpFrames;
    gTrafficTopSpeed = sTrafficLevels[level].topSpeed;
    gTrafficDistance = sTrafficLevels[level].distance;
    gRaceTraffic = sTrafficLevels[level].cap;
    gVehicleKinds = KIND_COUNT;
    if (gLinkMode || Race_IsDrift())
        gRaceTraffic = 0;
}

/* rom:0x119380 -- the traffic the player brings (PlayerCar_Drive does not call this in a
 * drag or a drift): unless a spawn point was in reach this frame, a vehicle every
 * reload frames while fewer than four are alive. */
s32 Traffic_SpawnByPlayer(struct World *world)
{
    if (gSpawnInReach)
    {
        gSpawnInReach = 0;
    }
    else if (gRaceTraffic && gVehiclesAlive < PLAYER_SPAWNS)
    {
        struct Entity *player = &world->entities[gViewTarget];

        if (--gPlayerSpawnTimer == 0)
        {
            if (Traffic_Spawn(world, player, FROM_PLAYER) != NO_VEHICLE)
                gVehiclesAlive++;
            gPlayerSpawnTimer = gSpawnReload;
        }
    }
    return 1;
}

/* rom:0x1193FC -- a spawn point of placement type 45 or 46: set up once
 * (its slot emptied), then, within reach of the player and below the cap,
 * a vehicle of kind 0 every reload frames from the path it names. */
s32 Traffic_RunSpawnPoint(struct World *world, struct Entity *point)
{
    s32 state = point->state;

    if (gRaceTraffic == 0)
    {
        point->ground = NO_SLOT;
        return 1;
    }
    if (gVehiclesAlive >= gRaceTraffic)
        return 1;
    if (state == 1)
    {
        struct Entity *player = &world->entities[gViewTarget];
        s32 dx = (player->x >> 8) - (point->x >> 8);
        s32 dz = (player->z >> 8) - (point->z >> 8);

        dx >>= 8;
        dz >>= 8;
        if ((u32)(dx * dx + dz * dz) >= gSpawnReach)
            return 1;
        gSpawnInReach = state;
        if (--point->spawnTimer > 0)
            return 1;
        if (Traffic_Spawn(world, point, FROM_POINT) != NO_VEHICLE)
            gVehiclesAlive++;
        point->spawnTimer = gSpawnReload;
    }
    else if (state == 0)
    {
        Entity_PutOnGround(world, point);
        point->state = 1;
        point->spawnTimer = 0;
        point->ground = NO_SLOT;
    }
    return 1;
}

/* Four points of the cartridge lack STATUS_RUN (Old City, Archway, two in the reversed
 * Fairground Drag): Render_AddEntities runs them, only while their sector is drawn. */

/* rom:0x1194CC -- the same for placement type 42, whose vehicles are of
 * kind 2 (the copy differs from the one above by that number only). */
s32 Traffic_RunSpawnPointAhead(struct World *world, struct Entity *point)
{
    s32 state = point->state;

    if (gRaceTraffic == 0)
    {
        point->ground = NO_SLOT;
        return 1;
    }
    if (gVehiclesAlive >= gRaceTraffic)
        return 1;
    if (state == 1)
    {
        struct Entity *player = &world->entities[gViewTarget];
        s32 dx = (player->x >> 8) - (point->x >> 8);
        s32 dz = (player->z >> 8) - (point->z >> 8);

        dx >>= 8;
        dz >>= 8;
        if ((u32)(dx * dx + dz * dz) >= gSpawnReach)
            return 1;
        gSpawnInReach = state;
        if (--point->spawnTimer > 0)
            return 1;
        if (Traffic_Spawn(world, point, FROM_POINT_FAST) != NO_VEHICLE)
            gVehiclesAlive++;
        point->spawnTimer = gSpawnReload;
    }
    else if (state == 0)
    {
        Entity_PutOnGround(world, point);
        point->state = 1;
        point->spawnTimer = 0;
        point->ground = NO_SLOT;
    }
    return 1;
}

/* rom:0x11959C -- a traffic vehicle made near the player (FROM_PLAYER) or
 * at a spawn point (FROM_POINT, FROM_POINT_FAST); answers its entity's
 * index, 0xFFFF for none.
 *
 * Nothing when no entity is free or the cap is 0. The new entity's mode is
 * the kind, and it is given a 40-byte drive block.
 *
 * By the player: from the player's point of its segment, the path's
 * direction is taken against the player car's heading (its body's third
 * row) and a lane is drawn at random (step 1 and lane 0, or step -1 and
 * lane 2). The path is walked on until a point is past SPAWN_DISTANCE from
 * the player; the vehicle goes there, unless one of the cars racing
 * (tested against the entity's place before it is set, as the cartridge
 * reads it) or another vehicle is within CLEAR_DISTANCE: then its block is
 * given back and nothing is made. It is set off along its lane's
 * direction, put aside by the lane's offset, and aims at the next point so
 * set aside.
 *
 * By a spawn point: from the segment's first point towards its second, its
 * angle from the second point's heading less a quarter turn, at half speed
 * for FROM_POINT.
 *
 * Then a model is drawn by the frame counter among gVehicleKinds, its
 * picture and mesh taken from the table, the entity linked to its sector,
 * a free slot of gTrafficRecords taken, and the drive's turn cleared. */
u32 Traffic_Spawn(struct World *world, struct Entity *source, u32 kind)
{
    /* matching: the declarations' order is the frame's: the cartridge
       keeps the segment at sp+12, `from` at sp+16, the drive block at
       sp+20, the direction at sp+24, the index at sp+28, the lane at
       sp+32 and the two offsets at sp+36 and sp+40. The segment and the
       two points are the function's, one of each for both cases (the same
       two slots, and `to` in sl, in each). */
    struct PathSegment *segment;
    struct PathPoint *from;
    struct PathPoint *to;
    s32 start;
    s32 headX;
    struct TrafficDrive *drive;
    s32 direction;
    u32 index;
    s32 lane;
    s32 offsetX;
    s32 offsetZ;
    struct Entity *vehicle;
    s32 point;
    s32 dx;
    s32 dz;
    s32 sourceZ;
    s32 wz;
    s32 length;
    s32 i;

    /* matching: called without the world, which is still in r0 */
    index = ((s32 (*)(void))Entity_Allocate)();
    if (index == NO_ENTITY)
        return index;
    if (gRaceTraffic == 0)
        return NO_ENTITY;
    vehicle = &world->entities[index];
    vehicle->vehicleKind = kind;
    drive = Memory_AllocateBlock(sizeof(struct TrafficDrive));
    vehicle->car = (struct CarState *)drive;     /* a vehicle's own block */
    switch (kind)
    {
    case FROM_PLAYER:
    {
        struct Entity *car = world->entities;
        struct CarState *state = source->car;
        s32 blocked;
        s32 count;
        struct Entity **record;
        s32 dot;

        segment = &world->segments[source->segment];
        if (segment == NULL)
        {
            if (drive != NULL)
            {
                Memory_Free(drive);
                vehicle->car = NULL;
            }
            return NO_ENTITY;
        }
        /* matching: the source's point is the walk's point first, and the
           start a copy of it made once the points' address is worked out
           (ldrsh r2; mov r9, r2 at 0x08119644, mov r7, r9 at 0x08119658);
           the wrap then sets the point again (mov r9, r2 at 0x08119678) */
        point = source->point;
        from = &world->path[segment->firstPoint] + (start = point);
        point = Path_WrapPointIndex(start + 1, segment);
        to = &world->path[segment->firstPoint] + point;
        dx = to->x - from->x;
        dz = to->z - from->z;
        /* matching: the product is made before direction is set (movs r2, #1;
           str r2, [sp, #24] at 0x081196AC) */
        dot = dx * state->body.orientation[6] + state->body.orientation[8] * dz;
        direction = 1;
        if (dot <= 0)
        {
            /* matching: the direction is set before the swap's copy
               (0x081196B4, then ldr r0, [sp, #16] at 0x081196BA) */
            struct PathPoint *swap;

            direction = -1;
            swap = from;
            from = to;
            to = swap;
            point = start;
        }
        if (Random_Next() & kind)
        {
            vehicle->laneStep = kind;
            lane = 0;
        }
        else
        {
            /* matching: the step read zero-extended into a temporary and
               or-ed into the constant (ldrh r2; ldr r1, =0xFFFF; orrs r1, r2
               at 0x081196E0); in one expression agbcc folds the or to a store
               of -1, and read without the cast it loads with ldrsh */
            u32 step = (u16)vehicle->laneStep;

            vehicle->laneStep = 0xFFFF | step;
            lane = 2;
        }
        /* matching: the source's z is one value for the walk, its x is worked
           out again (the cartridge keeps z in r7 from 0x08119700 and copies x
           from ip to r2 at the loop's head, 0x0811971C) */
        dx = to->x - (source->x >> 8);
        sourceZ = source->z >> 8;
        /* matching: the walk's z difference is not dz (r3 here and to the
           offset's shift at 0x0811977A, r5 for dz in the loops below) */
        wz = to->z - sourceZ;
        while (dx * dx + wz * wz <= SPAWN_DISTANCE)
        {
            from = to;
            point = Path_WrapPointIndex(point + direction, segment);
            to = &world->path[segment->firstPoint] + point;
            dx = to->x - (source->x >> 8);
            wz = to->z - sourceZ;
        }
        blocked = 0;
        /* matching: the cars' count is a variable, read before the two
           offsets are made and again after each car (ldr r0, [r1] at
           0x08119774, before the shifts; again at 0x081197CA), as
           race_cars.c's Race_UpdateCars reads it; the car steps before
           the counter (add r8, r0 at 0x081197C4, then adds r7, #1) */
        i = 0;
        count = gOpponentCount;
        offsetX = dx << 8;
        offsetZ = wz << 8;
        for (; i < count; car++, i++, count = gOpponentCount)
        {
            /* matching: the differences are dx and dz again (r4 and r5,
               0x0811978A to 0x0811979A; a block's own land in r1, r0) */
            dx = (car->x - vehicle->x) >> 8;
            dz = (car->z - vehicle->z) >> 8;
            if (dx * dx + dz * dz <= CLEAR_DISTANCE)
            {
                blocked++;
                break;
            }
        }
        vehicle->x = offsetX + source->x;
        vehicle->z = offsetZ + source->z;
        /* matching: a do-while: the cartridge's loop holds its body once, tests
           i <= 7 at its end only and has its found block out of line
           (0x081197BC); a for rolls the body up to the break to its end and
           copies it before the loop, as the first loop above is built. The
           slots are walked by a pointer set after the counter (ldr r2 at
           0x08119808, before the distance's constant) */
        i = 0;
        record = gTrafficRecords;
        do
        {
            /* matching: the slot is tested, then read into the first loop's
               variable (cmp r0, #0 at 0x0811980E, mov r8, r0 at 0x08119812) */
            if (*record != NULL)
            {
                car = *record;
                dx = (car->x - vehicle->x) >> 8;
                dz = (car->z - vehicle->z) >> 8;
                if (dx * dx + dz * dz <= CLEAR_DISTANCE)
                {
                    blocked++;
                    break;
                }
            }
            record++;
        } while (++i < SLOTS);
        if (blocked)
        {
            if (vehicle->car != NULL)
            {
                Memory_Free(vehicle->car);
                vehicle->car = NULL;
            }
            return NO_ENTITY;
        }
        vehicle->sector = to->node;
        if (vehicle->laneStep != direction)
        {
            struct PathPoint *swap = from;

            from = to;
            to = swap;
            point = Path_WrapPointIndex(point - direction, segment);
        }
        vehicle->vehiclePoint = point;
        vehicle->nextDrawn = 0xFFFF;
        vehicle->status = STATUS_LIVE;
        vehicle->flags = FLAG_ALWAYS;
        vehicle->frame = 0;
        vehicle->next = -1;
        vehicle->animationTime = 0;
        vehicle->y = source->y;
        vehicle->state = ENTITY_NEW;
        vehicle->velocityY = 0;
        vehicle->speed = 1;
        vehicle->spawnCleared = 0;
        vehicle->type = TYPE_TRAFFIC;
        dx = to->x - from->x;
        dz = to->z - from->z;
        length = Math_SquareRoot(dx * dx + dz * dz);
        vehicle->yaw = Iwram_Call2(ANGLE_ROUTINE, dx, dz);
        vehicle->heading = vehicle->yaw;
        dx = (dx << 12) / length;
        vehicle->velocityX = dx;
        /* matching: the z speed is stored from the quotient, and dz made from
           it by the product (str r0, [r6, #32] at 0x08119930, then adds r5,
           r0, #0 and muls r5, r1); the x speed goes through dx */
        vehicle->velocityZ = (dz << 12) / length;
        dx *= sTrafficLaneOffsets[lane];
        dz = vehicle->velocityZ * sTrafficLaneOffsets[lane];
        vehicle->x += dz;
        vehicle->z -= dx;
        drive->aimX = to->x + (dz >> 8);
        drive->aimZ = to->z - (dx >> 8);
        drive->lane = lane;
        vehicle->segment = source->segment;
        break;
    }
    case FROM_POINT:
    case FROM_POINT_FAST:
    {
        s32 x;
        s32 z;

        vehicle->vehiclePoint = 1;
        segment = &world->segments[source->segment];
        if (segment == NULL)
        {
            if (vehicle->car != NULL)
            {
                Memory_Free(vehicle->car);
                vehicle->car = NULL;
            }
            return NO_ENTITY;
        }
        from = &world->path[segment->firstPoint];
        to = from + 1;
        vehicle->nextDrawn = 0xFFFF;
        vehicle->status = STATUS_LIVE;
        vehicle->flags = FLAG_ALWAYS;
        vehicle->frame = 0;
        vehicle->next = -1;
        vehicle->animationTime = 0;
        vehicle->sector = from->node;
        vehicle->x = from->x << 8;
        vehicle->y = source->y;
        vehicle->z = from->z << 8;
        vehicle->state = ENTITY_NEW;
        vehicle->velocityY = 0;
        vehicle->pitch = 0;
        vehicle->speed = 1;
        vehicle->spawnCleared = 0;
        vehicle->yaw = to->direction - 0x1000;
        if ((u16)vehicle->yaw == 0xFFFF)
            vehicle->yaw = 0;
        if (vehicle->yaw < 0)
            vehicle->yaw += 0x4000;
        vehicle->yaw &= 0x3FFF;
        vehicle->heading = vehicle->yaw;
        vehicle->type = TYPE_TRAFFIC;
        x = from->x;
        z = from->z;
        {
            /* matching: the second point's two coordinates are read before
               either difference is made (ldr r0, [r1, #24] and ldr r1,
               [r2, #4] at 0x08119A62 and 0x08119A66, then the two subs) */
            s32 toX = from[1].x;
            s32 toZ = to->z;

            headX = toX - x;
            dz = toZ - z;
        }
        length = Math_SquareRoot(headX * headX + dz * dz);
        vehicle->yaw = Iwram_Call2(ANGLE_ROUTINE, headX, dz);
        vehicle->heading = vehicle->yaw;
        if (kind == FROM_POINT_FAST)
        {
            vehicle->velocityX = (headX << 12) / length;
            vehicle->velocityZ = (dz << 12) / length;
        }
        else
        {
            vehicle->velocityX = (headX << 11) / length;
            vehicle->velocityZ = (dz << 11) / length;
        }
        vehicle->heading = vehicle->yaw;
        drive->aimX = to->x;
        drive->aimZ = to->z;
        vehicle->x = x << 8;
        vehicle->y = source->y;
        vehicle->z = z << 8;
        vehicle->segment = source->segment;
        drive->progress = 0;
        break;
    }
    }

    {
        u32 model = (u32)gFramePhase % gVehicleKinds;

        if (model == gVehicleKinds)
            model--;
        /* the table is pairs of words: the mesh's address is
           (table + 2) + model * 4 in the cartridge (adds r1, #2 at
           0x08119B30), as a row's second word gives */
        vehicle->picture = sTrafficVehicleModels[model][0];
        vehicle->mesh = sTrafficVehicleModels[model][1];
        vehicle->model = model;
        vehicle->scale = 0x200;
    }
    World_LinkEntity(world, index);
    for (i = 0; i < SLOTS; i++)
    {
        if (gTrafficRecords[i] == NULL)
        {
            gTrafficRecords[i] = vehicle;
            break;
        }
    }
    drive->fromX = 0;
    drive->fromZ = 0;
    drive->turnX = vehicle->velocityX;
    drive->turnZ = vehicle->velocityZ;
    drive->flags = 0;
    drive->turnLeft = 0;
    return index;
}
