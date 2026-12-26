/* rom:0x1200AC.. -- the generic menu's rows (the context's menu.rows,
 * filled by the screen that opens the menu): each a label and its value,
 * a number or the text of a list. Readings by the code. */
#include "global.h"
#include "world.h"
#include "front_end.h"
#include "pictures.h"
#include "text.h"
#include "game_state.h"
#include "text_ids.h"

#define LABEL_X         0x28
#define VALUE_X         (LABEL_X + 0x64)
#define FIRST_ROW_Y     0x27

/* A row's colour: the row under the cursor blinks. */
#define ROW_COLOUR(row) \
    (gContext->menuCursor == (row) ? (MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW) : COLOUR_ROW)

/* rom:0x1200AC -- the menu drawn: its title, then `rows` rows, the label
 * at the left (blinking under the cursor) and the value at the right. */
s32 MenuRows_Draw(struct World *world, u8 rows)
{
    char text[52];              /* its size from the frame */
    s32 x = LABEL_X;
    s32 y = FIRST_ROW_Y;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    Menu_BeginDraw();
    FrontEnd_DrawString(world, TEXT_RACENOW);
    for (i = 0; i < rows; i++)
    {
        Text_DrawStyled(STYLE_LARGE, gContext->menu.rows[i].label, x, y, ALIGN_LEFT, ROW_COLOUR(i));
        if (gContext->menu.rows[i].isList)
        {
            Text_DrawStyled(STYLE_LARGE,
                            gContext->menu.rows[i].options[gContext->menu.rows[i].shown], x + 0x64,
                            y, ALIGN_LEFT, COLOUR_ROW);
        }
        else
        {
            Text_FormatNumber(gContext->menu.rows[i].shown, text);
            Text_DrawStyled(STYLE_LARGE, (u32)text, x + 0x64, y, ALIGN_LEFT, COLOUR_ROW);
        }
        y += MENU_ROW_HEIGHT;
    }
    FrontEnd_DrawHints(world, HINTS_MENU);
    Menu_EndDraw(rows, 0x0B);
    return 0;
}
