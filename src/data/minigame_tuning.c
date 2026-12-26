/* rom:0x78C97C..0x78CA88 -- the mini-games' settings: Engine Tuning's slopes
 * (engine_tuning.c, engine_tuning_draw.c), Nitrous Tuning's gauge
 * (nitrous_tuning.c), Pressure Tuning's needle (pressure_tuning.c) and the
 * records of three of them. A record is by MiniGame_GetRecordRow. */
#include "global.h"
#include "screens.h"
#include "text_ids.h"

/* ---- Engine Tuning */

/* Where each of the ten stretches ends, in 2048ths of a place. */
#define STRETCH 156
const s32 sEngineTuningStretchEnds[10] =
{
    1 * STRETCH, 2 * STRETCH, 3 * STRETCH, 4 * STRETCH, 5 * STRETCH,
    6 * STRETCH, 7 * STRETCH, 8 * STRETCH, 9 * STRETCH, 100 * STRETCH,
};

/* The picture of each slope of the curves, the steepest fall first, the flat
 * one in the middle: the red's from 0x6B, the blue's from 0x75. */
const s32 sRedSlopePictures[9] =
{
    7, 8, 5, 3, 40, 2, 4, 9, 6,
};

const s32 sBlueSlopePictures[9] =
{
    7, 6, 5, 4, 31, 3, 2, 1, 0,
};

/* How high the red curve's edge is on each slope. */
const s32 sEngineTuningSlopeEdges[9] =
{
    8, 7, 5, 5, 5, 5, 5, 7, 8,
};

/* ---- Nitrous Tuning */

const s32 sNitrousTuningRecord[3] =
{
    300, 500, 600,
};

/* What nitrousTuningValue starts from, times 16. Only the first is read. */
const s32 sNitrousTuningValues[8] =
{
    180, 450, 400, 350, 300, 250, 200, 150,
};

/* ---- Pressure Tuning */

const s32 sPressureTuningRecord[3] =
{
    5000, 7500, 10000,
};

/* Where the needle has to stop, by the target drawn. */
const s32 sPressureTuningNeedleTargets[4] =
{
    740, 1280, 1960, 2740,
};

/* What is written by half the lever's position. */
const u32 sGearLeverTexts[4] =
{
    TEXT_MINI_FAILURE, TEXT_MINI_OK, TEXT_MINI_GOOD, TEXT_MINI_PERFECT,
};

/* The three lamps' pictures, from 0xA8, then two words no lamp takes. */
const s32 sLampPictures[5] =
{
    1, 0, 0,
    0, 0,
};

/* ---- Dyno Run */

const s32 sDynoRunRecord[3] =
{
    100, 150, 250,
};
