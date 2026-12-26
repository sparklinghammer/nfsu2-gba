/* rom:0x13187C..0x131DC4 -- pictures drawn at points of the world: a glow, a car's
 * lamps, a picture of the race's directory and a car's exhaust flames.
 *
 * Glow_Draw and World_DrawProjectedPicture project a point through a transform
 * (Math_TransformVector), keep it between 8 and 4000 ahead, and scale it by the
 * screen's focal length (focal of the screen at the world's screen) over its distance
 * (1/n from sReciprocals (0x0875B738)); when it falls on the screen they spawn an
 * effect of the race's group (gEffectGroup, 0x03000060) of the picture's size there,
 * with its frame, its zoom (1/width) and a kind; the glow is drawn only while
 * gSparksShown (0x03005598) is set and takes the first or second picture of the race's
 * directory (sRacePictures, 0x081F2B38). Car_DrawLamps draws a car's two head lamps
 * (its car's headLight, 5 inward and 20 ahead) when it faces the view (the turn between
 * angle and other above 0x1000), else, while it brakes (its state's braking), its two
 * rear lamps (tailLight, mirrored) at size; its spoiler follows. Car_DrawExhaustFlames
 * draws a car's two exhaust flames (its car's braking) when it is seen from behind: one
 * loops while nitrous is on (its state's nitrous), the other plays once. Readings by
 * the code. */
#include "global.h"
#include "car_state.h"
#include "effects.h"
#include "car_data.h"
#include "cars.h"
#include "race.h"
#include "scene.h"
#include "gba_registers.h"

#define NEAR        8
#define FAR_AWAY    4000

/* rom:0x13187C -- a glow of size at point (in transform's frame), drawn
 * through the race's effect group when it falls on the screen.
 * matching: the screen's sides are locals, so that the tests are made
 * against 240 and 160; the left and top corners are worked out in the
 * screen place's variables and the right edge on screen in a local of
 * its own; the effect's +0x12 is stored through a u8 pointer (as a field,
 * agbcc builds a masked read-modify-write and keeps its 0 for the next
 * store). */
void Glow_Draw(struct World *world, struct Entity *entity, struct Transform *transform,
               struct Vec3 *point, s32 size, s32 frame, s32 kind)
{
    s32 centreX = world->screen->centreX;
    s32 centreY = world->screen->centreY;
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
    s32 top;
    s32 width;
    s32 zoom;
    s32 half;
    const struct PictureEntry *picture;
    struct Effect *effect;
    s32 screenW = SCREEN_W;
    s32 screenH = SCREEN_H;

    if (gSparksShown == 0)
        return;
    Math_TransformVector(transform, point, &at);
    x = at.x;
    y = at.y;
    depth = at.z;
    if ((u32)(depth - NEAR) >= FAR_AWAY - NEAR)
        return;
    scale = (sReciprocals[depth] >> 8) * world->screen->focal;
    screenX = (x * scale >> 16) + centreX;
    screenY = (y * scale >> 16) + centreY;
    if (screenX <= 0 || screenX >= screenW || screenY <= 0 || screenY >= screenH)
        return;
    screenX = x - size;
    right = size + x;
    screenY = y - size;
    picture = sRacePictures;
    left = screenX * scale >> 16;
    edge = right * scale >> 16;
    screenX = left + centreX;
    screenY = (screenY * scale >> 16) + centreY;
    width = edge - left;
    zoom = sReciprocals[width] >> 10;
    half = width >> 1;
    if (kind == 1)
    {
        picture++;
        half -= 16;
    }
    if (kind == 2)
        half -= 32;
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
}

#define NO_GROUND       0xFF
#define FACING          0x1000
#define HEAD_SIZE       0x20
#define TAIL_FRAME      0x19E

