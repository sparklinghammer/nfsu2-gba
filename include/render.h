/* What the renderer's routines hand each other: the points as seen and as
 * drawn, the polygon under way, the texture it takes and a row of its texels.
 * The renderer is ARM code copied into IWRAM (src/game/render_*.c); it is
 * handed the world (world.h). */
#ifndef GUARD_RENDER_H
#define GUARD_RENDER_H

#include "world.h"

#define NOT_DRAWN       0x80            /* Render_FlatTopPoint: nothing to draw */
#define OFF_SCREEN      4               /* Render_ClassifyPolygon: no point inside either way */

/* A wall's edge once projected. */
#define PROJECTED_LATER     0x0002      /* the ends swapped: drawn in render_walls.c's second
                                           pass */
#define PROJECTED_BEHIND    0x0004      /* not drawn: off the box, empty or hidden */

/* A point of the screen. */
struct ScreenPoint
{
    s16 x;                      /* +0x00 */
    s16 y;                      /* +0x02 */
};

/* A point of a texture. */
struct TexPoint
{
    u16 u;                      /* +0x00 */
    u16 v;                      /* +0x02 */
};

/* A model's polygon, or what the clipping leaves of it. */
struct Polygon
{
    const struct ScreenPoint *points;   /* +0x00 */
    const struct TexPoint *texPoints;   /* +0x04 */
    const u16 *indices;                 /* +0x08: its vertices among points */
    const u16 *texIndices;              /* +0x0C: and among texPoints */
    u8 unknown_10[0x14 - 0x10];
    u32 count;                          /* +0x14 */
    u8 unknown_18[0x1A - 0x18];
    u16 clip;                           /* +0x1A: the sides of the screen it crosses
                                           (render_bounds.c) */
};

/* A wall as the clipping leaves it, 52 bytes: in the view's space, then on
 * the screen. */
struct ProjectedWall
{
    s16 x;                      /* +0x00 */
    s16 nextX;                  /* +0x02 */
    s16 depth;                  /* +0x04 */
    s16 nextDepth;              /* +0x06 */
    s16 low;                    /* +0x08: heights */
    s16 nextLow;                /* +0x0A */
    s16 high;                   /* +0x0C */
    s16 nextHigh;               /* +0x0E */
    s32 u;                      /* +0x10: the texture's u at the start */
    s32 nextU;                  /* +0x14 */
    s32 vA;                     /* +0x18: its two v's at the start */
    s32 vB;                     /* +0x1C */
    s32 nextVA;                 /* +0x20 */
    s32 nextVB;                 /* +0x24 */
    u8 unknown_28[0x30 - 0x28];
    u16 flags;                  /* +0x30: the point's own (world.h) */
    u8 unknown_32[0x34 - 0x32];
};

/* A corner of a floor and of the ceiling over it, as seen. */
struct FlatPoint
{
    s32 x;                      /* +0x00 */
    s32 y;                      /* +0x04: the floor's */
    s32 ceilingY;               /* +0x08 */
    s32 inverseDepth;           /* +0x0C */
    s32 u;                      /* +0x10 */
    s32 v;                      /* +0x14 */
};

/* One side of a floor or ceiling being drawn: Render_NextFlatEdge writes its
 * edge here (render_floor.c). */
struct FlatSide
{
    s32 x;                      /* +0x00: in 1/65536ths of a texel pair */
    s32 height;                 /* +0x04: the edge's rows */
    s32 index;                  /* +0x08: its lower vertex */
    s32 y;                      /* +0x0C */
    s32 dx;                     /* +0x10 */
    s32 du;                     /* +0x14 */
    s32 dv;                     /* +0x18 */
    s32 dInverseDepth;          /* +0x1C */
    s32 edges;                  /* +0x20: left to go through */
    u8 *row;                    /* +0x24: the first row's address */
    const struct FlatPoint *points;     /* +0x28 */
    u32 count;                  /* +0x2C */
    s32 top;                    /* +0x30: the view's */
    s32 bottom;                 /* +0x34 */
    s32 u;                      /* +0x38 */
    s32 v;                      /* +0x3C */
    s32 inverseDepth;           /* +0x40 */
    const struct RaceScreen *screen;  /* +0x44 */
};

/* What a drawer is handed: the screen, the shape and its texture. */
struct TexturedDraw
{
    u8 unknown_00[0x08];
    const struct RaceScreen *screen;    /* +0x08 */
    union
    {
        const struct TrackNode *node;   /* a floor or a ceiling (render_box.c) */
        struct Polygon *polygon;        /* a model's polygon (render_model.c) */
        struct ProjectedWall *wall;     /* a wall (render_walls.c) */
    } shape;                            /* +0x0C */
    u8 unknown_10[0x24 - 0x10];
    u16 widthShift;                     /* +0x24: the texture is 1 << this wide */
    u16 textureHeight;                  /* +0x26; a floor's, as a shift */
    const u8 *texture;                  /* +0x28 */
    u8 unknown_2C[0x30 - 0x2C];
};

/* A row of texels to draw, as the span routines in assembly read it. */
struct Span
{
    s32 shift;                  /* +0x00: a texture row is 1 << shift texels */
    u32 uMask;                  /* +0x04 */
    u32 vMask;                  /* +0x08 */
    u8 unknown_0C[0x14 - 0x0C];
    const u8 *texture;          /* +0x14 */
    u8 *dest;                   /* +0x18 */
    s32 count;                  /* +0x1C */
    s32 u;                      /* +0x20: the column, in 1/512ths */
    s32 v;                      /* +0x24: the row, in 1/512ths */
    s32 du;                     /* +0x28 */
    s32 dv;                     /* +0x2C */
};

