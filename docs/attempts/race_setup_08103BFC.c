/* NOT MATCHED. An attempt at Race_SetUpCars (rom:0x103BFC, 712 bytes), a
 * race's four cars set up; kept so that the next try starts from it. Not
 * part of the build. Tried on 2026-11-17 (forty-seventh batch,
 * docs/NFSU2_DECOMPILATION.md).
 *
 * What matches: the calls and their order, the paint loader as an inline
 * copy of car_effects.c's Palette_LoadPlayerPaints, the slots indexed through a local
 * read once before the loop (slots[i].field; walked as a pointer since the
 * four-hundred-and-fifty-seventh batch), the empty slot handled in an
 * else at the end of the body. What does not: the loop's induction
 * pointers. The cartridge keeps one pointer a group of fields (+0x0A for
 * the flags, mesh and page; +0x48 for the type, spoiler, +0x70 and the
 * atlas; +0x89 for the car, twice), 0x03005820 + i and 0x03006168 + i, and
 * leaves the race's group and the world on the stack; agbcc combines the
 * fields on fewer pointers and keeps group - 1 as an induction variable
 * in r8. Tried without effect: the counter's type and bound, the order of
 * the locals, three spellings of the opponent's index.
 *
 * The -da dumps (2026-11-17, fifty-first batch): the loop is 245
 * instructions; the loop pass weighs some forty moves and a dozen
 * induction variables, among them group - 1 (moved out, life 62) and the
 * slot's field addresses. Which source shape makes the cartridge's choice
 * was not found in the time given; the attempts that matched since
 * (a clamp written and overridden, a sum of integers) suggest looking for
 * code the cartridge keeps that this spelling lets agbcc drop.
 *
 * Read in the four-hundred-and-eighth batch: the cartridge walks five
 * pointers into the slot, one a field's address: +0x00 (the empty slot's
 * status only), +0x0A (the flags, the mesh at 44 and the page at 62 from
 * it), +0x48 (the atlas, the type, the spoiler, the scale) and +0x89
 * twice (the car written through ip, read for the results through r4);
 * group stays on the stack and the record is worked out at its use. A
 * halfword reaches 62 bytes from its base in Thumb, a word 124, a byte
 * 31, and loop.c keeps the base that absorbs the most fields. Here +0x00
 * takes the flags and the mesh. Without reaching it: the record written
 * three ways or through a pointer (169 to 177), world->entities[i]
 * without the local (251), group declared last, the type as a ternary
 * (170), the empty slot's stores in other orders (165 to 169) or that
 * slot first (227).
 *
 * Read in the four-hundred-and-twentieth batch (169 lines to 156, 718
 * bytes of 712): the cartridge works out the atlas's (+0x84) and the car's
 * (+0x89) addresses from the slot at the head of every turn (0x08103CAC,
 * before the first test) and keeps them in r2 and r4; loop.c here made
 * +0x84 an induction pointer of its own. Two pointers at the loop's head
 * (below) give 156 lines; either alone, 158 or 164; a pointer to the whole
 * slot there, 186 to 239. The record stays an induction variable here:
 * the RTL reaching loop.c works out i - 1, then adds group (insns 900 and
 * 901 of the -da dump before this change), and loop.c reduces it, while the cartridge loads
 * group from the stack, subtracts 1 and adds i at the use (0x08103E34);
 * declaring the record at the function's scope changes nothing. The type set to 0 before the scale (the
 * cartridge's movs r1, #0 at 0x08103E5A) and 41 for an opponent: 163
 * alone, 159 with the pointers.
 *
 * Reworked in the four-hundred-and-fifty-fourth batch (scratch re454.py
 * to re454e.py, with the -da dumps): 156 lines to 145 and 718 bytes to
 * 712, the cartridge's size; aligned, 50 of the cartridge's instructions
 * differ with the registers masked instead of 59. Two changes:
 * - the record in two statements, record = group - 1; record += i;.
 *   Written as one expression, fold makes it (i - 1) + group, a general
 *   induction variable that loop.c's first pass reduces to a register
 *   of its own (insn 906 of the dump). With group - 1 a value set in
 *   the loop, the sum is not one: group stays on the stack and the
 *   record is worked out at its use, as on the cartridge (ldr r1, [sp,
 *   #16]; subs r1, #1; add r1, r9 at 0x08103E34). Every order of the
 *   one expression, and a do-while, keep the reduction (156 or 172);
 * - no pointer to the car's byte. A byte store reaches 31 bytes from its
 *   base, so each write of slots[i].car works out its own address of
 *   +0x89, and loop.c records one induction variable at each; its
 *   combine_givs makes them a base of their own, the cartridge's ip,
 *   and the +0x48 base then takes the scale, the atlas, the type and
 *   the spoiler (+40, +60, +6, +28) as on the cartridge. With the
 *   pointer, cse puts its register in every access, those variables are
 *   gone, and the scale's store (+0x70) gathers the car's accesses at
 *   offset 25.
 * Left: world kept in sl instead of on the stack (a 16-byte frame for
 * 20); gRaceResults + i not a pointer of its own (the cartridge's sl);
 * SLOT_PAGE's constant moved out of the loop into r9; the player's and
 * the opponent's type stores through the slot's base plus 78 (loop.c
 * leaves the tail's slot address, shared by both arms, as it is); the
 * car read at the head through r4. Without effect or worse: the car's
 * writes and reads through the pointer or the slot (8 spellings, 156 to
 * 164), the results' index written i + 12, from gRaceResults + 12 or
 * from gRaceResults + i (140 to 145 lines, the same aligned), the type
 * as a conditional (134 lines, 702 bytes, 67 aligned) or its test
 * reversed (142, 69 aligned).
 *
 * Reworked in the four-hundred-and-fifty-fifth batch (scratch re455.py to
 * re455c.py, with the -da dumps): 145 lines to 130, 712 bytes to 710;
 * aligned, 45 of the cartridge's instructions differ with the registers
 * masked instead of 50. The results' array is read and written through
 * a pointer set before the loop (results = gRaceResults). Through the
 * global, its address is loaded from the literal pool inside the loop,
 * and loop.c leaves that load where it is (its .loop dump: savings 2,
 * life 3, not desirable), so gRaceResults + i is no induction variable
 * and the address is worked out at each use. Through the pointer, the
 * sum is one and is reduced to a pointer of its own, the cartridge's sl
 * (ldrb r0, [r1, #12] at 0x08103CC6, strb at 0x08103E66), and world
 * goes back to the stack (ldr r0, [sp, #0] at 0x08103C8C).
 * Left: the constant 2 of flags |= SLOT_PAGE is moved out of the loop
 * into sl (savings 4, life 4), so the results' pointer is spilled to
 * sp+20 (a 24-byte frame for 20), where the cartridge loads the 2 at
 * each use; the type stores through the slot's base plus 78; the car read at the head
 * through r4. Without effect: flags |= written as an assignment, with a
 * cast, an unsigned SLOT_PAGE (130 lines each), flags as s16 (131). Worse
 * or not nearer: the pointer initialised at its declaration (135), the
 * mesh as a conditional (122 lines but 718 bytes and 47 aligned) or
 * through a model pointer (154), a head pointer to the type (130 lines,
 * 700 bytes, the cartridge's side unchanged at 45) or to the car for the
 * results (132, 53 aligned).
 *
 * Reworked in the four-hundred-and-fifty-sixth batch (scratch re456.py to
 * re456h.py, with the -da dumps): 130 lines to 116, 710 bytes to 702;
 * aligned, 37 of the cartridge's instructions differ with the registers
 * masked instead of 45. The opponents' two arms set SLOT_PAGE through a
 * word (flags = slots[i].flags; flags |= SLOT_PAGE; then the store), the
 * player's two as before. loop.c's combine_movables joins a constant to
 * an earlier one only when the earlier one's mode is at least as wide:
 * four halfword 2s made one movable (savings 4, life 4), moved in a loop
 * of 239 instructions; split into the player's two (HImode, first) and
 * the opponents' two (SImode), neither is worth moving, the 2 is loaded
 * at each use (movs r1, #2 at 0x08103E54) and the results' pointer is
 * no longer spilled: a 20-byte frame, as on the cartridge. With the opponents'
 * arms alike, cross-jumping joins the link-mode arm to the record's at
 * the page's load, as the cartridge does (b.n 0x08103E4E at 0x08103E2E).
 * Casts (u32 or s32, on either operand), a word initialised with the or,
 * or the 2 in a word variable leave the or in HImode: the front end
 * shortens a bitwise or of two narrow operands, and the conversion to
 * the halfword field narrows it again.
 * Left: the player's arms load the 2 into r1, and cross-jumping takes
 * their or into the opponents' tail, where the cartridge loads it into
 * r2 (0x08103D10, 0x08103D78) and joins only at the store (b.n
 * 0x08103E58): four instructions, 702 bytes of 712. Also left: the head's
 * atlas and car addresses (r2, r4) and the bases. Other sets of word-wide
 * sites: the record's alone 121 lines (37 aligned, the link-mode arm
 * joining at the or only), the others 119 to 133, some with the 2 moved
 * again; flags as s16 in the player's arms gives r2 but reads with
 * ldrsh (115 lines). The page and flags shared after the opponents'
 * test (re456.py): 121 to 207 lines, 61 aligned or worse.
 *
 * Reworked in the four-hundred-and-fifty-seventh batch (scratch re457.py
 * to re457f.py, with the -da dumps): aligned, 25 of the cartridge's
 * instructions differ with the registers masked instead of 37, 712 bytes
 * (the cartridge's size; 107 lines by the line count, which the shifted
 * pool entries weigh). The slot and the results are walked as pointers
 * stepped with the counter (slot++, results++, i++), the slot's set
 * first in the for. The cartridge steps r6 by 164 after the three bases
 * of the slot (0x08103E9A) and sl by 1 before the counter's group: the
 * slot is a basic induction variable, not slots + i * 164. With
 * slots[i], loop.c made the type's stores a base plus 78; through slot,
 * the +0x48 base takes them as on the cartridge (strh r1, [r5, #6]).
 * Indexed by the counter, results + i was shared by cse between the
 * head's read and the tail's write, a giv register living 215 insns that
 * loop.c could not replace: copied from the reduced pointer each turn and
 * spilled (a 24-byte frame). Walked, both accesses use the pointer and
 * the frame is 20 bytes. The increments in the order slot, results,
 * counter give the cartridge's order at the loop's end; group declared
 * after dressed gives its stack slots (sp+16 and sp+12).
 * Left: the slot in r8 and the opponents' table in r7 where the
 * cartridge has r6 and r8 (global allocation); the atlas's store folded
 * into the +0x48 base instead of a head pointer in r2 (a non-replaceable
 * giv is still derived from: its use is a giv address unless it
 * cannot derive; declaring the pointer at the function's scope or
 * setting it before the loop changes nothing); the player's 2 in r1.
 * Worse: the slot walked with the results indexed (i + 12, a sum, either
 * order of the increments: 91 to 94 lines, 32 aligned, a 24-byte frame);
 * a head pointer to the car (125 to 127 lines, 54 to 56 aligned); no
 * head pointer to the atlas (137 lines, 32 aligned, 360 instructions).
 *
 * Read in the four-hundred-and-fifty-eighth batch (scratch re458.py and
 * re458b.py, with the -da dumps; no change kept). The car's head address
 * here (r2, the cartridge's r4) is made by loop.c's second pass: the
 * first reduces the +0x89 accesses to a register stepped by 164, and the
 * second finds that register a giv of the slot and works it out at the
 * head (its .loop dump: "initial value is giv of biv 28", "move after
 * insn 1117"). The atlas never gets that far: in the first pass its
 * pointer's benefit, 2, less the add's cost is 0 ("not worth while"),
 * and combine_givs gives both +0x84 stores to the +0x48 base (52 points
 * against the pointer's 38). Tried, none nearer: the pointer set after
 * the onlyPlayer test or in the non-empty block (356 instructions), in
 * the player's branch (360), the NULL store through it (unchanged), or
 * from the counter (&world->entities[i].atlas, &slots[i].atlas: 366 and
 * 368 instructions; the first pass sees no multiply in i * 164, and the
 * second works it out with muls). With the atlas folded, the car's head
 * address takes r2, which pushes the player's 2 into r1.
 *
 * Read in the four-hundred-and-fifty-ninth batch (scratch re459.py to
 * re459d.py; not kept, see the end of this paragraph): with the atlas
 * pointer set twice in the turn, at its head and, dead, at its end, it
 * is no giv, since loop.c (strength_reduce) records one only for
 * a register set once, so the pointer is no longer folded or reduced: it
 * is worked out at the head as the cartridge does (r2 = r6 + 132, then
 * r4 = r6 + 137 for the car, 0x08103CAC), and the register allocation
 * follows: the slot in r6, sOpponents in r8, the player's cars in r7.
 * Aligned differences 25 to 12 (raw 85 to 32), 345 instructions
 * against the cartridge's 347. The second assignment at the end of the
 * turn or last in the empty arm gives the same; first in the empty arm
 * 12 aligned but raw 39 and a 28-byte frame; after the scale store 13;
 * in the onlyPlayer test's continue 24; the same value again in the
 * non-empty block changes nothing (cse deletes it); *atlas++ = gAtlasBlock
 * gives the same as the end of the turn. Still different: the NULL store
 * goes through the pointer (cse follows the onlyPlayer test's jump around
 * the gPlayerIndex block and knows atlas = slot + 132; the cartridge
 * keeps it on the +0x48 base, 0x08103CD0); a 24-byte frame (the
 * gPlayerIndex value spilled, its slot never used); the flags clear
 * leaves a halfword 0 (movs r1, #0) shared with the player's
 * flags |= SLOT_PAGE, so the player's 2 goes to r1 and the arms' orrs
 * are cross-jumped; the loop's set-up order. No spelling of the clear
 * changes it (a cast, 0xFFF7, an assignment, an unsigned or s16 mask;
 * through a word: 18 aligned).
 * Not kept: the owner did not admit that dead assignment (proved by
 * the compiler's rule and the cartridge's head, not by a reload), so
 * this file keeps the single assignment and its 25 aligned differences;
 * a second assignment that is live is still to be found.
 *
 * Read in the four-hundred-and-seventy-fifth batch (scratch rs475.py,
 * permute.py, declorder.py; no change kept). A live second assignment:
 * the atlas pointer walked with the slot in the for's clauses (set
 * before the loop and again after slot++): 34 masked aligned and 736
 * bytes in four orders of the clauses, 28 and 744 bytes from slot[1];
 * it becomes an induction variable of its own. The declarations' order
 * (every move and swap, with the comments between them kept in place):
 * 25 throughout. The permuter's 18 single rewrites: 25 throughout.
 *
 * Four-hundred-and-seventy-seventh batch (Transmuter, then its hunks
 * judged one by one): the empty slot's status cleared inside a
 * `do { } while (0)`, the shape of a statement macro. Without it
 * loop.c makes the store a giv of the flags' `+0x0A` base; inside it
 * the store goes through the slot's own pointer as on the cartridge
 * (`strh r0, [r6, #8]` at 0x08103E8C). 13 masked aligned (25), 55 raw
 * (85), 71 lines side by side (107), 702 bytes (712 before, the
 * cartridge's size: ten bytes now short).
 *
 * Four-hundred-and-ninety-first batch (scratch try491a.py; no change
 * kept), with the lessons of `HighScores_Draw`: a variable's scope and
 * do-while (0) barriers. The opponents' word of flags as one variable
 * of the loop's body or of the function: 16 masked, 62 raw, 698 bytes
 * (the same object for both scopes); with the player's two arms
 * through it as well: 36. A do-while (0) around the atlas's store
 * (through the pointer or `slot->atlas`): 20 and 19 masked, and the
 * store stays on the `+0x48` base (`str r0, [r5, #60]`), so the
 * barrier does not stop loop.c here as it did for the status; around
 * the pointer's declaration: the same object as this text; around the
 * NULL store, the flags' clear or both: 23, 26 and 33. Pairs of these:
 * 18 to 39. The head pointer `r2 = slot + 132` (0x08103CAC) is still
 * what is missing; every register difference follows from it.
 *
 * Read in the five-hundred-and-fifth batch (scratch try505a.py and
 * try505b.py, 14 texts, with the -da dumps; no change kept). The
 * first loop pass records the pointer (insn 167 of the dump) as a giv
 * of the slot, benefit 2, life 107. combine_givs sorts the givs by
 * their total benefit: the +0x48 base (52) and the car's base (50)
 * come before the pointer (38) and take its two +0x84 stores and the
 * car's bytes. Left with its own 2, less the add's cost, the pointer
 * is "not worth while" and its one store is already on the +0x48
 * base. The cartridge's head address (r2 = r6 + 132) has the shape the
 * second pass gives a register the first pass reduced, as the car's
 * r4 ("initial value is giv of biv 28"): in the original, the first
 * pass reduced the store's address to a register of its own while the
 * NULL store went to the +0x48 base. What lets the store escape that
 * base is not found. The same listing (13 masked aligned, 702 bytes):
 * the NULL store through the pointer, the two stores swapped between
 * the pointer and the slot, the pointer at the function's scope (set
 * before the loop as well, or read after it), a u32 pointer, the
 * address as bytes, the set in a block of its own. Worse: the pointer
 * set in the non-empty block (32 masked, 728 bytes), in the player's
 * arm or no pointer (32, 744), after the onlyPlayer test (34, 736),
 * the set and the store each in a do-while (0) (20, 716).
 *
 * To try it: put the file back as src/game/race_setup.c (it then covers
 * 0x103BFC..0x103EC4) and run scripts/match_functions.py. */
