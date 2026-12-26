/* rom:0x1470F4..0x147320 -- the engine layer's text drawers called from other
 * files: the 8-bit glyph drawer and the two VRAM string drawers (by colour
 * offset and through a colour table) out of line, and the two wrapping
 * drawers placed at a point. The glyph drawer is the inline one of
 * include/engine_text.h; the wrapping drawers themselves, Text_WrapIntoPage
 * (rom:0x1466A8) and Text_WrapIntoVram (rom:0x146BA4), are at the ends of
 * src/game/engine_text.c and src/game/engine_text_vram.c. */
#include "global.h"
#include "engine_text.h"
#include "text.h"

/* rom:0x1470F4 -- a glyph's cell drawn into an 8-bit page, each texel
 * plus `colour`. */
void Text_DrawGlyph8(const struct TextStyle *style, u32 glyph, u8 *at, s32 lineWidth, s32 colour)
{
    DrawGlyph(style, glyph, at, lineWidth, colour);
}

/* rom:0x1471B0 -- `text` wrapped at spaces into lines `maxWidth` texels
 * wide, at most `maxLines` of them, from (x, y) of an 8-bit page; the
 * wrapping drawer's answer passed on. */
s32 Text_WrapIntoPageAt(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                        s32 x,
                 s32 y, s32 maxWidth, s32 maxLines, s32 colour)
{
    page += y * lineWidth + x;
    return Text_WrapIntoPage(style, text, page, lineWidth, maxWidth, maxLines, colour);
}

/* rom:0x1471D8 -- `text` drawn into VRAM from `page` rightward, each
 * glyph dropped by its own rows when the font says so. Text_Draw
 * (src/game/engine_text_vram.c) inlines the same loop.
 * matching: written out rather than through an inline helper, whose
 * argument copies agbcc orders differently. */
void Text_DrawVramDropped(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                  s32 colour)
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

/* rom:0x147268 -- the VRAM twin of Text_WrapIntoPageAt (rom:0x1471B0). */
s32 Text_WrapIntoVramAt(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                        s32 x,
                 s32 y, s32 maxWidth, s32 maxLines, s32 colour)
{
    page += y * lineWidth + x;
    return Text_WrapIntoVram(style, text, page, lineWidth, maxWidth, maxLines, colour);
}

/* rom:0x147290 -- `text` drawn into VRAM from `page` rightward through
 * `remap` (Text_DrawRemappedAligned in src/game/engine_text_remap.c inlines the same
 * loop).
 * matching: written out, as Text_DrawVramDropped (rom:0x1471D8) is. */
void Text_DrawRemapped(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                  const u8 *remap)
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
