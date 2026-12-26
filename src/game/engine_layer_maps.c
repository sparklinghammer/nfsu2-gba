/* rom:0x141E68..0x1424E4 -- the engine layer's background scrolls,
 * rotations, maps and tiles: a text layer's scroll; an affine layer
 * turned and scaled about a centre, or given a transform's rotation; the
 * centre itself; the bitmap page shown; a text layer's map entries (two
 * bytes each) and an affine layer's (one byte each) found, copied and
 * filled; a layer's tile found, and tiles copied into it. The mosaic size
 * before them is in src/game/engine_layer_setup.c;
 * the palette loaders follow in src/game/engine_palette.c. */
#include "global.h"
#include "engine_layers.h"
#include "fixed_math.h"
#include "memory.h"
#include "pictures.h"

/* rom:0x141E68 -- a text layer's scroll. */
s32 Layer_SetScroll(u32 layer, s32 x, s32 y)
{
    REG_BGOFS[layer].x = x;
    REG_BGOFS[layer].y = y;
    return 0;
}

/* rom:0x141E7C -- an affine layer turned by `angle` (a turn is 0x4000)
 * and scaled (8.8) about (centreX, centreY). Only layer 2 is written:
 * layer 3 is accepted and left as it is, any other refused. */
s32 Layer_RotateScale(s32 layer, s32 scaleX, s32 scaleY, s32 angle, s32 centreX, s32 centreY)
{
    s32 cx = centreX * scaleX;
    s32 cy = centreY * scaleY;
    s32 ox = gAffineCentreX * scaleX;
    s32 oy = gAffineCentreY * scaleY;

    switch (layer)
    {
    case 2:
        REG_BG2AFFINE->pa = Math_Cos(angle) * scaleX >> 14;
        REG_BG2AFFINE->pb = Math_Sin(angle) * scaleY >> 14;
        REG_BG2AFFINE->pc = -Math_Sin(angle) * scaleX >> 14;
        REG_BG2AFFINE->pd = Math_Cos(angle) * scaleY >> 14;
        REG_BG2AFFINE->x = (cx * Math_Cos(angle) >> 14) + ox + (cy * Math_Sin(angle) >> 14);
        REG_BG2AFFINE->y = oy + (cx * -Math_Sin(angle) >> 14) + (cy * Math_Cos(angle) >> 14);
        break;
    case 3:
        break;
    default:
        return LAYER_FAILED;
    }
    return 0;
}

/* rom:0x141F64 -- an affine layer given the rotation of a transform
 * (engine_matrix.c): its first two rows, 1.14 brought to 8.8, the third
 * row as the offset. */
s32 Layer_SetTransform(s32 layer, const s32 *m)
{
    return Layer_SetMatrixAndOffset(layer, m[0] >> 6, m[1] >> 6, m[3] >> 6, m[4] >> 6, m[6] >> 6,
                                    m[7] >> 6);
}

/* rom:0x141F94 -- the affine layers' centre; `layer` is not read. */
s32 Layer_SetAffineCentre(s32 layer, s16 x, s16 y)
{
    gAffineCentreX = x;
    gAffineCentreY = y;
    return 0;
}

/* rom:0x141FA8 -- the bitmap page shown, 0 or 1 (system_setup.c). */
s32 Bitmap_ShowPage(u32 page)
{
    if (page > 1)
        return LAYER_FAILED;
    REG_DISPCNT_BITS.frame = page;
    return 0;
}

/* rom:0x141FD0 -- a text layer's map entry by index. */
u16 *Layer_GetTextEntry(u32 layer, u16 index)
{
    return MapEntry(layer, index);
}

/* rom:0x141FF0 -- a text layer's map entry at a tile column and row. */
u16 *Layer_GetTextEntryAt(u32 layer, u16 x, u16 y)
{
    return MapEntry(layer, x + (Layer_GetWidth(layer) / 8) * y);
}

/* rom:0x142030 -- `count` entries copied into a text layer's map from an
 * index. */
s32 Layer_CopyTextEntries(u32 layer, u16 index, const u16 *entries, u16 count)
{
    u16 *map;

    if (entries == NULL)
        return LAYER_FAILED;
    map = MapEntry(layer, index);
    if (map != NULL)
    {
        Memory_Copy(map, entries, count * 2, BY_HALFWORDS);
        return 0;
    }
    return LAYER_FAILED;
}

/* rom:0x142078 -- `count` entries copied into a text layer's map from a
 * tile column and row. */
s32 Layer_CopyTextEntriesAt(u32 layer, u16 x, u16 y, const u16 *entries, u16 count)
{
    u16 index = x + (Layer_GetWidth(layer) / 8) * y;
    u16 *map;

    if (entries == NULL)
        return LAYER_FAILED;
    map = MapEntry(layer, index);
    if (map != NULL)
    {
        Memory_Copy(map, entries, count * 2, BY_HALFWORDS);
        return 0;
    }
    return LAYER_FAILED;
}

/* rom:0x1420E8 -- a rectangle of a text layer's map, from tile column x
 * and row y, copied from (fromX, fromY) of a larger map `pitch` entries
 * wide. The ninth argument is not read. */
