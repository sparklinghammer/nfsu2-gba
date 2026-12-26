/* rom:0x10CCAC..0x10D220 -- the name entry's state, the profile's name typed on a
 * keyboard (specs/NFSU2_MODEL_FORMAT.md, section 8dw: the name entry's state's opener
 * and runner; the runner is also SCREEN_NAME_ENTRY's handler).
 *
 * The keyboard has four rows of ten keys: 1 to 9 and 0, then A to Z and ". , ! :", and
 * a last row of three wide keys: DELETE (columns 0 to 2), a space (3 to 6) and END (7
 * to 9). The cursor is the program state's cursorColumn (column) and cursorRow (row);
 * step counts the letters typed, at most 8, into the profile's name at gProfileName
 * (0x03005530) through the context's nameTyped. The name found there is kept at the
 * context's keptName and put back when B leaves an empty name. The letters are drawn at
 * (125, 24), ten pixels apart, and the cursor's box from (40, 40), sixteen pixels a
 * key. Readings by the code. */
#include "global.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "game_state.h"
#include "pictures.h"
#include "save.h"
#include "text.h"
#include "sound.h"
#include "text_ids.h"

#define NAME_BYTES      9       /* eight letters and their end */
#define NAME_LETTERS    8
#define KEY_COLUMNS     10
#define KEY_ROWS        5
#define LAST_ROW        4       /* three wide keys */
#define KEY_DELETE      40
#define KEY_END         42
#define PICTURE_WIDE_FRAME  23  /* the cursor's frame around a wide key, */
#define PICTURE_KEY_FRAME   24  /* and around a letter */

#define SOUND_TYPE      14

/* The three public inline functions below are inlined where they are used
 * and, being public, also compiled at the end of the file (NameEntry_WideKey,
 * rom:0x10D150, 0x10D170 and 0x10D1B8), after NameEntry_UnusedClose. */

/* rom:0x10D150 -- the wide key of the last row under the cursor's column:
 * 0 (columns 0 to 2), 1 (3 to 6) or 2 (7 to 9). */
inline s32 NameEntry_WideKey(void)
{
    if (gState.cursorColumn <= 2)
        return 0;
    if (gState.cursorColumn <= 6)
        return 1;
    return 2;
}

/* rom:0x10D170 -- the eight letters typed drawn from (125, 24), ten pixels
 * apart. */
inline void NameEntry_DrawName(void)
{
    u8 letter[2];
    s32 i;

    for (i = 0; i < NAME_LETTERS; i++)
    {
        letter[0] = gContext->nameTyped[i];
        letter[1] = 0;
        Text_DrawLine(STYLE_SMALL, (u32)letter, 125 + i * 10, 24, ALIGN_CENTRE, 0);
    }
}

/* rom:0x10D1B8 -- the screen's title string (0xD9 when the context's keyboardMode
 * is set, 0xAB otherwise) and the buttons' hints (20 once a letter is typed
 * or when Profile_Exists holds, 16 otherwise). */
inline s32 NameEntry_DrawTitle(struct World *world)
{
    ShownPage_CopyImage(gPictureBuffer);
    if (gContext->keyboardMode != 0)
        FrontEnd_DrawString(world, TEXT_HOMETOWN);
    else
        FrontEnd_DrawString(world, TEXT_ENTER_NAME);
    if (!Profile_Exists() && gState.step == 0)
        FrontEnd_DrawHints(world, HINT_SELECT);
    else
        FrontEnd_DrawHints(world, HINTS_MENU);
    return 0;
}

/* rom:0x10CCAC -- the name entry's state's opener: the cursor and the letters cleared, the
 * profile's name kept at the context's keptName and cleared. */
s32 NameEntry_Open(struct World *world)
{
    s32 i;

    gExitCode = 0;
    gScreenFade = FADE_IN;
    gState.step = 0;
    gState.unusedAfterStep = 0;
    gState.drawnColumn = 0;
    gState.drawnRow = 0;
    gState.cursorColumn = 0;
    gState.cursorRow = 0;
    gContext->nameBackup = gContext->keptName;
    gContext->nameTyped = gProfileName;
    for (i = 0; i < NAME_BYTES; i++)
    {
        gContext->nameBackup[i] = gContext->nameTyped[i];
        gContext->nameTyped[i] = 0;
    }
    return 1;
}

/* rom:0x10CD30 -- a frame of the keyboard: the cursor moved (on the last
 * row left and right go from one wide key to the next), A types the key
 * under the cursor (START types END), B deletes a letter or, with none,
 * puts the kept name back and leaves; the letters and the cursor drawn.
 * 0 when the name is done (END with a letter typed) or left, 1 otherwise. */
