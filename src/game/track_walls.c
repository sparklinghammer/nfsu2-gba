/* rom:0x130434..0x130B90 -- an entity against the walls of its sector, an entity
 * stepped along the path, and a driven car led along it.
 *
 * Sector_FindSideMet tests (x, z) against each wall of the entity's sector (the sides
 * of its node whose edge's flags, or whose point's own flags, has WALL set) with the
 * wall test Wall_PushOut (track_ground.c), within 10000 squared; without a velocity it
 * answers the first wall met (1 for the first side); with one, only walls it moves into
 * count (its velocity times the wall's normal at normal, in 1/4096ths, below 0), the
 * velocity is handed to Math_PullBack with the normal and 0x80, and the last such wall
 * is answered. The two heights it is given (the bottom and the top of the mover) are
 * not read. Entity_StepAlongPath steps an entity along its segment of the path (the
 * world's segments, 8 bytes; points at path, 24 bytes): each frame its timer counts up,
 * and at its period the entity heads for the next point, its velocity the way there
 * times 1/period (the table at sReciprocals (0x0875B738)); at the segment's end it
 * stops (answer 2); on a segment with bit 1 of its flags it also faces along the path
 * and turns by the change of angle to the next point.
 *
 * Car_FollowPath (entity_triggers.c calls it with a limit, squared) projects the car's
 * place on the line from its point of the path to the next (Segment_NearestPoint); its
 * distance to the next point goes to the car's launch. Within the limit the car steps
 * on: at a point with a branch (branchStep not 0xFFFF; not for the player's car) it
 * turns into branchSegment at step branchStep, always when that segment is 0, else when
 * the car's place is set and a random byte beats the chance of the career's mode (three
 * words at sBranchChances (0x08756D58), Career_GetCircuitLevel); the middle lane (2) is
 * then taken. Past the segment's last point it stops (step 0, its timer set to its
 * period) and answers 2. The point aimed at is then the projection moved on by the
 * speed (the car's speed / 256 + 16, from 1600 to 3200) along the line; if that leaves
 * the circle on the line's two ends it is carried round onto the next line, or put on
 * the point after next; the change of angle from this line to the next, times 20/16,
 * goes to turn; the point is moved sideways by the lane's offset from the middle (128 a
 * lane, 256 while the race counter gFramesSinceRaceStart (0x030058B0) is below 100);
 * the angle to it, turned a quarter and kept in 14 bits, goes to steerAngle.
 * Car_DriveToAim then runs once at gFrameRate (0x03005814) frames a second, or twice at
 * twice that (half a step each) when gWorldIsRace (0x0300616C) is clear. Before all this,
 * unless it has finished, a count at the car's stuckFrames above 150 (and either above 250, or
 * the player not on this point or the next and the car's flag 4 clear) is reset and
 * Entity_PutOnPath restarts the car from the next point. Answers 1.
 * */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "career.h"
#include "cars.h"
#include "race.h"
#include "track.h"
#include "game_state.h"
#include "iwram_routines.h"

#define REACH       10000
#define BOUNCE      0x80

/* rom:0x130434 -- the side of the entity's sector it meets at (x, z), counted
 * from 1; 0 for none. */
s32 Sector_FindSideMet(struct World *world, struct Entity *entity, s32 x, s32 z, s32 bottom,
                       s32 top,
                  struct Point2 *out, struct Point2 *velocity)
{
    struct TrackNode *node = &world->nodes[entity->sector];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *before = point + count - 1;
    s32 i = 0;
    s32 hit = 0;

    for (; count != 0; before = point, point++, count--, i++)
    {
        u16 wall;

        if (before->edge != NO_EDGE)
            wall = world->edges[before->edge].flags & WALL;
        else
            wall = before->flags & WALL;
        if (wall)
        {
            if (velocity == NULL)
            {
                if (Wall_PushOut(before, point, x, z, out, REACH))
                    return i + 1;
            }
            else
            {
                s32 along = (s32)((s64)velocity->x * before->normal[0] >> 12)
                          + (s32)((s64)velocity->z * before->normal[1] >> 12);

                if (along < 0 && Wall_PushOut(before, point, x, z, out, REACH))
                {
                    struct Point2 normal;

                    normal.x = before->normal[0];
                    normal.z = before->normal[1];
                    Math_PullBack(&normal, velocity, BOUNCE, along);
                    hit = i + 1;
                }
            }
        }
    }
    return hit;
}

/* rom:0x130578 -- an entity stepped along its path: 1, or 2 at its segment's
 * end.
 * matching: the path's base is loaded into the point before its index is
 * added ("point = world->path; point += ..."), and the first point's
 * address is taken inside the test that needs it, as the cartridge loads
 * them; written as world->path[i] the index comes first. The next point's
 * angle is read before the point's own. */
