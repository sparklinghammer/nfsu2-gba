/* The world: one block of 256 bytes that the races, the garage and the title
 * each fill (race_open.c) and every routine of theirs is handed. It points
 * at the track's tables, at the entities, at the models and at the screen,
 * and keeps the place of the sector search and the box being drawn.
 *
 * The track is a plan of sectors ("nodes"): polygons of points, nearly all
 * convex, each point carrying the wall from it to the next. A wall is closed, or opens on
 * the sector across it. Plan coordinates are whole units; an entity's are
 * 256 times finer (entity.h). */
#ifndef GUARD_WORLD_H
#define GUARD_WORLD_H

#include "fixed_math.h"
#include "geometry.h"
#include "entity.h"
#include "animator.h"

/* A point of the plan and the wall from it, 68 bytes. */
struct TrackPoint
{
    s32 x;                      /* +0x00: whole units */
    s32 z;                      /* +0x04 */
    s16 wallHeight;             /* +0x08: its wall's top at this point, from the node's height */
    s16 wallBottom;             /* +0x0A: and its bottom */
    s16 nextHeight;             /* +0x0C: the same at the next point, most often equal */
    s16 nextBottom;             /* +0x0E */
    s32 vA;                     /* +0x10: the wall's first v at its start */
    s32 nextVA;                 /* +0x14: and at its end */
    s32 vB;                     /* +0x18: the second v */
    s32 nextVB;                 /* +0x1C */
    s32 flatU;                  /* +0x20: the floor's texture place */
    s32 flatV;                  /* +0x24 */
    u16 wallU;                  /* +0x28: the wall's first column of its page */
    u16 edge;                   /* +0x2A: an edge, 0xFFFF for none */
    u16 texture;                /* +0x2C: its wall's, in the texture directory; not 0 closes a
                                   side that is a wall */
    u16 flags;                  /* +0x2E */
    u16 across;                 /* +0x30: the node across the wall, 0xFFFF for none */
    u16 child;                  /* +0x32: the same but for 39 points: another node of a chain */
    s16 normal[2];              /* +0x34: the wall's normal, x and z, in 4096ths */
    s16 floor;                  /* +0x38: heights, from the node's own */
    s16 ceiling;                /* +0x3A */
    u16 unusedSteps[2];         /* +0x3C: 0x0808, a few with a 4; nothing reads them */
    u16 length;                 /* +0x40: the wall's, in 1/256ths of its page's width */
    u16 unusedUp;               /* +0x42: vB over 64 for most; nothing reads it */
};

/* A sector of the plan, 48 bytes. */
struct TrackNode
{
    u16 first;                  /* +0x00: its first point */
    u16 count;                  /* +0x02: how many */
    u16 ceiling;                /* +0x04: its ceiling's texture, 0 for none; no rain falls
                                   under one, and a race's sounds change there */
    u16 across;                 /* +0x06: the node seen through it, 0xFFFF for none */
    u16 floor;                  /* +0x08: its floor's texture; 0 for none, the ground then
                                   read from the node at +0x20 */
    u16 plane;                  /* +0x0A: a plane, 0xFFFF for none */
    u8 unknown_0C[0x0E - 0x0C];
    u16 sector;                 /* +0x0E: a sector of the world's list */
    u8 unknown_10[0x12 - 0x10];
    u8 flags;                   /* +0x12: bit 3, it holds a chain of others */
    u8 unknown_13;
    s16 normal[3];              /* +0x14: its ground's slope, x, y and z */
    s16 otherNormal[3];         /* +0x1A: the same for a flat ground; its x and z are elsewhere
                                   on a slope */
    u16 inner;                  /* +0x20: the node inside it, standing for it; 0xFFFF for
                                   none */
    u16 drawn;                  /* +0x22: the node drawn for it, 0xFFFF for itself */
    s16 next;                   /* +0x24: the next node of its chain, -1 at the end */
    s16 height;                 /* +0x26: the height its points' are counted from */
    s32 middleX;                /* +0x28: a place in it */
    s32 middleZ;                /* +0x2C */
};

/* What stands on or hangs over a wall, 32 bytes: a moving platform's too. */
struct TrackEdge
{
    u8 unknown_00[0x04];
    s16 ceiling;                /* +0x04: added to its point's */
    s16 floor;                  /* +0x06: the same */
    s16 wallHeight;             /* +0x08: the same */
    u8 unknown_0A[0x0E - 0x0A];
    u16 flags;                  /* +0x0E: as the point's own */
    u16 near;                   /* +0x10: from its own point */
    u16 nearBefore;             /* +0x12: from the point after it */
    u16 far;                    /* +0x14 */
    u16 farBefore;              /* +0x16 */
    u8 unknown_18[0x20 - 0x18];
};

/* A floor of its own for a node, 20 bytes. */
struct TrackPlane
{
    u8 unknown_00[0x04];
    s16 ceiling;                /* +0x04: added to the points' */
    s16 floor;                  /* +0x06: the same */
    u16 flags;                  /* +0x08: bit 6, the node is not drawn */
    u16 moreFlags;              /* +0x0A */
    s16 normal[3];              /* +0x0C: x, y and z */
    u8 unknown_12[0x14 - 0x12];
};

