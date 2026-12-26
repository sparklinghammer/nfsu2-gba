/* rom:0x100BDC..0x101B08 -- the scenes opened and closed: a career race's,
 * the title film's, the garage's (with the player's car), and the menus' backgrounds'.
 *
 * The four openers follow the same steps: the scene's description kept
 * (gSceneDescription, 0x030057D0), the IWRAM renderer prepared, the pages cleared
 * and the blend set, the world loaded (World_Load, track_tables.c), the race's
 * counters cleared (Race_ClearCounters), the animations cleared, the race screen
 * set up (RaceScreen_SetUpDrawing, race_screen.c), the world's sprite group built
 * from the description, two race pictures' tiles loaded. Those steps are
 * race_scene.c's small functions, held in place as static inline copies of them
 * (written otherwise, the same statements get other registers).
 *
 * RaceScene_OpenCareer opens a career race: the blend darker, the time limit set
 * for the kinds Race_IsDrift accepts (Race_SetTimeLimit, drift_score.c), the
 * sprite group chosen by the race's kind (4, 3, 1, 2, else 0), the three
 * other cars cleared for those same kinds, the view 2 and the race camera,
 * the path projected (FinishLine_PlaceInLap), the player's paint and window tint
 * taken from the car profile, the two opponents' paint rows drawn at
 * random among seventeen (never the player's car's), picture 23 loaded,
 * the music (the context's raceMusic less one, or one of seven at random) and
 * the engine's sound (the car model's engineSound, or its otherEngineSound when the car
 * state's fourth part level is 64 or more; a link opponent's engineSound in a link session).
 * GarageScene_Open opens the title film: four cars, the film's car first (type
 * 41), the view 4, the player's car, paint and tint copied for the cars'
 * set-up. RaceScene_OpenWithPlayer opens the garage, with the player's car: the paint and
 * window tint taken from the car's profile (none during a link session),
 * the sprite group built only for a group given (not negative), the cars
 * placed (kind 23 sets Race_SetUpCars's last argument), VIEW_ON_CAR, picture
 * 65 decoded, and during a link session the car's atlas staged and three
 * colour rows loaded. RaceScene_Open opens a menu's background. World_FreeAll gives
 * the world's blocks back, as track_tables.c's World_FreeBlocks does but
 * without the race's other steps. Race_ClearCounters and Race_ClearPages
 * are hidden in the listing. */
#include "global.h"
#include "car_state.h"
#include "scene.h"
#include "pages.h"
#include "effects.h"
#include "car_data.h"
#include "race_data.h"
#include "cars.h"
#include "engine_calls.h"
#include "engine_oam.h"
#include "hud.h"
#include "memory.h"
#include "palette.h"
#include "pictures.h"
#include "race.h"
#include "sound.h"
#include "track.h"
#include "iwram_routines.h"
#include "link_exchange.h"
#include "gba_registers.h"

extern s32 gUnusedRaceOpenZero;

#define GARAGE_CARS_BANK    8                   /* the palettes of the garage's cars */

void Race_SetUpCars(struct World *world, s32 unused, s32 onlyPlayer, s32 linkCar);

#define GARAGE_CARS         3   /* cars set up, less one */

#define KIND_LINK_RACE      23  /* RaceScene_OpenWithPlayer's kind for a link race */

/* A block given back, and its pointer cleared. */
#define FREE_BLOCK(block)               \
    do                                  \
    {                                   \
        if ((block) != NULL)            \
        {                               \
            Memory_Free(block);        \
            (block) = NULL;             \
        }                               \
    } while (0)

/* rom:0x101A5C (hidden in the listing) -- the race's counters cleared and
 * the player's entity found. Held by the three scene openers below.
 * matching: defined inline before them, so that agbcc emits it after the
 * last. */
inline void Race_ClearCounters(struct World *world)
{
    gPlayerEntity = &world->entities[gPlayerIndex];
    gHorizonShift = 0;
    gHorizonLine = 0;
    gWrongWayCount = 0;
    gContext->playerAccelerating = 0;
    gContext->playerHitting = 0;
    gContext->playerProgress = 0;
    gContext->lastPlayerProgress = 0;
    gContext->wrongWayTime = 0;
}

/* rom:0x101AD0 (hidden in the listing) -- both pages cleared. matching:
 * inline, so that agbcc emits it last, after Race_ClearCounters. */
