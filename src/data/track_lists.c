/* rom:0x6DEDE4..0x73C7E8 -- what each track adds to its city (city_plans.c): how many of
 * each thing its world has, what stands on it (struct Entity, as World_SetUpEntities copies
 * them), the path the opponents follow, in segments and points, and the gates across it.
 *
 * A circuit has two records, one a way. Segment 0 of the path is the lap; the others are
 * shortcuts, reached by a point's branch, and side roads. A track has two lists of gates
 * in one table: those of the lap, then those of the way that takes every shortcut, with the
 * gate of the other list wherever the two ways part or meet (path_lines.c). The table has
 * 256 places, and the last ones are the mark of the end.
 *
 * The garage's world is first, plan and all: a room of three sectors and one car.
 *
 * The lists are the game's and are not published: scripts/game_tracks.py reads them from
 * the cartridge, and scripts/build_modified.py takes them from files one can edit. */
#include "global.h"
#include "entity.h"
#include "track_data.h"

#define CITY_PICTURES   194             /* sScenePictures' */
#define GARAGE_PICTURES 5               /* sMenuWorldPictures' */

/* The sectors and the corners of each city, as city_plans.c's lists have them. */
#define CITY0_NODES     578
#define CITY0_POINTS    2503
#define CITY1_NODES     396
#define CITY1_POINTS    1686
#define CITY2_NODES     357
#define CITY2_POINTS    1519
#define CITY3_NODES     241
#define CITY3_POINTS    1002

#define NODES_OF_(city)         CITY##city##_NODES
#define NODES_OF(city)          NODES_OF_(city)
#define POINTS_OF_(city)        CITY##city##_POINTS
#define POINTS_OF(city)         POINTS_OF_(city)

#define TABLE_(track, what)     s##track##what
#define TABLE(track, what)      TABLE_(track, what)
#define FILE_(name)             #name
#define LIST_(folder, what)     FILE_(folder/what.inc)
#define LIST(folder, what)      LIST_(folder, what)

/* ---- the garage */

const u16 sMenuWorldCounts[COUNT_COUNT] =
{
    [COUNT_NODES] = 3,
    [COUNT_POINTS] = 12,
    [COUNT_PLACEMENTS] = 1,
    [COUNT_PICTURES] = GARAGE_PICTURES,
    [COUNT_NUMBER] = 0xF804,            /* never set by the authors' tool */
};

const struct TrackNode sMenuWorldNodes[] =
{
#include "garage/sectors.inc"
};

const struct TrackPoint sMenuWorldPoints[] =
{
#include "garage/walls.inc"
};

const struct Entity sMenuWorldPlacements[] =
{
#include "garage/placements.inc"
};

/* ---- the tracks, city by city */

#define TRACK  OldCity
#define FOLDER old_city
#define CITY   0
#define NUMBER 0
#include "track_lists.inc"

#define TRACK  OldCityReversed
#define FOLDER old_city_reversed
#define CITY   0
#define NUMBER 1
#include "track_lists.inc"

#define TRACK  Financial
#define FOLDER financial
#define CITY   0
#define NUMBER 2
#include "track_lists.inc"

#define TRACK  FinancialReversed
#define FOLDER financial_reversed
#define CITY   0
#define NUMBER 3
#include "track_lists.inc"

#define TRACK  MainStreetDrag
#define FOLDER main_street_drag
#define CITY   0
#define NUMBER 4
#include "track_lists.inc"

#define TRACK  MainStreetDragReversed
#define FOLDER main_street_drag_reversed
#define CITY   0
#define NUMBER 5
#include "track_lists.inc"

#define TRACK  CitysEdge
#define FOLDER citys_edge
#define CITY   0
#define NUMBER 6
#include "track_lists.inc"

#define TRACK  CitysEdgeReversed
#define FOLDER citys_edge_reversed
#define CITY   0
#define NUMBER 7
#include "track_lists.inc"

#define TRACK  CityHall
#define FOLDER city_hall
#define CITY   0
#define NUMBER 8
#include "track_lists.inc"

#define TRACK  CityHallReversed
#define FOLDER city_hall_reversed
#define CITY   0
#define NUMBER 9
#include "track_lists.inc"

#define TRACK  IndustrialTour
#define FOLDER industrial_tour
#define CITY   1
#define NUMBER 0
#include "track_lists.inc"

#define TRACK  IndustrialTourReversed
#define FOLDER industrial_tour_reversed
#define CITY   1
#define NUMBER 1
#include "track_lists.inc"

#define TRACK  Docks
#define FOLDER docks
#define CITY   1
#define NUMBER 2
#include "track_lists.inc"

#define TRACK  DocksReversed
#define FOLDER docks_reversed
#define CITY   1
#define NUMBER 3
#include "track_lists.inc"

#define TRACK  WarehouseDrag
#define FOLDER warehouse_drag
#define CITY   1
#define NUMBER 4
#include "track_lists.inc"

#define TRACK  WarehouseDragReversed
#define FOLDER warehouse_drag_reversed
#define CITY   1
#define NUMBER 5
#include "track_lists.inc"

#define TRACK  DocksDrift
#define FOLDER docks_drift
#define CITY   1
#define NUMBER 6
#include "track_lists.inc"

#define TRACK  DocksDriftReversed
#define FOLDER docks_drift_reversed
#define CITY   1
#define NUMBER 7
#include "track_lists.inc"

#define TRACK  Fairground
#define FOLDER fairground
#define CITY   2
#define NUMBER 0
#include "track_lists.inc"

#define TRACK  FairgroundReversed
#define FOLDER fairground_reversed
#define CITY   2
#define NUMBER 1
#include "track_lists.inc"

