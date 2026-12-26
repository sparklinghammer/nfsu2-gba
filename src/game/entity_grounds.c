/* rom:0x131DC4..0x131EC0 -- an entity drawn this frame (bit 2 of its flags, cleared
 * here) with a non-zero mesh is given the next of the frame's 64 ground records (the
 * world's grounds, counted by gGroundRecordCount (0x0300553C); 0xFF in its ground when
 * none is left) and its transform built into it (Entity_TransformFromView,
 * entity_ground.c); Entity_TakeGroundStraight gives an entity the next record with its
 * transform straight from the view. Readings by the code. */
#include "global.h"
#include "car_state.h"
#include "effects.h"
#include "car_data.h"
#include "cars.h"
#include "track.h"
#include "pictures.h"
#include "scene.h"
#include "render.h"

#define NEAR        8
#define DEPTH_SPAN  (4000 - NEAR)

void *memset(void *dest, int value, unsigned long bytes);

#define FAR         0xDAC
#define NO_GROUND   0xFF        /* car_transform.c's: no ground record */

/* world_helpers.c's GroundRecords_Take, held in place: the next number of the
 * counter at gGroundRecordCount (0x0300553C), 0 to 63; 0xFF once they are
 * used up. */
static inline s32 NextGround(void)
{
    s32 n = gGroundRecordCount;

    gGroundRecordCount = n + 1;
    if (n + 1 > 63)
        return NO_GROUND;
    return n;
}

/* rom:0x131DC4 -- an entity drawn this frame and carrying a mesh takes the
 * next ground record and its transform from the view; any other is left
 * without one. The drawn flag is cleared. */
void Entity_TakeGround(struct World *world, struct Entity *entity)
{
    if (entity->mesh != 0 && (entity->flags & FLAG_DRAWN))
    {
        entity->ground = NextGround();
        if (entity->ground != NO_GROUND)
            Entity_TransformFromView(world->view, entity, &world->grounds[entity->ground]);
    }
    else
        entity->ground = NO_GROUND;
    entity->flags &= ~FLAG_DRAWN;
}

/* rom:0x131E30 -- an entity given the next ground record with its
 * transform straight from the view (Matrix_CopyRotation, the view's rotation
 * without turning it): its place moved by the view's and turned by the
 * view's first and third columns, and its height moved by the view's. One
 * further ahead than 0xDAC is left out unless bit 1 of its flags is set
 * (its record stays taken). Used for the pieces (src/game/pieces.c).
 * matching: the record's address is worked out as a number, the offset
 * before the base (`&world->grounds[ground]` adds them the other way
 * round), from the index read before the view. */
void Entity_TakeGroundStraight(struct World *world, struct Entity *entity)
{
    entity->ground = NextGround();
    if (entity->ground != NO_GROUND)
    {
        u32 ground = entity->ground;
        struct Transform *view = world->view;
        struct Transform *out = (struct Transform *)(ground * sizeof(struct Transform)
                                                     + (u32)world->grounds);
        s32 x = (entity->x >> 8) + view->x;
        s32 z = (entity->z >> 8) + view->z;
        s32 depth = (view->m[2] * x + view->m[8] * z) >> 14;

        if (!(entity->flags & FLAG_ALWAYS) && depth > FAR)
            return;
        {
            s32 across = (x * view->m[0] + view->m[6] * z) >> 14;
            s32 height = (entity->y >> 8) + view->y;

            Matrix_CopyRotation(out, view);
            out->x = across;
            out->y = height;
            out->z = depth;
        }
    }
}
