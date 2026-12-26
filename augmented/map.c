/* The streets round the player's car, in a corner of the race (augmented build only;
 * scripts/build_augmented.py).
 *
 * The cartridge keeps a map of its makers' (src/game/track_map.c), which nothing calls: it
 * draws the outline of every sector of the city over the whole screen, at a quarter of the
 * race's speed. This one is new. On the page that the frame draws on, under the display's
 * sprites, it lays
 *
 * - a black box with a red edge, as the display's own;
 * - the streets, filled: from the sectors under the race's path and its other ways round,
 *   those reached through sides that are no walls, as long as they show in the box;
 * - the race's path, the finish line, a dot for each opponent, and an arrow for the player.
 *
 * What is ahead of the car is up, so that a bend to the left on the map is one to take to
 * the left, and the car stands low in the box: more of the road ahead than behind.
 *
 * It only reads the race. A race works out its own speed from the time that its frames
 * take, so the routine is thrifty: a point is turned with four products, a street's edge is
 * followed with one, the divisions are the game's table of inverses, and the streets and
 * the path are drawn by code copied into the console's fast memory. */
#include "global.h"
#include "car_state.h"
#include "fixed_math.h"
#include "game_state.h"
#include "hud.h"
#include "link_exchange.h"
#include "race.h"
#include "race_data.h"
#include "track.h"
#include "world.h"
#include "extras.h"

/* The box, in pixels: its first column is a multiple of four. It stands in the corner that
 * every display but a drag's leaves free, and a drag's messages: there it goes to the sky,
 * beside the long gauge. */
#define BOX_LEFT        4
#define BOX_TOP         108
#define DRAG_LEFT       40
#define DRAG_TOP        8
#define BOX_WIDTH       48              /* with an edge of one pixel */
#define BOX_HEIGHT      48
#define LAST_X          (BOX_WIDTH - 2) /* the last column and line inside the edge */
#define LAST_Y          (BOX_HEIGHT - 2)
#define CAR_X           24              /* where the player's car is in it */
#define CAR_Y           36

/* Colours that are the same in the four cities' palettes. */
#define BOX_COLOR       154             /* black */
#define STREET_COLOR    61              /* grey */
#define PATH_COLOR      225             /* yellow */
#define WHITE           1
#define OPPONENT_COLOR  230             /* red */
#define PLAYER_COLOR    240             /* green */
#define EDGE_COLOR      230             /* red */
#define BOTH(color)     ((color) * 0x101)
#define FOUR(color)     ((color) * 0x1010101u)

#define PAGE_WIDTH      240             /* a line of the page, a byte a pixel */

/* A place's differences are cut by 4 bits before the product, which would not hold them;
 * the sine has 14, and is made larger by a third: a pixel is 384 of the plan's units, 4.8
 * metres, and the box shows 170 metres ahead. */
#define COARSE          4
#define TURNED_SHIFT    (14 + 9 - COARSE)

#define MOST_CORNERS    16              /* a sector's, in the four cities */
#define MOST_POINTS     48              /* of a race's path; the longest has 39 */
#define MOST_STREETS    48              /* looked at in a frame */
#define SEEN_WORDS      32              /* a bit for each of 1,024 sectors */
#define PLAN_CODE_WORDS 448             /* the copied routines' room, which they fill */

struct Spot
{
    s32 x, y;                           /* pixels, from the box's corner */
};

/* The first and the last pixel of the sector being filled, on a line of the box. */
struct Span
{
    s32 left, right;
};

/* A line of the box, four pixels at a time. */
struct Row
{
    u32 four[BOX_WIDTH / 4];
};

struct Map
{
    struct World *world;
    u8 *page;                           /* the box's corner on the page drawn on */
    s32 sine, cosine;                   /* the car's heading's */
    s32 startX, startY;                 /* what a point is moved by, once turned */
    s32 pointCount;                     /* the path's points that are kept */
    s32 streetCount;                    /* the sectors in the list */
    struct Spot points[MOST_POINTS + 1];  /* the first is not used */
    u16 streets[MOST_STREETS];
    u32 seen[SEEN_WORDS];
    struct Span spans[BOX_HEIGHT];
};

/* A point of the plan on the map: a city's places have 18 bits, so nothing overflows. */
static inline void Map_Place(const struct Map *map, s32 x, s32 z, struct Spot *spot)
{
    s32 sine = map->sine;
    s32 cosine = map->cosine;

    x >>= COARSE;
    z >>= COARSE;
    spot->x = (map->startX + x * cosine - z * sine) >> TURNED_SHIFT;
    spot->y = (map->startY - x * sine - z * cosine) >> TURNED_SHIFT;
}

