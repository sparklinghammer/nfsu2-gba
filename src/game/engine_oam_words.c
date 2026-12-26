/* rom:0x145314..0x1453D4 -- the engine layer's sprites: an entry's four
 * attribute halfwords set one by one, and its position
 * (include/engine_oam.h describes the shadow). */
#include "global.h"
#include "engine_oam.h"

/* rom:0x145314 -- a sprite's first attribute word. */
s32 Oam_GetAttr0(u32 sprite, u16 value)
{
    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    OAM_WORDS[sprite].attr0 = value;
    return 0;
}

/* rom:0x145334 -- its second. */
s32 Oam_GetAttr1(u32 sprite, u16 value)
{
    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    OAM_WORDS_FROM(attr1)[sprite].attr0 = value;
    return 0;
}

/* rom:0x145354 -- its third. */
s32 Oam_GetAttr2(u32 sprite, u16 value)
{
    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    OAM_WORDS_FROM(attr2)[sprite].attr0 = value;
    return 0;
}

/* rom:0x145374 -- its affine word. */
s32 Oam_GetAffineWord(u32 sprite, u16 value)
{
    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    OAM_WORDS_FROM(affine)[sprite].attr0 = value;
    return 0;
}

/* rom:0x145394 -- a sprite's position: x in attr1's low nine bits, y in
 * attr0's low byte. */
s32 Oam_SetPosition(u32 sprite, u16 x, u16 y)
{
    if (sprite > SPRITES - 1)
        return OAM_FAILED;
    {
        struct OamPosition *entry = OAM_POSITION_AT(sprite);

        entry->x = x;
        entry->y = y;
    }
    return 0;
}