#include "global.h"

/* An opponent of the table at rom:0x77C750. */
struct Opponent
{
    u16 page;                   /* +0x00: its page, a raw asset */
    u16 mesh;                   /* +0x02: its mesh number */
    u16 car;                    /* +0x04: the car it drives as */
    u16 unknown_06;
    u32 unknown_08;
};

/* A car's slot in the world's entity array, as far as this file reads it. */
struct CarSlot
{
    u8 unknown_00[0x08];
    u16 status;                 /* +0x08: entities.c's status */
    u16 flags;                  /* +0x0A: bit 1 an opponent's page, bit 3 the player's own atlas */
    u8 unknown_0C[0x36 - 0x0C];
    u16 mesh;                   /* +0x36 */
    u8 unknown_38[0x48 - 0x38];
    u16 page;                   /* +0x48: the atlas or page it wears */
    u8 unknown_4A[0x4E - 0x4A];
    u16 type;                   /* +0x4E: picks its routine (entities.c) */
    u8 unknown_50[0x64 - 0x50];
    u16 spoiler;                /* +0x64: the spoiler's mesh, 0 for none */
    u8 unknown_66[0x70 - 0x66];
    u16 scale;                  /* +0x70: its picture's size on the ground, 1600 for a car
                                   (the renderer) */
    u8 unknown_72[0x84 - 0x72];
    void *atlas;                /* +0x84: the player's atlas block */
    u8 unknown_88;
    u8 car;                     /* +0x89 */
    u8 unknown_8A[0xA4 - 0x8A];
};

