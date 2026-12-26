/* rom:0x14AFA8..0x14B150 -- the ARM renderer's wall drawer
 * (specs/NFSU2_MODEL_FORMAT.md, sections 8v and 8as): the walls of a sector,
 * one per point, handed to the wall emitter Render_EmitWall (0x08149060,
 * asm/render_emit_wall.s) with their texture. Render_DrawBox (render_box.c, 0x0814B150)
 * calls it twice with the same arguments, the second time with the mask the
 * first call answered. ARM C, compiled as render_reciprocal.c is
 * (src/cflags.csv). */
#include "global.h"
#include "render.h"

void Render_EmitWall(struct TexturedDraw *draw, struct World *world, u32 flags,
                     const struct PictureEntry *texture);

#define NONE                0xFFFF
#define WALL_SOLID          0x0001  /* the edge's or the point's: no wall drawn */

/* rom:0x14AFA8 -- the sector's walls. With no mask, every wall that is not
 * behind is drawn, except those marked for later, whose bits (by the count
 * left) are the answer; with a mask, only the walls it names are drawn.
 * A wall is drawn when one of its heights reaches into the view's rows.
 * matching: the projected flags are read where they are tested; the
 * animation's record is found before the test that it exists. */
u32 Render_DrawSectorWalls(struct World *world, const struct ViewBox *box,
                           struct TexturedDraw *draw, s32 mask)
{
    struct ProjectedWall *out = world->projected;
    struct TrackNode *node = &world->nodes[box->sector];
    s32 count = node->count;
    struct TrackPoint *point = &world->points[node->first];
    u32 later = 0;

    for (; count != 0; count--)
    {
        s32 visible = 0;
        s32 behind = (out->flags >> 2) & 1;
        s32 solid;

        if (point->edge == NONE)
            solid = point->flags & WALL_SOLID;
        else
            solid = world->edges[point->edge].flags & WALL_SOLID;
        if (!solid)
        {
            if (mask == 0)
            {
                if (!behind)
                {
                    if (out->flags & PROJECTED_LATER)
                        later |= 1 << count;
                    else
                        visible = 1;
                }
            }
            else if ((mask >> count) & 1)
                visible = 1;
        }
        if (visible
         && (out->low < world->boxBottom || out->nextLow < world->boxBottom
             || out->high >= world->boxTop || out->nextHigh >= world->boxTop))
        {
            const struct PictureEntry *texture = &world->directory[point->texture];
            struct TextureAnimation *animation = &world->animations[texture->index];

            if (texture->index != 0)
            {
                texture += animation->frame;
                draw->widthShift = texture->widthShift;
                draw->textureHeight = texture->textureHeight;
                draw->texture = world->store + texture->offset;
                draw->shape.wall = out;
                Render_EmitWall(draw, world, point->flags, texture);
            }
        }
        point++;
        out++;
    }
    return later;
}
