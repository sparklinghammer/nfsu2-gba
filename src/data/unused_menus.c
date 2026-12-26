/* rom:0x77BFB4..0x77C278 -- what is left of the menus the game had first: a title and a
 * number of rows for each screen, and the variables that the rows set. No code and no
 * table holds an address in it. The rows themselves, 194 at least, are not in the
 * cartridge: where a screen's count and the next screen's first row disagree, rows had
 * been taken out of it.
 *
 * The game's own screens (screen_table.c) are numbered otherwise. These had a menu to load
 * and one to delete a game, and the options of a race were a screen a mode. */
#include "global.h"
#include "text_ids.h"
#include "cars.h"
#include "hud.h"
#include "link_exchange.h"
#include "race.h"
#include "save.h"
#include "screens.h"

extern s32 gRaining;
extern s32 gUnusedStarted, gUnusedSceneOneB;       /* scene_setup.c */
extern s32 gUnusedSettingA, gUnusedSettingB, gUnusedSettingC;      /* only named here */

struct UnusedMenu
{
    const void *unused;         /* +0x00: NULL */
    u16 title;                  /* +0x04: a text */
    u16 rowCount;               /* +0x06 */
    u16 unused_08;              /* +0x08: 5 in all of them */
    u16 firstRow;               /* +0x0A: in the list of rows */
};

#define MENU(title, rows, first) { NULL, (title), (rows), 5, (first) }

const struct UnusedMenu sUnusedMenus[45] =
{
    { NULL, 0, 0, 0, 0 },
    MENU(TEXT_MAIN_MENU, 5, 0),
    MENU(TEXT_UNDERGROUND, 3, 5),
    MENU(TEXT_QUICK_RACE, 4, 8),
    MENU(TEXT_MULTIPLAYER, 3, 13),
    MENU(TEXT_OPTIONS, 6, 16),
    MENU(TEXT_LOAD_GAME, 4, 21),
    MENU(TEXT_DELETE_GAME, 4, 25),
    MENU(TEXT_UNDERGROUND_INTRO, 1, 29),
    MENU(TEXT_UNDERGROUND, 4, 30),
    MENU(TEXT_CIRCUIT_MODE_OPTIONS, 4, 34),
    MENU(TEXT_SPRINT_OPTIONS, 3, 41),
    MENU(TEXT_DRAG_MODE_OPTIONS, 3, 47),
    MENU(TEXT_DRIFT_MODE_OPTIONS, 3, 52),
    MENU(TEXT_LAP_KO_OPTIONS, 4, 56),
    MENU(TEXT_TOURNAMENT_OPTIONS, 4, 63),
    MENU(TEXT_SELECT_TRACK, 12, 70),
    MENU(TEXT_SELECT_TRACK, 6, 82),
    MENU(TEXT_SELECT_TRACK, 8, 90),
    MENU(TEXT_SELECT_TRACK, 16, 98),
    MENU(TEXT_SELECT_TRACK, 12, 114),
    MENU(TEXT_CIRCUIT_MODE_OPTIONS, 2, 126),
    MENU(TEXT_SPRINT_OPTIONS, 1, 129),
    MENU(TEXT_DRAG_MODE_OPTIONS, 1, 131),
    MENU(TEXT_LAP_KO_OPTIONS, 1, 133),
    MENU(TEXT_SELECT_TRACK, 12, 135),
    MENU(TEXT_SELECT_TRACK, 6, 147),
    MENU(TEXT_SELECT_TRACK, 8, 155),
    MENU(TEXT_SELECT_TRACK, 6, 163),
    MENU(TEXT_MULTIPLAYER, 1, 169),
    MENU(TEXT_MULTIPLAYER, 0, 170),
    MENU(TEXT_WAITING_FOR_PLAYERS, 0, 171),
    MENU(TEXT_PAUSED, 4, 172),
    MENU(TEXT_SELECT_LANGUAGE, 4, 176),
    MENU(TEXT_AUDIO_OPTIONS, 2, 181),
    MENU(TEXT_PAUSED, 4, 184),
    MENU(TEXT_GAME_OPTIONS, 3, 188),
    MENU(TEXT_PAUSED, 2, 172),
    MENU(TEXT_PAUSED, 1, 193),
    MENU(TEXT_MULTIPLAYER, 1, 0),
    MENU(TEXT_MULTIPLAYER, 1, 0),
    MENU(TEXT_OPTIONS, 3, 0),
    MENU(TEXT_OPTIONS, 3, 0),
    { NULL, 0, 0, 0, 0 },
    { NULL, 0, 0, 0, 0 },
};

/* What a row sets, by the number it gave. The last twenty are of the car in the garage:
 * its paint, its eight parts, its nine packages, its windows. */
const void *const sUnusedMenuSettings[42] =
{
    NULL,
    &gDifficulty,
    &gUnusedSettingA,
    &gRaceOpponents,
    &gTrafficLevel,
    &gRaceControls,
    &gCatchUpOption,
    &gUnusedSettingB,
    &gScene,
    &gRaceDirection,
    &gRaining,
    &gMusicVolume,
    &gEffectsVolume,
    &gUnusedSettingC,
    &gUnusedStarted,
    &gCameraOption,
    &gLapsChosen,
    &gUnusedSceneOneB,
    &gMetricUnits,
    &gHudShown,
    &gDragControls,
    &gCurrentCar,
    &gPlayerPaint,
    &gKeptProfile.partLevels[0],
    &gKeptProfile.partLevels[1],
    &gKeptProfile.partLevels[2],
    &gKeptProfile.partLevels[8],
    &gKeptProfile.partLevels[4],
    &gKeptProfile.partLevels[9],
    &gKeptProfile.partLevels[5],
    &gKeptProfile.partLevels[7],
    &gKeptProfile.packageLevels[0],
    &gKeptProfile.packageLevels[1],
    &gKeptProfile.packageLevels[2],
    &gKeptProfile.packageLevels[3],
    &gKeptProfile.packageLevels[4],
    &gKeptProfile.packageLevels[5],
    &gKeptProfile.packageLevels[6],
    &gKeptProfile.packageLevels[7],
    &gKeptProfile.packageLevels[8],
    &gWindowTint,
    &gLinkCarChoice,
};