struct RaceWorld
{
    u8 unknown_00[0x3C];
    struct CarSlot *entities;   /* +0x3C */
};

/* A car of the cars' table (0x087848A0), 0x4C bytes (car_effects.c). */
struct CarModel
{
    u8 unknown_00[0x0A];
    s16 paintRow;               /* +0x0A: its first row of paints, in 256-colour blocks */
    u16 mesh;                   /* +0x0C: its mesh */
    u16 dressedMesh;            /* +0x0E: its mesh with a front bumper */
    u8 unknown_10[0x4C - 0x10];
};

extern const struct Opponent sOpponents[];
extern const struct CarModel sCarModels[];
extern const u16 sPaintColours[];           /* the paints' colours */
extern s8 gPlayerCars[];                    /* one car a player */
extern s8 gPlayerPaints[];                  /* one paint a player */
extern u8 gRaceResults[];                   /* one car a slot; +12, 0xFF for an empty slot */
extern u32 gFrameCount;                     /* the race's random seed */
extern s32 gLinkMode;                       /* 2 in a link race */
extern s32 gPlayerIndex;                    /* the player's index */
extern s32 gLinkCarChoice;                  /* the car the link's car list set */
extern s32 gGarageCar;                      /* the car in the garage */
extern void *gAtlasBlock;                   /* the atlas's block */

