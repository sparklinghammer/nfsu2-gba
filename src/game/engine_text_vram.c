/* rom:0x1468CC..0x146CF4 -- the engine layer's text drawers for VRAM:
 * the same glyphs as src/game/engine_text.c, but VRAM takes no byte
 * writes, so each texel is merged into its halfword. The glyph drawer
 * is called by Text_Draw and by the wrapping drawer after it
 * (include/engine_text.h describes the style). */
#include "global.h"
#include "engine_text.h"
#include "text.h"

/* rom:0x1468CC -- a glyph's cell drawn at `at` in VRAM: `rows` rows of
 * its drawn width, each texel plus `colour` merged into its halfword,
 * the transparent index skipped when the style has one. The gap glyph
 * draws nothing. */
void Text_DrawGlyph(const struct TextStyle *style, u32 glyph, u8 *at, s32 lineWidth, s32 colour)
{
    s32 cell;
    s32 rows;
    const u8 *texel;
    s32 width;

    if (glyph == GAP)
        return;
    cell = style->cellWidth;
    rows = style->cellHeight;
    texel = style->glyphs + cell * rows * glyph;
    width = style->widths[glyph];
    if (style->flags & TEXT_TRANSPARENT)
    {
        u8 transparent = style->transparent;

        while (rows-- != 0)
        {
            u8 *out = at;
            s32 count = width;

            while (count-- != 0)
            {
                u32 value = *texel++;

                if (value != transparent)
                {
                    u16 *pair = (u16 *)((u32)out & ~1);
                    u32 both = *pair;

                    value += colour;
                    if ((u32)out & 1)
                        *pair = (both & 0xFF) | (value << 8);
                    else
                        *pair = (both & 0xFF00) | value;
                }
                out++;
            }
            texel += cell - width;
            at += lineWidth;
        }
    }
    else
    {
        while (rows-- != 0)
        {
            u8 *out = at;
            s32 count = width;

            while (count-- != 0)
            {
                u32 value = *texel++;
                u16 *pair = (u16 *)((u32)out & ~1);
                u32 both = *pair;

                value += colour;
                if ((u32)out & 1)
                    *pair = (both & 0xFF) | (value << 8);
                else
                    *pair = (both & 0xFF00) | value;
                out++;
            }
            texel += cell - width;
            at += lineWidth;
        }
    }
}

/* `text` drawn into VRAM from `page` rightward, each glyph dropped by its
 * own rows when the font says so. */
static inline void DrawString(const struct TextStyle *style, const u8 *text, u8 *page,
                              s32 lineWidth, s32 colour)
{
    const u8 *widths = style->widths;
    const s8 *drops = style->drops;
    s32 spacing = style->spacing;
    s32 gap = widths[0];

    for (; *text != '\0'; text++)
    {
        u32 glyph = sGlyphIndex[*text];
        s32 advance;

        if (glyph == NO_GLYPH)
        {
            advance = 0;
        }
        else if (*text == GAP)
        {
            advance = gap;
        }
        else
        {
            u8 *at;

            advance = widths[glyph];
            at = page;
            if (drops != NULL)
                at = page + drops[glyph] * lineWidth;
            if (glyph != 0)
                Text_DrawGlyph(style, glyph, at, lineWidth, colour);
        }
        page += advance + spacing;
    }
}

/* rom:0x146A0C -- `text` drawn into VRAM at (x, y) of a page `lineWidth`
 * texels wide: from x, centred on it (ALIGN_CENTRE) or ending at it
 * (ALIGN_RIGHT). */
void Text_Draw(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth, s32 x,
               s32 y, s32 align, s32 colour)
{
    page += y * lineWidth + x;
    if (align == ALIGN_CENTRE)
        page -= TextWidth(style, text) >> 1;
    else if (align == ALIGN_RIGHT)
        page -= TextWidth(style, text);
    DrawString(style, text, page, lineWidth, colour);
}

/* rom:0x146BA4 -- `text` drawn into VRAM from `page`, wrapped at spaces
 * into lines `maxWidth` texels wide, at most `maxLines` of them; the
 * lines started is returned. A newline starts a line too. The twin of
 * Text_WrapIntoPage (src/game/engine_text.c), matched the same way.
 *
 * Matching: one byte variable holds the character, set in the width
 * loop's test, and then its glyph. The gap test reads the text again
 * because the variable no longer holds the character, which is what the
 * cartridge does (one register for both, then the byte read again); a
 * variable for each lets the compiler keep the character. */
s32 Text_WrapIntoVram(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                 s32 maxWidth, s32 maxLines, s32 colour)
{
    const u8 *widths = style->widths;
    const s8 *drops = style->drops;
    s32 spacing = style->spacing;
    s32 gap = widths[0];
    u8 *line = page;
    s32 x = 0;
    s32 lines = 0;

    for (;;)
    {
        s32 width;
        s32 count;
        u8 glyph;               /* the character first, then its glyph */
        s32 advance;

        if (*text == NEWLINE)
        {
            text++;
            x = 0;
            line += style->lineAdvance * lineWidth;
            page = line;
            if (++lines >= maxLines)
                return lines;
        }
        if (*text == '\0')
            return lines;

        /* the next word's width, with the space or the end after it */
        width = 0;
        for (count = 0; (glyph = text[count]) != NEWLINE; count++)
        {
            if (glyph == '\0' || glyph == ' ')
            {
                count++;
                break;
            }
            glyph = sGlyphIndex[glyph];
            if (glyph == NO_GLYPH)
                advance = 0;
            else if (text[count] == GAP)
                advance = gap;
            else
                advance = widths[glyph];
            width += advance + spacing;
        }
        if (x + width > maxWidth)
        {
            x = 0;
            line += style->lineAdvance * lineWidth;
            page = line;
            if (++lines >= maxLines)
                return lines;
        }

        /* the word drawn */
        while (count != 0)
        {
            glyph = sGlyphIndex[*text];

            if (glyph == NO_GLYPH)
            {
                advance = 0;
            }
            else if (*text == GAP)
            {
                advance = gap;
            }
            else
            {
                u8 *at;

                advance = widths[glyph];
                at = page;
                if (drops != NULL)
                    at = page + drops[glyph] * lineWidth;
                if (glyph != 0)
                    Text_DrawGlyph(style, glyph, at, lineWidth, colour);
            }
            page += advance + spacing;
            x += advance + spacing;
            text++;
            if (*text == '\0')
                return lines;
            count--;
        }
    }
}
