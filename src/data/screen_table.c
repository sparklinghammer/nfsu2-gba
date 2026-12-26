/* rom:0x78D014..0x78D164 -- the background of each of the front end's screens and
 * how many rows its list shows (front_end_states.c, front_end_navigation.c). */
#include "global.h"
#include "game_state.h"

#define NO_LIST         0               /* the screen keeps no window of rows */
#define SPRITES         9               /* the sprite group of all the screens but two */

/* The two backgrounds, with their palette bank, that most screens share. */
#define PLAIN           1, 1
#define GARAGE          3, 2

const struct ScreenInfo sScreenTable[SCREEN_COUNT] =
{
    [SCREEN_MAIN_MENU] = { PLAIN, SPRITES, 0, 6 },
    [SCREEN_RACE_NOW] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_RACE_TYPE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_TRACK_CHOICE] = { GARAGE, SPRITES, 0, 9 },
    [SCREEN_CUSTOM_RACE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_EVENT_EDITOR] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_OPTIONS] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_AUDIO] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_SETTINGS] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_LANGUAGE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_CREDITS] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_MINI_GAMES] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_CAR_MENU] = { GARAGE, SPRITES, 0, NO_LIST },
    [SCREEN_PERFORMANCE] = { GARAGE, 3, 0, 8 },
    [SCREEN_PACKAGE_GROUP] = { GARAGE, 4, 0, NO_LIST },
    [SCREEN_CHALLENGE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_CIRCUIT] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_EVENTS] = { GARAGE, SPRITES, 0, 9 },
    [SCREEN_EVENT_INFO] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_AFTER_EVENT] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_NAME_ENTRY] = { 22, 7, SPRITES, 0, NO_LIST },
    [SCREEN_RACE_PAUSE] = { 22, 7, SPRITES, 0, NO_LIST },
    [SCREEN_ENGINE_TUNING] = { 150, 12, SPRITES, 0, NO_LIST },
    [SCREEN_NITROUS_TUNING] = { 72, 9, SPRITES, 0, NO_LIST },
    [SCREEN_PROFILE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_VIEW_PROFILE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_EDIT_LICENSE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_AGE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_PRESSURE_TUNING] = { 153, 13, SPRITES, 0, NO_LIST },
    [SCREEN_DYNO_RUN] = { 184, 14, SPRITES, 0, NO_LIST },
    [SCREEN_PLAYER_STATS] = { PLAIN, SPRITES, 0, 9 },
    [SCREEN_ENGINE_TUNING_RESULTS] = { 80, 10, SPRITES, 0, NO_LIST },
    [SCREEN_MINI_GAME_RULES] = { 80, 10, SPRITES, 0, NO_LIST },
    [SCREEN_LINK_SETUP] = { PLAIN, SPRITES, 0, 9 },
    [SCREEN_LOBBY] = { PLAIN, SPRITES, 0, 9 },
    [SCREEN_HIGH_SCORES] = { PLAIN, SPRITES, 0, 9 },
    [SCREEN_PRESSURE_TUNING_RESULTS] = { 80, 10, SPRITES, 0, NO_LIST },
    [SCREEN_DYNO_RUN_RESULTS] = { 80, 10, SPRITES, 0, NO_LIST },
    [SCREEN_LINK_ERROR] = { PLAIN, SPRITES, 0, 9 },
    [SCREEN_CHALLENGE_LIST] = { PLAIN, SPRITES, 0, 9 },
    [SCREEN_MINI_GAME_PAUSE] = { PLAIN, SPRITES, 0, NO_LIST },
    [SCREEN_RANDOM_RACE] = { PLAIN, SPRITES, 0, 6 },
};
