/* One way of a circuit, for src/data/track_lists.c, which gives before each inclusion:
 *
 *   TRACK     the name of its tables, as in sOldCityPath
 *   FOLDER    the folder of its lists (scripts/game_tracks.py)
 *   CITY      the number of its city
 *   NUMBER    its number among the tracks of that city
 *
 * They are taken back at the end. */
const u16 TABLE(TRACK, Counts)[COUNT_COUNT] =
{
    [COUNT_NODES] = NODES_OF(CITY),
    [COUNT_POINTS] = POINTS_OF(CITY),
    [COUNT_PICTURES] = CITY_PICTURES,
    [COUNT_NUMBER] = NUMBER,
#include LIST(FOLDER, counts)
};

const struct Entity TABLE(TRACK, Placements)[] =
{
#include LIST(FOLDER, placements)
};

const struct PathSegment TABLE(TRACK, Segments)[] =
{
#include LIST(FOLDER, segments)
};

const struct PathPoint TABLE(TRACK, Path)[] =
{
#include LIST(FOLDER, path)
};

#undef TRACK
#undef FOLDER
#undef CITY
#undef NUMBER
