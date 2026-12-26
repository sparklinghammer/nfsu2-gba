/* STREET PROPS: things by the roads of the four cities, that the cartridge holds and no track
 * places (augmented build only; scripts/build_augmented.py).
 *
 * Three street lamps, a telephone kiosk, a skip full of rubble and a yellow works vehicle are
 * whole textured models; a pylon and two telegraph poles are flat pictures that face the view.
 * They become sceneries as the makers' own (TYPE_SCENERY): nothing runs them, the renderer
 * calls them when it comes to their sector, and they draw no random number.
 *
 * Where they stand: in a sector that no car can reach, so nothing has to stop a car there: a
 * yard open to the road, or past a wall that one can see over. The renderer keeps the things
 * of a near sector for the end, over the whole picture, so a wall hides them only when the
 * side they are seen through forbids that (0x800), as before most of the makers' sceneries.
 * And no prop is lower than the road beside it: it would be painted over that road. The places
 * were found from the tracks' plans, then looked at in races, from the road.
 *
 * What holds them: records of their own, past the world's 32 spare ones. The race needs all of
 * those: the dust of tyres that spin takes twenty-four, and a throw refused leaves the random
 * numbers elsewhere. This way no entity changes its number either, and the cars, the traffic
 * and the random numbers of a race are the same with the props and without, from the same
 * seed. Not in the rain: its drops fall by the video frames and draw random numbers, so
 * whatever makes the picture longer to draw changes the race. */
#include "global.h"
#include "link_exchange.h"
#include "memory.h"
#include "model_numbers.h"
#include "race.h"
#include "race_data.h"
#include "scene.h"
#include "track.h"
#include "world.h"
#include "extras.h"

#define MODELS_PICTURE      932         /* the one that the six models share */
#define PYLON_PICTURE       999
#define OLD_POLE_PICTURE    1003
#define POLE_PICTURE        1004

#define NO_MODEL            0           /* the picture by itself, facing the view */
#define MODEL_SCALE         1200        /* the makers' sceneries', for a model without effect */

#define NO_GROUND_RECORD    0xFF

#define SPARE_ENTITIES      32          /* World_Load's */

enum
{
    LAMP_ONE_ARM,
    LAMP_TWO_ARMS,
    LAMP_POST,
    KIOSK,
    SKIP,
    WORKS_VEHICLE,
    PYLON,
    OLD_POLE,                           /* its crossbars are broken */
    POLE
};

struct PropKind
{
    s16 model;
    u16 picture;
    u16 scale;                          /* 256 makes a picture's dot one unit, 80 to the metre */
};

static const struct PropKind sPropKinds[] =
{
    { MODEL_STREET_LAMP_ONE_ARM, MODELS_PICTURE, MODEL_SCALE },
    { MODEL_STREET_LAMP_TWO_ARMS, MODELS_PICTURE, MODEL_SCALE },
    { MODEL_LAMP_POST, MODELS_PICTURE, MODEL_SCALE },
    { MODEL_TELEPHONE_KIOSK, MODELS_PICTURE, MODEL_SCALE },
    { MODEL_SKIP, MODELS_PICTURE, MODEL_SCALE },
    { MODEL_WORKS_VEHICLE, MODELS_PICTURE, MODEL_SCALE },
    { NO_MODEL, PYLON_PICTURE, 1600 },
    { NO_MODEL, OLD_POLE_PICTURE, 1000 },
    { NO_MODEL, POLE_PICTURE, 1000 }
};

struct Prop
{
    s32 x;                              /* whole units */
    s32 z;
    u16 sector;
    u8 kind;
    u8 turn;                            /* its heading, in 64ths of a turn */
};

