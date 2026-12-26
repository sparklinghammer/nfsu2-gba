/* rom:0x101B08..0x101E24 -- small steps of setting a race's scene up.
 *
 * Clearing the pages and the blend registers, loading sprite tiles from the
 * race's picture directory (sRacePictures, rom:0x1F2B38, beside its asset
 * store at sRaceAssetStore (rom:0x1E25F8): specs/NFSU2_MODEL_FORMAT.md,
 * "menus" and "race" directories), setting the world's entities and its
 * sprite group up, and starting the car's engine sound. */
#include "global.h"
#include "scene.h"
#include "pages.h"
#include "effects.h"
#include "race_data.h"
#include "engine_calls.h"
#include "engine_oam.h"
#include "hud.h"
#include "memory.h"
#include "pictures.h"
#include "race.h"
#include "track.h"
#include "sound.h"
#include "iwram_routines.h"
#include "gba_registers.h"

void Race_SetUpCars(struct World *world, s32 unused);

#define LAST_RECORD         255

/* Two race pictures' tiles loaded at tiles 430 and 414. */
static inline void LoadTwoPictures(void)
{
    const struct PictureEntry *entry = sRacePictures;
    const u8 *store = sRaceAssetStore;
    s32 tile = GLOW_TILE;

    Oam_CopyTiles(tile, 0, entry->offset + store, (entry->width * entry->height) >> 6);
    entry++;
    tile -= 16;
    Oam_CopyTiles(tile, 0, entry->offset + store, (entry->width * entry->height) >> 6);
}

/* rom:0x101B08 -- both pages cleared, the sprites reset, and the blend
 * registers set: all layers, and one of two weights. */
void RaceScene_ResetDisplay(s32 lighter)
{
    Memory_Fill(gDrawPages.first, 0, gDrawPages.width * gDrawPages.height, BY_WORDS);
    Memory_Fill(gDrawPages.second, 0, gDrawPages.width * gDrawPages.height, BY_WORDS);
    Sprites_ResetAll();
    REG_BLDCNT = 0x3F3F;
    if (lighter)
        REG_BLDALPHA = 0x0C0F;
    else
        REG_BLDALPHA = 0x0D0F;
}

/* rom:0x101B78 -- the IWRAM renderer prepared: 0x52E4 bytes at gRendererIwram
 * (0x03000220), and 0x1480 bytes from the cartridge's copy. */
void Iwram_PrepareRenderer(void)
{
    Iwram_InstallCode(gRendererIwram, 0x52E4);
    Iwram_PatchRoutine(0, 0x1480, Render_EmitWall);
}

/* rom:0x101BA0 -- the world's animation records cleared (8 bytes each). */
void World_ClearAnimations(struct World *world)
{
    Memory_Fill(world->animations, 0, world->animationCount * 8, BY_WORDS);
}

/* rom:0x101BB8 -- the world's entities set up from the track's placements
 * and put into their sectors (entities.c). */
void World_PlaceTrackEntities(struct World *world)
{
    World_SetUpEntities(world, world->placements);
    World_LinkPlacements(world);
}

/* rom:0x101BD0 -- does nothing. */
void RaceScene_UnusedEmpty(void)
{
}

/* rom:0x101BD4 -- the race pictures 0 and 1 copied into sprite tiles 430 and
 * 414. */
void RaceScene_LoadFirstTwoPictures(void)
{
    LoadTwoPictures();
}

/* rom:0x101C1C -- race picture 5, six frames, copied into sprite tiles from
 * 488. */
void RaceScene_LoadParticleTiles(struct World *world, const struct SceneDescription *scene)
{
    const struct PictureEntry *entry = sRacePictures;
    const u8 *store = sRaceAssetStore;
    s32 tile = 488;

    entry += 5;
    Oam_CopyTiles(tile, 0, entry->offset + store, (entry->width * entry->height * 6) >> 6);
}

