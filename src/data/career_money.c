/* rom:0x78C08C..0x78C0D8 -- what the underground mode's events cost and pay
 * (event_prizes.c), and the scores its drifts are drawn between
 * (underground_hooks.c). */
#include "global.h"
#include "career.h"
#include "fixed_math.h"
#include "race.h"

/* A kind of draws, the lowest level it applies to, the entry fee and the
 * prize, in points; the highest level first. */
const struct PrizeRecord sPrizeRecords[6] =
{
    { 0, 6, 100, 500 },
    { 0, 0, 100, 750 },
    { 1, 16, 200, 1000 },
    { 1, 11, 200, 2000 },
    { 1, 6, 200, 6000 },
    { 1, 0, 500, 10000 },
};

/* The second random generator (new_game.c): what a word's low bit adds. */
const u32 sTwister2Mag[2] =
{
    0, 0x8EBFD028,
};

/* A drift's lowest score a lap, then its highest, by event modulo 8. */
const u16 sDriftScoreRange[2][8] =
{
    { 300, 600, 550, 1200, 1500, 750, 550, 1700 },
    { 1200, 3788, 3288, 5335, 7322, 5882, 2338, 6191 },
};
