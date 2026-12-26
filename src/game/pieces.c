/* rom:0x12FAC8..0x12FBC0 -- a thrown piece's routine, and an animation that comes
 * round.
 *
 * Piece_Run is the routine of the pieces Piece_Throw throws (thrown_object.c): outside
 * RACE_FROZEN the piece moves by its velocity times gFrameStep (0x03005B04) / 256 and
 * its animation time (animationTime) grows by 0x80 until 256 times the frame count (y)
 * of the race's picture 5 (RACE_PICTURE_PARTICLE), when it is taken out
 * (World_UnlinkEntity); otherwise it is run (Entity_TakeGroundStraight) and drawn by
 * Glow_DrawAtOrigin with its ground record and a frame of 0x1E8 + 4 times the high byte
 * of animationTime. Entity_RunLoopingAnimation makes an entity's animation time come
 * round in the same steps against its own picture (picture in the world's directory). */
#include "global.h"
#include "cars.h"
#include "track.h"
#include "game_state.h"
#include "pictures.h"
#include "race.h"
#include "scene.h"

#define TIME_STEP       0x80        /* half a frame */
#define FIRST_FRAME     0x1E8

/* rom:0x12FAC8 -- a thrown piece moved and drawn; 0 once it is taken out. */
s32 Piece_Run(struct World *world, struct Entity *piece)
{
    const struct PictureEntry *picture = &sRacePictures[RACE_PICTURE_PARTICLE];

    if (gRacePhase != RACE_FROZEN)
    {
        piece->x += piece->velocityX * gFrameStep >> 8;
        piece->y += piece->velocityY * gFrameStep >> 8;
        piece->z += piece->velocityZ * gFrameStep >> 8;
        piece->animationTime += TIME_STEP;
        if (piece->animationTime >= picture->frames << 8)
        {
            piece->status = 0;
            World_UnlinkEntity(world, piece->number);
            return 0;
        }
    }
    Entity_TakeGroundStraight(world, piece);
    Glow_DrawAtOrigin(world, piece, &world->grounds[piece->ground], 0x30,
                      ((piece->animationTime >> 8) << 2) + FIRST_FRAME,
                 1);
    return 1;
}

/* rom:0x12FB80 -- an entity's animation time brought round against its
 * picture's frames. */
s32 Entity_RunLoopingAnimation(struct World *world, struct Entity *entity)
{
    const struct PictureEntry *picture = &world->directory[entity->picture];

    if (gRacePhase != RACE_FROZEN)
    {
        u16 *time = &entity->animationTime;

        *time += TIME_STEP;
        if (*time >= picture->frames << 8)
            *time = 0;
    }
    return 1;
}
