/* rom:0x132ABC..0x132C90 -- a car's race time, forecast from its progress.
 *
 * Both routines take the length of the race's lap from the last point of the path's
 * first segment (its points, the distance from the start line) and forecast a car's
 * time from what it has run: the time so far plus the time still to run at the same
 * pace (in 64 bits), held under 0x57E3F frames, into its state's result.
 * RaceTime_ForecastWhole counts the whole race (gRaceLaps (0x030058A4) laps, less
 * its lapsLeft left, plus its lapDistance in the lap) and keeps the forecast's lap time (the
 * race's over its laps) in bestLap when it is better, or when there is none yet.
 * RaceTime_ForecastFromLap counts the lap from its start (lapStart), keeps the
 * forecast in bestLap when there is none yet, and counts it once for each lap left.
 * RaceTime_ForecastWhole is called for a car still racing when the results are
 * filled (src/game/race_results.c) and RaceTime_ForecastFromLap when the leader of
 * a race of laps finishes (car_checkpoint.c's FinishLine_Run). Readings by the
 * code. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "race.h"

#define LONGEST     0x57E3F         /* 359,999 frames, just under 100 minutes */

/* rom:0x132ABC -- a car's race time forecast over the whole race. */
s32 RaceTime_ForecastWhole(struct World *world, struct Entity *entity, s32 time)
{
    struct PathSegment *segment = world->segments;
    s32 count = segment->points;
    struct PathPoint *last = &world->path[segment->firstPoint] + count - 1;
    struct CarState *car = entity->car;
    s64 lap = last->distance;
    s64 whole = lap * gRaceLaps;
    s64 run = lap * (gRaceLaps - car->lapsLeft) + car->lapDistance;
    s64 left = whole - run;
    s64 estimate;
    u32 best;

    if (left <= 0)
        left = 1;
    if (run <= 0)
        run = 1;
    estimate = left * time / run + time;
    if ((u64)(estimate - 1) > LONGEST - 1)
        estimate = LONGEST;
    car->result = estimate;
    best = (s32)estimate / gRaceLaps;
    if (best < car->bestLap || car->bestLap == 0)
        car->bestLap = best;
    return estimate;
}

/* rom:0x132BE4 -- a car's race time forecast from its lap. */
s32 RaceTime_ForecastFromLap(struct World *world, struct Entity *entity, s32 time)
{
    struct PathSegment *segment = world->segments;
    s32 count = segment->points;
    struct PathPoint *last = &world->path[segment->firstPoint] + count - 1;
    struct CarState *car = entity->car;
    s32 done = car->lapDistance;
    s32 total = last->distance;
    s64 left;
    s32 estimate;

    if (car->lapStart != 0)
        time -= car->lapStart;
    left = total - done;
    if (left <= 0)
        left = 1;
    if (done <= 0)
        done = 1;
    estimate = time + left * time / done;
    if (car->bestLap == 0)
        car->bestLap = estimate;
    if (car->lapsLeft > 1)
        estimate *= car->lapsLeft;
    if ((u32)(estimate - 1) > LONGEST - 1)
        estimate = LONGEST;
    car->result = estimate;
    return estimate;
}
