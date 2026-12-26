/* rom:0x786C78..0x786D48 -- the program's states: the routine that opens each and
 * the one that runs it every frame (state.c). A state with neither is never set. */
#include "global.h"
#include "routine_tables.h"

const StateRoutine sStateOpeners[STATE_COUNT] =
{
    [STATE_LOGOS] = Logos_Open,
    [STATE_TITLE] = (StateRoutine)Title_Open,
    [STATE_LANGUAGE] = Language_Open,
    [STATE_NAME_ENTRY] = NameEntry_Open,
    [STATE_FRONT_END_FIRST] = FrontEnd_OpenFirst,
    [STATE_UNUSED_5] = UnusedScene_Open,
    [STATE_RESULTS] = (StateRoutine)Results_Open,
    [STATE_CREDITS] = Credits_Open,
    [STATE_GARAGE] = Garage_Open,
    [STATE_EMPTY] = (StateRoutine)EmptyState_Open,
    [STATE_PAUSE] = RaceScreen_Open,
    [STATE_DIALOGS_OPEN] = (StateRoutine)Dialogs_OpenFirst,
    [STATE_DIALOGS] = (StateRoutine)Dialogs_Open,
    [STATE_LEGAL] = Legal_Open,
    [STATE_FRONT_END] = FrontEnd_OpenScreen,
    [STATE_FRONT_END_BACK] = FrontEnd_OpenBack,
    [STATE_UNDERGROUND_TITLE] = UndergroundTitle_Open,
};

/* The front end's three states have the same frame and differ by how they open; so
 * do the two of the underground mode's dialogs. */
const StateRoutine sStateRunners[STATE_COUNT] =
{
    [STATE_LOGOS] = Logos_Run,
    [STATE_TITLE] = Title_Run,
    [STATE_LANGUAGE] = Language_Run,
    [STATE_NAME_ENTRY] = NameEntry_Run,
    [STATE_FRONT_END_FIRST] = FrontEnd_Run,
    [STATE_UNUSED_5] = UnusedScene_Run,
    [STATE_RESULTS] = Results_Run,
    [STATE_CREDITS] = Credits_Run,
    [STATE_GARAGE] = Garage_Run,
    [STATE_EMPTY] = (StateRoutine)EmptyState_Run,
    [STATE_PAUSE] = RaceEnd_Run,
    [STATE_DIALOGS_OPEN] = Dialogs_Run,
    [STATE_DIALOGS] = Dialogs_Run,
    [STATE_LEGAL] = Legal_Run,
    [STATE_FRONT_END] = FrontEnd_Run,
    [STATE_FRONT_END_BACK] = FrontEnd_Run,
    [STATE_UNDERGROUND_TITLE] = UndergroundTitle_Run,
};
