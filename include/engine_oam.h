/* The engine layer's sprites (rom:0x14508C..0x1456EC): a shadow of the 128
 * OAM entries at gOamShadow (0x03006730), set field by field and copied to
 * OAM once a frame, and the 32 affine matrices that sit in its spare
 * halfwords. Every setter answers 0, or -1 for a sprite past 127 or a matrix
 * past 31. Included after global.h. */
#ifndef GUARD_ENGINE_OAM_H
#define GUARD_ENGINE_OAM_H

#include "gba_registers.h"
#include "engine_calls.h"
#include "mosaic.h"

/* OamEntry.affineMode: 2, which hides a sprite, is never set by name. */
#define OAM_PLAIN           0
#define OAM_AFFINE          1
#define OAM_AFFINE_DOUBLE   3       /* drawn in a box twice its size */

/* OamEntry.objMode */
#define OAM_OPAQUE          0
#define OAM_BLENDED         1

/* An OAM entry, by its bits. */
struct OamEntry
{
    u32 y:8;
    u32 affineMode:2;
    u32 objMode:2;
    u32 mosaic:1;
    u32 bpp:1;
    u32 shape:2;
    u32 x:9;
    u32 matrixNum:3;            /* with the two flips: the affine index, 0 to 31 */
    u32 hFlip:1;
    u32 vFlip:1;
    u32 size:2;
    u16 tile:10;
    u16 priority:2;
    u16 palette:4;
    u16 affine;
};

/* The same entry as four halfwords. */
struct OamWords
{
    u16 attr0;
    u16 attr1;
    u16 attr2;
    u16 affine;
};

/* An affine matrix: four entries' last halfwords, in 8.8 fixed point. */
struct OamMatrix
{
    u16 filler0[3];
    s16 pa;
    u16 filler1[3];
    s16 pb;
    u16 filler2[3];
    s16 pc;
    u16 filler3[3];
    s16 pd;
};

/* DISPCNT, by its bits. */
struct DisplayControl
{
    u16 mode:3;
    u16 cgbMode:1;
    u16 frame:1;
    u16 hblankFree:1;
    u16 objMapping:1;
    u16 forcedBlank:1;
    u16 bg0:1;
    u16 bg1:1;
    u16 bg2:1;
    u16 bg3:1;
    u16 obj:1;
    u16 window0:1;
    u16 window1:1;
    u16 objWindow:1;
};

typedef void (*CopyFunc)(void *destination, const void *source, u32 bytes);

extern struct OamEntry gOamShadow[];            /* the shadow of OAM */
extern u32 gSpriteFirstTile;                    /* the sprites' first tile */

#define REG_DISPCNT_BITS    (*(volatile struct DisplayControl *)0x04000000)
#define OAM_WORDS           ((struct OamWords *)gOamShadow)
/* matching: the shadow seen from one of its halfwords, so that the field's
 * offset falls in the literal and the index is shifted first, as in the
 * cartridge (OAM_WORDS[sprite].attr1 loads the base first). */
#define OAM_WORDS_FROM(field) ((struct OamWords *)&OAM_WORDS[0].field)
/* matching: an entry's address built from bytes, which keeps the index
 * in the argument's register as the cartridge does (&shadow[sprite]
 * gives the base that register instead). */
#define OAM_ENTRY_AT(sprite) ((struct OamEntry *)((u8 *)gOamShadow + (sprite) * 8))
/* An entry's position seen as its first two halfwords' bitfields
 * (Oam_SetPosition): x is stored as a halfword's low nine bits, its
 * value masked before the old halfword is read, as in the cartridge;
 * struct OamEntry's word-wide fields read the halfword first. */
struct OamPosition
{
    u16 y:8;                    /* attr0, bits 0-7 */
    u16 attr0High:8;
    u16 x:9;                    /* attr1, bits 0-8 */
    u16 attr1High:7;
};
#define OAM_POSITION_AT(sprite) ((struct OamPosition *)((u8 *)gOamShadow + (sprite) * 8))
#define OAM_MATRICES        ((struct OamMatrix *)gOamShadow)
#define SPRITES             128
#define MATRICES            32
#define HIDDEN_Y            160
#define OAM_FAILED          (-1)

