/* The tracks' list, the lines across the path and the race's results. */
#ifndef GUARD_RACE_DATA_H
#define GUARD_RACE_DATA_H

#include "geometry.h"

/* The records of sTracks: a circuit's, then, one further, the same circuit the
 * other way round (the way's bit of the race). */
enum
{
    TRACK_MENU_WORLD,           /* the front end's and the garage's world */
    TRACK_MAIN_STREET_DRAG = 1,
    TRACK_WAREHOUSE_DRAG = 3,
    TRACK_FAIRGROUND_DRAG = 5,
    TRACK_FREEWAY_DRAG = 7,
    TRACK_OLD_CITY = 9,
    TRACK_FINANCIAL = 11,
    TRACK_CITY_HALL = 13,
    TRACK_INDUSTRIAL_TOUR = 15,
    TRACK_DOCKS = 17,
    TRACK_FAIRGROUND = 19,
    TRACK_STADIUM = 21,
    TRACK_ARCHWAY = 23,
    TRACK_AIRPORT = 25,
    TRACK_FREEWAY = 27,
    TRACK_CITYS_EDGE = 29,
    TRACK_DOCKS_DRIFT = 31,
    TRACK_FINANCIAL_AGAIN = 33, /* TRACK_FINANCIAL's lists without its gates; no menu has it */
    TRACK_COUNT
};

#define THE_OTHER_WAY 1         /* added to a circuit's record */

/* A track, 12 bytes. */
struct TrackRecord
{
    u8 scene;                   /* +0x00: into gScene */
    u8 group;                   /* +0x01: into gTrackGroup */
    u8 unknown_02;              /* +0x02: 0 */
    u8 unusedRaced;             /* +0x03: 0xFF for the circuits, 0 for the first and the last
                                   record; read by nothing, as the next */
    s32 unusedShare;            /* +0x04: 0.33 for a circuit, 0.3 for a drag or a drift, in
                                   1/32768ths */
    u16 map;                    /* +0x08: its map in the menus' directory, 0 for none */
    u16 unknown_0A;             /* +0x0A: 0 */
};

#define MAX_GATES           256     /* the places of a track's table of gates */

/* A line across the path, a gate: 24 bytes. */
struct PathLine
{
    s32 x;                      /* +0x00: its first end; RECORDS_END after the last line */
    s32 z;                      /* +0x04 */
    struct Point2 end;          /* +0x08: its other end */
    s16 normalX;                /* +0x10 */
    s16 normalZ;                /* +0x12 */
    u16 point;                  /* +0x14: its point of the path */
    u16 link;                   /* +0x16: the line of the other set it stands for, 0xFFFF for
                                   none */
};

/* The four racers' results, 48 bytes. */
struct CarResults
{
    u8 drivenCars[4];           /* +0x00: the car each racer drives (the race's set-up) */
    u8 cars[4];                 /* +0x04: the car of each row, moved with the rows when
                                   Results_SortColumn sorts them */
    s8 points[4];               /* +0x08: given by place */
    u8 order[4];                /* +0x0C: the car in each place */
    s32 second[4];              /* +0x10: compared with the second records */
    s32 first[4];               /* +0x20: compared with the events' records */
};

extern const struct TrackRecord sTracks[TRACK_COUNT];
#define RECORDS_END         0x7FFFFFFF

/* The counts of a track's world. */
enum
{
    COUNT_NODES,
    COUNT_POINTS,
    COUNT_PLACEMENTS,
    COUNT_PICTURES,             /* its city's textures */
    COUNT_SEGMENTS,
    COUNT_PATH_POINTS,
    COUNT_NUMBER,               /* the track's number in its city; read by nothing, as the next */
    COUNT_UNUSED,
    COUNT_COUNT
};

/* By track group: the placements, the path's segments, its points, how many
 * of each, and the lines across it. */
extern const void *const sGroupRecordLists[TRACK_COUNT][5];
extern struct PathLine *gGates;             /* the main set's, then a second set's */
extern struct CarResults gRaceResults;      /* the race's results */
extern struct CarResults gResultsCopy;      /* the copy the results screens read */

struct TrackMenu;

/* ---- the variables */

/* The career's events, a list a mode (events_list.c has its own). */
extern const struct TrackMenu sCareerEventLists[];

#endif /* GUARD_RACE_DATA_H */
