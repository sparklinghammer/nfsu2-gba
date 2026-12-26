/* rom:0x0FBE74..0x0FC00C -- the game's settings and scene set to their
 * defaults at start-up (the start, main_start.c, calls
 * it before the save is read). Readings by the code. */
#include "global.h"
#include "sound.h"
#include "memory.h"
#include "race.h"
#include "cars.h"
#include "game_state.h"
#include "hud.h"
#include "link_exchange.h"
#include "pictures.h"
#include "save.h"
#include "track_data.h"

extern s32 gUnusedSceneOneA;
extern s32 gUnusedSceneOneB;

#define DEFAULT_OPPONENTS   3
#define DEFAULT_PAINT       2
#define DEFAULT_CAR         7
#define DEFAULT_LAPS        4
#define FIRST_RECORDS       12
#define SECOND_RECORDS      16
#define EVENT_RECORDS       80
#define PICTURE_BYTES       0xD600

/* rom:0x0FBE74 -- the game's defaults: scenes 0 to 3's store and
 * directory; the sound volumes 4 and 8; difficulty and traffic 1;
 * English; three opponents and four laps; car 7, and the garage car's
 * paint; no link game, no world to go back to; the records from their
 * three tables; and the picture's buffer of 0xD600 bytes. */
void Main_SetUpScene(void)
{
    struct World *world = &gShownScreen;
    s32 i;

    gViewTarget = 0;
    world->directory = sScenePictures;
    world->store = sSceneAssetStore;
    world->shading = sSceneShading;
    gUnusedBlock = Memory_AllocateBlock(4);
    gLinkMode = LINK_NONE;
    gMusicVolume = DEFAULT_MUSIC;
    gEffectsVolume = DEFAULT_EFFECTS;
    gDifficulty = 1;
    gTrafficLevel = 1;
    gLanguage = LANGUAGE_ENGLISH;
    gUnusedSceneOneA = 1;
    gRaceOpponents = DEFAULT_OPPONENTS;
    gPlayerPaint = DEFAULT_PAINT;
    gCurrentCar = DEFAULT_CAR;
    gWindowTint = 0;
    gRaceControls = 0;
    gDragControls = 0;
    gScene = 0;
    gTrackGroup = 0;
    gRaceDirection = 0;
    gPlayerIndex = 0;
    gLapsChosen = DEFAULT_LAPS;
    gUnusedSceneOneB = 1;
    gHudShown = 1;
    gMetricUnits = 1;
    gSceneKinds[0] = -1;
    gSceneKindCount = 1;
    gPlayerPaint = gCarProfiles[gGarageCar].partLevels[LOOK_PAINT];
    gContext->frameWait = 1;
    for (i = 0; i < FIRST_RECORDS; i++)
        gRecords[RECORDS_FIRST + i] = sNewRecordsFirst[i];
    for (i = 0; i < SECOND_RECORDS; i++)
        gRecords[RECORDS_SECOND + i] = sNewRecordsNext[i];
    for (i = 0; i < EVENT_RECORDS; i++)
        gRecords[RECORDS_EVENTS + i] = sNewRecordsByEvent[i];
    gPictureBuffer = (u8 *)Memory_Allocate(PICTURE_BYTES);
}