/* What a model is drawn from (Render_ModelBegin). */
struct ModelDraw
{
    u8 unknown_00[0x08];
    const struct RaceScreen *screen;    /* +0x08 */
    const struct Model *model;          /* +0x0C */
    const s16 *points;                  /* +0x10: three halfwords a point, x, y and z */
    const struct TexPoint *texPoints;   /* +0x14 */
    u8 unknown_18[0x20 - 0x18];
    const u16 *indices;                 /* +0x20 */
    const u16 *texIndices;              /* +0x24 */
    u8 unknown_28[0x2C - 0x28];
    const u8 *sizes;                    /* +0x2C: a polygon's number of vertices */
    const struct ScreenPoint *projected;    /* +0x30: the points on screen */
    const u8 *texture;                  /* +0x34 */
    u16 widthShift;                     /* +0x38 */
    u16 textureHeight;                  /* +0x3A */
    s32 part;                           /* +0x3C */
    u32 focal;                          /* +0x40: the screen's */
};

struct TextureAnimation;
struct TrackNode;
struct TrackPoint;
struct ViewBox;
struct Window;
struct World;

/* ---- the variables */

extern s32 gSpanU;                          /* a span's texture place, in 1/256ths */
extern s32 gSpanV;
extern s32 gSpanDu;                         /* its change a texel */
extern s32 gSpanDv;
extern s32 gTextureRowShift;                /* a texture row is 1 << this texels */
extern u8 gEntitiesAdded[];                 /* a bit per entity: added this frame */
extern s32 gDrawListFirst;                  /* the entities to draw: the first */
extern s32 gDrawListFarthest;               /* and the distance of the farthest */

/* ---- render_bounds.c */

/* The points' lowest and highest y. */
s32 Render_FlatTopPoint(const struct FlatSide *side, s32 *top);
/* A polygon's points against the rectangle rect (left, top, right, bottom). */
s32 Render_ClassifyPolygon(const struct Window *window, const struct Polygon *polygon);

/* ---- render_box.c */

/* The box's sector drawn into the box's rectangle. */
void Render_DrawBox(struct World *world, struct ViewBox *box, s32 pass);

/* ---- render_boxes.c */

#define BOX_MERGED      0x08        /* a ViewBox's flag: its group is drawn with another box */

/* Each box not yet merged spans its group's boxes. */
void Render_MergeBoxes(struct World *world);

/* ---- render_clip.c */

/* The sector's floor polygon cut to the left and right of the screen box being drawn. */
void Render_BuildFlat(struct World *world, struct TrackNode *node);
/* A sector's walls taken from view space to the screen. */
void Render_ClipSectorWalls(struct World *world, struct TrackPoint *point, s32 count,
                            struct TrackNode *node, struct ViewBox *box);

/* ---- render_edges.c */

/* The polygon drawn. */
void Render_DrawTexturedPolygon(const struct TexturedDraw *draw);

/* ---- render_entities.c */

/* The entities of a node's chain from index added to the list to draw, each once a frame. */
void Render_AddEntities(struct World *world, s32 index);

/* ---- render_fill.c */

/* `value` written over `bytes` bytes from `dest`. */
void Render_FillWords(u32 *dest, s32 bytes, u32 value);

/* ---- render_flat.c */

/* Count texels written every other byte. */
void Render_DrawFlatSpan(const struct Span *span);

/* ---- render_floor.c */

/* A sector's floor or ceiling. */
void Render_DrawFlat(const struct TexturedDraw *draw, const struct World *world,
                     const struct TextureAnimation *plane, s32 unused1, s32 unused2, s32 ceiling);

/* ---- render_inside.c */

/* (x, y) against the count edges of the polygon whose vertices start at vertex. */
s32 Render_PointInPolygon(void *unused, s32 x, s32 y, const struct TrackPoint *vertex, s32 count,
                          s32 inside);

/* ---- render_reciprocal.c */

/* 1/value from the table. */
s32 Render_Reciprocal(s32 value);
/* Value times an unsigned scale, scaled down by 2^24. */
s32 Render_MultiplyLong24(s32 value, u32 scale);
s32 Render_DivideLong8(s32 value, s32 divisor);

/* ---- render_sectors.c */

/* The entities of the box's sector. */
void Render_AddSectorEntities(struct World *world, const struct ViewBox *box);
/* A box for the node inside the box's sector, if there is one. */
void Render_AddSectorBox(struct World *world, struct ViewBox **next, const struct ViewBox *box,
                         s32 *done, u32 *count);

/* ---- render_span8.c */

/* Count texels of texture written to dest, a byte each. */
void Render_DrawSpan8(const u8 *texture, u8 *dest, s32 count);

/* ---- render_top.c */

/* Among the count points a polygon names by index, the one highest on screen. */
s32 Render_TopPoint(const u16 *indices, const struct ScreenPoint *points, s32 count, s32 *top);

/* ---- render_walls.c */

/* The sector's walls. */
u32 Render_DrawSectorWalls(struct World *world, const struct ViewBox *box,
                           struct TexturedDraw *draw, s32 mask);

#endif /* GUARD_RENDER_H */
