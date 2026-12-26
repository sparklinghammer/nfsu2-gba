/* The player's own car over the link (augmented build only; scripts/build_augmented.py).
 *
 * A linked race needs none of the player's cars: the one driven is picked in a list of its
 * own (gLinkCarChoice), without the parts of any. So the link's garage makes car 6 the current
 * one (Garage_Open, FIRST_CAR), and that stays until the main menu gives the player's back.
 * Two things are read in between, and the cartridge has them wrong:
 *
 * - the race lights the windows with the tint fitted on car 6;
 * - the results write the save with car 6 as the current car, so the player finds it in place
 *   of their own at the next start of the game.
 *
 * Here both are the player's car's, which the context keeps (savedCurrentCar). gCurrentCar
 * itself stays 6 during the race, as on the cartridge. Nothing of this goes through the cable,
 * and nothing that the race works out reads it: the other console may be the cartridge. */
#include "global.h"
#include "cars.h"
#include "front_end.h"
#include "game_state.h"
#include "link_exchange.h"
#include "race.h"
#include "save.h"

/* In place of RaceScene_OpenCareer's LineInterrupt_EnableAgain, which comes after the paint and
 * the tint of the race. */
void LinkCar_TintRace(struct World *world, const struct SceneDescription *scene)
{
    if (gLinkMode != LINK_NONE)
        gPlayerTints[0] = gWindowTint =
            gCarProfiles[gContext->savedCurrentCar].partLevels[LOOK_TINT];
    LineInterrupt_EnableAgain(world, scene);
}

/* In place of Results_Open's Save_Write. */
bool32 LinkCar_SaveResults(void)
{
    if (gContext->linkResults != 0)
        gCurrentCar = gContext->savedCurrentCar;
    return Save_Write();
}