s32 Layer_CopyTextRect(u32 layer, u16 x, u16 y, u16 width, u16 height, u16 fromX, u16 fromY,
                 u16 pitch, s32 unused, const u16 *entries)
{
    u16 columns = Layer_GetWidth(layer) / 8;
    u16 index = x + columns * y;
    u16 *map;
    const u16 *source;
    u16 i;
    u16 j;

    if (entries == NULL)
        return LAYER_FAILED;
    map = MapEntry(layer, index);
    source = entries + pitch * fromY + fromX;
    if (map != NULL)
    {
        for (j = 0; j < height; j++)
        {
            const u16 *from = source;
            u16 *at = map;

            for (i = 0; i < width; i++)
                *at++ = *from++;
            source += pitch;
            map += columns;
        }
    }
    return 0;
}

/* rom:0x1421C4 -- an affine layer's map entry by index. */
u8 *Layer_GetAffineEntry(u32 layer, u16 index)
{
    return MapByte(layer, index);
}

/* rom:0x1421E4 -- an affine layer's map entry at a tile column and row. */
u8 *Layer_GetAffineEntryAt(u32 layer, u16 x, u16 y)
{
    return MapByte(layer, x + (Layer_GetWidth(layer) / 8) * y);
}

/* rom:0x142224 -- `count` entries copied into an affine layer's map from
 * an index. */
s32 Layer_CopyAffineEntries(u32 layer, u16 index, const u8 *entries, u16 count)
{
    u8 *map;

    if (entries == NULL)
        return LAYER_FAILED;
    map = MapByte(layer, index);
    if (map != NULL)
    {
        Memory_Copy(map, entries, count, BY_BYTES);
        return 0;
    }
    return LAYER_FAILED;
}

/* rom:0x142268 -- `count` entries copied into an affine layer's map from
 * a tile column and row. */
s32 Layer_CopyAffineEntriesAt(u32 layer, u16 x, u16 y, const u8 *entries, u16 count)
{
    u16 index = x + (Layer_GetWidth(layer) / 8) * y;
    u8 *map;

    if (entries == NULL)
        return LAYER_FAILED;
    map = MapByte(layer, index);
    if (map != NULL)
    {
        Memory_Copy(map, entries, count, BY_BYTES);
        return 0;
    }
    return LAYER_FAILED;
}

/* rom:0x1422D8 -- a rectangle of an affine layer's map copied from a
 * larger map, as Layer_CopyTextRect does for a text layer. */
s32 Layer_CopyAffineRect(u32 layer, u16 x, u16 y, u16 width, u16 height, u16 fromX, u16 fromY,
                 u16 pitch, s32 unused, const u8 *entries)
{
    u16 columns = Layer_GetWidth(layer) / 8;
    u16 index = x + columns * y;
    u8 *map;
    const u8 *source;
    u16 i;
    u16 j;

    if (entries == NULL)
        return LAYER_FAILED;
    map = MapByte(layer, index);
    source = entries + pitch * fromY + fromX;
    if (map != NULL)
    {
        for (j = 0; j < height; j++)
        {
            const u8 *from = source;
            u8 *at = map;

            for (i = 0; i < width; i++)
                *at++ = *from++;
            source += pitch;
            map += columns;
        }
    }
    return 0;
}

/* rom:0x1423AC -- a rectangle of an affine layer's map filled with one
 * entry. */
s32 Layer_FillAffineRect(u32 layer, u16 x, u16 y, u16 width, u16 height, u8 entry)
{
    u16 columns = Layer_GetWidth(layer) / 8;
    u16 index = x + columns * y;
    u8 *row = MapByte(layer, index);
    u16 i;
    u16 j;

    if (row != NULL)
    {
        for (j = 0; j < height; j++)
        {
            u8 *at = row;

            for (i = 0; i < width; i++)
                *at++ = entry;
            row += columns;
        }
    }
    return 0;
}

/* rom:0x142444 -- a layer's tile by number. */
u8 *Layer_GetTile(u32 layer, u16 tile)
{
    return Tile(layer, tile);
}

/* rom:0x142478 -- `count` tiles copied into a layer's tile base from tile
 * number `tile`: 32 bytes a tile in 16 colours, 64 in 256.
 *
 * matching: the shape follows the cartridge's blocks. The first failure
 * stays where it is tested and the second jumps back to it (a goto; two
 * returns place it after the second test). Each size has its own copy and
 * its own return: a copy that ended its block would get flow.c's no-op
 * `use` after it, which keeps jump.c from merging the two copies' common
 * end as the cartridge's code is merged, and the two copies give `tiles`
 * the references that put it first in global.c's order (r4). The 16-colour
 * case is tested first, as the cartridge's branch says. */
s32 Layer_CopyTiles(u32 layer, u16 tile, const void *tiles, u32 count)
{
    u8 *at;

    if (tiles == NULL)
    {
fail:
        return LAYER_FAILED;
    }
    at = Tile(layer, tile);
    if (at == NULL)
        goto fail;
    if (!REG_BGCNT[layer].colours256)
    {
        Memory_Copy(at, tiles, count << 5, BY_WORDS);
        return 0;
    }
    Memory_Copy(at, tiles, count << 6, BY_WORDS);
    return 0;
}
