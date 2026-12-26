/* rom:0x102E60..0x102EC4 -- the player's neons before a race.
 *
 * One byte a player at gPlayerNeons (0x03006134) says whether the car's neons
 * are lit; Garage_LoadNeons then loads them (specs/NFSU2_MODEL_FORMAT.md §8dg
 * and specs/NFSU2_CUSTOMISATION.md). */
#include "global.h"
#include "cars.h"
#include "link_exchange.h"
#include "race.h"

/* rom:0x102E60 -- the player's neon byte set, then the neons loaded:
 * always on in a link race, otherwise from the car's profile (byte 11,
 * §8dg). */
void Car_CopyNeons(struct World *world, s32 unused)
{
    if (gLinkMode)
        gPlayerNeons[gPlayerIndex] = 1;
    else
        gPlayerNeons[gPlayerIndex] = gCarProfiles[gGarageCar].partLevels[LOOK_NEON];
    Garage_LoadNeons(world);
}
