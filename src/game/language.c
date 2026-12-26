/* rom:0x0FD5CC..0x0FDC60 -- the language choice's runner.
 *
 * Four flags stand in a square on the shown page, pictures 200 to 203 of the
 * menus' directory (specs/NFSU2_MODEL_FORMAT.md §8dw): English (200) and
 * French (202) above, Italian (201) and German (203) below. The context's
 * menuCursor holds the choice: bit 0 the column, bit 1 the row. The
 * chosen flag blinks with the frame counter's bit 4, the others are drawn
 * still, and the choice is the game's language (gLanguage (0x030057B0): 0
 * English, 1 French, 2 Italian, 3 German). Up and down change the row, left
 * and right the column; A starts the fade out. The state's counter (timer)
 * runs the screen: the palette fades in over the first 60 frames, input is
 * read from 16 to 419, the palette fades out after 419, and at 480 the choice
 * is saved and the program goes back to the logos' state. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "game_state.h"
#include "memory.h"
#include "palette.h"
#include "save.h"
#include "engine_calls.h"
#include "pictures.h"

/* Four words at sLanguageOrder (rom:0x745D28): 0, 2, 1, 3. */
struct LanguageOrder
{
    s32 language[4];
};

extern const struct LanguageOrder sLanguageOrder;

#define LANGUAGE_BANK       15
#define FLAG_ENGLISH        200
#define FLAG_ITALIAN        201
#define FLAG_FRENCH         202
#define FLAG_GERMAN         203
#define LEFT_X              0x2E
#define RIGHT_X             0x80
#define TOP_Y               0x12
#define BOTTOM_Y            0x56
#define BLINK               0x10        /* the frame counter's bit the chosen flag blinks with */

#define BUTTONS_LEFT_RIGHT  0x30
#define BUTTONS_UP_DOWN     0xC0

#define INPUT_FIRST         16          /* the counter's first frame of input */
#define INPUT_FRAMES        404         /* frames 16 to 419 */
#define FADE_IN_LAST        60
#define FADE_OUT_START      420
#define SCREEN_END          480

/* A picture copied to (x, y) on the shown page, row by row: the body of
 * picture_draw.c's ShownPage_CopyPicture, which the cartridge has inlined here. */
static inline void DrawPicture(s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    s32 width = entry->width;
    s32 rows = entry->height;
    const u8 *source = entry->offset + sAssetStore;
    u8 *page = SHOWN_PAGE;
    s32 lineWidth;
    s32 start;
    s32 i;

    start = y * gDrawPages.width + x;
    lineWidth = gDrawPages.width;
    page += start;
    for (i = 0; i < rows; i++)
    {
        Memory_Copy(page, source, width, BY_HALFWORDS);
        source += width;
        page += lineWidth;
    }
}

/* rom:0x0FD5CC -- the language choice's runner: the flags drawn, the choice moved,
 * and the screen's counter run. */
s32 Language_Run(struct World *world)
{
    /* matching: copied and never read */
    struct LanguageOrder order = sLanguageOrder;
    s32 column;
    s32 row;

    void *background;

    State_ExchangeLinkFrame();
    column = gContext->menuCursor & 1;
    row = (gContext->menuCursor >> 1) & 1;
    background = gPictureBuffer;
    gIwramCopy(SHOWN_PAGE, background, PAGE_BYTES);
    if (column == 0)
    {
        if (row == 0)
        {
            if (gFramePhase & BLINK)
                DrawPicture(FLAG_ENGLISH, LEFT_X, TOP_Y);
            DrawPicture(FLAG_FRENCH, RIGHT_X, TOP_Y);
            DrawPicture(FLAG_ITALIAN, LEFT_X, BOTTOM_Y);
            DrawPicture(FLAG_GERMAN, RIGHT_X, BOTTOM_Y);
            gLanguage = LANGUAGE_ENGLISH;
        }
        else
        {
            DrawPicture(FLAG_ENGLISH, LEFT_X, TOP_Y);
            DrawPicture(FLAG_FRENCH, RIGHT_X, TOP_Y);
            if (gFramePhase & BLINK)
                DrawPicture(FLAG_ITALIAN, LEFT_X, BOTTOM_Y);
            DrawPicture(FLAG_GERMAN, RIGHT_X, BOTTOM_Y);
            gLanguage = LANGUAGE_ITALIAN;
        }
    }
    else
    {
        if (row == 0)
        {
            DrawPicture(FLAG_ENGLISH, LEFT_X, TOP_Y);
            if (gFramePhase & BLINK)
                DrawPicture(FLAG_FRENCH, RIGHT_X, TOP_Y);
            DrawPicture(FLAG_ITALIAN, LEFT_X, BOTTOM_Y);
            DrawPicture(FLAG_GERMAN, RIGHT_X, BOTTOM_Y);
            gLanguage = LANGUAGE_FRENCH;
        }
        else
        {
            DrawPicture(FLAG_ENGLISH, LEFT_X, TOP_Y);
            DrawPicture(FLAG_FRENCH, RIGHT_X, TOP_Y);
            DrawPicture(FLAG_ITALIAN, LEFT_X, BOTTOM_Y);
            if (gFramePhase & BLINK)
                DrawPicture(FLAG_GERMAN, RIGHT_X, BOTTOM_Y);
            gLanguage = LANGUAGE_GERMAN;
        }
    }
    if ((u16)(gState.timer - INPUT_FIRST) >= INPUT_FRAMES)
    {
        gState.timer++;
    }
    else
    {
        if (gKeysPressed & BUTTON_A)
            gState.timer = FADE_OUT_START;
        if (gKeysPressed & BUTTONS_UP_DOWN)
            gContext->menuCursor = (gContext->menuCursor + 2) % 4;
        if (gKeysPressed & BUTTONS_LEFT_RIGHT)
            gContext->menuCursor = gContext->menuCursor / 2 * 2 + (gContext->menuCursor + 1) % 2;
    }
    if (gState.timer == SCREEN_END)
    {
        gState.current = STATE_LOGOS;
        gMainPhase = MAIN_OPEN_STATE;
        Save_Write();
    }
    else if (gState.timer <= FADE_IN_LAST)
    {
        Palette_FadeUp(sPaletteBanks[LANGUAGE_BANK], 1);
    }
    else if (gState.timer >= FADE_OUT_START)
    {
        Palette_Darken(1);
    }
    return 1;
}
