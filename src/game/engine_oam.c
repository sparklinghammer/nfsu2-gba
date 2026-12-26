/* rom:0x14508C..0x145314 -- the engine layer's sprites: a shadow of the 128
 * OAM entries at gOamShadow (0x03006730), their affine index, shape and size
 * and affine mode set, hidden, cleared, copied to OAM by the IWRAM copy
 * routine, the sprites' layer switched on and off, and the sprites' mosaic
 * size (include/mosaic.h). Each answers 0, or -1 for a sprite past 127 or a
 * size past 15. The attribute words follow in engine_oam_words.c. */
#include "global.h"
#include "engine_oam.h"
#include "memory.h"

/* rom:0x14508C -- a sprite's affine index (0 to 31): its low three bits
 * in matrixNum, the next two in the flips. */
s32 Oam_SetAffineIndex(u32 sprite, u16 index)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1 || index > 31)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->matrixNum = index & 7;
    entry->hFlip = (index >> 3) & 1;
    entry->vFlip = (index >> 4) & 1;
    return 0;
}

/* rom:0x1450E0 -- a sprite's shape and size from one of twelve kinds
 * (shape by fours: square, wide, tall; size 0 to 3 within). */
s32 Oam_SetShape(u32 sprite, u32 kind)
{
    u32 shape = 0;
    u32 size = 0;
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    switch (kind)
    {
    case 0:
        shape = 0;
        size = 0;
        break;
    case 1:
        shape = 0;
        size = 1;
        break;
    case 2:
        shape = 0;
        size = 2;
        break;
    case 3:
        shape = 0;
        size = 3;
        break;
    case 4:
        shape = 1;
        size = 0;
        break;
    case 5:
        shape = 1;
        size = 1;
        break;
    case 6:
        shape = 1;
        size = 2;
        break;
    case 7:
        shape = 1;
        size = 3;
        break;
    case 8:
        shape = 2;
        size = 0;
        break;
    case 9:
        shape = 2;
        size = 1;
        break;
    case 10:
        shape = 2;
        size = 2;
        break;
    case 11:
        shape = 2;
        size = 3;
        break;
    }
    entry = &gOamShadow[sprite];
    entry->shape = shape;
    entry->size = size;
    return 0;
}

/* rom:0x1451A0 -- sprites from `first` hidden (below the screen) and
 * their affine mode cleared. */
s32 Oam_HideRange(u32 first, s32 count)
{
    while (count--)
    {
        *(u8 *)&gOamShadow[first] = HIDDEN_Y;
        Oam_SetAffineMode(first++, OAM_PLAIN);
    }
    return 0;
}

/* rom:0x1451D0 -- a sprite's affine mode. */
s32 Oam_SetAffineMode(u32 sprite, u32 mode)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->affineMode = mode;
    return 0;
}

/* rom:0x1451FC -- the shadow copied to OAM. */
s32 Oam_Flush(void)
{
    gIwramCopy(OAM, gOamShadow, SPRITES * sizeof(struct OamEntry));
    return 0;
}

/* rom:0x145220 -- the shadow cleared. */
s32 Oam_ClearShadow(void)
{
    Memory_Fill(gOamShadow, 0, SPRITES * sizeof(struct OamEntry), BY_WORDS);
    return 0;
}

/* rom:0x14523C -- the sprites' layer on or off. */
s32 Oam_SetLayerVisible(s32 on)
{
    if (on)
        REG_DISPCNT_BITS.obj = TRUE;
    else
        REG_DISPCNT_BITS.obj = FALSE;
    return 0;
}

/* rom:0x145260 -- the sprites set up from a first tile: the shadow
 * cleared, the layer on, all hidden, the shadow copied. */
s32 Oam_SetUp(s32 firstTile, s32 unused)
{
    gSpriteFirstTile = firstTile;
    Oam_ClearShadow();
    Oam_SetLayerVisible(TRUE);
    Oam_HideRange(0, SPRITES);
    Oam_Flush();
    return 0;
}

/* rom:0x145288 -- the sprites' layer off. */
s32 Oam_HideLayer(void)
{
    Oam_SetLayerVisible(FALSE);
    return 0;
}

/* rom:0x145298 -- a sprite hidden below the screen, its affine mode
 * cleared (no range check). */
s32 Oam_Hide(u32 sprite)
{
    *(u8 *)&gOamShadow[sprite] = HIDDEN_Y;
    Oam_SetAffineMode(sprite, OAM_PLAIN);
    return 0;
}

/* rom:0x1452B4 -- a sprite's entry in the shadow, or NULL past 127. */
struct OamEntry *Oam_GetEntry(u32 sprite)
{
    if (sprite > SPRITES - 1)
        return NULL;
    return &gOamShadow[sprite];
}

/* rom:0x1452C8 -- the sprites' tiles mapped in one dimension or two. */
s32 Oam_SetMapping(u32 oneDimensional)
{
    REG_DISPCNT_BITS.objMapping = oneDimensional;
    return 0;
}

/* rom:0x1452E4 -- the sprites' mosaic size, 0 to 15 each way, set in the
 * shadow's second byte and the shadow copied to REG_MOSAIC. */
s32 Oam_SetMosaicSize(u32 horizontal, u32 vertical)
{
    if (horizontal > MOSAIC_MAX || vertical > MOSAIC_MAX)
        return OAM_FAILED;
    gMosaicShadow.objWidth = horizontal;
    gMosaicShadow.objHeight = vertical;
    REG_MOSAIC = *(u16 *)&gMosaicShadow;
    return 0;
}
