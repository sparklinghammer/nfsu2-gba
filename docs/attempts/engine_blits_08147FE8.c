/* NOT MATCHED. Three routines of the engine layer, its scaled blits,
 * kept so that the next try starts from them; not part of the build
 * (the VRAM text drawer that wraps at spaces, once among them, was
 * matched in the three-hundred-and-eighty-fourth batch at the end of
 * src/game/engine_text_vram.c). Tried on
 * 2026-11-21 (hundred-and-forty-ninth batch,
 * docs/NFSU2_DECOMPILATION.md). The sine, once among them, is in
 * src/game/engine_trig.c (hundred-and-fifty-third batch), the other VRAM
 * text drawers in src/game/engine_text_vram.c.
 * The two blits over a four-sided shape (rom:0x1482F0 and 0x148500), once
 * among them, are in src/game/engine_blit_quads.c
 * (five-hundred-and-third batch).
 *
 * The four blits (rom:0x147FE8..0x148700; the third and the fourth are
 * matched and in the build) draw a picture of 8-bit texels
 * stretched into an 8-bit page, its texel 0 left undrawn, stepping
 * through the picture by the reciprocal table at 0x0875B738. Nothing in
 * the cartridge calls them (no BL and no literal address). Each compiles
 * to the cartridge's size and instruction shapes; what is left is the
 * choice of registers.
 *
 * Blit_Stretch (rom:0x147FE8, 396 bytes), a rectangle of a page written
 * two texels a halfword, 85 halfwords off (registers only). The row's
 * step and the count written at the end of the row loop, `while
 * (--height != 0)`, put the texel test, the stores and the steps in the
 * cartridge's order (129 to 84 lines of side-by-side difference), the
 * width halved in two statements (`width >>= 1; width++;`) keeps it in
 * ip (84 to 75). The cartridge spills the blit pointer to sp+0 and keeps
 * the column step in r8; agbcc keeps the blit in sl and spills the step.
 * Tried without effect: the source and target pointers left out, the
 * clip rectangle read through the target each time, u and v read in the
 * other order, the step as `<< 1`, the step's operands swapped, a
 * `register` step, unsigned and signed widths and steps, the inner loop
 * as a `for`, the texel read twice, the row loop as an inline helper
 * (worse), and -O1, -fno-strength-reduce, -fno-cse-follow-jumps and
 * -fno-rerun-cse-after-loop for the file (worse or the same).
 * scripts/replay_global_alloc.py (hundred-and-ninety-third batch): the
 * cartridge's high registers (the column step in r8, left in r9, top in
 * sl, the blit spilled) are what global.c gives when the column step comes
 * before left; here it has 4 weighted uses over 92 insns (869) against
 * left's 7 over 71 (1,971), so the original's step had more uses inside
 * the loops or a much shorter life, not a different order of statements.
 * Read in the two-hundred-and-eighty-sixth batch: `shift` merged into
 * `sourceHeight` (one variable for the source's height and then the
 * row's shift) gives 50 lines of the side-by-side listing (73 before)
 * and 390 bytes; the cartridge still keeps two more values on the frame.
 * Read in the four-hundred-and-thirteenth batch (2026-12-04), measured
 * with the scratch scorer: 50 lines (19 with registers masked, 390
 * bytes) before, 29 (3, 400 bytes) now. With `shift` apart again the
 * frame is the cartridge's (40 bytes, the shift at sp+32, the reciprocal
 * table's index spilled to sp+36) but the blit takes sl and the column
 * step the frame (73 lines). global.c allocates in the order of
 * floor_log2(refs) * refs / live length, refs weighted by loop depth (1
 * outside loops, 2 in the row loop, 3 in the inner loop; flow.c's
 * REG_N_REFS += loop_depth): the step set once and read in the inner loop
 * has 4 over 92 insns, behind left (7 over 71), top (7 over 74) and the
 * blit (7 over 92), and needs 8 to come first, as the cartridge's r8
 * shows. Set in three statements (`stepU = sReciprocals[width] >> 8;
 * stepU *= sourceWidth; stepU *= 2;`) it has 8 and the cartridge's high
 * registers follow (r8 the step, r9 left, sl top, the blit at sp+0), but
 * the first set goes through r8 and back (mov r8, r0; ... mov r0, r8),
 * four bytes more than the cartridge, which sets r8 once. Two statements
 * (6 refs) give 169 or 170 lines, a load then three statements 41;
 * where the cartridge's other references to the step come from is not
 * found (scratch bs413.py, bs413b.py, bs413c.py). Also left: v in r6 and
 * the height in r5, where the cartridge has them the other way round.
 * Measured in the five-hundredth batch (scratch try500a.py to
 * try500d.py, 108 texts), nothing kept: with the step set in one
 * expression and its one use in the texel loop weighted seven instead
 * of three (the statement inside four do-while (0), a probe and not a
 * text), the routine is the cartridge's with the registers masked, at
 * 396 bytes, 26 lines apart; three levels leave it as before (73
 * lines, 398 bytes), and naming r8 for the step gives the same 26. So
 * the step's count of references is the one thing wrong, as the
 * four-hundred-and-thirteenth batch computed. No plain text gives it:
 * a second variable copied from the step before the loops or in the
 * row loop (53 lines at best), the step added in both arms of the
 * texel test (77). The 26 lines left: v and the height the other way
 * round, and in the texel loop x in r1, the count in r2 and the
 * output in r3 where the text has r3, r1 and r2.
 *
 * Blit_StretchToBytePage (rom:0x148174, 380 bytes), a rectangle of a 240 by 160
 * byte page whose texels with a low nibble of 0 are left undrawn, 153
 * halfwords off (registers only; 121 to 99 lines with the row's step and
 * the row pointer moved before the inner loop and `--height` in the
 * test). The cartridge works out the next row and the next v into a
 * temporary (sp+40 and ip) and copies them back after the inner loop.
 * Read in the four-hundred-and-twelfth batch (2026-12-04), measured with
 * the scratch scorer: so written, `nextV` and `nextRow` declared after x
 * and set before the inner loop, `height--` before it and the copies
 * after it, the routine goes from 94 lines (53 with registers masked, 370
 * bytes) to 88 (33, the cartridge's 380 bytes); the next row from `out`
 * instead of `row` gives the same, the copies in the other order 93, the
 * two temporaries in the other order 121, a `for (;;)` left by `return`
 * the same as the `do` (scratch bp412.py). Left: the cartridge keeps the
 * column step in r8 and spills `right` (sp+4), where agbcc keeps `right`
 * in sl and reads the step from the frame in the inner loop; the step
 * set in two statements (the reciprocal, then times the source's width,
 * as the cartridge's mov r8 / muls / mov r8 reads) is merged by combine
 * and gives 91 (bp412b.py).
 * Read in the four-hundred-and-thirteenth batch: the same count of
 * references as in Blit_Stretch (above). Set in three statements, the
 * table's entry, then `>>= 8`, then `*= sourceWidth`, the step takes a
 * high register (sl, where the cartridge has r8) and `right` goes to
 * sp+4 as on the cartridge; the routine goes from 88 lines (33 masked,
 * 380 bytes) to 59 (3, 382 bytes), and the one extra set costs a move. The cartridge sets the step twice (mov r8, r0; ...;
 * muls r3, r0; mov r8, r3), and two statements give 91 (bp413.py).
 * Read in the five-hundred-and-sixteenth batch (scratch bp516.py, 14
 * texts), nothing kept: the readings that matched the four-sided
 * blits in the five-hundred-and-third batch. The reciprocal's index
 * in a variable changes nothing (59 lines, 3 masked); the clip's span
 * in a variable of the block gives 113 (21). The step in two
 * statements, with the shift in the first, stays at 91 (37) however
 * the multiplication is written, and 94 to 169 when it moves after
 * the row's reciprocal. Left as in the four-hundred-and-thirteenth
 * batch: the third statement's extra move (mov sl, r0; mov r3, sl).
 * Read in the five-hundred-and-twenty-first batch (scratch bs521.py,
 * 21 texts; rtl.py and alloc503.py for the dumps), nothing kept:
 * Blit_Stretch's column step. The cartridge sets it once
 * (mov r8, r0 at 0x08148052 after asrs; muls; lsls in r0) and reads
 * it once in the inner loop (add r1, r8). Here the step is pseudo 37:
 * written in three statements it has 8 references over 96 insns
 * (priority 2500) and gets r8, but each statement copies it out
 * and back (400 bytes for 396); written in one statement, or
 * through a block-local temporary that cse folds, it has 4
 * references over 92 (869), ranks below the frame's other values
 * and goes to the stack (73 lines, 35 masked, 398 bytes). To win r8
 * set once, it would need about twice the weight of the one
 * statement: more weighted reads, or a shorter life. The step's
 * use written in both arms of the texel test (three ways) is
 * merged back before the count and gives 45 to 124 lines.
 * Measured in the five-hundred-and-twenty-second batch (the same
 * dumps): Blit_StretchToBytePage's step is pseudo 36, 8 references
 * over 90 insns in three statements (priority 2666, then sl), 6
 * over 88 in two (1363, the stack). What takes r8 before it is
 * pseudo 91, the mask 15 that loop.c hoists out of the inner loop
 * (5 references over 30 insns, 3333). The cartridge has the mask in
 * r9 and the step in r8, so its step ranked above 3333: with a life
 * of about 90 insns that is ten or more weighted references, two
 * more than the three statements give. The do-while (0) probe of
 * the five-hundredth batch raises the weight the same way and is
 * not a source shape.
 *
 * Blit_StretchColumns (rom:0x1482F0, 528 bytes) and Blit_StretchRows
 * (rom:0x148500, 512 bytes), the same over a four-sided shape, were
 * matched in the five-hundred-and-third batch and are in
 * src/game/engine_blit_quads.c. What gave them: the counter tested
 * against -1 after its decrement (`while (--n != -1)`) and declared
 * before the texels, the width halved in place in two statements, the
 * clip's span in a variable of the block, the reciprocal's index in a
 * variable; and for the rows the two side tests joined in one, which
 * gives gcse's expression table the size that numbers the loop's
 * temporaries as on the cartridge. The same readings are not tried on
 * the three routines left here.
 *
 * Blit_Transform (rom:0x148700, 388 bytes), written in the
 * two-hundred-and-first batch: the picture drawn over a rectangle with
 * the rectangle's own steps (u and v across a row and down a column, a
 * turned or slanted picture), clipped as the others; 29 lines of the
 * shape listing, the cartridge's size. Its clips match; the row loop
 * does not. The cartridge loads the two across-a-row steps from the
 * stack (sp+8, sp+12) into r2 and r3 at each row, doubles them in
 * memory (ldr; lsls; str), and keeps the blit at sp+0 and the width at
 * sp+4, below them. That is what four steps copied into a local
 * structure give (loop.c cannot hoist a read of memory that the row's
 * stores may change); written so, agbcc copies them with ldmia/stmia or
 * field by field but puts the structure at sp+0 (39 lines), where the
 * cartridge has eight bytes of other values first. As separate
 * variables (below) loop.c hoists the row's copies out of the loop. The
 * row is a halfword pointer moved by half the pitch, as in
 * Blit_Stretch (a byte pointer moved by the pitch makes agbcc work out
 * the next row before the inner loop). The clipped line after it,
 * rom:0x148884, is in src/game/engine_line.c.
 *
 * Read in the four-hundred-and-eleventh batch (2026-12-04), measured with
 * the scratch scorer: 141 lines of the side-by-side listing with
 * registers kept, 27 with them masked, 388 bytes before; 129, 20 and 390
 * bytes now. The cartridge's frame is that of spilled values, not of a
 * structure: it stores the blit to sp+0 and reads it back at once
 * (str r0, [sp]; ldr r0, [r0, #12]; ldr r1, [sp]), which is reload
 * inheriting a spilled pseudo, and a local structure kept in memory gives
 * 162 to 190 lines. What keeps the copies of the across-a-row steps in
 * the row loop is the loop itself: loop.c's scan_loop moves an invariant
 * copy whose register is used in another basic block unless a jump or a
 * label comes before it in the loop, and move_movables' threshold moves
 * every such copy here; but a row loop left only by `return` is not
 * processed by loop.c at all (its -da dump lists the inner loop alone).
 * Written `for (;;)` with `if (height == 0) return 0;` at its end, the
 * row loop takes the cartridge's shape: the two steps loaded into
 * registers at each row, the next u and v stored on the frame (sp+28,
 * sp+32) and read back after the inner loop, a 44-byte frame. Nothing
 * else is then taken out of the loop, so the row's step in bytes,
 * computed once before it on the cartridge (lsls r0, r0, #1;
 * str r0, [sp, #36]), is a variable of the source (`rowBytes`); and the
 * texel's address is the pointer sum `texels + a + b` (the cartridge adds
 * the texels after the row's part, add r0, r8). What is left is register
 * allocation and one placement: the cartridge keeps the height in ip and
 * the row in sl, moves the row after the inner loop (ldr r2, [sp, #36];
 * add sl, r2) and has the row's step at sp+36, after the next u and v;
 * this build works out the next row before the inner loop (into ip),
 * keeps the height in sl and has the step at sp+28, and its head takes
 * other registers. Three places each for the row's move, the height's
 * decrement and rowBytes's declaration (scratch bt411h.py) give 129
 * lines at best, the spelling below. Without the return (do, while, for
 * with break or goto) the copies are moved out again (140 lines or
 * more); a loop built with a label and goto gives 155, not read further.
 *
 * Read in the four-hundred-and-fourteenth batch (2026-12-04): 129, 20 and
 * 390 bytes before; 71, 9 and 386 bytes now (scratch bt414.py). The row's
 * step is not a variable of the source but gcse's: agbcc's partial
 * redundancy pass (lcm.c, one pass) puts `halfPitch << 1` on the frame
 * before the loop only when halfPitch is set in a block before the one
 * that holds the loop's entry; set in that block, the shift goes to the
 * end of the row loop's head instead, and `row + rowBytes` the same way
 * (the -da .gcse dump: "PRE/HOIST: end of bb 24"). Set before the last
 * test and moved by `row += halfPitch;`, the step takes the cartridge's
 * slot, sp+36 after the next u and v (a register PRE creates is numbered
 * after them), and the row moves after the inner loop (ldr r2, [sp, #36];
 * add sl, r2). The decrement written at the end (`--height`) is taken to
 * the head by the same pass, as on the cartridge (add ip, r1), and the
 * next u declared before the steps gives the cartridge's high registers:
 * the height in ip, the row in sl, the texels in r8, the shift in r9.
 * Left: the cartridge shifts the pitch after the test (mov r1, sl;
 * asrs r0, r1, #1), which a set in an earlier block cannot give; it loads
 * the steps before working out the next u, and the head's low registers
 * (count r7, x r6, du r2, dv r3) are others here. Of the 24 orders of
 * the head's four declarations, those beginning with a next value give
 * 71 to 90 lines, those beginning with a step (the cartridge's order
 * among them) 137 to 146; the row loop as `while` or `do` gives 146.
 *
 * Read in the four-hundred-and-fifteenth batch (2026-12-04), the spelling
 * unchanged (scratch bt415.py): no form tried gives both what the
 * cartridge's row loop shows. With halfPitch after the test and the row
 * loop written `while (height > 0)` (141 lines), the pitch is shifted
 * after the test as on the cartridge (mov r3, ip; asrs r0, r3, #1), the
 * copy of the loop's test that jump puts before the loop is removed by
 * cse (the earlier `height <= 0` decides it), and loop.c takes the
 * row's step out to sp+36; but loop.c then also takes out the copies of
 * the two steps across a row (to sp+28 and sp+32), which the cartridge
 * loads at each row. scan_loop leaves such a copy, used in another basic
 * block, in the loop only when a jump or a label comes before it in the
 * loop (its maybe_never), and the cartridge's row head has none before
 * them; the loop written `do`, `for` with `break`, a label and `goto`,
 * or `while` with `&&` gives 149 to 186. So the cartridge's head fits a
 * loop that loop.c does not process (the reading of the
 * four-hundred-and-fourteenth batch) and its shift fits one that it does;
 * which assumption is wrong is not found.
 *
 * Read in the five-hundred-and-second batch (scratch try502a.py to
 * try502c.py, 39 texts), the spelling unchanged: the routine's first
 * registers. The cartridge loads the rectangle into r0 over the blit
 * (ldr r0, [r0, #12] at 0x0814870E), reads the blit back from the
 * frame for the source's address in r1 (0x08148710) and has the left
 * edge in r2; here the rectangle is in r2, the source in r0 without
 * the reload and the left edge in r1, two bytes less. The -da dumps
 * show global.c taking the rectangle second of all the function's
 * registers and giving it r2 with r0 and r1 free of conflicts, then
 * the left edge r1 and the source r0 last. The source set first (in
 * its declaration or in a statement) takes r0 in place and the
 * rectangle is then read through the frame: 388 bytes, but 12 masked
 * lines for 9. Tried without change: the two pointers set by
 * statements in either order of declaration, the source as a pointer
 * to its first word or not const, the blit copied into a second
 * variable; worse: the source's address taken after the edges or at
 * its first use (22 to 33 masked), or not kept at all (13). A use
 * inside do-while (0), the probe of the batch before, changes nothing
 * outside a loop (24 texts, the same listing).
 *
 * Read in the five-hundred-and-fourth batch (scratch try504a.py to
 * try504c.py, 132 texts), the spellings unchanged: the lever of the
 * batch before, the routine's count of instructions before gcse moved
 * by early returns joined or split. Blit_Stretch (132 to 138
 * instructions, 67 or 69 buckets) and Blit_StretchToBytePage keep their
 * listings whatever the count: what is wrong there is the column
 * step's weight, not the order of gcse's temporaries. Blit_Transform
 * with the empty test split in two (`if (width == 0)`, then
 * `if (height == 0)`) has the cartridge's 388 bytes but 10 masked
 * lines for 9: the height is read back from ip for its test
 * (mov r3, ip) and the source is still not reloaded from the frame.
 *
 * Read in the five-hundred-and-eighth batch (scratch try508b.py and
 * try508c.py, 13 texts; no change kept): why the rectangle takes r2.
 * The .greg dump lists each register's preferences: the source's
 * address prefers r0 and the left edge r1. The left edge's comes from
 * its shift's temporary in the row's address (left >> 1, which
 * local-alloc puts in r1 because the product holds r0 and the half
 * pitch r2); the source's from v, whose load is the source's last use
 * (global.c's expand_preferences merges the two) and whose own comes
 * from the loop's v >> 16 in r0. Both are allocated after the
 * rectangle and conflict with it, so find_reg's first pass skips r0
 * and r1 for it (regs_someone_prefers). On the cartridge the half
 * pitch is made after the empty test in r0, the product in r1 and the
 * shift in r2, the left edge's own register. Setting the half pitch
 * there loses gcse's hoisting of the row's step (26 masked or more,
 * 7 texts). Shifting the left edge in place (left >>= 1) removes its
 * preference: the rectangle then takes r1, the source still keeping
 * r0 from it (6 masked aligned, 92 raw).
 *
 * Reworked in the five-hundred-and-ninth batch (scratch try509a.py and
 * try509b.py, 75 texts): v += stepVy * skip in the top clip, the step
 * first. The product's temporary takes r0, so set_preference gives the
 * step a preference for r0, and the step's read is the rectangle's
 * last use: expand_preferences passes the preference on (the .greg
 * dump then lists 23 preferences: 0). The rectangle takes r0 and the
 * blit is read back from the frame for the source (ldr r2, [sp, #0];
 * adds r2, #16), the cartridge's shape and its 388 bytes. The row's
 * address with the left edge's half first ((left >> 1) + top *
 * halfPitch) saves nine raw lines more. Aligned, 4 instructions differ
 * with the registers masked (5 before) and 54 without (63). Left: the
 * source and the left edge swapped (r2 and r1 for the cartridge's r1
 * and r2; reload spills r1 for insn 10), the half pitch made before
 * the empty test, and the loop's two steps read into r7 and r6 for r2
 * and r3. The other products' orders (63 combinations) and one round
 * of the declaration-order climb change nothing better.
 *
 * Read in the five-hundred-and-tenth batch (scratch try510c.py, 4
 * texts; no change kept): the source and the left edge. In the .greg
 * dump the left edge has no preference and the top edge, of lower
 * priority, prefers r1, so global.c's first pass should keep the left
 * edge out of r1; it ends in r1 all the same. Reload chooses r1 as a
 * spill register for insn 10 (the blit's reload) and r2 later, and
 * reload1.c's spill_hard_reg kicks every pseudo allocated to a spill
 * register out of it, for the whole routine; finish_spills then
 * reallocates each one with its previous register forbidden. The
 * swap is most likely made there (the registers global.c chose before
 * reload are not in the dumps). The source's address taken before the
 * rectangle, in a declaration or a statement, is worse (6 masked):
 * the source is then made from the blit's register (adds r2, r0, #0)
 * and not read back from the frame; the rectangle's fields read by
 * statements, the rectangle first, give the same listing.
 *
 * Blit_Stretch read in the same batch: its v and height, swapped (r6
 * and r5 for the cartridge's r5 and r6), have no preference in the
 * .greg dump; the height (14 references over 96 insns) is allocated
 * before v (9 over 87) and takes the lower register. This is the same
 * question of weights as the step's (above), not one of preferences.
 */
