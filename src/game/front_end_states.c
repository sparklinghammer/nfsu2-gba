/* rom:0x11DB7C.. -- the front end's states: the frame of a mini-game's pause, a
 * screen's palette bank, the row of the mini-games' record tables, the
 * two-row screen of that pause, the openings of the front end's three states,
 * and the front end's frame (FrontEnd_Run). Readings by the code. */
#include "global.h"
#include "message_box.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "link.h"
#include "palette.h"
#include "pictures.h"
#include "save.h"
#include "sound.h"
#include "text.h"
#include "cars.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"
#include "routine_tables.h"

s32 TwoRows_Draw(struct World *world);
/* matching: declared without its parameters and defined in the old style
 * below: the main menu's frame passes its flag as an int, unconverted,
 * and the drawer narrows it to a byte on entry, as the cartridge does. */
s32 MainMenu_Draw();

/* The main menu's rows. */
enum
{
    MAIN_ROW_RACE_NOW,
    MAIN_ROW_UNDERGROUND,
    MAIN_ROW_MINI_GAMES,
    MAIN_ROW_GARAGE,
    MAIN_ROW_PROFILE,
    MAIN_ROW_MULTIPLAYER,
    MAIN_ROW_TUNING_MENU
};

#define MENU_ROWS       6       /* rows the main menu shows at once */
#define ARROW_UP_Y      0x1C
#define ARROW_DOWN_Y    0x76
#define ROW_X           0x24
#define FIRST_ROW_Y     0x1C

/* matching: rows of halfwords, struct ScreenInfo's first three (game_state.h). */
extern const u16 sScreenTable[SCREEN_COUNT][4];

#define SCREEN_BACKGROUND 0
#define SCREEN_BANK     1
#define SCREEN_GROUP    2

/* A value of the shown screen's row. */
#define SHOWN_SCREEN(column) (sScreenTable[gContext->currentScreen][column])

/* A row's colour: the row under the cursor blinks. */
#define ROW_COLOUR(row) \
    ((row) == gContext->menuCursor ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW) : COLOUR_ROW)

/* The same in a list scrolled by `scroll` rows. */
#define SCROLLED_ROW_COLOUR(row, scroll) \
    (gContext->menuCursor + (scroll) == (row) ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW) \
                                               : COLOUR_ROW)

/* rom:0x11DB7C -- a mini-game's pause: its two rows (TwoRows_Draw);
 * A on the first row goes back, on the second asks (QUIT: ARE YOU SURE?) and
 * then leaves the career (EXIT_QUIT) or the challenge's list, two
 * screens back: the score is lost and nothing is saved; B and Start go back;
 * up and down move the cursor between the two rows. */
s32 MiniGamePause_Run(struct World *world)
{
    Keys_PickOne();
    gContext->miniGameResumed = 1;
    if (gExitCode != 0 && gScreenFade == 0)
        Career_ShowResults();
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    TwoRows_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        switch (gContext->menuCursor)
        {
        case PAUSE_ROW_CONTINUE:
            FrontEnd_GoBack();
            break;
        case PAUSE_ROW_QUIT:
            if (CONFIRM(TEXT_QUIT_SURE, -1))
            {
                if (gContext->careerRace == 1)
                {
                    gExitCode = 2;
                    gScreenFade = FADE_OUT;
                }
                else
                {
                    if (gContext->challengeEvent == 1)
                    {
                        gContext->challengeEvent = 0;
                        gContext->careerRace = 1;
                    }
                    gContext->stackDepth -= 2;
                    FrontEnd_GoBack();
                }
            }
            break;
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_CANCEL, 1);
    }
    if (gKeysPressed & BUTTON_START)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        FrontEnd_GoBack();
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
        if (gContext->menuCursor > PAUSE_ROW_QUIT)
            gContext->menuCursor = PAUSE_ROW_QUIT;
        else
            Sound_PlayEvent(SOUND_MOVE, 1);
    }
    return 0;
}

/* rom:0x11DD2C -- a screen's palette: bank `bank` as its own, bank 1 as
 * the second, the second's 256 colours set up and the first loaded. */
