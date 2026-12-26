/* rom:0x14A88C..0x14AA98 -- the entities of a node's chain added to the
 * list to draw. ARM C, compiled as render_reciprocal.c is (src/cflags.csv).
 *
 * Render_AddSectorEntities (render_sectors.c) hands Render_AddEntities the
 * first entity of each node of a box's sector. Each entity of the chain
 * (next) is taken once a frame: a bit per entity at gEntitiesAdded
 * (0x03006B60), which render_frame.c clears before the boxes are drawn. An
 * entity with a model (picture) is handed to its handler (the world's table at
 * routines, by type) when its flags ask for one (bit 0 set, bit 1 clear); when
 * it is drawn (bit 2), its place is turned into the view (rows 1.14, then the
 * view's translation) and the square of its distance on the ground, over 256,
 * is kept at distance. An entity in front of the eye (depth above 0) goes into
 * the list to draw (nextDrawn links it, 0xFFFF ends it), sorted from the
 * farthest: at its head when it is at least as far as the farthest so far
 * (gDrawListFarthest, 0x03006B40, the head's index at gDrawListFirst
 * (0x03006B80); render_sectors.c sets the two to -1 and 0xFFFF), else before
 * the first entity no farther than it. The handlers called here are those of
 * the scenery, the pieces of the track and the four spawn points without
 * STATUS_RUN. scripts/drawn_sectors_model.py does the walk again.
 *
 * How it is written, as the cartridge has it (docs/NFSU2_DECOMPILATION.md,
 * the two-hundred-and-thirty-fourth to three-hundred-and-eighteenth
 * batches): after an entity becomes the list's first, the list's first is
 * tested again; in the walk, the entity tested is kept in a pointer set in
 * the test itself, so that the next index is read through it. */
#include "global.h"
#include "render.h"

#define NONE 0xFFFF

/* rom:0x14A88C -- the entities of a node's chain from index added to the
 * list to draw, each once a frame. */
void Render_AddEntities(struct World *world, s32 index)
{
    while (index != NONE)
    {
        struct Entity *entity = &world->entities[index];

        if (!((gEntitiesAdded[index >> 3] >> (index & 7)) & 1))
        {
            gEntitiesAdded[index >> 3] |= 1 << (index & 7);
            if (entity->picture != 0)
            {
                if (!(entity->status & STATUS_RUN) && (entity->status & STATUS_IN_USE))
                    world->routines[entity->type](world, entity);
                if (entity->status & STATUS_SHOWN)
                {
                    const struct Transform *view = world->view;
                    s32 z = view->z + (entity->z >> 8);
                    s32 x = view->x + (entity->x >> 8);
                    s32 px = (x * view->m[0] + z * view->m[6]) >> 14;
                    s32 depth = (x * view->m[2] + z * view->m[8]) >> 14;
                    s32 distance = (px * px + depth * depth) >> 8;

                    entity->distance = distance;
                    if (depth > 0)
                    {
                        if (distance >= gDrawListFarthest)
                        {
                            gDrawListFarthest = distance;
                            entity->nextDrawn = gDrawListFirst;
                            gDrawListFirst = entity->number;
                            /* matching: the cartridge tests the list's first again here and
                             * leaves when it is none (cmp r2, r8; beq). */
                            if (gDrawListFirst == NONE)
                                return;
                        }
                        else
                        {
                            s32 previous = gDrawListFirst;
                            s32 next = world->entities[previous].nextDrawn;
                            struct Entity *tested;

                            if (next == NONE)
                            {
                                entity->nextDrawn = next;
                                world->entities[previous].nextDrawn = entity->number;
                            }
                            else
                            {
                                /* matching: the entity tested is set in the test, which
                                 * jump.c copies before the loop with it; the next
                                 * index is then read through the pointer the test
                                 * left, as on the cartridge. Set in a statement of
                                 * its own, the loop is not turned. */
                                for (;;)
                                {
                                    if ((tested = &world->entities[next])->distance <= distance)
                                    {
                                        entity->nextDrawn = next;
                                        world->entities[previous].nextDrawn = entity->number;
                                        break;
                                    }
                                    previous = next;
                                    next = tested->nextDrawn;
                                    if (next == NONE)
                                        break;
                                }
                                if (next == NONE)
                                {
                                    entity->nextDrawn = NONE;
                                    world->entities[previous].nextDrawn = entity->number;
                                }
                            }
                        }
                    }
                }
            }
        }
        index = entity->next;
    }
}
