/* rom:0x367858..0x37A93C -- the game's 78 models (struct Model, world.h): the cars, each
 * with a second model for a distance, the traffic, the spoilers, the landmarks and what
 * stands by the road. model_numbers.h names them.
 *
 * The models' parts follow each other in five tables. A polygon has three or four
 * corners, and a corner is a point and a place in the picture, both counted from the
 * model's first. Four corners a polygon are kept in the tables, so a model with triangles
 * leaves room after its last one.
 *
 * The models are the game's and are not published: scripts/game_models.py reads them from
 * the cartridge as OBJ files, and scripts/build_modified.py takes them from files one can
 * edit. Their firsts are worked out there. */
#include "global.h"
#include "track_data.h"
#include "render.h"
#include "model_numbers.h"

/* One model: the points, the places in the picture and the polygons before it, and its own. */
#define MODEL(points, places, polygons, point_count, place_count, polygon_count) \
    { \
        .firstPoint = (points), .firstIndex = 4 * (polygons), .firstTexPoint = (places), \
        .unusedFirstPolygon = (polygons), .unusedFirstPoint = (points), \
        .unusedFirstSize = (polygons), .firstTexIndex = 4 * (polygons), \
        .firstSize = (polygons), .flags = MODEL_TEXTURED | MODEL_UNUSED_FLAGS, \
        .polygonCount = (polygon_count), .pointCount = (point_count), \
        .texPointCount = (place_count) \
    }

const struct Model sModels[MODEL_COUNT - 1] =
{
#include "models/models.inc"
};

/* x, y and z: y goes down, z forwards. */
const s16 sModelPoints[] =
{
#include "models/points.inc"
};

/* Each corner's point. The points end in the middle of a word, and this table starts on one. */
const u16 sModelIndices[] __attribute__((aligned(4))) =
{
#include "models/corners.inc"
};

/* And its place in the picture. */
const u16 sModelTexIndices[] =
{
#include "models/tex_corners.inc"
};

/* Across the whole picture from 0 to 32,767, both ways. */
const struct TexPoint sModelTexPoints[] =
{
#include "models/tex_points.inc"
};

/* Each polygon's number of corners. */
const u8 sModelSizes[] =
{
#include "models/sizes.inc"
};
