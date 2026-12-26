/* NOT MATCHED. Render_NextFlatEdge (rom:0x14B8F8, 520 bytes): the next edge
 * of one side of a floor's or a ceiling's polygon, for its drawer
 * 0x0814BC60 (which calls it for both sides and draws the rows with
 * Render_DrawFloorRow, src/game/render_floor.c). The vertices are gone
 * through forwards or backwards (the two flags) until one lies lower than
 * the side; the edge's start, its steps a row in x, u, v and the depth's
 * inverse, and its first row, cut to the view's top, are written. 0 when
 * no edge is left or the polygon is under the view, else 1. Kept so that
 * the next try starts from it, not part of the build. Written on 2026-11-25
 * (two-hundred-and-thirty-third batch, docs/NFSU2_DECOMPILATION.md); ARM C,
 * to be compiled as src/game/render_reciprocal.c is.
 *
 * What matches: the size, the blocks, the calls, the products, every stack
 * slot (u, top, surface, y, edges and height spilled in that order) and the
 * cut. The cartridge loads the spilled top again for the cut
 * (`ldr r2, [sp, #4]`) and for `y = top` (`ldr ip, [sp, #4]`): reload's
 * inheritance stops at a label, so its compiler saw one at the cut's start.
 * Written as the else arm of an if whose other arm holds a dead store, the
 * cut gets that label and the routine the cartridge's 520 bytes (the
 * two-hundred-and-forty-fifth batch; before it, 512 bytes and 40 lines).
 * jump.c hoists a constant or a register copy out of such an arm, and the
 * label goes with it; a read of memory stays until flow.c deletes it, after
 * the last jump pass, and any read does (to->y, to->x, from->x, side->top).
 * What does not (46 lines, 14 with the registers masked): reload's
 * registers from the function's start, as before the label was found. The
 * cartridge spills surface through r0 and top through r3, this build
 * through r3 and ip; the registers the variables keep are the cartridge's,
 * the order in which reload takes its spill registers is not.
 * Tried without change: the direction test as nested ifs (the cartridge's
 * block order), conditionals or && and ||; the height as if, else or
 * conditional; the cut's test written six ways; the products in both
 * orders; every order of the declarations, of the cut's updates and of the
 * final stores (a hill climb).
 *
 * Read in the four-hundred-and-thirty-eighth batch with
 * scripts/reload_dump.py, which now reads agbcc_arm too: this build's
 * spill registers are r1, r2, r3 and ip (surface's store through r3,
 * top's through ip). The cartridge also reloads through r0 (0x0814B930,
 * 0x0814B990, 0x0814BA88, 0x0814BACC), so r0 is among its spill
 * registers. reload1.c's order_regs_for_reload offers an insn's reloads
 * the registers free there in REG_ALLOC_ORDER (r3, r2, r1, r0, ip, ...):
 * r0 is reached only at an insn needing a reload where r3, r2 and r1 are
 * live or hold a pseudo live across it. In this build no such insn needs
 * a reload; finding which one did in the cartridge's compiler is the next
 * step.
 *
 * Reworked in the four-hundred-and-thirty-ninth batch: 44 lines (16
 * with the registers masked), from 46. The greg dump's "Spilling for
 * insn" lines give where each spill register joins: ip at the head
 * (r0 to r3 all hold values there), r3 and r2 in the body, r1 at the
 * load of surface->pixels for the row (r3 holds the pitch there). The
 * cartridge loads y into r1 for the row before the surface's two
 * fields (ldr r1, [sp, #12] at 0x0814BABC), so the row comes before y's
 * store: with the row stored before side->y the tail is the
 * cartridge's but for the y store's place (sched2 leaves it after the
 * row where the cartridge has it before). r0 still never joins: no
 * insn needing a reload has r3, r2 and r1 all taken. The row written in
 * four forms, at each of the nine places or through a local (40
 * spellings), and every single move of one of the nine stores from the
 * new order: 44 at best.
 *
 * To try it: a file of its own at 0x14B8F8, its cflags.csv row as
 * render_reciprocal.c's. */
