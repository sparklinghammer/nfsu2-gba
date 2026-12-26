/* NOT MATCHED. Render_ViewSectorPoints (rom:0x149728, 460 bytes): a
 * sector's points turned into the view (two of the rotation's rows and the
 * translation), with their four heights raised by the edge each point lies
 * on, written to the projected records; then each record is linked to the
 * next one, the last to the first. The answer is 0 when a point is too far
 * (depth 0x6000 or more), 1 when one is near (depth below 0x200), else 2.
 * Kept so that the next try starts from it, not part of the build. Written
 * on 2026-11-25 (two-hundred-and-thirty-second batch,
 * docs/NFSU2_DECOMPILATION.md); ARM C, to be compiled as
 * src/game/render_reciprocal.c is.
 *
 * What matches: the size, the head, the products, the stores, the tests and
 * the closing loop. What does not (6 lines): the cartridge loads the
 * translation's height into high's register (r6) and copies it to low's
 * (r7); this spelling loads it into low's and copies it to high's, and its
 * four edge reads come in another order (the cartridge reads x, z, low,
 * then high). Spellings that assign high first lose the paired load of the
 * point's x and z (ldm) and fall to 12 or 14 lines.
 * Tried without change: every order of the five assignments and of the four
 * additions (with low or high first), the heights copied from one another
 * (low = high, chained assignments), both orders of their declarations and
 * of the stores, the loops as for or while, the edge test both ways, the
 * products both ways, the answer as if or conditional (several thousand
 * spellings, enumerated and with a hill climb).
 *
 * Retried on 2026-11-26 (two-hundred-and-forty-fifth batch): with high set
 * first and the edge's four additions in the cartridge's order (x, z, low,
 * high), the shape is the cartridge's, the translation's height loaded into
 * high's register and copied to low's; only r4, r5 and r6 are permuted
 * (22 lines, none with the registers masked). cse.c makes high the copy's
 * canonical register (make_regs_eqv: high lives beyond the block and is
 * used later than ty), so low's copy and its sum in the edge block count
 * among high's uses, and global.c gives high 14 references over 33 insns,
 * a priority of 1.273 above the point's and the edge's 1.235: high takes
 * r4. Setting high between `edge = NULL` and the edge test lengthens its
 * life enough for the cartridge's registers (7 lines), but the edge pointer
 * is then cleared unconditionally where the cartridge has a moveq. Setting
 * high before the edge test, in any of 1,152 orders of the loop head and
 * the additions, is worse (31 lines or more); the two heights in a local
 * structure give 57.
 *
 * Read in the three-hundred-and-nineteenth batch with the .lreg dump:
 * high set first has 14 references over 33 insns (12,727), the point
 * and the edge 21 over 68 and 14 over 34 (12,352 each). The
 * cartridge's registers need high one reference fewer in the loop
 * (12 over 33); an insn added to its life is also in the point's and
 * puts the edge first. low = high, an else for low, high = high + ...
 * keep 14 (22 lines) or change the code (93).
 *
 * Read in the three-hundred-and-ninety-ninth batch: a dead test is not
 * invisible on ARM. One set in its body becomes a conditional move in
 * jump.c and flow deletes it (22 lines, 27 spellings); two stores stay
 * until allocation, and with the point tested after the edge is set the
 * point takes r4 as in the cartridge (14 lines), but the compare stays
 * after jump2 deletes the branch (cmp r4, #0; 464 bytes).
 *
 * Read in the four-hundred-and-thirty-fifth batch with the .lreg dump of
 * the high-first shape (22 lines): out has 30 references over 86 insns
 * (1.395) and is allocated first, taking lr as on the cartridge; then
 * high (14 over 33, 1.273) takes r4; the point and the edge tie (21 over
 * 68, 14 over 34: 1.235) and the point, numbered first, takes r5. The
 * cartridge's r4, r5 and r6 are the point's, the edge's and high's, so
 * its order is out, point, edge, high: high below 1.235. With the
 * linking loop written with gotos, its references lose the loop's
 * weight, out falls to 25 (1.163, last), high takes lr and the point
 * and the edge take r4 and r5 as on the cartridge: 20 lines, all one
 * swap of out and high (r6 and lr), the same code. The first loop with
 * gotos escapes loop.c (420 bytes, 89 lines). low's sum written from ty
 * (low = ty + edge->low, with high's as it was or from ty too, 132
 * spellings) changes nothing: cse puts it back on high's copy.
 *
 * Read in the five-hundred-and-twelfth batch with the high-first
 * shape's dumps (scratch rtlarm.py): the edge's 34 insns are its
 * scheduled life of 17, doubled by local-alloc.c's update_equiv_regs
 * because its first set in the insn stream is the constant NULL;
 * the address set after it removes the equivalence, not the
 * doubling. Written with the address first, the edge keeps 17 and
 * is allocated before out (82 lines). With high's 14 references the
 * cartridge's order (out, point, edge, high, then low before the
 * count) needs high to live 34 to 40 insns while the point keeps 68
 * and the edge 17: no insn of the loop can lengthen high alone, the
 * point being live on all of them, and high is dead outside the
 * loop. 300 orders of the prologue's declarations leave the first
 * loop as it was (21 lines there at best, the shape's own); high set
 * in both branches of the edge's choice gives the translation's
 * height a register of its own (sl, 472 to 480 bytes, 16 spellings).
 *
 * To try it: a file of its own at 0x149728, its cflags.csv row as
 * render_reciprocal.c's. */
