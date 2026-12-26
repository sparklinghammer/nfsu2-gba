/* rom:0x1321C8..0x1323D8 -- the cars near one another pushed apart.
 * rain.c is before it and path_lines.c after it. Readings by the code.
 *
 * Cars_PushApart (528 bytes) walks the world's entities, the player's and
 * the opponents' (gOpponentCount + 1 of them). For each other one that is
 * in use (its status), near enough (Entity_IsNear) and less than 256 whole
 * units away across the ground:
 * - the way between them (in whole units) times (256 - distance) / 256
 *   is taken from the place of `me` and added to the other's (places in
 *   1/256ths);
 * - the way from one to the other is made a unit vector in 1.12 (through
 *   the divider at gIwramDivide (0x030066F4)), and the difference of their velocities
 *   along it, (2 * difference / 3000) * 1500, is taken from the other
 *   and given to `me` along that vector;
 * - each then moves by its new velocity over `step`.
 * No call and no pointer to it was found in the image (every Thumb bl of
 * 0x08000000..0x08160000 and both forms of its address as a word).
 *
 * Matched in the three-hundred-and-ninety-first batch
 * (docs/NFSU2_DECOMPILATION.md). What the cartridge's code asked for:
 * - The car's new velocity is set through an inline setter taking both
 *   values, so that both are worked out before either is stored.
 * - The count is a local set to gOpponentCount + 1 before the loop, and
 *   the loop tests i < count. agbcc's loop pass reverses the counter and
 *   starts it from count + 0; the second CSE pass folds that through the
 *   count's own sum into gOpponentCount + 1 again (adds r0, #1 after the
 *   guard's adds r2, r0, #1).
 * - A test of the car's heading stands between the count and the loop,
 *   with a body that is dead. The life analysis deletes the body; the
 *   compare and its branch to the next instruction last until the jump
 *   pass after reload, which deletes them but not the load that fed
 *   them. Until then the branch's label keeps the pass that reuses
 *   values after reload from turning the second sum into a copy of the
 *   first, and the heading, alive across the first sum, takes r1 from
 *   it. Without the test the load is deleted, or kept only by a volatile
 *   read, and the second sum is a copy (three instructions differ). */
#include "global.h"
#include "world.h"
#include "track.h"
#include "engine_calls.h"
#include "race.h"

#define TOUCHING        255         /* the cars touch up to this distance, in whole units */
#define BOUNCE          1500        /* the exchange: 2 * difference / (2 * 1500) * 1500 */

/* An entity's velocity across the ground set. */
static inline void SetVelocity(struct Entity *entity, s32 x, s32 z)
{
    entity->velocityX = x;
    entity->velocityZ = z;
}

/* rom:0x1321C8 -- `me` and every other racing entity near it pushed apart,
 * their velocities along the way between them exchanged. Returns 1.
 * matching: the test of the heading and its body. The cartridge loads
 * the heading before the count (ldr r1, [r1, #44]), keeps it in r1 past
 * the count's sum (which therefore takes r2) and never reads it: a test
 * whose body the compiler found dead, here the counter cleared before
 * the loop clears it. What the body was is not known; the counter is
 * the variable the next statement overwrites. */
s32 Cars_PushApart(struct World *world, struct Entity *me, s32 step)
{
    struct Entity *other = world->entities;
    s32 heading = me->heading;
    s32 count = gOpponentCount + 1;
    s32 bounce = BOUNCE;
    s32 i;

    if (heading != 0)
        i = 0;
    for (i = 0; i < count; other++, i++)
    {
        s32 dx;
        s32 dz;
        s32 distance;
        s32 otherX;
        s32 otherZ;
        s32 meX;
        s32 meZ;
        s32 push;
        s32 pushX;
        s32 pushZ;
        s32 along;
        s32 impulse;
        s32 jumpX;
        s32 jumpZ;

        if (other == me || other->status == 0 || !Entity_IsNear(me, other))
            continue;
        {
            s32 ox = other->x;
            s32 oz = other->z;
            s32 mx = me->x;
            s32 mz = me->z;

            dx = (ox - mx) >> 8;
            dz = (oz - mz) >> 8;
        }
        distance = Math_SquareRoot(dx * dx + dz * dz);
        if (distance > TOUCHING)
            continue;
        otherX = other->velocityX;
        otherZ = other->velocityZ;
        meX = me->velocityX;
        meZ = me->velocityZ;
        push = 256 - distance;
        pushX = dx * push / 256;
        pushZ = dz * push / 256;
        me->x -= pushX;
        me->z -= pushZ;
        other->x += pushX;
        other->z += pushZ;
        if (distance == 0)
            distance = 1;
        dx = DIVIDE(dx << 12, distance);
        dz = DIVIDE(dz << 12, distance);
        along = (s32)((s64)otherX * dx >> 12) + (s32)((s64)otherZ * dz >> 12)
              - ((s32)((s64)meX * dx >> 12) + (s32)((s64)meZ * dz >> 12));
        impulse = DIVIDE(along << 1, bounce << 1) * bounce;
        jumpX = dx * impulse >> 12;
        other->velocityX = otherX - jumpX;
        jumpZ = impulse * dz >> 12;
        other->velocityZ = otherZ - jumpZ;
        other->x += other->velocityX / step;
        other->z += other->velocityZ / step;
        SetVelocity(me, meX + jumpX, meZ + jumpZ);
        me->x += me->velocityX / step;
        me->z += me->velocityZ / step;
    }
    return 1;
}
