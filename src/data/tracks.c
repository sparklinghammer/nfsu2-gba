/* rom:0x786618..0x786C78 -- the circuits and the five worlds they run in: which
 * city each track is in and the lists it is made of (track_tables.c), each world's
 * colours, textures, plan and models (race_screen.c), and the logos the game
 * starts with (logos.c). The lists themselves stay in the cartridge's data
 * (track_data.h; specs/NFSU2_MODEL_FORMAT.md, sections 8ab and 8ez). */
#include "global.h"
#include "race_data.h"
#include "scene.h"
#include "track_data.h"
#include "palette.h"
#include "cars.h"
#include "pictures.h"

#define Q15(value)      ((s32)((value) * 32768))

/* A circuit's two records, one a way: its city, its first record, the share that
 * nothing reads, and its map in the menus' directory. A track's record and its row
 * in the next table have the same number. */
#define BOTH_WAYS(scene, track, share, map) \
    { scene, (track), 0, 0xFF, Q15(share), map, 0 }, \
    { scene, (track) + THE_OTHER_WAY, 0, 0xFF, Q15(share), map, 0 }

#define CIRCUIT_SHARE   0.33
#define SPRINT_SHARE    0.3             /* the drags and the two drift circuits */

const struct TrackRecord sTracks[TRACK_COUNT] =
{
    { 4, TRACK_MENU_WORLD, 0, 0, Q15(SPRINT_SHARE), 0, 0 },
    BOTH_WAYS(0, TRACK_MAIN_STREET_DRAG, SPRINT_SHARE, 216),
    BOTH_WAYS(1, TRACK_WAREHOUSE_DRAG, SPRINT_SHARE, 217),
    BOTH_WAYS(2, TRACK_FAIRGROUND_DRAG, SPRINT_SHARE, 218),
    BOTH_WAYS(3, TRACK_FREEWAY_DRAG, SPRINT_SHARE, 219),
    BOTH_WAYS(0, TRACK_OLD_CITY, CIRCUIT_SHARE, 204),
    BOTH_WAYS(0, TRACK_FINANCIAL, CIRCUIT_SHARE, 205),
    BOTH_WAYS(0, TRACK_CITY_HALL, CIRCUIT_SHARE, 206),
    BOTH_WAYS(1, TRACK_INDUSTRIAL_TOUR, CIRCUIT_SHARE, 207),
    BOTH_WAYS(1, TRACK_DOCKS, CIRCUIT_SHARE, 208),
    BOTH_WAYS(2, TRACK_FAIRGROUND, CIRCUIT_SHARE, 209),
    BOTH_WAYS(2, TRACK_STADIUM, CIRCUIT_SHARE, 210),
    BOTH_WAYS(2, TRACK_ARCHWAY, CIRCUIT_SHARE, 211),
    BOTH_WAYS(3, TRACK_AIRPORT, CIRCUIT_SHARE, 212),
    BOTH_WAYS(3, TRACK_FREEWAY, CIRCUIT_SHARE, 213),
    BOTH_WAYS(0, TRACK_CITYS_EDGE, SPRINT_SHARE, 214),
    BOTH_WAYS(1, TRACK_DOCKS_DRIFT, SPRINT_SHARE, 215),
    { 0, TRACK_FINANCIAL_AGAIN, 0, 0, Q15(SPRINT_SHARE), 0, 0 },
};

