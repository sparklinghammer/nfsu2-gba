/* rom:0x14D3EC..0x14D4D4 -- the ARM renderer's list of screen boxes built
 * for a frame. ARM C, compiled as render_reciprocal.c is (src/cflags.csv);
 * the structures are render_boxes.c's, with the halfword at +0x0C.
 * Readings by the code: a box's kind counts the openings it is seen
 * through, 0 for the camera's own; Render_AddBoxes (0x0814B500,
 * asm/render_add_boxes.s) gives one more to each box it adds.
 * Render_AddSectorBox is in render_sectors.c. */
#include "global.h"
#include "render.h"

#define GROUP_BYTES     0x12C0
#define KIND_PLAIN      4

u32 Render_AddBoxes(struct World *world, u32 group, struct ViewBox **next, struct ViewBox *box,
                    u32 count, s32 first);

/* The list starts with one box and nothing done. matching: this takes the
 * two variables' addresses before the loop's condition is read, which
 * keeps its && as two branches; agbcc_arm joins a && of two comparisons of
 * plain locals into one conditional comparison (fold-const.c's
 * simple_operand_p). */
static inline void BoxList_Start(u32 *count, s32 *done)
{
    *count = 1;
    *done = 0;
}

/* rom:0x14D3EC -- the list of the frame's boxes: the first one is there
 * already; Render_AddBoxes may lengthen the list from each box of a plain
 * kind (its answer is the new count), and Render_AddSectorBox fills boxes
 * until it reports it is done. At most twenty boxes are walked. The count
 * is stored in the world and the boxes of one group merged. */
void Render_ListBoxes(struct World *world)
{
    u32 count;
    s32 done;
    struct ViewBox *next;
    struct ViewBox *box;
    u32 i;
    u32 most = 20;

    BoxList_Start(&count, &done);
    next = world->boxes;
    box = next;
    Render_FillWords((u32 *)world->groups, GROUP_BYTES, 0);
    next++;
    for (i = 0; i < count && count <= most; box++, i++)
    {
        if (box->kind <= KIND_PLAIN)
            count = Render_AddBoxes(world, box->sector, &next, box, count, i == 0);
        if (!done)
            Render_AddSectorBox(world, &next, box, &done, &count);
    }
    world->boxCount = count;
    Render_MergeBoxes(world);
}
