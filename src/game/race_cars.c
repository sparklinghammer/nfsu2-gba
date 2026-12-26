/* rom:0x102EC4..0x10310C -- the cars' steps and places, a picture drawn
 * turned through the IWRAM renderer, the opponents' pass, and the normal of
 * the plane through three points of the walls.
 *
 * The cars are the world's first entities (entities.c), one for each car
 * racing: gOpponentCount (0x03005954) holds their number less one and
 * gPlayerIndex (0x03000068) the player's. */
#include "global.h"
#include "render.h"
#include "cars.h"
#include "race.h"
#include "track.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "pictures.h"
#include "fixed_math.h"

extern const u8 Render_ModelEnd[];          /* one of its routines */

#define NO_PLATFORM         0xFFFF
#define TURNED_ROUTINE      IWRAM_ROUTINE(Render_ModelEnd)

/* rom:0x102EC4 -- each car's step along the path's lines
 * (Car_UpdateLapProgress), then each car's place in the race
 * (Race_KeepCarPlace, race_view.c): race_frame.c makes the same two
 * passes in line.
 *
 * matching: the count is read before the first counter is set and read
 * again after each step; written i < gOpponentCount + 1 like the second
 * loop, the counter is set before the count's load. */
void Race_UpdateCars(struct World *world)
{
    s32 count = gOpponentCount;
    s32 i;

    for (i = 0; i < count + 1; i++, count = gOpponentCount)
        Car_UpdateLapProgress(world, &world->entities[i]);
    for (i = 0; i < gOpponentCount + 1; i++)
        Race_KeepCarPlace(world, i);
}

/* rom:0x102F18 -- a picture record drawn turned by the IWRAM routine at
 * Render_ModelEnd (0x0814CED0), with the world's view fields and the model `index`. */
void Picture_DrawTurned(struct World *world, const struct PictureEntry *picture,
                        const struct Transform *transform, s32 index)
{
    struct ModelDraw params;
    const u8 *pixels = picture->offset + sAssetStore;
    struct RaceScreen *page = world->screen;
    u32 focal = page->focal;

    params.points = world->modelPoints;
    params.projected = world->modelProjected;
    params.indices = world->modelIndices;
    params.texIndices = world->modelTexIndices;
    params.texPoints = world->modelTexPoints;
    params.sizes = world->modelSizes;
    params.screen = page;
    params.texture = pixels;
    params.widthShift = picture->widthShift;
    params.textureHeight = picture->height;
    params.focal = focal;
    params.part = (s32)transform;       /* this routine's: the turn's matrix */
    params.model = &world->models[index];
    Render_CallIwram(TURNED_ROUTINE, &params);
}

/* rom:0x102F9C -- every opponent passed to Entity_TakeGround, then marked by
 * Car_DrawLamps with its heading and a size of 32 or 64. */
void Opponents_Run(struct World *world)
{
    struct Entity *entity = world->entities;
    s32 cars = gOpponentCount + 1;
    s32 i;

    for (i = 0; i < cars; i++)
    {
        if (i != gPlayerIndex)
        {
            s32 angle;
            s32 size;

            Entity_TakeGround(world, entity);
            angle = (entity->heading >> 8) & ANGLE_MASK;
            size = 32;
            if (entity->speed <= 127)
                size = 64;
            Car_DrawLamps(world, entity, angle, ANGLE_MASK - gGarageAngle, size);
        }
        entity++;
    }
}

/* rom:0x10300C -- the unit normal of the plane through three of the
 * walls' points, each raised by the platform it stands on, as three
 * halfwords with twelve bits of fraction. */
void Walls_PlaneNormal(struct World *world, const struct TrackPoint *a, const struct TrackPoint *b,
                  const struct TrackPoint *c, s16 *normal)
{
    s32 heightA = a->floor;
    s32 heightB = b->floor;
    s32 heightC = c->floor;
    s32 abX, abY, abZ;
    s32 acX, acY, acZ;
    s32 nx, ny, nz;
    s32 length;

    if (a->edge != NO_PLATFORM)
        heightA += world->edges[a->edge].floor;
    if (b->edge != NO_PLATFORM)
        heightB += world->edges[b->edge].floor;
    if (c->edge != NO_PLATFORM)
        heightC += world->edges[c->edge].floor;

    abX = b->x - a->x;
    abY = heightB - heightA;
    abZ = b->z - a->z;
    acX = c->x - a->x;
    acY = heightC - heightA;
    acZ = c->z - a->z;

    nx = (abY * acZ >> 9) - (abZ * acY >> 9);
    ny = (abZ * acX >> 9) - (abX * acZ >> 9);
    nz = (abX * acY >> 9) - (abY * acX >> 9);

    length = Math_SquareRoot(nx * nx + ny * ny + nz * nz);
    if (length == 0)
        length = 1;
    nx = (nx << 12) / length;
    ny = (ny << 12) / length;
    nz = (nz << 12) / length;
    normal[0] = nx;
    normal[1] = ny;
    normal[2] = nz;
}
