/* NOT MATCHED. Render_ModelBegin (rom:0x14CD58, 376 bytes): a model's points
 * transformed by a rotation and a translation and projected, until one is
 * behind the eye or too far (the answer is then 0). Kept so that the next
 * try starts from it, not part of the build. Written on 2026-11-25
 * (two-hundred-and-thirtieth batch, docs/NFSU2_DECOMPILATION.md); ARM C, to
 * be compiled as src/game/render_reciprocal.c is.
 *
 * What matches: the size, the whole head (43 instructions: the twelve words
 * of the transform and the focal length put on the stack in that order) and
 * the loop's second half. What does not: the order of the nine products and
 * their registers (26 lines): the cartridge starts y * m5, the depth's
 * second product, right after y * m3; here it waits for the first sum.
 * Tried without change: the three sums in every order, their terms in every
 * order (432), the coordinates as locals or read in place, the sums built in
 * steps, in shared variables, or through inline functions (about 3,100
 * spellings). A structure of three halfwords is 8 bytes for agbcc_arm, so
 * the points are read through a pointer to halfwords.
 *
 * Read in the four-hundred-and-eleventh batch: the coordinates declared
 * in all six orders, as s32, s16 or int, with the products written x * m
 * or m * x (36 spellings, scratch rm411.py), all give the same 26 lines
 * and 376 bytes: the order of the nine products comes from none of them.
 *
 * Read in the four-hundred-and-thirty-seventh batch with the dumps: in
 * this build sched1 and sched2 give the products the same order (px's
 * three, then pz's y * m5, py's y * m4, pz's x * m2, py's x * m1, pz's
 * z * m8, py's z * m7). The cartridge issues y * m5 right after y * m3,
 * before x is loaded, then px's two other products, py's three and pz's
 * two others. Here y * m5's pseudo lives 3 insns, so local-alloc gives
 * it r3, which y * m3 still holds while px is built; on the cartridge
 * the product sits in ip across px's sum. Whether sched1 or sched2
 * moved it there cannot be told from the bytes. The transform's words
 * read in place in the loop instead of copied to locals (144
 * spellings) are not taken out of the loop, because the stores through
 * out may alias them: 79 lines or more, 320 bytes.
 *
 * Read in the five-hundred-and-thirteenth batch with the dumps: the
 * whole gap is local-alloc's order inside the loop's first block.
 * The cartridge's registers fit this build's sched1 order with the
 * coordinates allocated first (z r3, y r2, x r1); y * m5 then gets
 * ip, free above it, and sched2 lifts it next to y * m3. Here each
 * product (2 weighted references over 2 insns) ranks before the
 * coordinates (8 over 7 insns), takes r3, r2 or r1, and leaves y,
 * x and z r0, ip and lr. A diagnostic with the coordinates pinned
 * to r1, r2 and r3 (refused in sources) gives the cartridge's 21
 * instructions from 0x14CE00 exactly, y * m5 in ip included. Not
 * found without a pin: sums built in one variable set three times
 * (38 lines or more), and the loads wrapped in nested do-while (0)
 * to weight their references (64 nestings, 25 lines or more: the
 * loop notes also move sched1's order).
 *
 * To try it: a file of its own at 0x14CD58, its cflags.csv row as
 * render_reciprocal.c's. */
#include "global.h"

extern const s32 sReciprocals[];            /* 2^24 / (n + 1) */

/* A transform: a rotation by columns, 1.14, then a translation. */
struct RenderTransform
{
    s32 m[9];
    s32 translation[3];
};

struct RenderModel
{
    s32 firstPoint;             /* +0x00 */
    u8 unknown_04[0x24 - 0x04];
    u16 pointCount;             /* +0x24 */
};

struct RenderScreen
{
    u8 unknown_00[0x08];
    s16 centreX;                /* +0x08 */
    s16 centreY;                /* +0x0A */
};

/* A model being drawn. */
struct ModelDraw
{
    u8 unknown_00[0x08];
    const struct RenderScreen *screen;          /* +0x08 */
    const struct RenderModel *model;            /* +0x0C */
    const s16 *points;                          /* +0x10: x, y and z */
    u8 unknown_14[0x30 - 0x14];
    s16 *projected;                             /* +0x30: x and y */
    u8 unknown_34[0x3C - 0x34];
    const struct RenderTransform *transform;    /* +0x3C */
    s32 focal;                                  /* +0x40 */
};

#define FAR_AWAY    0x6000

s32 Render_ModelBegin(const struct ModelDraw *draw)
{
    s16 *out = draw->projected;
    const struct RenderModel *model = draw->model;
    const struct RenderTransform *transform = draw->transform;
    s32 count = model->pointCount;
    const s16 *point = &draw->points[model->firstPoint * 3];
    s32 m0 = transform->m[0];
    s32 m1 = transform->m[1];
    s32 m2 = transform->m[2];
    s32 m3 = transform->m[3];
    s32 m4 = transform->m[4];
    s32 m5 = transform->m[5];
    s32 m6 = transform->m[6];
    s32 m7 = transform->m[7];
    s32 m8 = transform->m[8];
    s32 t0 = transform->translation[0];
    s32 t1 = transform->translation[1];
    s32 t2 = transform->translation[2];
    s32 focal = draw->focal;
    s32 centreX = draw->screen->centreX;
    s32 centreY = draw->screen->centreY;
    u32 i;

    for (i = 0; i < count; i++)
    {
        s32 x = point[0];
        s32 y = point[1];
        s32 z = point[2];
        s32 px, py, pz, scale;

        px = t0 + ((x * m0 + y * m3 + z * m6) >> 14);
        py = t1 + ((x * m1 + y * m4 + z * m7) >> 14);
        pz = t2 + ((x * m2 + y * m5 + z * m8) >> 14);
        if ((u32)pz > FAR_AWAY)
            return 0;
        scale = sReciprocals[pz] * focal >> 8;
        out[0] = centreX + (scale * px >> 16);
        out[1] = centreY + (scale * py >> 16);
        out += 2;
        point += 3;
    }
    return 1;
}
