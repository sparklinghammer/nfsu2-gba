/* rom:0x12D438..0x12D954 -- the finish line and the checkpoint, and an entity of type
 * 22 spawned over another. FinishLine_Run was written as an attempt in the fifty-sixth
 * batch and matched in the four-hundred-and-second (docs/NFSU2_DECOMPILATION.md).
 *
 * The finish line and the checkpoint are entities of the track (their routines from the
 * table at sEntityRoutines (0x08786D48)): a car stands on one when its sector is the
 * entity's. Nothing is done in MODE_MENU_WORLD. A car that comes onto the line's sector
 * at stage 2 (its state's lineFlags, bits 0-1, set by path_lines.c) has done a lap: its
 * best lap (bestLap) and the lap's start (lapStart) are kept in frames of gRaceFrames
 * (0x030059C8), its laps left (lapsLeft, copied to lapsForPlace) counted down, and at
 * none left it has finished (ENTITY_FINISHED): with Race_IsLapKnockOut's races the
 * frame goes to the context's knockOutFinish and the first to finish gets -1 in result
 * (the others 0), else result gets the frame; the line counts its finishers (step). Bit
 * 4 of lineFlags is set while the car is on the line; leaving it, a car whose
 * lapDistance passed the context's finishDistance since it came on (lineDistance) gets
 * its lapsForPlace back from lapsLeft. In Race_IsLapKnockOut's races the car with the
 * most laps left, alone with them, then finishes too (RaceTime_ForecastFromLap). The
 * sprints and the drag races put every car at stage 2 each frame. While a car stands on
 * the checkpoint, bit 2 of lineFlags is set, its lapDistance kept in checkpointDistance
 * as it comes on; on the other cars the bit is cleared. Burst_Spawn takes a free entity
 * of the pool (entities.c's Entity_Allocate), makes it a TYPE_BURST at the source's place
 * raised by 0x2000 in its own sector, and gives its scale a random value of 512 give or
 * take 256 (kind 0), 0x300 (kind 1), or 0x300 with a second one of kind 1 beside it,
 * the two 0x8000 apart in x (kind 2); it links the new entity in (World_LinkEntity) and
 * returns its index, 0xFFFF when the pool is empty. Readings by the code. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "cars.h"
#include "race.h"
#include "track.h"

#define LAP_STAGE       3      /* bits 0-1 of lineFlags */
#define LAP_DONE        2
#define ON_CHECKPOINT   4
#define ON_LINE         0x10
#define RAISED          0x2000
#define APART           0x8000

#define FINISH_DISTANCE (gContext->finishDistance)   /* the context's finishDistance */

/* Where a car has its step, a finish line has two words: the finishers counted, then
 * their places. */
#define FINISHERS(line)     (&(line)->step)

/* rom:0x12D438 -- the finish line: the cars' laps counted and, in a lap
 * knock-out, the car alone with the most laps left finished.
 * matching: the flags byte is read through `flags` and written through
 * `car->lineFlags`. gcse's PRE takes a load of `*flags` after a test of
 * `*flags` as redundant and keeps the byte from the test; written through
 * the car, the address is an expression of its own and the cartridge's
 * reload comes out (`ldrb r0, [r7]` before each `&= ~ON_LINE`). The walker
 * `entity` is the same variable in the three loops, which puts it in r8
 * before the index; the leader is taken as `&world->entities[i]` (a base
 * and an offset stepping by 0xA4 beside the walker), the limit read from
 * the context in place, and the index compared first with the leader's
 * number. */