/* Whether both ends of a line are past the same side of the box. */
static inline bool32 Map_IsOutside(const struct Spot *from, const struct Spot *to)
{
    return (from->x < 1 && to->x < 1) || (from->y < 1 && to->y < 1)
           || (from->x > LAST_X && to->x > LAST_X) || (from->y > LAST_Y && to->y > LAST_Y);
}

/* Whether a place is inside the box's edge. */
static inline bool32 Map_IsInside(s32 x, s32 y)
{
    return (u32)(x - 1) < LAST_X && (u32)(y - 1) < LAST_Y;
}

/* A sector put in the list, once. */
static inline void Map_AddStreet(struct Map *map, u32 node)
{
    u32 *word = &map->seen[node >> 5];
    u32 bit = 1 << (node & 31);

    if (node >= SEEN_WORDS * 32 || (*word & bit) || map->streetCount == MOST_STREETS)
        return;
    *word |= bit;
    map->streets[map->streetCount++] = node;
}

/* A pixel, by its line: video memory takes no single byte. */
static inline void Map_PutPixel(u8 *line, s32 x, u32 color)
{
    u16 *pair = (u16 *)(line + (x & ~1));

    if (x & 1)
        *pair = (*pair & 0xFF) | color << 8;
    else
        *pair = (*pair & 0xFF00) | color;
}

/* From here to Map_DrawPlan's end the routines are copied onto the stack at each frame and
 * run there (Map_RunPlan): they must stay together and call nothing that stands outside. */

/* A line of the path, cut at the box's edges. */
static void Map_DrawLine(const struct Map *map, const struct Spot *from, const struct Spot *to)
{
    s32 width = to->x - from->x;
    s32 height = to->y - from->y;
    bool32 steep;
    s32 length, at, end, across, slope;
    u8 *line = map->page;

    steep = (height < 0 ? -height : height) > (width < 0 ? -width : width);
    /* From the end that comes first along the longer way. */
    if (steep ? height < 0 : width < 0)
    {
        from = to;
        width = -width;
        height = -height;
    }
    length = steep ? height : width;
    if (length == 0 || length > RECIPROCAL_RANGE)
        return;
    slope = (steep ? width : height) * (sReciprocals[length - 1] >> 8);
    at = steep ? from->y : from->x;
    across = ((steep ? from->x : from->y) << 16) + 0x8000;
    end = at + length;
    if (at < 1)
    {
        across += (1 - at) * slope;
        at = 1;
    }
    if (steep)
    {
        if (end > LAST_Y)
            end = LAST_Y;
        for (line += at * PAGE_WIDTH; at <= end; at++, line += PAGE_WIDTH, across += slope)
            if ((u32)(across - (1 << 16)) < LAST_X << 16)
                Map_PutPixel(line, across >> 16, PATH_COLOR);
    }
    else
    {
        if (end > LAST_X)
            end = LAST_X;
        for (; at <= end; at++, across += slope)
            if ((u32)(across - (1 << 16)) < LAST_Y << 16)
                Map_PutPixel(line + (across >> 16) * PAGE_WIDTH, at, PATH_COLOR);
    }
}

/* A sector's side followed down the box's lines, from the end that is higher, into the
 * spans' left or right ends. */
static void Map_FollowSide(s32 *ends, const struct Spot *from, const struct Spot *to)
{
    s32 y = from->y;
    s32 count = to->y - y;
    s32 across, slope;

    if (to->y < 1 || y > LAST_Y || count > RECIPROCAL_RANGE)
        return;
    slope = (to->x - from->x) * (sReciprocals[count - 1] >> 8);
    across = (from->x << 16) + 0x8000;
    if (y < 1)
    {
        across += (1 - y) * slope;
        count -= 1 - y;
        y = 1;
    }
    if (count > LAST_Y - y)
        count = LAST_Y - y;
    ends += y * 2;
    do
    {
        *ends = across >> 16;
        ends += 2;
        across += slope;
    }
    while (--count >= 0);
}

/* `count` spans filled, from a line of the page on. */
static void Map_FillSpans(const struct Span *span, u8 *line, s32 count)
{
    do
    {
        s32 left = span->left;
        s32 right = span->right + 1;
        u16 *pair;

        if (left < 1)
            left = 1;
        if (right > LAST_X + 1)
            right = LAST_X + 1;
        right -= left;                  /* the pixels left to fill */
        if (right > 0)
        {
            pair = (u16 *)(line + left);
            if (left & 1)
            {
                pair = (u16 *)((u8 *)pair - 1);
                *pair = (*pair & 0xFF) | STREET_COLOR << 8;
                pair++;
                right--;
            }
            while ((right -= 2) >= 0)
                *pair++ = BOTH(STREET_COLOR);
            if (right & 1)
                *pair = (*pair & 0xFF00) | STREET_COLOR;
        }
        span++;
        line += PAGE_WIDTH;
    }
    while (--count >= 0);
}

