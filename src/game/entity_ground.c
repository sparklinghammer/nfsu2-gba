/* rom:0x130F98..0x13187C -- an entity's transform from the view, the sector search
 * below the last sector, a car's corners and wheels on the ground, and a car's
 * transform from its ground heights.
 *
 * Entity_TransformFromView builds an entity's transform from the view's: its place (x,
 * y and z in whole units, moved by the view's) turned by the view's first and third
 * columns gives its distance across and ahead; an entity further ahead than 0xDAC is
 * not drawn unless bit 1 of its flags is set. A car whose flags have bit 5, while
 * gSkipGrounding (0x03006158) is set, takes its body's rotation (its state's
 * body.orientation, nine words, times 4) times the view's (Matrix_MultiplyInto); others
 * are turned by their pitch and yaw (two IWRAM routines building turns, a third
 * multiplying transforms). World_FindNestedSector searches the sectors two levels below
 * the last sector (the world's lastSector): for each open side (no child, or a child
 * not walled by bit 12) it hands each open side's child node to an IWRAM routine that
 * finds the sector of a list holding the search place (searchX, searchZ); the first
 * found is answered, or the node standing for it (inner) when its floor is 0; 0xFFFF
 * for none. Car_PutCornersOnGround turns a car's corners (x, z) by its heading
 * (Matrix_TurnY), finds the sector under each and the ground's height there
 * (Ground_GetHeight), writes the sectors out, and sets the ground and wheel heights of
 * its state (groundHeight and wheelHeight, a word a corner) to them. Car_SettleOnGround
 * does the same, then lets each wheel fall (its fall growing by 200 << 14 over the
 * step) onto the ground, bouncing back by a 32nd; the spring between the wheel and the
 * body (groundHeight, its speed at spring) is pushed by -112/100 of their gap, plus ten
 * times a quarter of the car's mass (its handling record's first word / 4, at sCarHandling
 * (0x08784EC0), 332 bytes a car), shifted up 15 and divided by that quarter in 64
 * bits, and loses 96/256 of its speed; it answers how many wheels touch the ground.
 * The game never runs it: RacingCar_Run calls it only with gSkipGrounding clear in
 * RACE_COUNTDOWN or RACE_FROZEN, every scene that runs the entities opens with the flag
 * set and PlayerCar_Drive sets it again, and the garage, which clears it, runs no entity
 * (scripts/springs_model.py; scripts/probe_springs.py makes it run on mGBA).
 * Car_BuildTransform builds a car's transform into its ground record from its body's
 * rotation, or from the slopes of its four ground heights turned by its tilts and
 * heading, then the view's; a second object gets the next record. Readings by the code:
 * what the IWRAM routines do is read from their use, not from their code. */
#include "global.h"
#include "car_state.h"
#include "car_data.h"
#include "memory.h"
#include "track.h"
#include "cars.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "race.h"
#include "render.h"

extern const u8 Render_RotationX[];         /* one of its routines: a turn about x, by its use */
extern const u8 Render_RotationY[];         /* another: a turn about y */
extern const u8 Matrix_Multiply[];          /* another: one transform times another */

void Iwram_Call2(u32 routine, struct Transform *out, s32 angle);
void Iwram_Call3(u32 routine, struct Transform *a, struct Transform *b, struct Transform *out);
u32 Iwram_Call6(u32 routine, struct World *world, s32 x, s32 z, struct TrackPoint *points,
                u32 count, u32 sector);

#define FAR             0xDAC
#define GRAVITY         (200 << 14)     /* 160 metres a game second squared */
#define DAMPING         (-112)
#define PASSES          1

/* rom:0x130F98 -- an entity's transform from the view, into out; nothing
 * for one too far ahead. */