s32 FinishLine_Run(struct World *world, struct Entity *line)
{
    u16 *state = &line->state;
    s32 now = *state;
    s32 i;

    if (gRaceMode == MODE_MENU_WORLD)
        return 1;
    if (now == ENTITY_RUNNING)
    {
        struct Entity *entity = world->entities;
        struct Entity *leader;
        struct CarState *leading;
        s32 most;

        for (i = 0; i < gOpponentCount + 1; entity++, i++)
        {
            struct CarState *car = entity->car;
            s8 *flags;

            if (entity->state == ENTITY_FINISHED || entity->state == ENTITY_OUT)
                continue;
            if (Race_IsSprint() || Race_IsDrag())
                car->lineFlags = (car->lineFlags & ~LAP_STAGE) | LAP_DONE;
            flags = &car->lineFlags;
            if (entity->sector == line->sector)
            {
                if (!(*flags & ON_LINE))
                    car->lineDistance = car->lapDistance;
                car->lineFlags |= ON_LINE;
                if ((*flags & LAP_STAGE) == LAP_DONE)
                {
                    u32 best = car->bestLap;

                    if (best == 0)
                        car->bestLap = gRaceFrames;
                    else
                    {
                        u32 lap = gRaceFrames - car->lapStart;

                        if (lap < best)
                            car->bestLap = lap;
                    }
                    car->lapStart = gRaceFrames;
                    car->lapsForPlace = --car->lapsLeft;
                    if (car->lapsLeft <= 0)
                    {
                        car->lapsLeft = 0;
                        entity->state = ENTITY_FINISHED;
                        if (Race_IsLapKnockOut())
                        {
                            gContext->knockOutFinish[i] = gRaceFrames;
                            if (FINISHERS(line)[0] == 0)
                                car->result = -1;
                            else
                                car->result = 0;
                        }
                        else
                            car->result = gRaceFrames;
                        if (Race_IsDrift())
                            Drift_BankPoints(world);    /* matching: the world in r0, which
                                                           the routine does not read */
                        FINISHERS(line)[0]++;
                    }
                    else
                    {
                        entity->step = 0;
                        entity->point = 0;
                        car->lapDistance = 0;
                        car->unusedMaximum = 0;
                    }
                }
                car->lineFlags &= ~LAP_STAGE;
            }
            else if (*flags & ON_LINE)
            {
                if ((car->lapDistance < FINISH_DISTANCE && car->lineDistance < FINISH_DISTANCE)
                    || (car->lapDistance > FINISH_DISTANCE && car->lineDistance > FINISH_DISTANCE))
                    car->lineFlags &= ~ON_LINE;
                else
                {
                    if (car->lapDistance > FINISH_DISTANCE && car->lineDistance <= FINISH_DISTANCE)
                        car->lapsForPlace = car->lapsLeft;
                    car->lineFlags &= ~ON_LINE;
                }
            }
        }
        if (Race_IsLapKnockOut())
        {
            leader = NULL;
            most = 0;
            entity = world->entities;
            for (i = 0; i < gOpponentCount + 1; entity++, i++)
            {
                struct CarState *car = entity->car;

                if (entity->state != ENTITY_FINISHED && entity->state != ENTITY_OUT
                    && car->lapsLeft > most)
                {
                    most = car->lapsLeft;
                    leader = &world->entities[i];
                }
            }
            if (leader != NULL)
            {
                leading = leader->car;
                entity = world->entities;
                for (i = 0; i < gOpponentCount + 1; entity++, i++)
                {
                    struct CarState *car = entity->car;

                    if (entity->state != ENTITY_FINISHED && entity->state != ENTITY_OUT
                        && i != leader->number && car->lapsLeft == leading->lapsLeft)
                        goto clear;
                }
            }
            if (leader != NULL)
            {
                leader->state = ENTITY_FINISHED;
                RaceTime_ForecastFromLap(world, leader, gRaceFrames);
                leading->result = leading->lapsLeft;
                if (leader->number != gPlayerIndex)
                {
                    leader->status = 0;
                    leader->flags = 0;
                }
            }
        }
    clear:
        for (i = 0; i < gOpponentCount + 1; i++)
            FINISHERS(line)[i] = 0;
    }
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, line);
        *state = ENTITY_RUNNING;
        FINISHERS(line)[0] = now;
    }
    return 1;
}

/* rom:0x12D7AC -- the checkpoint. */
s32 Checkpoint_Run(struct World *world, struct Entity *checkpoint)
{
    u16 *state = &checkpoint->state;
    s32 now = *state;

    if (now == ENTITY_RUNNING)
    {
        struct Entity *entity = world->entities;
        s32 i;

        for (i = 0; i < gOpponentCount + 1; entity++, i++)
        {
            if (entity->sector == checkpoint->sector)
            {
                struct CarState *car = entity->car;
                s8 *flags = &car->lineFlags;
                s32 bit = ON_CHECKPOINT;    /* matching: the bit set comes from a register of its
                                               own */

                if (!(*flags & ON_CHECKPOINT))
                    car->checkpointDistance = car->lapDistance;
                *flags |= bit;
            }
            else if (entity->car != NULL)
                entity->car->lineFlags &= ~ON_CHECKPOINT;
        }
    }
    else if (now == ENTITY_NEW)
    {
        Entity_PutOnGround(world, checkpoint);
        *state = ENTITY_RUNNING;
    }
    return 1;
}

/* rom:0x12D854 -- a TYPE_BURST spawned over source; its index, or
 * 0xFFFF when there is none to take. */
s32 Burst_Spawn(struct World *world, struct Entity *source, u32 kind)
{
    s32 index = Entity_Allocate(world);
    struct Entity *entity;

    if (index == NO_ENTITY)
        return index;
    entity = &world->entities[index];
    entity->nextDrawn |= NO_ENTITY;
    entity->status = STATUS_LIVE;
    entity->frame = 0;
    entity->next |= NO_ENTITY;
    entity->mesh = 0;
    entity->animationTime = 0;
    entity->sector = source->sector;
    entity->x = source->x;
    entity->y = source->y + RAISED;
    entity->z = source->z;
    entity->type = TYPE_BURST;
    entity->car = NULL;
    switch (kind)
    {
    case 0:
        entity->scale = ((s32)(Random_Next() - 0x3FFF) >> 6) + 0x200;
        break;
    case 2:
    {
        s32 other = Burst_Spawn(world, source, 1);

        if (other != NO_ENTITY)
        {
            struct Entity *pair = &world->entities[other];

            pair->x -= APART;
            entity->x += APART;
        }
    }
        /* fall through */
    case 1:
        entity->scale = 0x300;
        break;
    }
    World_LinkEntity(world, index);
    return index;
}