/* rom:0x131984 -- a car's head lamps (facing the view) or, while it
 * brakes, its rear lamps, as two glows each.
 * matching: the facing test is a flag set and then cleared below the
 * limit, held in a local (agbcc's set-and-jump store of a comparison sets
 * 0 first); an outline of four points is declared and never used, as the
 * cartridge's frame keeps 48 bytes for it. */
void Car_DrawLamps(struct World *world, struct Entity *entity, s32 angle, s32 other, s32 size)
{
    const struct CarModel *model = &sCarModels[entity->carModel];
    struct Vec3 outline[4];
    struct Vec3 headLeft;
    struct Vec3 headRight;
    struct Vec3 tailLeft;
    struct Vec3 tailRight;
    bool32 ahead;

    if (entity->car == NULL || entity->ground == NO_GROUND)
        return;
    {
        s32 turn = Math_Abs(Angle_ShortestTurn(angle, other));
        s32 facing = FACING;

        ahead = TRUE;
        if (turn <= facing)
            ahead = FALSE;
    }

    if (ahead)
    {
        headLeft.x = model->headLight[0] - 5;
        headLeft.y = model->headLight[1];
        headLeft.z = model->headLight[2] + 20;
        headRight.x = 5 - model->headLight[0];
        headRight.y = model->headLight[1];
        headRight.z = model->headLight[2] + 20;
        Glow_Draw(world, entity, &world->grounds[entity->ground], &headLeft, HEAD_SIZE, GLOW_TILE,
                  2);
        Glow_Draw(world, entity, &world->grounds[entity->ground], &headRight, HEAD_SIZE, GLOW_TILE,
                  2);
        if (entity->spoiler > 0)
            entity->spoiler = -entity->spoiler;
    }
    else
    {
        if (entity->car->braking != 0)
        {
            tailLeft.x = model->tailLight[0];
            tailLeft.y = model->tailLight[1];
            tailLeft.z = model->tailLight[2];
            tailRight.x = -model->tailLight[0];
            tailRight.y = model->tailLight[1];
            tailRight.z = model->tailLight[2];
            Glow_Draw(world, entity, &world->grounds[entity->ground], &tailLeft, size, TAIL_FRAME,
                      1);
            Glow_Draw(world, entity, &world->grounds[entity->ground], &tailRight, size, TAIL_FRAME,
                      1);
        }
        if (entity->spoiler < 0)
            entity->spoiler = -entity->spoiler;
    }
}

/* rom:0x131B14 -- picture index of the race's directory drawn at point,
 * scaled by its distance. */
void World_DrawProjectedPicture(struct World *world, struct Entity *entity,
                                struct Transform *transform,
                                struct Vec3 *point, s32 size, s32 frame, s32 kind, s32 index)
{
    s32 centreX = world->screen->centreX;
    s32 centreY = world->screen->centreY;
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
    s32 top;
    s32 width;
    s32 zoom;
    s32 half;
    const struct PictureEntry *picture;
    struct Effect *effect;
    s32 screenW = SCREEN_W;
    s32 screenH = SCREEN_H;

    Math_TransformVector(transform, point, &at);
    x = at.x;
    y = at.y;
    depth = at.z;
    if ((u32)(depth - NEAR) >= FAR_AWAY - NEAR)
        return;
    scale = (sReciprocals[depth] >> 8) * world->screen->focal;
    screenX = (x * scale >> 16) + centreX;
    screenY = (y * scale >> 16) + centreY;
    if (screenX <= 0 || screenX >= screenW || screenY <= 0 || screenY >= screenH)
        return;
    screenX = x - size;
    right = size + x;
    screenY = y - size;
    picture = &sRacePictures[index];
    left = screenX * scale >> 16;
    edge = right * scale >> 16;
    screenX = left + centreX;
    screenY = (screenY * scale >> 16) + centreY;
    width = edge - left;
    zoom = sReciprocals[width] >> 10;
    half = width >> 1;
    if (kind == 1)
        half -= 8;
    if (kind == 2)
        half -= 16;
    screenX += half;
    screenY += half;
    effect = Effects_SpawnRefused(&gEffectGroup);
    if (effect != NULL)
    {
        *(u8 *)&effect->flags = EFFECT_ONCE;
        effect->angle = 0;
        effect->frame = frame;
        effect->scaleX = zoom;
        effect->scaleY = zoom;
        effect->kind = kind;
        effect->x = screenX;
        effect->y = screenY;
        effect->palette = picture->palette;
    }
}

