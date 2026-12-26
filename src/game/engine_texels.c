/* rom:0x147DD0..0x147EB0 -- the engine layer's texel helpers: texels
 * packed two a byte spread out, and a run of texels moved onto the
 * palette: a colour offset added (all of them, or all but a key), a key
 * replaced while the rest take the offset (Atlas_Stage), or the two
 * 16-entry ramps of a car atlas given their bases
 * (Atlas_ApplyColourBases; specs/NFSU2_MODEL_FORMAT.md, "Colour").
 * The picture drawers before them are in src/game/engine_asset_draw.c. */
#include "global.h"
#include "pictures.h"

/* rom:0x147DD0 -- `count` texels packed two a byte at `src` spread to one
 * byte each at `dest`, the high nibble first. */
void Texels_Unpack4(const u8 *src, u8 *dest, s32 count)
{
    do
    {
        s32 pair = *src++;

        *dest++ = pair >> 4;
        *dest++ = pair & 0xF;
        count -= 2;
    } while (count > 0);
}

/* rom:0x147DF4 -- `colour` added to `count` texels. */
void Texels_AddColour(u8 *texel, s32 count, s32 colour)
{
    for (; count != 0; count--)
    {
        *texel += colour;
        texel++;
    }
}

/* rom:0x147E0C -- `colour` added to `count` texels, `key` left alone. */
void Texels_AddColourKeyed(u8 *texel, s32 count, s32 colour, u32 key)
{
    for (; count != 0; count--)
    {
        u32 value = *texel;

        if (value != key)
            *texel = value + colour;
        texel++;
    }
}

/* rom:0x147E2C -- `count` texels staged: `key` becomes `replacement`,
 * the others take `colour` (the rim's block goes through it with key
 * 0x10, replacement 0 and colour 0xB0, specs/NFSU2_MODEL_FORMAT.md). */
void Atlas_Stage(u8 *texel, s32 count, s32 colour, u32 key, s32 replacement)
{
    for (; count != 0; count--)
    {
        u32 value = *texel;

        if (value == key)
            *texel = replacement;
        else
            *texel = value + colour;
        texel++;
    }
}

/* rom:0x147E54 -- `count` texels of a car atlas put on their colour
 * ramps: 0 to 0x0F from `first`, 0x10 to 0x1F from `second`, the rest
 * left (specs/NFSU2_MODEL_FORMAT.md, "Colour"). */
void Atlas_ApplyColourBases(u8 *texel, s32 count, s32 first, s32 second)
{
    second -= 16;
    for (; count != 0; count--)
    {
        s32 value = *texel;

        if (value <= 0x0F)
            *texel = value + first;
        else if (value <= 0x1F)
            *texel = value + second;
        texel++;
    }
}

/* rom:0x147E80 -- the same, `key` left alone. */
void Atlas_ApplyColourBasesKeyed(u8 *texel, s32 count, s32 first, s32 second, s32 key)
{
    second -= 16;
    for (; count != 0; count--)
    {
        s32 value = *texel;

        if (value != key)
        {
            if (value <= 0x0F)
                *texel = value + first;
            else if (value <= 0x1F)
                *texel = value + second;
        }
        texel++;
    }
}