void Entity_TransformFromView(struct Transform *view, struct Entity *entity, struct Transform *out)
{
    s32 x = (entity->x >> 8) + view->x;
    s32 z = (entity->z >> 8) + view->z;
    s32 depth = (view->m[2] * x + view->m[8] * z) >> 14;
    s32 across;
    s32 height;
    struct Transform pitched;
    struct Transform turned;
    struct Transform both;

    if (!(entity->flags & FLAG_ALWAYS) && depth > FAR)
        return;
    across = (view->m[0] * x + view->m[6] * z) >> 14;
    height = (entity->y >> 8) + view->y;
    if ((entity->flags & FLAG_CAR) && gSkipGrounding)
    {
        struct CarState *car = entity->car;

        both.m[0] = car->body.orientation[0] << 2;
        both.m[1] = car->body.orientation[1] << 2;
        both.m[2] = car->body.orientation[2] << 2;
        both.m[3] = car->body.orientation[3] << 2;
        both.m[4] = car->body.orientation[4] << 2;
        both.m[5] = car->body.orientation[5] << 2;
        both.m[6] = car->body.orientation[6] << 2;
        both.m[7] = car->body.orientation[7] << 2;
        both.m[8] = car->body.orientation[8] << 2;
        Matrix_MultiplyInto(&both, view, out);
    }
    else
    {
        Iwram_Call2(IWRAM_ROUTINE(Render_RotationX), &pitched, entity->pitch);
        Iwram_Call2(IWRAM_ROUTINE(Render_RotationY), &turned, entity->yaw);
        Iwram_Call3(IWRAM_ROUTINE(Matrix_Multiply), &pitched, view, &both);
        Iwram_Call3(IWRAM_ROUTINE(Matrix_Multiply), &both, &turned, out);
    }
    out->x = across;
    out->y = height;
    out->z = depth;
}

/* rom:0x1310EC -- the sector two levels below the last one that holds the
 * search place, or 0xFFFF.
 * matching: the last sector's node has a variable of its own and the child
 * and the found node share another, declared with the function's locals;
 * with a variable each, agbcc ties each address to the register its table
 * was loaded into. */
u32 World_FindNestedSector(struct World *world, u32 unused, s32 unusedX, s32 unusedY, s32 unusedZ)
{
    struct TrackNode *last = &world->nodes[world->lastSector];
    struct TrackPoint *point = &world->points[last->first];
    s32 count = last->count;
    struct TrackNode *node;
    s32 x = world->searchX;
    s32 z = world->searchZ;

    for (; count != 0; point++, count--)
    {
        u16 wall;

        if (point->edge != NO_EDGE)
            wall = world->edges[point->edge].flags & WALL;
        else
            wall = point->flags & WALL;
        if (point->child != NO_NODE && !wall)
        {
            struct TrackPoint *inner;
            s32 n;

            node = &world->nodes[point->child];
            inner = &world->points[node->first];
            n = node->count;

            for (; n != 0; inner++, n--)
            {
                if (inner->edge != NO_EDGE)
                    wall = world->edges[inner->edge].flags & WALL;
                else
                    wall = inner->flags & WALL;
                if (inner->child != NO_NODE && !wall)
                {
                    struct TrackNode *group = &world->nodes[inner->child];
                    u32 sector = Iwram_Call6(IWRAM_ROUTINE(Render_PointInPolygon), world, x, z,
                                             &world->points[group->first],
                                              group->count, inner->child);

                    if (sector != NO_NODE)
                    {
                        node = &world->nodes[sector];
                        if (node->floor == 0 && node->inner != NO_NODE)
                            return node->inner;
                        return sector;
                    }
                }
            }
        }
    }
    return NO_NODE;
}

/* rom:0x131254 -- count corners of a car turned by its heading and put on
 * the ground, their sectors into sectors; its body and wheels set on them.
 * matching: the sector list is copied into a local of its own after the
 * corner pointer (the cartridge spills the car, then that local); the
 * corners are counted down in a second counter. */
void Car_PutCornersOnGround(struct World *world, struct Entity *entity, struct Vec3 *corners,
                            u16 *sectors, s32 count)
{
    struct CarState *car = entity->car;
    struct Vec3 *corner = corners;
    u16 *found = sectors;
    struct Transform turn;
    s32 left;
    s32 i;

    Matrix_TurnY(&turn, entity->heading >> 8);
    left = count;
    while (left-- != 0)
    {
        s32 x = corner->x << 8;
        s32 z = corner->z << 8;
        s32 turnedX = (x * turn.m[0] + turn.m[6] * z) >> 14;
        s32 turnedZ = (x * turn.m[2] + turn.m[8] * z) >> 14;
        u32 sector;

        world->searchX = (entity->x + turnedX) >> 8;
        world->searchY = entity->y >> 8;
        world->searchZ = (entity->z + turnedZ) >> 8;
        world->lastSector = entity->sector;
        sector = Render_CallIwram(SECTOR_ROUTINE, world);
        if (sector == NO_SECTOR)
            sector = world->lastSector;
        corner->x = turnedX;
        corner->z = turnedZ;
        if (sector != NO_SECTOR)
            corner->y = Ground_GetHeight(world, sector, world->searchX, world->searchZ);
        *found++ = sector;
        corner++;
    }
    for (i = 0; i < count; corners++, i++)
        car->groundHeight[i] = car->wheelHeight[i] = corners->y;
}

