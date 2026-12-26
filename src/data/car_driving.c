/* rom:0x786F44..0x78714C -- how the cars are driven: what the opponents are
 * pushed on or held back by (catch_up.c), the lanes the player's car changes
 * between in a drag (ai_lanes.c, ai_steer.c), and the curves of the player's
 * car (asm/player_car_drive.s). */
#include "global.h"
#include "cars.h"
#include "curve.h"
#include "fixed_math.h"
#include "race.h"

const struct Vec3 sZeroVector = { 0, 0, 0 };

/* Crossed with the body's second axis by the player's car. */
const struct Vec3 sMinusYAxis = { 0, -0x1000, 0 };

/* ---- the opponents' catch-up, in 1/16384ths */

/* The gain by the player's lead over an opponent behind, a row each 12.8 m (1024 units).
 * catch_up.c reads past the end: the tables below are then taken for gains. */
const s32 sCatchUpSpeedGains[13] =
{
    25231, 29818, 32112, 32112, 34406, 10485, 10485, 9175, 7864, 6553, 5242, 3932, 2621,
};

/* A scale of the opponents' speed by difficulty: 0.51, 1 and 1.2. */
const s32 sCatchUpScales[3] =
{
    8355, 16384, 19660,
};

/* By difficulty, what each place between the two cars takes off the lead before its row is
 * looked for: 31, 25 and 19 m. Only the first row is read: gDifficulty is 0, 1 or 2. */
const s32 sCatchUpGains[15] =
{
    2500, 2000, 1500,
    150, 200, 400,
    6963, 8847, 11468,
    300, 100, 75,
    40, 100, 150,
};

/* The same three for a drag race: 0.17, 1 and 0.55. So the opponents are slower at HARD (2)
 * than at DEFAULT (1): the last two look exchanged. */
const s32 sDragCatchUpScales[3] =
{
    2785, 16384, 9011,
};

const s32 sDragCatchUpGains[6] =
{
    1000, 500, 400,
    0, 100, 200,                        /* not read either */
};

const s32 sDragCatchUpSpeedGains[13] =
{
    29818, 38993, 41287, 43581, 45875, -4915, -3276, -1638, -1638, 3276, 4915, 6553, 8192,
};

/* A flat curve no routine's code points at. */
const s32 sUnusedCurveSamples[11] =
{
    112, 112, 112, 112, 112, 112, 112, 112, 112, 0, 0,
};

const struct Curve sUnusedCurve = { 9, 0, 20, sUnusedCurveSamples };

/* ---- the lanes, in units across the track */

const s32 sLaneCentres[4] =
{
    -448, -192, 160, 384,
};

/* Sixteen lanes; the four centres above are numbers 6 to 9. */
const s32 sLanePositions[16] =
{
    -1984, -1728, -1472, -1216, -960, -704, -448, -192,
    160, 384, 640, 896, 1152, 1408, 1664, 1920,
};

const s32 sLaneValues[4] =
{
    6, 7, 8, 9,
};

/* ---- the player's car, read by the slip (4096 is 1) */

/* How much of the car's spin is taken off: up to 1 at half the range, then
 * nothing. A step is 15 degrees of drift; under one, nothing (curve.c). 1 takes 15
 * percent of the turning a frame. */
const s32 sYawDampingSamples[13] =
{
    0, 955, 1910, 2867, 3276, 3686, 4096, 0, 0, 0, 0, 0, 0,
};

const struct Curve sYawDampingCurve = { 13, 0, 0x2000, sYawDampingSamples };

/* The rear tyres' side grip: from 1.1 down to 0.76 as they slide. */
const s32 sRearSideGripSamples[11] =
{
    4505, 3809, 3522, 3358, 3276, 3244, 3194, 3153, 3133, 3112, 3112,
};

const struct Curve sRearSideGripCurve = { 11, 0, 0x2000, sRearSideGripSamples };