void Random_Seed(u32 seed);
u32 Random_Next(void);
bool32 Race_IsLinked(void);
s32 Car_SetUp(struct RaceWorld *world, s32 player);
void Palette_CopyToShadow(s32 first, const u16 *colours, s32 count);
void Garage_LoadNeons(void *car);

#define PAINT_FIRST     0xD0
#define PLAYERS         1
#define SLOTS           4
#define GROUPS          6
#define EMPTY_SLOT      0xFF
#define SLOT_PAGE       0x02
#define SLOT_ATLAS      0x08
#define TYPE_EMPTY      14
#define TYPE_PLAYER     0
#define TYPE_OPPONENT   41
#define SPOILER_FIRST   0x2A
#define SPOILER         4           /* the profile's byte for the spoiler */

/* Each player's paint put in the palette's shadow: car_effects.c's
 * Palette_LoadPlayerPaints, inlined. */
static inline void LoadPaints(void)
{
    s32 i;

    for (i = 0; i < PLAYERS; i++)
        Palette_CopyToShadow(PAINT_FIRST + i * 16,
                     &sPaintColours[(sCarModels[gPlayerCars[i]].paintRow << 8)
                                        + (gPlayerPaints[i] << 4)], 16);
}

/* rom:0x103BFC -- the race's cars set up in world's first four slots: the
 * player's car dressed and its atlas worn, the opponents a run of three
 * records picked at random. With onlyPlayer set, the player's slot alone;
 * with linkCar set, the player wears the link's car. */
