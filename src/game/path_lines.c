/* rom:0x1323D8..0x132ABC -- the path's lines (gGates, 0x030060C0, 24 bytes
 * each: two ends, then a normal at points): the first line that an entity is
 * past, for its place in the lap (car_entity.c and player_car.c keep the
 * answer in the entity's line), and whether a move crosses one line
 * (Car_UpdateLapProgress, the cars' steps along the path, asks it for each
 * line).
 *
 * Path_FindLinePassed tests the lines in turn against the entity's place in
 * whole units: the answer is the first line whose side differs from the
 * first line's, or 0 when there is none, when the world has no path segments
 * or no lines. The four values of a line are kept in the function's own
 * variables for both tests (the cartridge gives them the same registers in
 * the first test and in the loop), and the loop reads line[i]: agbcc's loop
 * pass then walks a pointer of its own, set to the second line before the
 * loop and stepped at the end of each pass (docs/NFSU2_DECOMPILATION.md, the
 * two-hundred-and-ninetieth batch).
 *
 * Path_IsLineCrossed was an attempt from the hundred-and-sixty-fourth batch
 * to the four-hundred-and-sixteenth (the log's sections of those batches and
 * of the three-hundred-and-seventy-sixth, three-hundred-and-ninety-ninth and
 * four-hundred-and-seventh say what each spelling gave).
 *
 * Car_UpdateLapProgress brings a car's lines, laps, stage and distance in
 * the lap up to date from its move, for every car each frame (the race's
 * frame, race_frame.c). Two sets of lines: the main set, as many as the
 * world's first segment has points, and a second set after it
 * (gGroupRecordCount lines); both two shorter outside gate eight. For
 * each set, five lines are tested from two ahead of the car's line back
 * (Path_IsLineCrossed, from the car's last place, its state's x and
 * z, to its place); a crossed line becomes the entity's line (line,
 * or altLine for the second set) and its other line the other set's;
 * whether it lay ahead sets forward. Crossing line 0 of the main set from
 * the last line counts the car's laps (lapsForPlace) down, from line 1 up.
 * Leaving the first three lines sets the car's stage (two bits at lineFlags)
 * to 1, reaching the last four from stage 1 to 2. The car's distance in
 * the lap (lapDistance) is read between the points of the entity's line and
 * the next (or the previous going back; line 0 backwards uses the extra
 * line after the set outside gate eight), the main set's value, raised
 * by the second set's when larger. It was an attempt from the
 * hundred-and-seventy-second batch to the four-hundred-and-twenty-fourth.
 */
#include "global.h"
#include "world.h"
#include "race_data.h"
#include "car_state.h"
#include "cars.h"
#include "race.h"
#include "track.h"

/* Whether (x, z) is on the back side of the line through (lineX, lineZ)
 * with that normal, or on it. */
static inline bool32 Line_IsBehind(s32 x, s32 z, s32 lineX, s32 lineZ, s32 normalX, s32 normalZ)
{
    return (x - lineX) * normalX + (z - lineZ) * normalZ <= 0;
}

/* rom:0x1323D8 -- the first gate line the entity is on the other side of,
 * compared with the first gate; 0 when it is behind none or the track has no
 * gates. */
s32 Path_FindLinePassed(struct World *world, struct Entity *entity)
{
    s32 count;
    struct PathLine *line;
    s32 x;
    s32 z;
    s32 normalX;
    s32 normalZ;
    s32 lineX;
    s32 lineZ;
    bool32 behind;
    s32 i;

    if (world->segments == NULL)
        return 0;
    count = world->segments->points;
    line = gGates;
    if (line != NULL)
    {
        x = entity->x >> 8;
        z = entity->z >> 8;
        normalX = line[0].normalX;
        normalZ = line[0].normalZ;
        lineX = line[0].x;
        lineZ = line[0].z;
        behind = Line_IsBehind(x, z, lineX, lineZ, normalX, normalZ);
        for (i = 1; i < count; i++)
        {
            normalX = line[i].normalX;
            normalZ = line[i].normalZ;
            lineX = line[i].x;
            lineZ = line[i].z;
            if (behind != Line_IsBehind(x, z, lineX, lineZ, normalX, normalZ))
                return i;
        }
    }
    return 0;
}

/* A normal's x that marks a line not to be crossed (never, for an s16). */
#define NO_NORMAL       0x7FFFFFFF

/* rom:0x132474 -- whether the move from (x0, z0) to (x1, z1) crosses the
 * path's line index.
 *
 * Along the line's direction (normalZ, -normalX), a move whose start is
 * beyond the same end of the line as its end does not cross; nor one whose
 * two ends are on the same side of the line. Otherwise the start's distance
 * ahead of the line, divided by the move across it (shifted down by 8),
 * must lie in 0..255.
 *
 * What the cartridge's code asked for (docs/NFSU2_DECOMPILATION.md, the
 * three-hundred-and-seventy-sixth and four-hundred-and-sixteenth batches):
 * the start's differences are written out in each test (gcse shares them);
 * the line's address is the table's base, read first, plus the offset; the
 * move across the line negates the normal's x again instead of reading
 * alongZ; and the other end is read through a pointer to it, which keeps
 * x0, z1 and the line's z in the cartridge's high registers. */
