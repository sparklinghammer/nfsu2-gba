/* rom:0x786EB4..0x786F44 -- what a track does of its own (track_platforms.c): two
 * circuits have moving parts of the ground and the walls, set otherwise for each
 * way of driving, and four textures of the cities are animated. */
#include "global.h"
#include "race_data.h"
#include "track.h"

/* The routine of each track, none for the others. */
const TrackRoutine sTrackGroupRoutines[TRACK_COUNT] =
{
    [TRACK_FINANCIAL] = PlatformsA_SetOneWay,
    [TRACK_FINANCIAL + THE_OTHER_WAY] = PlatformsA_SetOtherWay,
    [TRACK_CITY_HALL] = PlatformsB_SetOneWay,
    [TRACK_CITY_HALL + THE_OTHER_WAY] = PlatformsB_SetOtherWay,
};

const u16 sAnimatedPictures[4] =
{
    14, 84, 86, 112,
};