/* A track's lists, in the order of World_Load. */
#define TRACK_LISTS(name) \
    { s##name##Placements, s##name##Segments, s##name##Path, s##name##Counts, s##name##Gates }

const void *const sGroupRecordLists[TRACK_COUNT][5] =
{
    { sMenuWorldPlacements, NULL, NULL, sMenuWorldCounts, NULL },
    TRACK_LISTS(MainStreetDrag),
    TRACK_LISTS(MainStreetDragReversed),
    TRACK_LISTS(WarehouseDrag),
    TRACK_LISTS(WarehouseDragReversed),
    TRACK_LISTS(FairgroundDrag),
    TRACK_LISTS(FairgroundDragReversed),
    TRACK_LISTS(FreewayDrag),
    TRACK_LISTS(FreewayDragReversed),
    TRACK_LISTS(OldCity),
    TRACK_LISTS(OldCityReversed),
    TRACK_LISTS(Financial),
    TRACK_LISTS(FinancialReversed),
    TRACK_LISTS(CityHall),
    TRACK_LISTS(CityHallReversed),
    TRACK_LISTS(IndustrialTour),
    TRACK_LISTS(IndustrialTourReversed),
    TRACK_LISTS(Docks),
    TRACK_LISTS(DocksReversed),
    TRACK_LISTS(Fairground),
    TRACK_LISTS(FairgroundReversed),
    TRACK_LISTS(Stadium),
    TRACK_LISTS(StadiumReversed),
    TRACK_LISTS(Archway),
    TRACK_LISTS(ArchwayReversed),
    TRACK_LISTS(Airport),
    TRACK_LISTS(AirportReversed),
    TRACK_LISTS(Freeway),
    TRACK_LISTS(FreewayReversed),
    TRACK_LISTS(CitysEdge),
    TRACK_LISTS(CitysEdgeReversed),
    TRACK_LISTS(DocksDrift),
    TRACK_LISTS(DocksDriftReversed),
    {                                   /* TRACK_FINANCIAL_AGAIN: no gates */
        sFinancialPlacements, sFinancialSegments, sFinancialPath, sFinancialCounts, NULL,
    },
};

/* What the five worlds share: the cars, their parts and the things on the road. */
#define SHARED_MODELS \
    .models = sModels, .modelPoints = sModelPoints, .modelIndices = sModelIndices, \
    .modelTexIndices = sModelTexIndices, .modelTexPointsCopy = sModelTexPoints, \
    .modelTexPoints = sModelTexPoints, .modelSizesCopy = sModelSizes, \
    .garageFloor = sGarageFloor, .modelSizes = sModelSizes

/* A city: its number, and the line its sky's gradient starts on. The cities share
 * their textures and sprites; each has its plan, its bank of colours and two
 * pictures for its sky. */
#define CITY(number, gradient) \
    { \
        .palette = sRaceColours[0], .palette2 = sPaintColours, \
        .store = sSceneAssetStore, .bank = sWorldAssetStore, .spriteTiles = sRaceAssetStore, \
        .points = (struct TrackPoint *)sScene##number##Points, \
        .nodes = (struct TrackNode *)sScene##number##Nodes, \
        .directory = sScenePictures, .assetDirectory = sWorldAssetDirectory, \
        .spriteFrames = (const struct AnimatorFrame *)sRacePictures, \
        .shading = sSceneShading, \
        .spriteAnimations = sRaceSpriteAnimations, .spriteParts = sRaceSpriteParts, \
        SHARED_MODELS, \
        .otherBank = 0, .paletteBank = 256 * ((number) + 1), \
        .picture = (number) + 2, .skyPicture = (number) + 6, \
        .skyOffset = 8, .gradientLine = (gradient), .startSegment = 0, \
    }

const struct SceneDescription sTrackScenes[4] =
{
    CITY(0, 24),
    CITY(1, 24),
    CITY(2, 24),
    CITY(3, 32),
};

/* The front end's and the garage's world. */
const struct SceneDescription sScreenTemplate =
{
    .palette = sMenuColours, .palette2 = sPaletteBanks[0],
    .store = sGarageFloor, .bank = sWorldAssetStore, .spriteTiles = sAssetStore,
    .points = (struct TrackPoint *)sMenuWorldPoints,
    .nodes = (struct TrackNode *)sMenuWorldNodes,
    .directory = sMenuWorldPictures, .assetDirectory = sWorldAssetDirectory,
    .spriteFrames = (const struct AnimatorFrame *)sPictureDirectory,
    .shading = sMenuShading,
    .spriteAnimations = sMenuSpriteAnimations, .spriteParts = sMenuSpriteParts,
    SHARED_MODELS,
    .otherBank = 0, .paletteBank = 0,
    .picture = 2, .skyPicture = 6,
};

/* The logos' pictures, -1 after the last, and their banks of colours. */
const s32 sLogoPictures[3] =
{
    18, 17, -1,
};

const s32 sLogoBanks[3] =
{
    4, 3, -1,
};
