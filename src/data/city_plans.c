/* rom:0x65D0CC..0x6DEDE4 -- the plans of the four cities.
 *
 * A city is cut into sectors (struct TrackNode), convex pieces of ground that a ceiling
 * may cover. A sector's points follow each other in the second list (struct TrackPoint),
 * and each carries the wall from it to the next: closed, or open on the sector across it.
 * The tracks of a city share its plan (track_lists.c); the race draws it from here
 * (render_box.c) and drives on it (track_ground.c, track_walls.c).
 *
 * City 0 is Main Street's and the old one, 1 the industrial tour and the docks, 2 the
 * fairground, the stadium and the archway, 3 the airport and the freeway.
 *
 * The lists are the game's plans and are not published: scripts/game_tracks.py reads them
 * from the cartridge, and scripts/build_modified.py takes them from files one can edit. */
#include "global.h"
#include "track_data.h"

const struct TrackNode sScene0Nodes[] =
{
#include "city0/sectors.inc"
};

const struct TrackPoint sScene0Points[] =
{
#include "city0/walls.inc"
};

const struct TrackNode sScene1Nodes[] =
{
#include "city1/sectors.inc"
};

const struct TrackPoint sScene1Points[] =
{
#include "city1/walls.inc"
};

const struct TrackNode sScene2Nodes[] =
{
#include "city2/sectors.inc"
};

const struct TrackPoint sScene2Points[] =
{
#include "city2/walls.inc"
};

const struct TrackNode sScene3Nodes[] =
{
#include "city3/sectors.inc"
};

const struct TrackPoint sScene3Points[] =
{
#include "city3/walls.inc"
};
