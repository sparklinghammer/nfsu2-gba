/* NOT MATCHED. Render_AddBoxes (rom:0x14B500, 1,016 bytes): the screen
 * boxes added from a box: each edge of its sector that opens on another
 * sector is projected (its two ends turned into the view, cut at the near
 * plane, then divided into screen columns); when the columns overlap the
 * box, a new box is written for the sector across, with the box's rows
 * and one more level, and recorded in the group table (eight bytes a
 * sector: a count, then up to seven box numbers). The walk stops at the
 * first edge too far away. The answer is the new count of boxes; *next
 * moves past the boxes written. Render_ListBoxes (render_boxlist.c) calls it.
 * Kept so that the next try starts from it, not part of the build. Written
 * on 2026-11-26 (two-hundred-and-thirty-seventh batch,
 * docs/NFSU2_DECOMPILATION.md); ARM C, to be compiled as
 * src/game/render_reciprocal.c is.
 *
 * What matches: the head (the view's six terms read and spilled in the
 * cartridge's order, the node's fields, *next read after the ceiling test)
 * and the start of the loop's body (i + 1 kept on the stack before the
 * edge's test). What does not (192 lines, 1,000 bytes for 1,016):
 * - the cartridge enters the loop by a jump to its test at the bottom: the
 *   only loop of the renderer built that way. Every spelling tried (for
 *   with or without an increment, while, for (;;) with a break, a goto to
 *   the test) gets a duplicated test at the top instead;
 * - the cartridge compares the node's floor with zero and never uses the
 *   result, ahead of the ceiling test: two identical branches merged after
 *   the compare was emitted would leave that; written as two branches here
 *   they stay apart (1,032 bytes).
 * Tried without change: the far test and the column test as || and && or
 * as flag variables, the next point as if, else or conditional.
 *
 * Read in the two-hundred-and-fifty-eighth batch: jump.c's
 * duplicate_loop_exit_test copies a rolled loop test back to the top
 * unless the test holds a call, a label, a loop note or more than 30
 * insns; the cartridge's was not copied. A loop built with labels (goto
 * to the test) gives the entry jump but swaps the two distance tests'
 * forms (234 to 266 lines); -O1 and -fno-gcse give 1,016 bytes by other
 * shapes; point0 declared before points fixes their stack slots (189).
 *
 * Read in the three-hundred-and-twelfth batch: the loop entry is
 * jump.c's copy of the test cross-jumped after reload (a conditional
 * jump whose target follows an opposing jump back, with two insns
 * matching before both: the reload of points and the compare). The
 * cartridge clears the counter before the ceiling test, whose compare
 * then uses the counter's register (cmp r3, r1). Written so (`i = 0;`
 * before that test, `for (; i != points; i++)`), agbcc gives the same
 * entry jump and cmp r0, r4, but the registers shift: 209 lines and
 * 996 bytes against 192 and 1,000 as below; `add = *next` moved before
 * the test too, 228.
 *
 * To try it: a file of its own at 0x14B500, its cflags.csv row as
 * render_reciprocal.c's. */
#include "global.h"

extern const s32 sReciprocals[];

s32 Render_DivideLong24(s32 value, s32 divisor);

struct RenderVertex
{
    s32 x;                      /* +0x00 */
    s32 z;                      /* +0x04 */
    u8 unknown_08[0x2E - 0x08];
    u16 flags;                  /* +0x2E */
    u16 across;                 /* +0x30 */
    u8 unknown_32[0x44 - 0x32];
};

struct RenderNode
{
    u16 first;                  /* +0x00 */
    u16 count;                  /* +0x02 */
    u16 ceiling;                /* +0x04 */
    u16 across;                 /* +0x06 */
    u16 floor;                  /* +0x08 */
    u8 unknown_0A[0x30 - 0x0A];
};

struct RenderView { s32 m[9]; s32 t[3]; };

struct RenderScreen
{
    u8 unknown_00[0x08];
    s16 centre;                 /* +0x08 */
    u8 unknown_0A[0x10 - 0x0A];
    s32 near;                   /* +0x10 */
    u8 unknown_14[0x1C - 0x14];
    s32 focal;                  /* +0x1C */
};

struct RenderBox
{
    u16 group;                  /* +0x00 */
    s16 low;                    /* +0x02 */
    s16 high;                   /* +0x04 */
    u16 top;                    /* +0x06 */
    u16 bottom;                 /* +0x08 */
    u16 flags;                  /* +0x0A */
    u16 kind;                   /* +0x0C */
    u8 unknown_0E[0x10 - 0x0E];
};

