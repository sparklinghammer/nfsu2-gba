/* rom:0x10310C..0x10355C -- a track's moving parts: sector floors,
 * platforms raised and lowered, animated textures.
 *
 * The world keeps the walls' points (68 bytes each) at points and its
 * sectors (48 bytes each: their first point and how many) at nodes; a
 * sector's floor normal is worked out from its points (race_cars.c).
 * 32-byte platform records at edges raise what stands on them; four
 * functions set some of them up or down and work the normals of the
 * sectors over them out again. Each picture of the track may be animated:
 * 8-byte states at animations step a frame, and scroll it, by the picture's
 * entry. The platforms A are the financial district's and the platforms B the
 * city hall's, a routine for each way of driving (sTrackGroupRoutines). */
#include "global.h"
#include "world.h"
#include "cars.h"
#include "track.h"
#include "race.h"

#define POINT_BYTES     0x44
#define UP              ((s16)0xFF00)
#define HIGHER          ((s16)0xFE00)
#define LOWER           ((s16)0xFF80)

/* rom:0x10310C -- a sector's floor normal: from its first, second and
 * last points, averaged with the triangle of its third, last and second
 * points when it has four. */
void Sector_ComputeFloorNormal(struct World *world, const struct TrackNode *sector, s16 *normal)
{
    s16 first[3];
    s16 second[3];
    u32 count = sector->count;
    const u8 *points = (const u8 *)world->points + sector->first * POINT_BYTES;
    const u8 *next = points + POINT_BYTES;
    const u8 *last = points + count * POINT_BYTES - POINT_BYTES;

    Walls_PlaneNormal(world, (const struct TrackPoint *)points, (const struct TrackPoint *)next,
                 (const struct TrackPoint *)last, first);
    if (count == 4)
    {
        Walls_PlaneNormal(world, (const struct TrackPoint *)(points + 2 * POINT_BYTES),
                     (const struct TrackPoint *)last, (const struct TrackPoint *)next, second);
        normal[0] = (first[0] + second[0]) >> 1;
        normal[1] = (first[1] + second[1]) >> 1;
        normal[2] = (first[2] + second[2]) >> 1;
    }
    else
    {
        normal[0] = first[0];
        normal[1] = first[1];
        normal[2] = first[2];
    }
}

/* rom:0x1031B0 -- platforms 0 to 5 set one way, and the floors of sectors
 * 112 and 114 worked out again. */
void PlatformsA_SetOneWay(struct World *world, bool32 apply)
{
    struct TrackEdge *platform;

    if (!apply)
        return;
    platform = &world->edges[4];
    platform->floor = 0;
    platform = &world->edges[5];
    platform->floor = 0;
    platform = &world->edges[1];
    platform->floor = UP;
    platform = &world->edges[0];
    platform->floor = UP;
    platform = &world->edges[3];
    platform->wallHeight = 0;
    platform->flags = (platform->flags & 0xAFFF) | 1;
    platform = &world->edges[2];
    platform->wallHeight = UP;
    /* matching: the floors read first, their normal's offset added at the call */
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[112], floors[0].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[114], floors[2].normal);
    }
}

/* rom:0x103220 -- the same platforms set the other way. */
void PlatformsA_SetOtherWay(struct World *world, bool32 apply)
{
    struct TrackEdge *platform;

    if (!apply)
        return;
    platform = &world->edges[1];
    platform->floor = 0;
    platform = &world->edges[0];
    platform->floor = 0;
    platform = &world->edges[4];
    platform->floor = UP;
    platform = &world->edges[5];
    platform->floor = UP;
    platform = &world->edges[2];
    platform->wallHeight = 0;
    platform->flags = (platform->flags & 0xAFFF) | 1;
    platform = &world->edges[3];
    platform->wallHeight = UP;
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[112], floors[0].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[114], floors[2].normal);
    }
}

/* rom:0x103290 -- platforms 6 to 19 set one way, and the floors of four
 * sectors worked out again. */
