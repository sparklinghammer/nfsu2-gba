/* A list of sprites set one by one (engine_animator.c), which the race uses
 * for its effects: glows, sparks, rain, the countdown's lights. */
#ifndef GUARD_EFFECTS_H
#define GUARD_EFFECTS_H

#include "geometry.h"

struct Effect
{
    s16 x;                      /* +0x00 */
    s16 y;                      /* +0x02 */
    u16 active;                 /* +0x04: 1 while the entry is in use */
    u16 unknown_06;
    u16 frame;                  /* +0x08: its first tile */
    s16 scaleX;                 /* +0x0A: 8.8 */
    s16 scaleY;                 /* +0x0C */
    u16 angle;                  /* +0x0E */
    u16 kind;                   /* +0x10: shape and size, for Oam_SetShape */
    u8 flags;                   /* +0x12: EFFECT_* */
    u8 palette;                 /* +0x13: 0xFF for 256 colours */
};

#define EFFECT_ONCE         1   /* shown for one frame */
#define EFFECT_BLENDED      2
#define EFFECT_FLAT         4   /* no rotation or scaling */

/* The first tiles of the race's pictures kept in the sprites' memory. */
#define GLOW_TILE           430     /* race picture 0: Glow_Draw's */
#define DIGIT_TILE          446     /* race picture 23: a digit of the countdown */

struct EffectGroup
{
    struct Effect *entries;     /* +0x00 */
    s16 lastSprite;             /* +0x04: the first entry's; the others' go down */
    s16 count;                  /* +0x06 */
};

extern struct EffectGroup gEffectGroup;     /* the race's; 32 entries, 16 in the garage */

struct EffectGroup *SpriteList_Create(struct EffectGroup *list, s32 count, s32 last);
void SpriteList_Flush(struct EffectGroup *list);
void SpriteList_Free(struct EffectGroup *list);
struct Effect *Effects_SpawnRefused(struct EffectGroup *list);

/* The rain's drops, 32 (rain.c). */
struct Drops
{
    struct Point2 *place;       /* +0x00 */
    struct Point2 *speed;       /* +0x04 */
};

extern struct Drops gRainDrops;

#endif /* GUARD_EFFECTS_H */
