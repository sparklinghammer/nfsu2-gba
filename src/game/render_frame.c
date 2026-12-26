/* rom:0x14D4D4..0x14D67C -- three routines of the ARM renderer: the screen
 * boxes drawn in two passes, a rectangle of halfwords copied, and an empty
 * routine. ARM C, compiled as render_reciprocal.c is (src/cflags.csv).
 * The structures are render_boxes.c's. Of the two passes, Render_DrawBox
 * (render_box.c) draws the box's sector in pass 0, and its entities
 * alone in pass 1. */
#include "global.h"
#include "render.h"

#define BOX_ONE_PASS    0x80

/* rom:0x14D4D4 -- the boxes not merged into another drawn from the last
 * to the first by Render_DrawBox, pass 0; then again, pass 1, but for the
 * boxes with bit 7. The two tests of the second pass are nested: joined
 * by &&, they are folded into one test of 0x88. */
void Render_DrawBoxes(struct World *world)
{
    u32 count;
    struct ViewBox *box;

    Render_FillWords((u32 *)gEntitiesAdded, 32, 0);
    count = world->boxCount;
    if (count == 0)
        return;
    box = world->boxes + count;
    do
    {
        box--;
        if (!(box->flags & BOX_MERGED))
            Render_DrawBox(world, box, 0);
    } while (--count != 0);
    count = world->boxCount;
    box = world->boxes + count;
    while (count != 0)
    {
        box--;
        if (!(box->flags & BOX_ONE_PASS))
        {
            if (!(box->flags & BOX_MERGED))
                Render_DrawBox(world, box, 1);
        }
        count--;
    }
}

/* rom:0x14D578 -- height rows of width bytes copied from src to dest, the
 * strides in bytes; eight halfwords at a time when width is a multiple of
 * sixteen. matching: the two branches share their copies of the pointers
 * and their count, which gives them the same registers. */
void Render_CopyRect(u16 *dest, const u16 *src, s32 width, s32 height, s32 srcStride,
                     s32 destStride)
{
    const u16 *from;
    u16 *to;
    s32 n;

    destStride >>= 1;
    srcStride >>= 1;
    if (width & 15)
    {
        width >>= 1;
        while (height != 0)
        {
            from = src;
            to = dest;
            for (n = width; n != 0; n--)
                *to++ = *from++;
            height--;
            src += srcStride;
            dest += destStride;
        }
    }
    else
    {
        width >>= 4;
        while (height != 0)
        {
            from = src;
            to = dest;
            for (n = width; n != 0; n--)
            {
                *to++ = *from++;
                *to++ = *from++;
                *to++ = *from++;
                *to++ = *from++;
                *to++ = *from++;
                *to++ = *from++;
                *to++ = *from++;
                *to++ = *from++;
            }
            height--;
            src += srcStride;
            dest += destStride;
        }
    }
}

/* rom:0x14D678 -- empty. */
void Render_UnusedEmpty1(void)
{
}