void PlatformsB_SetOneWay(struct World *world, bool32 apply)
{
    struct TrackEdge *platform;

    if (!apply)
        return;
    platform = &world->edges[6];
    platform->floor = HIGHER;
    platform = &world->edges[7];
    platform->floor = HIGHER;
    platform = &world->edges[11];
    platform->floor = HIGHER;
    platform = &world->edges[10];
    platform->floor = HIGHER;
    platform = &world->edges[9];
    platform->floor = LOWER;
    platform = &world->edges[8];
    platform->floor = LOWER;
    platform = &world->edges[12];
    platform->floor = LOWER;
    platform = &world->edges[13];
    platform->floor = LOWER;
    platform = &world->edges[18];
    platform->wallHeight = 0x100;
    platform = &world->edges[14];
    platform->wallHeight = 0x100;
    platform = &world->edges[15];
    platform->flags |= 1;
    platform->flags &= 0xEFFF;
    platform = &world->edges[19];
    platform->flags |= 1;
    platform->flags &= 0xEFFF;
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[304], floors[3].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[309], floors[5].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[305], floors[4].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[310], floors[6].normal);
    }
}

/* rom:0x103370 -- the same platforms set the other way. */
void PlatformsB_SetOtherWay(struct World *world, bool32 apply)
{
    struct TrackEdge *platform;

    if (!apply)
        return;
    platform = &world->edges[6];
    platform->floor = LOWER;
    platform = &world->edges[7];
    platform->floor = LOWER;
    platform = &world->edges[11];
    platform->floor = LOWER;
    platform = &world->edges[10];
    platform->floor = LOWER;
    platform = &world->edges[9];
    platform->floor = HIGHER;
    platform = &world->edges[8];
    platform->floor = HIGHER;
    platform = &world->edges[12];
    platform->floor = HIGHER;
    platform = &world->edges[13];
    platform->floor = HIGHER;
    platform = &world->edges[17];
    platform->wallHeight = 0x100;
    platform = &world->edges[16];
    platform->wallHeight = 0x100;
    platform = &world->edges[15];
    platform->flags |= WALL;
    platform->flags &= 0xFFFE;
    platform = &world->edges[19];
    platform->flags |= WALL;
    platform->flags &= 0xFFFE;
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[304], floors[3].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[309], floors[5].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[305], floors[4].normal);
    }
    {
        struct TrackPlane *floors = world->planes;
        Sector_ComputeFloorNormal(world, &world->nodes[310], floors[6].normal);
    }
}

/* rom:0x103454 -- the track's four animated pictures stepped: a frame
 * every 256ths, and a scroll in x and y wrapped to the picture. */
void TrackPictures_Step(struct World *world)
{
    u32 i;

    for (i = 0; i < 4; i++)
    {
        u16 picture = sAnimatedPictures[i];
        const struct PictureEntry *entry = &world->directory[picture];
        struct TextureAnimation *animation = &world->animations[picture];
        s32 speed = entry->speed;

        if (speed < 0)
            speed = (Random_Next() * -speed) >> 16;
        animation->time += speed;
        if (animation->time > 255)
        {
            animation->time -= 256;
            animation->frame += entry->frameStep;
            if (animation->frame >= entry->frames * entry->frameStep)
                animation->frame = 0;
        }
        if (entry->scrollX != 0)
        {
            animation->scrollX += entry->scrollX;
            animation->scrollX &= (entry->width << 8) - 1;
        }
        if (entry->scrollY != 0)
        {
            animation->scrollY += entry->scrollY;
            animation->scrollY &= (entry->height << 8) - 1;
        }
    }
}

/* rom:0x103504 -- does nothing. */
void Track_UnusedEmpty1(void)
{
}

/* rom:0x103508 -- does nothing. */
void Track_UnusedEmpty2(void)
{
}

/* rom:0x10350C -- the track group's own routine, if it has one. */
void TrackGroup_RunRoutine(struct World *world, s32 value)
{
    TrackRoutine routine = sTrackGroupRoutines[gTrackGroup];

    if (routine != NULL)
        routine(world, value);
}

/* rom:0x103538 -- animation 3's frame set from the context's trackAnimation3On. */
void TrackPictures_SetThirdFrame(struct World *world)
{
    struct TextureAnimation *animation = &world->animations[3];
    s32 on = gContext->trackAnimation3On;

    if (on)
        on = 1;
    animation->frame = on;
}
