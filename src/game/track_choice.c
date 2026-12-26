/* rom:0x11F244..0x1200AC -- SCREEN_TRACK_CHOICE, the custom race's track: the mode's
 * track menu (sTrackMenus) as a scrolled list, a closed track refused
 * with a message; the race's settings handed from the context to the
 * race; and SCREEN_CUSTOM_RACE, the custom race's settings as a menu of rows
 * (menu_rows.c, which follows, draws them). Readings by the code. */
#include "global.h"
#include "message_box.h"
#include "world.h"
#include "race_data.h"
#include "front_end.h"
#include "pictures.h"
#include "race.h"
#include "screens.h"
#include "text.h"
#include "career.h"
#include "cars.h"
#include "sound.h"
#include "game_state.h"
#include "link_exchange.h"
#include "text_ids.h"
#include "menu_common.h"

/* The career's event lists (profile_flags.c, struct ModeTexts), laid out
 * as the track menus: a count, then a name and a track an event. */
s32 TrackChoice_Draw(struct World *world, s8 scroll, s8 last, s8 full);
/* A gate's field of context's progressGates (progress_gates.c, which returns it as a
 * byte); the answer is tested as a whole word. */
/* matching: the count goes as it is, with no conversion to the u8
 * menu_rows.c takes: the declaration this file saw had no such type. */
s32 MenuRows_Draw(struct World *world, s32 rows);

#define LIST_LAST_ROW   8           /* the list shows nine rows */
#define LIST_ROWS       9
#define ROW_X           0x24
#define FIRST_ROW_Y     0x1C
#define COLOUR_OPEN     COLOUR_GOLD
#define COLOUR_CLOSED   COLOUR_GREY

/* The number of tracks in the mode's menu, read as a byte. */
#define TRACK_COUNT(mode) ((u8)sTrackMenus[mode].count)

/* rom:0x11F244 -- SCREEN_TRACK_CHOICE: the list of the mode's tracks (TrackChoice_Draw),
 * scrolled when it is longer than nine rows; A picks the track under the
 * cursor (SCREEN_CUSTOM_RACE) if its gate is open, else says it is closed; B goes
 * back. */
