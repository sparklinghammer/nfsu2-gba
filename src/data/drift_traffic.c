/* rom:0x78C12C..0x78C384 -- the drift's points (drift_score.c), the traffic's
 * levels, vehicles and lanes (traffic.c, traffic_tests.c), and Engine
 * Tuning's scores to reach (engine_tuning.c). */
#include "global.h"
#include "race.h"
#include "model_numbers.h"
#include "screens.h"

/* ---- the drift, by kind; Drift_ScoreFrame only takes the last one */

/* The speed a slide needs. */
const s32 sDriftSlideSpeeds[4] =
{
    120 * SPEED_UNIT, 100 * SPEED_UNIT, 80 * SPEED_UNIT, 55 * SPEED_UNIT,
};

/* The points each multiplier needs, from x0. */
const s16 sDriftMultiplierPoints[4][6] =
{
    { 0, 0, 350, 700, 1400, 2800 },
    { 0, 0, 300, 600, 1200, 2400 },
    { 0, 0, 250, 500, 1000, 2000 },
    { 0, 0, 200, 400, 800, 1600 },
};

/* The speed the points are measured against. Five more words follow the four
 * kinds' that no kind reaches. */
const s32 sDriftReferenceSpeeds[9] =
{
    50 * SPEED_UNIT, 55 * SPEED_UNIT, 46 * SPEED_UNIT, 43 * SPEED_UNIT,
    131074, 131074, 131074, 131074, 0,
};

/* ---- the traffic */

/* By traffic level, NONE first: its fields are in race.h. */
const struct TrafficLevel sTrafficLevels[4] =
{
    { 0, 0, 0, 0, 0, 0, 0, 0 },
    { 4, 1300, 80, 40, 200000, 1, 80, 120000 },
    { 6, 1300, 50, 60, 200000, 1, 200, 120000 },
    { 8, 1300, 30, 40, 200000, 1, 400, 120000 },
};

/* The seven vehicles: a picture, then a mesh. */
const u16 sTrafficVehicleModels[7][2] =
{
    { 744, MODEL_AMBULANCE },
    { 745, MODEL_BUS },
    { 746, MODEL_SALOON },
    { 747, MODEL_FIRE_ENGINE },
    { 748, MODEL_HATCHBACK },
    { 749, MODEL_DELIVERY_VAN },
    { 750, MODEL_PICKUP },
};

/* How far from the path each of its lanes is. */
const s32 sTrafficLaneOffsets[3] =
{
    16, 0, 16,
};

/* Eight tests a row (BitTests_Match): a mask and the value it must leave of
 * a first number, then of a second. Rows 3 and 4 are the drag races'. */
const u16 sBitTests[5][8][4] =
{
    {                                   /* row 0 */
        { 0x1, 0x1, 0x0, 0x0 }, { 0x2, 0x2, 0x0, 0x0 },
        { 0x20, 0x20, 0x0, 0x0 }, { 0x10, 0x10, 0x0, 0x0 },
        { 0x0, 0x0, 0x0, 0x0 }, { 0x0, 0x0, 0x0, 0x0 },
        { 0x100, 0x100, 0x0, 0x0 }, { 0x201, 0x201, 0x0, 0x0 },
    },
    {                                   /* row 1 */
        { 0x1, 0x1, 0x0, 0x0 }, { 0x2, 0x2, 0x0, 0x0 },
        { 0x20, 0x20, 0x0, 0x0 }, { 0x10, 0x10, 0x0, 0x0 },
        { 0x0, 0x0, 0x200, 0x200 }, { 0x0, 0x0, 0x100, 0x100 },
        { 0x82, 0x82, 0x0, 0x0 }, { 0x41, 0x41, 0x0, 0x0 },
    },
    {                                   /* row 2 */
        { 0x1, 0x1, 0x0, 0x0 }, { 0x2, 0x2, 0x0, 0x0 },
        { 0x20, 0x20, 0x0, 0x0 }, { 0x10, 0x10, 0x0, 0x0 },
        { 0x1, 0x0, 0x200, 0x200 }, { 0x1, 0x0, 0x100, 0x100 },
        { 0x101, 0x101, 0x0, 0x0 }, { 0x201, 0x201, 0x0, 0x0 },
    },
    {                                   /* row 3 */
        { 0x1, 0x1, 0x0, 0x0 }, { 0x2, 0x2, 0x0, 0x0 },
        { 0x20, 0x20, 0x0, 0x0 }, { 0x10, 0x10, 0x0, 0x0 },
        { 0x0, 0x0, 0x200, 0x200 }, { 0x0, 0x0, 0x100, 0x100 },
        { 0x82, 0x82, 0x0, 0x0 }, { 0x41, 0x41, 0x0, 0x0 },
    },
    {                                   /* row 4 */
        { 0x1, 0x1, 0x0, 0x0 }, { 0x2, 0x2, 0x0, 0x0 },
        { 0x20, 0x20, 0x0, 0x0 }, { 0x10, 0x10, 0x0, 0x0 },
        { 0x0, 0x0, 0x200, 0x200 }, { 0x0, 0x0, 0x100, 0x100 },
        { 0x82, 0x82, 0x0, 0x0 }, { 0x41, 0x41, 0x0, 0x0 },
    },
};

/* ---- Engine Tuning's score to reach, by MiniGame_GetRecordRow */
const s32 sMiniGameTargetScores[3] =
{
    3000, 5000, 10000,
};
