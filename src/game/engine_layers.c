/* rom:0x1418DC..0x1419DC -- the engine layer's first routines: one of the
 * four background layers shown or hidden (DISPCNT bits 8 to 11), and an
 * affine layer's matrix and offset. The layers' sizes and controls
 * follow in src/game/engine_layer_setup.c. */
#include "global.h"
#include "engine_layers.h"
#include "pictures.h"

/* rom:0x1418DC -- layer 0 to 3 shown (shown non-zero) or hidden; -1 for
 * any other layer. */
s32 Layer_SetVisible(u32 layer, s32 shown)
{
    switch (layer)
    {
    case 0:
        if (shown)
            REG_DISPCNT_BITS.bg0 = 1;
        else
            REG_DISPCNT_BITS.bg0 = 0;
        break;
    case 1:
        if (shown)
            REG_DISPCNT_BITS.bg1 = 1;
        else
            REG_DISPCNT_BITS.bg1 = 0;
        break;
    case 2:
        if (shown)
            REG_DISPCNT_BITS.bg2 = 1;
        else
            REG_DISPCNT_BITS.bg2 = 0;
        break;
    case 3:
        if (shown)
            REG_DISPCNT_BITS.bg3 = 1;
        else
            REG_DISPCNT_BITS.bg3 = 0;
        break;
    default:
        return LAYER_FAILED;
    }
    return 0;
}

/* rom:0x141964 -- an affine layer's matrix (8.8) and its offset: the
 * screen's centre (120, 120 in 8.8) less the rotation centre turned, less
 * (x, y). Layers 2 and 3 only; -1 for any other.
 *
 * Matching: the six registers are written once for each layer, and each
 * offset is built in its register in three statements. The compiler
 * allocates the two arms alike and its last jump pass merges them from
 * their ends, so that the cartridge has one copy after the choice of the
 * registers' address. A pointer chosen first and one copy of the body
 * give the same instructions in other registers: x is then read once and
 * loaded where it is used, not on entry, and the address of the centre's
 * x is a value of one block (the cartridge has it in ip, which only the
 * allocator of whole functions gives, when the low registers are taken).
 * Nothing is read back from the registers: they are not volatile here. */
s32 Layer_SetMatrixAndOffset(s32 layer, s32 pa, s32 pb, s32 pc, s32 pd, s32 x, s32 y)
{
    if (layer == 2)
    {
        REG_BG2AFFINE->pa = pa;
        REG_BG2AFFINE->pb = pb;
        REG_BG2AFFINE->pc = pc;
        REG_BG2AFFINE->pd = pd;
        REG_BG2AFFINE->x = 0x7800 - gAffineCentreX * pa;
        REG_BG2AFFINE->x -= x;
        REG_BG2AFFINE->x -= gAffineCentreY * pb;
        REG_BG2AFFINE->y = 0x7800 - gAffineCentreX * pc;
        REG_BG2AFFINE->y -= y;
        REG_BG2AFFINE->y -= gAffineCentreY * pd;
    }
    else if (layer == 3)
    {
        REG_BG3AFFINE->pa = pa;
        REG_BG3AFFINE->pb = pb;
        REG_BG3AFFINE->pc = pc;
        REG_BG3AFFINE->pd = pd;
        REG_BG3AFFINE->x = 0x7800 - gAffineCentreX * pa;
        REG_BG3AFFINE->x -= x;
        REG_BG3AFFINE->x -= gAffineCentreY * pb;
        REG_BG3AFFINE->y = 0x7800 - gAffineCentreX * pc;
        REG_BG3AFFINE->y -= y;
        REG_BG3AFFINE->y -= gAffineCentreY * pd;
    }
    else
        return LAYER_FAILED;
    return 0;
}
