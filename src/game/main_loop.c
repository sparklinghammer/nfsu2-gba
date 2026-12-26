/* rom:0x0FC568..0x0FC950 -- the main loop's frame, by its phase
 * (gMainPhase, 0x030059D0): the front end's states opened and run,
    a race opened and run to its end. The game's frame (game_frame.c)
 * calls it once a frame; a phase that changes calls it again at once, so
 * the new phase starts in the same frame. Readings by the code. */
#include "global.h"
#include "car_state.h"
#include "career.h"
#include "game_state.h"
#include "link.h"
#include "race.h"
#include "sound.h"
#include "track.h"
#include "scene.h"
#include "cars.h"
#include "link_exchange.h"
#include "screens.h"

/* The race ended without being won: quit (7) or lost (8 to 10). */
#define RACE_UNWON(phase)   ((phase) >= RACE_QUIT && (phase) <= RACE_DISQUALIFIED)

/* rom:0x0FC568 -- the main loop's frame, by phase. - MAIN_OPEN_STATE: the front end's
 * exit code cleared; once the screen's fade is over, the state opens (State_Open) and
 * the loop runs again. - MAIN_RUN_STATE: the state runs (State_Run); when it answers 0
 * the next state (State_GetNext) is set and the loop runs again. - MAIN_OPEN_RACE: the
 * race opens on the scene's record, with a fade and a shake of 16 and its counters
 * cleared; the player's car byte at gCarTransmissions (0x03005524) (its transmission,
 * by the profile field it copies) comes from DRAG CONTROLS when Race_IsDrag answers
 * non-zero, else from gRaceControls (0x03005568). In a link game a lost link closes the
 * race and opens SCREEN_LINK_ERROR. The loop then runs MAIN_RUN_RACE. - MAIN_RUN_RACE:
 * the race's frame (Race_RunFrame) until it answers 0. Then the results are sorted (a
 * won race only); in a link game the car that finished first in the fewest frames is
 * kept. The race's screen closes, and the next state is chosen: the results or the
 * front end in a link game; else by the dialog to open (the dialogs' state for a drift,
 * an event or a challenge), a mini-game (unlocks, or SCREEN_CHALLENGE when quit), or
 * the results with the profile's wins or losses counted. The menu music is asked for.
 * Answers 0. */
s32 Main_Loop(void)
{
    struct World *world = &gShownScreen;

    switch (gMainPhase)
    {
    case MAIN_OPEN_STATE:
        gExitCode = 0;
        if (gScreenFade == 0)
        {
            State_Open(world);
            Main_Loop();
        }
        break;
    case MAIN_RUN_STATE:
        if (State_Run(world) == 0)
        {
            State_Set(State_GetNext());
            Main_Loop();
        }
        break;
    case MAIN_OPEN_RACE:
        gExitCode = 0;
        gMainPhase = MAIN_RUN_RACE;
        RaceScene_OpenCareer(world, &sTrackScenes[gScene]);
        gScreenFade = FADE_IN;
        gShakeTime = FADE_IN;
        gFramePhase = 0;
        gFramesSinceRaceStart = 0;
        if (Race_IsDrag())
            gCarTransmissions[gPlayerIndex] = gDragControls;
        else
            gCarTransmissions[gPlayerIndex] = gRaceControls;
        if (gLinkMode != LINK_NONE)
        {
            if (Link_WaitForAllPlayers() <= 0)
            {
                /* matching: called without its argument */
                ((void (*)(void))LinkRace_LeaveOnFailure)();
                Sound_StopAll();
                World_FreeBlocks(world);
                gContext->requestedScreen = SCREEN_LINK_ERROR;
                State_Set(STATE_FRONT_END);
                Main_Loop();
            }
            else
                gLinkMode = LINK_RACE;
        }
        Main_Loop();
        break;
    case MAIN_RUN_RACE:
        if (Race_RunFrame(world) != 0)
            break;
        Sound_StopAll();
        gContext->resultsCar = gPlayerIndex;
        if (!RACE_UNWON(gRacePhase))
        {
            Race_GatherResults(world);
            Results_SortColumn(SORT_ORDER, FALSE);
            Results_CopyCars(world);
        }
        if (gLinkMode != LINK_NONE)
        {
            s32 best = 0x7FFFFFFF;
            s32 i;

            for (i = 0; i < gOpponentCount + 1; i++)
            {
                struct CarState *car = world->entities[i].car;

                if (car->lapsLeft == 0 && car->result < best)
                {
                    best = car->result;
                    gEndingCar = i;
                }
            }
        }
        World_FreeBlocks(world);
        gContext->linkResults = 0;
        if (gLinkMode != LINK_NONE)
        {
            gContext->linkResults = 1;
            Lobby_LeaveSession();
            if (gRacePhase != RACE_QUIT && gRacePhase != RACE_DISQUALIFIED)
            {
                gContext->racePhase = gRacePhase;
                gMainPhase = MAIN_OPEN_STATE;
                gState.current = STATE_RESULTS;
            }
            else
            {
                Sound_StopAll();
                gMainPhase = MAIN_OPEN_STATE;
                gState.current = STATE_FRONT_END;
            }
        }
        else
        {
            gPlayerIndex = 0;
            if (gDialogToOpen == DIALOG_DRIFT_CHALLENGE)
            {
                gMainPhase = MAIN_OPEN_STATE;
                if (RACE_UNWON(gRacePhase))
                {
                    gDialogToOpen = DIALOG_EVENTS;
                    gContext->forcedLoss = 1;
                }
                else
                    gContext->forcedLoss = 0;
                State_Set(STATE_DIALOGS);
            }
            else if (gDialogToOpen == DIALOG_EVENTS || gDialogToOpen == DIALOG_CHALLENGE)
            {
                gMainPhase = MAIN_OPEN_STATE;
                gSceneKind = 0;
                gState.current = STATE_RESULTS;
                if (RACE_UNWON(gRacePhase))
                {
                    gContext->forcedLoss = 1;
                    State_Set(STATE_DIALOGS);
                }
                else
                    gContext->forcedLoss = 0;
                if (gDialogToOpen == DIALOG_CHALLENGE)
                    State_Set(STATE_DIALOGS);
            }
            else if (gContext->careerRace != 0)
            {
                gContext->racePhase = gRacePhase;
                if (gRacePhase == RACE_QUIT)
                {
                    gMainPhase = MAIN_OPEN_STATE;
                    gContext->requestedScreen = SCREEN_CHALLENGE;
                    gState.current = STATE_FRONT_END;
                    gContext->stats[STAT_LOSSES]++;
                }
                else
                    MiniGames_Unlock();
            }
            else
            {
                gContext->racePhase = gRacePhase;
                if (gRacePhase == RACE_QUIT)
                {
                    gMainPhase = MAIN_OPEN_STATE;
                    gState.current = STATE_FRONT_END;
                    if (gContext->gameMode != MODE_FREE_RUN)
                        gContext->stats[STAT_LOSSES]++;
                }
                else
                {
                    gMainPhase = MAIN_OPEN_STATE;
                    gState.current = STATE_RESULTS;
                    if (gContext->gameMode != MODE_FREE_RUN)
                    {
                        if (Career_TestWin())
                            gContext->stats[STAT_WINS]++;
                        else
                            gContext->stats[STAT_LOSSES]++;
                    }
                }
            }
        }
        Music_Request(MUSIC_TITLE);
        break;
    }
    return 0;
}
