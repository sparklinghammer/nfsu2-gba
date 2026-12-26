/* rom:0x1498F4..0x14A88C -- the ARM renderer's clipping of a sector: its
 * floor's polygon cut to the left and right of the screen box; one end of a
 * wall segment moved along it by a fraction, with everything that is
 * interpolated between them; then the sector's walls taken from view space
 * to the screen, cut with it at the near depth, and the floor's polygon
 * built from their ends.
 * ARM C, compiled as render_reciprocal.c is (src/cflags.csv). */
#include "global.h"
#include "render.h"

#define NONE                0xFFFF
#define POINT_REVERSED      0x0002  /* the point's: the wall's texture runs backwards */
#define POINT_TEXTURED      0x0080  /* the point's: the wall's two v's are clipped with the rest */
#define WALL_TWO_SIDED      0x2000  /* the point's: seen from both sides */
#define SEGMENT_START_CUT   0x0008
#define SEGMENT_END_CUT     0x0010
#define PROJECTED_HIDDEN    0x0020  /* wholly nearer than the near depth */

#define EDGE_KEEP           1       /* the floor's edge: its start is kept */
#define EDGE_START_CUT      2
#define EDGE_END_CUT        4       /* its end is kept too, cut */

/* rom:0x1498F4 -- the sector's floor polygon cut to the left and right of
 * the screen box being drawn. Render_ClipSectorWalls leaves the polygon's
 * projected points at world->flatPoints, firstFlatPoint of them; this walks
 * its edges, the last point to the first and then each point to the next,
 * and appends the kept part of each edge after them (Sutherland-Hodgman
 * against both bounds at once): the edge's start when it is inside, moved
 * onto the bound when it is outside and the end inside, and the end too when
 * the end is cut. A point moved onto a bound has its other five values (y,
 * the ceiling's y, u, v, the depth's inverse) moved by the same fraction of
 * the edge, a 64-bit product shifted down by 24, the fraction being
 * Render_Reciprocal(the edge's width) times the part cut off. The count of
 * points appended goes to flatPointCount; Render_DrawBox (render_box.c) then
 * draws the floor and the ceiling from them.
 * matching: the polygon's base pointer is a variable of its own, and the
 * previous point is set from it before the current one (it then holds r2
 * while the previous point's register is chosen); the depth's inverse is
 * the last value read from the previous point. */
