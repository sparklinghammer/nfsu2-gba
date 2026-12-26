/* rom:0x14B150..0x14B500 -- the ARM renderer's drawer of a screen box: the
 * sector it shows, and through it the sectors behind, drawn back to front
 * (specs/NFSU2_MODEL_FORMAT.md: the portal walk of section 8s, the wall's
 * path of section 8at).
 * Render_DrawBoxes (render_frame.c) calls it for each box, pass 0 then pass 1.
 * ARM C, compiled as render_reciprocal.c is (src/cflags.csv). */
#include "global.h"
#include "render.h"
#include "track.h"

/* 0x08149728 (asm/render_view_sector_points.s): the sector's points into the
 * view; 0 when one is too far, 1 when one is near the eye, else 2. */
s32 Render_ViewSectorPoints(struct World *world, struct TrackNode *node, struct TrackPoint *points,
                            s32 count);
/* 0x0814A15C (render_clip.c): the sector's walls cut at the near depth
 * (with Render_ClipSegment) and projected, and the floor's points built from
 * their ends. */
/* 0x081498F4 (render_clip.c): the sector's floor polygon cut to the box's
 * left and right, appended to world->flatPoints. */
/* 0x0814AA98 (asm/render_draw_entities.s): the entities listed by
 * Render_AddEntities drawn, models and pictures. */
void Render_DrawEntities(struct World *world, struct ViewBox *box);

#define NONE                0xFFFF
#define SPECIAL_HIDDEN      0x40
#define BOX_ENTITIES        0x80    /* no point of the sector is too near the eye */
#define POINTS_TOO_FAR      0
#define POINTS_NONE_NEAR    2

/* rom:0x14B150 -- the box's sector drawn into the box's rectangle. In pass 0:
 * a chain node draws each node of its chain in the same box; any other
 * sector is projected, its walls clipped and drawn (those kept for later
 * excepted), its floor and ceiling drawn, then the sector across it, then
 * its entities, then the walls kept for later over all of them. In pass 1
 * only the entities are drawn. A sector with a hidden special record is not
 * drawn at all.
 * matching: whether the sector has flats and the walls kept for later are
 * two variables; the node's flags are read after the flats are tested; the
 * ceiling's texels are read before its heights are copied. */
void Render_DrawBox(struct World *world, struct ViewBox *box, s32 pass)
{
    struct TexturedDraw draw;
    struct TrackNode *node = &world->nodes[box->sector];
    struct TrackPoint *points = &world->points[node->first];
    s32 count = node->count;
    s32 flats = 0;
    u8 later;
    s32 flags;
    struct Window *window;

    if (node->floor != 0 || node->ceiling != 0)
        flats = 1;
    flags = node->flags;
    if (node->plane != NONE)
    {
        struct TrackPlane *plane = &world->planes[node->plane];

        if (plane->flags & SPECIAL_HIDDEN)
            return;
        flags = plane->flags;
    }
    draw.screen = world->screen;
    window = draw.screen->window;
    window->left = box->left;
    window->top = box->top;
    world->boxLeft = box->left;
    world->boxRight = box->right;
    window->right = box->right;
    world->boxTop = box->top;
    world->boxBottom = box->bottom;
    window->bottom = box->bottom;
    if (pass == 0)
    {
        if (flags & NODE_CHAIN)
        {
            s16 index = node->next;
            u32 sector = box->sector;

            while ((u16)index != NONE)
            {
                struct TrackNode *chained = &world->nodes[(u16)index];

                box->sector = index;
                Render_DrawBox(world, box, pass);
                index = chained->next;
            }
            box->sector = sector;
            return;
        }
        switch (Render_ViewSectorPoints(world, node, points, count))
        {
        case POINTS_TOO_FAR:
            return;
        case POINTS_NONE_NEAR:
            box->flags |= BOX_ENTITIES;
            break;
        }
        Render_ClipSectorWalls(world, points, count, node, box);
        later = Render_DrawSectorWalls(world, box, &draw, pass);
        if (flats)
        {
            Render_BuildFlat(world, node);
            if (node->floor != 0)
            {
                const struct PictureEntry *texture = &world->directory[node->floor];
                struct TextureAnimation *animation = &world->animations[texture->index];

                texture += animation->frame;
                draw.widthShift = texture->widthShift;
                draw.textureHeight = texture->textureHeight;
                draw.texture = world->store + texture->offset;
                draw.shape.node = node;
                Render_DrawFlat(&draw, world, animation, pass, box->flags & 1, pass);
            }
            if (node->ceiling != 0)
            {
                s32 n = world->flatPointCount;
                const struct PictureEntry *texture = &world->directory[node->ceiling];
                struct TextureAnimation *animation = &world->animations[texture->index];
                struct FlatPoint *point = &world->flatPoints[world->firstFlatPoint];
                const u8 *texels = world->store;

                texture += animation->frame;
                for (; n != 0; n--)
                {
                    point->y = point->ceilingY;
                    point++;
                }
                draw.widthShift = texture->widthShift;
                draw.textureHeight = texture->textureHeight;
                draw.texture = texels + texture->offset;
                draw.shape.node = node;
                Render_DrawFlat(&draw, world, animation, 0, box->flags & 1, 1);
            }
        }
        if (node->across != NONE)
        {
            s32 sector = box->sector;
            s32 boxFlags = box->flags;

            box->sector = node->across;
            box->flags = 0;
            Render_DrawBox(world, box, pass);
            box->sector = sector;
            box->flags = boxFlags;
        }
        if ((box->flags & BOX_ENTITIES) && world->routines != NULL)
        {
            Render_AddSectorEntities(world, box);
            Render_DrawEntities(world, box);
        }
        if (later)
            Render_DrawSectorWalls(world, box, &draw, later);
    }
    else if (pass == 1 && world->routines != NULL)
    {
        Render_AddSectorEntities(world, box);
        Render_DrawEntities(world, box);
    }
}
