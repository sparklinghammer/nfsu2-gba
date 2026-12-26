/* rom:0x12BF64..0x12C290 -- what the career makes of a race just run, and
 * how much of the career is done.
 *
 * The context counts the events finished in each of the five game modes
 * (eventsDone); sModeEvents says how many each mode has, eighty in all
 * (specs/NFSU2_TEXT_AND_EVENTS.md, specs/NFSU2_SAVE_FORMAT.md;
 * decode_save.RESULTS_WIN_TEST). */
#include "global.h"
#include "career.h"
#include "race.h"
#include "game_state.h"

/* The front-end screens of the four mini-games. */

/* rom:0x12BF64 -- where to go after a career event. Winning the fifth or
 * the tenth event of a mode unlocks a mini-game, once: the program goes to
 * that mini-game's screen. Anything else goes to the results. */
void MiniGames_Unlock(void)
{
    s32 event = gEventIndex + 1;
    /* two mini-games a mode: the first for its fifth event, the second for its tenth */
    s32 game = (gCareerMode + 3) % CAREER_MODE_COUNT * 2 + (event / 5 - 1);
    u8 screen;

    gContext->miniGame = game;
    if ((event == 5 || event == 10) && Career_TestWin() && !MiniGames_TestSpent(game))
    {
        switch (game % MINI_GAME_COUNT)
        {
        case MINI_GAME_ENGINE:
            screen = SCREEN_ENGINE_TUNING_RESULTS;
            MiniGames_Set(MINI_GAME_ENGINE);
            break;
        case MINI_GAME_NITROUS:
            gContext->rulesGame = RULES_MINI_GAME;
            gContext->rulesFromEvent = 0;
            screen = SCREEN_MINI_GAME_RULES;
            MiniGames_Set(MINI_GAME_NITROUS);
            break;
        case MINI_GAME_DYNO:
            screen = SCREEN_DYNO_RUN_RESULTS;
            MiniGames_Set(MINI_GAME_DYNO);
            break;
        case MINI_GAME_PRESSURE:
            screen = SCREEN_PRESSURE_TUNING_RESULTS;
            MiniGames_Set(MINI_GAME_PRESSURE);
            break;
        }
        gMainPhase = MAIN_OPEN_STATE;
        gContext->rulesStarted = 0;
        gContext->requestedScreen = screen;
        gState.current = STATE_FRONT_END;
    }
    else
    {
        gMainPhase = MAIN_OPEN_STATE;
        gSceneKind = 0;
        gState.current = STATE_RESULTS;
    }
}

/* rom:0x12C078 -- the win test of a drift: the race's score must beat
 * a record, the player's own or a fixed one. */
bool32 Career_TestDriftWin(void)
{
    if (Race_TestStateNine() || Race_TestStateTen() || Race_TestStateEight())
        return FALSE;
    gKeptScore = gRaceScore;
    if (gContext->careerRace != 0)
    {
        if (gKeptScore > sFixedRecords[gContext->eventIndex])
            return TRUE;
        return FALSE;
    }
    else
    {
        if (gKeptScore > gRecords[gContext->eventIndex])
            return TRUE;
        return FALSE;
    }
}

/* rom:0x12C0E8 -- no event finished in any mode; the fifth mode has none. */
void Career_ResetEvents(void)
{
    s32 i;

    /* the body of Career_ClearEvents (include/career.h), written out: here
     * the cartridge hoists the constant, so this loop was not inlined */
    for (i = 0; i < CAREER_MODE_COUNT; i++)
        gContext->eventsDone[i] = 0;
    gContext->eventsDone[CAREER_MODE_COUNT - 1] = NO_EVENTS;
    gContext->careerDone = 0;
}

/* rom:0x12C12C -- whether every event of one mode is finished: 1 or 0. */
bool32 Career_TestModeDone(u8 mode)
{
    if (gContext->eventsDone[mode] == sModeEvents[mode][MODE_EVENT_COUNT])
        return TRUE;
    return FALSE;
}

/* rom:0x12C160 -- whether every event of every mode is finished: 1 or 0. */
bool32 Career_TestAllModesDone(void)
{
    s32 done = 0;
    s32 mode;

    for (mode = 0; mode < CAREER_MODE_COUNT; mode++)
    {
        if (gContext->eventsDone[mode] == sModeEvents[mode][MODE_EVENT_COUNT])
            done++;
    }
    if (done == CAREER_MODE_COUNT)
        return TRUE;
    return FALSE;
}

/* rom:0x12C1A4 -- the events finished, all modes together. */
s32 Career_CountEventsDone(void)
{
    s32 total = 0;
    s32 mode;

    for (mode = 0; mode < CAREER_MODE_COUNT; mode++)
    {
        if (gContext->eventsDone[mode] != NO_EVENTS)
            total += gContext->eventsDone[mode];
    }
    return total;
}

/* rom:0x12C1D4 -- the same as a percentage of the career's eighty events. */
s32 Career_GetPercentDone(void)
{
    s32 total = 0;
    s32 mode;

    for (mode = 0; mode < CAREER_MODE_COUNT; mode++)
    {
        if (gContext->eventsDone[mode] != NO_EVENTS)
            total += gContext->eventsDone[mode];
    }
    return total * 100 / EVENT_COUNT;
}

/* rom:0x12C20C -- an empty function. */
void NameEntry_DoneHook(void)
{
}

/* rom:0x12C210 -- send the program to the results: STATE_RESULTS, from MAIN_OPEN_STATE. */
void Career_ShowResults(void)
{
    gMainPhase = MAIN_OPEN_STATE;
    gSceneKind = 0;
    gState.current = STATE_RESULTS;
}

/* rom:0x12C230 -- a race lost in any of the three ways is never a win;
 * otherwise the answer depends on the mode, the drift having its own. */
bool32 Career_TestWin(void)
{
    if (Race_TestStateNine() || Race_TestStateTen() || Race_TestStateEight())
        return FALSE;
    if (gContext->gameMode == MODE_DRIFT)
        return Career_TestDriftWin();
    return Results_IsPlayerFirstByTime();
}

/* rom:0x12C26C -- the level of the circuit events run: 1 for LEVEL 2, 2 for
 * LEVEL 3, 0 for LEVEL 1 and for the other modes. Car_FollowPath takes from it
 * the chance a rival has of leaving the main path at a branch. */
s32 Career_GetCircuitLevel(void)
{
    switch (gCareerMode)
    {
    case CAREER_LEVEL_2:
        return 1;
    case CAREER_LEVEL_3:
        return 2;
    /* matching: the cartridge compares with 3 a second time, which the
     * compiler does only for a third case below 3. That case ended as the
     * others do; which of 0, 1 and 2 it named cannot be told. */
    case CAREER_DRAG:
    default:
        return 0;
    }
}
