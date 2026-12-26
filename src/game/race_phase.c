/* rom:0x10B39C.. -- the results screen's frame (STATE_RESULTS's runner, the page drawn
 * by race mode, its steps and the way the screen is left; the tables and the drift's
 * score, just before, are in results_table.c), the race's results read after a race
 * (the player's place, a win), a sprite shown or hidden, and the tests of the race's
 * phase, the byte at context + 0x755. RACE_FAILED, RACE_TIMED_OUT and RACE_DISQUALIFIED
 * are the three ways a race is lost (specs/NFSU2_SAVE_FORMAT.md, the correction of
 * section * 5w). Readings by the code. */
#include "global.h"
#include "world.h"
#include "race_data.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "link.h"
#include "message_box.h"
#include "pictures.h"
#include "race.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "text_ids.h"

#define CAR_SLOTS       4

extern const char sResultsSpaceText[];          /* " " */

void Results_Leave(void);
s32 Results_TurnPage(struct World *world, s32 step);

#define SOUND_TYPE      14

/* One of two frames around a screen. */
static inline void DrawFrame(struct World *world, s32 which)
{
    if (which != 0)
        Pages_CopyFullPictureRect(world, 0x14, 4, 0x87, 0x20, 0x14);
    else
        Pages_CopyPicture(world, 0x22, 4, 0x88);
}

/* A mode's summary: drawn in full on the first step (Results_DrawSummary, the
 * event's name, the player's position and times), the menu over it on
 * steps 1 and 2. */
static inline void ShowResultsTable(struct World *world, s32 modeName)
{
    switch (gState.step)
    {
    case 0:
        Results_DrawSummary(world, modeName);
        break;
    case 1:
    case 2:
        ResultsMenu_Draw(world);
        break;
    }
}

/* A mode's results page: its summary, then the finish table. */
static inline void ShowResultsPage(struct World *world, s32 modeName)
{
    ShowResultsTable(world, modeName);
    Results_DrawFinishTable(world, modeName);
}

/* The page of a sprint: drawn on the first step only, the finish table
 * and the first frame. */
static inline void ShowPlainPage(struct World *world, s32 modeName)
{
    switch (gState.step)
    {
    case 0:
        Results_DrawFinishTable(world, modeName);
        DrawFrame(world, 0);
        break;
    }
}

/* rom:0x10B39C -- the results screen's page for the race mode, under TEXT_EVENTRESULTS:
 * the summary and the finish table of a circuit, drag, drift (its score instead of a
 * finish table), lap knock-out, time trial or free run and of their link forms, the
 * finish table and the first frame of a sprint (MODE_SPRINT, MODE_LINK_SPRINT and mode
 * 7); then the buttons' hints (8 on the first step, 12 after it). */
void Results_DrawModePicture(struct World *world)
{
    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_EVENTRESULTS);
    switch (gRaceMode)
    {
    case MODE_SPRINT:
    case 7:
    case MODE_LINK_SPRINT:
    default:
        ShowPlainPage(world, TEXT_SPRINT);
        break;
    case MODE_CIRCUIT:
    case MODE_LINK_CIRCUIT:
        ShowResultsPage(world, TEXT_CIRCUIT);
        break;
    case MODE_DRIFT:
        ShowResultsTable(world, TEXT_DRIFT);
        Results_DrawDriftScore(world);
        break;
    case MODE_LAP_KNOCKOUT:
    case MODE_LINK_LAP_KNOCKOUT:
        ShowResultsPage(world, TEXT_LAP_KO);
        break;
    case MODE_DRAG:
    case MODE_LINK_DRAG:
        ShowResultsPage(world, TEXT_DRAG);
        break;
    case MODE_TIME_TRIAL:
        ShowResultsPage(world, TEXT_TIMETRIAL);
        break;
    case MODE_FREE_RUN:
        ShowResultsPage(world, TEXT_FREE_RUN);
        break;
    }
    if (gState.step == 0)
        FrontEnd_DrawHints(world, HINT_CONTINUE);
    else
        FrontEnd_DrawHints(world, HINT_BACK | HINT_CONTINUE);
}