#include "global.h"
#include "engine_text.h"

extern const s32 sReciprocals[];            /* 2^24 / (n + 1) */

/* A rectangle of a page, its right and bottom edges excluded. */
struct ClipRect
{
    s32 left;
    s32 top;
    s32 right;
    s32 bottom;
};

/* A page drawn into. */
struct Surface
{
    u8 *pixels;
    const struct ClipRect *clip;
    u32 filler8;
    u32 pitch;                          /* bytes a row */
};

/* The part of the picture drawn. */
struct BlitSource
{
    u32 x;
    u32 y;
    u32 width;
    u32 height;
};

struct ScaledBlit
{
    u8 filler0[8];
    struct Surface *target;
    const void *dest;                   /* a ClipRect or an AffineRect */
    struct BlitSource source;
    u8 filler20[4];
    u16 rowShift;                       /* a picture row is 1 << rowShift texels */
    const u8 *texels;
};

#define BLIT_EMPTY          (-1)
#define BLIT_CLIPPED        (-5)
#define SCREEN_WIDTH        240
#define SCREEN_HEIGHT       160

/* rom:0x147FE8 -- the picture stretched over a rectangle of a halfword
 * page, clipped to the page's rectangle; texel 0 is left undrawn. */
s32 Blit_Stretch(struct ScaledBlit *blit)
{
    struct Surface *target = blit->target;
    const struct ClipRect *clip = target->clip;
    const struct ClipRect *dest = blit->dest;
    const struct BlitSource *source = &blit->source;
    s32 left = dest->left;
    s32 top = dest->top;
    s32 right = dest->right;
    s32 bottom = dest->bottom;
    s32 width = right - left;
    s32 height = bottom - top;
    u32 sourceWidth = source->width;
    u32 sourceHeight = source->height;
    s32 v;
    u32 u;
    s32 stepU;
    s32 perRow;
    s32 stepV;
    u16 *row;
    u32 halfPitch;
    const u8 *texels;
    u32 shift;

    if (width == 0 || height == 0)
        return BLIT_EMPTY;
    v = source->y << 16;
    u = source->x << 16;
    /* matching: three statements (see the header) */
    stepU = sReciprocals[width] >> 8;
    stepU *= sourceWidth;
    stepU *= 2;
    perRow = sReciprocals[height] >> 8;
    stepV = sourceHeight * perRow;
    if (top < clip->top)
    {
        s32 skip = clip->top - top;

        if (bottom < clip->top)
            return BLIT_CLIPPED;
        v += sourceHeight * skip * perRow;
        top = clip->top;
        height -= skip;
    }
    if (bottom >= clip->bottom)
    {
        if (top >= clip->bottom)
            return BLIT_CLIPPED;
        height -= bottom - clip->bottom;
    }
    if (left < clip->left)
    {
        s32 skip = clip->left - left;

        if (right < clip->left || width == 0)
            return BLIT_CLIPPED;
        u += sourceWidth * skip * (sReciprocals[width] >> 8);
        left = clip->left;
        width -= skip;
    }
    if (right >= clip->right)
    {
        if (left >= clip->right)
            return BLIT_CLIPPED;
        width -= right - clip->right;
    }
    width >>= 1;
    width++;
    if (width <= 0 || height <= 0)
        return BLIT_CLIPPED;

    halfPitch = target->pitch >> 1;
    row = (u16 *)target->pixels + (top * halfPitch + (left >> 1));
    shift = blit->rowShift;
    texels = blit->texels;
    do
    {
        u16 *out = row;
        s32 count = width;
        const u8 *line = texels + ((v >> 16) << shift);
        u32 x = u;

        while (count != 0)
        {
            u8 texel = line[x >> 16];

            if (texel != 0)
                *(u8 *)out = texel;
            out++;
            x += stepU;
            count--;
        }
        row += halfPitch;
        v += stepV;
    } while (--height != 0);
    return 0;
}