s32 NameEntry_Frame(struct World *world)
{
    s32 key;

    if (gKeysPressed & BUTTON_UP)
    {
        Sound_PlayEvent(SOUND_MOVE, 1);
        gState.cursorRow--;
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        Sound_PlayEvent(SOUND_MOVE, 1);
        gState.cursorRow++;
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        Sound_PlayEvent(SOUND_MOVE, 1);
        if (gState.cursorRow == LAST_ROW)
        {
            if (gState.cursorColumn <= 2)
                gState.cursorColumn = 9;
            else if (gState.cursorColumn <= 6)
                gState.cursorColumn = 2;
            else
                gState.cursorColumn = 6;
        }
        else
            gState.cursorColumn--;
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        Sound_PlayEvent(SOUND_MOVE, 1);
        if (gState.cursorRow == LAST_ROW)
        {
            if (gState.cursorColumn <= 2)
                gState.cursorColumn = 6;
            else if (gState.cursorColumn <= 6)
                gState.cursorColumn = 9;
            else
                gState.cursorColumn = 2;
        }
        else
            gState.cursorColumn++;
    }
    if (gState.cursorColumn < 0)
        gState.cursorColumn += KEY_COLUMNS;
    else if (gState.cursorColumn > KEY_COLUMNS - 1)
        gState.cursorColumn -= KEY_COLUMNS;
    if (gState.cursorRow < 0)
        gState.cursorRow += KEY_ROWS;
    else if (gState.cursorRow > KEY_ROWS - 1)
        gState.cursorRow -= KEY_ROWS;

    if (gKeysPressed & (BUTTON_A | BUTTON_START))
    {
        key = gState.cursorColumn + gState.cursorRow * KEY_COLUMNS;
        if (gKeysPressed & BUTTON_START)
            key = KEY_END;
        if (gState.cursorRow == LAST_ROW)
            key = NameEntry_WideKey() + gState.cursorRow * KEY_COLUMNS;
        if (key == KEY_DELETE)
        {
            if (gState.step > 0)
            {
                gState.step--;
                Sound_PlayEvent(SOUND_BACK, 1);
            }
            gContext->nameTyped[gState.step] = 0;
        }
        else if (key == KEY_END)
        {
            if (gContext->nameTyped[0] != 0)
                return 0;
            Sound_PlayEvent(SOUND_BACK, 1);
        }
        else
        {
            if (gState.step < NAME_LETTERS)
            {
                if (key <= 8)
                    key += '1';
                else if (key == 9)
                    key = '0';
                else if (key <= 35)
                    key += 'A' - 10;
                else if (key == 36)
                    key = '.';
                else if (key == 37)
                    key = ',';
                else if (key == 38)
                    key = '!';
                else if (key == 39)
                    key = ':';
                else
                    key = ' ';
                gContext->nameTyped[gState.step++] = key;
                Sound_PlayEvent(SOUND_TYPE, 1);
            }
            if (gState.step >= NAME_LETTERS)
            {
                /* the name is full: the cursor goes to END */
                gState.cursorColumn = 9;
                gState.cursorRow = LAST_ROW;
            }
        }
    }
    else if (gKeysPressed & BUTTON_B)
    {
        if (gState.step > 0)
        {
            gState.step--;
            Sound_PlayEvent(SOUND_BACK, 1);
        }
        else if (Profile_Exists())
        {
            s32 j;

            for (j = 0; j < NAME_BYTES; j++)
                gProfileName[j] = gContext->keptName[j];
            Sound_PlayEvent(SOUND_BACK, 1);
            return 0;
        }
        gContext->nameTyped[gState.step] = 0;
    }

    NameEntry_DrawName();
    gState.drawnColumn = gState.cursorColumn;
    gState.drawnRow = gState.cursorRow;
    if (gState.drawnRow == LAST_ROW)
        Pages_Blit2Picture(world, PICTURE_WIDE_FRAME, NameEntry_WideKey() * 53 + 40,
                           gState.drawnRow * 16 + 40);
    else
        Pages_Blit2Picture(world, PICTURE_KEY_FRAME, gState.drawnColumn * 16 + 40,
                           gState.drawnRow * 16 + 40);
    return 1;
}

/* rom:0x10D064 -- the name entry's state's frame (and SCREEN_NAME_ENTRY's handler): the
 * title string (0xD9 when the context's keyboardMode is set, 0xAB otherwise),
 * the buttons' hints (20 once a letter is typed or when Profile_Exists holds,
 * 16 otherwise) and the keyboard. When the keyboard is done: without
 * Profile_Exists, the main menu is asked for with EXIT_TO_GARAGE; with it,
 * the front end goes back a screen and the save is written. */
s32 NameEntry_Run(struct World *world)
{
    s32 back;

    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    NameEntry_DrawTitle(world);
    if (NameEntry_Frame(world) == 0)
    {
        back = Profile_Exists();
        if (back == 0)
        {
            Sound_PlayEvent(SOUND_TYPE, 1);
            NameEntry_DoneHook();
            gContext->requestedScreen = back;
            gExitCode = EXIT_TO_GARAGE;
            gContext->garageMode = back;
            return 1;
        }
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_TYPE, 1);
        NameEntry_DoneHook();
        Save_Write();
    }
    return 0;
}

/* rom:0x10D144 -- Screen_Close on the screen (no caller or pointer found
 * in the cartridge). */
void NameEntry_UnusedClose(struct World *world)
{
    Screen_Close(world);
}