/* rom:0x10B578 -- the results page moved by step (1 or -1): nothing before the first; a
 * link race's results (linkResults) put the cursor on its last line instead: A
 * leaves them. The last step (2 for most modes, 1 for the sprints and the link's drag and
 * lap knock-out; mode 7 has none) answers 0; any other draws the page again and answers
 * 1. */
s32 Results_TurnPage(struct World *world, s32 step)
{
    if (gState.step == 0 && step < 0)
        return 1;
    if (gContext->linkResults != 0)
    {
        gResultsCursor = RESULTS_LINE_LEAVE;
        return 0;
    }
    gState.step += step;
    if (gState.step < 0)
        gState.step = 0;
    switch (gRaceMode)
    {
    case MODE_CIRCUIT:
    case MODE_DRAG:
    case MODE_DRIFT:
    case MODE_LAP_KNOCKOUT:
    case MODE_TIME_TRIAL:
    case MODE_FREE_RUN:
    case MODE_LINK_CIRCUIT:
        if (gState.step == 2)
            return 0;
        break;
    case MODE_SPRINT:
    case MODE_LINK_SPRINT:
    case MODE_LINK_DRAG:
    case MODE_LINK_LAP_KNOCKOUT:
        if (gState.step == 1)
            return 0;
        break;
    }
    Results_DrawModePicture(world);
    return 1;
}

/* rom:0x10B638 -- the results screen left, by the front end's exit code. A race
 * that came from the dialogs (DIALOG_EVENTS or DIALOG_CHALLENGE to open) goes
 * back to them. Otherwise the menu music is asked for, and the code tells the
 * rest: EXIT_TO_RACE sets the next race up again; EXIT_TO_MENU goes back to the
 * front end on the career event's screen, on SCREEN_MAIN_MENU after a link race
 * (linkResults), or on the quick race's or the custom race's; 1 to the main menu;
 * EXIT_TO_GARAGE to the garage (SCREEN_CHALLENGE). */
void Results_Leave(void)
{
    if (gDialogToOpen == DIALOG_EVENTS || gDialogToOpen == DIALOG_CHALLENGE)
    {
        State_Set(STATE_DIALOGS);
        return;
    }
    Music_Request(MUSIC_TITLE);
    if (gExitCode == EXIT_TO_RACE)
    {
        if (gContext->careerRace != 0)
        {
            gContext->gameMode = gCareerMode;
            Career_TranslateMode();
        }
        Race_SetUpFromContext();
        gMainPhase = MAIN_OPEN_RACE;
    }
    else if (gExitCode == EXIT_TO_MENU)
    {
        Context_ResetStack();
        if (gContext->careerRace != 0)
        {
            gContext->cursorOnNextEvent = 1;
            gContext->gameMode = gCareerMode;
            gContext->requestedScreen = SCREEN_EVENTS;
        }
        else if (gContext->linkResults != 0)
        {
            Context_ResetStack();
            gContext->requestedScreen = SCREEN_MAIN_MENU;
            State_Set(STATE_FRONT_END);
        }
        else if (gContext->quickRace == 1)
            gContext->requestedScreen = SCREEN_RACE_NOW;
        else
            gContext->requestedScreen = SCREEN_RACE_TYPE;
        State_Set(STATE_FRONT_END);
    }
    else if (gExitCode == 1)
    {
        Context_ResetStack();
        gContext->requestedScreen = SCREEN_MAIN_MENU;
        State_Set(STATE_FRONT_END);
    }
    else if (gExitCode == EXIT_TO_GARAGE)
    {
        Context_ResetStack();
        gContext->requestedScreen = SCREEN_CHALLENGE;
        State_Set(STATE_GARAGE);
        gContext->garageMode = 0;
    }
}