#define TRACK  Stadium
#define FOLDER stadium
#define CITY   2
#define NUMBER 2
#include "track_lists.inc"

#define TRACK  StadiumReversed
#define FOLDER stadium_reversed
#define CITY   2
#define NUMBER 3
#include "track_lists.inc"

#define TRACK  FairgroundDrag
#define FOLDER fairground_drag
#define CITY   2
#define NUMBER 4
#include "track_lists.inc"

#define TRACK  FairgroundDragReversed
#define FOLDER fairground_drag_reversed
#define CITY   2
#define NUMBER 5
#include "track_lists.inc"

#define TRACK  Archway
#define FOLDER archway
#define CITY   2
#define NUMBER 6
#include "track_lists.inc"

#define TRACK  ArchwayReversed
#define FOLDER archway_reversed
#define CITY   2
#define NUMBER 7
#include "track_lists.inc"

#define TRACK  Airport
#define FOLDER airport
#define CITY   3
#define NUMBER 0
#include "track_lists.inc"

#define TRACK  AirportReversed
#define FOLDER airport_reversed
#define CITY   3
#define NUMBER 1
#include "track_lists.inc"

#define TRACK  Freeway
#define FOLDER freeway
#define CITY   3
#define NUMBER 2
#include "track_lists.inc"

#define TRACK  FreewayReversed
#define FOLDER freeway_reversed
#define CITY   3
#define NUMBER 3
#include "track_lists.inc"

#define TRACK  FreewayDrag
#define FOLDER freeway_drag
#define CITY   3
#define NUMBER 4
#include "track_lists.inc"

#define TRACK  FreewayDragReversed
#define FOLDER freeway_drag_reversed
#define CITY   3
#define NUMBER 5
#include "track_lists.inc"

/* ---- the gates, in the same order */

const struct PathLine sOldCityGates[MAX_GATES] =
{
#include "old_city/gates.inc"
};

const struct PathLine sOldCityReversedGates[MAX_GATES] =
{
#include "old_city_reversed/gates.inc"
};

const struct PathLine sFinancialGates[MAX_GATES] =
{
#include "financial/gates.inc"
};

const struct PathLine sFinancialReversedGates[MAX_GATES] =
{
#include "financial_reversed/gates.inc"
};

const struct PathLine sMainStreetDragGates[MAX_GATES] =
{
#include "main_street_drag/gates.inc"
};

const struct PathLine sMainStreetDragReversedGates[MAX_GATES] =
{
#include "main_street_drag_reversed/gates.inc"
};

const struct PathLine sCitysEdgeGates[MAX_GATES] =
{
#include "citys_edge/gates.inc"
};

const struct PathLine sCitysEdgeReversedGates[MAX_GATES] =
{
#include "citys_edge_reversed/gates.inc"
};

const struct PathLine sCityHallGates[MAX_GATES] =
{
#include "city_hall/gates.inc"
};

const struct PathLine sCityHallReversedGates[MAX_GATES] =
{
#include "city_hall_reversed/gates.inc"
};

const struct PathLine sIndustrialTourGates[MAX_GATES] =
{
#include "industrial_tour/gates.inc"
};

const struct PathLine sIndustrialTourReversedGates[MAX_GATES] =
{
#include "industrial_tour_reversed/gates.inc"
};

const struct PathLine sDocksGates[MAX_GATES] =
{
#include "docks/gates.inc"
};

const struct PathLine sDocksReversedGates[MAX_GATES] =
{
#include "docks_reversed/gates.inc"
};

const struct PathLine sWarehouseDragGates[MAX_GATES] =
{
#include "warehouse_drag/gates.inc"
};

const struct PathLine sWarehouseDragReversedGates[MAX_GATES] =
{
#include "warehouse_drag_reversed/gates.inc"
};

const struct PathLine sDocksDriftGates[MAX_GATES] =
{
#include "docks_drift/gates.inc"
};

const struct PathLine sDocksDriftReversedGates[MAX_GATES] =
{
#include "docks_drift_reversed/gates.inc"
};

const struct PathLine sFairgroundGates[MAX_GATES] =
{
#include "fairground/gates.inc"
};

const struct PathLine sFairgroundReversedGates[MAX_GATES] =
{
#include "fairground_reversed/gates.inc"
};

const struct PathLine sStadiumGates[MAX_GATES] =
{
#include "stadium/gates.inc"
};

const struct PathLine sStadiumReversedGates[MAX_GATES] =
{
#include "stadium_reversed/gates.inc"
};

const struct PathLine sFairgroundDragGates[MAX_GATES] =
{
#include "fairground_drag/gates.inc"
};

const struct PathLine sFairgroundDragReversedGates[MAX_GATES] =
{
#include "fairground_drag_reversed/gates.inc"
};

const struct PathLine sArchwayGates[MAX_GATES] =
{
#include "archway/gates.inc"
};

const struct PathLine sArchwayReversedGates[MAX_GATES] =
{
#include "archway_reversed/gates.inc"
};

const struct PathLine sAirportGates[MAX_GATES] =
{
#include "airport/gates.inc"
};

const struct PathLine sAirportReversedGates[MAX_GATES] =
{
#include "airport_reversed/gates.inc"
};

const struct PathLine sFreewayGates[MAX_GATES] =
{
#include "freeway/gates.inc"
};

const struct PathLine sFreewayReversedGates[MAX_GATES] =
{
#include "freeway_reversed/gates.inc"
};

const struct PathLine sFreewayDragGates[MAX_GATES] =
{
#include "freeway_drag/gates.inc"
};

const struct PathLine sFreewayDragReversedGates[MAX_GATES] =
{
#include "freeway_drag_reversed/gates.inc"
};