/* The setters (engine_oam*.c, engine_obj_tiles.c). */
s32 Oam_SetFlips(u32 sprite, u32 flips);
s32 Oam_SetPalette(u32 sprite, u16 palette);
s32 OamMatrix_RotateScale(u32 matrix, s32 scaleX, s32 scaleY, s32 angle);

#define OBJ_VRAM            0x06010000
#define TILE_BYTES          32

/* A tile's address, or NULL in the two-dimensional mapping. Written once
 * and inlined: the copies keep their test of NULL, which can no
 * longer fail, as the cartridge does. */
static inline void *ObjTileAddress(u16 tile)
{
    void *address;

    if (!REG_DISPCNT_BITS.objMapping)
        address = NULL;
    else
        address = (void *)((u16)(tile + gSpriteFirstTile) * TILE_BYTES + OBJ_VRAM);
    return address;
}

/* The same address for the fills, written with an early return.
 *
 * matching: with ObjTileAddress's if/else, the NULL is set in a register
 * and the jump past it is threaded into the failure only after register
 * allocation, so the set stays; the cartridge's fills jump from the
 * mapping test straight to the failure. The copies keep the if/else. */
static inline void *ObjTileAddressForFill(u16 tile)
{
    if (!REG_DISPCNT_BITS.objMapping)
        return NULL;
    return (void *)((u16)(tile + gSpriteFirstTile) * TILE_BYTES + OBJ_VRAM);
}

/* A colour index repeated over a word, for a fill: into both nibbles of
 * a byte for 16-colour tiles, then into every byte.
 *
 * matching: the do/while (0) of a macro of several statements leaves
 * loop notes after the last OR, and regmove.c's search for the index's
 * last use stops at them: the last OR stays in the index's own register
 * and is copied to the argument's, as on the cartridge. With the same
 * statements written out, regmove.c writes the last OR into the shift's
 * register (the index dies at the argument's copy), the index no longer
 * meets the byte count's r2, keeps its preference for r2 and pushes the
 * tile and the count out of theirs. */
#define SPREAD_COLOUR_INDEX(index, colours256) \
    do \
    { \
        if (!(colours256)) \
            (index) |= (index) << 4; \
        (index) |= (index) << 8; \
        (index) |= (index) << 16; \
    } while (0)

/* ---- engine_oam.c */

/* A sprite's affine index (0 to 31). */
s32 Oam_SetAffineIndex(u32 sprite, u16 index);
s32 Oam_SetShape(u32 sprite, u32 kind);
/* Sprites from `first` hidden (below the screen) and their affine mode cleared. */
s32 Oam_HideRange(u32 first, s32 count);
/* A sprite's affine mode. */
s32 Oam_SetAffineMode(u32 sprite, u32 mode);
/* The shadow copied to OAM. */
s32 Oam_Flush(void);
/* The sprites set up from a first tile. */
s32 Oam_SetUp(s32 firstTile, s32 unused);
/* A sprite hidden below the screen, its affine mode cleared (no range check). */
s32 Oam_Hide(u32 sprite);
/* The sprites' tiles mapped in one dimension or two. */
s32 Oam_SetMapping(u32 oneDimensional);

/* ---- engine_oam_attrs.c */

/* A sprite of 256 colours (1) or 16 (0). */
s32 Oam_SetColours256(u32 sprite, u32 on);
s32 Oam_SetShapeType(u32 sprite, u32 shape);
/* A sprite's first tile, counted from the sprites' own. */
s32 Oam_SetTile(u32 sprite, u16 tile);

/* ---- engine_oam_modes.c */

/* A sprite's mode (normal, blended, window). */
s32 Oam_SetMode(u32 sprite, u32 mode);
/* A sprite's mosaic on or off. */
s32 Oam_SetMosaic(u32 sprite, u32 on);

/* ---- engine_oam_words.c */

/* A sprite's position. */
s32 Oam_SetPosition(u32 sprite, u16 x, u16 y);

/* ---- engine_obj_tiles.c */

/* `count` tiles from `tiles` to the sprites' VRAM from `tile`. */
s32 Oam_CopyTiles(u16 tile, u32 colours256, const void *tiles, u32 count);

#endif /* GUARD_ENGINE_OAM_H */
