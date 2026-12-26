/* NOT MATCHED. Effect_ApplyRow (rom:0x137CE0, 1,288 bytes), a music
 * channel's row applied: the note started with its instrument, or a
 * rest, then the row's effect, ProTracker's set read by its number
 * (specs/NFSU2_AUDIO.md sections 73 to 82). Kept so that the next try
 * starts from it; not part of the build. Written on 2026-11-22
 * (hundred-and-fifty-seventh batch, docs/NFSU2_DECOMPILATION.md), 261
 * lines of side-by-side difference, 1,256 bytes against the cartridge's
 * 1,288. The structures it reads were named in include/sound_driver.h
 * for it (the instrument record's six fields, the channel's pattern
 * loop at +0x78 and +0x7A, the player's tempoFixed at +0x18).
 *
 * What matches: the note's set-up field by field (the loop start written
 * twice, as the cartridge does), mode B's step from the period or note
 * table, the effect switch's jump table, the slides' calls and the
 * tone portamento's three-way test, cross-jumped with the vibrato's
 * position reset as in the cartridge. The three volume slides (effects
 * 5, 6 and 10) stay three blocks once each splits its value into a
 * function-wide `high` and `value &= 15` (agbcc merged them whole when
 * each stored `value >> 4` and `value & 15` directly).
 *
 * What does not:
 * - The extended effect's switch: the cartridge tests its four kinds
 *   0x30, 0x50, 0x60 and 0x70 in a tree although only 0x60 (the pattern
 *   loop) does anything; agbcc drops the empty cases at the range's
 *   ends (16 bytes). Tried: a default first or last, merged empty cases,
 *   a statement agbcc deletes later (a self-assignment, a store to a
 *   dead local): none keeps the tests.
 *   The two-hundred-and-fifty-ninth batch read the tree: the cartridge's
 *   is a chain rooted at 0x70 (then 0x30, 0x50, 0x60), which stmt.c's
 *   balance_case_nodes cannot build from four sorted cases 0x30 to 0x70
 *   with or without its cost table (both root them at 0x50); so the
 *   original's case list or index differed. value >> 4 with cases 3 to 7
 *   roots the tree at 5 too.
 * - Mode A's portamento target, 0x1DC0 - (u16)(semitones - 1 + note - 1)
 *   * 64 - (fine >> 1): the cartridge reads the semitones with ldrsh,
 *   subtracts 1, adds the note, subtracts 1 again and truncates with
 *   lsls 16; lsrs 10. agbcc folds the two subtractions or reads the
 *   semitones with ldrh, the same wall as Driver_SetModeAPitch's in
 *   docs/attempts/sound_driver_08135CC8.c (both are probably one helper
 *   of the original). Tried: the index in a u16 or s32 local, the shift
 *   written as << 16 >> 10 (closest, kept), an inline helper with the
 *   semitones less one as its argument (worse).
 * - Registers through most of the note's set-up (the note in ip in the
 *   cartridge, r7 here).
 *
 * Reworked in the four-hundred-and-forty-fifth batch: mode A's
 * portamento target. The cartridge subtracts 1 from the semitones into
 * another register (`subs r1, r0, #1` at 0x0813800C), adds the note and
 * subtracts 1 again (0x08138018); agbcc folds the two into `subs r0, #2`
 * when they share a block. Driver_SetModeAPitch's matched spelling
 * (sound_step.c: the note in steps, a dead test after the row) keeps
 * them apart but ties the first to the load (`subs r1, #1`); the dead
 * test placed between the semitones less one and the sum gives the
 * cartridge's instructions there: the value crosses into the next
 * block, so combine cannot fold it and local-alloc does not tie it.
 * Left there: the two index constants' registers (r4 and r2 for r3
 * and r4), the target's address computed last instead of after the
 * second subtraction, 0x1DC0 in r3 instead of r7. The listing is 32
 * bytes short from the extended switch on, so lines compared by
 * address say little: 246 to 256 (85 to 82 masked); aligned by
 * difflib (scratch seqdiff.py), 53 to 49 instructions differ with the
 * registers masked and 207 to 213 without. Also tried (re445.py to
 * re445d.py): the row in steps without the test (the two folded), the
 * test after the row (tied), on the row, or after the store, its body
 * reading the note (49 to 52 masked).
 *
 * Reworked in the four-hundred-and-forty-sixth batch: the extended
 * switch's tree, the first item of "What does not", is the
 * cartridge's once all sixteen of ProTracker's kinds, 0x00 to 0xF0,
 * are listed as cases (empty but the pattern loop). Values above 127
 * turn stmt.c's cost table off, so balance_case_nodes splits the
 * sixteen by count and roots them at 0x70 (cmp r0, #112 at
 * 0x08138110), then 0x30, 0x50 and 0x60; the tests between empty
 * cases go. The two-hundred-and-fifty-ninth batch's reading held for
 * four cases only. Also taken: the pattern break's test unsigned
 * (`>= (u32)player->module->orderCount`, a bcc as the cartridge's,
 * as in sound_row.c), and the note built low byte first (one
 * instruction).
 * Now 1,272 bytes of 1,288, 246 lines by address (72 masked);
 * aligned by difflib, 39 instructions differ with the registers
 * masked (49 before) and 203 without (213). The 16 bytes left are
 * the note's register: the cartridge keeps it in ip, copied there
 * after each step, and the mask in r2 with copies. Also tried
 * (re446.py to re446d.py): fifteen kinds (without 0x00, 0x80 or
 * 0xF0) or up to 0xE0, the note in steps high byte first, or
 * declared with its high byte (40 to 43 masked).
 *
 * Read in the four-hundred-and-forty-seventh batch, no change: the
 * note's register is a chain of global allocation choices. The
 * cartridge gives the instrument r4, so the slot's +64 address (the
 * channel's instrument field) takes r7 (adds r7, r5, #0 at
 * 0x08137D64) and the note, which crosses no call, ip; the +84
 * address (vibratoOffset) then takes sl (0x08137D58). Here the
 * instrument (pseudo 24 in the -da dump) is allocated before the
 * REST constant (pseudo 32), conflicts with r0 and r1 only and takes
 * r2 in find_reg's first pass; the +64 address takes r4, the note
 * r7 and the +84 address ip. The cartridge also copies REST between
 * registers (adds r1, r2, #0 at 0x08137CFC and 0x08137D1A), which
 * this build never does. Without effect on that chain (re447.py to
 * re447d.py, 39 to 42 masked): the note and the instrument as u32,
 * s32, u8, u16 or int (40 texts); the head's reads in 30 orders and
 * spellings; the low byte in a local of its own read first, as the
 * cartridge's loads stand (6 texts); the tone portamento's test with
 * the store inside, in an else, or after a copy of the note; the
 * mask as a literal. The note as s16 (29 masked) and the copy
 * first (33) only look closer: they add a sign extension, a stack
 * slot or 4 bytes the cartridge does not have.
 *
 * Read in the four-hundred-and-sixty-first batch (scratch re461.py), no
 * change: the REST copies (adds r1, r2, #0 at 0x08137CFC and
 * 0x08137D1A) read as a mask variable set twice. Set twice to REST, cse
 * deletes the second set as redundant and the variable shares the
 * constant's register (40 masked aligned, from 39); set once, the same.
 * Between the two copies r1 also holds the +140 address (0x08137D0A),
 * so the copies may be two pseudos. The note through an inline helper
 * (three spellings), a u32 word read first, or the mask applied again
 * in the tone portamento's branch: 39 to 40.
 *
 * Reworked in the four-hundred-and-seventy-first batch (scratch
 * sweep471.py, re471b.py, re471c.py): the portamento volume case's
 * nibble is a variable of its own (`up`, in the case's block). Aligned
 * by difflib, 34 instructions differ with the registers masked (39
 * before) and 203 without (203); side by side 254 lines (246) and 73
 * masked (72); 1,284 bytes (1,272) against 1,288. The cartridge keeps
 * the three volume cases apart, each copying the effect through its own
 * low register (r1, r3, r4 at 0x08138076 to 0x0813808E), and joins only
 * their two last stores; one `high` for the three cross-jumps them whole
 * here. Of the sixteen ways to give the four `high` sites a variable of
 * their own, those that split the portamento volume case or the
 * vibrato volume case alone, possibly with the arpeggio, give 34; the
 * arpeggio alone 39; three or four split 41. The new variable's place
 * among the declarations: no effect.
 *
 * Read in the four-hundred-and-seventy-fifth and seventy-sixth batches
 * (scratch permute.py; no change kept). The tempo's product written
 * `speed * mixRate`: 33 masked aligned but 215 raw (203) and 273 lines
 * (254). With `looping` cleared before `position` as well: 1,288 bytes,
 * the cartridge's size, 33 masked and 201 raw (the swap alone: 34 and
 * 188, 234 lines); refused, since the cartridge stores the position
 * first (str at 0x08137DE2, then the strh of +0x7C): the counts fall by
 * a shift elsewhere, not because the order is the original's.
 *
 * Four-hundred-and-eighty-first batch (Transmuter): the portamento's
 * test put in a variable (`sliding = channel->portamentoOffset != 0`)
 * reaches 1,288 bytes, 34 masked and 180 raw (203). Refused: agbcc then
 * computes the boolean (`negs; orrs; cmp; blt`) where the cartridge
 * tests the field at once (`cmp r0, #0; bne` at 0x08137E14).
 *
 * Reworked in the four-hundred-and-ninety-second batch (scratch
 * try492a.py to try492d.py), with the lessons of `HighScores_Draw`.
 * Aligned by difflib, 24 instructions differ with the registers
 * masked (34 before) and 115 without (203); side by side 150 lines
 * (254) and 49 masked (73); 1,288 bytes, the cartridge's size (1,284
 * before). Three changes, each a plain statement:
 * - the low byte is read into a variable of its own and the note is
 *   built from the high byte (`note = cell[1] << 8; note |= low;`):
 *   the cartridge loads the low byte into r2 first (0x08137CEE) and
 *   moves the shifted high byte into the note's ip at once
 *   (0x08137CF4). Alone, this changed nothing in the
 *   four-hundred-and-forty-seventh batch; it counts with the next;
 * - the instrument is decremented in place (`instrument--;` then the
 *   store), as the cartridge's `subs r4, #1` at 0x08137D6C and
 *   0x08137EA2; `instrument - 1` made a second value and let the
 *   instrument out of r4;
 * - `player` is a variable of each case's own block. One for the five
 *   cases was one register for the function: 122 raw with the three
 *   cases 1, 2 and 13 apart, 115 with all five.
 * Left, all from one thing: the cartridge copies the REST constant
 * from r2 into r1 before each use (`adds r1, r2, #0` at 0x08137CFC
 * and 0x08137D1A), so the mask cannot reuse the note's r1 and goes
 * through r3 (`mov r3, ip; ands r3, r1; mov ip, r3`), and the effect
 * is read into r7 for r3. Here the constant's pseudo sits in r2 and
 * is used directly (insn 26 of the .greg dump). None below 24 among
 * 35 texts: a mask variable of four types set once, twice or
 * initialised, const or not; the note as u32, s32, u16 or s16 with
 * the low byte as u32, s32, u8 or u16; the mask or the test's
 * operands reversed; `(note | low) & REST` in one expression. A
 * variable holding REST copied into a second before each use, a
 * do-while (0) around the mask, the head or the tone portamento's
 * test: 25 to 34.
 *
 * Reworked in the four-hundred-and-ninety-third batch (scratch
 * try493a.py to try493d.py, scan493.py, probe493.c): the REST copies
 * are how agbcc loads a 16-bit constant. A constant set into an HImode
 * pseudo is reloaded through a word (`ldr r2` then `adds r1, r2, #0`;
 * in the .greg dump of src/game/car_entity.c, insns 101 and 29 for
 * its `& 0x3FFF`), and a second one nearby is copied from the
 * register that still holds the word (0x08137D1A). So the mask is a
 * 16-bit operation on a 32-bit note: `note = (u16)(note & REST);`.
 * The function's first 54 instructions are now the cartridge's (to
 * 0x08137D4C). Aligned, 21 instructions differ with the registers
 * masked (24) and 113 without (115); side by side 150 lines and 49
 * masked, unchanged; 1,296 bytes (1,288), eight too many, all after
 * the head. The same counts from `(u16)note & REST`, both operands
 * cast, or an (s16) cast; no copy at all with the note declared u16
 * and no cast (its mask is then a 32-bit one); the tone
 * portamento's test cast as well: 23. Before that reading, 89 texts
 * of a mask variable (set where the cartridge loads it, copied into
 * a second, in blocks of their own, behind do-while (0), the tone
 * portamento's block opened by a one-case switch or a while): none
 * below 24.
 * Left, from the listing: the cartridge copies the value into r2
 * before the slides' calls and tests (`adds r2, r6, #0` at
 * 0x08137F5A onwards) and the effect into r7 after the vibrato
 * offset's clear (`mov r7, r8`); the `+84` address is made in r0 and
 * kept in sl afterwards; the tone portamento's mode B arms are laid
 * out in another order.
 *
 * Reworked in the four-hundred-and-ninety-fourth batch (scratch
 * try494a.py to try494g.py, 214 texts): four readings of the
 * listing. The value is copied into a narrower variable of the case
 * in the two slides and the tone portamento (`adds r2, r6, #0` at
 * 0x08137F60, 0x08137F84 and 0x08137FB8: `u8 parameter = value;`,
 * u16 the same counts) and into a signed one in the speed case
 * (`adds r0, r6, #0` then `bgt` at 0x08138186: s16; u8 gives `bhi`).
 * Mode B's arms are written with the equal one as the `else`. The
 * three volume cases share `high` again (the case's own nibble of
 * the 492nd batch was right only while the slides had no copy). The
 * row length's product is the speed times the mix rate. Aligned, 8
 * instructions differ with the registers masked (21) and 80 without
 * (113); side by side 97 lines and 19 masked (150 and 49); 1,284
 * bytes (1,288), four too few.
 * Left: the nibble lives in r2 in the cartridge and in r1 here, in
 * the arpeggio, the vibrato and the three volume cases, which also
 * moves the `+82` address to r4 and the switch's operand to r2
 * (0x08137EEA); the head's `+84` address is made in r0 and kept in sl
 * after its store, with the effect copied to r7 (`mov r7, r8`,
 * unused); mode A's target address is made before the row's shift
 * (0x0813801A). Tried without gain: the nibble as the head's `low`
 * (20 masked), the declarations' order, the vibrato's nibbles on the
 * shared variables; mode A's target through a pointer as
 * Driver_SetModeAPitch has its pitch (11 to 17). The vibrato's depth
 * declared and set before its speed gives the cartridge's registers
 * with the two computations in the other order: 71 raw, 85 lines,
 * but one more masked, so it is not kept.
 *
 * Reworked in the four-hundred-and-ninety-fifth batch (scratch
 * try495a.py to try495e.py, 258 texts): `mov r7, r8` at 0x08137D5A
 * is a reload of the effect for a comparison that is gone: a test
 * of the effect with a dead body stood after the vibrato offset's
 * clear, as one stands in mode A. Five comparisons and five dead
 * assignments give the same code (25 texts); an empty body or a
 * comparison against NO_EFFECT gives none; before or between the
 * two stores it stays at 8. Aligned, 7 instructions
 * differ with the registers masked (8) and 80 without, unchanged;
 * side by side 92 lines and 13 masked (97 and 19); 1,284 bytes.
 * Here the reload takes r0, free because the `+84` address is made
 * straight into sl; the cartridge makes it in r0, stores through
 * it, then copies it to sl (0x08137D4C to 0x08137D58). A pointer
 * variable set after the clear, used or not for the second clear,
 * set again in mode A for the target: the same code as without it
 * (cse puts the first register back), 114 texts. Set only inside
 * the test's body, the pointer gives the cartridge's four registers
 * in the head and a stack slot, so that is not the text either.
 * The slides' copy as the shared nibble variable (the calls' third
 * argument is r2): 9 masked at best, the copy lost in mode B.
 *
 * Reworked in the five-hundred-and-first batch (scratch try501a.py to
 * try501g.py, 64 texts): mode A's portamento target is stored by the
 * statement that composes it. Aligned by difflib, 5 instructions
 * differ with the registers masked (7 before) and 77 without (80);
 * side by side 87 lines (92) and 9 masked (13); 1,284 bytes of 1,288.
 * The cartridge computes the target's address after the second
 * subtraction and before the row's truncation (adds r2, r5, #0; adds
 * r2, #148 at 0x0813801A, then lsls 16 and lsrs 10 at 0x0813801E): an
 * assignment evaluates its left side first, so the truncation and the
 * shift belong to the storing statement. Written there as a cast, the
 * folder drops the truncation under the 16-bit result (lsls r0, r0,
 * #6, ten texts); through a 16-bit variable set before, the lsls 16
 * comes before the address; as an assignment inside the expression
 * (`row = (u16)row << 6`) the folder leaves it and the case's
 * instructions are the cartridge's. An inline helper with a 16-bit
 * row computes the address last again (18 texts). Left, two places:
 * the vibrato offset's address is copied to sl after its store (mov
 * sl, r0 at 0x08137D58; here before it, through r2), and the second
 * arpeggio field's address is copied to r4 before the switch (adds r4,
 * r2, #0 at 0x08137EEA; here it stays in r2 and the switch's index
 * takes r4). A dead test that clears or reads the vibrato offset
 * again does not give the first: the store stays (1,292 bytes) or
 * the read leaves no trace (16 texts).
 *
 * Reworked in the five-hundred-and-sixth batch (scratch try506a.py to
 * try506e.py, 47 texts): the value's high nibble is a byte that the
 * three slides use as their parameter, and the vibrato's speed is that
 * nibble. The -da dumps showed why the nibble took r1 (here) and not
 * r2 (the cartridge): global.c allocates it eighth, with no preference
 * and r1 free. The slides pass their parameter as the calls' third
 * argument (r2), and once the nibble is that parameter it prefers r2;
 * as a byte, `high = value` stays a narrowing copy (adds r2, r6, #0 at
 * 0x08137F60), where a word is folded into the value. The vibrato's
 * depth then takes r1 (0x08138040). The second arpeggio field's
 * address is then copied to r4 before the switch (0x08137EEA) and the
 * jump table's padding falls into place. Aligned, 3 instructions differ
 * with the registers masked (5 before) and 32 without (77); side by
 * side 32 lines (87) and 4 masked (9); 1,288 bytes, the cartridge's
 * size. Left, one place: the vibrato offset's address made in r0 and
 * copied to sl after its store (0x08137D4C to 0x08137D58; here made
 * straight into sl through r2); the other differences are registers
 * that follow from it. A pointer variable set after the store, after
 * the dead test, or only in the note block is folded back by cse (11
 * texts, the same listing); set before the store, or in the dead
 * test's body, it is worse (10 to 18 masked). The cell's low byte and
 * the nibble as one variable moves the note out of ip (16 masked).
 *
 * The five-hundred-and-seventh batch (scratch try507b.py to
 * try507d.py, 54 texts) found why that copy is folded and kept no
 * change. The cartridge's shape is two registers: the address made in
 * r0 for the store, then copied to sl for the note block's store. A
 * pointer variable set after the store gives that copy only if cse
 * keeps the variable as its class's canonical register, and cse.c
 * (make_regs_eqv) does that only for a register referenced before the
 * path's first instruction or after its last. Here the path runs from
 * the label after the tone portamento's block to the join after the
 * note's if/else, the note block included, and the shared zero (r9 on
 * both sides, 0x08137D52) shows that the cartridge's path covers it
 * too. A dead test that ends the path (effect != 0 && effect != 15)
 * gives the copy after the store but loses the shared zero (15 masked
 * aligned). A probe with a dead initialisation of the pointer at
 * the head gives the cartridge's head exactly (adds r0, r5, #0 to mov
 * sl, r0), but the pointer then loses sl to a constant and goes to
 * the stack (10 masked aligned, a 4-byte frame); the probe is not
 * kept. No other test of the effect alone, if/else, or pointer kind
 * changes the listing.
 */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);