/* A track and the same one the other way round share their places. */
static const struct Prop sMainStreetDrag[] =
{
    { 144883, -11096, 402, LAMP_ONE_ARM, 16 },
    { 144828, -7172, 403, WORKS_VEHICLE, 0 },
    { 144854, 30677, 412, LAMP_TWO_ARMS, 48 },
    { 144646, 3672, 429, WORKS_VEHICLE, 0 },
    { 144763, 5560, 429, LAMP_TWO_ARMS, 24 },
    { 144775, 1951, 429, KIOSK, 16 },
};
static const struct Prop sWarehouseDrag[] =
{
    { 143460, 52930, 151, WORKS_VEHICLE, 32 },
    { 143510, 54137, 151, SKIP, 32 },
    { 143570, 56963, 151, SKIP, 32 },
    { 143620, 53937, 151, WORKS_VEHICLE, 32 },
    { 140574, 27584, 157, OLD_POLE, 16 },
    { 140575, 26032, 157, POLE, 16 },
};
static const struct Prop sFairgroundDrag[] =
{
    { 142200, 37800, 289, LAMP_POST, 48 },
    { 142200, 38020, 289, KIOSK, 48 },
    { 142200, 38260, 289, OLD_POLE, 48 },
};
static const struct Prop sFreewayDrag[] =
{
    { 140572, 16276, 195, KIOSK, 16 },
    { 140572, 27009, 195, KIOSK, 16 },
    { 143460, 16106, 196, WORKS_VEHICLE, 32 },
    { 143460, 27009, 196, WORKS_VEHICLE, 32 },
};
static const struct Prop sOldCity[] =
{
    { -15605, -21802, 15, SKIP, 16 },
    { -9380, -21882, 15, KIOSK, 32 },
    { -3001, -46662, 38, KIOSK, 0 },
    { 2819, -46662, 38, LAMP_TWO_ARMS, 32 },
    { -11999, -46429, 43, WORKS_VEHICLE, 56 },
};
static const struct Prop sFinancial[] =
{
    { 72534, -42541, 101, LAMP_ONE_ARM, 24 },
    { 61429, -34670, 282, LAMP_TWO_ARMS, 8 },
    { 62460, -35503, 282, WORKS_VEHICLE, 24 },
    { 64532, -37773, 282, LAMP_ONE_ARM, 40 },
    { 65720, -38941, 282, KIOSK, 16 },
    { 65720, -38045, 282, KIOSK, 16 },
};
static const struct Prop sCityHall[] =
{
    { 30815, 42236, 333, KIOSK, 0 },
    { 32200, 42291, 333, LAMP_ONE_ARM, 0 },
    { 33553, 42266, 333, LAMP_TWO_ARMS, 32 },
    { 34796, 42236, 333, WORKS_VEHICLE, 48 },
    { 17733, 8022, 389, LAMP_TWO_ARMS, 16 },
};
static const struct Prop sIndustrialTour[] =
{
    { 8474, -47122, 289, POLE, 16 },
    { 8474, -45907, 289, OLD_POLE, 16 },
    { 8474, -42058, 289, OLD_POLE, 16 },
    { -6328, -61640, 374, SKIP, 48 },
    { -5954, -61589, 374, WORKS_VEHICLE, 48 },
    { -5170, -61841, 374, KIOSK, 5 },
    { 8474, -52304, 380, SKIP, 0 },
};
static const struct Prop sDocks[] =
{
    { 95334, -22770, 37, POLE, 0 },
    { 74421, -5788, 60, WORKS_VEHICLE, 16 },
    { 76024, -5898, 60, POLE, 32 },
    { 79432, -5898, 60, OLD_POLE, 32 },
    { 80238, -5838, 60, POLE, 32 },
    { 81436, -5788, 60, OLD_POLE, 32 },
};
static const struct Prop sFairground[] =
{
    { 42798, -29706, 42, POLE, 16 },
    { 35935, -32102, 43, LAMP_TWO_ARMS, 32 },
    { 46699, -29747, 44, LAMP_TWO_ARMS, 0 },
    { 51640, -29747, 44, LAMP_ONE_ARM, 32 },
    { 46014, -32102, 45, POLE, 0 },
    { 34765, -68922, 58, OLD_POLE, 32 },
    { 27373, -56485, 72, LAMP_POST, 48 },
};
static const struct Prop sStadium[] =
{
    { 97468, 7344, 113, LAMP_TWO_ARMS, 32 },
    { 101549, 7347, 113, LAMP_TWO_ARMS, 32 },
    { 91200, 1900, 114, POLE, 56 },
    { 96261, 7052, 114, LAMP_POST, 56 },
    { 107905, 7243, 116, POLE, 0 },
    { 116840, 2636, 118, OLD_POLE, 8 },
    { 115346, -8313, 119, POLE, 24 },
};
static const struct Prop sArchway[] =
{
    { 59121, 48678, 206, LAMP_POST, 32 },
    { 61717, 36215, 208, POLE, 0 },
    { 73893, 26138, 235, POLE, 0 },
    { 81565, 26163, 236, LAMP_TWO_ARMS, 32 },
    { 82617, 26138, 236, LAMP_POST, 0 },
    { 83026, 51454, 238, OLD_POLE, 48 },
    { 79338, 59233, 243, OLD_POLE, 32 },
};
static const struct Prop sAirport[] =
{
    { 18840, 20329, 22, PYLON, 16 },
    { 19110, 16908, 22, POLE, 16 },
    { 50326, -1003, 35, WORKS_VEHICLE, 32 },
    { 50326, 203, 35, WORKS_VEHICLE, 32 },
    { 50221, 9306, 38, LAMP_TWO_ARMS, 16 },
    { 47786, 3164, 39, WORKS_VEHICLE, 0 },
    { 51703, 31058, 57, POLE, 32 },
    { 55312, 31058, 62, POLE, 32 },
};
static const struct Prop sFreeway[] =
{
    { 74074, 3878, 118, OLD_POLE, 20 },
    { 89856, 8636, 130, KIOSK, 0 },
    { 90367, 8636, 130, WORKS_VEHICLE, 48 },
    { 90878, 8691, 130, LAMP_ONE_ARM, 0 },
    { 97287, 2171, 130, WORKS_VEHICLE, 0 },
    { 97366, 1148, 130, POLE, 16 },
    { 99780, -24945, 150, OLD_POLE, 48 },
    { 89700, -43036, 163, POLE, 48 },
};
static const struct Prop sCitysEdge[] =
{
    { 72909, 14456, 517, WORKS_VEHICLE, 48 },
    { 76253, 14486, 518, KIOSK, 0 },
    { 77097, 14486, 518, LAMP_POST, 0 },
    { 77308, 14406, 518, OLD_POLE, 0 },
};
static const struct Prop sDocksDrift[] =
{
    { 68918, 55828, 218, WORKS_VEHICLE, 32 },
    { 77810, 51923, 221, LAMP_POST, 0 },
    { 78672, 51758, 221, SKIP, 48 },
    { 79189, 51898, 221, KIOSK, 0 },
    { 79659, 51818, 221, OLD_POLE, 0 },
};

