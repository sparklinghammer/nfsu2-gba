/* rom:0x78B4D8..0x78B618 -- the messages of each kind of race (race_messages.c): where
 * each is kept while it shows, the item of the race display that shows it (one a
 * slot) and that item's frame. The numbers without a name are started by nothing. */
#include "global.h"
#include "race_messages.h"

#define NONE            { 0xFF, 0xFF, 0xFF, 0 }     /* not for this kind of race */

const struct RaceMessage sFreeRunMessages[16] =
{
    [RACE_MESSAGE_DISQUALIFIED] = { 1, 19, 0 },
    [RACE_MESSAGE_TIMED_OUT] = NONE,
    [RACE_MESSAGE_WRONG_WAY] = { 4, 20, 0 },
    [RACE_MESSAGE_ENGINE_HOT] = NONE,
    [RACE_MESSAGE_ENGINE_BLOWN] = NONE,
    [5] = NONE,
    [6] = NONE,
    [7] = NONE,
    [8] = NONE,
    [RACE_MESSAGE_SHIFT_UP] = NONE,
    [RACE_MESSAGE_SHIFT_DOWN] = NONE,
    [11] = NONE,
    [12] = NONE,
    [RACE_MESSAGE_SHIFT_NOW] = NONE,
    [14] = NONE,
    [RACE_MESSAGE_CRASHED] = NONE,
};

const struct RaceMessage sTimeTrialMessages[16] =
{
    [RACE_MESSAGE_DISQUALIFIED] = NONE,
    [RACE_MESSAGE_TIMED_OUT] = { 1, 16, 1 },
    [RACE_MESSAGE_WRONG_WAY] = { 4, 15, 0 },
    [RACE_MESSAGE_ENGINE_HOT] = NONE,
    [RACE_MESSAGE_ENGINE_BLOWN] = NONE,
    [5] = NONE,
    [6] = NONE,
    [7] = NONE,
    [8] = NONE,
    [RACE_MESSAGE_SHIFT_UP] = NONE,
    [RACE_MESSAGE_SHIFT_DOWN] = NONE,
    [11] = NONE,
    [12] = NONE,
    [RACE_MESSAGE_SHIFT_NOW] = NONE,
    [14] = NONE,
    [RACE_MESSAGE_CRASHED] = NONE,
};

const struct RaceMessage sDriftMessages[16] =
{
    [RACE_MESSAGE_DISQUALIFIED] = { 1, 31, 0 },
    [RACE_MESSAGE_TIMED_OUT] = { 1, 31, 1 },
    [RACE_MESSAGE_WRONG_WAY] = { 4, 29, 0 },
    [RACE_MESSAGE_ENGINE_HOT] = NONE,
    [RACE_MESSAGE_ENGINE_BLOWN] = NONE,
    [5] = { 2, 30, 0 },
    [6] = { 2, 30, 1 },
    [7] = { 2, 30, 2 },
    [8] = { 2, 30, 3 },
    [RACE_MESSAGE_SHIFT_UP] = NONE,
    [RACE_MESSAGE_SHIFT_DOWN] = NONE,
    [11] = NONE,
    [12] = NONE,
    [RACE_MESSAGE_SHIFT_NOW] = NONE,
    [14] = NONE,
    [RACE_MESSAGE_CRASHED] = NONE,
};

const struct RaceMessage sDragMessages[16] =
{
    [RACE_MESSAGE_DISQUALIFIED] = { 1, 30, 0 },
    [RACE_MESSAGE_TIMED_OUT] = NONE,
    [RACE_MESSAGE_WRONG_WAY] = { 4, 31, 0 },
    [RACE_MESSAGE_ENGINE_HOT] = { 0, 33, 0 },
    [RACE_MESSAGE_ENGINE_BLOWN] = { 0, 33, 1 },
    [5] = NONE,
    [6] = NONE,
    [7] = NONE,
    [8] = NONE,
    [RACE_MESSAGE_SHIFT_UP] = { 3, 32, 0 },
    [RACE_MESSAGE_SHIFT_DOWN] = { 3, 32, 1 },
    [11] = { 3, 32, 2 },
    [12] = { 3, 32, 3 },
    [RACE_MESSAGE_SHIFT_NOW] = { 3, 32, 4 },
    [14] = NONE,
    [RACE_MESSAGE_CRASHED] = { 5, 34, 0 },
};

const struct RaceMessage sLapRaceMessages[16] =
{
    [RACE_MESSAGE_DISQUALIFIED] = { 1, 23, 0 },
    [RACE_MESSAGE_TIMED_OUT] = NONE,
    [RACE_MESSAGE_WRONG_WAY] = { 4, 24, 0 },
    [RACE_MESSAGE_ENGINE_HOT] = NONE,
    [RACE_MESSAGE_ENGINE_BLOWN] = NONE,
    [5] = NONE,
    [6] = NONE,
    [7] = NONE,
    [8] = NONE,
    [RACE_MESSAGE_SHIFT_UP] = NONE,
    [RACE_MESSAGE_SHIFT_DOWN] = NONE,
    [11] = NONE,
    [12] = NONE,
    [RACE_MESSAGE_SHIFT_NOW] = NONE,
    [14] = NONE,
    [RACE_MESSAGE_CRASHED] = NONE,
};