/* rom:0x148174 -- the picture stretched over a rectangle of a 240 by 160
 * byte page; texels whose low four bits are 0 are left undrawn. */
s32 Blit_StretchToBytePage(struct ScaledBlit *blit)
{
    struct Surface *target = blit->target;
    const struct ClipRect *dest = blit->dest;
    const struct BlitSource *source = &blit->source;
    s32 left = dest->left;
    s32 top = dest->top;
    s32 right = dest->right;
    s32 bottom = dest->bottom;
    s32 width = right - left;
    s32 height = bottom - top;
    u32 sourceWidth = source->width;
    u32 sourceHeight = source->height;
    s32 v;
    u32 u;
    s32 stepU;
    s32 perRow;
    s32 stepV;
    u8 *row;
    u32 pitch;
    u32 shift;
    const u8 *texels;

    if (width == 0 || height == 0)
        return BLIT_EMPTY;
    v = source->y << 16;
    u = source->x << 16;
    /* matching: three statements (see the header) */
    stepU = sReciprocals[width];
    stepU >>= 8;
    stepU *= sourceWidth;
    perRow = sReciprocals[height] >> 8;
    stepV = sourceHeight * perRow;
    if (top < 0)
    {
        s32 skip = -top;

        if (bottom < 0)
            return BLIT_CLIPPED;
        v += sourceHeight * skip * perRow;
        top = 0;
        height -= skip;
    }
    if (bottom >= SCREEN_HEIGHT)
    {
        if (top >= SCREEN_HEIGHT)
            return BLIT_CLIPPED;
        height -= bottom - SCREEN_HEIGHT;
    }
    if (left < 0)
    {
        s32 skip = -left;

        if (right < 0 || width == 0)
            return BLIT_CLIPPED;
        u += sourceWidth * skip * (sReciprocals[width] >> 8);
        left = 0;
        width -= skip;
    }
    if (right >= SCREEN_WIDTH)
    {
        if (left >= SCREEN_WIDTH)
            return BLIT_CLIPPED;
        width -= right - SCREEN_WIDTH;
    }
    if (width <= 0 || height <= 0)
        return BLIT_CLIPPED;

    pitch = target->pitch;
    row = target->pixels + (top * pitch + left);
    shift = blit->rowShift;
    texels = blit->texels;
    do
    {
        u8 *out = row;
        s32 count = width;
        const u8 *line = texels + ((v >> 16) << shift);
        u32 x = u;
        s32 nextV = v + stepV;
        u8 *nextRow = row + pitch;

        height--;
        while (count != 0)
        {
            u8 texel = line[x >> 16];

            if (texel & 0xF)
                *out = texel;
            out++;
            x += stepU;
            count--;
        }
        v = nextV;
        row = nextRow;
    } while (height != 0);
    return 0;
}

