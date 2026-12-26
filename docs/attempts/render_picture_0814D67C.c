/* NOT MATCHED. Render_DrawScaledPicture (rom:0x14D67C, 592 bytes): a part of
 * a texture stretched over a screen box, clipped to the view, one texel of
 * two written (the low byte of each halfword, zero is transparent). The
 * answer is -1 for an empty box, -5 when nothing is left after clipping,
 * else 0. Kept so that the next try starts from it, not part of the build.
 * Written on 2026-11-25 (two-hundred-and-thirty-second batch,
 * docs/NFSU2_DECOMPILATION.md); ARM C, to be compiled as
 * src/game/render_reciprocal.c is.
 *
 * What matches: everything but the registers of the inner loop (5 lines):
 * the cartridge keeps the destination pointer in ip and the texel count in
 * lr; this spelling swaps them. Without the register variable stepU the
 * build is 572 bytes with a 32-byte frame and differs on 69 lines; the
 * cartridge's frame is 36 bytes, so one register was not free to the
 * allocator, and stepU stays in r8 from its first set to the end.
 * It links identical when a second register variable is added, either
 *     register u16 *p asm("r12") = dest;
 * or
 *     register s32 n asm("lr") = w;
 * (12 of the 64 subsets of six candidate pins work, always stepU with one
 * of these two). Nothing in the code tells which of the two the authors
 * wrote: the only argument is the allocator's priorities (p, n and at have
 * eleven references each; n lives shortest because its set is combined
 * with the test). The owner decided on 2026-11-26 that a pin the code does
 * not single out is not used: the routine stays here until a proof.
 * Tried without change: every order of the declarations and of the row's
 * four locals, the clipping written with ternaries or flags, the two cut
 * computations in blocks or shared, the steps doubled by shift or sum
 * (several thousand spellings, with a hill climb).
 *
 * Read again on 2026-11-26 (two-hundred-and-forty-fifth batch): why no
 * order of the row's locals helps. combine.c merges `n = w` into the inner
 * loop's entry test (the subs the cartridge has too), so n's life starts at
 * that test wherever n is set. p is set before the test in every spelling
 * and lives longer (15 insns against 14, eleven references each), so
 * global.c takes n first and gives it ip, and p lr. The cartridge's order
 * needs p to live no longer than n, which only a set after the test gives,
 * and sched2 could not then move it above the branch, where the cartridge
 * has it. Also tried: n unsigned, p as a byte pointer, the count set in the
 * for, the pointer's step in the for, the loop as a while (5 lines each),
 * the texture place stepped first (6).
 *
 * Read again on 2026-12-05 (four-hundred-and-thirty-fourth batch): the
 * allocator's own numbers, from the .lreg dump (-da): at, p and n are
 * referenced 11 times each (weighted by loop depth) across 16, 15 and 14
 * insns; with the inner loop written with gotos (no loop notes) 8 times
 * each, the same lengths. Their references are equal in every loop shape,
 * so the live length alone orders them, and n's starts at the combined
 * subs. Tried without change (5 lines): the counter as the unused cutX
 * or cutY, as one n shared with the top clip's block (the passes before
 * flow drop that block's sets of it: the shared pseudo is set twice, at
 * the row, across the same 14 insns), the inner loop as a guarded
 * do-while or with gotos. Worse: the counter shared with the clips' cut
 * (64 lines), set before the rows and again after each (34, 608 bytes),
 * returned at the end (89, 624 bytes), the destination walking with the
 * row's start kept apart (12: r6 and the copy swap roles).
 *
 * Read in the five-hundred-and-eleventh batch with the .greg dump's
 * preferences (scratch rtlarm.py): n (pseudo 127), p (126) and at
 * (125) are allocated in that order; none of them has a preference.
 * n is excluded from r0, r2 and r3 by lower-priority registers that
 * prefer them, finds r1 taken and takes ip; p then takes lr. ip holds
 * the half pitch just before (lsr ip, r3, #1 at 0x0814D838), on both
 * sides. A preference for ip on p alone would give the cartridge's
 * pair: find_reg's first pass would keep n out of ip, which a
 * lower-priority register in conflict with it prefers, and p would
 * take its preferred register. Nothing in the routine gives p one:
 * its only set is the copy of dest (r6), it dies in no set of
 * another register, and no local temporary in ip is set from it.
 *
 * Read in the five-hundred-and-fifteenth batch: p, n and at have
 * 11 references each and live 15, 14 and 16 insns, so global.c
 * takes n first (ip), then p (lr). combine merges n = w into the
 * inner loop's entry test (movsi_compare0), so n is born at the
 * test, after every other local of the row, whatever the source's
 * order: the 24 orders of the four initialisations give 5 or 8
 * lines, none masked (scratch sp515.py); the inner loop as while or
 * with the decrement in its test gives 31, as do-while 37, through
 * an index 80. At equal lives p would win the tie (lower pseudo); no
 * spelling found gives it one.
 *
 * To try it: a file of its own at 0x14D67C, its cflags.csv row as
 * render_reciprocal.c's. */
