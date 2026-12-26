/* rom:0x146CF4..0x146FD0 -- the engine layer's text drawers for VRAM through
 * a colour table: the twins of Text_DrawGlyph and Text_Draw
 * (src/game/engine_text_vram.c) that write each texel as `remap[value]`
 * instead of value plus an offset (include/engine_text.h describes the
 * style). The wrapping drawer before them, Text_WrapIntoVram (rom:0x146BA4),
 * is at the end of src/game/engine_text_vram.c. */
#include "global.h"
#include "engine_text.h"
#include "text.h"

/* rom:0x146CF4 -- a glyph's cell drawn at `at` in VRAM, each texel
 * replaced by its entry in `remap` and merged into its halfword, the
 * transparent index skipped when the style has one. The gap glyph draws
 * nothing. */
void Text_DrawGlyphRemapped(const struct TextStyle *style, u32 glyph, u8 *at, s32 lineWidth,
                  const u8 *remap)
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

                    value = remap[value];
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

                value = remap[value];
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

/* `text` drawn into VRAM from `page` rightward through `remap`. */
static inline void DrawStringRemapped(const struct TextStyle *style, const u8 *text, u8 *page,
                                      s32 lineWidth, const u8 *remap)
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
                Text_DrawGlyphRemapped(style, glyph, at, lineWidth, remap);
        }
        page += advance + spacing;
    }
}

/* rom:0x146E38 -- `text` drawn into VRAM at (x, y) through `remap`: from
 * x, centred on it (ALIGN_CENTRE) or ending at it (ALIGN_RIGHT). */
void Text_DrawRemappedAligned(const struct TextStyle *style, const u8 *text, u8 *page,
                              s32 lineWidth, s32 x,
                  s32 y, s32 align, const u8 *remap)
{
    page += y * lineWidth + x;
    if (align == ALIGN_CENTRE)
        page -= TextWidth(style, text) >> 1;
    else if (align == ALIGN_RIGHT)
        page -= TextWidth(style, text);
    DrawStringRemapped(style, text, page, lineWidth, remap);
}
