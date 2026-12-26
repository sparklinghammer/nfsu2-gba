/* rom:0x11E754.. -- the random race: a game mode, a direction, opponents,
 * laps and traffic drawn at random, then a track of the mode's menu that the
 * player has opened; and SCREEN_RACE_NOW, which offers it.
 * specs/NFSU2_MODEL_FORMAT.md, section 8ep, reads the modes; readings by the
 * code. */
#include "global.h"
#include "world.h"
#include "engine_text.h"
#include "front_end.h"
#include "pictures.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "career.h"
#include "link.h"
#include "cars.h"
#include "game_state.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"
#include "menu_common.h"

s32 RandomRace_Draw(struct World *world);

#define TEXT(id)        Text_ResolveString(gLanguage, (id))
#define VALUE_COLOUR    COLOUR_GOLD
#define LINE_HEIGHT     12
/* RACE NOW's rows. */
enum
{
    RACE_NOW_ROW_RANDOM,
    RACE_NOW_ROW_CUSTOM
};

/* The rows of the race's kinds, a link game's the first two. */
enum
{
    RACE_TYPE_ROW_CIRCUIT,
    RACE_TYPE_ROW_DRAG,
    RACE_TYPE_ROW_DRIFT,
    RACE_TYPE_ROW_LAP_KO,
    RACE_TYPE_ROW_TIME_TRIAL,
    RACE_TYPE_ROW_FREE_RUN
};

/* A track of the mode's menu drawn until it is one the player has opened. */
#define PICK_TRACK(mode)                                                                       \
    do                                                                                         \
    {                                                                                          \
        gContext->eventIndex = Random_Below((u8)sTrackMenus[mode].count);                     \
        while (!ProgressGates_Get(sTrackGates[gContext->gameMode][gContext->eventIndex]))    \
            gContext->eventIndex = Random_Below((u8)sTrackMenus[mode].count);                 \
    } while (0)

/* rom:0x11E754 -- a random race: a mode other than 1, its direction, 1 to
 * 3 opponents, 1 to 4 laps and 0 to 2 traffic; then, by mode, a track and
 * what the mode does not use cleared (a drag is one lap; a drift, a time
 * trial and a free run have no opponents; a lap knock-out has as many laps
 * as opponents). */
void Race_PickRandomMode(void)
{
    gContext->gameMode = Random_Below(MODE_COUNT);
    while (gContext->gameMode == MODE_SPRINT)
        gContext->gameMode = Random_Below(MODE_COUNT);
    gContext->raceDirection = Random_Below(2);
    gDifficulty = 1;
    gContext->raceOpponents = Random_Below(3) + 1;
    gContext->raceLaps = Random_Below(4) + 1;
    gContext->raceTraffic = Random_Below(3);
    gCatchUpOption = Random_Below(2);
    gDriveScale = 0x70;
    gForcedPartLevel = -1;
    switch (gContext->gameMode)
    {
    case MODE_CIRCUIT:
        PICK_TRACK(MODE_CIRCUIT);
        break;
    case MODE_SPRINT:
        break;
    case MODE_DRAG:
        PICK_TRACK(MODE_DRAG);
        gContext->raceLaps = 1;
        break;
    case MODE_DRIFT:
        PICK_TRACK(MODE_DRIFT);
        gContext->raceOpponents = 0;
        break;
    case MODE_LAP_KNOCKOUT:
        PICK_TRACK(MODE_LAP_KNOCKOUT);
        gContext->raceLaps = gContext->raceOpponents;
        break;
    case MODE_TIME_TRIAL:
        PICK_TRACK(MODE_TIME_TRIAL);
        gContext->raceOpponents = 0;
        break;
    case MODE_FREE_RUN:
        PICK_TRACK(MODE_FREE_RUN);
        gContext->raceOpponents = 0;
        break;
    }
}

/* rom:0x11EA9C -- SCREEN_RACE_NOW, two rows (RaceNow_Draw draws them): the quick
 * race, drawn at random and started at once in a link game (SCREEN_LOBBY)
 * or shown first (SCREEN_RANDOM_RACE), or the custom race (SCREEN_RACE_TYPE); B goes back,
 * to the title when the stack is empty. */
s32 RaceNow_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    RaceNow_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        switch (gContext->menuCursor)
        {
        case RACE_NOW_ROW_RANDOM:
            gContext->quickRace = TRUE;
            Race_PickRandomMode();
            if (gLinkMode)
            {
                gContext->requestedScreen = SCREEN_LOBBY;
                gExitCode = EXIT_TO_GARAGE;
                gContext->garageMode = 0;
                return 1;
            }
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_RANDOM_RACE);
            break;
        case RACE_NOW_ROW_CUSTOM:
            gContext->quickRace = FALSE;
            FrontEnd_GoToScreen(SCREEN_RACE_TYPE);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
            Context_ResetStack();
        }
        else
        {
            FrontEnd_GoBack();
        }
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > RACE_NOW_ROW_CUSTOM)
            gContext->menuCursor = RACE_NOW_ROW_CUSTOM;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

/* rom:0x11EC20 -- SCREEN_RANDOM_RACE, the race drawn shown (RandomRace_Draw): A opens a
 * drag's or a drift's explanation first (SCREEN_MINI_GAME_RULES, with rulesGame and
 * rulesFromEvent), or starts any other race (EXIT_TO_RACE); B goes back. */
