/* rom:0x78C0D8..0x78C12C -- the frame of each of the underground mode's
 * dialogs, run by
 * Dialogs_Run (underground_hooks.c) for gDialog. */
#include "global.h"
#include "routine_tables.h"
#include "screens.h"

const ScreenRoutine sDialogRunners[DIALOG_COUNT] =
{
    [DIALOG_START] = UndergroundStart_Run,
    [DIALOG_INTRO] = UndergroundIntro_Run,
    [DIALOG_EXIT] = (ScreenRoutine)FrontEndExit_Run,
    [DIALOG_MENU] = UndergroundMenu_Run,
    [DIALOG_RIVALS] = RivalChoice_Run,
    [DIALOG_STUB_LIST] = StubList_Run,
    [DIALOG_RIVAL_MESSAGE] = RivalMessage_Run,
    [DIALOG_CHALLENGE_NOTICE] = StringWindow_Run,
    [DIALOG_EVENTS] = EventBoard_Run,
    [DIALOG_MESSAGE] = TextWindow_Run,
    [DIALOG_CUSTOMIZE] = CustomizeCar_Run,
    [DIALOG_REWARD] = Reward_Run,
    [DIALOG_CAR_TRADE] = CarTrade_Run,
    [DIALOG_CAR_TRADED] = CarTradeDone_Run,
    [DIALOG_FEE] = FeeScreen_Run,
    [DIALOG_CHALLENGE] = RivalChallenge_Run,
    [DIALOG_RACE_SETTINGS] = RaceSettings_Run,
    [DIALOG_TRACKS] = TrackList_Run,
    [DIALOG_RACE_OPTIONS] = RaceOptions_Run,
    [DIALOG_DRIFT_CHALLENGE] = DriftChallenge_Run,
    [DIALOG_DRIFT_LAPS] = DriftLaps_Run,
};
