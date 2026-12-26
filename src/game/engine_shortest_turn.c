/* rom:0x143E08..0x143EB8 -- the engine layer's shortest turn from one
 * angle to another, for two angle scales: a turn of 0x4000
 * (src/game/engine_turn.c's; eleven callers in the game) and a turn of
 * 0x400000 (no caller). */
#include "global.h"
#include "fixed_math.h"

#define TURN_14             0x4000
#define TURN_22             0x400000

/* rom:0x143E08 -- the turn that brings `from` to `to`, a full turn being
 * 0x4000, between minus and plus half a turn; `to` exactly half a turn
 * ahead answers 0, half a turn behind answers half a turn.
 * matching: the first case returns at once and the others go through a
 * result variable, and the two wrapped differences are written in the
 * form agbcc turns into the cartridge's (`to - (from + TURN)` becomes
 * `(to - TURN) - from`). */
s32 Angle_ShortestTurn(s32 from, s32 to)
{
    s32 turn;

    if (to >= from && to < from + TURN_14 / 2)
        return to - from;
    if (from >= to && from < to + TURN_14 / 2)
        turn = to - from;
    else if (to > from + TURN_14 / 2)
        turn = to - (from + TURN_14);
    else if (to > from - TURN_14 / 2)
        turn = 0;
    else
        turn = to + TURN_14 - from;
    return turn;
}

/* rom:0x143E60 -- the same, a full turn being 0x400000. */
s32 Angle_ShortestTurnWide(s32 from, s32 to)
{
    s32 turn;

    if (to >= from && to < from + TURN_22 / 2)
        return to - from;
    if (from >= to && from < to + TURN_22 / 2)
        turn = to - from;
    else if (to > from + TURN_22 / 2)
        turn = to - (from + TURN_22);
    else if (to > from - TURN_22 / 2)
        turn = 0;
    else
        turn = to + TURN_22 - from;
    return turn;
}