void Screen_SetPalette(struct World *world, s32 bank)
{
    gScreenFade = FADE_IN;
    world->palettes = sPaletteBanks[bank];
    world->otherPalettes = sPaletteBanks[1];
    ObjPalette_LoadRunScaled(world->otherPalettes, 0, 0, 0, 0, 0x100);
    Palette_Load(world->palettes);
    gScreenFade = FADE_IN;
}

/* rom:0x11DD74 -- the row of the mini-games' record tables: four records
 * a row, by the mini-game the event leads to. */
s32 MiniGame_GetRecordRow(void)
{
    return gContext->miniGame >> 2;
}

/* rom:0x11DD88 -- a screen of two rows (the texts at sPauseTexts
 * (rom:0x78D500)), the row under the cursor blinking. */
s32 TwoRows_Draw(struct World *world)
{
    s32 x = ROW_X;
    s32 y = FIRST_ROW_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_PAUSED);
    for (i = 0; i <= 1; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sPauseTexts[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(2, 0);
    return 0;
}

/* rom:0x11DE1C -- state 4 opened (the menus, after the legal screen): the
 * settings kept, the shown screen's background, the stack of screens
 * emptied, the race's flags cleared, and the gearbox setting (transmission) passed
 * on to the race. */
s32 FrontEnd_OpenFirst(struct World *world)
{
    Settings_Snapshot();
    Background_Open(world, SHOWN_SCREEN(SCREEN_BACKGROUND), SHOWN_SCREEN(SCREEN_BANK),
                    SHOWN_SCREEN(SCREEN_GROUP));
    Context_ResetStack();
    gContext->frameWait = 0;
    gContext->rulesFromEvent = 0;
    gContext->titleAsLine = 0;
    gRaceControls = gContext->transmission;
    gCarTransmissions[gPlayerIndex] = gRaceControls;
    gContext->menuCursorReset = 0;
    gContext->miniGameSaving = 0;
    return 1;
}

/* rom:0x11DEC4 -- state 19 opened: the front end on the screen asked for,
 * its background, the cursor at the top; SCREEN_MAIN_MENU starts music 7. */
s32 FrontEnd_OpenScreen(struct World *world)
{
    FrontEnd_GoToScreenNow(gContext->requestedScreen);
    Background_Open(world, SHOWN_SCREEN(SCREEN_BACKGROUND), SHOWN_SCREEN(SCREEN_BANK),
                    SHOWN_SCREEN(SCREEN_GROUP));
    gContext->menuCursor = 0;
    if (gContext->currentScreen == SCREEN_MAIN_MENU)
        Music_Request(MUSIC_TITLE);
    return 1;
}

/* rom:0x11DF3C -- state 20 opened (the front end on its way back): the
 * screen asked for and its background; with a screen to go back to, the
 * cursor, window and menuEnd kept for it; on SCREEN_MAIN_MENU, the link closed and
 * the title's music. */
s32 FrontEnd_OpenBack(struct World *world)
{
    FrontEnd_GoToScreenNow(gContext->requestedScreen);
    Background_Open(world, SHOWN_SCREEN(SCREEN_BACKGROUND), SHOWN_SCREEN(SCREEN_BANK),
                    SHOWN_SCREEN(SCREEN_GROUP));
    if (gContext->stackDepth != 0)
    {
        gContext->stackDepth--;
        gContext->menuCursor = gContext->cursorStack[gContext->stackDepth];
        gContext->menuScroll = gContext->scrollStack[gContext->stackDepth];
        gContext->menuEnd = gContext->endStack[gContext->stackDepth];
    }
    if (gContext->currentScreen == SCREEN_MAIN_MENU)
    {
        if (gLinkMode)
            Lobby_LeaveSession();
        if (gContext->currentScreen == SCREEN_MAIN_MENU)
            Music_Request(MUSIC_TITLE);
    }
    return 1;
}

/* The shown screen's cursor, window and menuEnd pushed, as
 * FrontEnd_GoToScreen does, but not the screen itself. */
static inline void PushCursor(void)
{
    if (gContext->stackDepth < SCREEN_STACK)
    {
        gContext->cursorStack[gContext->stackDepth] = gContext->menuCursor;
        gContext->scrollStack[gContext->stackDepth] = gContext->menuScroll;
        gContext->endStack[gContext->stackDepth] = gContext->menuEnd;
        gContext->stackDepth++;
    }
}

/* rom:0x11E020 -- the front end's frame, run by STATE_FRONT_END_FIRST, STATE_FRONT_END
 * and STATE_FRONT_END_BACK: the link checked, the buttons ignored while a fade runs; a
 * change of screen done when the fade out ends (the cursor and window taken, the new
 * screen's picture, palette and sprites loaded unless it is the screen left); the
 * screen's frame from the table at sScreenRunners (rom:0x78D8A4); then the front end's
 * exit code acted on once the fade is over: EXIT_TO_CREDITS the credits, EXIT_TO_GARAGE
 * and EXIT_BACK_TO_GARAGE the garage, EXIT_TO_EMPTY the empty state, EXIT_TO_RACE a
 * race (MAIN_OPEN_RACE). In a link game with no exit, fifteen minutes close the link
 * and go back to the main menu. */
s32 FrontEnd_Run(struct World *world)
{
    s32 link = State_ExchangeLinkFrame();

    Keys_PickOne();
    if (gLinkMode && link <= 0)
        Lobby_Exit(link);
    Screen_NeedsRedraw();
    if (gScreenFade != 0)
        gKeysPressed = 0;
    if (gExitCode != 0 && gScreenFade == 0)
        gKeysPressed = 0;
    if (gContext->changePending && gScreenFade == 0)
    {
        gContext->changePending = 0;
        gScreenFade = FADE_IN;
        gContext->screenStarted = 0;
        gKeysPressed = 0;
        gContext->menuCursor = gContext->pendingCursor;
        gContext->menuScroll = gContext->pendingScroll;
        gContext->menuEnd = gContext->pendingEnd;
        gExitCode = 0;
        if (gContext->leftScreen != gContext->currentScreen)
        {
            Picture_Decode(world, SHOWN_SCREEN(SCREEN_BACKGROUND));
            world->palettes = sPaletteBanks[SHOWN_SCREEN(SCREEN_BANK)];
            Palette_Load(world->palettes);
            Animator_Start(&gShownScreen.sprites,
                           SHOWN_SCREEN(SCREEN_GROUP));
        }
    }
    if (sScreenRunners[gContext->changePending ? gContext->leftScreen
                                               : gContext->currentScreen](world) > 0)
        gScreenFade = FADE_OUT;
    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            Screen_Close(world);
            if (gExitCode == EXIT_TO_CREDITS)
            {
                PushCursor();
                gContext->currentScreen = SCREEN_OPTIONS;
                State_Set(STATE_CREDITS);
            }
            if (gExitCode == EXIT_TO_GARAGE)
            {
                PushCursor();
                gContext->currentScreen = SCREEN_TRACK_CHOICE;
                State_Set(STATE_GARAGE);
            }
            else if (gExitCode == EXIT_BACK_TO_GARAGE)
            {
                gContext->currentScreen = SCREEN_TRACK_CHOICE;
                State_Set(STATE_GARAGE);
            }
            else if (gExitCode == EXIT_TO_EMPTY)
            {
                State_Set(STATE_EMPTY);
            }
            else if (gExitCode == EXIT_TO_RACE)
            {
                Context_ResetStack();
                gContext->backFromRace = 1;
                gMainPhase = MAIN_OPEN_RACE;
            }
        }
    }
    else if (gLinkMode == LINK_LOBBY && gLinkFrames > LINK_TIMEOUT)
    {
        Lobby_LeaveSession();
        FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
        Context_ResetStack();
        Music_Request(MUSIC_TITLE);
    }
    return 1;
}

