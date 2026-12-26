/* rom:0x14DB98..0x14DD0C -- two routines of the ARM renderer on a sector of
 * the world: its entities handed on, and a screen box added for the node
 * inside it. ARM C, compiled as render_reciprocal.c is (src/cflags.csv).
 * Readings by the code: the two globals are the list to draw, emptied here,
 * its first entity and the farthest's distance; Render_AddEntities
 * (0x0814A88C, render_entities.c) puts the entities in it.
 *
 * At -O2 agbcc_arm takes accesses of different types not to conflict
 * (strict aliasing), so the types of these structures are part of what
 * matches: the rectangle's sides are words stored into halfwords. */
#include "global.h"
#include "render.h"
#include "track.h"

#define NONE            0xFFFF

/* rom:0x14DB98 -- the entities of the box's sector: those of each node of
 * its chain, or its own.
 * matching: the node is taken before the two globals are set (the compiler
 * moves the stores up, their types differing), and the chain's node is a
 * variable of its own. */
void Render_AddSectorEntities(struct World *world, const struct ViewBox *box)
{
    struct TrackNode *node = &world->nodes[box->sector];

    gDrawListFirst = NONE;
    gDrawListFarthest = -1;
    if (node->flags & NODE_CHAIN)
    {
        struct TrackNode *link;
        u16 index;

        for (index = node->next; index != NONE; index = link->next)
        {
            u16 head = world->sectorHeads[index];

            link = &world->nodes[index];
            if (head != NONE)
                Render_AddEntities(world, head);
        }
    }
    else
    {
        u16 head = world->sectorHeads[box->sector];

        if (head != NONE)
            Render_AddEntities(world, head);
    }
}

/* rom:0x14DC64 -- a box for the node inside the box's sector, if there is
 * one: the screen rectangle's columns, the rest of the box it comes from.
 * The next box's pointer moves on, and the count and done go up by one. */
void Render_AddSectorBox(struct World *world, struct ViewBox **next, const struct ViewBox *box,
                         s32 *done, u32 *count)
{
    struct TrackNode *node = &world->nodes[box->sector];
    struct ViewBox *added = *next;

    if (node->inner != NONE)
    {
        added->left = world->screen->window->left;
        added->right = world->screen->window->right;
        (*next)++;
        added->bottom = box->bottom;
        added->top = box->top;
        added->kind = box->kind;
        added->parent = box->sector;
        (*count)++;
        added->sector = node->inner;
        (*done)++;
    }
}