inline void Race_ClearPages(void)
{
    Memory_Fill(gDrawPages.first, 0, gDrawPages.width * gDrawPages.height, BY_WORDS);
    Memory_Fill(gDrawPages.second, 0, gDrawPages.width * gDrawPages.height, BY_WORDS);
}

/* race_scene.c's steps, held in place. */
static inline void PrepareRenderer(void)
{
    Iwram_InstallCode(gRendererIwram, 0x52E4);
    Iwram_PatchRoutine(0, 0x1480, Render_EmitWall);
}

/* Both drawing pages cleared, the sprites reset and the blending set, a
 * little lighter or not. */
static inline void ClearAndBlend(s32 lighter)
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

/* The world's animation records cleared (8 bytes each). */
static inline void ClearAnimations(struct World *world)
{
    Memory_Fill(world->animations, 0, world->animationCount * 8, BY_WORDS);
}

/* The race's sprite animator given its frames, tiles, parts and animations,
 * started on `group`, drawn once and its HUD items reset. */
static inline void BuildSprites(struct World *world, const struct SceneDescription *descriptor,
                                s32 unused, s32 group)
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

/* Race pictures 0 and 1 copied into sprite tiles 430 and 414. */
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

/* The effects' sprite list created and race pictures 0 and 1 loaded. */
static inline void LoadPictures(void)
{
    SpriteList_Create(&gEffectGroup, 0x20, 0x7F);
    LoadTwoPictures();
}

/* rom:0x100BDC -- a career race's scene opened from its description: the
 * scene's sprite group chosen by the race's kind, the opponents' paints
 * drawn at random (none the player's car's row), the music and the engine's
 * sound. */
void RaceScene_OpenCareer(struct World *world, const struct SceneDescription *data)
{
    s32 first;
    s32 second;

    gRacePhase = RACE_OPENING;
    gSkipGrounding = 1;
    gSceneDescription = data;
    gSparksShown = 1;
    gContext->altEventSounds = 0;
    gContext->lastAltEventSounds = 0;
    PrepareRenderer();
    ClearAndBlend(FALSE);
    World_Load(world, data);
    Race_ClearCounters(world);
    if (Race_IsDrift())
        Race_SetTimeLimit(world);
    ClearAnimations(world);
    RaceScreen_SetUpDrawing(world, data);
    if (Race_IsDrag())
        BuildSprites(world, data, 0, 4);
    else if (Race_IsDrift())
        BuildSprites(world, data, 0, 3);
    else if (Race_IsTimeTrial())
        BuildSprites(world, data, 0, 1);
    else if (Race_IsFreeRun())
        BuildSprites(world, data, 0, 2);
    else
        BuildSprites(world, data, 0, 0);
    World_SetUpEntities(world, world->placements);
    World_LinkPlacements(world);
    Race_SetUpCars(world, gOpponentCount, 0, 0);
    if (Race_IsDrift())
    {
        struct Entity *entity = world->entities;
        s32 i;

        for (i = 0; i <= 3; entity++, i++)
        {
            if (i != 0)
            {
                entity->flags = 0;
                entity->status &= ~STATUS_LIVE;
                entity->type = TYPE_CAR_ON_PATH;
            }
        }
    }
    Race_RestartPhase(world, 0);
    gRacePhase = RACE_HELD;
    gViewMode = VIEW_BEHIND;
    Camera_RunFrame(world);
    gEffectGroup.count = 16;
    LoadPictures();
    FinishLine_PlaceInLap(world);
    gPaletteFade.steps = 8;
    gPaletteFade.step = 0;
    gGarageCar = gCurrentCar;
    gPlayerPaints[0] = gPlayerPaint = gCarProfiles[gGarageCar].partLevels[LOOK_PAINT];
    gPlayerTints[0] = gWindowTint = gCarProfiles[gGarageCar].partLevels[LOOK_TINT];
    if (gLinkMode != LINK_NONE)
    {
        Palette_CopyToShadow(160, sCarPaints, 16);
        Palette_CopyToShadow(176, sCarPaints + 16, 16);
        Palette_CopyToShadow(208, sCarPaints + 32, 16);
    }
    else
    {
        s32 car;

        first = Random_Next() % 17;
        second = Random_Next() % 17;
        car = gPlayerCars[0];
        if (first == car)
            first = (first + 1) % 17;
        if (second == car)
            second = (second + 1) % 17;
        first = sOpponentPaintRows[first];
        second = sOpponentPaintRows[second];
        Palette_CopyToShadow(160, sCarPaints + first * 16, 16);
        Palette_CopyToShadow(176, sCarPaints + second * 16, 16);
        Palette_CopyToShadow(208, &sCarPaints[(sCarModels[gPlayerCars[0]].paintRow << 8)
                                             + (gPlayerPaints[0] << 4) - 256], 16);
    }
    LineInterrupt_EnableAgain(world, data);
    {
        /* The race's picture 23. */
        const u8 *store = sRaceAssetStore;
        const struct PictureEntry *entry = &sRacePictures[RACE_PICTURE_COUNTDOWN];

        Oam_CopyTiles(DIGIT_TILE, 0, entry->offset + store, (entry->width * entry->height) >> 6);
    }
    gCountdownTime = 0;
    gShownDigits = 0;
    gRaceFrames = 0;
    if (gContext->raceMusic == 0)
        gContext->exitMusic = Random_Next() % 7;
    else
        gContext->exitMusic = gContext->raceMusic - 1;
    Music_Request(gContext->exitMusic);
    if (gLinkMode != LINK_NONE)
        gContext->engineSound = sOpponents[gPlayerCars[gPlayerIndex]].engineSound;
    else if ((((struct Entity *)world->entities)[gPlayerIndex].car->parts[PART_ENGINE] >> 5) > 1)
        gContext->engineSound = sCarModels[gPlayerCars[gPlayerIndex]].otherEngineSound;
    else
        gContext->engineSound = sCarModels[gPlayerCars[gPlayerIndex]].engineSound;
    gWrongWayCount = 0;
    gWrongWay = 0;
    gUnusedRaceOpenZero = 0;
    if (gHudShown == 0)
        Hud_Reset(FALSE);
    Traffic_SetUpLevels();
}

