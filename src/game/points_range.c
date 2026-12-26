/* rom:0x12938C..0x129454 -- whether two moving points come within a range
 * of each other (Points_MeetInRange). The first point moves from a to b,
 * the second from c to d. Seen from the first, the second starts at
 * `start` (a - c) and ends at `end` (b - d), moving by `move`. When it is
 * already moving away at its start (start . move > 0) they do not meet.
 * When it is still closing at its end (end . move < 0) the end is the
 * nearest place and its distance is tested. Otherwise the nearest place
 * is the end taken back along the move by the end's projection on it
 * (two divisions by the move's length, Math_SquareRoot), and that
 * place's distance is tested. The range is given squared, on the stack.
 * A move of no length does not meet.
 *
 * Matched in the three-hundred-and-sixtieth batch
 * (docs/NFSU2_DECOMPILATION.md). The three vectors are two-word
 * structures: agbcc holds each in a pair of registers or in eight bytes
 * of the frame, and only `start` gets a pair (r6 and r7) beside the
 * projection (r5) and the length (r4), so `end` and `move` are read from
 * the frame at each use. The nearest place is written into `start`, as
 * the cartridge's registers show.
 *
 * Nothing calls it by `bl`; body_walls.c is before it and body_math.c
 * after it. */
#include "global.h"
#include "fixed_math.h"

/* A point of the plane. */
struct Point
{
    s32 x, y;
};

/* rom:0x12938C -- whether two moving points come within the range of each
 * other: a and b the first point's start and end, c and d the second's;
 * range2 the range squared. */
bool32 Points_MeetInRange(const struct Point *a, const struct Point *b, const struct Point *c,
                          const struct Point *d, s32 range2)
{
    struct Point end;
    struct Point move;
    struct Point start;
    s32 along;
    s32 length;
    s32 length2;

    start.x = a->x - c->x;
    start.y = a->y - c->y;
    end.x = b->x - d->x;
    end.y = b->y - d->y;
    move.x = end.x - start.x;
    move.y = end.y - start.y;
    if (start.x * move.x + start.y * move.y > 0)
        return FALSE;
    along = end.x * move.x + end.y * move.y;
    if (along < 0)
        return end.x * end.x + end.y * end.y < range2;
    length2 = move.x * move.x + move.y * move.y;
    if (length2 == 0)
        return FALSE;
    length = Math_SquareRoot(length2);
    along /= length;
    start.x = end.x - along * move.x / length;
    start.y = end.y - along * move.y / length;
    return start.x * start.x + start.y * start.y < range2;
}