struct TrackProps
{
    const struct Prop *props;
    s32 count;
};

#define PROPS(places)       { places, sizeof(places) / sizeof(places[0]) }

/* In the order of the tracks' groups, two for each: the way and the way back. */
static const struct TrackProps sTrackProps[] =
{
    PROPS(sMainStreetDrag),
    PROPS(sWarehouseDrag),
    PROPS(sFairgroundDrag),
    PROPS(sFreewayDrag),
    PROPS(sOldCity),
    PROPS(sFinancial),
    PROPS(sCityHall),
    PROPS(sIndustrialTour),
    PROPS(sDocks),
    PROPS(sFairground),
    PROPS(sStadium),
    PROPS(sArchway),
    PROPS(sAirport),
    PROPS(sFreeway),
    PROPS(sCitysEdge),
    PROPS(sDocksDrift),
};

#define PROP_TRACKS         ((s32)(sizeof(sTrackProps) / sizeof(sTrackProps[0])))

/* The props of the race's track, or NULL: the switch is off, the race is over the link, where
 * a console alone would have them, or the track is none of the menus'. */
static const struct TrackProps *GetProps(void)
{
    s32 track = (gTrackGroup - 1) >> 1;

    if (!EXTRA(EXTRA_PROPS) || gLinkMode != LINK_NONE || track < 0 || track >= PROP_TRACKS)
        return NULL;
    return &sTrackProps[track];
}

static struct Entity *AllocateEntities(struct World *world)
{
    return Memory_AllocateBlock((world->entityCount + world->spareEntities)
                                * sizeof(struct Entity));
}

/* In place of World_Load as a race opens: the entities' block, still empty, is taken again
 * with room for the props at its end. */
void Props_LoadWorld(struct World *world, const struct SceneDescription *data)
{
    const struct TrackProps *track = GetProps();
    u32 spare;

    World_Load(world, data);
    if (track == NULL)
        return;
    spare = world->spareEntities;
    Memory_Free(world->entities);
    world->spareEntities = spare + track->count;
    world->entities = AllocateEntities(world);
    if (world->entities == NULL)
    {
        world->spareEntities = spare;
        world->entities = AllocateEntities(world);
    }
}

/* A spare record made one of the makers' sceneries. The first time that it is seen, its
 * routine puts it on its sector's ground. The records of a new world are all zeros. */
static void Prop_SetUp(struct Entity *entity, const struct Prop *prop)
{
    const struct PropKind *kind = &sPropKinds[prop->kind];

    entity->status = STATUS_IN_USE | STATUS_SHOWN;
    entity->flags = FLAG_ALWAYS;
    entity->type = TYPE_SCENERY;
    entity->x = prop->x << 8;
    entity->z = prop->z << 8;
    entity->heading = prop->turn << 16;
    entity->mesh = kind->model;
    entity->picture = kind->picture;
    entity->scale = kind->scale;
    entity->sector = prop->sector;
    entity->ground = NO_GROUND_RECORD;
}

/* In place of World_SetUpEntities, which has just emptied the sectors' lists: the track's own
 * entities are put into them next, before the props. */
void Props_SetUpEntities(struct World *world, const struct Entity *placements)
{
    const struct TrackProps *track = GetProps();
    s32 first;
    s32 i;

    World_SetUpEntities(world, placements);
    if (track == NULL || world->spareEntities <= SPARE_ENTITIES)
        return;
    first = world->entityCount + SPARE_ENTITIES;
    for (i = 0; i < track->count; i++)
    {
        Prop_SetUp(&world->entities[first + i], &track->props[i]);
        World_LinkEntity(world, first + i);
    }
}