#include "global.h"

extern const s32 sReciprocals[];            /* 2^24 / (n + 1) */

s32 Render_DivideLong24(s32 value, s32 divisor);

/* A vertex of a flat polygon on screen, 24 bytes. */
struct FlatPoint
{
    s32 x;                      /* +0x00 */
    s32 y;                      /* +0x04 */
    s32 unknown_08;
    s32 inverseDepth;           /* +0x0C */
    s32 u;                      /* +0x10 */
    s32 v;                      /* +0x14 */
};

struct FlatSurface
{
    u32 pixels;                 /* +0x00 */
    u8 unknown_04[0x0C - 0x04];
    u32 pitch;                  /* +0x0C */
};

/* One side of the polygon being drawn. */
struct FlatSide
{
    s32 x;                      /* +0x00: in 1/65536ths */
    s32 height;                 /* +0x04: the edge's rows */
    s32 index;                  /* +0x08: its lower vertex */
    s32 y;                      /* +0x0C */
    s32 dx;                     /* +0x10 */
    s32 du;                     /* +0x14 */
    s32 dv;                     /* +0x18 */
    s32 dInverseDepth;          /* +0x1C */
    s32 edges;                  /* +0x20: left to go through */
    u32 row;                    /* +0x24: the first row's address */
    const struct FlatPoint *points;     /* +0x28 */
    u32 count;                  /* +0x2C */
    s32 top;                    /* +0x30: the view's */
    s32 bottom;                 /* +0x34 */
    s32 u;                      /* +0x38 */
    s32 v;                      /* +0x3C */
    s32 inverseDepth;           /* +0x40 */
    const struct FlatSurface *surface;  /* +0x44 */
};

s32 Render_NextFlatEdge(struct FlatSide *side, s32 reversed, s32 left)
{
    s32 x;
    s32 index = side->index;
    const struct FlatPoint *points = side->points;
    const struct FlatPoint *to = &points[index];
    s32 height = 0;
    s32 edges = side->edges;
    const struct FlatPoint *from;
    s32 y;
    s32 inverseDepth;
    const struct FlatSurface *surface = side->surface;
    s32 top = side->top;
    s32 u;
    s32 inverse;
    s32 v;
    s32 cut;

    if (to->y >= side->bottom)
        return 0;
    do
    {
        if (reversed)
        {
            if (left)
            {
                index++;
                if (index >= side->count)
                    index -= side->count;
            }
            else
            {
                index--;
                if (index < 0)
                    index += side->count;
            }
        }
        else
        {
            if (left)
            {
                index--;
                if (index < 0)
                    index += side->count;
            }
            else
            {
                index++;
                if (index >= side->count)
                    index -= side->count;
            }
        }
        if (--edges < 0)
            return 0;
        from = to;
        to = &points[index];
        if (to->y < top)
            height = 0;
        else
            height = to->y - from->y;
    } while (height <= 0);
    x = from->x;
    inverse = sReciprocals[height] >> 8;
    side->dx = (to->x - x) * inverse;
    y = from->y;
    u = from->u;
    side->du = Render_DivideLong24(to->u - u, height);
    v = from->v;
    side->dv = Render_DivideLong24(to->v - v, height);
    inverseDepth = from->inverseDepth;
    side->dInverseDepth = Render_DivideLong24(to->inverseDepth - inverseDepth, height);
    x <<= 16;
    /* matching: the cut is the else arm, the other arm a dead store that
     * keeps a label at the cut's start until reload (see above). */
    if (from->y >= top)
        cut = to->y;
    else
    {
        cut = top - from->y;
        inverseDepth += side->dInverseDepth * cut;
        x += side->dx * cut;
        u += side->du * cut;
        y = top;
        height -= cut;
        v += side->dv * cut;
    }
    side->edges = edges;
    side->index = index;
    side->x = x;
    side->row = surface->pixels + surface->pitch * y;
    side->y = y;
    side->u = u;
    side->v = v;
    side->inverseDepth = inverseDepth;
    side->height = height;
    return 1;
}
