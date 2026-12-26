/* The makers' event editor, whose race can be started (augmented build only; editor.c). */
#ifndef GUARD_EDITOR_H
#define GUARD_EDITOR_H

#include "game_state.h"
#include "link_exchange.h"
#include "race.h"
#include "extras.h"

/* The editor's screen in this build: EXTRAS took its number. The credits, whose number it
 * is, have a state of their own, and nothing opens it. */
#define SCREEN_EDITOR       SCREEN_CREDITS

/* Whether the race set up, run, paused or ended is the editor's own. The screen that a race
 * was started from stays the current one until the front end opens again: no other race has
 * the editor's, and running this one again keeps it. */
#define EDITOR_IS_RACE()    (gContext->currentScreen == SCREEN_EDITOR && gLinkMode == LINK_NONE \
                             && gContext->careerRace == 0)

/* The fields, in the order of the makers' names (sEventFields). */
enum
{
    FIELD_TUNING = SETTING_TUNING,      /* 0 = ON */
    FIELD_EVENT,                        /* among the career's eighty */
    FIELD_UNLOCK,                       /* the event's gate: told, not changed */
    FIELD_REWARD,                       /* the flags that it gives: the same */
    FIELD_TYPE,                         /* KIND_CIRCUIT... */
    FIELD_WAY,                          /* the makers' Race Type, 0 or 1: the way round */
    FIELD_TRACK,                        /* its place in the type's menu of tracks */
    FIELD_CATCH_UP,                     /* 0 = ON */
    FIELD_TIME,                         /* the time limit, in seconds */
    FIELD_OPPONENT_1,                   /* 0 = none, then slow, as in the event, fast */
    FIELD_OPPONENT_2,
    FIELD_OPPONENT_3,
    FIELD_TRAFFIC,                      /* a row of sTrafficLevels */
    FIELD_START,                        /* the player's place on the line, from the left */
    FIELD_DIFFICULTY,
    FIELD_DRIFT_EASY,                   /* what a drift's points are multiplied by */
    FIELD_DRIFT_MEDIUM,
    FIELD_DRIFT_HARD,
    FIELD_COUNT
};

#define FIELD(field)        gSettings[field]
#define EVENT               sEventRecords[FIELD(FIELD_EVENT)]   /* the event's record */

#endif /* GUARD_EDITOR_H */