/* A stretch of the track's path, 8 bytes. */
struct PathSegment
{
    u16 points;                 /* +0x00: how many */
    u16 flags;                  /* +0x02 */
    s32 firstPoint;             /* +0x04 */
};

/* A point of the path, 24 bytes. */
struct PathPoint
{
    s32 x;                      /* +0x00: whole units */
    s32 z;                      /* +0x04 */
    u8 unknown_08[0x0A - 0x08];
    u16 direction;              /* +0x0A: an angle, a quarter turn off the cars' headings */
    u16 branchSegment;          /* +0x0C: a segment a car may turn into here */
    u16 branchStep;             /* +0x0E: its point there, 0xFFFF for no branch */
    s32 distance;               /* +0x10: from the start line */
    u16 node;                   /* +0x14: the track's node under it */
    u8 unknown_16[0x18 - 0x16];
};

/* An entry of the directories of pictures and textures, 36 bytes. */
struct PictureEntry
{
    u16 index;                  /* +0x00: its own number; a texture's animation, 0 for none */
    u16 flags;                  /* +0x02: bit 6 set when it is stored LZSS-packed */
    u8 unknown_04[0x08 - 0x04];
    u32 offset;                 /* +0x08: from the store's start */
    u16 width;                  /* +0x0C */
    u16 height;                 /* +0x0E */
    u16 frames;                 /* +0x10: its count of frames */
    s16 speed;                  /* +0x12: of an animated texture */
    s16 frameStep;              /* +0x14 */
    s16 scrollX;                /* +0x16 */
    s16 scrollY;                /* +0x18 */
    u16 parallaxX;              /* +0x1A: how a picture that follows the camera moves with it,
                                   in 1/256ths (Layers_Animate) */
    u16 parallaxY;              /* +0x1C */
    u8 widthShift;              /* +0x1E: a texture's width as a shift */
    u8 textureHeight;           /* +0x1F */
    u16 palette;                /* +0x20; an asset of the cars has its class here, 14 and 15
                                   the vinyls' ramps */
    u8 format;                  /* +0x22: how its texels are stored (engine_asset_draw.c) */
    u8 unknown_23;
};

/* An animated texture as it runs, 8 bytes. */
struct TextureAnimation
{
    u16 time;                   /* +0x00 */
    u16 frame;                  /* +0x02 */
    s16 scrollX;                /* +0x04 */
    s16 scrollY;                /* +0x06 */
};

/* Two bodies touching: what Car_TouchesEntity works out and Car_Collide
 * answers to. */
struct Contact
{
    struct Vec3 normal;         /* +0x00: from the other to the car */
    struct Vec3 point;          /* +0x0C: halfway between them */
};

/* A box of the screen through which a node is seen, 16 bytes. */
struct ViewBox
{
    u16 sector;                 /* +0x00 */
    s16 left;                   /* +0x02 */
    s16 right;                  /* +0x04 */
    s16 top;                    /* +0x06 */
    s16 bottom;                 /* +0x08 */
    u16 flags;                  /* +0x0A */
    u16 kind;                   /* +0x0C */
    u16 parent;                 /* +0x0E */
};

/* A model, 40 bytes: where its parts are in the world's tables. */
struct Model
{
    s32 firstPoint;             /* +0x00 */
    s32 firstIndex;             /* +0x04 */
    s32 firstTexPoint;          /* +0x08 */
    s32 unusedFirstPolygon;     /* +0x0C: these three repeat the polygons and the points */
    s32 unusedFirstPoint;       /* +0x10 */
    s32 unusedFirstSize;        /* +0x14 */
    s32 firstTexIndex;          /* +0x18 */
    s32 firstSize;              /* +0x1C */
    u16 flags;                  /* +0x20: MODEL_..., 7 for all */
    u16 polygonCount;           /* +0x22 */
    u16 pointCount;             /* +0x24 */
    u16 texPointCount;          /* +0x26 */
};

#define MODEL_TEXTURED      1
#define MODEL_UNUSED_FLAGS  6       /* nothing reads them */

/* The race's screen (gRaceView), 32 bytes. */
struct RaceScreen
{
    u8 *pixels;                 /* +0x00: the page drawn on */
    struct Window *window;      /* +0x04: the rectangle kept to */
    s16 centreX;                /* +0x08 */
    s16 centreY;                /* +0x0A */
    s32 width;                  /* +0x0C: bytes from a row to the next */
    s32 near;                   /* +0x10: the nearest depth drawn */
    void *shading;              /* +0x14: the world's shading table, copied (4,096 bytes) */
    u8 unknown_18[0x1C - 0x18];
    u32 focal;                  /* +0x1C */
};

/* An entity's turn, by its type. */
struct World;
typedef s32 (*EntityRoutine)(struct World *world, struct Entity *entity);

