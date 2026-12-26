/* rom:0x1330EC..0x13316C -- three entity routines hidden in the alignment after
 * Cars_GetClosingSpeed (closing_speed.c).
 *
 * One does nothing; the two others move an entity by its velocity, whole or times the
 * frame's step / 256, turn its heading by its turning likewise, and set its yaw to a
 * quarter turn less the heading's angle. Nothing in the cartridge reaches the two
 * that move: the only one a type takes is the empty one. */
#include "global.h"
#include "entity.h"
#include "game_state.h"
#include "fixed_math.h"

struct World;

/* rom:0x1330EC -- a routine that does nothing: 1. */
s32 ObjectType14_Run(void)
{
    return 1;
}

/* rom:0x1330F0 -- an entity moved by a whole velocity and turned; 1. */
s32 Entity_MoveWhole(struct World *world, struct Entity *entity)
{
    entity->x += entity->velocityX;
    entity->z += entity->velocityZ;
    entity->y += entity->velocityY;
    entity->heading += entity->turning;
    entity->yaw = FULL_TURN - (entity->heading >> 8);
    return 1;
}

/* rom:0x133120 -- an entity moved and turned for this frame's step; 1. */
s32 Entity_MoveStep(struct World *world, struct Entity *entity)
{
    entity->x += entity->velocityX * gFrameStep >> 8;
    entity->z += entity->velocityZ * gFrameStep >> 8;
    entity->y += entity->velocityY * gFrameStep >> 8;
    entity->heading += entity->turning * gFrameStep >> 8;
    entity->yaw = FULL_TURN - (entity->heading >> 8);
    return 1;
}
