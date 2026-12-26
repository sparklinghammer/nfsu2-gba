/* rom:0x12FBC0..0x12FE80 -- the track drawn as lines into a bitmap.
 *
 * Map_DrawLine draws a line of one colour into an 8-bit bitmap whose pitch is
 * gDrawPages (0x03006670): the ends are clipped to the box 1..239 by 1..159
 * (a line wholly outside one side is not drawn; an end outside is moved along
 * the line to the side), then the line is stepped with Bresenham's error
 * term. Map_DrawNode draws a track node's points (the world's points, 68 bytes;
 * nodes at nodes, 48 bytes) as the closed outline of lines from each point to
 * the one before it, at 1/40 of the world's scale round (x, z) placed at the
 * screen's centre (120, 80), into the bitmap the world's screen points to. A
 * side is drawn when WALL of its edge's flags (the world's edges, 32 bytes) is
 * set, or of the point's own flags where it has no edge; with a negative
 * depth a point's child node is drawn too, in colour 0xF0, one level deeper.
 * Readings by the code. Nothing calls Map_DrawNode but itself: the game never
 * draws this map. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "track.h"

#define SCALE           40
#define CENTRE_X        120
#define CENTRE_Y        80
#define CHILD_COLOR     0xF0

/* rom:0x12FBC0 -- a line from (x0, y0) to (x1, y1) in color, clipped to
 * the box 1..239 by 1..159.
 * matching: the box's sides are locals; written as constants, the tests
 * against 1 are folded to tests against 0. A line of no length is let go
 * inside the test of its width's sign, as the cartridge tests it. */
void Map_DrawLine(u8 *bitmap, u8 color, s32 x0, s32 y0, s32 x1, s32 y1)
{
    s32 dx;
    s32 dy;
    s32 width;
    s32 height;
    s32 stepX;
    s32 stepY;
    s32 error;
    s32 count;
    s32 left = 1;
    s32 right = 239;
    s32 top = 1;
    s32 bottom = 159;

    if (x0 < left && x1 < left)
        return;
    if (x0 > right && x1 > right)
        return;
    if (y0 < top && y1 < top)
        return;
    if (y0 > bottom && y1 > bottom)
        return;
    if (x1 != x0)
    {
        if (x0 < left)
        {
            y0 += (left - x0) * (y1 - y0) / (x1 - x0);
            x0 = left;
        }
        else if (x0 > right)
        {
            y0 += (x0 - right) * (y1 - y0) / (x0 - x1);
            x0 = right;
        }
        if (x1 < left)
        {
            y1 += (left - x1) * (y0 - y1) / (x0 - x1);
            x1 = left;
        }
        else if (x1 > right)
        {
            y1 += (x1 - right) * (y0 - y1) / (x1 - x0);
            x1 = right;
        }
    }
    if (y1 != y0)
    {
        if (y0 < top)
        {
            x0 += (top - y0) * (x1 - x0) / (y1 - y0);
            y0 = top;
        }
        else if (y0 > bottom)
        {
            x0 += (y0 - bottom) * (x1 - x0) / (y0 - y1);
            y0 = bottom;
        }
        if (y1 < top)
        {
            x1 += (top - y1) * (x0 - x1) / (y0 - y1);
            y1 = top;
        }
        else if (y1 > bottom)
        {
            x1 += (y1 - bottom) * (x0 - x1) / (y1 - y0);
            y1 = bottom;
        }
    }
    dx = x1 - x0;
    dy = y1 - y0;
    width = dx;
    height = dy;
    if (width <= 0)
    {
        if (width == 0 && height == 0)
            return;
        width = -width;
    }
    if (height < 0)
        height = -height;
    stepX = 1;
    if (dx < 0)
        stepX -= 2;
    stepY = 1;
    if (dy < 0)
        stepY -= 2;
    stepY *= gDrawPages.width;
    bitmap += gDrawPages.width * y0 + x0;
    if (width > height)
    {
        error = count = width;
        while (count > 0)
        {
            *bitmap = color;
            bitmap += stepX;
            error -= height;
            if (error <= 0)
            {
                bitmap += stepY;
                error += width;
            }
            count--;
        }
    }
    else
    {
        count = error = height;
        while (count > 0)
        {
            *bitmap = color;
            bitmap += stepY;
            error -= width;
            if (error <= 0)
            {
                bitmap += stepX;
                error += height;
            }
            count--;
        }
    }
}

/* rom:0x12FD64 -- a node's outline drawn round (x, z), its children too
 * while depth is negative.
 * matching: the four distances are divided, then moved to the centre, in
 * statements of their own; written in the call, each is moved as soon as
 * it is divided. */
void Map_DrawNode(struct World *world, u32 index, s32 x, s32 z, s32 color, s32 depth)
{
    struct TrackNode *node = &world->nodes[index];
    struct TrackPoint *point = &world->points[node->first];
    s32 count = node->count;
    struct TrackPoint *before = point + count - 1;

    for (; count != 0; before = point, point++, count--)
    {
        u16 shown;

        if (depth < 0 && before->child != NO_NODE)
            Map_DrawNode(world, point->child, x, z, CHILD_COLOR, depth + 1);
        if (before->edge != NO_EDGE)
            shown = world->edges[before->edge].flags & WALL;
        else
            shown = before->flags & WALL;
        if (shown)
        {
            s32 x0 = point->x - x;
            s32 y0 = point->z - z;
            s32 x1 = before->x - x;
            s32 y1 = before->z - z;

            x0 /= SCALE;
            x1 /= SCALE;
            y0 /= SCALE;
            y1 /= SCALE;
            x0 += CENTRE_X;
            x1 += CENTRE_X;
            y0 += CENTRE_Y;
            y1 += CENTRE_Y;
            Map_DrawLine(world->screen->pixels, color, x0, y0, x1, y1);
        }
    }
}
