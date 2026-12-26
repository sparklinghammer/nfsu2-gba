/* rom:0x131EC0..0x1321C8 -- a glow at a ground record's place, and the
 * rain.
 *
 * Glow_DrawAtOrigin projects the origin of a transform (Math_TransformVector of
 * a zero point) as projected_effects.c does, round the screen place (112, 80),
 * and spawns there an effect of the race's picture 5 (RACE_PICTURE_PARTICLE)
 * with the given frame and kind; it answers 0 only when no effect is left. The
 * rain is 32 drops (their places and speeds behind the two pointers at
 * gRainDrops (0x03005850), drawn by the race group's effects 12 to 43):
 * Rain_Scatter scatters them over the screen's width and its top 128 lines,
 * falling at 2 to 9 lines a frame, while gRaining (0x030058FC) is set.
 * Rain_Move moves them each frame: under a covered sector (ceiling of the view
 * car's node) a drop is put out of sight; otherwise it drifts left by the car's
 * rainDrift (64 bits) / 8192, plus or minus its along / 32768 while L or R alone is
 * held (in modes 0 and 1), falls by its speed (four times as fast in heavy
 * rain, 0x030058FC of 1), gathers speed every other frame, starts again above
 * the screen once below line 160, and wraps across its width; it stands still
 * in RACE_FROZEN. The car's
 * rainDrift is only ever cleared (car_entity.c, asm/car_drive_to_aim.s): the drops never drift. */
#include "global.h"
#include "car_state.h"
#include "effects.h"
#include "cars.h"
#include "game_state.h"
#include "pictures.h"
#include "scene.h"
#include "race.h"
#include "gba_registers.h"

void *memset(void *dest, int value, unsigned long bytes);

#define NEAR        8
#define FAR_AWAY    4000
#define GLOW_X      112
#define GLOW_Y      80

/* rom:0x131EC0 -- a glow of size at transform's origin; 0 when no effect
 * is left. matching: as Glow_Draw (projected_effects.c), with the stores in the
 * "found" branch of an if/else. */
s32 Glow_DrawAtOrigin(struct World *world, struct Entity *entity, struct Transform *transform,
                      s32 size, s32 frame,
                 s32 kind)
{
    struct Vec3 origin;
    struct Vec3 at;
    s32 x;
    s32 y;
    s32 depth;
    s32 scale;
    s32 screenX;
    s32 screenY;
    s32 left;
    s32 right;
    s32 edge;
    s32 width;
    s32 zoom;
    s32 half;
    const struct PictureEntry *picture;
    struct Effect *effect;
    s32 screenW = SCREEN_W;
    s32 screenH = SCREEN_H;

    memset(&origin, 0, sizeof(origin));
    Math_TransformVector(transform, &origin, &at);
    x = at.x;
    y = at.y;
    depth = at.z;
    if ((u32)(depth - NEAR) >= FAR_AWAY - NEAR)
        return 1;
    scale = (sReciprocals[depth] >> 8) * world->screen->focal;
    screenX = (x * scale >> 16) + GLOW_X;
    screenY = (y * scale >> 16) + GLOW_Y;
    if (screenX <= 0 || screenX >= screenW || screenY <= 0 || screenY >= screenH)
        return 1;
    screenX = x - size;
    right = size + x;
    screenY = y - size;
    picture = &sRacePictures[RACE_PICTURE_PARTICLE];
    left = screenX * scale >> 16;
    edge = right * scale >> 16;
    screenX = left + GLOW_X;
    screenY = (screenY * scale >> 16) + GLOW_Y;
    width = edge - left;
    zoom = sReciprocals[width] >> 10;
    half = (width >> 1) - 8;
    screenX += half;
    screenY += half;
    effect = Effects_SpawnRefused(&gEffectGroup);
    if (effect != NULL)
    {
        *(u8 *)&effect->flags = EFFECT_ONCE | EFFECT_BLENDED;
        effect->angle = 0;
        effect->frame = frame;
        effect->scaleX = zoom;
        effect->scaleY = zoom;
        effect->kind = kind;
        effect->x = screenX;
        effect->y = screenY;
        effect->palette = picture->palette;
    }
    else
        return 0;
    return 1;

}

extern s32 gRaining;                        /* set, it rains */

#define DROPS           32
#define FIRST_DROP      12
#define DROP_FRAME      0x1FE

/* rom:0x131FB4 -- the rain's drops scattered over the screen. */
void Rain_Scatter(void)
{
    struct Point2 *place = gRainDrops.place;
    struct Point2 *speed = gRainDrops.speed;
    s32 count = DROPS;
    struct Effect *effect = *(struct Effect **)&gEffectGroup + FIRST_DROP;

    if (gRaining != 0)
    {
        for (; count != 0; effect++, place++, speed++, count--)
        {
            place->x = Random_Next() % SCREEN_W;
            place->z = Random_Next() & 0x7F;
            speed->x = 0;
            speed->z = (Random_Next() & 7) + 2;
            effect->active = 1;
            *(u8 *)&effect->flags = EFFECT_FLAT;
            effect->angle = 0;
            effect->frame = DROP_FRAME;
            effect->scaleX = 0x100;
            effect->scaleY = 0x100;
            effect->kind = 0;
            effect->palette = 14;
        }
    }
}

#define KEY_R           0x100
#define KEY_L           0x200
#define HEAVY_RAIN      1

/* rom:0x13203C -- the rain's drops moved for this frame. matching: the keys
 * (gKeysHeld, 0x03006708) are read in place, not into a local. */
void Rain_Move(struct World *world)
{
    struct Point2 *place = gRainDrops.place;
    struct Point2 *speed = gRainDrops.speed;
    s32 count = DROPS;
    struct Effect *effect = *(struct Effect **)&gEffectGroup + FIRST_DROP;
    struct Entity *entity = &world->entities[gViewTarget];
    struct CarState *car = entity->car;
    s32 drift;
    struct TrackNode *node;

    if (car == NULL || gRaining == 0)
        return;
    drift = car->rainDrift >> 13;
    node = &world->nodes[entity->sector];
    if (gViewMode <= VIEW_INSIDE)
    {
        if ((gKeysHeld & (KEY_L | KEY_R)) != (KEY_L | KEY_R))
        {
            if (gKeysHeld & KEY_L)
                drift += car->along >> 15;
            else if (gKeysHeld & KEY_R)
                drift -= car->along >> 15;
        }

    }
    for (; count != 0; place++, speed++, effect++, count--)
    {
        if (node->ceiling)
        {
            effect->y = -(Random_Next() & 31) - 8;
            continue;
        }
        effect->x = place->x;
        effect->y = place->z;
        if (gRacePhase == RACE_FROZEN)
            continue;
        place->x -= drift;
        if (gRaining == HEAVY_RAIN)
            place->z += speed->z << 2;
        else
            place->z += speed->z;
        if (place->z > SCREEN_H)
        {
            place->z = -(Random_Next() & 31);
            speed->z = (Random_Next() & 7) + 2;
        }
        if (gFrameCount & 1)
            speed->z++;
        if (place->x < -8)
            place->x += SCREEN_W + 8;
        else if (place->x > SCREEN_W)
            place->x -= SCREEN_W + 8;
    }
}
