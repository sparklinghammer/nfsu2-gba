/* rom:0x78E7D0..0x78E8F0 -- the fonts' picture of each character (engine_text.c): the
 * first is the space's, and the rest follow in order. Nothing but zeros comes after this
 * table in the cartridge. */
#include "global.h"

#define NONE4           0xFF, 0xFF, 0xFF, 0xFF
#define FOUR(glyph)     (glyph), (glyph) + 1, (glyph) + 2, (glyph) + 3
#define SIXTEEN(glyph)  FOUR(glyph), FOUR((glyph) + 4), FOUR((glyph) + 8), FOUR((glyph) + 12)

const u8 sGlyphIndex[288] =
{
    NONE4, NONE4, NONE4, NONE4,                 /* the control characters have none */
    NONE4, NONE4, NONE4, NONE4,
    SIXTEEN(0x00), SIXTEEN(0x10),
    SIXTEEN(0x20), SIXTEEN(0x30),
    SIXTEEN(0x40), SIXTEEN(0x50),
    FOUR(0x60), FOUR(0x64), FOUR(0x68),         /* 0x80 to 0x8B */
    0x6C, 0x6D, 0x64, 0x6F,                     /* 0x8E takes the glyph of 0x84 */
    SIXTEEN(0x70),
    SIXTEEN(0x80), SIXTEEN(0x90),
    SIXTEEN(0xA0), SIXTEEN(0xB0),
    SIXTEEN(0xC0),
    0xD0, 0xD1, 0xC8, 0xD3,                     /* 0xF2 takes the glyph of 0xE8 */
    FOUR(0xD4), FOUR(0xD8), FOUR(0xDC),
    SIXTEEN(0xE0), SIXTEEN(0xF0),               /* past 0xFF: no character reaches them */
};