void Driver_SetModeAPitch(struct SoundChannel *channel);
void Driver_RecomputeStep(struct SoundChannel *channel);
void Effect_SlidePitchDown(s32 tick, struct SoundChannel *channel, u32 parameter);
void Effect_SlidePitchUp(s32 tick, struct SoundChannel *channel, u32 parameter);
void Channel_RestoreGain(struct SoundChannel *channel);
void Player2_End(void);

#define REST                0x1FF           /* the note field of a rest (section 73) */
#define NO_EFFECT           (-1)
#define AMIGA_CLOCK         0x006C3E1D
#define MODE_A_TOP          0x1DC0          /* mode A's pitch index, section 74 */
#define MAX_SPEED           31              /* above it the speed effect sets the tempo */

/* The row's effects (the cell's fifth byte). */
#define EFFECT_ARPEGGIO             0
#define EFFECT_SLIDE_UP             1
#define EFFECT_SLIDE_DOWN           2
#define EFFECT_TONE_PORTAMENTO      3
#define EFFECT_VIBRATO              4
#define EFFECT_PORTAMENTO_VOLUME    5
#define EFFECT_VIBRATO_VOLUME       6
#define EFFECT_VOLUME_SLIDE         10
#define EFFECT_POSITION_JUMP        11
#define EFFECT_SET_GAIN             12
#define EFFECT_PATTERN_BREAK        13
#define EFFECT_EXTENDED             14
#define EFFECT_SPEED                15