bool32 Path_IsLineCrossed(s32 x0, s32 z0, s32 x1, s32 z1, s32 index)
{
    /* matching: the table's base as an integer, added after the offset
       (adds r1, r0, r2) */
    u32 lines = (u32)gGates;
    struct PathLine *line = (struct PathLine *)(index * sizeof(struct PathLine) + lines);
    s32 normalX = line->normalX;
    s32 normalZ = line->normalZ;
    s32 lineX = line->x;
    s32 lineZ = line->z;
    s32 alongZ;
    const struct Point2 *end;
    s32 endX, endZ;
    s32 ahead, move;
    bool32 start0, end0, start1, end1;
    bool32 behind0, behind1;
    s32 dx1, dz1;

    if (normalX == NO_NORMAL)
        return FALSE;
    alongZ = -normalX;
    /* matching: through a pointer, whose address is one insn more in the
       line's z's life until combine folds it into the loads: global.c then
       ranks x0 and z1 above the line's z, which takes sl as on the
       cartridge (read directly, it takes r8) */
    end = &line->end;
    endX = end->x;
    endZ = end->z;

    /* Is each end of the move before the line's first end, then before
       its other end, along the line? */
    start0 = FALSE;
    if (normalZ * (x0 - lineX) + alongZ * (z0 - lineZ) <= 0)
        start0 = TRUE;
    end0 = FALSE;
    if ((x0 - endX) * normalZ + (z0 - endZ) * alongZ <= 0)
        end0 = TRUE;
    dx1 = x1 - lineX;
    dz1 = z1 - lineZ;
    if (end0 == start0)
    {
        start1 = FALSE;
        if (normalZ * dx1 + dz1 * alongZ <= 0)
            start1 = TRUE;
        end1 = FALSE;
        if ((x1 - endX) * normalZ + (z1 - endZ) * alongZ <= 0)
            end1 = TRUE;
        if (end1 == start1)
            return FALSE;
    }

    /* Are its two ends on different sides of the line? */
    ahead = normalX * (x0 - lineX) + normalZ * (z0 - lineZ);
    behind0 = FALSE;
    if (ahead <= 0)
        behind0 = TRUE;
    behind1 = FALSE;
    if (normalX * dx1 + dz1 * normalZ <= 0)
        behind1 = TRUE;
    if (behind0 == behind1)
        return FALSE;

    /* matching: the normal's x negated again, not alongZ (gcse then holds
       the negation in a pseudo of its own, in r4) */
    move = (-normalX * (x1 - x0) + -normalZ * (z1 - z0)) >> 8;
    if (move == 0)
        return FALSE;
    if ((u32)(ahead / move) > 255)
        return FALSE;
    return TRUE;
}

#define NO_LINK         0xFFFF
#define LOOKED_AT       5           /* lines tested, from two ahead back */

/* An index brought into 0..count-1. */
static inline s32 Wrap(s32 value, s32 count)
{
    if (value >= 0)
        return value % count;
    while (value < 0)
        value += count;
    return value;
}

/* The distance along the path at the place, between two points. Its squares and product keep
 * 32 bits: from points far apart it overflows (-59160 at a drag's start on Main Street). */
static inline s32 DistanceAlong(const struct PathPoint *from, const struct PathPoint *to,
                                const struct Entity *entity)
{
    s32 fromX = from->x;
    s32 fromZ = from->z;
    s32 toX = to->x;
    s32 toZ = to->z;
    s32 x = entity->x >> 8;
    s32 z = entity->z >> 8;
    s32 length = ((fromX - toX) * (fromX - toX) >> 8) + ((fromZ - toZ) * (fromZ - toZ) >> 8);
    s32 start;
    s32 span;
    s32 left = ((toX - x) * (toX - x) >> 8) + ((toZ - z) * (toZ - z) >> 8);

    if (length == 0)
        length = 1;
    if (left < 0)
        left = 0;
    else if (left > length)
        left = length;
    span = to->distance;
    start = from->distance;
    return start + (span - start) * ((length - left) >> 8) / (length >> 8);
}

/* rom:0x1325B8 -- a car's lines, laps, stage and distance in the lap brought
 * up to date from its move. */
