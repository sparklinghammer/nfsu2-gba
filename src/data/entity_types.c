/* rom:0x786D48..0x786E4C -- the routine of each type of entity (entities.c,
 * render_entities.c) and of each view (view_routine.c). Of the 57 types the tracks
 * and the code give sixteen; the others are written by their number: 25 routines
 * that do nothing, and some that work but that nothing uses. */
#include "global.h"
#include "routine_tables.h"
#include "track.h"
#include "race.h"

const EntityRoutine sEntityRoutines[TYPE_COUNT] =
{
    [TYPE_PLAYER] = RacingCar_RunByState,
    [1] = RacingCar_RunByState,
    [2] = RacingCar_RunByState,
    [3] = RacingCar_RunByState,
    [TYPE_TRACK_PART] = Entity_RunGrounded,
    [5] = Entity_RunGrounded,
    [6] = Entity_RunGrounded,
    [7] = Glow_Run,
    [8] = Entity_RunGrounded,
    [9] = Entity_RunGrounded,
    [10] = Entity_RunGrounded,
    [11] = Entity_RunGrounded,
    [TYPE_TRACK_PART_B] = Entity_RunGrounded,
    [13] = Entity_RunGrounded,
    [TYPE_EMPTY_CAR] = (EntityRoutine)ObjectType14_Run,
    [15] = (EntityRoutine)ObjectType15_Run,
    [TYPE_TRIGGER] = Trigger_RunProximity,
    [17] = Entity_RunStill,
    [18] = (EntityRoutine)ObjectType18_Run,
    [19] = (EntityRoutine)ObjectType19_Run,
    [20] = (EntityRoutine)ObjectType20_Run,
    [21] = (EntityRoutine)ObjectType21_Run,
    [TYPE_BURST] = Burst_Run,
    [23] = Burst_RunLooping,
    [24] = (EntityRoutine)ObjectType24_Run,
    [25] = (EntityRoutine)ObjectType25_Run,
    [26] = (EntityRoutine)ObjectType26_Run,
    [27] = (EntityRoutine)ObjectType27_Run,
    [TYPE_FINISH_LINE] = FinishLine_Run,
    [TYPE_CHECKPOINT] = Checkpoint_Run,
    [30] = (EntityRoutine)ObjectType30_Run,
    [31] = (EntityRoutine)ObjectType31_Run,
    [32] = (EntityRoutine)ObjectType32_Run,
    [33] = (EntityRoutine)ObjectType33_Run,
    [34] = (EntityRoutine)ObjectType34_Run,
    [35] = (EntityRoutine)ObjectType35_Run,
    [36] = (EntityRoutine)ObjectType36_Run,
    [37] = (EntityRoutine)ObjectType37_Run,
    [38] = (EntityRoutine)ObjectType38_Run,
    [39] = (EntityRoutine)ObjectType39_Run,
    [TYPE_SCENERY] = Entity_RunSideways,
    [TYPE_CAR_ON_PATH] = Car_RunOnPath,
    [TYPE_SPAWN_AHEAD] = SpawnPoint_RunType42,
    [TYPE_GARAGE_PLACE] = (EntityRoutine)ObjectType43_Run,
    [44] = (EntityRoutine)ObjectType44_Run,
    [TYPE_SPAWN] = SpawnPoint_RunType45,
    [46] = SpawnPoint_RunType46,
    [47] = (EntityRoutine)ObjectType47_Run,
    [48] = (EntityRoutine)ObjectType48_Run,
    [49] = (EntityRoutine)ObjectType49_Run,
    [50] = (EntityRoutine)ObjectType14_Run,
    [TYPE_THROWN] = ThrownObject_Run,
    [TYPE_PIECE] = Piece_Run,
    [53] = Entity_RunLoopingAnimation,
    [TYPE_TRAFFIC] = Traffic_RunVehicle,
    [55] = Trigger_RunProximity,
    [56] = Entity_RunStill,
};

/* The views are placed by one routine, from the offsets of race_views.c; the view
 * fixed on an entity has its own. */
const ViewRoutine sViewRoutines[8] =
{
    [VIEW_NONE] = (ViewRoutine)Camera_PlaceView,
    [VIEW_INSIDE] = (ViewRoutine)Camera_PlaceView,
    [VIEW_BEHIND] = (ViewRoutine)Camera_PlaceView,
    [3] = (ViewRoutine)Camera_PlaceView,
    [VIEW_START] = (ViewRoutine)Camera_PlaceView,
    [VIEW_ON_CAR] = (ViewRoutine)Camera_PlaceView,
    [6] = (ViewRoutine)Camera_PlaceView,
    [VIEW_ENTITY] = (ViewRoutine)View_SetUpOnFollowed,
};