#include "global.h"

/* A point of the track, 68 bytes (render_search.c's RenderVertex). */
struct RenderVertex
{
    s32 x;                      /* +0x00 */
    s32 z;                      /* +0x04 */
    u16 height08;               /* +0x08 */
    u16 height0A;               /* +0x0A */
    u16 height0C;               /* +0x0C */
    u16 height0E;               /* +0x0E */
    u8 unknown_10[0x2A - 0x10];
    u16 edge;                   /* +0x2A: an edge, 0xFFFF for none */
    u8 unknown_2C[0x44 - 0x2C];
};

/* An edge of the track, 32 bytes: an offset and two heights. */
struct RenderEdge
{
    s16 x;                      /* +0x00 */
    s16 z;                      /* +0x02 */
    u8 unknown_04[0x08 - 0x04];
    s16 low;                    /* +0x08 */
    s16 high;                   /* +0x0A */
    u8 unknown_0C[0x20 - 0x0C];
};

/* The view: a rotation by rows, 1.14, then a translation. */
struct RenderView
{
    s32 m[9];
    s32 translation[3];
};

/* A projected point, 52 bytes. */
struct RenderProjected
{
    s16 x;                      /* +0x00 */
    s16 nextX;                  /* +0x02: the next point's */
    s16 depth;                  /* +0x04 */
    s16 nextDepth;              /* +0x06 */
    s16 height08;               /* +0x08 */
    s16 height0A;               /* +0x0A */
    s16 height0C;               /* +0x0C */
    s16 height0E;               /* +0x0E */
    u8 unknown_10[0x34 - 0x10];
};

struct RenderWorld
{
    u8 unknown_00[0x18];
    struct RenderEdge *edges;           /* +0x18 */
    u8 unknown_1C[0x54 - 0x1C];
    const struct RenderView *view;      /* +0x54 */
    u8 unknown_58[0x68 - 0x58];
    struct RenderProjected *projected;  /* +0x68 */
};

#define NONE            0xFFFF
#define FAR_DEPTH       0x6000
#define NEAR_DEPTH      0x200

s32 Render_ViewSectorPoints(struct RenderWorld *world, s32 unused, const struct RenderVertex *point, s32 count)
{
    const struct RenderView *view = world->view;
    struct RenderProjected *out = world->projected;
    s32 m0 = view->m[0];
    s32 m6 = view->m[6];
    s32 tx = view->translation[0];
    s32 ty = view->translation[1];
    s32 m2 = view->m[2];
    s32 m8 = view->m[8];
    s32 tz = view->translation[2];
    s32 total = count;
    s32 near = 0;
    struct RenderProjected *previous;

    for (; count != 0; count--)
    {
        const struct RenderEdge *edge;
        s32 low;
        s32 x;
        s32 high;
        s32 z;
        s32 px, depth;

        if (point->edge == NONE)
            edge = NULL;
        else
            edge = &world->edges[point->edge];
        low = ty;
        x = point->x + tx;
        high = ty;
        z = point->z + tz;
        if (edge != NULL)
        {
            low += edge->low;
            z += edge->z;
            x += edge->x;
            high += edge->high;
        }
        depth = (x * m2 + z * m8) >> 14;
        px = (x * m0 + z * m6) >> 14;
        out->x = px;
        out->height08 = point->height08 + low;
        out->height0C = point->height0A + high;
        out->height0A = point->height0C + low;
        out->height0E = point->height0E + high;
        if (depth >= FAR_DEPTH)
            return 0;
        if (depth <= NEAR_DEPTH - 1)
            near = 1;
        out->depth = depth;
        out++;
        point++;
    }

    /* Each record learns its successor's x and depth, the last the first's. */
    count = total;
    previous = out - 1;
    out -= count;
    for (; count != 0; count--)
    {
        previous->nextX = out->x;
        previous->nextDepth = out->depth;
        previous = out;
        out++;
    }
    return near ? 1 : 2;
}