/* The sectors across a sector's open sides added to the list, for the sides that the box
 * shows. */
static void Map_AddNeighbours(struct Map *map, const struct TrackPoint *point,
                              const struct Spot *corner, s32 count)
{
    for (; count > 0; count--, point++, corner++)
    {
        u32 flags;

        if (point->across == NO_NODE)
            continue;
        flags = point->flags;
        if (point->edge != NO_EDGE)
            flags = map->world->edges[point->edge].flags;
        if (!(flags & WALL) && !Map_IsOutside(corner, corner + 1))
            Map_AddStreet(map, point->across);
    }
}

/* A sector filled, and its neighbours listed. The corners go round clockwise as the map is
 * seen: a side that goes down is on the right. */
static void Map_DrawStreet(struct Map *map, u32 number)
{
    const struct TrackNode *node = &map->world->nodes[number];
    const struct TrackPoint *points = &map->world->points[node->first];
    const struct TrackPoint *point = points;
    struct Spot corners[MOST_CORNERS + 1];
    struct Spot *corner = corners;
    s32 top = BOX_HEIGHT, bottom = -1;
    s32 i;

    if (node->count > MOST_CORNERS)
        return;
    for (i = node->count; i > 0; i--, point++, corner++)
        Map_Place(map, point->x, point->z, corner);
    *corner = corners[0];
    Map_AddNeighbours(map, points, corners, node->count);
    corner = corners;
    for (i = node->count; i > 0; i--, corner++)
    {
        s32 y = corner[0].y;
        s32 nextY = corner[1].y;

        if (y < top)
            top = y;
        if (y > bottom)
            bottom = y;
        if (nextY > y)
            Map_FollowSide(&map->spans[0].right, corner, corner + 1);
        else if (nextY < y)
            Map_FollowSide(&map->spans[0].left, corner + 1, corner);
    }
    if (top == bottom)
        return;                         /* no side goes up or down */
    if (top < 1)
        top = 1;
    if (bottom > LAST_Y)
        bottom = LAST_Y;
    if (top <= bottom)
        Map_FillSpans(&map->spans[top], map->page + top * PAGE_WIDTH, bottom - top);
}

/* The path of the race placed, and the sectors at the ends of its lines that show listed,
 * then those of the other ways round, which are not drawn: their streets are. The points
 * stand after the last segment in the cartridge. */
static void Map_PlacePath(struct Map *map)
{
    const struct PathSegment *segment = map->world->segments;
    struct Spot *spot = map->points;
    struct Spot others[2];

    map->pointCount = 0;
    if (segment == NULL)
        return;
    map->pointCount = segment->points < MOST_POINTS ? segment->points : MOST_POINTS;
    for (; (const void *)segment < (const void *)map->world->path; segment++)
    {
        const struct PathPoint *point = &map->world->path[segment->firstPoint];
        s32 i;

        for (i = 0; i < segment->points && i < MOST_POINTS; i++, point++)
        {
            Map_Place(map, point->x, point->z, &spot[1]);
            if (i > 0 && !Map_IsOutside(&spot[0], &spot[1]))
            {
                Map_AddStreet(map, point[-1].node);
                Map_AddStreet(map, point->node);
            }
            if (spot == others)
                others[0] = others[1];
            else
                spot++;
        }
        spot = others;
    }
}

/* The streets, then the path over them. */
static void Map_DrawPlan(struct Map *map)
{
    s32 i;

    Map_PlacePath(map);
    for (i = 0; i < map->streetCount; i++)
        Map_DrawStreet(map, map->streets[i]);
    for (i = 2; i <= map->pointCount; i++)
        if (!Map_IsOutside(&map->points[i - 1], &map->points[i]))
            Map_DrawLine(map, &map->points[i - 1], &map->points[i]);
}

/* Map_DrawPlan run from the stack, in the console's fast memory, where an instruction takes
 * half the time that it takes in the cartridge. If they outgrow their room, they run from
 * the cartridge: the same map, for half as much again. */
static void Map_RunPlan(struct Map *map)
{
    u32 code[PLAN_CODE_WORDS];
    const u32 *from = (const u32 *)((u32)Map_DrawLine & ~1);
    u32 words = ((u32)Map_RunPlan - (u32)Map_DrawLine) / 4;
    void (*draw)(struct Map *) = Map_DrawPlan;
    u32 i;

    if (words <= PLAN_CODE_WORDS)
    {
        for (i = 0; i < words; i++)
            code[i] = from[i];
        draw = (void (*)(struct Map *))((u32)code + ((u32)Map_DrawPlan - (u32)from));
    }
    draw(map);
}

