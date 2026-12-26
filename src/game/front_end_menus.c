/* rom:0x1271F8..0x127AB4 -- the front end's small screens: the players
 * ready in the link lobby, the lists of the race, language, pause and
 * profile menus, the race settings kept for a race, the screen titles, the
 * link error screen, a few pictures, numbers and an event slot's test.
 *
 * A list screen draws its background, its title (a string id, through
 * FrontEnd_DrawString) and its rows from a table of string ids, 18 pixels
 * apart from (36, 28); the row under the context's menuCursor
 * blinks, drawn in colour 0 for five frames of every eight and in colour 8
 * otherwise, like the others. Some screens draw their title in place
 * (DrawTitle, include/front_end.h). The race settings are the eighteen menu
 * rows of 16 bytes at the context's menu (specs/NFSU2_TEXT_AND_EVENTS.md
 * section 7b), flattened into gSettings (0x03006430) (section 6).
 *
 * FrontEnd_RequestScreen and FrontEnd_UnusedEmpty hide in padding the listing took for data;
 * they are written here at their place. Readings by the code. */
#include "global.h"
#include "link.h"
#include "front_end.h"
#include "world.h"
#include "pictures.h"
#include "screens.h"
#include "sound.h"
#include "text.h"
#include "game_state.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"

extern const char sPlaceholderText[];       /* "Placeholder" */

void LinkError_Draw(struct World *world);

#define SETTING_TRAFFIC 12
#define SETTING_DIFFICULTY 14
#define READY_FLAG      2           /* a record's flag: the player is ready */

/* A row's colour: the row under the cursor blinks. */
#define ROW_COLOUR(row) \
    ((row) == gContext->menuCursor ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW) : COLOUR_ROW)

/* rom:0x1271F8 -- MULTIPLAYER: each ready player's name and READY. */
void MultiplayerScreen_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 hints = HINT_BACK;  /* matching: a variable, so the halfword argument is converted before
                               the call */
    s32 i;
    char name[9];

    ShownPage_CopyImage(gPictureBuffer);
    DrawTitle(TEXT_MULTIPLAYER);
    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        struct LinkRecord *player = &gLinkPlayers[i];

        if (player->u.f.flags & READY_FLAG)
        {
            s32 j;

            for (j = 0; j < 8; j++)
                name[j] = gPlayerNames[i][j];
            name[j] = 0;
            Text_DrawStyled(STYLE_LARGE, (u32)name, x, y, ALIGN_LEFT, 0);
            Text_DrawStyled(STYLE_LARGE, TEXT_READY, x + 112, y, ALIGN_LEFT, 0);
        }
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, hints);
}

/* rom:0x127308 -- Screen_Close on the screen. Nothing calls it. */
void FrontEnd_UnusedCloseScreen(struct World *world)
{
    Screen_Close(world);
}

/* rom:0x127314 -- RACE NOW: random race, custom race. */
s32 RaceNow_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_RACENOW);
    for (i = 0; i < 2; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sRaceNowRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(2, 0);
    return 0;
}

/* rom:0x1273A8 -- the race modes: six, or two in a link session. */
s32 RaceType_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 last = 5;
    s32 i;

    if (gLinkMode != LINK_NONE)
        last = 1;
    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_RACENOW);
    for (i = 0; i <= last; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sRaceModeRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(last + 1, 0);
    return 0;
}

/* rom:0x127460 -- SELECT LANGUAGE: the four languages. */
s32 SelectLanguage_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_SELECT_LANGUAGE);
    for (i = 0; i < 4; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sLanguageRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(4, 0);
    return 0;
}

/* rom:0x1274F4 -- CREDITS over a placeholder line. */
s32 CreditsMenu_Draw(struct World *world)
{
    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_CREDITS);
    Text_DrawStyled(STYLE_LARGE, (u32)sPlaceholderText, MENU_X, MENU_Y, ALIGN_LEFT, 0);
    FrontEnd_DrawHints(world, HINT_ONLY_BACK);
    return 0;
}

/* rom:0x127538 -- the menu rows' values kept for the race, word 0 set. */
void Settings_Snapshot(void)
{
    s32 i;

    for (i = 0; i < MENU_ROW_COUNT; i++)
        gSettings[i] = gContext->menu.rows[i].value;
    gSettings[0] = 1;
}

/* rom:0x12756C -- the traffic and the difficulty taken from the kept
 * values, when word 0 is clear. */
void Settings_Apply(void)
{
    if (gSettings[0] == 0)
    {
        gRaceTraffic = gSettings[SETTING_TRAFFIC];
        gDifficulty = gSettings[SETTING_DIFFICULTY];
    }
}

/* rom:0x127590 -- UNDERGROUND CHALLENGE: restart, new event, quit. */
s32 ChallengeChoice_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_UCHALLENGE);
    for (i = 0; i < 3; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sMenuRowTexts[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINT_SELECT);
    return 0;
}

/* rom:0x127618 -- PAUSED. */
s32 Pause_DrawTitle(struct World *world)
{
    s32 zero = 0;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_PAUSED);
    Text_DrawStyled(STYLE_LARGE, TEXT_PAUSED, MENU_X, 46, zero, zero);
    return 0;
}