/* rom:0x1011AC -- the garage's scene opened from its description: the
 * garage car's profile cleared, the renderer, pages and world as for a
 * race, four cars placed (the first the garage car, type 41; the others
 * type 43, their state and flags cleared), the view 4, and the player's
 * car, paint and tint copied for the cars' set-up. */
void GarageScene_Open(struct World *world, const struct SceneDescription *data)
{
    struct Entity *entity;
    s32 i;

    gRacePhase = RACE_OPENING;
    gSkipGrounding = 1;
    gSceneDescription = data;
    gSparksShown = 0;
    gOpponentCount = GARAGE_CARS;
    gRaceOpponents = GARAGE_CARS;
    gRaceMode = MODE_MENU_WORLD;
    Memory_Fill(&gCarProfiles[gGarageCar], 0, sizeof(struct CarProfile), BY_BYTES);
    PrepareRenderer();
    ClearAndBlend(TRUE);
    World_Load(world, data);
    Race_ClearCounters(world);
    ClearAnimations(world);
    RaceScreen_SetUpDrawing(world, data);
    world->otherPalettes = sPaletteBanks[GARAGE_CARS_BANK];
    World_SetUpEntities(world, world->placements);
    World_LinkPlacements(world);
    Race_SetUpCars(world, gOpponentCount, 0, 0);
    entity = world->entities;
    for (i = 0; i <= GARAGE_CARS; entity++, i++)
    {
        if (i == 0)
            entity->type = TYPE_CAR_ON_PATH;
        else
        {
            entity->type = TYPE_GARAGE_PLACE;
            entity->flags = 0;
            entity->status &= ~STATUS_LIVE;
        }
    }
    Race_RestartPhase(world, 1);
    gViewMode = VIEW_START;
    LoadPictures();
    LineInterrupt_EnableAgain(world, data);
    gDriveScale = 0x100;
    gForcedPartLevel = 0;
    Car_SetUpEntity(world, &((struct Entity *)world->entities)[gPlayerIndex]);
    Race_BracketPhase(world, &((struct Entity *)world->entities)[gPlayerIndex]);
    gPaletteFade.steps = 8;
    gPaletteFade.step = 0;
    gPlayerCars[0] = gCurrentCar;
    gPlayerPaints[0] = gPlayerPaint;
    gPlayerTints[0] = gWindowTint;
    gRaceView.focal = 150;
    gWrongWayCount = 0;
    gWrongWay = 0;
    gUnusedRaceOpenZero = 0;
}

