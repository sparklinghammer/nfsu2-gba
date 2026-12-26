/* rom:0x14DD0C..0x14DDC8 -- an empty routine of the ARM renderer and its
 * merge of the screen boxes that share a group: the first box of each
 * group takes the lowest left and the highest right of all, and the
 * others are marked merged (bit 3). ARM C, compiled as
 * render_reciprocal.c is (src/cflags.csv). Readings by the code: a group
 * is the boxes that show one sector, seen through several openings; its
 * eight bytes are a count and up to seven boxes (asm/render_add_boxes.s). */
#include "global.h"
#include "render.h"

/* rom:0x14DD0C -- empty. */
void Render_UnusedEmpty5(void)
{
}

/* rom:0x14DD10 -- each box not yet merged spans its group's boxes.
 * matching: the count left kept apart from the count tested, as the
 * cartridge keeps them in two registers. */
void Render_MergeBoxes(struct World *world)
{
    u32 count = world->boxCount;
    struct ViewBox *boxes = world->boxes;
    struct ViewBox *box = boxes;

    while (count != 0)
    {
        u32 left = count - 1;

        if (!(box->flags & BOX_MERGED))
        {
            const u8 *group = world->groups + box->sector * 8;
            s32 n = *group++;

            if (n > 1)
            {
                struct ViewBox *first = &boxes[*group++];
                s32 low = first->left;
                s32 high = first->right;

                while (--n != 0)
                {
                    struct ViewBox *other = &boxes[*group++];

                    if (other->left < low)
                        low = other->left;
                    if (other->right >= high)
                        high = other->right;
                    other->flags |= BOX_MERGED;
                }
                first->left = low;
                first->right = high;
            }
        }
        box++;
        count = left;
    }
}
