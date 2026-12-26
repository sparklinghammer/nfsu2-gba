/* rom:0x77C2E4..0x77C72A -- the career's events and the race menus' tracks:
 * which events each mode holds, their names and tracks, and which tracks
 * each menu offers (events_list.c, track_choice.c, race_random.c). A track
 * is its record in sTracks, the way of the race's bit clear. */
#include "global.h"
#include "career.h"
#include "race_data.h"
#include "screens.h"
#include "text_ids.h"

/* Each career mode's first event among the eighty, and how many it has. */
const u8 sModeEvents[CAREER_MODE_COUNT][2] =
{
    { 0, 15 },                          /* CAREER_DRAG */
    { 15, 15 },                         /* CAREER_DRIFT */
    { 30, 15 },                         /* CAREER_LEVEL_1 */
    { 45, 20 },                         /* CAREER_LEVEL_2 */
    { 65, 15 },                         /* CAREER_LEVEL_3 */
};

/* The events of each mode, in the order they open. */
const struct TrackMenu sCareerEventLists[CAREER_MODE_COUNT] =
{
    {                                   /* CAREER_DRAG */
        15,
        {
            { TEXT_MAIN_STREET_DRAG1, TRACK_MAIN_STREET_DRAG },
            { TEXT_MAIN_STREET_DRAG2, TRACK_MAIN_STREET_DRAG },
            { TEXT_FAIRGROUND_DRAG1, TRACK_FAIRGROUND_DRAG },
            { TEXT_MAIN_STREET_DRAG3, TRACK_MAIN_STREET_DRAG },
            { TEXT_MAIN_STREET_DRAG4, TRACK_MAIN_STREET_DRAG },
            { TEXT_FAIRGROUND_DRAG2, TRACK_FAIRGROUND_DRAG },
            { TEXT_MAIN_STREET_DRAG5, TRACK_MAIN_STREET_DRAG },
            { TEXT_FAIRGROUND_DRAG3, TRACK_FAIRGROUND_DRAG },
            { TEXT_WAREHOUSE_DRAG1, TRACK_WAREHOUSE_DRAG },
            { TEXT_WAREHOUSE_DRAG2, TRACK_WAREHOUSE_DRAG },
            { TEXT_FAIRGROUND_DRAG4, TRACK_FAIRGROUND_DRAG },
            { TEXT_WAREHOUSE_DRAG3, TRACK_WAREHOUSE_DRAG },
            { TEXT_WAREHOUSE_DRAG4, TRACK_WAREHOUSE_DRAG },
            { TEXT_FAIRGROUND_DRAG5, TRACK_FAIRGROUND_DRAG },
            { TEXT_WAREHOUSE_DRAG5, TRACK_WAREHOUSE_DRAG },
        },
    },
    {                                   /* CAREER_DRIFT */
        15,
        {
            { TEXT_DOCKS_DRIFT1, TRACK_DOCKS_DRIFT },
            { TEXT_DOCKS_DRIFT2, TRACK_DOCKS_DRIFT },
            { TEXT_ARCHWAY_DRIFT1, TRACK_ARCHWAY },
            { TEXT_DOCKS_DRIFT3, TRACK_DOCKS_DRIFT },
            { TEXT_DOCKS_DRIFT4, TRACK_DOCKS_DRIFT },
            { TEXT_ARCHWAY_DRIFT2, TRACK_ARCHWAY },
            { TEXT_DOCKS_DRIFT5, TRACK_DOCKS_DRIFT },
            { TEXT_ARCHWAY_DRIFT3, TRACK_ARCHWAY },
            { TEXT_CITYSEDGE_DRIFT1, TRACK_CITYS_EDGE },
            { TEXT_CITYSEDGE_DRIFT2, TRACK_CITYS_EDGE },
            { TEXT_ARCHWAY_DRIFT4, TRACK_ARCHWAY },
            { TEXT_CITYSEDGE_DRIFT3, TRACK_CITYS_EDGE },
            { TEXT_CITYSEDGE_DRIFT4, TRACK_CITYS_EDGE },
            { TEXT_ARCHWAY_DRIFT5, TRACK_ARCHWAY },
            { TEXT_CITYSEDGE_DRIFT5, TRACK_CITYS_EDGE },
        },
    },
    {                                   /* CAREER_LEVEL_1 */
        15,
        {
            { TEXT_CITYHALL1, TRACK_CITY_HALL },
            { TEXT_CITYHALL2, TRACK_CITY_HALL },
            { TEXT_INDUSTRIAL_TOUR1, TRACK_INDUSTRIAL_TOUR },
            { TEXT_CITYHALL3, TRACK_CITY_HALL },
            { TEXT_INDUSTRIAL_TOUR2, TRACK_INDUSTRIAL_TOUR },
            { TEXT_CITYHALL4, TRACK_CITY_HALL },
            { TEXT_CITYHALL5, TRACK_CITY_HALL },
            { TEXT_FAIRGROUNDS1, TRACK_FAIRGROUND },
            { TEXT_INDUSTRIAL_TOUR3, TRACK_INDUSTRIAL_TOUR },
            { TEXT_INDUSTRIAL_TOUR4, TRACK_INDUSTRIAL_TOUR },
            { TEXT_FAIRGROUNDS2, TRACK_FAIRGROUND },
            { TEXT_FAIRGROUNDS3, TRACK_FAIRGROUND },
            { TEXT_INDUSTRIAL_TOUR5, TRACK_INDUSTRIAL_TOUR },
            { TEXT_FAIRGROUNDS4, TRACK_FAIRGROUND },
            { TEXT_FAIRGROUNDS5, TRACK_FAIRGROUND },
        },
    },
    {                                   /* CAREER_LEVEL_2 */
        20,
        {
            { TEXT_FREEWAY1, TRACK_FREEWAY },
            { TEXT_STADIUM1, TRACK_STADIUM },
            { TEXT_FREEWAY2, TRACK_FREEWAY },
            { TEXT_FREEWAY3, TRACK_FREEWAY },
            { TEXT_STADIUM2, TRACK_STADIUM },
            { TEXT_STADIUM3, TRACK_STADIUM },
            { TEXT_DOCKS1, TRACK_DOCKS },
            { TEXT_FREEWAY4, TRACK_FREEWAY },
            { TEXT_STADIUM4, TRACK_STADIUM },
            { TEXT_STADIUM5, TRACK_STADIUM },
            { TEXT_DOCKS2, TRACK_DOCKS },
            { TEXT_FREEWAY5, TRACK_FREEWAY },
            { TEXT_ARCHWAY1, TRACK_ARCHWAY },
            { TEXT_DOCKS3, TRACK_DOCKS },
            { TEXT_ARCHWAY2, TRACK_ARCHWAY },
            { TEXT_ARCHWAY3, TRACK_ARCHWAY },
            { TEXT_DOCKS4, TRACK_DOCKS },
            { TEXT_ARCHWAY4, TRACK_ARCHWAY },
            { TEXT_DOCKS5, TRACK_DOCKS },
            { TEXT_ARCHWAY5, TRACK_ARCHWAY },
        },
    },
    {                                   /* CAREER_LEVEL_3 */
        15,
        {
            { TEXT_FINANCIAL1, TRACK_FINANCIAL },
            { TEXT_FINANCIAL2, TRACK_FINANCIAL },
            { TEXT_OLDCITY1, TRACK_OLD_CITY },
            { TEXT_OLDCITY2, TRACK_OLD_CITY },
            { TEXT_FINANCIAL3, TRACK_FINANCIAL },
            { TEXT_OLDCITY3, TRACK_OLD_CITY },
            { TEXT_AIRPORT1, TRACK_AIRPORT },
            { TEXT_FINANCIAL4, TRACK_FINANCIAL },
            { TEXT_FINANCIAL5, TRACK_FINANCIAL },
            { TEXT_AIRPORT2, TRACK_AIRPORT },
            { TEXT_AIRPORT3, TRACK_AIRPORT },
            { TEXT_OLDCITY4, TRACK_OLD_CITY },
            { TEXT_OLDCITY5, TRACK_OLD_CITY },
            { TEXT_AIRPORT4, TRACK_AIRPORT },
            { TEXT_AIRPORT5, TRACK_AIRPORT },
        },
    },
};