/* rom:0x101474 -- a race's scene opened from its description, with the
 * player's car. */
void RaceScene_OpenWithPlayer(struct World *world, const struct SceneDescription *data, s32 kind,
                              s32 group)
{
    gRacePhase = RACE_OPENING;
    gScene = sTracks[TRACK_MENU_WORLD].scene;
    gTrackGroup = sTracks[TRACK_MENU_WORLD].group;
    gSkipGrounding = 0;
    if (gLinkMode != LINK_NONE)
    {
        gPlayerPaint = 0;
        gWindowTint = 0;
    }
    else
    {
        gPlayerPaint = gCarProfiles[gGarageCar].partLevels[LOOK_PAINT];
        gWindowTint = gCarProfiles[gGarageCar].partLevels[LOOK_TINT];
    }
    gSceneDescription = data;
    gSparksShown = 0;
    PrepareRenderer();
    ClearAndBlend(TRUE);
    World_Load(world, data);
    Race_ClearCounters(world);
    ClearAnimations(world);
    RaceScreen_SetUpDrawing(world, data);
    gRaceView.focal = 16;
    if (group >= 0)
        BuildSprites(world, data, 0, group);
    World_SetUpEntities(world, world->placements);
    World_LinkPlacements(world);
    if (kind == KIND_LINK_RACE)
        Race_SetUpCars(world, gOpponentCount, 1, 1);
    else
        Race_SetUpCars(world, gOpponentCount, 1, 0);
    Race_RestartPhase(world, 1);
    gViewMode = VIEW_ON_CAR;
    LoadPictures();
    LineInterrupt_EnableAgain(world, data);
    LineInterrupt_Disable();
    Picture_Decode(world, 65);
    Pages_CopyImage(gPictureBuffer);
    PlayerCar_SetUp(world, &((struct Entity *)world->entities)[gPlayerIndex]);
    if (gLinkMode != LINK_NONE)
    {
        gPlayerPaints[0] = gPlayerPaint;
        gPlayerTints[0] = gWindowTint;
        Car_StageAtlas(world);
        Palette_LoadPlayerPaints();
        Palette_CopyToShadow(160, sCarPaints, 16);
        Palette_CopyToShadow(176, sCarPaints + 16, 16);
        Palette_CopyToShadow(208, sCarPaints + 32, 16);
    }
    else
        Palette_CopyToShadow(208, sCarPaints + 16, 16);
    GaragePreview_Update(world, 0);
    gWrongWayCount = 0;
    gWrongWay = 0;
    gUnusedRaceOpenZero = 0;
}

/* rom:0x1017C0 -- the world's blocks given back, its entities among them. */
void World_FreeAll(struct World *world)
{
    FREE_BLOCK(world->planes);
    FREE_BLOCK(world->edges);
    FREE_BLOCK(world->animations);
    FREE_BLOCK(world->sectorHeads);
    FREE_BLOCK(world->projected);
    FREE_BLOCK(world->groups);
    FREE_BLOCK(world->flatPoints);
    FREE_BLOCK(world->boxes);
    FREE_BLOCK(world->grounds);
    FREE_BLOCK(gRaceView.shading);
    FREE_BLOCK(world->entities);
    Animator_Stop(&world->sprites);
    SpriteList_Free(&gEffectGroup);
    LineInterrupt_Disable();
    Timer_Stop(3);
}

/* rom:0x10188C -- a race's scene opened from its description. */
void RaceScene_Open(struct World *world, const struct SceneDescription *data)
{
    gSceneDescription = data;
    gSparksShown = 0;
    gTrackGroup = sTracks[TRACK_MENU_WORLD].group;
    PrepareRenderer();
    ClearAndBlend(TRUE);
    World_Load(world, data);
    Race_ClearCounters(world);
    ClearAnimations(world);
    RaceScreen_SetUpDrawing(world, data);
    BuildSprites(world, data, 0, 0);
    LoadPictures();
    LineInterrupt_Disable();
    gWrongWayCount = 0;
    gWrongWay = 0;
    gUnusedRaceOpenZero = 0;
}
