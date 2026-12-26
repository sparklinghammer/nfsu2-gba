/* rom:0x146424..0x1468CC -- the engine layer's text drawers: a string's
 * glyphs copied into an 8-bit page from a point, or placed (left,
 * centred or right-aligned), and the drawer that wraps at spaces.
 * A style names a font:
 * its glyph cells, each glyph's drawn width and drop, the spacing and
 * an optional transparent index; every texel is written as its value
 * plus the caller's colour, a palette offset (specs/NFSU2_MODEL_FORMAT.md
 * section 8eq). Characters go through one table to glyphs; 0xFF there
 * draws nothing and '~' draws as a gap of glyph 0's width. */
#include "global.h"
#include "engine_text.h"
#include "text.h"

/* rom:0x146424 -- `text` drawn from `page` rightward, each glyph dropped
 * by its own rows when the font says so. */
void Text_DrawDropped(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                  s32 colour)
{
    const u8 *widths = style->widths;
    const s8 *drops = style->drops;
    s32 spacing = style->spacing;
    s32 gap = widths[0];

    while (*text != '\0')
    {
        u8 character = *text;
        u32 glyph = sGlyphIndex[character];
        s32 advance;
        const u8 *next;

        if (glyph == NO_GLYPH)
        {
            advance = 0;
            next = text + 1;
        }
        else if (character == GAP)
        {
            advance = gap;
            next = text + 1;
        }
        else
        {
            u8 *at;

            advance = widths[glyph];
            at = page;
            if (drops != NULL)
                at = page + drops[glyph] * lineWidth;
            next = text + 1;
            if (glyph != 0)
                DrawGlyph(style, glyph, at, lineWidth, colour);
        }
        page += advance + spacing;
        text = next;
    }
}

/* rom:0x146574 -- `text` drawn at (x, y) of a page `lineWidth` texels
 * wide: from x, centred on it (ALIGN_CENTRE) or ending at it
 * (ALIGN_RIGHT). */
void Text_DrawAligned(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth, s32 x,
                  s32 y, s32 align, s32 colour)
{
    page += lineWidth * y + x;
    if (align == ALIGN_CENTRE)
        page -= TextWidth(style, text) >> 1;
    else if (align == ALIGN_RIGHT)
        page -= TextWidth(style, text);
    Text_DrawDropped(style, text, page, lineWidth, colour);
}

/* rom:0x1466A8 -- `text` drawn from `page` and wrapped: a word (up to a
 * space, the end or a new line) that would pass `maxWidth` starts a new
 * line, as does '\n'; drawing stops after `maxLines` lines. Answers the
 * lines started.
 *
 * Matching: one byte variable holds the character, set in the width
 * loop's test, and then its glyph. The gap test reads the text again
 * because the variable no longer holds the character, which is what the
 * cartridge does (one register for both, then the byte read again); a
 * variable for each lets the compiler keep the character. */
s32 Text_WrapIntoPage(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                 s32 maxWidth, s32 maxLines, s32 colour)
{
    const u8 *widths = style->widths;
    s32 spacing = style->spacing;
    s32 gap = widths[0];
    const s8 *drops = style->drops;
    s32 count;
    u8 *line = page;
    s32 x = 0;
    s32 lines = 0;

    for (;;)
    {
        s32 width;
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
            const u8 *next;

            glyph = sGlyphIndex[*text];
            if (glyph == NO_GLYPH)
            {
                advance = 0;
                next = text + 1;
            }
            else if (*text == GAP)
            {
                advance = gap;
                next = text + 1;
            }
            else
            {
                u8 *at;

                advance = widths[glyph];
                at = page;
                if (drops != NULL)
                    at = page + drops[glyph] * lineWidth;
                next = text + 1;
                if (glyph != 0)
                    DrawGlyph(style, glyph, at, lineWidth, colour);
            }
            page += spacing + advance;
            x += spacing + advance;
            text = next;
            if (*text == '\0')
                return lines;
            count--;
        }
    }
}