/* The gates of the twelve circuits; the two drift circuits have their drifts'. */
#define CIRCUIT_GATES \
    GATE_CITY_HALL, GATE_INDUSTRIAL_TOUR, GATE_FAIRGROUND, GATE_FREEWAY, \
    GATE_STADIUM, GATE_DOCKS, GATE_ARCHWAY, GATE_FINANCIAL, \
    GATE_OLD_CITY, GATE_AIRPORT, GATE_DOCKS_DRIFT, GATE_CITYS_EDGE_DRIFT

/* The small progress gate that opens each track of a menu
 * (ProgressGates_Get), in the order of sTrackMenus. */
const u8 sTrackGates[TRACK_MENU_COUNT][12] =
{
    { CIRCUIT_GATES },                              /* MODE_CIRCUIT */
    { GATE_MAIN_STREET_DRAG },                      /* MODE_SPRINT */
    {                                               /* MODE_DRAG */
        GATE_MAIN_STREET_DRAG, GATE_FAIRGROUND_DRAG, GATE_WAREHOUSE_DRAG, GATE_AIRPORT,
    },
    { CIRCUIT_GATES },                              /* MODE_DRIFT */
    { CIRCUIT_GATES },                              /* MODE_LAP_KNOCKOUT */
    { CIRCUIT_GATES },                              /* MODE_TIME_TRIAL */
    { CIRCUIT_GATES },                              /* MODE_FREE_RUN */
};

