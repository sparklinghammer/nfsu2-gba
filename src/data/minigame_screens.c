/* rom:0x78CF2C..0x78D014 -- Dyno Run's buttons (dyno_run.c) and the rules
 * screen's texts (minigame_rules.c), by what the rules are of: Nitrous
 * Tuning, a drag race, a drift race (RULES_MINI_GAME and on, career.h). */
#include "global.h"
#include "game_state.h"
#include "gba_buttons.h"
#include "screens.h"
#include "text_ids.h"

/* The button of each lamp. */
const u32 sLampButtons[4] =
{
    BUTTON_A, BUTTON_B, BUTTON_L, BUTTON_R,
};

const u32 sMiniGameTitles[3] =
{
    TEXT_MINIGAME2, TEXT_DRAG, TEXT_DRIFT,
};

/* Each paragraph's y, then its text, up to a y of 0. */
const u32 sMiniGameRules[3][16] =
{
    { 30, TEXT_MINI_INST1, 64, TEXT_MINI_INST2 },
    { 34, TEXT_DRAG_INST1, 76, TEXT_DRAG_INST2 },
    { 34, TEXT_DRIFT_INST1, 76, TEXT_DRIFT_INST2 },
};

/* The screen A opens from the rules. */
const u8 sMiniGameScreens[3][4] =
{
    { SCREEN_NITROUS_TUNING }, { SCREEN_NITROUS_TUNING }, { SCREEN_NITROUS_TUNING },
};
