/* rom:0x145D24..0x145DF4 -- the engine layer's sprite tiles: tiles
 * copied for a sprite and filled with one colour index by the sprite's
 * colour depth (engine_obj_tiles.c holds the others; the animator
 * follows in src/game/engine_animator.c). */
#include "global.h"
#include "engine_oam.h"
#include "memory.h"

/* rom:0x145D24 -- Oam_CopyTiles for a sprite's tiles (the sprite is only
 * checked). */
s32 Oam_CopySpriteTiles(u32 sprite, u16 tile, const void *tiles, u32 count)
{
    void *destination;

    if (tiles == NULL || sprite > SPRITES - 1)
        return OAM_FAILED;
    destination = ObjTileAddress(tile);
    if (destination == NULL)
        return OAM_FAILED;
    gIwramCopy(destination, tiles, count * TILE_BYTES);
    return 0;
}

/* rom:0x145D80 -- a sprite's tiles filled with one colour index, by the
 * sprite's colour depth (the sprite is only checked). */
s32 Tiles_FillSprite(u32 sprite, u16 tile, u32 index, u32 count)
{
    void *destination;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    destination = ObjTileAddressForFill(tile);
    if (destination != NULL)
    {
        SPREAD_COLOUR_INDEX(index, OAM_ENTRY_AT(sprite)->bpp);
        Memory_Fill(destination, index, count * TILE_BYTES, BY_WORDS);
        return 0;
    }
    return OAM_FAILED;
}