/* Where a track's best time is kept (sNewRecordsNext, race_limits.c), by
 * pair of track records: 1 and 2, 3 and 4... */
const u8 sCircuitRecordSlots[16] =
{
    0, 2, 1, 3, 12, 11, 4, 5, 9, 6, 8, 10, 13, 7, 15, 14,
};

/* The twelve circuits of five menus, the two drift circuits last. */
#define TWELVE_CIRCUITS \
    { TEXT_TRACK9, TRACK_CITY_HALL }, \
    { TEXT_TRACK10, TRACK_INDUSTRIAL_TOUR }, \
    { TEXT_TRACK12, TRACK_FAIRGROUND }, \
    { TEXT_TRACK15, TRACK_FREEWAY }, \
    { TEXT_TRACK13, TRACK_STADIUM }, \
    { TEXT_TRACK11, TRACK_DOCKS }, \
    { TEXT_TRACK14, TRACK_ARCHWAY }, \
    { TEXT_TRACK8, TRACK_FINANCIAL }, \
    { TEXT_TRACK7, TRACK_OLD_CITY }, \
    { TEXT_TRACK16, TRACK_AIRPORT }, \
    { TEXT_TRACK5, TRACK_DOCKS_DRIFT }, \
    { TEXT_TRACK4, TRACK_CITYS_EDGE }

/* The tracks of each race mode. */
const struct TrackMenu sTrackMenus[TRACK_MENU_COUNT] =
{
    {                                   /* MODE_CIRCUIT */
        12,
        { TWELVE_CIRCUITS },
    },
    {                                   /* MODE_SPRINT */
        1,
        {
            { TEXT_TRACK1, TRACK_MAIN_STREET_DRAG },
        },
    },
    {                                   /* MODE_DRAG */
        4,
        {
            { TEXT_TRACK1, TRACK_MAIN_STREET_DRAG },
            { TEXT_TRACK3, TRACK_FAIRGROUND_DRAG },
            { TEXT_TRACK2, TRACK_WAREHOUSE_DRAG },
            { TEXT_TRACK15, TRACK_FREEWAY_DRAG },
        },
    },
    {                                   /* MODE_DRIFT */
        12,
        { TWELVE_CIRCUITS },
    },
    {                                   /* MODE_LAP_KNOCKOUT */
        12,
        { TWELVE_CIRCUITS },
    },
    {                                   /* MODE_TIME_TRIAL */
        12,
        { TWELVE_CIRCUITS },
    },
    {                                   /* MODE_FREE_RUN */
        12,
        { TWELVE_CIRCUITS },
    },
};
