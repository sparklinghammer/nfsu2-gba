/* rom:0x124AD4..0x12553C -- the events list (SCREEN_EVENTS), reached from DRAG,
 * DRIFT (challenge_menu.c) or a LEVEL of CIRCUIT (circuit_menu.c): the game
 * mode's events from sCareerEventLists (0x0877C2EE), nine on screen, the
 * context's menuScroll the first and menuEnd the end. An event past the mode's
 * events done is locked (EVENT IS LOCKED); a won one shows a tick.
 * Then an event's details (SCREEN_EVENT_INFO, EVENT INFO): its frame, which starts
 * the race or the drag and drift game, and its draw; then the frame of the
 * menu after a career event (RESTART, NEW EVENT, QUIT). Readings by the code;
 * the texts' names are reports/strings_keyed.json's. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "engine_text.h"
#include "career.h"
#include "message_box.h"
#include "pictures.h"
#include "race.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "game_state.h"
#include "text_ids.h"
#include "menu_common.h"

/* A mode's events, 82 bytes from sCareerEventLists (0x0877C2EE)
 * (track_choice.c's struct TrackMenu, profile_flags.c's struct ModeTexts):
 * this screen reads the count as a byte. */
struct EventList
{
    u8 count;
    u8 unusedHigh;              /* the count is a halfword */
    struct
    {
        u16 name;
        u16 track;
    } events[20];
} __attribute__((packed, aligned(2)));

extern const struct EventList sCareerEventLists[CAREER_MODE_COUNT];

s32 EventsList_Draw(struct World *world, s8 top, s8 end);

#define EVENT_ROWS          9               /* the rows on screen */
#define CURSOR_ROW          5               /* where the next event is put on entry */

/* rom:0x124AD4 -- the events list's frame (SCREEN_EVENTS), nine of the mode's events
 * from the context's menuScroll (the first on screen) to menuEnd (the end). Entered
 * from a menu (cursorOnNextEvent set), the cursor goes to the next event to win, on the
 * sixth row when the list scrolls. A opens the event (its index into eventIndex,
 * SCREEN_EVENT_INFO) or, past the events done, shows EVENT IS LOCKED in a message box;
 * B goes back (when nothing is on the stack, to SCREEN_CIRCUIT for the circuit's levels
 * and SCREEN_CHALLENGE otherwise, the cursor and window kept * across the stack's
 * reset); up and down move the cursor, the window scrolling at its ends. */
