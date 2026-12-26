/* rom:0x1453D4..0x145434 -- the engine layer's sprites: an entry's mode
 * and mosaic (include/engine_oam.h describes the shadow). */
#include "global.h"
#include "engine_oam.h"

/* rom:0x1453D4 -- a sprite's mode (normal, blended, window). */
s32 Oam_SetMode(u32 sprite, u32 mode)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->objMode = mode;
    return 0;
}

/* rom:0x145404 -- a sprite's mosaic on or off. */
s32 Oam_SetMosaic(u32 sprite, u32 on)
{
    struct OamEntry *entry;

    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    entry = &gOamShadow[sprite];
    entry->mosaic = on;
    return 0;
}
