/* What the front end's screens share (front_end_lobby.c, front_end_menus.c):
 * the title of a screen, the text drawers and the screen's finishing call.
 *
 * A screen's title is a string id at (20, 3), drawn by Text_DrawLine when
 * the context's titleAsLine (+0x41C) is set and by Text_DrawStyled
 * otherwise. FrontEnd_DrawString (0x08127808) is that as a function; some
 * screens have the same code in place, which DrawTitle below gives: the
 * cartridge's compiler inlined it there. Text ids are the text table's keys
 * (reports/strings_keyed.json); the drawers take an id or a char * by the
 * 0xFFFF rule of specs/NFSU2_TEXT_AND_EVENTS.md, section 5. */
#ifndef GUARD_FRONT_END_H
#define GUARD_FRONT_END_H

#include "pictures.h"

#include "text.h"
#include "world.h"

/* A menu's rows, and the closer ones of a list. */
#define MENU_X          36
#define MENU_Y          28
#define MENU_ROW_HEIGHT 18
#define LIST_ROW_HEIGHT 12

#define NAME_BY_KEYBOARD 0              /* the context's keyboardMode: the name typed, */
#define TOWN_BY_KEYBOARD 1              /* or the home town */

/* The pictures several screens draw, by their numbers in sPictureDirectory. */
#define PICTURE_BACKGROUND  1           /* the logo over the grid, 240 x 160 */
#define PICTURE_CAR         32          /* the small car beside the points */
#define PICTURE_SELECT      38          /* "A SELECT" */
#define PICTURE_PREVIOUS    39          /* the green arrows on both sides of a list */
#define PICTURE_NEXT        40
#define PICTURE_BACK        44          /* "B BACK" */
#define PICTURE_DIGITS      0x30        /* + a digit's character */
#define PICTURE_DONE        151         /* the star of what is done */
#define PICTURE_TICK        225         /* the tick of an event won or a point spent */

/* The menus' arrows: orange when lit, white otherwise. */
#define PICTURE_UP_LIT      51
#define PICTURE_DOWN_LIT    52
#define PICTURE_UP          55
#define PICTURE_DOWN        56
#define PICTURE_LEFT_LIT    196
#define PICTURE_RIGHT_LIT   197
#define PICTURE_LEFT        198
#define PICTURE_RIGHT       199
#define PICTURE_SMALL_LEFT_LIT   220
#define PICTURE_SMALL_RIGHT_LIT  221
#define PICTURE_SMALL_LEFT       222
#define PICTURE_SMALL_RIGHT      223

/* The challenge's share done, on two menus. */
#define DONE_X          218
#define PERCENT_X       224

/* A part's mark in the garage's lists. */
#define PICTURE_FITTED      67
#define PICTURE_NOT_FITTED  68
#define PICTURE_LOCKED      70

#define TITLE_X         20
#define TITLE_Y         3

/* Its second argument is a halfword (FrontEnd_DrawHints truncates it first). */

static inline void DrawTitle(u32 string)
{
    if (gContext->titleAsLine)
        Text_DrawLine(STYLE_LARGE, string, TITLE_X, TITLE_Y, 0, 0);
    else
        Text_DrawStyled(STYLE_LARGE, string, TITLE_X, TITLE_Y, 0, 0);
}

/* 1 when the challenge's event at row n is refused: slot (n + 4) % 10 has
 * under 5 events done in its mode for an even slot, under 10 for an odd
 * one (ChallengeList_Run then shows MessageBox_Show instead of starting it).
 * Challenge_IsEventRefused is this as a function; the challenge's event list has it in
 * place. */
static inline s32 EventSlotLocked(s32 n)
{
    s32 mode;
    s32 done;

    n = (n + 4) % 10;
    mode = n / 2;
    done = gContext->eventsDone[mode] == NO_EVENTS ? 0 : gContext->eventsDone[mode];
    if (n & 1 ? done < 10 : done < 5)
        return 1;
    else
        return 0;
}

struct World;

/* ---- the variables */


/* ---- career_dialogs.c */

/* The two arrow frames at the right of a dialog. */
void Dialog_DrawArrowFrames(void);
void Dialog_LightUpArrow(void);
void Dialog_LightDownArrow(void);

/* ---- front_end_hints.c */

/* The button hints. The first two stand alone; the others make a left hint
 * (BACK or CANCEL) and a right one, the lowest bit set winning. */
#define HINT_ONLY_BACK      0x001
#define HINT_ONLY_CONTINUE  0x002
#define HINT_BACK           0x004
#define HINT_CONTINUE       0x008
#define HINT_SELECT         0x010
#define HINT_PURCHASE       0x020
#define HINT_UPGRADE        0x040
#define HINT_CANCEL         0x080
#define HINT_OK             0x100
#define HINT_EDIT_NAME      0x200
#define HINTS_MENU          (HINT_BACK | HINT_SELECT)       /* most menus' */
#define HINTS_CHANGES       (HINT_CANCEL | HINT_OK)         /* a screen that changes values */

/* The line of button hints at the foot of a front-end screen, built from the bits of `hints`. */
void FrontEnd_DrawHints(struct World *world, u16 hints);

/* ---- front_end_menus.c */

void MultiplayerScreen_Draw(struct World *world);
s32 RaceNow_Draw(struct World *world);
/* The race modes' screen drawn. */
s32 RaceType_Draw(struct World *world);
/* The SELECT LANGUAGE screen drawn. */
s32 SelectLanguage_Draw(struct World *world);
/* The CREDITS screen drawn. */
s32 CreditsMenu_Draw(struct World *world);
/* The menu rows' values kept for the race, word 0 set. */
void Settings_Snapshot(void);
/* The traffic and the difficulty taken from the kept values, when word 0 is clear. */
void Settings_Apply(void);
/* The UNDERGROUND CHALLENGE screen drawn. */
s32 ChallengeChoice_Draw(struct World *world);
s32 Pause_DrawTitle(struct World *world);
/* Answers 0 and draws nothing. */
s32 PauseRows_Draw(struct World *world);
s32 ProfileMenu_Draw(struct World *world);
/* The EDIT LICENSE screen drawn. */
s32 EditLicense_Draw(struct World *world);
/* A screen's title, a string id at (20, 3). */
void FrontEnd_DrawString(struct World *world, u32 string);
void FrontEnd_DrawUpArrow(struct World *world, u16 x, u16 y, s32 unused, u8 lit);
void FrontEnd_DrawDownArrow(struct World *world, u16 x, u16 y, s32 unused, u8 lit);
void FrontEnd_DrawLeftArrow(struct World *world, u16 x, u16 y, u8 large, u8 lit);
void FrontEnd_DrawRightArrow(struct World *world, u16 x, u16 y, u8 large, u8 lit);
void Menu_EndDraw(s32 rows, s32 unused);
void Menu_BeginDraw(void);

/* ---- front_end_navigation.c */

/* One button kept of those pressed this frame. */
void Keys_PickOne(void);
/* A screen opened at once, without the stack or a fade. */
void FrontEnd_GoToScreenNow(u8 screen);
/* The stack emptied and the cursor and window reset. */
void Context_ResetStack(void);
/* A screen asked for. */
void FrontEnd_GoToScreen(u8 screen);
/* Back to the screen on top of the stack, with its cursor and window. */
void FrontEnd_GoBack(void);
/* The points at the top right ("10 PTS."). */
void FrontEnd_DrawPoints(struct World *world);

/* ---- front_end_states.c */

/* The row of the mini-games' record tables. */
s32 MiniGame_GetRecordRow(void);

#endif /* GUARD_FRONT_END_H */
