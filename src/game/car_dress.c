/* rom:0x103EC4..0x1043A8 -- the player's car dressed again, its rims, and
 * the whole staged anew.
 *
 * The player's slot in the world's entity array takes the car's atlas,
 * dressed by Car_SetUp (car_setup.c), its mesh and its spoiler, or in a
 * link race the opponent record of the link's car (as in
 * asm/race_set_up_cars.s). The rims (specs/NFSU2_MODEL_FORMAT.md,
 * "Staging: a block of its own" and "The draw: thirty by thirty, turned"):
 * the profile's rim choice names a 40 x 40 asset, decoded and staged into a
 * block of the car's state; each frame its middle 30 x 30, turned by the
 * wheel's angle, is blitted onto both wheels of the atlas at once. Readings
 * by the code. */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "car_data.h"
#include "cars.h"
#include "memory.h"
#include "palette.h"
#include "pictures.h"
#include "race.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "link_exchange.h"
#include "model_numbers.h"

extern const u8 Render_BlitTurned[];        /* its bytes in the cartridge
                                               (src/game/render_blit.c) */

#define PLAYERS         1
#define SLOT_ATLAS      0x08
#define SPOILER_FIRST   (MODEL_SPOILER_1 - 2)    /* a spoiler counts the models from 0, and
                                                   the profile its spoilers from 1 */
#define SPOILER         4           /* the profile's byte for the spoiler */
#define RIM             5           /* the profile's byte for the rim, 0-based */
#define RIM_CHOICES     36          /* the car's first rim choice */
#define NOTHING         (-1)
#define ATLAS_WIDTH     256
#define RIM_STAGE_ADD   0xB0        /* a rim's texel lands on the grey ramp */
#define RIM_STAGE_KEY   0x10        /* and its 0x10 becomes 0 */
/* A routine of the IWRAM renderer is called by its index: its distance
 * from the renderer's first routine, in words (draw_pages.c). */
#define RIM_BLITTER     IWRAM_ROUTINE(Render_BlitTurned)

/* The car's rim placement: the first of the two its rim choice names. */
static inline const struct PartPlacement *RimPlacement(const struct Entity *slot)
{
    s32 car = slot->carModel;
    struct CarProfile *profile = &gCarProfiles[gGarageCar];

    const struct PartChoice *choice = &sPartChoices[car][RIM_CHOICES];

    choice += profile->partLevels[RIM - 1];
    return &sPartPlacements[choice->first];
}

/* Each player's paint put in the palette's shadow: car_effects.c's
 * Palette_LoadPlayerPaints, inlined. */
static inline void LoadPaints(void)
{
    s32 i;

    for (i = 0; i < PLAYERS; i++)
        Palette_CopyToShadow(PAINT_FIRST + i * 16,
                     &sPaintColours[(sCarModels[gPlayerCars[i]].paintRow << 8)
                                        + (gPlayerPaints[i] << 4)], 16);
}

/* The player's neons put in the palette: car_effects.c's Garage_LoadNeons,
 * inlined. */
static inline void LoadNeons(void)
{
    s32 neon = -1;
    const u16 *colours;

    if (!gLinkMode)
    {
        neon = gPlayerNeons[gPlayerIndex];
        if (neon < 0)
            neon = 0;
        if (neon > 7)
            neon = 7;
        neon--;
    }
    if (neon < 0)
    {
        s32 entry;

        for (entry = NEON_FIRST; entry <= NEON_LAST; entry++)
            Palette_WriteEntry(entry, 0, 0, 0);
    }
    else
    {
        colours = &sNeonPalettes[neon][NEON_SHADE];
        Palette_LoadRun(NEON_FIRST, colours, NEON_COLOURS);
        Palette_CopyToShadow(NEON_FIRST, colours, NEON_COLOURS);
    }
}

/* rom:0x103EC4 -- the player's car dressed again in its slot: its atlas,
 * its paint, its garage mesh (with or without a front bumper) and its
 * spoiler; in a link race the link car's mesh and page, without a
 * spoiler. */
void Car_DressPlayer(struct World *world)
{
    struct Entity *slot = &world->entities[gPlayerIndex];
    s32 dressed;

    if (gLinkMode)
        gLinkCarChoice = gPlayerCars[gPlayerIndex];
    else
    {
        const struct CarModel *model = &sCarModels[gPlayerCars[gPlayerIndex]];

        slot->picture = model->atlas;
    }
    dressed = Car_SetUp(world, gPlayerIndex);
    LoadPaints();
    if (!gLinkMode)
    {
        slot->atlas = gAtlasBlock[0];
        slot->flags |= SLOT_ATLAS;
        if (dressed)
            slot->mesh = sCarModels[gPlayerCars[gPlayerIndex]].garageDressedMesh;
        else
            slot->mesh = sCarModels[gPlayerCars[gPlayerIndex]].garageMesh;
        if (gCarProfiles[gGarageCar].partLevels[SPOILER - 1])
            slot->spoiler = gCarProfiles[gGarageCar].partLevels[SPOILER - 1] + SPOILER_FIRST;
        else
            slot->spoiler = 0;
    }
    else
    {
        slot->spoiler = 0;
        slot->mesh = sOpponents[gLinkCarChoice].mesh;
        slot->picture = sOpponents[gLinkCarChoice].page;
    }
}

