/* The program's tables of routines (src/data), and the routines that only a table
 * reaches: nothing calls them by name. */
#ifndef GUARD_ROUTINE_TABLES_H
#define GUARD_ROUTINE_TABLES_H

#include "world.h"
#include "game_state.h"
#include "screens.h"

/* A state's opener, or its frame: 0 sends the program to the next state. */
typedef s32 (*StateRoutine)(struct World *world);
/* A screen's or a dialog's frame: a positive answer leaves it. */
typedef s32 (*ScreenRoutine)(struct World *world);
/* A view's frame: the world, the view to write, and 1 in the garage. */
typedef void (*ViewRoutine)(struct World *world, void *window, s32 flag);

extern const StateRoutine sStateOpeners[STATE_COUNT];
extern const StateRoutine sStateRunners[STATE_COUNT];
extern const ScreenRoutine sDialogRunners[DIALOG_COUNT];
extern const ScreenRoutine sScreenRunners[SCREEN_COUNT];
extern const ViewRoutine sViewRoutines[8];

/* ---- the states */

s32 Logos_Open(struct World *world);
bool32 Title_Open(struct World *world);
s32 Language_Open(struct World *world);
s32 FrontEnd_OpenFirst(struct World *world);
s32 UnusedScene_Open(struct World *world);
bool32 Results_Open(struct World *world);
s32 Credits_Open(struct World *world);
s32 Garage_Open(struct World *world);
s32 EmptyState_Open(void);
s32 RaceScreen_Open(struct World *world);
s32 Dialogs_OpenFirst(void);
bool32 Dialogs_Open(struct World *world);
s32 Legal_Open(struct World *world);
s32 FrontEnd_OpenScreen(struct World *world);
s32 FrontEnd_OpenBack(struct World *world);
s32 UndergroundTitle_Open(struct World *world);
s32 Logos_Run(struct World *world);
s32 Title_Run(struct World *world);
s32 Language_Run(struct World *world);
s32 NameEntry_Run(struct World *world);
s32 FrontEnd_Run(struct World *world);
s32 UnusedScene_Run(struct World *world);
s32 Results_Run(struct World *world);
s32 Credits_Run(struct World *world);
s32 Garage_Run(struct World *world);
s32 EmptyState_Run(void);
s32 RaceEnd_Run(struct World *world);
s32 Dialogs_Run(struct World *world);
s32 Legal_Run(struct World *world);
s32 UndergroundTitle_Run(struct World *world);

/* ---- the underground mode's dialogs */

s32 UndergroundStart_Run(struct World *world);
s32 UndergroundIntro_Run(struct World *world);
s32 FrontEndExit_Run(void);
s32 UndergroundMenu_Run(struct World *world);
s32 RivalChoice_Run(struct World *world);
s32 StubList_Run(struct World *world);
s32 RivalMessage_Run(struct World *world);
s32 StringWindow_Run(struct World *world);
s32 EventBoard_Run(struct World *world);
s32 TextWindow_Run(struct World *world);
s32 CustomizeCar_Run(struct World *world);
s32 Reward_Run(struct World *world);
s32 CarTrade_Run(struct World *world);
s32 CarTradeDone_Run(struct World *world);
s32 FeeScreen_Run(struct World *world);
s32 RivalChallenge_Run(struct World *world);
s32 RaceSettings_Run(struct World *world);
s32 TrackList_Run(struct World *world);
s32 RaceOptions_Run(struct World *world);
s32 DriftChallenge_Run(struct World *world);
s32 DriftLaps_Run(struct World *world);

/* ---- the front end's screens */