/* A rectangle of a page and how u and v (16.16) move from one pixel to the
 * next across a row and from one row to the next. */
struct AffineRect
{
    s32 left;
    s32 top;
    s32 right;
    s32 bottom;
    s32 stepUx;
    s32 stepVx;
    s32 stepUy;
    s32 stepVy;
};

/* rom:0x148700 -- the picture drawn over a rectangle of a halfword page
 * with the rectangle's own steps (a turned or slanted picture), clipped to
 * the page's rectangle; texel 0 is left undrawn. */
s32 Blit_Transform(struct ScaledBlit *blit)
{
    const struct AffineRect *dest = blit->dest;
    const struct BlitSource *source = &blit->source;
    s32 left = dest->left;
    s32 top = dest->top;
    s32 right = dest->right;
    s32 bottom = dest->bottom;
    s32 width = right - left;
    s32 height = bottom - top;
    s32 stepUx;
    s32 stepVx;
    s32 stepUy;
    s32 stepVy;
    s32 u;
    s32 v;
    struct Surface *target;
    u8 *pixels;
    s32 pitch;
    const struct ClipRect *clip;
    u16 *row;
    s32 halfPitch;

    if (width == 0 || height == 0)
        return BLIT_EMPTY;
    stepUx = dest->stepUx;
    stepVx = dest->stepVx;
    stepUy = dest->stepUy;
    stepVy = dest->stepVy;
    v = source->y;
    u = source->x;
    target = blit->target;
    pixels = target->pixels;
    pitch = target->pitch;
    clip = target->clip;
    if (top < clip->top)
    {
        s32 skip = clip->top - top;

        if (bottom < clip->top)
            return BLIT_CLIPPED;
        /* matching: the step first. Its product's temporary takes r0,
           so the step prefers r0 and passes the preference on to the
           rectangle, whose last read it is: the rectangle then takes
           r0 (0x0814870E) and the blit is read back from the frame
           for the source (0x08148710) */
        v += stepVy * skip;
        u += skip * stepUy;
        top = clip->top;
        height -= skip;
    }
    if (bottom >= clip->bottom)
    {
        if (top >= clip->bottom)
            return BLIT_CLIPPED;
        height -= bottom - clip->bottom;
    }
    if (left < clip->left)
    {
        s32 skip = clip->left - left;

        if (right < clip->left || width == 0)
            return BLIT_CLIPPED;
        v += skip * stepVx;
        u += skip * stepUx;
        left = clip->left;
        width -= skip;
    }
    if (right >= clip->right)
    {
        if (left >= clip->right)
            return BLIT_CLIPPED;
        width -= right - clip->right;
    }
    stepUx <<= 1;
    stepVx <<= 1;
    width >>= 1;
    /* matching: set before the test, so that gcse's PRE can take the row's
       step out of the loop (see the header) */
    halfPitch = pitch >> 1;
    if (width <= 0 || height <= 0)
        return BLIT_CLIPPED;

    /* matching: the left edge's half first (see the header) */
    row = (u16 *)pixels + ((left >> 1) + top * halfPitch);
    for (;;)
    {
        s32 count = width;
        s32 x = u;
        s32 shift = blit->rowShift;
        const u8 *texels = blit->texels;
        u16 *out = row;
        /* matching: declared before the steps (see the header) */
        s32 nextU = x + stepUy;
        s32 du = stepUx;
        s32 dv = stepVx;
        s32 nextV = v + stepVy;

        while (count != 0)
        {
            u8 texel = *(texels + ((v >> 16) << shift) + (x >> 16));

            if (texel != 0)
                *(u8 *)out = texel;
            out++;
            x += du;
            v += dv;
            count--;
        }
        u = nextU;
        v = nextV;
        row += halfPitch;
        if (--height == 0)
            return 0;
    }
}
