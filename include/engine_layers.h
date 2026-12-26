/* The display registers the engine layer's background routines write
 * (src/game/engine_layers.c, engine_layer_setup.c and engine_layer_maps.c),
 * and the map and tile addresses they work out. */
#ifndef GUARD_ENGINE_LAYERS_H
#define GUARD_ENGINE_LAYERS_H

/* DISPCNT (0x04000000). Packed so that its fields are read and written a
 * byte at a time, as the cartridge does (agbcc reads a field of a
 * structure aligned on four with a whole word). */
struct DisplayControl
{
    u8 mode:3;              /* bits 0-2: the video mode */
    u8 cgbMode:1;
    u8 frame:1;             /* bit 4: the bitmap page shown */
    u8 hblankFree:1;
    u8 objMapping:1;
    u8 forcedBlank:1;
    u8 bg0:1;               /* bits 8-11: the four layers shown */
    u8 bg1:1;
    u8 bg2:1;
    u8 bg3:1;
    u8 obj:1;
    u8 windows:3;
} __attribute__((packed));

/* BG0CNT to BG3CNT (0x04000008), two bytes each: packed, since agbcc
 * rounds a structure up to four bytes and reads it by words otherwise. */
struct BackgroundControl
{
    u8 priority:2;
    u8 charBase:2;          /* the tiles, in blocks of 16 KB */
    u8 unused:2;
    u8 mosaic:1;
    u8 colours256:1;        /* 1: tiles of 64 bytes, else 32 */
    u8 screenBase:5;        /* the map, in blocks of 2 KB */
    u8 wrap:1;              /* the affine layers' wrapping */
    u8 size:2;
} __attribute__((packed));

/* BG0HOFS to BG3VOFS (0x04000010). */
struct BackgroundOffset
{
    u16 x;
    u16 y;
};

/* BG2PA to BG2Y (0x04000020) and BG3PA to BG3Y (0x04000030). */
struct BackgroundAffine
{
    s16 pa, pb, pc, pd;         /* +0x06: 8.8 */
    s32 x, y;                   /* +0x0C: 20.8 */
};

#define REG_DISPCNT_BITS    (*(volatile struct DisplayControl *)0x04000000)
#define REG_BGCNT           ((struct BackgroundControl *)0x04000008)
#define REG_BGOFS           ((struct BackgroundOffset *)0x04000010)
#define REG_BG2AFFINE       ((struct BackgroundAffine *)0x04000020)
#define REG_BG3AFFINE       ((struct BackgroundAffine *)0x04000030)
#define VRAM_ADDRESS        0x06000000
#define LAYER_FAILED        (-1)

/* A text layer's map entry by index (two bytes an entry). Inlined by the
 * routines that copy or fill entries; Layer_GetTextEntry is its own copy. */
static inline u16 *MapEntry(u32 layer, u16 index)
{
    return (u16 *)((REG_BGCNT[layer].screenBase << 11) + index * 2 + VRAM_ADDRESS);
}

/* An affine layer's map entry by index (a byte an entry). */
static inline u8 *MapByte(u32 layer, u16 index)
{
    return (u8 *)((REG_BGCNT[layer].screenBase << 11) + index + VRAM_ADDRESS);
}

/* A layer's tile by number. */
static inline u8 *Tile(u32 layer, u16 tile)
{
    u32 at = REG_BGCNT[layer].charBase;

    at <<= 14;      /* matching: the base shifted in place, not in the expression */
    if (REG_BGCNT[layer].colours256)
        at += tile << 6;
    else
        at += tile << 5;
    at += VRAM_ADDRESS;
    return (u8 *)at;
}

/* ---- the variables */

extern s16 gAffineCentreX;                  /* the affine layers' centre */
extern s16 gAffineCentreY;

#endif /* GUARD_ENGINE_LAYERS_H */