/* A pixel, if it is in the box. */
static void Map_Plot(const struct Map *map, s32 x, s32 y, u32 color)
{
    if (Map_IsInside(x, y))
        Map_PutPixel(map->page + y * PAGE_WIDTH, x, color);
}

/* Four pixels by four, chequered in white and black: the finish line. */
static void Map_DrawFinish(const struct Map *map)
{
    const struct Entity *entity = map->world->entities;
    struct Spot spot;
    s32 i;

    for (i = map->world->entityCount; i > 0 && entity->type != TYPE_FINISH_LINE; i--)
        entity++;
    if (i == 0)
        return;
    Map_Place(map, entity->x >> 8, entity->z >> 8, &spot);
    for (i = 0; i < 16; i++)
        Map_Plot(map, spot.x - 1 + (i & 3), spot.y - 1 + (i >> 2),
                 ((i >> 2) + i) & 1 ? BOX_COLOR : WHITE);
}

/* The opponents still in the race, two pixels by two. */
static void Map_DrawCars(const struct Map *map)
{
    s32 number;

    for (number = 0; number <= gOpponentCount; number++)
    {
        const struct Entity *car = &map->world->entities[number];
        struct Spot spot;

        if (number == gPlayerIndex || !(car->status & STATUS_IN_USE) || car->state == ENTITY_OUT)
            continue;
        Map_Place(map, car->x >> 8, car->z >> 8, &spot);
        Map_Plot(map, spot.x, spot.y, OPPONENT_COLOR);
        Map_Plot(map, spot.x + 1, spot.y, OPPONENT_COLOR);
        Map_Plot(map, spot.x, spot.y + 1, OPPONENT_COLOR);
        Map_Plot(map, spot.x + 1, spot.y + 1, OPPONENT_COLOR);
    }
}

/* The box, empty: black in a red edge. */
static void Map_FillBox(u8 *page)
{
    struct Row edge, inside;
    struct Row *row = (struct Row *)page;
    s32 i;

    for (i = 0; i < BOX_WIDTH / 4; i++)
    {
        edge.four[i] = FOUR(EDGE_COLOR);
        inside.four[i] = FOUR(BOX_COLOR);
    }
    inside.four[0] = (FOUR(BOX_COLOR) & ~0xFF) | EDGE_COLOR;
    inside.four[BOX_WIDTH / 4 - 1] = (FOUR(BOX_COLOR) & 0xFFFFFF) | (u32)EDGE_COLOR << 24;
    *row = edge;
    for (i = LAST_Y; i > 0; i--)
    {
        row = (struct Row *)((u8 *)row + PAGE_WIDTH);
        *row = inside;
    }
    *(struct Row *)((u8 *)row + PAGE_WIDTH) = edge;
}

/* The map, on the page being drawn. */
static void Map_Draw(struct World *world)
{
    const struct Entity *car = &world->entities[gPlayerIndex];
    s32 heading = ANGLE(car->heading);
    struct Map map;
    s32 i, x;

    map.world = world;
    map.page = world->screen->pixels;
    if (Race_IsDrag())
        map.page += DRAG_TOP * PAGE_WIDTH + DRAG_LEFT;
    else
        map.page += BOX_TOP * PAGE_WIDTH + BOX_LEFT;
    map.sine = Math_Sin(heading) * 4 / 3;
    map.cosine = Math_Cos(heading) * 4 / 3;
    x = car->x >> (8 + COARSE);
    i = car->z >> (8 + COARSE);
    map.startX = (CAR_X << TURNED_SHIFT) - x * map.cosine + i * map.sine;
    map.startY = (CAR_Y << TURNED_SHIFT) + x * map.sine + i * map.cosine;
    map.streetCount = 0;
    for (i = 0; i < SEEN_WORDS; i++)
        map.seen[i] = 0;
    Map_FillBox(map.page);
    Map_AddStreet(&map, car->sector);
    Map_RunPlan(&map);
    Map_DrawFinish(&map);
    Map_DrawCars(&map);
    for (i = 0; i < 4; i++)
        for (x = -(i >> 1); x <= i >> 1; x++)
            Map_Plot(&map, CAR_X + x, CAR_Y - 2 + i, PLAYER_COLOR);
}

/* In place of the race frame's Hud_SetUpMode: the map goes with the display, from the
 * countdown until the race is over. */
void Map_SetUpMode(struct Animator *sprites)
{
    if (EXTRA(EXTRA_MAP) != 0 && gLinkMode == LINK_NONE && gHudShown != 0 && gExitCode == 0
        && (gRacePhase == RACE_HELD || gRacePhase == RACE_COUNTDOWN || gRacePhase == RACE_RUNNING))
        Map_Draw(&gShownScreen);
    Hud_SetUpMode(sprites);
}
