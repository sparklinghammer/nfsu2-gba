/* rom:0x123CB0..0x124350 -- two of the front end's setting screens.
 *
 * AgeScreen_Draw draws the age screen (SCREEN_AGE, opened from EDIT LICENSE,
 * which nothing opens; the age is not in the save either): one row, the age
 * kept in the context's menu rows at rows, and the hints for a profile being
 * made or edited. AgeScreen_Run,
 * which comes first, is its frame. EventEditor_Run is the race-event editor's
 * frame: nine of the eighteen fields of the race-event schema (sEventFields,
 * 0x0878D164, specs/NFSU2_TEXT_AND_EVENTS.md sections 2 and 3) on screen,
 * their values in gSettings, and EventEditor_Draw draws them. Readings by the
 * code; the age screen's title is EDIT AGE, the editor's TUNING MENU. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "game_state.h"
#include "save.h"
#include "screens.h"
#include "pictures.h"
#include "sound.h"
#include "text.h"
#include "link_exchange.h"
#include "race.h"
#include "text_ids.h"
#include "menu_common.h"

s32 AgeScreen_Draw(struct World *world);

/* The setting under the cursor. */
#define CURSOR_SETTING      gContext->menu.settings.rows[gContext->menuCursor]

#define VALUE_OFFSET        100
#define AGE_LOWEST          1
#define AGE_HIGHEST         120

/* Whether the age is to be saved: yes, changed or not. The second answer
 * is TRUE as the first is, so the comparison decides nothing; the
 * cartridge still loads the two ages, then tests a register it has just
 * set to 1 (movs r0, #1; cmp r0, #0; beq).
 * matching: an inline function with two returns and a result narrower
 * than a register. That result is a byte register, set through a wider
 * view of it; jump.c's fold of a flag set and tested at once wants a
 * plain register, so the two arms last until the jump pass after reload
 * joins them, when the loads can no longer be deleted. A flag variable,
 * or a result of a register's width, is folded and the loads go. */
static inline bool8 AgeScreen_HasChanged(void)
{
    if (gContext->age != gContext->ageBackup)
        return TRUE;
    return TRUE;
}

/* rom:0x123CB0 -- the age screen's frame (SCREEN_AGE, opened from EDIT
 * LICENSE or while a profile is made): left and right turn the age round
 * 1..120. While the profile is being made (Profile_Exists false), A goes on
 * to the home town on the name entry's state's keyboard; otherwise A keeps the age,
 * writes the save outside a link game and goes back, and B puts the age
 * back and goes back (or, while a race's end is set, puts the cursor on
 * row 0 and sets that end to RACE_END_OPTIONS). */
s32 AgeScreen_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->menuCursor = 0;
        gContext->ageBackup = gContext->age;
        gContext->menu.settings.rows[0].label = TEXT_AGE;
        gContext->menu.settings.rows[0].value = AGE_LOWEST;
        gContext->menu.settings.rows[0].maximum = AGE_HIGHEST;
        gContext->menu.settings.rows[0].shown = gContext->age;
        gContext->menu.settings.rows[0].isList = FALSE;
        gContext->menu.settings.rows[0].kind = 0;
    }
    AgeScreen_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        if (!Profile_Exists())
        {
            gContext->keyboardMode = TOWN_BY_KEYBOARD;
            NameEntry_Open(world);
            FrontEnd_GoToScreen(SCREEN_NAME_ENTRY);
        }
        else
        {
            if (AgeScreen_HasChanged())
                if (gLinkMode == LINK_NONE)
                    Save_Write();
            if (gRaceEnd != RACE_END_NONE)
            {
                gContext->menuCursor = 0;
                gRaceEnd = RACE_END_OPTIONS;
            }
            else
                FrontEnd_GoBack();
        }
    }
    if ((gKeysPressed & BUTTON_B) && Profile_Exists())
    {
        gContext->age = gContext->ageBackup;
        if (gRaceEnd != RACE_END_NONE)
        {
            gContext->menuCursor = 0;
            gRaceEnd = RACE_END_OPTIONS;
        }
        else
            FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        if (CURSOR_SETTING.shown == CURSOR_SETTING.value)
            CURSOR_SETTING.shown = CURSOR_SETTING.maximum;
        else
            CURSOR_SETTING.shown--;
        gContext->age = gContext->menu.settings.rows[0].shown;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        if (CURSOR_SETTING.shown == CURSOR_SETTING.maximum)
            CURSOR_SETTING.shown = CURSOR_SETTING.value;
        else
            CURSOR_SETTING.shown++;
        gContext->age = gContext->menu.settings.rows[0].shown;
        Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}

/* rom:0x123F04 -- the age screen drawn: its title, its row (the label, and
 * the value: a text when the row is a list, a number otherwise) and the
 * hints (those for a profile being made, or for one edited, Profile_Exists
 * telling which). The row's index is a variable, as in a drawer of several
 * rows. */
