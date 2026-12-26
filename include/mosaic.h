/* REG_MOSAIC (0x0400004C) and its shadow at gMosaicShadow (0x030066E8), which
 * the engine layer's two mosaic setters write: Layers_SetMosaicSize for the
 * backgrounds (src/game/engine_layer_setup.c) and Oam_SetMosaicSize for the
 * sprites (src/game/engine_oam.c). Each sets its byte's two four-bit sizes
 * and copies the whole halfword to the register. Written as bitfields, the
 * two stores of a byte come out as one byte built from both values, the mask
 * 15 loaded before the second value is shifted, as in the cartridge; an OR of
 * the two values written out loads the mask after the shift. Included after
 * global.h. */
#ifndef GUARD_MOSAIC_H
#define GUARD_MOSAIC_H

#include "gba_registers.h"

struct MosaicShadow
{
    u8 bgWidth:4;               /* bits 0-3: the backgrounds' horizontal size, less one */
    u8 bgHeight:4;              /* bits 4-7: their vertical size */
    u8 objWidth:4;              /* bits 8-11: the sprites' horizontal size */
    u8 objHeight:4;             /* bits 12-15: their vertical size */
};

extern struct MosaicShadow gMosaicShadow;       /* the shadow of MOSAIC */

#define MOSAIC_MAX          15

#endif /* GUARD_MOSAIC_H */
