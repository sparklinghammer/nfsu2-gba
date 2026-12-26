/* rom:0x77B878..0x77BC04 -- the races' time limits and the records to beat:
 * the limits the HUD counts down from (hud_items.c, drift_score.c), the
 * scores that never change (career_results.c, results_table.c) and the
 * records a new profile starts from (profile_flags.c, scene_setup.c). */
#include "global.h"
#include "race.h"
#include "save.h"

/* Times in hundredths of a second. */
#define SECONDS(s)      ((s) * 100)
#define MINUTES(m, s)   SECONDS((m) * 60 + (s))

/* A drift's limit is kept apart: Race_SetTimeLimit multiplies it by 60 and
 * the HUD reads the product in hundredths, so 150 is 1:30 a lap. */
#define DRIFT_LIMIT     150

/* A time trial outside the career: one lap's, by the track's place in its
 * menu (sTrackMenus, event_lists.c). */
const s32 sLapTimeLimits[12] =
{
    SECONDS(85), SECONDS(76), SECONDS(77), SECONDS(90),
    SECONDS(99), SECONDS(94), SECONDS(60), SECONDS(101),
    SECONDS(88), SECONDS(77), SECONDS(72), SECONDS(62),
};

/* A drift outside the career: one lap's, by pair of track records from 9 on. */
const s32 sTrackTimeLimits[12] =
{
    DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT,
    DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT,
    DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT,
};

/* The career's events, in the order of the modes (sModeEvents). Only the
 * time trials and the drifts read theirs; a time trial's is the whole race's. */
const s32 sTimeLimits[EVENT_COUNT] =
{
    /* CAREER_DRAG */
    MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0),
    MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0),
    MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0), MINUTES(1, 0),
    /* CAREER_DRIFT */
    DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT,
    DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT,
    DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT, DRIFT_LIMIT,
    /* CAREER_LEVEL_1 */
    MINUTES(5, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(3, 0),
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0),
    MINUTES(2, 0), MINUTES(3, 45), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0),
    /* CAREER_LEVEL_2 */
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0),
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 45), MINUTES(3, 30), MINUTES(2, 0),
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(3, 15), MINUTES(3, 45), MINUTES(2, 0),
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0),
    /* CAREER_LEVEL_3 */
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0),
    MINUTES(2, 0), MINUTES(2, 0), MINUTES(3, 30), MINUTES(2, 0), MINUTES(2, 0),
    MINUTES(3, 30), MINUTES(2, 30), MINUTES(2, 0), MINUTES(2, 0), MINUTES(2, 0),
};

/* The drift events' scores to beat, by the event's place in the mode. */
const s32 sFixedRecords[15] =
{
    5000, 7500, 7500, 10000, 10000,
    10000, 12000, 15000, 20000, 25000,
    20000, 30000, 35000, 25000, 35000,
};

#define SHORT_RECORD    (MINUTES(4, 0) - SECONDS(1))
#define LONG_RECORD     (MINUTES(8, 0) - SECONDS(1))

/* A new profile's best times by track, in the order of sCircuitRecordSlots:
 * the four drag tracks, then the twelve circuits. */
const s32 sNewRecordsNext[16] =
{
    SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
};

/* Its best drift scores, one a circuit. */
const s32 sNewRecordsFirst[12] =
{
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
};

/* And its records by event: a score in a drift, a time in the others. */
const s32 sNewRecordsByEvent[EVENT_COUNT] =
{
    /* CAREER_DRAG */
    SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD,
    SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD,
    SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD, SHORT_RECORD,
    /* CAREER_DRIFT */
    0, 0, 0, 0, 0,
    0, 0, 0, 0, 0,
    0, 0, 0, 0, 0,
    /* CAREER_LEVEL_1 */
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    /* CAREER_LEVEL_2 */
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    /* CAREER_LEVEL_3 */
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
    LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD, LONG_RECORD,
};