struct RenderBoxWorld
{
    u8 unknown_00[0x10];
    struct RenderVertex *points;        /* +0x10 */
    struct RenderNode *nodes;           /* +0x14 */
    u8 unknown_18[0x50 - 0x18];
    struct RenderScreen *screen;        /* +0x50 */
    const struct RenderView *view;      /* +0x54 */
    u16 screenLeft;                     /* +0x58 */
    u16 screenRight;                    /* +0x5A */
    u16 screenTop;                      /* +0x5C */
    u16 screenBottom;                   /* +0x5E */
    struct RenderBox *boxes;            /* +0x60 */
    u8 *groups;                         /* +0x64 */
    u8 unknown_68[0xE2 - 0x68];
    u16 left;                           /* +0xE2 */
    u16 right;                          /* +0xE4 */
    u16 top;                            /* +0xE6 */
    u16 bottom;                         /* +0xE8 */
    u8 unknown_EA[0xF6 - 0xEA];
    u16 noCeiling;                      /* +0xF6 */
};

#define NONE 0xFFFF

u32 Render_AddBoxes(struct RenderBoxWorld *world, u32 group, struct RenderBox **next, struct RenderBox *box, u32 count, s32 first)
{
    s32 focal = world->screen->focal;
    const struct RenderView *view = world->view;
    s32 m0 = view->m[0];
    s32 m6 = view->m[6];
    s32 tx = view->t[0];
    s32 m2 = view->m[2];
    s32 m8 = view->m[8];
    s32 tz = view->t[2];
    struct RenderNode *node = &world->nodes[group];
    s32 points = node->count;
    struct RenderVertex *point0 = &world->points[node->first];
    struct RenderBox *add;
    u32 i;

    if (node->ceiling == 0)
        world->noCeiling = 1;
    add = *next;
    world->left = box->low;
    world->right = box->high;
    world->top = box->top;
    world->bottom = box->bottom;
    for (i = 0; i != points; i++)
    {
        struct RenderVertex *point = &point0[i];
        u32 across = point->across;
        const struct RenderVertex *other;
        s32 x, z, px0, depth0, px1, depth1, centre, near, clip, x0, x1;

        if (across == NONE)
            continue;
        z = point->z + tz;
        x = point->x + tx;
        depth0 = x * m2 + z * m8;
        px0 = x * m0 + z * m6;
        if (i + 1 < points)
            other = point + 1;
        else
            other = point0;
        z = other->z + tz;
        x = other->x + tx;
        px1 = x * m0 + z * m6;
        depth1 = m2 * x + z * m8;
        px1 >>= 14;
        px0 >>= 14;
        depth0 >>= 14;
        centre = world->screen->centre;
        near = world->screen->near;
        depth1 >>= 14;
        if (depth1 > 0x6000 || depth0 > 0x6000)
            break;
        if (depth1 < near && depth0 < near)
            continue;
        clip = 0;
        if (depth0 < near)
        {
            clip |= 8;
            px0 += Render_DivideLong24((near - depth0) * (px1 - px0), depth1 - depth0);
            depth0 = near;
        }
        else if (depth1 < near)
        {
            clip |= 16;
            px1 -= Render_DivideLong24((near - depth1) * (px1 - px0), depth0 - depth1);
            depth1 = near;
        }
        x0 = centre + (((sReciprocals[depth0] * focal) >> 7) * (px0 >> 1) >> 16);
        x1 = centre + (((sReciprocals[depth1] * focal) >> 7) * (px1 >> 1) >> 16);
        if (first && x0 > x1)
        {
            s32 swap = x0;

            x0 = x1;
            x1 = swap;
        }
        if (x0 >= x1)
            continue;
        if (!(x1 >= world->left && x0 < world->right))
            continue;
        add->flags = box->flags & 0x80;
        if (point->flags & 0x800)
            add->flags = 0x80;
        if (clip & 8)
            add->low = world->screenLeft;
        else if (x0 < box->low)
            add->low = box->low;
        else
            add->low = x0;
        if (clip & 16)
            add->high = world->screenRight;
        else if (x1 > box->high)
            add->high = box->high;
        else
            add->high = x1;
        add->group = across;
        add->top = world->screenTop;
        add->bottom = world->screenBottom;
        add->kind = box->kind + 1;
        {
            u8 *slots = &world->groups[across * 8];
            u8 n = ++slots[0];

            if (n <= 7)
                world->groups[across * 8 + n] = (add - world->boxes);
        }
        add++;
        count++;
    }
    *next = add;
    return count;
}