/* The extended effect's kinds (its value's high nibble), ProTracker's
 * sixteen; only the pattern loop does anything here. */
#define EXTENDED_FILTER             0x00
#define EXTENDED_FINE_SLIDE_UP      0x10
#define EXTENDED_FINE_SLIDE_DOWN    0x20
#define EXTENDED_GLISSANDO          0x30
#define EXTENDED_VIBRATO_WAVE       0x40
#define EXTENDED_FINE_TUNE          0x50
#define EXTENDED_PATTERN_LOOP       0x60
#define EXTENDED_TREMOLO            0x70
#define EXTENDED_PAN                0x80
#define EXTENDED_RETRIGGER          0x90
#define EXTENDED_FINE_VOLUME_UP     0xA0
#define EXTENDED_FINE_VOLUME_DOWN   0xB0
#define EXTENDED_NOTE_CUT           0xC0
#define EXTENDED_NOTE_DELAY         0xD0
#define EXTENDED_PATTERN_DELAY      0xE0
#define EXTENDED_INVERT_LOOP        0xF0

/* rom:0x137CE0 -- the row's cell (note low, note high, instrument,
 * volume column, effect, value) applied to `channel`. */
void Effect_ApplyRow(const u8 *cell, struct SoundChannel *channel)
{
    u32 instrument = cell[2];
    u32 note;
    u32 effect;
    u32 value;
    /* matching: one byte for the value's high nibble and for the slides'
     * parameter. The cartridge keeps both in r2 (lsrs r2, r6, #4 in the
     * nibble's cases, adds r2, r6, #0 at 0x08137F60 in the slides'): the
     * slides pass it as the calls' third argument, which is r2. As a
     * byte its copy from the value stays a narrowing; as a word the
     * copy is folded into the value and mode B uses r6 */
    u8 high;
    u32 low;

    /* the low byte read on its own, then the note from its high byte:
     * the cartridge loads the low byte first (0x08137CEE) and keeps
     * the note in ip from the shifted high byte on (0x08137CF4) */
    low = cell[0];
    note = cell[1] << 8;
    note |= low;
    /* matching: the mask is a 16-bit operation. The cartridge loads
     * REST into r2 and copies it into r1 before the and (0x08137CFA,
     * 0x08137CFC), and copies it from r2 again for the tone
     * portamento's test (0x08137D1A): agbcc's load of a 16-bit
     * constant, where a 32-bit mask uses the loaded register itself */
    note = (u16)(note & REST);
    effect = cell[4];
    value = cell[5];
    channel->gainMemory = cell[3];
    if ((effect & 15) == EFFECT_TONE_PORTAMENTO)
    {
        /* the note is the slide's target, not a new note */
        if (note != REST)
            channel->portamentoNote = note;
        note = REST;
        if (instrument != 0)
            channel->gain = gSoundEngine->instruments[instrument - 1].startGain;
        instrument = 0;
    }
    channel->tickEffect = NO_EFFECT;
    channel->vibratoOffset = 0;
    /* matching: a test of the effect whose body is dead. The cartridge
     * copies the effect into a low register here and compares nothing
     * (mov r7, r8 at 0x08137D5A): the reload of a comparison removed
     * after registers were handed out. Which comparison stood there,
     * and what its body set, is not known */
    if (effect != 0)
        high = 0;

    if (note != REST)
    {
        const struct SoundInstrument *record;

        if (instrument != 0)
        {
            /* decremented in place, as the cartridge's subs r4, #1
             * (0x08137D6C, and 0x08137EA2 for a rest) */
            instrument--;
            channel->effect = instrument;
            channel->gain = gSoundEngine->instruments[channel->effect].startGain;
        }
        record = &gSoundEngine->instruments[channel->effect];
        channel->sample = (const s8 *)gSoundEngine->samples[channel->effect];
        channel->end = 0;
        channel->loopEnd = 0;
        if (record->sampleBytes != 0)
            channel->end = record->sampleBytes << 12;
        channel->loopStart = record->loopStart;
        if (record->loopLength != 0)
            channel->loopEnd = record->loopLength << 12;
        channel->loopStart = record->loopStart;
        channel->fineTune = record->fineTune;
        channel->semitones = record->semitones;
        channel->pitch = note;
        channel->position = 0;
        channel->looping = 0;
        if (effect != EFFECT_TONE_PORTAMENTO)
            channel->slide = 0;
        channel->vibrato = 0;
        channel->slideMemory = 0;
        channel->vibratoOffset = 0;
        if (gSoundPlayer->mode != 0)
        {
            /* mode B: the step from the period table, or the note table */
            if (channel->portamentoOffset != 0 || channel->fineTune != 0)
            {
                s32 period = channel->portamentoOffset
                           + gSoundEngine->periodTable[channel->fineTune + note];

                period *= 2;
                if (period == 0)
                    period = 1;
                channel->step = Div(AMIGA_CLOCK, period);
                channel->step = Div(channel->step << 12, gSoundEngine->mixRate);
            }
            else
            {
                channel->step = gSoundEngine->noteTable[note];
            }
        }
        else
        {
            Driver_SetModeAPitch(channel);
            channel->portamentoTarget = 0;
        }
        if (effect != EFFECT_TONE_PORTAMENTO)
            channel->portamentoOffset = 0;
    }
    else if (instrument != 0)
    {
        /* a rest that names an instrument changes the sample only */
        instrument--;
        channel->effect = instrument;
        channel->sample = (const s8 *)gSoundEngine->samples[channel->effect];
        channel->gain = gSoundEngine->instruments[channel->effect].startGain;
        channel->looping = 0;
    }

    channel->arpeggio1 = 0;
    channel->arpeggio2 = 0;
    switch (effect)
    {
    case EFFECT_ARPEGGIO:
        high = value >> 4;
        value &= 15;
        channel->tickEffect = effect;
        channel->arpeggio1 = high << 3;
        channel->arpeggio2 = value << 3;
        break;
    case EFFECT_SLIDE_UP:
    {
        struct SoundPlayer *player;

        /* the cartridge copies r6 into r2 before the case's first store
         * (0x08137F60; 0x08137F84 and 0x08137FB8 in the next two cases) */
        high = value;
        channel->tickEffect = effect;
        player = gSoundPlayer;
        if (player->mode != 0)
        {
            channel->portamentoStep = -high;
            break;
        }
        Effect_SlidePitchUp(player->volumeTick, channel, high);
        Driver_RecomputeStep(channel);
        Channel_RestoreGain(channel);
        return;
    }
    case EFFECT_SLIDE_DOWN:
    {
        struct SoundPlayer *player;

        high = value;
        channel->tickEffect = effect;
        player = gSoundPlayer;
        if (player->mode != 0)
        {
            channel->portamentoStep = high;
            break;
        }
        Effect_SlidePitchDown(player->volumeTick, channel, high);
        Driver_RecomputeStep(channel);
        Channel_RestoreGain(channel);
        return;
    }
    case EFFECT_TONE_PORTAMENTO:
    {
        high = value;
        channel->tickEffect = effect;
        if (high != 0)
            channel->portamentoSpeed = high;
        if (gSoundPlayer->mode != 0)
        {
            if (channel->portamentoNote != channel->pitch)
            {
                if (channel->portamentoNote > channel->pitch)
                    channel->portamentoStep = -channel->portamentoSpeed;
                else
                    channel->portamentoStep = channel->portamentoSpeed;
            }
            else
            {
                channel->portamentoStep = 0;
            }
        }
        else
        {
            /* mode A: the target as Driver_SetModeAPitch composes a pitch */
            s32 note = channel->semitones - 1;
            s32 row;
            u16 index;

            /* matching: a test with a dead body between the semitones
             * less one and the sum puts them in two blocks, so neither
             * subtraction is folded into the other and the first is not
             * tied to the load (subs r1, r0, #1 at 0x0813800C, subs r0,
             * #1 at 0x08138018); which test stood there is not known */
            if (note != 0)
                index = 0;
            row = note + channel->portamentoNote - 1;
            /* matching: the target is stored by the statement that composes
             * it: the cartridge computes its address (0x0813801A) before the
             * row's truncation (lsls 16, lsrs 10 at 0x0813801E). The row is
             * set again inside the expression: as a cast alone its truncation
             * is folded into the 16-bit result's */
            channel->portamentoTarget = index = MODE_A_TOP - (row = (u16)row << 6) - (channel->fineTune >> 1);
        }
        break;
    }
    case EFFECT_VIBRATO:
    {
        /* matching: the speed is the shared nibble (r2) and the depth a
         * variable of the case's own (r1, movs r1, #15 at 0x08138040) */
        u32 depth;

        high = value >> 4;
        depth = value & 15;
        channel->tickEffect = effect;
        if (high != 0)
            channel->vibratoSpeed = high;
        if (depth != 0)
            channel->vibratoDepth = depth;
        if (high != 0 || depth != 0)
            channel->vibratoPosition = 0;
        break;
    }
    case EFFECT_PORTAMENTO_VOLUME:
        high = value >> 4;
        value &= 15;
        channel->tickEffect = effect;
        channel->volumeUp = high;
        channel->volumeDown = value;
        break;
    case EFFECT_VIBRATO_VOLUME:
        high = value >> 4;
        value &= 15;
        channel->tickEffect = effect;
        channel->volumeUp = high;
        channel->volumeDown = value;
        break;
    case EFFECT_VOLUME_SLIDE:
        high = value >> 4;
        value &= 15;
        channel->tickEffect = effect;
        channel->volumeUp = high;
        channel->volumeDown = value;
        break;
    case EFFECT_POSITION_JUMP:
    {
        struct SoundPlayer *player = gSoundPlayer;

        if (player->leaveLoop != 0)
        {
            player->row = player->patternRows;
            player->leaveLoop = 0;
        }
        else if (gSoundEngine->secondPlaying)
        {
            Player2_End();
        }
        else
        {
            player->orderIndex = value - 1;
            player->row = player->patternRows;
        }
        break;
    }
    case EFFECT_SET_GAIN:
        channel->gain = value;
        break;
    case EFFECT_PATTERN_BREAK:
    {
        struct SoundPlayer *player = gSoundPlayer;

        if (player->patternBroken == 0)
        {
            player->row = value;
            if (++player->orderIndex >= (u32)player->module->orderCount)
                player->orderIndex = 0;
            gSoundPlayer->patternBroken = 1;
        }
        break;
    }
    case EFFECT_EXTENDED:
        /* all sixteen kinds listed: the compiler balances its tree of
         * tests over the sixteen, rooted at 0x70 with 0x30, 0x50 and 0x60
         * under it, and only the tests between empty cases go (cmp r0,
         * #112 at 0x08138110 first, as the cartridge) */
        switch (value & 0xF0)
        {
        case EXTENDED_FILTER:
            break;
        case EXTENDED_FINE_SLIDE_UP:
            break;
        case EXTENDED_FINE_SLIDE_DOWN:
            break;
        case EXTENDED_GLISSANDO:
            break;
        case EXTENDED_VIBRATO_WAVE:
            break;
        case EXTENDED_FINE_TUNE:
            break;
        case EXTENDED_PATTERN_LOOP:
            if ((value & 15) == 0)
            {
                channel->loopRow = gSoundPlayer->row - 1;
            }
            else
            {
                if (channel->loopCount != 0)
                    channel->loopCount--;
                else
                    channel->loopCount = value & 15;
                if (channel->loopCount != 0)
                    gSoundPlayer->row = channel->loopRow;
            }
            break;
        case EXTENDED_TREMOLO:
            break;
        case EXTENDED_PAN:
            break;
        case EXTENDED_RETRIGGER:
            break;
        case EXTENDED_FINE_VOLUME_UP:
            break;
        case EXTENDED_FINE_VOLUME_DOWN:
            break;
        case EXTENDED_NOTE_CUT:
            break;
        case EXTENDED_NOTE_DELAY:
            break;
        case EXTENDED_PATTERN_DELAY:
            break;
        case EXTENDED_INVERT_LOOP:
            break;
        }
        break;
    case EFFECT_SPEED:
    {
        struct SoundPlayer *player = gSoundPlayer;

        if (player->tempoFixed == 0)
        {
            /* matching: a signed 16-bit copy; the cartridge copies r6
             * into r0 and branches on a signed comparison (0x08138186,
             * 0x0813818A) */
            s16 parameter = value;

            if (parameter <= MAX_SPEED)
                player->speed = parameter;
            else
                player->tempo = parameter;
            gSoundPlayer->rowDivisor = Div((gSoundPlayer->tempo * 50) << 16, 125) >> 16;
            gSoundPlayer->rowLength = Div(gSoundPlayer->speed * gSoundEngine->mixRate,
                                               gSoundPlayer->rowDivisor);
            gSoundPlayer->tickLength = Div(gSoundEngine->mixRate,
                                                gSoundPlayer->rowDivisor);
        }
        break;
    }
    }
    Channel_RestoreGain(channel);
}