s32 RandomRace_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->rulesFromEvent = 0;
    }
    RandomRace_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (gContext->gameMode == MODE_DRAG || gContext->gameMode == MODE_DRIFT)
        {
            if (gContext->gameMode == MODE_DRAG)
                gContext->rulesGame = RULES_DRAG;
            else
                gContext->rulesGame = RULES_DRIFT;
            gContext->rulesFromEvent = 1;
            gContext->rulesStarted = 0;
            FrontEnd_GoToScreen(SCREEN_MINI_GAME_RULES);
        }
        else
        {
            Race_SetUpFromContext();
            gExitCode = EXIT_TO_RACE;
            gContext->requestedScreen = SCREEN_AFTER_EVENT;
            return 1;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_CANCEL, 1);
    }
    return 0;
}

/* rom:0x11ED08 -- the race drawn, shown: the car, the mode's name, the
 * track's (from its menu), the direction, the opponents, the laps (not
 * for a drag) and the traffic, each a label then its value. */
s32 RandomRace_Draw(struct World *world)
{
    char text[52];              /* its size from the frame */
    s32 x = 0x6C;
    s32 y;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_RANDOMRACE);
    FrontEnd_DrawHints(world, HINTS_MENU);
    Text_DrawStyled(STYLE_SMALL, TEXT_YOUR_CAR, 0x10, 0x18, ALIGN_LEFT, 0);
    {
        s32 width = Text_Width(&sSmallStyle, TEXT(TEXT_YOUR_CAR));

        Text_DrawStyled(STYLE_SMALL, sCarMenuNames[gCurrentCar].name, width + 0x18, 0x18,
                        ALIGN_LEFT, COLOUR_RED);
    }
    y = 0x28;
    Text_DrawStyled(STYLE_SMALL, TEXT_EVENT, 0x68, y, ALIGN_RIGHT, 0);
    switch (gContext->gameMode)
    {
    case MODE_CIRCUIT:
        Text_DrawStyled(STYLE_SMALL, TEXT_CIRCUIT, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        break;
    case MODE_DRAG:
        Text_DrawStyled(STYLE_SMALL, TEXT_DRAG, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        break;
    case MODE_DRIFT:
        Text_DrawStyled(STYLE_SMALL, TEXT_DRIFT, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        break;
    case MODE_LAP_KNOCKOUT:
        Text_DrawStyled(STYLE_SMALL, TEXT_LAP_KO, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        break;
    case MODE_TIME_TRIAL:
        Text_DrawStyled(STYLE_SMALL, TEXT_TIMETRIAL, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        break;
    case MODE_FREE_RUN:
        Text_DrawStyled(STYLE_SMALL, TEXT_FREE_RUN, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        break;
    }
    y += LINE_HEIGHT;
    Text_DrawStyled(STYLE_SMALL, sTrackMenus[gContext->gameMode].tracks[gContext->eventIndex].name,
                    x + 4, y,
                    ALIGN_LEFT, VALUE_COLOUR);
    y += 2 * LINE_HEIGHT;
    Text_DrawStyled(STYLE_SMALL, TEXT_DIRECTION, x - 4, y, ALIGN_RIGHT, 0);
    Text_DrawStyled(STYLE_SMALL, sDirectionTexts[gContext->raceDirection], x + 4, y, ALIGN_LEFT,
                    VALUE_COLOUR);
    y += LINE_HEIGHT;
    Text_DrawStyled(STYLE_SMALL, TEXT_OPPONENTS, x - 4, y, ALIGN_RIGHT, 0);
    Text_FormatNumber(gContext->raceOpponents, text);
    Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
    y += LINE_HEIGHT;
    if (gContext->gameMode != MODE_DRAG)
    {
        Text_DrawStyled(STYLE_SMALL, TEXT_NUM_LAPS, x - 4, y, ALIGN_RIGHT, 0);
        Text_FormatNumber(gContext->raceLaps, text);
        Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        y += LINE_HEIGHT;
    }
    Text_DrawStyled(STYLE_SMALL, TEXT_TRAFFIC, x - 4, y, ALIGN_RIGHT, 0);
    Text_DrawStyled(STYLE_SMALL, sTrafficTexts[gContext->raceTraffic], x + 4, y, ALIGN_LEFT,
                    VALUE_COLOUR);
    return 0;
}

/* rom:0x11EFB0 -- SCREEN_RACE_TYPE, the custom race's type (RaceType_Draw draws the
 * rows): A sets the mode of the row (circuit, drag, drift, lap knock-out,
 * time trial, free run) and opens SCREEN_TRACK_CHOICE; a link game offers the first
 * two rows only. B goes back, closing the link to the title. */
s32 RaceType_Run(struct World *world)
{
    u32 last = 5;

    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    if (gLinkMode)
    {
        last = 1;
        if (gContext->menuCursor > last)
            gContext->menuCursor = last;
    }
    RaceType_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        switch (gContext->menuCursor)
        {
        case RACE_TYPE_ROW_CIRCUIT:
            gContext->gameMode = MODE_CIRCUIT;
            break;
        case RACE_TYPE_ROW_DRAG:
            gContext->gameMode = MODE_DRAG;
            break;
        case RACE_TYPE_ROW_DRIFT:
            gContext->gameMode = MODE_DRIFT;
            break;
        case RACE_TYPE_ROW_LAP_KO:
            gContext->gameMode = MODE_LAP_KNOCKOUT;
            break;
        case RACE_TYPE_ROW_TIME_TRIAL:
            gContext->gameMode = MODE_TIME_TRIAL;
            break;
        case RACE_TYPE_ROW_FREE_RUN:
            gContext->gameMode = MODE_FREE_RUN;
            break;
        }
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        FrontEnd_GoToScreen(SCREEN_TRACK_CHOICE);
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        if (gLinkMode)
        {
            FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
            Context_ResetStack();
            Lobby_LeaveSession();
            Music_Request(MUSIC_TITLE);
        }
        else if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
            Context_ResetStack();
        }
        else
        {
            FrontEnd_GoBack();
        }
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > last)
            gContext->menuCursor = last;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}