s32 TrackChoice_Run(struct World *world)
{
    s32 arrows;

    if (gContext->screenStarted == 0)
    {
        u8 count;

        gContext->screenStarted = 1;
        count = TRACK_COUNT(gContext->gameMode);
        if (count <= LIST_LAST_ROW)
            gContext->menuEnd = count;
    }
    /* matching: a variable, which agbcc reuses for the A test's 1 */
    arrows = TRUE;
    TrackChoice_Draw(world, gContext->menuScroll, gContext->menuEnd, arrows);
    if (gKeysPressed & BUTTON_A)
    {
        if (ProgressGates_Get(
                sTrackGates[gContext->gameMode][gContext->menuScroll + gContext->menuCursor]))
        {
            gContext->eventIndex = gContext->menuScroll + gContext->menuCursor;
            FrontEnd_GoToScreen(SCREEN_CUSTOM_RACE);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
        else
        {
            SHOW(TEXT_TRACK_IS_LOCKED, -1);
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_RACE_TYPE);
            Context_ResetStack();
        }
        else
        {
            FrontEnd_GoBack();
        }
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor == 0)
        {
            if (gContext->menuScroll != 0)
            {
                gContext->menuScroll--;
                gContext->menuEnd--;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gContext->menuCursor--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gContext->menuCursor == LIST_LAST_ROW)
        {
            if (gContext->menuEnd < TRACK_COUNT(gContext->gameMode))
            {
                gContext->menuScroll++;
                gContext->menuEnd++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else if (gContext->menuCursor < TRACK_COUNT(gContext->gameMode) - 1)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

/* rom:0x11F464 -- SCREEN_TRACK_CHOICE drawn: its title, the map of the track under
 * the cursor, the arrows when the menu is longer than nine rows, and the
 * rows from `scroll` to `last`, an open track in its colour, a closed one
 * dimmed, the row under the cursor blinking if open; without `full`, only
 * the map's place blanked. */
s32 TrackChoice_Draw(struct World *world, s8 scroll, s8 last, s8 full)
{
    s32 draw = full;            /* matching: the flag narrowed on entry, as the cartridge does */
    s32 x = ROW_X;
    s32 y = FIRST_ROW_Y;
    s32 i;

    if (draw)
    {
        ShownPage_CopyImage(gPictureBuffer);
        FrontEnd_DrawString(world, TEXT_RACENOW);
        Map_DrawCircuit();
        if (TRACK_COUNT(gContext->gameMode) > LIST_ROWS)
        {
            if (scroll > 0)
                FrontEnd_DrawUpArrow(world, x - 16, FIRST_ROW_Y, 0, TRUE);
            else
                FrontEnd_DrawUpArrow(world, x - 16, FIRST_ROW_Y, 0, FALSE);
            if (last < TRACK_COUNT(gContext->gameMode))
                FrontEnd_DrawDownArrow(world, x - 16, 0x7C, 0, TRUE);
            else
                FrontEnd_DrawDownArrow(world, x - 16, 0x7C, 0, FALSE);
        }
        for (i = scroll; i < last; i++)
        {
            s32 colour;

            if (gContext->menuCursor + scroll == i)
            {
                if (ProgressGates_Get(sTrackGates[gContext->gameMode][i]))
                    colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_OPEN;
                else
                    colour = COLOUR_LIT;
            }
            else
            {
                colour = ProgressGates_Get(sTrackGates[gContext->gameMode][i]) ? COLOUR_OPEN
                         : COLOUR_CLOSED;
            }
            Text_DrawStyled(STYLE_SMALL, sTrackMenus[gContext->gameMode].tracks[i].name, x, y,
                            ALIGN_LEFT, colour);
            y += LIST_ROW_HEIGHT;
        }
        FrontEnd_DrawHints(world, HINTS_MENU);
    }
    else
    {
        ShownPage_CopyImageRect(world, gPictureBuffer, 0x8C, 0x28, 0x78, 0x64);
    }
    return 0;
}

/* rom:0x11F634 -- the race set up from the context: its mode, its circuit
 * (the track of the mode's menu or of the career's event list, plus the
 * direction), the circuit's scene and group, the opponents, the player's
 * car, the laps and the traffic; outside a link game the settings are
 * applied first. */
void Race_SetUpFromContext(void)
{
    u16 mode;

    gRaceMode = mode = gContext->gameMode;
    if (gContext->careerRace == 0)
        gCircuitRecord = sTrackMenus[mode].tracks[gContext->eventIndex].track
                          + gContext->raceDirection;
    else
        gCircuitRecord = sCareerEventLists[gCareerMode].tracks[gContext->eventIndex].track
                          + gContext->raceDirection;
    gScene = sTracks[gCircuitRecord].scene;
    gTrackGroup = sTracks[gCircuitRecord].group;
    gOpponentCount = gContext->raceOpponents;
    gRaceOpponents = gContext->raceOpponents;
    gPlayerCars[0] = gCurrentCar;
    gLapsChosen = gContext->raceLaps;
    gRaceLaps = gContext->raceLaps;
    gTrafficLevel = gContext->raceTraffic;
    if (!gLinkMode)
    {
        Settings_Apply();
        Results_PlaceCars();
        Race_SetUpHook(0);
    }
    gContext->distanceAtRace = gContext->stats[STAT_DISTANCE];
}

#define KIND_DIFFICULTY     0       /* what a row of the settings sets */
#define KIND_OPPONENTS      1
#define KIND_LAPS           2
#define KIND_TRAFFIC        3
#define KIND_DIRECTION      4
#define KIND_CATCH_UP         5
#define ROW(k)              (gContext->menu.rows[k])

/* A row of the generic menu set: a label, a range and the value shown,
 * what the row sets and, for a list, its texts.
 * matching: plain blocks, not do { } while (0). flow.c counts a
 * reference inside a loop twice, and with a loop round each row the
 * first frame's constants and the context's address are not given the
 * cartridge's registers (1 in ip, 0 in r9, the address in r7); both
 * macros must be blocks. */
#define SET_NUMBER_ROW(k, text, low, high, start, what)   \
    {                                                     \
        ROW(k).label = (text);                            \
        ROW(k).value = (low);                             \
        ROW(k).maximum = (high);                          \
        ROW(k).shown = (start);                           \
        ROW(k).isList = FALSE;                            \
        ROW(k).kind = (what);                             \
    }
#define SET_LIST_ROW(k, text, low, high, start, what, texts) \
    {                                                     \
        ROW(k).label = (text);                            \
        ROW(k).value = (low);                             \
        ROW(k).maximum = (high);                          \
        ROW(k).shown = (start);                           \
        ROW(k).isList = TRUE;                             \
        ROW(k).kind = (what);                             \
        ROW(k).options = (texts);                         \
    }

/* rom:0x11F770 -- SCREEN_CUSTOM_RACE, the custom race's settings: on its first frame
 * the menu's rows are set by mode (the direction always; laps but for a
 * drag; opponents for a lap knock-out; the traffic and the last option
 * only outside a link game for a circuit and a drag) and the race's
 * defaults written; the rows are drawn (MenuRows_Draw); A writes each row's
 * value where its kind says, then opens a drag's or a drift's explanation
 * (SCREEN_MINI_GAME_RULES) or starts the race (EXIT_TO_RACE, or the link's SCREEN_LOBBY);
 * left and right step the value under the cursor round its range. */
s32 CustomRace_Run(struct World *world)
{
    s32 rows;
    s32 i;

    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->rulesFromEvent = 0;
        if (gContext->gameMode == MODE_CIRCUIT)
        {
            SET_LIST_ROW(0, TEXT_DIRECTION, 0, 1, 0, KIND_DIRECTION, sDirectionTexts);
            SET_NUMBER_ROW(1, TEXT_NUM_LAPS, 1, 4, 1, KIND_LAPS);
            if (!gLinkMode)
            {
                SET_LIST_ROW(2, TEXT_TRAFFIC, 0, 2, 1, KIND_TRAFFIC, sTrafficTexts);
                SET_LIST_ROW(3, TEXT_CATCH_UP_UNUSED, 0, 1, 0, KIND_CATCH_UP, sCatchUpTexts);
                rows = 4;
            }
            else
            {
                rows = 2;
            }
        }
        else if (gContext->gameMode == MODE_DRAG)
        {
            SET_LIST_ROW(0, TEXT_DIRECTION, 0, 1, 0, KIND_DIRECTION, sDirectionTexts);
            if (!gLinkMode)
            {
                SET_LIST_ROW(1, TEXT_TRAFFIC, 0, 2, 1, KIND_TRAFFIC, sTrafficTexts);
                SET_LIST_ROW(2, TEXT_CATCH_UP_UNUSED, 0, 1, 0, KIND_CATCH_UP, sCatchUpTexts);
                rows = 3;
            }
            else
            {
                rows = 1;
            }
        }
        else if (gContext->gameMode == MODE_DRIFT)
        {
            SET_LIST_ROW(0, TEXT_DIRECTION, 0, 1, 0, KIND_DIRECTION, sDirectionTexts);
            SET_NUMBER_ROW(1, TEXT_NUM_LAPS, 1, 4, 1, KIND_LAPS);
            rows = 2;
        }
        else if (gContext->gameMode == MODE_LAP_KNOCKOUT)
        {
            SET_LIST_ROW(0, TEXT_DIRECTION, 0, 1, 0, KIND_DIRECTION, sDirectionTexts);
            SET_NUMBER_ROW(1, TEXT_OPPONENTS, 1, 3, 2, KIND_OPPONENTS);
            SET_LIST_ROW(2, TEXT_TRAFFIC, 0, 2, 1, KIND_TRAFFIC, sTrafficTexts);
            SET_LIST_ROW(3, TEXT_CATCH_UP_UNUSED, 0, 1, 0, KIND_CATCH_UP, sCatchUpTexts);
            rows = 4;
        }
        /* matching: the time trial and the free run are two branches with
         * the same rows, which jump.c makes one after reload (cmp 5, beq,
         * cmp 6, bne on the cartridge); one test of both modes is folded
         * into a range test, as the A button's test below is. */
        else if (gContext->gameMode == MODE_TIME_TRIAL)
        {
            SET_LIST_ROW(0, TEXT_DIRECTION, 0, 1, 0, KIND_DIRECTION, sDirectionTexts);
            SET_NUMBER_ROW(1, TEXT_NUM_LAPS, 1, 4, 1, KIND_LAPS);
            SET_LIST_ROW(2, TEXT_TRAFFIC, 0, 2, 1, KIND_TRAFFIC, sTrafficTexts);
            rows = 3;
        }
        else if (gContext->gameMode == MODE_FREE_RUN)
        {
            SET_LIST_ROW(0, TEXT_DIRECTION, 0, 1, 0, KIND_DIRECTION, sDirectionTexts);
            SET_NUMBER_ROW(1, TEXT_NUM_LAPS, 1, 4, 1, KIND_LAPS);
            SET_LIST_ROW(2, TEXT_TRAFFIC, 0, 2, 1, KIND_TRAFFIC, sTrafficTexts);
            rows = 3;
        }
        gDifficulty = 1;
        gContext->raceDirection = 0;
        gContext->raceOpponents = gContext->gameMode == MODE_DRIFT ? 0 : 3;
        gContext->raceLaps = 1;
        gContext->raceTraffic = 0;
        gCatchUpOption = 0;
        gDriveScale = 0x70;
        gForcedPartLevel = -1;
    }
    else
    {
        rows = gContext->menuRowCount;
    }
    MenuRows_Draw(world, rows);
    if (gKeysPressed & BUTTON_A)
    {
        for (i = 0; i < rows; i++)
        {
            switch (ROW(i).kind)
            {
            case KIND_DIFFICULTY:
                gDifficulty = ROW(i).shown - ROW(i).value;
                break;
            case KIND_OPPONENTS:
                gContext->raceOpponents = ROW(i).shown;
                break;
            case KIND_LAPS:
                gContext->raceLaps = ROW(i).shown;
                break;
            case KIND_TRAFFIC:
                gContext->raceTraffic = ROW(i).shown;
                break;
            case KIND_DIRECTION:
                gContext->raceDirection = ROW(i).shown;
                break;
            case KIND_CATCH_UP:
                gCatchUpOption = ROW(i).shown;
                break;
            }
        }
        if (gContext->gameMode == MODE_LAP_KNOCKOUT)
            gContext->raceLaps = gContext->raceOpponents;
        else if (gContext->gameMode == MODE_TIME_TRIAL || gContext->gameMode == MODE_FREE_RUN)
            gContext->raceOpponents = 0;
        if ((gContext->gameMode == MODE_DRAG || gContext->gameMode == MODE_DRIFT) && !gLinkMode)
        {
            if (gContext->gameMode == MODE_DRAG)
                gContext->rulesGame = RULES_DRAG;
            else
                gContext->rulesGame = RULES_DRIFT;
            gContext->rulesFromEvent = 1;
            gContext->rulesStarted = 0;
            FrontEnd_GoToScreen(SCREEN_MINI_GAME_RULES);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
        else
        {
            if (gLinkMode)
            {
                gContext->requestedScreen = SCREEN_LOBBY;
                gExitCode = EXIT_TO_GARAGE;
                gContext->garageMode = 0;
            }
            else
            {
                Race_SetUpFromContext();
                gExitCode = EXIT_TO_RACE;
                gContext->requestedScreen = SCREEN_MAIN_MENU;
            }
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            return 1;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        if (gContext->stackDepth == 0)
        {
            FrontEnd_GoToScreen(SCREEN_TRACK_CHOICE);
            Context_ResetStack();
        }
        else
        {
            FrontEnd_GoBack();
        }
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor > 0)
        {
            gContext->menuCursor--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gContext->menuCursor < rows - 1)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        if (ROW(gContext->menuCursor).shown == ROW(gContext->menuCursor).value)
            ROW(gContext->menuCursor).shown = ROW(gContext->menuCursor).maximum;
        else
            ROW(gContext->menuCursor).shown--;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        if (ROW(gContext->menuCursor).shown == ROW(gContext->menuCursor).maximum)
            ROW(gContext->menuCursor).shown = ROW(gContext->menuCursor).value;
        else
            ROW(gContext->menuCursor).shown++;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    gContext->menuRowCount = rows;
    return 0;
}