/* rom:0x127654 -- answers 0 and draws nothing. */
s32 PauseRows_Draw(struct World *world)
{
    return 0;
}

/* rom:0x127658 -- PROFILE: view profile, player stats, high scores, options. */
s32 ProfileMenu_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_PROFILE);
    for (i = 0; i < 4; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sProfileRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(4, 0);
    return 0;
}

/* rom:0x1276EC -- a screen's frame: A opens the name entry (SCREEN_NAME_ENTRY), B goes back. */
s32 ViewProfile_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    ViewProfile_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        gContext->keyboardMode = 0;
        NameEntry_Open(world);
        FrontEnd_GoToScreen(SCREEN_NAME_ENTRY);
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

/* rom:0x127764 -- EDIT LICENSE: name, age, home town. */
s32 EditLicense_Draw(struct World *world)
{
    s32 x = MENU_X;
    s32 y = MENU_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_EDIT_LICENSE);
    for (i = 0; i < 3; i++)
    {
        s32 colour = ROW_COLOUR(i);

        Text_DrawStyled(STYLE_LARGE, sEditLicenseRows[i], x, y, ALIGN_LEFT, colour);
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(3, 0);
    return 0;
}

/* rom:0x1277F4 -- hidden in the listing's padding: the screen to open next.
 * Nothing calls it. */
void FrontEnd_RequestScreen(u8 screen)
{
    gContext->requestedScreen = screen;
}

/* rom:0x127808 -- a screen's title, a string id at (20, 3). */
void FrontEnd_DrawString(struct World *world, u32 string)
{
    DrawTitle(string);
}

/* rom:0x12784C and 0x127880 -- a picture, lit or not, at (x, y). */
void FrontEnd_DrawUpArrow(struct World *world, u16 x, u16 y, s32 unused, u8 lit)
{
    if (lit)
        Picture_DrawWithFlags(world, PICTURE_UP_LIT, x, y);
    else
        Picture_DrawWithFlags(world, PICTURE_UP, x, y);
}

void FrontEnd_DrawDownArrow(struct World *world, u16 x, u16 y, s32 unused, u8 lit)
{
    if (lit)
        Picture_DrawWithFlags(world, PICTURE_DOWN_LIT, x, y);
    else
        Picture_DrawWithFlags(world, PICTURE_DOWN, x, y);
}

/* rom:0x1278B4 and 0x1278FC -- an arrow, large or small, lit or not, at (x, y). */
void FrontEnd_DrawLeftArrow(struct World *world, u16 x, u16 y, u8 large, u8 lit)
{
    if (lit)
        Picture_DrawWithFlags(world, large ? PICTURE_LEFT_LIT : PICTURE_SMALL_LEFT_LIT, x, y);
    else
        Picture_DrawWithFlags(world, large ? PICTURE_LEFT : PICTURE_SMALL_LEFT, x, y);
}

void FrontEnd_DrawRightArrow(struct World *world, u16 x, u16 y, u8 large, u8 lit)
{
    if (lit)
        Picture_DrawWithFlags(world, large ? PICTURE_RIGHT_LIT : PICTURE_SMALL_RIGHT_LIT, x, y);
    else
        Picture_DrawWithFlags(world, large ? PICTURE_RIGHT : PICTURE_SMALL_RIGHT, x, y);
}

/* rom:0x127944 -- a number at the bottom left. Nothing calls it. */
void FrontEnd_DrawCornerNumber(s32 value)
{
    char text[20];

    Text_FormatNumber(value, text);
    Text_DrawStyled(STYLE_SMALL, (u32)text, 8, 150, ALIGN_LEFT, 0);
}

/* rom:0x127968 -- the link error screen's frame: A leaves to the title. */
s32 LinkError_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        Sound_StopAll();
    }
    LinkError_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Lobby_LeaveSession();
        FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
        Context_ResetStack();
        Sound_PlayEvent(SOUND_BACK, 1);
        Music_Request(MUSIC_TITLE);
    }
    return 0;
}

/* rom:0x1279C8 -- MULTIPLAYER over the advice to check the cable. */
void LinkError_Draw(struct World *world)
{
    s32 hints = HINT_CONTINUE;   /* matching: a variable, so the halfword argument is converted
                                    before the call */

    ShownPage_CopyImage(gPictureBuffer);
    DrawTitle(TEXT_MULTIPLAYER);
    Text_DrawLegalLine(TITLE_X, 46, (const u8 *)Text_ResolveString(gLanguage, TEXT_COMMS_ERROR),
                       0, 6, TRUE, 0, TRUE);
    FrontEnd_DrawHints(world, hints);
}

/* rom:0x127A58, 0x127A5C and 0x127A60 -- nothing (the last hidden in
 * padding). Several front-end screens call the first two; nothing
 * calls the third. */
void Menu_EndDraw(s32 rows, s32 unused)
{
}

void Menu_BeginDraw(void)
{
}

void FrontEnd_UnusedEmpty(void)
{
}

/* rom:0x127A64 -- whether the challenge's event at row n is refused
 * (include/front_end.h). Nothing calls it. */
s32 Challenge_IsEventRefused(s32 n)
{
    return EventSlotLocked(n);
}