struct World
{
    const u8 *store;                    /* +0x00: the walls' and floors' texels */
    const u8 *bank;                     /* +0x04: the assets' bytes */
    const u8 *spriteTiles;              /* +0x08: the sprites' tiles */
    u16 *sectorHeads;                   /* +0x0C: the first entity of each sector */
    struct TrackPoint *points;          /* +0x10 */
    struct TrackNode *nodes;            /* +0x14 */
    struct TrackEdge *edges;            /* +0x18 */
    struct TrackPlane *planes;          /* +0x1C */
    const struct PictureEntry *directory;       /* +0x20: the textures' directory */
    const struct PictureEntry *assetDirectory;  /* +0x24 */
    const struct AnimatorFrame *spriteFrames;   /* +0x28: the sprites' directory */
    const void *shading;                /* +0x2C: 256 colours at 16 light levels; copied into
                                           the screen's */
    const u16 *palettes;                /* +0x30 */
    const u16 *otherPalettes;           /* +0x34: the second palettes */
    const void *placements;             /* +0x38: the track's placements */
    struct Entity *entities;            /* +0x3C: the four cars first (entity.h) */
    struct PathSegment *segments;       /* +0x40 */
    struct PathPoint *path;             /* +0x44 */
    struct TextureAnimation *animations;    /* +0x48 */
    u8 unknown_4C[0x50 - 0x4C];
    struct RaceScreen *screen;          /* +0x50: gRaceView */
    struct Transform *view;             /* +0x54: the view the entities are placed in */
    s16 left;                           /* +0x58: the window */
    s16 right;                          /* +0x5A */
    s16 top;                            /* +0x5C */
    s16 bottom;                         /* +0x5E */
    struct ViewBox *boxes;              /* +0x60 */
    u8 *groups;                         /* +0x64 */
    struct ProjectedWall *projected;    /* +0x68: a node's walls as seen (render.h) */
    struct FlatPoint *flatPoints;       /* +0x6C: its floor's polygon */
    u8 unknown_70[0x78 - 0x70];
    const EntityRoutine *routines;      /* +0x78: an entity's routine, by its type; none, no
                                           entity is drawn */
    const struct Model *models;         /* +0x7C */
    const s16 *modelPoints;             /* +0x80: three halfwords each, x, y and z */
    const u16 *modelIndices;            /* +0x84 */
    const u16 *modelTexIndices;         /* +0x88 */
    const struct TexPoint *modelTexPointsCopy;  /* +0x8C: the same as modelTexPoints in the five
                                           scenes */
    const struct TexPoint *modelTexPoints;  /* +0x90 */
    const u8 *modelSizesCopy;                 /* +0x94: the same as modelSizes */
    const u8 *garageFloor;              /* +0x98: the garage's ground, 512 columns of 128
                                           texels */
    const u8 *modelSizes;               /* +0x9C: a polygon's number of vertices */
    struct ScreenPoint *modelProjected; /* +0xA0: the models' points on screen
                                           (gModelProjected) */
    struct Animator sprites;            /* +0xA4: the race display's sprites */
    s32 searchX;                        /* +0xC0: where the sector search looks */
    s32 searchY;                        /* +0xC4 */
    s32 searchZ;                        /* +0xC8 */
    u8 unknown_CC[0xD8 - 0xCC];
    u16 animationCount;                 /* +0xD8 */
    u16 nodeCount;                      /* +0xDA */
    u16 pointCount;                     /* +0xDC */
    u16 planeCount;                     /* +0xDE */
    u16 edgeCount;                      /* +0xE0 */
    u16 boxLeft;                        /* +0xE2: the box being drawn */
    u16 boxRight;                       /* +0xE4 */
    u16 boxTop;                         /* +0xE6 */
    u16 boxBottom;                      /* +0xE8 */
    u16 lastSector;                     /* +0xEA: the sector the search begins at */
    u16 unusedAfterLastSector;          /* +0xEC: cleared with it; read by nothing */
    u16 boxCount;                       /* +0xEE */
    u16 unusedF0;                       /* +0xF0: cleared by View_SetUpOnFollowed */
    u16 firstFlatPoint;                 /* +0xF2: the polygon being drawn, its points */
    u16 flatPointCount;                 /* +0xF4: the points kept after them */
    u16 skyShown;                       /* +0xF6: no sky when 0 (race_view.c) */
    u16 entityCount;                    /* +0xF8 */
    u16 spareEntities;                  /* +0xFA: the pool's, after them */
    struct Transform *grounds;          /* +0xFC: the entities' on the ground, taken by
                                           their ground (entity.h) */
};

extern struct World gShownScreen;       /* the one world: the race's, the garage's, and the screen
                                           the front end shows */
extern struct RaceScreen gRaceView;     /* its screen */
extern struct Vec3 gViewHeading;        /* the view's turn; y, its heading, in 1/16384ths */

/* The page being drawn. */
#define SHOWN_PAGE          (gShownScreen.screen->pixels)

#endif /* GUARD_WORLD_H */
