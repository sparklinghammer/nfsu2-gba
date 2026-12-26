/* rom:0x12CB10..0x12CD00 -- the legal lines of the credits.
 *
 * A credits line that starts with 'x' is a legal notice, too long for the
 * screen: it is cut into rows of at most 29 letters at its spaces
 * (specs/NFSU2_MODEL_FORMAT.md, sections 8eg and 8eq). */
#include "global.h"
#include "text.h"

#define ROW_LETTERS 30          /* a row holds one letter less than this */
#define ROW_HEIGHT 16
#define SCREEN_MIDDLE 120

/* rom:0x12CB10 -- cuts text into rows and draws those from firstRow up to
 * lastRow, the first at y and each next one 16 lines lower. With draw at 0
 * nothing is drawn: the call only counts. Returns the number of rows.
 *
 * style is the palette offset every other credits line is drawn with; this
 * function never reads it (section 8eq). */
s32 Text_DrawLegalLine(s32 x, s32 y, const u8 *text, u8 firstRow, u8 lastRow, s32 draw, s32 style,
                       s32 centred)
{
    u8 row[128];
    s32 at;             /* the next letter of text */
    s32 rowStart;       /* where in text the row being filled began */
    s32 length;         /* letters in row */
    s32 rows;
    s32 wordStart;
    u8 *end;

    at = 0;
    rowStart = 0;
    length = 0;
    rows = 1;
    while (text[at] != 0)
    {
        /* one more word, with the space or the end that follows it */
        wordStart = at;
        while (text[at] != ' ' && text[at] != 0)
            row[length++] = text[at++];
        row[length++] = text[at];
        if (text[at] != 0)
            at++;

        if (length >= ROW_LETTERS)
        {
            if (wordStart > rowStart)
            {
                /* the row is full: it ends before this word */
                length--;
                if (draw && rows - 1 >= (s8)firstRow && rows - 1 < (s8)lastRow)
                {
                    while (length > 0 && row[--length] != ' ')
                        ;
                    row[length] = 0;
                    if (centred)
                        Text_DrawLine(STYLE_LARGE, (u32)row, SCREEN_MIDDLE, y, ALIGN_CENTRE, 0);
                    else
                        Text_DrawLine(STYLE_LARGE, (u32)row, x, y, ALIGN_LEFT, 0);
                    y += ROW_HEIGHT;
                }
            }
            else
            {
                /* one word longer than a row: it is cut, with a hyphen */
                end = &row[ROW_LETTERS];
                wordStart = rowStart + ROW_LETTERS;
                if (text[wordStart] == ' ')
                    wordStart++;
                if (row[length - 1] == ' ' || row[length - 1] == 0)
                    length--;
                if (length > ROW_LETTERS)
                    *end++ = '-';
                *end = 0;
                if (draw && rows - 1 >= (s8)firstRow && rows - 1 < (s8)lastRow)
                {
                    if (centred)
                        Text_DrawLine(STYLE_LARGE, (u32)row, SCREEN_MIDDLE, y, ALIGN_CENTRE, 0);
                    else
                        Text_DrawLine(STYLE_LARGE, (u32)row, x, y, ALIGN_LEFT, 0);
                    y += ROW_HEIGHT;
                }
            }
            at = wordStart;
            length = 0;
            rowStart = at;
            rows++;
        }
    }

    /* what is left is the last row */
    if (draw && rows - 1 >= (s8)firstRow && rows - 1 < (s8)lastRow)
    {
        row[length] = 0;
        if (centred)
            Text_DrawLine(STYLE_LARGE, (u32)row, SCREEN_MIDDLE, y, ALIGN_CENTRE, 0);
        else
            Text_DrawLine(STYLE_LARGE, (u32)row, x, y, ALIGN_LEFT, 0);
    }
    return rows;
}

/* rom:0x12CCF0 -- clears the word at randomSeed of the context. No caller is
 * known. */
void Context_UnusedClearRandomSeed(void)
{
    gContext->randomSeed = 0;
}