void Render_BuildFlat(struct World *world, struct TrackNode *node)
{
    s32 count = world->firstFlatPoint;
    s32 n = 0;
    struct FlatPoint *point;
    struct FlatPoint *out;
    s32 left;
    s32 right;
    struct FlatPoint *prev;
    struct FlatPoint *points = world->flatPoints;

    prev = points + count - 1;
    point = points;
    out = points + count;
    left = world->boxLeft;
    right = world->boxRight;

    for (; count != 0; count--)
    {
        s32 x0, y0, cy0, u0, v0, w0;
        s32 x1, y1, cy1, u1, v1, w1;
        s32 flags;
        s32 f;

        x0 = prev->x;
        y0 = prev->y;
        cy0 = prev->ceilingY;
        u0 = prev->u;
        v0 = prev->v;
        w0 = prev->inverseDepth;
        x1 = point->x;
        y1 = point->y;
        cy1 = point->ceilingY;
        u1 = point->u;
        v1 = point->v;
        w1 = point->inverseDepth;
        flags = EDGE_KEEP;

        if (x0 < left)
        {
            if (x1 < left)
                flags = 0;
            else
            {
                f = Render_Reciprocal(x1 - x0) * (left - x0);
                y0 += (s64)(y1 - y0) * f >> 24;
                cy0 += (s64)(cy1 - cy0) * f >> 24;
                u0 += (s64)(u1 - u0) * f >> 24;
                v0 += (s64)(v1 - v0) * f >> 24;
                w0 += (s64)(w1 - w0) * f >> 24;
                x0 = left;
                flags |= EDGE_START_CUT;
            }
        }
        else if (x0 > right)
        {
            if (x1 > right)
                flags = 0;
            else
            {
                f = Render_Reciprocal(x0 - x1) * (x0 - right);
                y0 += (s64)(y1 - y0) * f >> 24;
                cy0 += (s64)(cy1 - cy0) * f >> 24;
                u0 += (s64)(u1 - u0) * f >> 24;
                v0 += (s64)(v1 - v0) * f >> 24;
                w0 += (s64)(w1 - w0) * f >> 24;
                x0 = right;
                flags |= EDGE_START_CUT;
            }
        }
        if (flags != 0)
        {
            if (x1 < left)
            {
                f = Render_Reciprocal(x0 - x1) * (left - x1);
                y1 += (s64)(y0 - y1) * f >> 24;
                cy1 += (s64)(cy0 - cy1) * f >> 24;
                u1 += (s64)(u0 - u1) * f >> 24;
                v1 += (s64)(v0 - v1) * f >> 24;
                w1 += (s64)(w0 - w1) * f >> 24;
                x1 = left;
                flags |= EDGE_END_CUT;
            }
            else if (x1 > right)
            {
                f = Render_Reciprocal(x1 - x0) * (x1 - right);
                y1 += (s64)(y0 - y1) * f >> 24;
                cy1 += (s64)(cy0 - cy1) * f >> 24;
                u1 += (s64)(u0 - u1) * f >> 24;
                v1 += (s64)(v0 - v1) * f >> 24;
                w1 += (s64)(w0 - w1) * f >> 24;
                x1 = right;
                flags |= EDGE_END_CUT;
            }
            out->x = x0;
            out->y = y0;
            out->ceilingY = cy0;
            out->inverseDepth = w0;
            out->u = u0;
            out->v = v0;
            n++;
            out++;
            if (flags & EDGE_END_CUT)
            {
                out->x = x1;
                out->y = y1;
                out->ceilingY = cy1;
                out->inverseDepth = w1;
                out->u = u1;
                out->v = v1;
                n++;
                out++;
            }
        }
        prev = point++;
    }
    world->flatPointCount = n;
}

/* rom:0x149FCC -- the start moved forward (atStart) or the end moved back
 * by scale / 2^24 of the segment: its x, its texture's u, its heights, and
 * its two v's when the point has them.
 * matching: the point's flags are tested each time, not masked in place. */
void Render_ClipSegment(struct ProjectedWall *segment, s32 atStart, u32 scale, u32 pointFlags)
{
    s32 dx = Render_MultiplyLong24(segment->nextX - segment->x, scale);
    s32 du = Render_MultiplyLong24(segment->nextU - segment->u, scale);
    s32 dLow = Render_MultiplyLong24(segment->nextLow - segment->low, scale);
    s32 dHigh = Render_MultiplyLong24(segment->nextHigh - segment->high, scale);
    s32 dvA, dvB;

    if (pointFlags & POINT_TEXTURED)
    {
        dvA = Render_MultiplyLong24(segment->nextVA - segment->vA, scale);
        dvB = Render_MultiplyLong24(segment->nextVB - segment->vB, scale);
    }
    if (atStart)
    {
        segment->x += dx;
        segment->u += du;
        segment->low += dLow;
        segment->high += dHigh;
        if (pointFlags & POINT_TEXTURED)
        {
            segment->vA += dvA;
            segment->vB += dvB;
        }
        segment->flags |= SEGMENT_START_CUT;
    }
    else
    {
        segment->nextX -= dx;
        segment->nextU -= du;
        segment->nextLow -= dLow;
        segment->nextHigh -= dHigh;
        if (pointFlags & POINT_TEXTURED)
        {
            segment->nextVA -= dvA;
            segment->nextVB -= dvB;
        }
        segment->flags |= SEGMENT_END_CUT;
    }
}

