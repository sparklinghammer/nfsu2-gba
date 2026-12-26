/* rom:0x126BF4..0x126E14 -- the button hints every front-end screen ends
 * with, at the bottom right.
 *
 * Each screen calls FrontEnd_DrawHints with a halfword of flags (20 for a list
 * screen, 16 for the challenge's pause menu, 8 for the link error...). The
 * hint is built in a buffer from the two button glyphs of the font ('|' and
 * '{', each followed by a space) and the words of the text table, then
 * drawn right-aligned at (230, 146) in style 0x30, by Text_DrawLine when
 * the context's titleAsLine is set. Bits 0 and 1 give a hint of their own;
 * otherwise one of bits 2 and 7 gives the left part and one of bits 3, 4,
 * 5, 6, 8 and 9 the right part, after two spaces. '{' is the A
 * button, which goes on, and '|' the B button, which goes back. Readings by
 * the code. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "text.h"
#include "text_ids.h"

#define HINT_X          230
#define HINT_Y          146

/* rom:0x126BF4 -- the line of button hints at the foot of a front-end
 * screen, built from the bits of `hints`: back or continue on their own, or
 * a left hint (back, cancel) and a right one (continue, select, purchase,
 * upgrade, OK). */
void FrontEnd_DrawHints(struct World *world, u16 hints)
{
    char first[3];
    char second[3];
    char text[52];

    first[0] = '{';
    first[1] = ' ';
    first[2] = 0;
    second[0] = '|';
    second[1] = ' ';
    second[2] = 0;
    text[0] = 0;
    if (hints & HINT_ONLY_BACK)
    {
        strcat(text, second);
        strcat(text, first);
        strcat(text, Text_ResolveString(gLanguage, TEXT_BACK));
    }
    else if (hints & HINT_ONLY_CONTINUE)
    {
        strcat(text, second);
        strcat(text, first);
        strcat(text, Text_ResolveString(gLanguage, TEXT_CONTINUE));
    }
    else
    {
        if (hints & HINT_BACK)
        {
            strcat(text, second);
            strcat(text, Text_ResolveString(gLanguage, TEXT_BACK));
        }
        else if (hints & HINT_CANCEL)
        {
            strcat(text, second);
            strcat(text, Text_ResolveString(gLanguage, TEXT_CANCEL));
        }
        if (hints & HINT_CONTINUE)
        {
            strcat(text, sDoubleSpaceText);
            strcat(text, first);
            strcat(text, Text_ResolveString(gLanguage, TEXT_CONTINUE));
        }
        else if (hints & HINT_SELECT)
        {
            strcat(text, sDoubleSpaceText);
            strcat(text, first);
            strcat(text, Text_ResolveString(gLanguage, TEXT_SELECT));
        }
        else if (hints & HINT_PURCHASE)
        {
            strcat(text, sDoubleSpaceText);
            strcat(text, first);
            strcat(text, Text_ResolveString(gLanguage, TEXT_PURCHASE));
        }
        else if (hints & HINT_UPGRADE)
        {
            strcat(text, sDoubleSpaceText);
            strcat(text, first);
            strcat(text, Text_ResolveString(gLanguage, TEXT_UPGRADED));
        }
        else if (hints & HINT_OK)
        {
            strcat(text, sDoubleSpaceText);
            strcat(text, first);
            strcat(text, Text_ResolveString(gLanguage, TEXT_OK));
        }
        else if (hints & HINT_EDIT_NAME)
        {
            strcat(text, sDoubleSpaceText);
            strcat(text, first);
            strcat(text, Text_ResolveString(gLanguage, TEXT_EDIT_NAME));
        }
    }
    if (gContext->titleAsLine)
        Text_DrawLine(STYLE_SMALL, (u32)text, HINT_X, HINT_Y, ALIGN_RIGHT, 0);
    else
        Text_DrawStyled(STYLE_SMALL, (u32)text, HINT_X, HINT_Y, ALIGN_RIGHT, 0);
}