s32 EventsList_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        if (gContext->cursorOnNextEvent)
        {
            if (gContext->eventsDone[gContext->gameMode]
                < sCareerEventLists[gContext->gameMode].count)
            {
                gContext->menuCursor = gContext->eventsDone[gContext->gameMode];
                if (gContext->menuCursor > CURSOR_ROW)
                {
                    gContext->menuScroll = gContext->menuCursor - CURSOR_ROW;
                    gContext->menuEnd = gContext->menuScroll + EVENT_ROWS;
                    if (gContext->menuEnd > sCareerEventLists[gContext->gameMode].count)
                    {
                        gContext->menuScroll = sCareerEventLists[gContext->gameMode].count
                                               - EVENT_ROWS;
                        gContext->menuEnd = sCareerEventLists[gContext->gameMode].count;
                    }
                }
                gContext->menuCursor -= gContext->menuScroll;
            }
            gContext->cursorOnNextEvent = 0;
        }
        if (sCareerEventLists[gContext->gameMode].count < EVENT_ROWS)
            gContext->menuEnd = sCareerEventLists[gContext->gameMode].count;
    }
    EventsList_Draw(world, gContext->menuScroll, gContext->menuEnd);
    if (gKeysPressed & BUTTON_A)
    {
        u8 scroll = gContext->menuScroll;

        if (scroll + gContext->menuCursor > gContext->eventsDone[gContext->gameMode]
         || gContext->eventsDone[gContext->gameMode] == NO_EVENTS)
            MessageBox_Show(TEXT_EVENT_IS_LOCKED, MESSAGE_NO_LINE, 0, BOX_FILL, BOX_COLOUR,
                            BOX_COLOUR);
        else
        {
            gContext->eventIndex = scroll + gContext->menuCursor;
            FrontEnd_GoToScreen(SCREEN_EVENT_INFO);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->stackDepth == 0)
        {
            s32 cursor = gContext->menuCursor;
            u8 scroll = gContext->menuScroll;
            u8 end = gContext->menuEnd;

            if (gContext->gameMode > CAREER_DRIFT)
                FrontEnd_GoToScreen(SCREEN_CIRCUIT);
            else
                FrontEnd_GoToScreen(SCREEN_CHALLENGE);
            Context_ResetStack();
            gContext->menuCursor = cursor;
            gContext->menuScroll = scroll;
            gContext->menuEnd = end;
            gContext->menuCursorReset = 1;
        }
        else
            FrontEnd_GoBack();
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
        if (gContext->menuCursor == EVENT_ROWS - 1)
        {
            if (gContext->menuEnd < sCareerEventLists[gContext->gameMode].count)
            {
                gContext->menuScroll++;
                gContext->menuEnd++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else if (gContext->menuCursor < sCareerEventLists[gContext->gameMode].count - 1)
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

#define ROW_X               36
#define FIRST_ROW_Y         28
#define LAST_ARROW_Y        124
#define COLOUR_LOCKED       COLOUR_GREY

/* rom:0x124DE8 -- the events list drawn: the mode's title (DRAG, DRIFT or
 * the circuit's LEVEL n), the circuit's map, the arrows when the list
 * scrolls (lit when there is more that way), and the events from top to
 * end: the locked ones (past the events done) greyed, the one under the
 * cursor blinking, a won one followed by a tick (picture 225). */
s32 EventsList_Draw(struct World *world, s8 top, s8 end)
{
    s32 x = ROW_X;
    s32 y = FIRST_ROW_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    if (gContext->gameMode > CAREER_DRIFT)
        FrontEnd_DrawString(world, sLevelTexts[gContext->gameMode - CAREER_LEVEL_1]);
    else if (gContext->gameMode == CAREER_DRAG)
        FrontEnd_DrawString(world, TEXT_DRAG);
    else
        FrontEnd_DrawString(world, TEXT_DRIFT);
    Map_DrawCircuit();
    if (sCareerEventLists[gContext->gameMode].count > EVENT_ROWS)
    {
        if (top > 0)
            FrontEnd_DrawUpArrow(world, x - 16, FIRST_ROW_Y, 0, TRUE);
        else
            FrontEnd_DrawUpArrow(world, x - 16, FIRST_ROW_Y, 0, FALSE);
        if (end < sCareerEventLists[gContext->gameMode].count)
            FrontEnd_DrawDownArrow(world, x - 16, LAST_ARROW_Y, 0, TRUE);
        else
            FrontEnd_DrawDownArrow(world, x - 16, LAST_ARROW_Y, 0, FALSE);
    }
    for (i = top; i < end; i++)
    {
        s32 colour;
        s32 width;

        if (gContext->menuCursor + top == i)
        {
            if (i > gContext->eventsDone[gContext->gameMode]
                || gContext->eventsDone[gContext->gameMode] == NO_EVENTS)
                colour = COLOUR_LIT;
            else
                colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        }
        else
        {
            if (i > gContext->eventsDone[gContext->gameMode]
                || gContext->eventsDone[gContext->gameMode] == NO_EVENTS)
                colour = COLOUR_LOCKED;
            else
                colour = COLOUR_ROW;
        }
        Text_DrawStyled(STYLE_SMALL, sCareerEventLists[gContext->gameMode].events[i].name, x, y,
                        ALIGN_LEFT, colour);
        width = Text_Width(
            &sSmallStyle,
            Text_ResolveString(gLanguage,
                               sCareerEventLists[gContext->gameMode].events[i].name));
        if (i < gContext->eventsDone[gContext->gameMode]
            && gContext->eventsDone[gContext->gameMode] != NO_EVENTS)
            Picture_DrawWithFlags(world, PICTURE_TICK, width + x + 4, y);
        y += LIST_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    return 0;
}

s32 EventInfo_Draw(struct World *world);

/* rom:0x12501C -- an event's details' frame (SCREEN_EVENT_INFO; EventInfo_Draw draws
 * them). On entry the career's mode, the event's index in it and among the eighty are
 * kept (gCareerMode, 0x03006488, gEventIndex (0x03006484), gEventNumber (0x0300648C)).
 * A on a drag or drift event opens SCREEN_MINI_GAME_RULES with its game (RULES_DRAG or
 * RULES_DRIFT); on a circuit event it sets the race up (Career_TranslateMode,
 * Race_SetUpFromContext) and asks for SCREEN_AFTER_EVENT with EXIT_TO_RACE, returning
 * 1. B goes back. */
s32 EventInfo_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->rulesFromEvent = 0;
        gCareerMode = gContext->gameMode;
        gEventIndex = gContext->eventIndex;
        gEventNumber = sModeEvents[gCareerMode][MODE_FIRST_EVENT] + gEventIndex;
    }
    EventInfo_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        if (gCareerMode <= CAREER_DRIFT)
        {
            if (gCareerMode == CAREER_DRAG)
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
            Career_TranslateMode();
            Race_SetUpFromContext();
            gExitCode = EXIT_TO_RACE;
            gContext->requestedScreen = SCREEN_AFTER_EVENT;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            return 1;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

#define TEXT(id)            Text_ResolveString(gLanguage, (id))
#define VALUE_COLOUR        COLOUR_GOLD
#define LINE_HEIGHT         12

/* rom:0x12513C -- an event's details drawn (EVENT INFO): the car, the
 * event's kind (DRAG, DRIFT, or for a circuit event its type and LEVEL),
 * its name, then its direction, opponents, laps (not for a drag) and
 * traffic from sEventRecords, each a label then its value. The random
 * race's details (race_random.c's RandomRace_Draw) are the same screen for
 * the context's settings. */
s32 EventInfo_Draw(struct World *world)
{
    char text[52];
    s32 x = 0x6C;
    s32 y;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_EVENTINFO);
    FrontEnd_DrawHints(world, HINTS_MENU);
    Text_DrawStyled(STYLE_SMALL, TEXT_YOUR_CAR, 0x10, 0x18, ALIGN_LEFT, 0);
    {
        s32 width = Text_Width(&sSmallStyle, TEXT(TEXT_YOUR_CAR));

        Text_DrawStyled(STYLE_SMALL, sCarMenuNames[gCurrentCar].name, width + 0x18, 0x18,
                        ALIGN_LEFT, COLOUR_RED);
    }
    y = 0x28;
    Text_DrawStyled(STYLE_SMALL, TEXT_EVENT, 0x68, y, ALIGN_RIGHT, 0);
    if (gCareerMode == CAREER_DRAG)
        Text_DrawStyled(STYLE_SMALL, TEXT_DRAG, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
    else if (gCareerMode == CAREER_DRIFT)
        Text_DrawStyled(STYLE_SMALL, TEXT_DRIFT, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
    else
    {
        gEventNumber = sModeEvents[gCareerMode][MODE_FIRST_EVENT] + gEventIndex;
        switch (sEventRecords[gEventNumber][EVENT_TYPE])
        {
        case EVENT_TYPE_TIME_TRIAL:
            Text_DrawStyled(STYLE_SMALL, TEXT_TIMETRIAL, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case EVENT_TYPE_CIRCUIT:
            Text_DrawStyled(STYLE_SMALL, TEXT_CIRCUIT, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        case EVENT_TYPE_LAP_KO:
            Text_DrawStyled(STYLE_SMALL, TEXT_LAP_KO, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
            break;
        }
        y += LINE_HEIGHT;
        Text_DrawStyled(STYLE_SMALL, sLevelTexts[gCareerMode - CAREER_LEVEL_1], x + 4, y,
                        ALIGN_LEFT, VALUE_COLOUR);
    }
    y += LINE_HEIGHT;
    Text_DrawStyled(STYLE_SMALL, sCareerEventLists[gCareerMode].events[gEventIndex].name, x + 4,
                    y,
                    ALIGN_LEFT, VALUE_COLOUR);
    y += 2 * LINE_HEIGHT;
    Text_DrawStyled(STYLE_SMALL, TEXT_DIRECTION, x - 4, y, ALIGN_RIGHT, 0);
    Text_DrawStyled(STYLE_SMALL, sDirectionTexts[sEventRecords[gEventNumber][EVENT_DIRECTION]],
                    x + 4, y,
                    ALIGN_LEFT, VALUE_COLOUR);
    y += LINE_HEIGHT;
    Text_DrawStyled(STYLE_SMALL, TEXT_OPPONENTS, x - 4, y, ALIGN_RIGHT, 0);
    Text_FormatNumber(sEventRecords[gEventNumber][EVENT_OPPONENTS], text);
    Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
    y += LINE_HEIGHT;
    if (gCareerMode != CAREER_DRAG)
    {
        Text_DrawStyled(STYLE_SMALL, TEXT_NUM_LAPS, x - 4, y, ALIGN_RIGHT, 0);
        Text_FormatNumber(sEventRecords[gEventNumber][EVENT_LAPS], text);
        Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT, VALUE_COLOUR);
        y += LINE_HEIGHT;
    }
    Text_DrawStyled(STYLE_SMALL, TEXT_TRAFFIC, x - 4, y, ALIGN_RIGHT, 0);
    Text_DrawStyled(STYLE_SMALL, sTrafficTexts[sEventRecords[gEventNumber][EVENT_TRAFFIC]], x + 4,
                    y,
                    ALIGN_LEFT, VALUE_COLOUR);
    return 0;
}

/* The rows of the choice after an event. */
enum
{
    AFTER_EVENT_ROW_RACE,
    AFTER_EVENT_ROW_CHALLENGE,
    AFTER_EVENT_ROW_MAIN_MENU
};

#define AFTER_RACE_ROWS     3

/* rom:0x125420 -- the frame of the menu after a career event (front_end_menus.c's
 * ChallengeChoice_Draw draws it): A on RESTART sets the same race up again
 * (Career_TranslateMode, Race_SetUpFromContext) and asks for SCREEN_AFTER_EVENT with
 * EXIT_TO_RACE, returning 1; on NEW EVENT opens UNDERGROUND CHALLENGE
 * (SCREEN_CHALLENGE); on QUIT opens SCREEN_MAIN_MENU. B does nothing; up and down move
 * over the three rows. */
s32 ChallengeChoice_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    ChallengeChoice_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        switch (gContext->menuCursor)
        {
        case AFTER_EVENT_ROW_RACE:
            Career_TranslateMode();
            Race_SetUpFromContext();
            gExitCode = EXIT_TO_RACE;
            gContext->requestedScreen = SCREEN_AFTER_EVENT;
            return 1;
        case AFTER_EVENT_ROW_CHALLENGE:
            FrontEnd_GoToScreen(SCREEN_CHALLENGE);
            break;
        case AFTER_EVENT_ROW_MAIN_MENU:
            FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
            break;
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
        if (gContext->menuCursor > AFTER_RACE_ROWS - 1)
            gContext->menuCursor = AFTER_RACE_ROWS - 1;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}