s32 Entity_StepAlongPath(struct World *world, struct Entity *entity)
{
    struct PathSegment *segment = &world->segments[entity->segment];
    s32 step = entity->step;
    s32 now = entity->timer + 1;

    entity->timer = now;
    if ((s16)entity->timer >= entity->period)
    {
        u32 count = segment->points;
        struct PathPoint *point = world->path;
        struct PathPoint *next;
        s32 inverse;

        point += segment->firstPoint + step;
        entity->timer = now - entity->period;
        step++;
        if (step == count - 1)
        {
            next = world->path;
            next += segment->firstPoint;
        }
        else
            next = point + 1;
        if (step >= count)
        {
            entity->step = 0;
            entity->velocityZ = 0;
            entity->velocityX = 0;
            entity->timer = entity->period;
            return 2;
        }
        inverse = sReciprocals[entity->period] >> 8;
        entity->velocityX = (next->x - (entity->x >> 8)) * inverse >> 8;
        entity->velocityZ = (next->z - (entity->z >> 8)) * inverse >> 8;
        if (segment->flags & SEGMENT_TURNS)
        {
            s32 target = next->direction;
            s32 turn = point->direction - target;

            if (turn < 0)
                turn += FULL_TURN;
            if (turn > HALF_TURN)
                turn = FULL_TURN - turn;
            else
                turn = -turn;
            entity->heading = ((point->direction - QUARTER_TURN) & ANGLE_MASK) << 8;
            entity->turning = turn * inverse >> 8;
        }
        entity->step = step;
    }
    return 1;
}

/* The chances, out of 256, that a car stays on the main path at a branch, by
 * circuit level (Career_GetCircuitLevel). */
struct BranchChances
{
    s32 byLevel[3];
};

/* The line a car follows: from its point of the path to the next, and the
 * place on it nearest the car. */
struct PathLine
{
    struct Point2 from;
    struct Point2 to;
    struct Point2 nearest;
};

extern const struct BranchChances sBranchChances;

s32 Iwram_Call2(s32 index, s32 a, s32 b);
void Car_DriveToAim(struct World *world, struct Entity *entity, s32 coast, s32 unused, s32 frames);

#define NO_BRANCH       0xFFFF
#define AT_END          2
#define MIN_AIM         1600
#define MAX_AIM         3200
#define WIDE_FRAMES     100

/* Whether (x, z) lies within the circle whose diameter runs from (ax, az)
 * to (bx, bz).
 * matching: the two x come before the two z, as the cartridge loads them
 * (both points' x, then both z). */
static inline bool32 Path_IsBetween(s32 ax, s32 bx, s32 az, s32 bz, s32 x, s32 z)
{
    s32 midX = (ax + bx) >> 1;
    s32 midZ = (az + bz) >> 1;
    s32 dx = x - midX;
    s32 dz = z - midZ;
    s32 rx = ax - midX;
    s32 rz = az - midZ;
    bool32 inside = FALSE;

    if (rx * rx + rz * rz > dx * dx + dz * dz)
        inside = TRUE;
    return inside;
}

/* A lane's offset from the middle: 128 a lane, 256 while the race has run
 * fewer than frames frames.
 * matching: the cartridge compares the counter with 100 and skips on >=
 * (cmp #100, bge); written with a literal 100 in the test, the compiler
 * folds it into <= 99 (cmp #99, bgt) before any RTL, so the count arrives
 * as an argument. */
static inline s32 Lane_Offset(s32 lane, s32 frames)
{
    s32 offset = (lane - LANE_MIDDLE) << 7;

    if (gFramesSinceRaceStart < frames)
        offset = (lane - LANE_MIDDLE) << 8;
    return offset;
}

/* rom:0x1306A0 -- a driven car led along the path; answers 2 at its
 * segment's end, else 1.
 * matching: `unused` is the cartridge's 12 bytes at sp+4, below the line,
 * that no instruction reads or writes; `speed` is declared after `angle`,
 * whose stack slot comes before its own (sp+84, sp+88); the steering angle
 * is negated before it is turned a quarter (negs, adds): written as
 * QUARTER_TURN minus the angle it becomes a subs and the store's address
 * is formed first. */