s32 AgeScreen_Draw(struct World *world)
{
    char text[52];
    s32 i = 0;
    s32 x = MENU_X;
    s32 y = MENU_Y;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_EDIT_AGE);
    Text_DrawStyled(STYLE_LARGE, gContext->menu.settings.rows[i].label, x, y, ALIGN_LEFT,
                    gContext->menuCursor == i ? COLOUR_LIT : COLOUR_ROW);
    if (gContext->menu.settings.rows[i].isList)
        Text_DrawStyled(STYLE_LARGE, gContext->menu.settings.rows[i].shown, x + VALUE_OFFSET, y,
                        ALIGN_LEFT, COLOUR_ROW);
    else
    {
        Text_FormatNumber(gContext->menu.settings.rows[i].shown, text);
        Text_DrawStyled(STYLE_LARGE, (u32)text, x + VALUE_OFFSET, y, ALIGN_LEFT, COLOUR_ROW);
    }
    if (Profile_Exists())
        FrontEnd_DrawHints(world, HINTS_CHANGES);
    else
        FrontEnd_DrawHints(world, HINT_OK);
    return 0;
}

s32 EventEditor_Draw(struct World *world, s8 top, s8 bottom);

#define EVENT_FIELDS        18
#define EDITOR_ROWS         9               /* the rows on screen */
#define FIELD_X             130
#define FIELD_Y             28
#define FIELD_HEIGHT        12
#define COLOUR_FIXED        COLOUR_GOLD
#define COLOUR_CHANGEABLE   COLOUR_GREEN

/* The text of field `field`'s value 0, reached from the first field's
 * word: the cartridge adds the word's offset (+0x18) to the table before
 * the field's, where sEventFields[field].firstWord adds it after (and
 * shares the field's address with its other reads). */
static inline u16 Field_FirstWord(s32 field)
{
    return (&sEventFields->firstWord)[field * (sizeof(struct EventField) / sizeof(u16))];
}

/* rom:0x123FE0 -- the race-event editor's frame: nine of the eighteen
 * fields on screen, from the context's menuRowCount (the first) to its editorBottom
 * (the end); up and down move the cursor, the window scrolling at its
 * ends; left and right turn a changeable field's value round its range;
 * A or B goes back. */
s32 EventEditor_Run(struct World *world)
{
    s8 top;
    s8 bottom;

    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        top = 0;
        bottom = EDITOR_ROWS;
    }
    else
    {
        top = gContext->menuRowCount;
        bottom = gContext->editorBottom;
    }
    EventEditor_Draw(world, top, bottom);
    if (gKeysPressed & BUTTON_A)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor == 0)
        {
            if (top > 0)
            {
                top--;
                bottom--;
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
        if (gContext->menuCursor == EDITOR_ROWS - 1)
        {
            if (bottom < EVENT_FIELDS)
            {
                top++;
                bottom++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        if (sEventFields[gContext->menuCursor + top].changeable)
        {
            u8 field = top + gContext->menuCursor;

            if (gSettings[field] == sEventFields[field].minimum)
                gSettings[field] = sEventFields[field].maximum;
            else
                gSettings[field]--;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        if (sEventFields[gContext->menuCursor + top].changeable)
        {
            u8 field = top + gContext->menuCursor;

            if (gSettings[field] == sEventFields[field].maximum)
                gSettings[field] = sEventFields[field].minimum;
            else
                gSettings[field]++;
            Sound_PlayEvent(SOUND_ACCEPT, 1);
        }
    }
    gContext->menuRowCount = top;
    gContext->editorBottom = bottom;
    return 0;
}

/* rom:0x124218 -- the race-event editor drawn: the fields from top to
 * bottom, each with its name (the cursor's blinking) and its value (a text
 * when the field has words, a number otherwise; brighter when it can be
 * changed). */
s32 EventEditor_Draw(struct World *world, s8 top, s8 bottom)
{
    char text[52];
    s32 x = FIELD_X;
    s32 y = FIELD_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_TUNINGMENU);
    for (i = top; i < bottom; i++)
    {
        s32 colour;

        if (gContext->menuCursor + top == i)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        Text_DrawStyled(STYLE_SMALL, (u32)sEventFields[i].name, x, y, ALIGN_RIGHT, colour);
        if (sEventFields[i].hasWords)
            Text_DrawStyled(STYLE_SMALL, Field_FirstWord(i) + gSettings[i], x + 4, y, ALIGN_LEFT,
                            sEventFields[i].changeable ? COLOUR_CHANGEABLE : COLOUR_FIXED);
        else
        {
            Text_FormatNumber(gSettings[i], text);
            Text_DrawStyled(STYLE_SMALL, (u32)text, x + 4, y, ALIGN_LEFT,
                            sEventFields[i].changeable ? COLOUR_CHANGEABLE : COLOUR_FIXED);
        }
        y += FIELD_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINT_ONLY_BACK);
    return 0;
}