s32 MainMenu_Run(struct World *world);
s32 RaceNow_Run(struct World *world);
s32 RaceType_Run(struct World *world);
s32 TrackChoice_Run(struct World *world);
s32 CustomRace_Run(struct World *world);
s32 EventEditor_Run(struct World *world);
s32 MiniGames_Run(struct World *world);
s32 Performance_Run(struct World *world);
s32 PackageGroup_Run(struct World *world);
s32 ChallengeMenu_Run(struct World *world);
s32 CircuitMenu_Run(struct World *world);
s32 EventsList_Run(struct World *world);
s32 EventInfo_Run(struct World *world);
s32 ChallengeChoice_Run(struct World *world);
s32 PauseRows_Run(struct World *world);
s32 EngineTuning_Run(struct World *world);
s32 NitrousTuning_Run(struct World *world);
s32 ProfileMenu_Run(struct World *world);
s32 ViewProfile_Run(struct World *world);
s32 EditLicense_Run(struct World *world);
s32 AgeScreen_Run(struct World *world);
s32 PressureTuning_Run(struct World *world);
s32 DynoRun_Run(struct World *world);
s32 PlayerStats_Run(struct World *world);
s32 MiniGameResults_Run(struct World *world);
s32 MiniGameRules_Run(struct World *world);
s32 LinkSetup_Run(struct World *world);
s32 MultiplayerScreen_Run(struct World *world);
s32 HighScores_Run(struct World *world);
s32 PressureTuningResults_Run(struct World *world);
s32 DynoRunResults_Run(struct World *world);
s32 LinkError_Run(struct World *world);
s32 ChallengeList_Run(struct World *world);
s32 MiniGamePause_Run(struct World *world);
s32 RandomRace_Run(struct World *world);

/* ---- the entities' types */

s32 RacingCar_RunByState(struct World *world, struct Entity *entity);
s32 Entity_RunGrounded(struct World *world, struct Entity *entity);
s32 Glow_Run(struct World *world, struct Entity *entity);
s32 ObjectType14_Run(void);
s32 ObjectType15_Run(void);
s32 Trigger_RunProximity(struct World *world, struct Entity *entity);
s32 Entity_RunStill(struct World *world, struct Entity *entity);
s32 ObjectType18_Run(void);
s32 ObjectType19_Run(void);
s32 ObjectType20_Run(void);
s32 ObjectType21_Run(void);
s32 Burst_Run(struct World *world, struct Entity *entity);
s32 Burst_RunLooping(struct World *world, struct Entity *entity);
s32 ObjectType24_Run(void);
s32 ObjectType25_Run(void);
s32 ObjectType26_Run(void);
s32 ObjectType27_Run(void);
s32 FinishLine_Run(struct World *world, struct Entity *line);
s32 Checkpoint_Run(struct World *world, struct Entity *checkpoint);
s32 ObjectType30_Run(void);
s32 ObjectType31_Run(void);
s32 ObjectType32_Run(void);
s32 ObjectType33_Run(void);
s32 ObjectType34_Run(void);
s32 ObjectType35_Run(void);
s32 ObjectType36_Run(void);
s32 ObjectType37_Run(void);
s32 ObjectType38_Run(void);
s32 ObjectType39_Run(void);
s32 Entity_RunSideways(struct World *world, struct Entity *entity);
s32 Car_RunOnPath(struct World *world, struct Entity *entity);
s32 SpawnPoint_RunType42(struct World *world, struct Entity *entity);
s32 ObjectType43_Run(void);
s32 ObjectType44_Run(void);
s32 SpawnPoint_RunType45(struct World *world, struct Entity *entity);
s32 SpawnPoint_RunType46(struct World *world, struct Entity *entity);
s32 ObjectType47_Run(void);
s32 ObjectType48_Run(void);
s32 ObjectType49_Run(void);
s32 ThrownObject_Run(struct World *world, struct Entity *entity);
s32 Piece_Run(struct World *world, struct Entity *piece);
s32 Entity_RunLoopingAnimation(struct World *world, struct Entity *entity);
s32 Traffic_RunVehicle(struct World *world, struct Entity *entity);

/* ---- the views */

void Camera_PlaceView(struct World *world, struct Transform *view, s32 garage);
void View_SetUpOnFollowed(struct World *world, struct Transform *view);

#endif /* GUARD_ROUTINE_TABLES_H */
