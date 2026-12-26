/* rom:0x10355C..0x103BFC -- a car's atlas decoded and dressed with its parts.
 *
 * Car_SetUp (specs/NFSU2_MODEL_FORMAT.md, "What the set-up does with the
 * table" and "Two cars take no parts") decodes the car's atlas into a block
 * of its own, then reads the car's 51-byte profile one byte at a time: for
 * each byte that is not 0 it pastes one choice of the car's part record
 * (sPartChoices: 18 cars of 104 choices) into the atlas -- front bumper,
 * rear bumper, side skirt, hood scoop, vinyl, roof scoop -- then lays the
 * colour ramps and the neons. Cars 0 and 7 take no parts: they wear a
 * fixed livery when the player's car is 0 or 7. The pasting is
 * car_parts.c's Atlas_PastePlacements, which the cartridge has inlined here. */
#include "global.h"
#include "world.h"
#include "car_data.h"
#include "cars.h"
#include "memory.h"
#include "pictures.h"
#include "link_exchange.h"
#include "race.h"

#define NOTHING         (-1)
#define KIND_RAMP_E0    14
#define KIND_RAMP_F0    15
#define ALL             (-1)        /* no bound: every texel but the key is pasted */

/* The profile's bytes (partLevels[byte - 1]) and the choice before each
 * range: the bytes are 1-based. */
#define FRONT_BUMPER    1
#define REAR_BUMPER     2
#define SIDE_SKIRT      3
#define VINYL           6
#define HOOD_SCOOP      9
#define ROOF_SCOOP      10
#define NEONS           11
#define BEFORE_FRONT_BUMPERS    (-1)
#define BEFORE_REAR_BUMPERS     11
#define BEFORE_SIDE_SKIRTS      23
#define BEFORE_HOOD_SCOOPS      29
#define BEFORE_ROOF_SCOOPS      54
#define BEFORE_VINYLS           61
#define NEON_CHOICE             61
#define LIVERY_FIRST            0       /* car 0's livery */
#define LIVERY_SECOND           24      /* car 7's, two choices */

#define SECOND_BASE     0xC0
#define NEON_FILL       0xC1        /* the staged arches' value the neons light */
#define NEON_ADD        0x90

/* The placements of one choice pasted into the atlas: car_parts.c's
 * Atlas_PastePlacements, inlined. */
static inline void PasteChoice(const struct World *world, const struct PartChoice *choice,
                               u8 *atlas, s32 stride, s32 low, s32 high, s32 colour)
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

/* rom:0x10355C -- player's car set up in world: its atlas picture noted in
 * the player's entity, the atlas decoded into a new block and dressed with
 * the profile's parts, the ramps and the neons. Nothing in a link race (0);
 * otherwise whether a front bumper was pasted. */
s32 Car_SetUp(struct World *world, s32 player)
{
    s32 car = gPlayerCars[player];
    const struct CarModel *model = &sCarModels[car];
    /* matching: declared in the order of their stack slots */
    const struct PictureEntry *entry;
    s32 bytes;
    struct CarProfile *profile = &gCarProfiles[gGarageCar];
    s32 dressed = FALSE;
    u8 *atlas;
    struct Entity *entity;

    if (gLinkMode)
        return FALSE;
    entity = &world->entities[gPlayerIndex];
    entity->picture = model->atlas;
    entry = &world->assetDirectory[model->atlas];
    bytes = entry->width * entry->height;
    if (gAtlasBlock[0])
    {
        Memory_Free(gAtlasBlock[0]);
        gAtlasBlock[0] = (void *)dressed;          /* matching: NULL, from the slot of dressed */
    }
    atlas = Memory_Allocate(bytes);
    gAtlasBlock[0] = atlas;
    Asset_Decode(world->bank + entry->offset, atlas);
    if (car == 0 || car == 7)
    {
        if (gCurrentCar == 0)
        {
            PasteChoice(world, &sPartChoices[car][LIVERY_FIRST], atlas, entry->width, ALL, ALL, 0);
        }
        else if (gCurrentCar == 7)
        {
            PasteChoice(world, &sPartChoices[car][LIVERY_SECOND], atlas, entry->width, ALL, ALL, 0);
            PasteChoice(world, &sPartChoices[car][LIVERY_SECOND + 1], atlas, entry->width, ALL, ALL,
                        0);
        }
    }
    else
    {
        if (profile->partLevels[FRONT_BUMPER - 1])
        {
            dressed = TRUE;
            PasteChoice(world,
                        &sPartChoices[car][profile->partLevels[FRONT_BUMPER - 1]
                                           + BEFORE_FRONT_BUMPERS],
                        atlas, entry->width, ALL, ALL, 0);
        }
        /* matching: the row and the choice added as pointers from here on; the
           front bumper's choice is indexed */
        if (profile->partLevels[REAR_BUMPER - 1])
            PasteChoice(world,
                        sPartChoices[car] + profile->partLevels[REAR_BUMPER - 1]
                        + BEFORE_REAR_BUMPERS,
                        atlas, entry->width, ALL, ALL, 0);
        if (profile->partLevels[SIDE_SKIRT - 1])
            PasteChoice(world,
                        sPartChoices[car] + profile->partLevels[SIDE_SKIRT - 1]
                        + BEFORE_SIDE_SKIRTS,
                        atlas, entry->width, ALL, ALL, 0);
        if (profile->partLevels[HOOD_SCOOP - 1])
            PasteChoice(world,
                        sPartChoices[car] + profile->partLevels[HOOD_SCOOP - 1]
                        + BEFORE_HOOD_SCOOPS,
                        atlas, entry->width, 0x0F, 0x1F, 0);
        if (profile->partLevels[VINYL - 1])
            PasteChoice(world, sPartChoices[car] + profile->partLevels[VINYL - 1] + BEFORE_VINYLS,
                        atlas, entry->width, 0x10, 0x1F, 0);
        if (profile->partLevels[ROOF_SCOOP - 1])
            PasteChoice(world,
                        sPartChoices[car] + profile->partLevels[ROOF_SCOOP - 1]
                        + BEFORE_ROOF_SCOOPS,
                        atlas, entry->width, ALL, ALL, 0);
    }
    Atlas_ApplyColourBases(atlas, bytes, PAINT_FIRST + player % 3 * 16, SECOND_BASE);
    if (profile->partLevels[NEONS - 1])
        PasteChoice(world, &sPartChoices[car][NEON_CHOICE], atlas, entry->width, ALL, NEON_FILL,
                    NEON_ADD);
    return dressed;
}
