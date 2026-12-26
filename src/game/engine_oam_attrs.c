/* rom:0x145434..0x1455F0 -- the engine layer's sprites: an entry's colour
 * depth, shape, flips, tile, priority and palette, one field at a time
 * (include/engine_oam.h describes the shadow). */
#include "global.h"
#include "engine_oam.h"

/* rom:0x145434 -- 256 colours (1) or 16 (0). */
s32 Oam_SetColours256(u32 sprite, u32 on)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->bpp = on;
    return 0;
}

/* rom:0x145464 -- the shape: square, wide or tall. */
s32 Oam_SetShapeType(u32 sprite, u32 shape)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->shape = shape;
    return 0;
}

/* rom:0x14548C -- the horizontal flip. */
s32 Oam_SetFlipX(u32 sprite, u32 on)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->hFlip = on;
    return 0;
}

/* rom:0x1454BC -- the vertical flip. */
s32 Oam_SetFlipY(u32 sprite, u32 on)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->vFlip = on;
    return 0;
}

/* rom:0x1454EC -- both flips: bit 0 horizontal, bit 1 vertical. */
s32 Oam_SetFlips(u32 sprite, u32 flips)
{
    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    if (flips & 1)
        OAM_ENTRY_AT(sprite)->hFlip = 1;
    else
        OAM_ENTRY_AT(sprite)->hFlip = 0;
    if (flips & 2)
        OAM_ENTRY_AT(sprite)->vFlip = 1;
    else
        OAM_ENTRY_AT(sprite)->vFlip = 0;
    return 0;
}

/* rom:0x145554 -- the first tile, counted from the sprites' first tile. */
s32 Oam_SetTile(u32 sprite, u16 tile)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->tile = tile + gSpriteFirstTile;
    return 0;
}

/* rom:0x145594 -- the priority against the backgrounds, 0 to 3. */
s32 Oam_SetPriority(u32 sprite, u16 priority)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->priority = priority;
    return 0;
}

/* rom:0x1455C4 -- the palette bank of a 16-colour sprite. */
s32 Oam_SetPalette(u32 sprite, u16 palette)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->palette = palette;
    return 0;
}