/* rom:0x14A15C -- a sector's walls taken from view space to the screen, and
 * its floor's polygon built on the way. Render_DrawBox (render_box.c) calls
 * it once Render_ViewSectorPoints has put the sector's points in view space,
 * one projected record a point. For each point and the next (the last
 * wrapping to the first) it copies the point's flags to the record, works
 * out the wall's texture places (u along the wall from the point's u and the
 * wall's length, reversed if the point says so; two v's with the
 * animation's scroll), and the floor's and the ceiling's heights at both
 * ends (the sector's base, raised by its special record and by an edge). A
 * wall wholly nearer than the screen's near depth is hidden; one partly
 * nearer is cut there with Render_ClipSegment, and its heights and the
 * floor's texture places with it. The ends are then projected: x, and for a
 * sector with a floor or a ceiling the floor's points (x, y, the ceiling's
 * y, u, v and the depth's inverse) appended at world->flatPoints, their
 * count in firstFlatPoint for Render_BuildFlat. A two-sided wall seen from
 * behind has its ends swapped, one off the box or empty is marked behind,
 * and the heights of the others are projected.
 * matching: the locals are declared in the frame's order, top down; the
 * wall's length is read into a variable at the loop's head; one edge
 * pointer serves both ends; the off-screen test is two tests. */
void Render_ClipSectorWalls(struct World *world, struct TrackPoint *point, s32 count,
                            struct TrackNode *node, struct ViewBox *box)
{
    s32 length;
    struct TrackPoint *first;
    struct TrackPoint *next;
    s32 hidden;
    s32 near;
    s32 centreX;
    s32 centreY;
    s32 focal;
    s32 left;
    s32 right;
    s32 flats;
    s32 floorBase;
    s32 ceilingBase;
    s32 n;
    s32 flatU0;
    s32 flatU1;
    s32 flatV0;
    s32 flatV1;
    s32 uShift;
    s32 vShift;
    const struct PictureEntry *wall;
    s32 floor1;
    s32 ceiling1;
    s32 scale0;
    s32 scale1;
    struct ProjectedWall *segment;
    struct FlatPoint *out;
    struct RaceScreen *screen;
    const struct PictureEntry *texture;
    struct TextureAnimation *animation;
    s32 floor0;
    s32 ceiling0;
    s32 u;
    s32 v;
    s32 depth0;
    s32 depth1;
    u32 flags;
    struct TrackEdge *edge;