s32 Car_FollowPath(struct World *world, struct Entity *entity, s32 limit)
{
    s32 unused[3]; /* matching: see above */
    struct PathLine line;
    struct PathSegment *segment = &world->segments[entity->segment];
    u32 step = entity->step;
    struct CarState *car = entity->car;
    struct PathPoint *point = world->path + segment->firstPoint + step;
    struct PathPoint *next = point + 1;
    struct PathPoint *after;
    u32 count;
    s32 dx, dz;
    s32 distance;
    s32 angle;
    s32 speed;
    s32 aheadX, aheadZ;
    s32 offset;

    if (entity->state != ENTITY_FINISHED)
    {
        if (!Race_IsMenuWorld() && car->stuckFrames > 150
            && (car->stuckFrames > 250
                || (!(entity->flags & FLAG_DRAWN) && gPlayerEntity->step != step
                    && gPlayerEntity->step != step + 1)))
        {
            car->stuckFrames = 0;
            Entity_PutOnPath(world, entity, next);
        }
    }
    if (entity->state == ENTITY_FINISHED)
    {
        step = segment->points - 1;
        point = world->path + segment->firstPoint + step;
        next = point + 1;
    }
    entity->timer++;
    count = segment->points;
    speed = (car->speed >> 8) + 16;
    if (speed > MAX_AIM)
        speed = MAX_AIM;
    if (speed < MIN_AIM)
        speed = MIN_AIM;
    line.from.x = point->x;
    line.from.z = point->z;
    line.to.x = next->x;
    line.to.z = next->z;
    Segment_NearestPoint(&line.from, &line.to, entity->x >> 8, entity->z >> 8, &line.nearest);
    dx = next->x - line.nearest.x;
    dz = next->z - line.nearest.z;
    distance = dx * dx + dz * dz;
    /* the word of a player's launch frames: here, the way to the next point */
    car->launch = Math_SquareRoot(distance);
    if (distance < limit)
    {
        step++;
        if (next->branchStep != NO_BRANCH && entity->number != gPlayerIndex)
        {
            if (next->branchSegment == 0)
            {
                entity->step = next->branchStep;
                entity->segment = next->branchSegment;
                car->lane = LANE_MIDDLE;
                step = next->branchStep;
                segment = &world->segments[entity->segment];
                count = segment->points;
                point = world->path + segment->firstPoint + step;
            }
            else if (car->place != 0)
            {
                struct BranchChances chances = sBranchChances;
                s32 roll = Random_Next() & 0xFF;

                if (roll > chances.byLevel[Career_GetCircuitLevel()])
                {
                    entity->step = next->branchStep;
                    entity->segment = next->branchSegment;
                    car->lane = LANE_MIDDLE;
                    step = next->branchStep;
                    segment = &world->segments[entity->segment];
                    count = segment->points;
                    point = world->path + segment->firstPoint + step;
                }
            }
        }
        if (step >= count)
        {
            entity->step = 0;
            entity->timer = entity->period;
            return AT_END;
        }
        entity->step = step;
        point++;
        next = point + 1;
        line.from.x = point->x;
        line.from.z = point->z;
        line.to.x = next->x;
        line.to.z = next->z;
        Segment_NearestPoint(&line.from, &line.to, entity->x >> 8, entity->z >> 8, &line.nearest);
    }
    dx = line.to.x - line.from.x;
    dz = line.to.z - line.from.z;
    angle = Iwram_Call2(ANGLE_ROUTINE, dz, dx);
    aheadX = line.nearest.x + (Math_Cos(angle) * speed >> 14);
    aheadZ = line.nearest.z + (Math_Sin(angle) * speed >> 14);
    after = next + 1;
    if (step == segment->points - 2)
        after = world->path + segment->firstPoint + 1;
    if (!Path_IsBetween(line.from.x, line.to.x, line.from.z, line.to.z, aheadX, aheadZ))
    {
        /* carried round onto the next line by the length it overshoots */
        s32 overX = aheadX - line.to.x;
        s32 overZ = aheadZ - line.to.z;
        s32 over = Math_SquareRoot(overX * overX + overZ * overZ);
        s32 turn;

        dx = after->x - line.to.x;
        dz = after->z - line.to.z;
        turn = Iwram_Call2(ANGLE_ROUTINE, dz, dx);
        aheadX = line.to.x + (Math_Cos(turn) * over >> 14);
        aheadZ = (Math_Sin(turn) * over >> 14) + line.to.z;
        if (!Path_IsBetween(line.to.x, after->x, line.to.z, after->z, aheadX, aheadZ))
        {
            aheadX = after->x;
            aheadZ = after->z;
        }
    }
    {
        s32 nextX = after->x - line.to.x;
        s32 nextZ = after->z - line.to.z;

        car->turn = Angle_ShortestTurn(angle, Iwram_Call2(ANGLE_ROUTINE, nextZ, nextX)) * 20 >> 4;
    }
    offset = Lane_Offset(car->lane, WIDE_FRAMES);
    if (offset != 0)
    {
        angle = Iwram_Call2(ANGLE_ROUTINE, -dx, dz);
        aheadX += Math_Cos(angle) * offset >> 14;
        aheadZ += Math_Sin(angle) * offset >> 14;
    }
    dx = aheadX - (entity->x >> 8);
    dz = aheadZ - (entity->z >> 8);
    angle = (-Iwram_Call2(ANGLE_ROUTINE, dz, dx) + QUARTER_TURN) & ANGLE_MASK;
    car->steerAngle = angle;
    if (gWorldIsRace)
        Car_DriveToAim(world, entity, 0, 1, gFrameRate);
    else
    {
        Car_DriveToAim(world, entity, 0, 1, gFrameRate * 2);
        Car_DriveToAim(world, entity, 0, 1, gFrameRate * 2);
    }
    return 1;
}