/* rom:0x11E32C -- SCREEN_MAIN_MENU, the main menu's frame: its list drawn
 * (MainMenu_Draw, six rows from menuScroll); A seeds the random numbers from a frame
 * counter and opens the row's screen: the races, the career (with a message the first
 * time, careerStarted), the mini-games, the garage (EXIT_TO_GARAGE), the profile, the
 * link or the event editor; up and down move the cursor, scrolling the list at its
 * ends. */
s32 MainMenu_Run(struct World *world)
{
    s32 moreRows = FALSE;

    /* matching: each arm sets the current car */
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gRaceEnd = RACE_END_NONE;
        gContext->careerRace = 0;
        gCurrentCar = gContext->savedCurrentCar;
    }
    else
    {
        gCurrentCar = gContext->savedCurrentCar;
    }
    MainMenu_Draw(world, (s8)gContext->menuScroll, (s8)gContext->menuEnd, moreRows);
    if (gKeysPressed & BUTTON_A)
    {
        Twister_Seed(gContext->randomSeed = gFramePhase * 1234);
        switch (gContext->menuCursor + gContext->menuScroll)
        {
        case MAIN_ROW_RACE_NOW:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_RACE_NOW);
            break;
        case MAIN_ROW_UNDERGROUND:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            if (gContext->careerStarted == 0)
            {
                SHOW(TEXT_UG_WELCOME, -1);
                gContext->careerStarted = 1;
                gContext->careerRace = 1;
                FrontEnd_GoToScreen(SCREEN_CHALLENGE);
                Save_Write();
            }
            else
            {
                gContext->careerRace = 1;
                FrontEnd_GoToScreen(SCREEN_CHALLENGE);
            }
            break;
        case MAIN_ROW_MINI_GAMES:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_MINI_GAMES);
            break;
        case MAIN_ROW_GARAGE:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            gContext->requestedScreen = SCREEN_MAIN_MENU;
            gExitCode = EXIT_TO_GARAGE;
            gContext->garageMode = PANEL_LIST;
            return 1;
        case MAIN_ROW_PROFILE:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_PROFILE);
            break;
        case MAIN_ROW_MULTIPLAYER:
            Sound_StopAll();
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            Lobby_Open(world);
            gLinkFrames = 0;
            FrontEnd_GoToScreen(SCREEN_LINK_SETUP);
            break;
        case MAIN_ROW_TUNING_MENU:
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            FrontEnd_GoToScreen(SCREEN_EVENT_EDITOR);
            break;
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
        if (gContext->menuCursor == MENU_ROWS - 1)
        {
            if (gContext->menuEnd <= (moreRows ? 6 : 5))
            {
                gContext->menuScroll++;
                gContext->menuEnd++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

/* rom:0x11E60C -- the main menu drawn: its title, the rows from `scroll` to
 * `last` (texts at sMainMenuRows (rom:0x78D454)), the row under the cursor
 * blinking, and the arrows above and below, lit when the list goes on that
 * way. */
s32 MainMenu_Draw(world, scroll, last, moreRows)
    struct World *world;
    s8 scroll;
    s8 last;
    u8 moreRows;
{
    s32 x = ROW_X;
    s32 y = FIRST_ROW_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_MAIN_MENU);
    FrontEnd_DrawPoints(world);
    for (i = scroll; i < last; i++)
    {
        s32 colour = SCROLLED_ROW_COLOUR(i, scroll);

        Text_DrawStyled(STYLE_LARGE, sMainMenuRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    if (moreRows)
    {
        if (scroll > 0)
            FrontEnd_DrawUpArrow(world, x - 16, ARROW_UP_Y, 1, TRUE);
        else
            FrontEnd_DrawUpArrow(world, x - 16, ARROW_UP_Y, 1, FALSE);
        if (last <= (moreRows ? 6 : 5))
            FrontEnd_DrawDownArrow(world, x - 16, ARROW_DOWN_Y, 1, TRUE);
        else
            FrontEnd_DrawDownArrow(world, x - 16, ARROW_DOWN_Y, 1, FALSE);
    }
    FrontEnd_DrawHints(world, HINT_SELECT);
    Menu_EndDraw(MENU_ROWS, 0);
    return 0;
}
