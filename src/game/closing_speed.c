/* rom:0x133044..0x1330EC -- how fast two cars close on each other
 * (Cars_GetClosingSpeed). nitrous.c is before it and entity_movers.c
 * after it; nothing in the cartridge calls it.
 *
 * The way between the two cars' bodies (their states' body, the body's position
 * and +0x10), in 1/256ths, gives a squared distance in 1/4096ths. Under 256 the
 * answer is 0. Otherwise a scale is made from the distance's size: 1.5 times 2
 * to half its count of bits. The answer is that scale plus the relative
 * velocity (the bodies' velocity, x and z) along the way times the scale.
 * Readings by the code: what the scale stands for (about one and a half times
 * the distance's root) is open, no caller being there to show it.
 *
 * Matched in the three-hundred-and-sixty-first batch
 * (docs/NFSU2_DECOMPILATION.md). The way and the relative velocity are
 * two-word structures: the way gets a pair of registers (r3 and r4), the
 * relative velocity none, so it lives in the frame and its x is read
 * back; the four velocities, plain variables, go to r8, ip, r9 and r2
 * because the pairs hold the low registers. */
#include "global.h"
#include "entity.h"
#include "car_state.h"
#include "geometry.h"

struct World;

/* rom:0x133044 -- how fast b closes on a: 0 when they are nearer than
 * 256, else a scale from their distance plus their relative velocity
 * along the way between them, times that scale. */
s32 Cars_GetClosingSpeed(struct World *world, struct Entity *a, struct Entity *b)
{
    struct RigidBody *first = &a->car->body;
    struct RigidBody *second = &b->car->body;
    struct Point2 way;
    s32 distance;
    s32 bits;
    s32 scale;
    s32 firstX;
    s32 secondX;
    s32 firstZ;
    s32 secondZ;
    struct Point2 relative;

    way.x = (first->position.x - second->position.x) >> 8;
    way.z = (first->position.z - second->position.z) >> 8;
    distance = (way.x * way.x >> 12) + (way.z * way.z >> 12);
    if (distance <= 255)
        return 0;
    distance >>= 8;
    bits = 0;
    firstX = first->velocity.x;
    secondX = second->velocity.x;
    firstZ = first->velocity.z;
    secondZ = second->velocity.z;
    while (distance != 0)
    {
        bits++;
        distance >>= 1;
    }
    scale = 1 << (bits >> 1);
    scale += scale >> 1;
    relative.x = firstX - secondX;
    relative.z = firstZ - secondZ;
    return scale
           + (((scale * way.x >> 8) * relative.x >> 12)
              + ((scale * way.z >> 8) * relative.z >> 12));
}