#define FLAME_SIZE      0x30
#define FLAME_FRAME     0x1D0
#define FLAME_STEP      0x100       /* a frame, in 256ths */
#define NO_FLAME        (-1)

/* rom:0x131C18 -- a car's exhaust flames, drawn when the car is seen from
 * behind (the turn between angle and other at most 0x1000) outside RACE_HELD.
 * With nitrous on, flame A loops through the frames of its picture
 * (RACE_PICTURE_FLAME) and flame B is put out; else flame A is put out
 * and flame B, while lit (src/game/car_parts.c clears it when the car's gear
 * changes), plays once and goes out. Both are drawn in mode 2 at the car's
 * exhaust and stop moving in RACE_FROZEN. The callers pass the lamps'
 * size; the flames have their own. matching: the facing test is the lamps'
 * flag (Car_DrawLamps). Flame B goes out through car->flameB, not through
 * flame: agbcc stores into a 16-bit field as into a bit field (store_field,
 * as direct_store is 0 for HImode on Thumb), so -1 becomes an "or" of 0xFFFF
 * into the field. Combine folds it when the field was just loaded; here cse.c
 * replaces the load with the level just stored, and the "or" stays, its
 * 0xFFFF in a 16-bit temporary that reload copies. */
void Car_DrawExhaustFlames(struct World *world, struct Entity *entity, s32 angle, s32 other,
                           s32 size)
{
    struct CarState *car;
    const struct CarModel *model;
    s16 *flame;
    bool32 ahead;

    if (entity->ground == NO_GROUND)
        return;
    {
        s32 turn = Math_Abs(Angle_ShortestTurn(angle, other));
        s32 facing = FACING;

        ahead = TRUE;
        if (turn <= facing)
            ahead = FALSE;
    }
    if (ahead)
        return;
    if (gRacePhase == RACE_HELD)
        return;
    car = entity->car;
    model = &sCarModels[entity->carModel];
    if (car->nitrous)
    {
        flame = &car->flameA;
        if (*flame < 0)
            *flame = 0;
        if (gViewMode == VIEW_BEHIND)
            World_DrawProjectedPicture(world, entity, &world->grounds[entity->ground],
                                       (struct Vec3 *)&model->exhaust,
                                       FLAME_SIZE, (*flame >> 8) * 4 + FLAME_FRAME, 1,
                                       RACE_PICTURE_FLAME);
        if (gRacePhase != RACE_FROZEN)
        {
            s32 last = (u16)((sRacePictures + RACE_PICTURE_FLAME)->frames << 8);

            *flame += FLAME_STEP;
            if (*flame >= last)
                *flame -= last;
        }
        car->flameB = NO_FLAME;
    }
    else
        car->flameA = NO_FLAME;
    flame = &car->flameB;
    if (*flame < 0)
        return;
    if (gViewMode == VIEW_BEHIND)
        World_DrawProjectedPicture(world, entity, &world->grounds[entity->ground],
                                   (struct Vec3 *)&model->exhaust,
                                   FLAME_SIZE, (*flame >> 8) * 4 + FLAME_FRAME, 1,
                                   RACE_PICTURE_FLAME);
    if (gRacePhase != RACE_FROZEN)
    {
        s32 last = (u16)((sRacePictures + RACE_PICTURE_FLAME)->frames << 8);

        *flame += FLAME_STEP;
        if (*flame >= last)
            car->flameB = NO_FLAME;
    }
}
