/* The engine layer's text drawers (rom:0x146424..0x146D00): a style
 * names a font -- its glyph cells, each glyph's drawn width and drop,
 * the spacing and an optional transparent index -- and every texel is
 * written as its value plus the caller's colour, a palette offset
 * (specs/NFSU2_MODEL_FORMAT.md section 8eq). Characters go through one
 * table to glyphs; 0xFF there draws nothing and '~' draws as a gap of
 * glyph 0's width. Included after global.h. */
#ifndef GUARD_ENGINE_TEXT_H
#define GUARD_ENGINE_TEXT_H

/* A text style (24 bytes). */
struct TextStyle
{
    u8 filler0;                 /* +0x00 */
    u8 flags;                   /* +0x01: TEXT_TRANSPARENT */
    u8 transparent;             /* +0x02: the index left undrawn */
    s8 spacing;                 /* +0x03: added after every glyph */
    s16 cellWidth;              /* +0x04: a glyph cell, in texels */
    s16 cellHeight;             /* +0x06: a line's, for the boxes that count theirs */
    s16 lineAdvance;            /* +0x08: from one wrapped line to the next */
    u16 filler10;               /* +0x0A */
    const u8 *glyphs;           /* +0x0C: the cells, one after another */
    const u8 *widths;           /* +0x10: each glyph's drawn width */
    const s8 *drops;            /* +0x14: each glyph's rows down, or NULL */
};

extern const u8 sLargeWidths[], sSmallWidths[];
extern const s8 sLargeDrops[], sSmallDrops[];
extern const u8 sGlyphIndex[];          /* a character's glyph, 0xFF for none */

/* The game's two fonts, by the style number of Text_DrawStyled. */
extern const struct TextStyle sLargeStyle;  /* style 2 */
extern const struct TextStyle sSmallStyle;  /* style 0x30 */

#define TEXT_TRANSPARENT    1
#define NO_GLYPH            0xFF
#define GAP                 '~'         /* a gap as wide as glyph 0 */
#define NEWLINE             '\n'

void Text_DrawGlyph(const struct TextStyle *style, u32 glyph, u8 *at, s32 lineWidth, s32 colour);
void Text_DrawGlyphRemapped(const struct TextStyle *style, u32 glyph, u8 *at, s32 lineWidth,
                  const u8 *remap);

/* A string's length (Text_Length (rom:0x14707C) keeps it out of line). */
static inline s32 TextLength(const u8 *text)
{
    s32 length = 0;

    while (*text != '\0')
    {
        length++;
        text++;
    }
    return length;
}

/* A string's width in texels: its glyphs' widths and the spacing after each,
 * or its length in whole cells for a font without widths. Written once and
 * inlined by each drawer that places its text (Text_Width (rom:0x147090)
 * keeps it out of line). */
static inline s32 TextWidth(const struct TextStyle *style, const u8 *text)
{
    const u8 *at = text;
    const u8 *widths = style->widths;
    s32 total = 0;
    s32 spacing = style->spacing;

    if (widths == NULL)
        total += style->cellWidth * TextLength(text);
    else
    {
        for (; *at != '\0'; at++)
        {
            u32 glyph = sGlyphIndex[*at];

            if (glyph == NO_GLYPH)
                total += spacing;
            else if (*at == GAP)
                total += widths[0] + spacing;
            else
                total += widths[glyph] + spacing;
        }
    }
    return total;
}

/* The 8-bit glyph drawer, inlined by the string drawer of
 * src/game/engine_text.c and kept out of line as Text_DrawGlyph8
 * (rom:0x1470F4) (src/game/engine_text_calls.c). */
/* A glyph's cell drawn at `at`: `rows` rows of its drawn width, each
 * texel plus `colour`, the transparent index skipped when the style has
 * one. */
static inline void DrawGlyph(const struct TextStyle *style, u32 glyph, u8 *at, s32 lineWidth,
                             s32 colour)
{
    s32 cell;
    s32 rows;
    s32 width;
    const u8 *texel;

    if (glyph == GAP)
        return;
    cell = style->cellWidth;
    rows = style->cellHeight;
    width = style->widths[glyph];
    texel = style->glyphs + glyph * (cell * rows);
    if (style->flags & TEXT_TRANSPARENT)
    {
        u8 transparent = style->transparent;

        while (rows-- != 0)
        {
            u8 *out = at;
            s32 count = width;

            while (count-- != 0)
            {
                u8 value = *texel++;

                if (value != transparent)
                    *out = value + colour;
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
                *out++ = *texel++ + colour;
            texel += cell - width;
            at += lineWidth;
        }
    }
}

#endif /* GUARD_ENGINE_TEXT_H */