/* rom:0x101C4C -- race picture 53, six frames, copied into sprite tiles from
 * 464. */
void RaceScene_LoadPicture53Tiles(struct World *world, const struct SceneDescription *scene)
{
    const struct PictureEntry *entry = &sRacePictures[RACE_PICTURE_FLAME];
    const u8 *store = sRaceAssetStore;
    s32 tile = 464;

    Oam_CopyTiles(tile, 0, entry->offset + store, (entry->width * entry->height * 6) >> 6);
}

/* rom:0x101C7C -- does nothing; the countdown calls it once over. */
void RaceScene_CountdownOverHook(struct World *world, const struct SceneDescription *scene)
{
}

/* rom:0x101C80 -- the race's cars set up, the player and the opponents. */
void RaceScene_SetUpCars(struct World *world)
{
    Race_SetUpCars(world, gOpponentCount);
}

/* rom:0x101C94 -- the race's phase restarted. */
void RaceScene_RestartPhase(struct World *world, s32 unused, s32 onCar)
{
    Race_RestartPhase(world, onCar);
}

/* rom:0x101CA0 -- the world's sprite group built from a descriptor. */
void World_BuildSpriteGroup(struct World *world, const struct SceneDescription *descriptor,
                            s32 unused,
                  s32 group)
{
    struct Animator *sprites = &world->sprites;

    sprites->frames = world->spriteFrames;
    sprites->tiles = world->spriteTiles;
    sprites->unusedScreen = world->screen;
    sprites->parts = descriptor->spriteParts;
    sprites->animations = descriptor->spriteAnimations;
    sprites->states = 0;
    sprites->unusedOne = 1;
    sprites->current = group;
    Animator_Restart(sprites);
    Animator_Draw(sprites, TRUE);
    Hud_ResetItems(sprites);
}

/* rom:0x101CE0 -- the effects' sprite list created and race pictures 0 and 1
 * loaded. */
void RaceScene_CreateEffectsAndLoadPictures(void)
{
    SpriteList_Create(&gEffectGroup, 0x20, 0x7F);
    LoadTwoPictures();
}

/* rom:0x101D38 -- the sky's line interrupt switched on again. */
void RaceScene_EnableLineInterruptAgain(void)
{
    /* matching: called without its two arguments, which it does not read */
    ((void (*)(void))LineInterrupt_EnableAgain)();
}

/* rom:0x101D44 -- the countdown's first digit (race picture 23) copied into
 * sprite tiles from 446, and its time and digit count reset. */
void Countdown_Start(void)
{
    const u8 *store = sRaceAssetStore;
    const struct PictureEntry *entry = &sRacePictures[RACE_PICTURE_COUNTDOWN];
    s32 tile = DIGIT_TILE;

    Oam_CopyTiles(tile, 0, entry->offset + store, (entry->width * entry->height) >> 6);
    gCountdownTime = 0;
    gShownDigits = 0;
}

/* rom:0x101D80 -- the group's record list chosen, and how many records
 * follow the world's first one before the end mark counted into
 * gGroupRecordCount (0x0300007C). */
void World_CountGroupRecords(struct World *world)
{
    u16 *start = (u16 *)world->segments;
    u32 i;

    if (start == NULL || world->points == NULL)
        return;
    gGates = (struct PathLine *)sGroupRecordLists[gTrackGroup][4];
    gGroupRecordCount = 0;
    i = *start;
    if (i > LAST_RECORD || gGates[i].x == RECORDS_END)
        return;
    gGroupRecordCount = 1;
    while (TRUE)
    {
        i++;
        if (i > LAST_RECORD || gGates[i].x == RECORDS_END)
            return;
        gGroupRecordCount++;
    }
}

/* rom:0x101E00 -- the car's engine sound started (the context's engineSound). */
void Sound_StartEngine(struct World *world)
{
    Sound_PlayEvent(gContext->engineSound, 1);
}