void Car_UpdateLapProgress(struct World *world, struct Entity *entity)
{
    s32 unused[10];             /* matching: 40 bytes of the frame nothing reads or writes */
    struct CarState *car = entity->car;
    s32 first = world->segments->points;
    s32 count = first;
    s32 altCount = (s16)gGroupRecordCount;
    bool32 linked = FALSE;
    s32 prevX;
    s32 prevZ;
    s32 x;
    s32 z;
    s32 old;
    s32 line;
    s32 i;
    const struct PathPoint *from;
    const struct PathPoint *to;

    if (!Race_IsDrag())
    {
        count -= 2;
        altCount -= 2;
    }
    if (car == NULL || entity->status == 0)
        return;

    line = entity->line;
    old = line;
    prevX = car->x >> 8;
    prevZ = car->z >> 8;
    x = entity->x >> 8;
    z = entity->z >> 8;
    line = Wrap(old + 2, count);
    for (i = 0; i < LOOKED_AT; i++)
    {
        if (Path_IsLineCrossed(prevX, prevZ, x, z, line))
        {
            entity->line = line;
            if (gGates[line].link != NO_LINK)
            {
                entity->altLine = gGates[line].link - first;
                linked = TRUE;
            }
            if (line > old || (line == 0 && old == count - 1))
                entity->forward = TRUE;
            else
                entity->forward = FALSE;
            if (entity->line == 0)
            {
                if (old == count - 1)
                    car->lapsForPlace--;
                else if (old == 1)
                    car->lapsForPlace++;
            }
        }
        line = Wrap(line - 1, count);
    }
    if (old <= 2 && entity->line > 2)
    {
        if (entity->line < count - 4)
            LAP_FLAGS(car)->stage = 1;
        else if (LAP_FLAGS(car)->stage == 1)
            LAP_FLAGS(car)->stage = 2;
    }
    else if (old < count - 4 && entity->line >= count - 4 && LAP_FLAGS(car)->stage == 1)
        LAP_FLAGS(car)->stage = 2;

    line = entity->line;
    if (entity->forward)
    {
        from = &world->path[gGates[line].point];
        to = &world->path[gGates[line + 1].point];
    }
    else
    {
        if (line == 0 && !Race_IsDrag())
            from = &world->path[gGates[count].point];
        else
            from = &world->path[gGates[line].point];
        to = &world->path[gGates[Wrap(line - 1, count)].point];
    }
    car->lapDistance = DistanceAlong(from, to, entity);

    line = entity->altLine;
    old = line;
    line = Wrap(old + 2, altCount);
    for (i = 0; i < LOOKED_AT; i++)
    {
        if (Path_IsLineCrossed(prevX, prevZ, x, z, line + first))
        {
            entity->altLine = line;
            if (gGates[line + first].link != NO_LINK)
                entity->line = gGates[line + first].link;
            if (!linked)
            {
                if (line > old || (line == 0 && old == altCount - 1))
                    entity->forward = TRUE;
                else
                    entity->forward = FALSE;
            }
        }
        line = Wrap(line - 1, altCount);
    }
    if (old <= 2 && entity->altLine > 2)
    {
        if (entity->altLine < altCount - 4)
            LAP_FLAGS(car)->stage = 1;
        else if (LAP_FLAGS(car)->stage == 1)
            LAP_FLAGS(car)->stage = 2;
    }
    else if (old < altCount - 4 && entity->altLine >= altCount - 4 && LAP_FLAGS(car)->stage == 1)
        LAP_FLAGS(car)->stage = 2;

    line = entity->altLine;
    if (entity->forward)
    {
        from = &world->path[gGates[line + first].point];
        to = &world->path[gGates[line + first + 1].point];
    }
    else
    {
        if (line == 0 && !Race_IsDrag())
            from = &world->path[gGates[first + altCount].point];
        else
            from = &world->path[gGates[line + first].point];
        to = &world->path[gGates[Wrap(line - 1, altCount) + first].point];
    }
    /* matching: this distance is the helper's computation written out a
       second time. The cartridge's two copies differ in the sum's
       register: the first in start's (adds r4, r4, r0 at 0x08132892),
       the second in r2 tied to nothing (adds r2, r4, r0 at 0x08132A9E),
       which one inline body cannot give both of; the second's sum
       written into length, a variable set twice, is the one global.c
       places there. */
    {
        s32 fromX = from->x;
        s32 fromZ = from->z;
        s32 toX = to->x;
        s32 toZ = to->z;
        s32 x = entity->x >> 8;
        s32 z = entity->z >> 8;
        s32 length = ((fromX - toX) * (fromX - toX) >> 8) + ((fromZ - toZ) * (fromZ - toZ) >> 8);
        s32 start;
        s32 span;
        s32 left = ((toX - x) * (toX - x) >> 8) + ((toZ - z) * (toZ - z) >> 8);

        if (length == 0)
            length = 1;
        if (left < 0)
            left = 0;
        else if (left > length)
            left = length;
        span = to->distance;
        start = from->distance;
        length = start + (span - start) * ((length - left) >> 8) / (length >> 8);
        /* the larger of the two sets' distances */
        if (length > car->lapDistance)
            car->lapDistance = length;
    }
}