    next = point + 1;
    flats = 0;
    first = point;
    screen = world->screen;
    out = world->flatPoints;
    near = screen->near;
    centreX = screen->centreX;
    centreY = screen->centreY;
    segment = world->projected;
    focal = screen->focal;
    left = world->boxLeft;
    right = world->boxRight;
    if (node->floor != 0 || node->ceiling != 0)
        flats = 1;
    n = 0;
    ceilingBase = floorBase = world->view->y;
    if (node->plane != NONE)
    {
        struct TrackPlane *plane = &world->planes[node->plane];

        floorBase += plane->floor;
        ceilingBase += plane->ceiling;
    }
    if (node->floor == 0)
        texture = &world->directory[node->ceiling];
    else
        texture = &world->directory[node->floor];
    uShift = texture->widthShift;
    vShift = texture->textureHeight;
    for (; count != 0; count--)
    {
        wall = &world->directory[point->texture];
        animation = &world->animations[wall->index];
        floor0 = point->floor + floorBase;
        floor1 = next->floor + floorBase;
        length = point->length;
        ceiling0 = point->ceiling + ceilingBase;
        ceiling1 = next->ceiling + ceilingBase;
        u = (animation->scrollX >> 1) + (point->wallU << 7);
        v = animation->scrollY >> 1;

        if (point->edge != NONE)
        {
            edge = &world->edges[point->edge];
            floor0 += edge->floor;
            ceiling0 += edge->ceiling;
        }
        if (next->edge != NONE)
        {
            edge = &world->edges[next->edge];
            floor1 += edge->floor;
            ceiling1 += edge->ceiling;
        }
        flatU0 = point->flatU;
        depth0 = segment->depth;
        depth1 = segment->nextDepth;
        segment->flags = point->flags;
        hidden = 0;
        flatV0 = point->flatV;
        flatU1 = next->flatU;
        flatV1 = next->flatV;
        if (point->flags & POINT_REVERSED)
        {
            segment->nextU = u;
            segment->u = u + (length << (wall->widthShift - 1));
        }
        else
        {
            segment->u = u;
            segment->nextU = u + (length << (wall->widthShift - 1));
        }
        segment->vA = point->vA + v;
        segment->vB = point->vB + v;
        segment->nextVA = point->nextVA + v;
        segment->nextVB = point->nextVB + v;
        if (depth0 < near)
        {
            if (depth1 < near)
                hidden = 1;
            else
            {
                u32 f = sReciprocals[depth1 - depth0] * (near - depth0);

                Render_ClipSegment(segment, 1, f, point->flags);
                floor0 += Render_MultiplyLong24(floor1 - floor0, f);
                ceiling0 += Render_MultiplyLong24(ceiling1 - ceiling0, f);
                flatU0 += Render_MultiplyLong24(flatU1 - flatU0, f);
                flatV0 += Render_MultiplyLong24(flatV1 - flatV0, f);
                segment->depth = near;
            }
        }
        else if (depth1 < near)
        {
            u32 f = sReciprocals[depth0 - depth1] * (near - depth1);

            Render_ClipSegment(segment, 0, f, point->flags);
            floor1 -= Render_MultiplyLong24(floor1 - floor0, f);
            ceiling1 -= Render_MultiplyLong24(ceiling1 - ceiling0, f);
            flatU1 -= Render_MultiplyLong24(flatU1 - flatU0, f);
            flatV1 -= Render_MultiplyLong24(flatV1 - flatV0, f);
            segment->nextDepth = near;
        }
        flags = segment->flags;
        if (hidden)
            flags |= PROJECTED_HIDDEN | PROJECTED_BEHIND;
        else
        {
            scale0 = sReciprocals[segment->depth] * focal;
            scale1 = sReciprocals[segment->nextDepth] * focal;

            segment->x = centreX + ((segment->x >> 1) * (scale0 >> 7) >> 16);
            segment->nextX = centreX + ((segment->nextX >> 1) * (scale1 >> 7) >> 16);
            if (flats)
            {
                if (flags & SEGMENT_START_CUT)
                {
                    out->x = segment->x;
                    out->y = centreY + ((floor0 >> 1) * (scale0 >> 7) >> 16);
                    out->ceilingY = centreY + ((ceiling0 >> 1) * (scale0 >> 7) >> 16);
                    out->u = Render_DivideLong8((flatU0 << uShift) >> 7, segment->depth);
                    out->v = Render_DivideLong8((flatV0 << vShift) >> 7, segment->depth);
                    out->inverseDepth = sReciprocals[segment->depth];
                    n++;
                    out++;
                }
                out->x = segment->nextX;
                out->y = centreY + ((floor1 >> 1) * (scale1 >> 7) >> 16);
                out->ceilingY = centreY + ((ceiling1 >> 1) * (scale1 >> 7) >> 16);
                out->u = Render_DivideLong8((flatU1 << uShift) >> 7, segment->nextDepth);
                out->v = Render_DivideLong8((flatV1 << vShift) >> 7, segment->nextDepth);
                out->inverseDepth = sReciprocals[segment->nextDepth];
                n++;
                out++;
            }
            if ((flags & WALL_TWO_SIDED) && segment->nextX < segment->x)
                flags |= PROJECTED_LATER;
            if (flags & PROJECTED_LATER)
            {
                s16 x = segment->x;

                segment->x = segment->nextX;
                segment->nextX = x;
            }
            /* matching: two tests; one || shares nextX's read. */
            if (segment->nextX <= segment->x)
                flags |= PROJECTED_BEHIND;
            else if (segment->nextX < left || segment->x >= right)
                flags |= PROJECTED_BEHIND;
            else
            {
                segment->low = centreY + ((segment->low >> 1) * (scale0 >> 7) >> 16);
                segment->nextLow = centreY + ((segment->nextLow >> 1) * (scale1 >> 7) >> 16);
                segment->high = centreY + ((segment->high >> 1) * (scale0 >> 7) >> 16);
                segment->nextHigh = centreY + ((segment->nextHigh >> 1) * (scale1 >> 7) >> 16);
            }
        }
        segment->flags = flags;
        if (count == 2)
            next = first;
        else
            next++;
        point++;
        segment++;
    }
    world->firstFlatPoint = n;
}
