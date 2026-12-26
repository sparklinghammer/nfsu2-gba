/* rom:0x145C04..0x145D24 -- the engine layer's sprite tiles: a tile's
 * address in the sprites' VRAM (counted from the sprites' first tile, and
 * only in the one-dimensional mapping), tiles copied there by the IWRAM
 * copy routine and tiles filled with one colour index
 * (include/engine_oam.h describes the shadow). The copy for a sprite
 * follows in src/game/engine_obj_sprite_tiles.c. */
#include "global.h"
#include "engine_oam.h"
#include "memory.h"

/* rom:0x145C04 -- a tile's address. */
void *Tiles_GetAddress(u16 tile)
{
    return ObjTileAddress(tile);
}

/* rom:0x145C34 -- the same for a sprite's tile, or NULL for a sprite past
 * 127 (the sprite is only checked). */
void *Tiles_GetSpriteAddress(u32 sprite, u16 tile)
{
    if (sprite > SPRITES - 1 || !REG_DISPCNT_BITS.objMapping)
        return NULL;
    return (void *)((u16)(tile + gSpriteFirstTile) * TILE_BYTES + OBJ_VRAM);
}

/* rom:0x145C68 -- `count` tiles from `tiles` to the sprites' VRAM from
 * `tile`. The second argument, 1 for 256-colour tiles (the animator
 * passes it), is not read. */
s32 Oam_CopyTiles(u16 tile, u32 colours256, const void *tiles, u32 count)
{
    void *destination;

    if (tiles == NULL)
        return OAM_FAILED;
    destination = ObjTileAddress(tile);
    if (destination == NULL)
        return OAM_FAILED;
    gIwramCopy(destination, tiles, count * TILE_BYTES);
    return 0;
}

/* rom:0x145CC0 -- an empty hook that answers 0. */
s32 Tiles_UnusedZero(void)
{
    return 0;
}

/* rom:0x145CC4 -- `count` tiles from `tile` filled with one colour index
 * (doubled into both nibbles for 16-colour tiles); -1 in the
 * two-dimensional mapping. */
s32 Tiles_FillColour(u16 tile, u32 colours256, u32 index, u32 count)
{
    void *destination = ObjTileAddressForFill(tile);

    if (destination != NULL)
    {
        SPREAD_COLOUR_INDEX(index, colours256);
        Memory_Fill(destination, index, count * TILE_BYTES, BY_WORDS);
        return 0;
    }
    return OAM_FAILED;
}
