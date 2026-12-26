/* rom:0x1074EC..0x107694 -- a picture made of placements and a car's
 * parts pasted into its atlas, and a car's state changed.
 *
 * A part choice names a run of placements (specs/NFSU2_MODEL_FORMAT.md,
 * "Which rim, and where: the part table"): 8-byte records at sPartPlacements
 * (rom:0x77C828), each an (x, y) in the car's atlas and an asset of the
 * store, or x = -1 for nothing. Each asset is pasted by one of the three
 * routines the spec names: paste, spare a range, or only inside a range. The
 * key is 0, or 0xE0 and 0xF0 for an asset whose class byte (+0x20) is 14 or
 * 15.
 *
 * A parted picture (Atlas_PastePartedPicture) is a run of the same
 * placements named by a record's +0x14 (the first) and +0x16 (the
 * count), each pasted whole with key 0 and 0xC0 as the paste's last
 * argument. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "pictures.h"
#include "race.h"

/* A picture made of placements: a run of the part table's records. */
struct PartedPicture
{
    u8 unknown_00[0x14];
    s16 firstPlacement;         /* +0x14 */
    s16 placementCount;         /* +0x16 */
};

#define NOTHING         (-1)
#define KIND_RAMP_E0    14
#define KIND_RAMP_F0    15
#define PICTURE_RANGE   0xC0        /* the last argument of a picture's paste */

/* rom:0x1074EC -- a picture made of placements pasted into the atlas,
 * every texel but 0. */
void Atlas_PastePartedPicture(const struct World *world, const struct PartedPicture *picture,
                              u8 *atlas, s32 stride)
{
    const struct PartPlacement *place = &sPartPlacements[picture->firstPlacement];
    s32 count = picture->placementCount;

    if (count != 0)
    {
        /* matching: a loop by goto, which loop.c does not see as one; as
         * a for or a do-while, loop.c moves the range's set out of it and
         * the registers change. The range is a variable set in the body
         * before the paste, which puts it in r4 as on the cartridge. */
next:
        {
            const struct PictureEntry *asset = &world->assetDirectory[place->asset];
            u8 *dest = atlas + place->y * stride + place->x;
            s32 range = PICTURE_RANGE;

            Atlas_Paste(dest, stride, asset, world->bank, 0, range);
            place++;
        }
        count--;
        if (count != 0)
            goto next;
    }
}

/* rom:0x107558 -- the placements of one choice pasted into the atlas at
 * their positions: sparing low..high when both are given, only inside
 * high..high when low is negative, every texel when both are. */
void Atlas_PastePlacements(const struct World *world, const struct PartChoice *choice, u8 *atlas,
                           s32 stride, s32 low, s32 high, s32 colour)
{
    const struct PartPlacement *place = &sPartPlacements[choice->first];
    s32 count;

    for (count = choice->count; count != 0; count--)
    {
        if (place->x != NOTHING)
        {
            s32 key = 0;
            const struct PictureEntry *asset = &world->assetDirectory[place->asset];
            u8 *dest = atlas + place->y * stride + place->x;

            if (asset->palette == KIND_RAMP_E0)
                key = 0xE0;
            else if (asset->palette == KIND_RAMP_F0)
                key = 0xF0;
            if (low >= 0)
            {
                if (high >= 0)
                    Atlas_PasteSparing(dest, stride, asset, world->bank, key, colour, low, high);
            }
            else if (high < 0)
            {
                Atlas_Paste(dest, stride, asset, world->bank, key, colour);
            }
            else
            {
                Atlas_PasteInside(dest, stride, asset, world->bank, key, colour, high, high);
            }
        }
        place++;
    }
}

/* rom:0x107630 -- a car's gear set to state. A change clears its flameB
 * and, for the player's car, sets the context's playerShifted and playerChangedGear; nothing
 * changes while the race is held (RACE_HELD). */
void Car_SetState(struct CarState *car, s32 state)
{
    if (gRacePhase == RACE_HELD)
        return;
    if (car->gear != state)
    {
        if (car == gShownScreen.entities[gPlayerIndex].car)
        {
            gContext->playerShifted = 1;
            gContext->playerChangedGear = 1;
        }
        car->flameB = 0;
    }
    car->gear = state;
}