/* rom:0x131370 -- as Car_PutCornersOnGround, then each wheel falls onto the ground
 * and the body springs over it; the number of wheels on the ground.
 * matching: the damping is a local, so that it is multiplied (muls), not
 * shifted; the 64-bit push is divided into a local before the spring's
 * speed is updated; the second loop has a corner pointer of its own. */
s32 Car_SettleOnGround(struct World *world, struct Entity *entity, struct Vec3 *corners,
                       u16 *sectors, s32 count, s32 step)
{
    const struct CarHandling *handling = &sCarHandling[entity->carModel];
    struct CarState *car = entity->car;
    s32 touched;
    s32 massQuarter = handling->mass >> 2;
    s64 rest = massQuarter * 10;
    struct Vec3 *corner = corners;
    u16 *found = sectors;
    struct Transform turn;
    s32 left;
    s32 pass;

    Matrix_TurnY(&turn, entity->heading >> 8);
    left = count;
    while (left-- != 0)
    {
        s32 x = corner->x << 8;
        s32 z = corner->z << 8;
        s32 turnedX = (x * turn.m[0] + turn.m[6] * z) >> 14;
        s32 turnedZ = (x * turn.m[2] + turn.m[8] * z) >> 14;
        u32 sector;

        world->searchX = (entity->x + turnedX) >> 8;
        world->searchY = entity->y >> 8;
        world->searchZ = (entity->z + turnedZ) >> 8;
        world->lastSector = entity->sector;
        sector = Render_CallIwram(SECTOR_ROUTINE, world);
        if (sector == NO_SECTOR)
            sector = world->lastSector;
        corner->x = turnedX;
        corner->z = turnedZ;
        if (sector != NO_SECTOR)
            corner->y = Ground_GetHeight(world, sector, world->searchX, world->searchZ);
        *found++ = sector;
        corner++;
    }
    for (pass = 0; pass < PASSES; pass++)
    {
        struct Vec3 *wheelCorner = corners;
        s32 i;

        touched = 0;
        for (i = 0; i < count; wheelCorner++, i++)
        {
            s32 damping = DAMPING;
            s32 ground = wheelCorner->y;
            s32 wheel = car->wheelHeight[i];
            s32 fall;
            s32 force;
            s32 push;

            fall = car->fall[i] += GRAVITY / step;
            wheel += fall / step;
            if (wheel >= ground)
            {
                wheel = ground;
                car->fall[i] = -fall / 32;
                touched++;
            }
            force = (car->groundHeight[i] - wheel) * damping / 100;
            push = ((force + rest) << 15) / massQuarter;
            car->spring[i] += push / step;
            car->groundHeight[i] += car->spring[i] / step;
            car->spring[i] = car->spring[i] * 160 >> 8;
            car->wheelHeight[i] = wheel;
        }
    }
    return touched;
}

extern s32 gPlayerTilt;                     /* the player's car's tilt across, -128 to 128 */

#define HORIZON_LIMIT   128

/* rom:0x131580 -- a car's transform for the frame, into its ground record (`ground`,
 * and the record after it for a second object). While gSkipGrounding (0x03006158) is
 * set, the rotation is its body's (its state's body.orientation, nine words, times 4).
 * Otherwise its axes are the slopes of its four ground heights (groundHeight): across,
 * (`across`, the height difference, 0) and along, (0, the height difference, `along`),
 * each scaled to length 1, and their cross product upward; the three are turned by its
 * tilts (tiltX about x, then tiltZ about z) and by its heading. For the player's car,
 * gPlayerTilt (0x03000040) takes the slope across less the tilt about z, within 128
 * either way, when seen from the car itself, and 0 otherwise. The first four cars throw
 * two pieces (Piece_Throw) from their model's pieces point and its mirror, 12 higher,
 * while their word at the context's burningRubber is above 0. The rotation is then
 * followed by the view's, and the place is the entity's moved by the view's and turned
 * by its first and third columns. A car with a second object (its spoiler) copies the
 * record into the next and moves that one to its model's (0, secondY, secondZ). The
 * corners, their sectors and their count are not read. matching: the pieces' model is
 * the block's own pointer; one `model` for both uses lives across the calls and takes a
 * saved register where the cartridge has a scratch one. */