#include "global.h"

extern const s32 sReciprocals[];            /* 2^24 / (n + 1) */

struct RenderRect
{
    s32 left;                   /* +0x00 */
    s32 top;                    /* +0x04 */
    s32 right;                  /* +0x08 */
    s32 bottom;                 /* +0x0C */
};

struct RenderSurface
{
    u16 *pixels;                /* +0x00 */
    u8 unknown_04[0x0C - 0x04];
    u32 pitch;                  /* +0x0C: in bytes */
};

/* The part of the texture drawn, in texels. */
struct RenderPart
{
    s32 u;                      /* +0x00 */
    s32 v;                      /* +0x04 */
    s32 width;                  /* +0x08 */
    s32 height;                 /* +0x0C */
    s32 unknown_10;             /* +0x10 */
};

struct RenderPicture
{
    u8 unknown_00[0x08];
    const struct RenderSurface *surface;        /* +0x08 */
    const struct RenderRect *rect;              /* +0x0C */
    struct RenderPart part;                     /* +0x10 */
    u16 shift;                  /* +0x24: a texture row is 1 << shift texels */
    u8 unknown_26[0x28 - 0x26];
    const u8 *texture;                          /* +0x28 */
};

/* The view's clipping box. */
struct RenderClip
{
    u8 unknown_00[0xE2];
    u16 left;                   /* +0xE2 */
    u16 right;                  /* +0xE4 */
    u16 top;                    /* +0xE6 */
    u16 bottom;                 /* +0xE8 */
};

s32 Render_DrawScaledPicture(const struct RenderPicture *picture, const struct RenderClip *view)
{
    const struct RenderRect *rect = picture->rect;
    const struct RenderSurface *surface = picture->surface;
    s32 left = rect->left;
    s32 right = rect->right;
    s32 top = rect->top;
    s32 bottom = rect->bottom;
    const struct RenderPart *part = &picture->part;
    s32 w = right - left;
    s32 h = bottom - top;
    s32 texWidth = part->width;
    s32 texHeight = part->height;
    register s32 stepU asm("r8");       /* the frame shows one register taken */
    u32 u;
    s32 stepV;
    s32 v;
    s32 cutX;
    s32 cutY;
    s32 shift;
    const u8 *texture;
    u32 pitch;
    u16 *dest;

    if (right == left || bottom == top)
        return -1;
    stepU = (sReciprocals[w] >> 8) * texWidth;
    stepV = (sReciprocals[h] >> 8) * texHeight;
    v = part->v << 16;
    u = part->u << 16;
    stepU <<= 1;                        /* one texel of two is drawn */
    if (top < view->top)
    {
        s32 cut = view->top - top;

        if (bottom < view->top)
            return -5;
        top = view->top;
        {
            s32 n = h;

            if (n == 0)
                n = 1;
            v += texHeight * cut * (sReciprocals[n] >> 8);
        }
        h -= cut;
    }
    if (bottom >= view->bottom)
    {
        if (top >= view->bottom)
            return -5;
        h -= bottom - view->bottom;
    }
    if (left < view->left)
    {
        s32 cut = view->left - left;
        {
            s32 outside = w == 0;

            if (right < view->left)
                outside = 1;
            if (outside)
                return -5;
        }
        left = view->left;
        u += texWidth * cut * (sReciprocals[w] >> 8);
        w -= cut;
    }
    if (right >= view->right)
    {
        if (left >= view->right)
            return -5;
        w -= right - view->right;
    }
    w >>= 1;
    w++;
    if (!(w > 0 && h > 0))
        return -5;
    pitch = surface->pitch >> 1;
    dest = surface->pixels + (pitch * top + (left >> 1));
    shift = picture->shift;
    texture = picture->texture;
    for (; h != 0; h--)
    {
        u32 at = u;
        u16 *p = dest;
        s32 n = w;
        const u8 *row = texture + ((v >> 16) << shift);

        for (; n != 0; n--)
        {
            u8 texel = row[at >> 16];

            if (texel != 0)
                *(u8 *)p = texel;
            p++;
            at += stepU;
        }
        dest += pitch;
        v += stepV;
    }
    return 0;
}
