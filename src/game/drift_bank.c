/* rom:0x119228..0x119284 -- a points race's points banked, its counters
 * reset, and a routine answering 1 hidden in padding the listing took for
 * data (0x08119280). It follows the frame that counts the points
 * (Drift_ScoreFrame, 0x08118F04, at the end of drift_score.c since the
 * four-hundred-and-fifty-third batch); it keeps its own file, whose
 * path other records give. Readings by the code. */
#include "global.h"
#include "world.h"
#include "race.h"

/* rom:0x119228 -- the points banked: the score grows by them times the
 * multiplier, up to 999,999. */
void Drift_BankPoints(struct World *world)
{
    s32 gained = gUnbankedPoints * gDriftMultiplier;

    /* matching: the two arms are the same; the cartridge keeps the
     * constant of their test, which the compiler loads and drops once it
     * has merged them */
    if (gained > BIG_SLIDE)
    {
        gRaceScore += gained;
        gUnbankedPoints = 0;
        if (gRaceScore > SCORE_MAX)
            gRaceScore = SCORE_MAX;
    }
    else
    {
        gRaceScore += gained;
        gUnbankedPoints = 0;
        if (gRaceScore > SCORE_MAX)
            gRaceScore = SCORE_MAX;
    }
}

/* rom:0x119268 -- the multiplier back to 1, the points dropped. */
void Drift_DropPoints(struct World *world, struct Entity *entity)
{
    gDriftMultiplier = 1;
    gUnbankedPoints = 0;
}

/* rom:0x119280 (hidden in padding) */
s32 Drift_UnusedOne(void)
{
    return 1;
}