void Car_BuildTransform(struct World *world, struct Entity *entity, struct Vec3 *corners,
                        u16 *sectors, s32 count, struct Transform *view, struct Transform *ground,
                        s32 across, s32 along)
{
    struct CarState *car = entity->car;
    struct Transform *second = ground + 1;
    struct Vec3 x;
    struct Vec3 y;
    struct Vec3 z;
    struct Transform heading;
    struct Transform rotation;
    struct Transform tiltX;
    struct Transform tiltZ;
    struct Vec3 left;
    struct Vec3 right;
    struct Vec3 offset;
    struct Vec3 moved;
    struct Transform *body;
    const struct CarModel *model;
    s32 placeX;
    s32 placeY;
    s32 placeZ;

    if (gSkipGrounding != 0)
    {
        rotation.m[0] = car->body.orientation[0] << 2;
        rotation.m[1] = car->body.orientation[1] << 2;
        rotation.m[2] = car->body.orientation[2] << 2;
        rotation.m[3] = car->body.orientation[3] << 2;
        rotation.m[4] = car->body.orientation[4] << 2;
        rotation.m[5] = car->body.orientation[5] << 2;
        rotation.m[6] = car->body.orientation[6] << 2;
        rotation.m[7] = car->body.orientation[7] << 2;
        rotation.m[8] = car->body.orientation[8] << 2;
        body = &rotation;
    }
    else
    {
        Matrix_TurnY(&heading, entity->heading >> 8);
        x.x = across;
        x.y = ((car->groundHeight[3] - car->groundHeight[2])
               + (car->groundHeight[1] - car->groundHeight[0])) >> 9;
        x.z = 0;
        z.x = 0;
        z.y = ((car->groundHeight[0] - car->groundHeight[2])
               + (car->groundHeight[1] - car->groundHeight[3])) >> 9;
        z.z = along;
        Vector_Normalize14(&x);
        Vector_Normalize14(&z);
        Vector_Cross(&x, &z, &y);
        if (entity->number == gPlayerIndex)
        {
            if (gViewMode <= VIEW_INSIDE)
            {
                gPlayerTilt = ((car->groundHeight[2] - car->groundHeight[3])
                               + (car->groundHeight[0] - car->groundHeight[1])) >> 4;
                gPlayerTilt -= car->tiltZ >> 9;
                if (gPlayerTilt > HORIZON_LIMIT)
                    gPlayerTilt = HORIZON_LIMIT;
                if (gPlayerTilt < -HORIZON_LIMIT)
                    gPlayerTilt = -HORIZON_LIMIT;
            }
            else
                gPlayerTilt = 0;
        }
        y.x = -(y.x >> 14);
        y.y = -(y.y >> 14);
        y.z = -(y.z >> 14);
        Matrix_TurnX(&tiltX, car->tiltX >> 8);
        Matrix_TurnZ(&tiltZ, car->tiltZ >> 8);
        Matrix_MultiplyInPlace(&tiltZ, &tiltX);
        Matrix_RotateVector(&tiltZ, &x, &x);
        Matrix_RotateVector(&tiltZ, &y, &y);
        Matrix_RotateVector(&tiltZ, &z, &z);
        Matrix_RotateVector(&heading, &x, &x);
        Matrix_RotateVector(&heading, &y, &y);
        Matrix_RotateVector(&heading, &z, &z);
        Matrix_FromAxes(&rotation, &x, &y, &z);
        body = &rotation;
    }

    if (entity->number < 4 && (s32)gContext->burningRubber[entity->number] > 0)
    {
        const struct CarModel *source = &sCarModels[entity->carModel];

        left.x = source->pieces[0] << 8;
        left.y = (source->pieces[1] + 12) << 8;
        left.z = source->pieces[2] << 8;
        right.x = -source->pieces[0] << 8;
        right.y = (source->pieces[1] + 12) << 8;
        right.z = source->pieces[2] << 8;
        Piece_Throw(world, entity, &left, 1, body);
        Piece_Throw(world, entity, &right, 1, body);
    }

    Matrix_MultiplyInto(body, view, ground);
    model = &sCarModels[entity->carModel];
    placeX = (entity->x >> 8) + view->x;
    placeY = (entity->y >> 8) + view->y;
    placeZ = (entity->z >> 8) + view->z;
    ground->x = (view->m[0] * placeX + view->m[6] * placeZ) >> 14;
    ground->y = placeY;
    ground->z = (view->m[2] * placeX + view->m[8] * placeZ) >> 14;
    if (entity->spoiler != 0)
    {
        Memory_Copy(second, ground, sizeof(struct Transform), BY_WORDS);
        offset.x = 0;
        offset.y = model->secondY;
        offset.z = model->secondZ;
        Math_TransformVector(ground, &offset, &moved);
        second->x = moved.x;
        second->y = moved.y;
        second->z = moved.z;
    }
}