/* rom:0x10B794 -- the results screen's frame. Once the fade out is over, the screen is
 * left (Results_Leave). On its first frame a career event's results are recorded (the
 * cursor on the second line after a won event) and, when this race took the first
 * counter past 499, a message says so. The keys are read before the fade in is over:
 * two presses of A leave the screen first, and the event is never recorded, even
 * won (seen on mGBA, scripts/probe_race_camera.py --accept early). A runs the line under the cursor
 * (Results_TurnPage, then the exit codes EXIT_TO_RACE for line 0, EXIT_TO_MENU for
 * lines 1 and 4, 1 after a confirmation for line 2, EXIT_TO_GARAGE for line 3), B steps
 * back, up and down move the cursor over lines 0 to 2, to 3 in a career event. */
s32 Results_Run(struct World *world)
{
    char text[152];

    State_ExchangeLinkFrame();
    Results_DrawModePicture(world);
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            Screen_Close(world);
            Results_Leave();
            gContext->linkResults = 0;
            return 1;
        }
    }
    else
    {
        if (gScreenFade == 0 && gResultsFirstFrame == 1)
        {
            if (gContext->careerRace != 0)
            {
                Career_RecordResults();
                if (gContext->careerRace != 0 && gContext->raceWon != 0)
                    gResultsCursor = RESULTS_LINE_NEW_EVENT;
                else
                    gResultsCursor = RESULTS_LINE_RESTART;
            }
            if (gContext->distanceAtRace < GATE_DISTANCE + 1
                && gContext->stats[STAT_DISTANCE] > GATE_DISTANCE
                && gContext->linkResults == 0)
            {
                Text_Copy(text, Text_ResolveString(gLanguage, TEXT_500MILES));
                strcat(text, sResultsSpaceText);
                strcat(text, Text_ResolveString(gLanguage, TEXT_UNLOCKED));
                strcat(text, sResultsSpaceText);
                strcat(text, Text_ResolveString(gLanguage, sCarMenuNames[0].name));
                MessageBox_Show((s32)text, MESSAGE_NO_LINE, NULL, BOX_FILL, BOX_COLOUR, BOX_COLOUR);
            }
            gResultsFirstFrame = 0;
        }
        if (gKeysPressed & BUTTON_A)
        {
            Sound_PlayEvent(SOUND_TYPE, 1);
            if (Results_TurnPage(world, 1) == 0)
            {
                switch (gResultsCursor)
                {
                case RESULTS_LINE_RESTART:
                    gScreenFade = FADE_OUT;
                    gExitCode = EXIT_TO_RACE;
                    break;
                case RESULTS_LINE_QUIT:
                    if (MessageBox_Confirm(TEXT_QUIT_SURE, MESSAGE_NO_LINE, NULL, BOX_FILL,
                                           BOX_COLOUR, BOX_COLOUR, 0))
                    {
                        gScreenFade = FADE_OUT;
                        gExitCode = 1;
                    }
                    else
                        Results_TurnPage(world, -1);
                    break;
                case RESULTS_LINE_GARAGE:
                    gScreenFade = FADE_OUT;
                    gExitCode = EXIT_TO_GARAGE;
                    break;
                case RESULTS_LINE_NEW_EVENT:
                case RESULTS_LINE_LEAVE:
                    gScreenFade = FADE_OUT;
                    gExitCode = EXIT_TO_MENU;
                    break;
                }
            }
        }
        if (gKeysPressed & BUTTON_B)
        {
            if (gState.step > 0)
                Sound_PlayEvent(SOUND_BACK, 1);
            Results_TurnPage(world, -1);
        }
        if (gState.step == 1)
        {
            if (gKeysPressed & BUTTON_UP)
            {
                if (--gResultsCursor < 0)
                    gResultsCursor = 0;
                else
                    Sound_PlayEvent(SOUND_MOVE, 1);
            }
            if (gKeysPressed & BUTTON_DOWN)
            {
                gResultsCursor++;
                if (gResultsCursor
                    > (gContext->careerRace ? RESULTS_LINE_GARAGE : RESULTS_LINE_QUIT))
                    gResultsCursor = gContext->careerRace ? RESULTS_LINE_GARAGE : RESULTS_LINE_QUIT;
                else
                    Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
    }
    Animator_Draw(&world->sprites, FALSE);
    return 1;
}

/* The tests of Race_TestStateNine and Race_TestStateTen, as
 * Results_IsPlayerFirstByTime has them inlined. */
static inline bool32 PhaseIs(s32 phase)
{
    if (gContext->racePhase == phase)
        return TRUE;
    return FALSE;
}

/* rom:0x10BAA0 -- each racing car in its own place in the results; the
 * places of the cars not racing set to 0xFF. */
void Results_PlaceCars(void)
{
    s32 i;

    for (i = 0; i < CAR_SLOTS; i++)
    {
        if (i < gOpponentCount + 1)
            gRaceResults.order[i] = i;
        else
            gRaceResults.order[i] |= 0xFF;
    }
}

/* rom:0x10BAD8 -- the player won: a race not lost in RACE_TIMED_OUT or RACE_DISQUALIFIED whose
 * best first time is the player's (Career_TestWin). */
bool32 Results_IsPlayerFirstByTime(void)
{
    if (PhaseIs(RACE_TIMED_OUT) || PhaseIs(RACE_DISQUALIFIED))
        return FALSE;
    Results_SortColumn(SORT_FIRST, FALSE);
    if (gResultsCopy.cars[0] == gContext->resultsCar)
        return TRUE;
    return FALSE;
}

/* rom:0x10BB30 -- the player's car is first once the rows are sorted by
 * points, the most first. */
bool32 Results_IsPlayerFirstByPoints(void)
{
    Results_SortColumn(SORT_MIXED, TRUE);
    if (gResultsCopy.cars[0] == gContext->resultsCar)
        return TRUE;
    return FALSE;
}

/* rom:0x10BB64 -- an empty function (no caller in the listing). */
void Race_UnusedEmpty1(void)
{
}

/* rom:0x10BB68 -- Screen_Close on the screen. */
void RacePhase_UnusedClose(struct World *world)
{
    Screen_Close(world);
}

/* rom:0x10BB74 -- the first sprite of the screen's current group shown or
 * hidden. */
void Results_ShowFirstSprite(struct World *world, s32 show)
{
    struct Animator *sprites = &world->sprites;
    struct AnimatorState *item = sprites->states;
    struct Animation *header = &sprites->animations[sprites->current];
    struct AnimatorPart *object = &sprites->parts[header->firstPart];

    item += object->item;

    if (show)
        item->flags |= STATE_SHOWN;
    else
        item->flags &= 0xFE;
}

/* rom:0x10BBB0 -- once the rows are sorted by place, the first row's first
 * time is not above the second's. */
bool32 Results_IsFirstAhead(void)
{
    Results_SortColumn(SORT_ORDER, FALSE);
    if (gResultsCopy.first[0] <= gResultsCopy.first[1])
        return TRUE;
    return FALSE;
}

/* rom:0x10BBD4 -- the player's row once the rows are sorted by first time,
 * the smallest first, or 0. */
s32 Results_FindPlayerRow(void)
{
    s32 i;

    Results_SortColumn(SORT_FIRST, FALSE);
    for (i = 0; i < CAR_SLOTS; i++)
    {
        if (gResultsCopy.cars[i] == gContext->resultsCar)
            return i;
    }
    return 0;
}

/* rom:0x10BC10 -- TRUE in RACE_FAILED. */
bool32 Race_TestStateEight(void)
{
    if (gContext->racePhase == RACE_FAILED)
        return TRUE;
    return FALSE;
}

/* rom:0x10BC30 -- TRUE in RACE_TIMED_OUT. */
bool32 Race_TestStateNine(void)
{
    if (gContext->racePhase == RACE_TIMED_OUT)
        return TRUE;
    return FALSE;
}

/* rom:0x10BC50 -- TRUE in RACE_DISQUALIFIED. */
bool32 Race_TestStateTen(void)
{
    if (gContext->racePhase == RACE_DISQUALIFIED)
        return TRUE;
    return FALSE;
}

/* rom:0x10BC70 -- an empty function. */
void Race_UnusedEmpty2(void)
{
}

/* rom:0x10BC74 -- writes a number at (8, 150) in style 0x30. */
void Results_DrawNumber(s32 value)
{
    char text[20];

    Text_FormatNumber(value, text);
    Text_DrawStyled(STYLE_SMALL, (u32)text, 8, 150, ALIGN_LEFT, 0);
}

/* rom:0x10BC98 -- an empty function. */
void Race_UnusedEmpty3(void)
{
}

/* rom:0x10BC9C -- frame `which` drawn on the screen. */
void RacePhase_DrawFrame(struct World *world, s32 which)
{
    DrawFrame(world, which);
}

/* rom:0x10BCD0 -- in a link's circuit, sprint or drag, LinkRace_ResultsHook. */
void RacePhase_CallLinkHook(void)
{
    switch (gRaceMode)
    {
    case MODE_CIRCUIT:
    case MODE_SPRINT:
    case MODE_DRAG:
    case MODE_DRIFT:
        break;
    case MODE_LINK_CIRCUIT:
    case MODE_LINK_SPRINT:
    case MODE_LINK_DRAG:
        LinkRace_ResultsHook();
        break;
    }
}

/* The pages below, one a race mode, share one shape: at step 0 the
 * summary is drawn with the mode's name, at steps 1 and 2 the menu over
 * it, and the finish table every frame. */
#define SCREEN_HANDLER(name, modeName)              \
void name(struct World *world)                             \
{                                                   \
    switch (gState.step)                            \
    {                                               \
    case 0:                                         \
        Results_DrawSummary(world, modeName);             \
        break;                                      \
    case 1:                                         \
    case 2:                                         \
        ResultsMenu_Draw(world);                       \
        break;                                      \
    }                                               \
    Results_DrawFinishTable(world, modeName);      \
}

/* rom:0x10BCF4 */
SCREEN_HANDLER(Results_DrawCircuitPage, TEXT_CIRCUIT)

/* rom:0x10BD2C -- a sprint's page: at step 0 only, the finish table and
 * the first frame. */
void Results_DrawSprintPage(struct World *world)
{
    if (gState.step == 0)
    {
        Results_DrawFinishTable(world, TEXT_SPRINT);
        /* matching: the frame inlined, whose dead branch still leaves the
         * eight bytes of stack arguments reserved */
        DrawFrame(world, 0);
    }
}

/* rom:0x10BD60 */
SCREEN_HANDLER(Results_DrawLapKoPage, TEXT_LAP_KO)

/* rom:0x10BD98 */
SCREEN_HANDLER(Results_DrawDragPage, TEXT_DRAG)

/* rom:0x10BDD0 -- the drift's page: its score instead of a finish table. */
void Results_DrawDriftPage(struct World *world)
{
    switch (gState.step)
    {
    case 0:
        Results_DrawSummary(world, TEXT_DRIFT);
        break;
    case 1:
    case 2:
        ResultsMenu_Draw(world);
        break;
    }
    Results_DrawDriftScore(world);
}

/* rom:0x10BE08 */
SCREEN_HANDLER(Results_DrawTimeTrialPage, TEXT_TIMETRIAL)

/* rom:0x10BE48 */
SCREEN_HANDLER(Results_DrawFreeRunPage, TEXT_FREE_RUN)