/* rom:0x104054 -- the rim drawn on both wheels of the atlas: the middle of
 * the staged rim (an eighth of its size cut off each side) turned by the
 * wheel's angle, at the first wheel's placement and, second texels on, at
 * the second's. Nothing without an atlas, in a race of modes 8 to 12 or in
 * a link race, or for a car without rims. */
void Car_DrawRims(struct World *world, struct Entity *slot)
{
    s32 origin[4];
    s32 square[8];
    u8 **atlas = &slot->atlas;
    const struct PartPlacement *place;
    const struct PictureEntry *entry;
    struct CarState *state;
    const u8 *centre;
    s32 width;
    s32 height;
    s32 angle;
    s32 left;
    s32 right;
    s32 top;
    s32 bottom;
    s32 spanX;
    s32 spanY;
    s32 second;

    if (*atlas == NULL)
        return;
    if (Race_IsLinked())
        return;
    if (gLinkMode)
        return;
    place = RimPlacement(slot);
    if (place->x == NOTHING)
        return;
    entry = &world->assetDirectory[place->asset];
    state = slot->car;
    width = entry->width;
    height = entry->height;
    angle = state->wheelAngle >> 8;
    left = width >> 3;
    right = width - left;
    top = height >> 3;
    bottom = height - top;
    centre = state->rims + (height >> 1) * width + (width >> 1);
    square[0] = place->x + left;
    square[1] = place->y + top;
    square[2] = place->x + right;
    square[3] = place->y + bottom;
    square[4] = Math_Cos(angle) * 4;
    square[5] = Math_Sin(angle) * 4;
    square[6] = -Math_Sin(angle) * 4;
    square[7] = Math_Cos(angle) * 4;
    spanX = (left - right) * 2;
    spanY = (top - bottom) * 2;
    second = (place[1].y - place->y) * ATLAS_WIDTH + (place[1].x - place->x);
    angle = -angle;
    origin[0] = spanX * Math_Cos(angle) + spanY * Math_Sin(angle);
    origin[1] = spanX * -Math_Sin(angle) + spanY * Math_Cos(angle);
    Render_CallBlitter(RIM_BLITTER, *atlas, square, ATLAS_WIDTH, centre, origin, width, second);
}

/* rom:0x10421C -- the rim decoded into a block of the car's state, staged
 * onto the grey ramp, and drawn. Nothing in a race of modes 8 to 12 or in a
 * link race. */
void Car_SetUpRims(struct World *world, struct Entity *slot)
{
    const struct PartPlacement *place;
    const struct PictureEntry *entry;
    const u8 *source;
    struct CarState *state;
    s32 bytes;
    s32 link;

    if (Race_IsLinked())
        return;
    link = gLinkMode;
    if (link)
        return;
    place = RimPlacement(slot);
    entry = &world->assetDirectory[place->asset];
    source = world->bank + entry->offset;
    state = slot->car;
    bytes = entry->width * entry->height;
    state->rims = Memory_Allocate(bytes);
    Asset_Decode(source, state->rims);
    Atlas_Stage(state->rims, bytes, RIM_STAGE_ADD, RIM_STAGE_KEY, link);
    Car_DrawRims(world, slot);
}

/* rom:0x1042E0 -- the player's car staged anew: the old atlas and rim
 * blocks given back, the car dressed again, its rims set up and its neons
 * loaded. */
void Car_StageAtlas(struct World *world)
{
    struct CarState *state;

    if (gAtlasBlock[0])
    {
        Memory_Free(gAtlasBlock[0]);
        gAtlasBlock[0] = NULL;
    }
    Car_DressPlayer(world);
    {
        /* matching: the slot's address summed as numbers, the index's
           product first, as the cartridge adds them */
        struct Entity *slot =
            (struct Entity *)(gPlayerIndex * sizeof(struct Entity) + (u32)world->entities);

        state = slot->car;
    }
    if (state != NULL && state->rims != NULL)
    {
        Memory_Free(state->rims);
        state->rims = NULL;
    }
    Car_SetUpRims(world, &world->entities[gPlayerIndex]);
    LoadNeons();
}
