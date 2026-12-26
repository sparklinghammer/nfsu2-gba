/* rom:0x113144..0x1134BC -- the event slots set up from the rows of
 * draws, and two neighbouring places of a row of draws picked at random
 * for them. The draws' packing, src/game/event_prizes.c, follows. Readings
 * by the code.
 *
 * EventSlots_SetUp marks the current event's two draws taken; then slot 1
 * gets a pair of neighbouring places of the same mode (Draws_PickPair,
 * apart), and with draws of kind 1 slots 2 to 4 get a pair from each of
 * the next three modes ((mode + 1 + j) % 4): five slots in use, else two.
 * The state is then kept (Underground_KeepState). In the branch for draws
 * of kind 0 the cartridge clears bit 12 of the context's +0xF1, slot 21's:
 * written as eventSlots[i] with i left at 21 by the loop before, where
 * slot 1 was surely meant; it is reproduced.
 *
 * EventSlots_SetUp matched in the four-hundred-and-ninth batch, an attempt
 * since the ninety-eighth (docs/NFSU2_DECOMPILATION.md). What the
 * cartridge's code asked for:
 * - In the loop each slot's mode is written through
 *   eventSlotHalfwords[j + 2][2], the slots seen as halfwords, and the
 *   other three fields through eventSlots[j + 2]. agbcc's expr.c builds
 *   the address of an element of an array with a variable index as the
 *   field's constant offset first, then the index's offset (context + 76,
 *   then + 8 * (j + 2): adds r3, #76; add r3, r8), only when the element
 *   is aligned like the store (two bytes for a halfword). A structure is
 *   aligned to four bytes (STRUCTURE_SIZE_BOUNDARY), so through
 *   eventSlots the address is the slot's, plus 76, shared with the
 *   other fields.
 * - The next mode is written out twice, in the call and in the store,
 *   not put in a variable first: a variable assigned before the call is
 *   the division's own register (r6) for the whole loop, where the
 *   cartridge keeps the value on the stack (str to sp+32, ldrh back for
 *   the store, a 36-byte frame).
 * - The first slot's mode is kept in mode, a u16 on the stack (sp+28),
 *   and the loop goes from 0 to 2.
 *
 * Draws_PickPair: a place is drawn (Random2_Below over the list's length) until its draw
 * is not taken (taken[], one signed byte a draw); with apart set, it must
 * also be away from the row's end (below end - 4 near the list's end,
 * else more than 3 places from it). Then the place before it, or failing
 * that the one after it, is taken with it: pair[0] the neighbour, pair[1]
 * the place, both draws marked taken. When neither neighbour is free
 * another place is drawn.
 *
 * Draws_PickPair matched in the three-hundred-and-eighty-first batch
 * (docs/NFSU2_DECOMPILATION.md). What the cartridge's code asked for:
 * - The draw and its refusals are a loop of their own, and `done` is
 *   tested only after the second neighbour.
 * - Both ranges set `far` in each arm; the loop's own test then sends
 *   the refused place back (bgt to the accepted place, b to the top).
 * - The two marks are stored from one variable: the 1 is loaded once and
 *   kept in its register for both stores.
 * - The place before is put in a variable of a byte before the context
 *   is read; the place after is computed in the index. Both are written
 *   untruncated to pair.
 * - RowEndOf returns nothing when the row has no end mark, as the
 *   cartridge (r4 is then whatever it held). */
#include "global.h"
#include "career.h"
#include "fixed_math.h"

void Draws_PickPair(u8 row, s8 *taken, u8 *pair, u8 apart);

/* rom:0x113144 -- the event slots set up from the rows of draws. */
void EventSlots_SetUp(void)
{
    u8 pair[2];
    s8 taken[21];
    u16 mode;
    s32 i;
    s32 j;

    for (i = 0; i < 21; i++)
        taken[i] = 0;
    taken[gContext->draws[(u8)gContext->gameMode][gContext->drawLast]] = 1;
    taken[gContext->draws[(u8)gContext->gameMode][gContext->drawNext]] = 1;
    if (gContext->drawKind == 1)
    {
        mode = gContext->gameMode;
        Draws_PickPair(gContext->gameMode, taken, pair, 1);
        gContext->eventSlots[1].drawLast = pair[0];
        gContext->eventSlots[1].drawNext = pair[1];
        gContext->eventSlots[1].mode = mode;
        gContext->eventSlots[1].keepWon = 0;
        for (j = 0; j <= 2; j++)
        {
            Draws_PickPair((mode + j + 1) % 4, taken, pair, 0);
            gContext->eventSlots[j + 2].drawLast = pair[0];
            gContext->eventSlots[j + 2].drawNext = pair[1];
            gContext->eventSlotHalfwords[j + 2][2] = (mode + j + 1) % 4;
            gContext->eventSlots[j + 2].keepWon = 0;
        }
        gContext->eventSlotCount = 5;
    }
    else
    {
        Draws_PickPair(0, taken, pair, 1);
        gContext->eventSlots[1].drawLast = pair[0];
        gContext->eventSlots[1].drawNext = pair[1];
        gContext->eventSlots[1].mode = 0;
        /* the cartridge clears keepWon of slot 21 here (+0xF1): i is still
         * 21 after the loop that cleared taken[], slot 1 was meant */
        gContext->eventSlots[i].keepWon = 0;
        gContext->eventSlotCount = 2;
    }
    Underground_KeepState();
}

/* The first place of a row of draws that holds DRAW_END. */
static inline s32 RowEndOf(u8 row)
{
    s32 i;

    for (i = 0; i < gContext->drawCount; i++)
        if (gContext->draws[row][i] == DRAW_END)
            return i;
}

/* rom:0x11332C -- two neighbouring places of a row of draws, picked at
 * random among those whose draws are not taken yet, written into pair
 * and marked taken. */
void Draws_PickPair(u8 row, s8 *taken, u8 *pair, u8 apart)
{
    u8 last;
    u8 place;
    bool32 far;
    bool32 done;
    u8 before;                  /* the place before, as an index */

    last = RowEndOf(row);
    done = FALSE;
    do
    {
        for (;;)
        {
            place = Random2_Below(gContext->drawCount);
            if (taken[gContext->draws[row][place]] == 1)
                continue;
            if (apart)
            {
                if (last >= gContext->drawCount - 5)
                {
                    if (place < last - 4)
                        far = TRUE;
                    else
                        far = FALSE;
                }
                else if (place < last - 3 || place > last + 3)
                    far = TRUE;
                else
                    far = FALSE;        /* matching: set, not `continue` */
            }
            else
                far = TRUE;
            if (far)
                break;
        }
        if (place != 0)
        {
            before = place - 1;
            if (taken[gContext->draws[row][before]] != 1)
            {
                pair[0] = place - 1;
                pair[1] = place;
                {
                    s8 mark = 1;    /* matching: one variable for the two marks */

                    taken[gContext->draws[row][place]] = mark;
                    taken[gContext->draws[row][before]] = mark;
                }
                return;
            }
        }
        if (place < gContext->drawCount - 1 && taken[gContext->draws[row][(u8)(place + 1)]] != 1)
        {
            pair[0] = place + 1;
            pair[1] = place;
            {
                s8 mark = 1;

                taken[gContext->draws[row][place]] = mark;
                taken[gContext->draws[row][(u8)(place + 1)]] = mark;
            }
            done = TRUE;
        }
    }
    while (!done);
}
