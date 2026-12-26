/* rom:0x10E844..0x10E900 -- small routines of the race's states: a picture of
 * the title, a test of gCarListRow (0x03006218), the music a car plays, the
 * place of a car in the cars' list and bit 1 set in five HUD pieces. Readings
 * by the code. (The routines after them are in race_state_hooks.c.) */
#include "global.h"
#include "world.h"
#include "career.h"
#include "hud.h"
#include "link.h"
#include "race.h"
#include "sound.h"
#include "track.h"
#include "cars.h"
#include "pictures.h"
#include "link_exchange.h"
#include "screens.h"

struct PartTrial;

#define CAR_COUNT_LIST  18

/* rom:0x10E844 -- World_FreeBlocks (title_effects.c) on the screen. */
void RaceHooks_UnusedFreeBlocks(struct World *world)
{
    World_FreeBlocks(world);
}

/* rom:0x10E850 -- gCarListRow (0x03006218) outside 16 and 17. */
bool32 CarList_IsOrdinaryRow(void)
{
    if ((u32)(gCarListRow - 16) <= 1)
        return FALSE;
    return TRUE;
}

/* rom:0x10E868 -- 0x12 in a link game, or for a car the player owns
 * while gFirstCarBought (0x03006214) is clear; else 2. */
s32 CarList_GetRowCount(void)
{
    if (gLinkMode || (Car_GetOwned() && gFirstCarBought == 0))
        return 0x12;
    return 2;
}

/* rom:0x10E898 -- the row of the list at sGarageListCars (rom:0x78BEDC) that
 * holds `car`, or -1. */
s32 RaceCars_FindRow(s32 car)
{
    s32 i;

    for (i = 0; i < CAR_COUNT_LIST; i++)
    {
        if (sGarageListCars[i] == car)
            return i;
    }
    return -1;
}

/* rom:0x10E8BC -- row `i` of that list, or `i` itself in a link game. */
s32 RaceCars_GetRow(s32 i)
{
    if (gLinkMode != LINK_NONE)
        return i;
    return sGarageListCars[i];
}

/* rom:0x10E8DC -- bit 1 set in five HUD pieces from the sixth. */
void Hud_FlagFivePieces(struct World *world)
{
    struct AnimatorState *piece = &world->sprites.states[5];
    s32 i;
    /* matching: the bound in a variable. agbcc's loop pass then reverses
     * the loop into a count of 5 down to zero (subs; cmp #0; bne), set
     * after the hoisted 2, and r4, which the variable held before its
     * uses became constants, stays pushed: all as in the cartridge. With
     * the constant 5 it counts 4 down to 0 with bge. */
    s32 count = 5;

    for (i = 0; i < count; i++)
    {
        piece->flags |= 2;
        piece++;
    }
}