void Race_SetUpCars(struct RaceWorld *world, s32 unused, bool32 onlyPlayer, bool32 linkCar)
{
    /* in this order: the cartridge keeps group at sp+16 (0x08103C24),
       dressed at sp+12 */
    s32 dressed;
    s32 group;
    struct CarSlot *slot;
    /* walked with the slot: the cartridge's sl, stepped by 1 after the
       slot's pointers (0x08103E9E) */
    u8 *results;
    s32 i;

    Random_Seed(gFrameCount);
    group = Random_Next() % GROUPS * 3;
    if (Race_IsLinked() || gLinkMode)
        dressed = FALSE;
    else
        dressed = Car_SetUp(world, 0);
    LoadPaints();
    for (slot = world->entities, i = 0, results = gRaceResults; i < SLOTS;
         slot++, results++, i++)
    {
        /* the cartridge works out the atlas's address, and the car's (r4),
           from the slot at the head of every turn (0x08103CAC), before
           any test; here loop.c folds this pointer's store into the
           +0x48 base, and a pointer to the car takes the car's own base
           away (see the header) */
        void **atlas = &slot->atlas;

        if (onlyPlayer && i != gPlayerIndex)
            continue;
        if (results[SLOTS * 3] != EMPTY_SLOT)
        {
            slot->atlas = NULL;
            slot->flags &= ~SLOT_ATLAS;
            if (i == gPlayerIndex)
            {
                if (linkCar)
                {
                    slot->car = sOpponents[gLinkCarChoice].car;
                    slot->mesh = sOpponents[gLinkCarChoice].mesh;
                    slot->page = sOpponents[gLinkCarChoice].page;
                    slot->flags |= SLOT_PAGE;
                }
                else if (gLinkMode)
                {
                    slot->car = sOpponents[gPlayerCars[i]].car;
                    slot->mesh = sOpponents[gPlayerCars[i]].mesh;
                    slot->page = sOpponents[gPlayerCars[i]].page;
                    slot->flags |= SLOT_PAGE;
                }
                else
                {
                    slot->car = gPlayerCars[0];
                    *atlas = gAtlasBlock;
                    slot->flags |= SLOT_ATLAS;
                    if (dressed)
                        slot->mesh = sCarModels[slot->car].dressedMesh;
                    else
                        slot->mesh = sCarModels[slot->car].mesh;
                    if (gCarProfiles[gGarageCar].partLevels[SPOILER - 1])
                        slot->spoiler = gCarProfiles[gGarageCar].partLevels[SPOILER - 1] + SPOILER_FIRST;
                }
            }
            else if (gLinkMode)
            {
                /* the opponents' flags go through a word, here and in
                   the record's arm (see the header) */
                u32 flags;

                slot->car = sOpponents[gPlayerCars[i]].car;
                slot->mesh = sOpponents[gPlayerCars[i]].mesh;
                slot->page = sOpponents[gPlayerCars[i]].page;
                flags = slot->flags;
                flags |= SLOT_PAGE;
                slot->flags = flags;
            }
            else
            {
                /* two statements: as one, the sum is an induction variable
                   loop.c reduces, where the cartridge works it out here
                   from group on the stack (0x08103E34) */
                s32 record = group - 1;
                u32 flags;

                record += i;

                gPlayerCars[i] = record;
                slot->car = sOpponents[record].car;
                slot->mesh = sOpponents[record].mesh;
                slot->page = sOpponents[record].page;
                flags = slot->flags;
                flags |= SLOT_PAGE;
                slot->flags = flags;
            }
            slot->scale = 1600;
            *results = slot->car;
            if (i == gPlayerIndex || gLinkMode)
                slot->type = TYPE_PLAYER;
            else
                slot->type = TYPE_OPPONENT;
        }
        else
        {
            slot->flags = 0;
            /* matching: the status cleared in a do-while (0), the shape of a
               statement macro: the cartridge writes it through the slot's
               own pointer (strh r0, [r6, #8] at 0x08103E8C), and without the
               loop notes loop.c folds the store into the flags' +0x0A base */
            do {
                slot->status = 0;
            } while (0);
            slot->type = TYPE_EMPTY;
        }
    }
    Garage_LoadNeons(world);
}
