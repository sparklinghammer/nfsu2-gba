/* The sprite animator (engine_animator.c): an animation is a run of parts,
 * each a picture with a place, and each part shown has a state the HUD, the
 * messages and the gauges change. The race's animator stands inside the
 * world (world.h). */
#ifndef GUARD_ANIMATOR_H
#define GUARD_ANIMATOR_H

/* One frame of the animator's pictures, 36 bytes. */
struct AnimatorFrame
{
    u8 unknown_00[0x08];
    u32 offset;                 /* +0x08: its tiles, from the animator's tiles */
    u16 width;                  /* +0x0C */
    u16 height;                 /* +0x0E */
    u8 unknown_10[0x20 - 0x10];
    u16 palette;                /* +0x20 */
};

/* One part of an animation as stored, 20 bytes. */
struct AnimatorPart
{
    s16 x;                      /* +0x00 */
    s16 y;                      /* +0x02 */
    u16 frame;                  /* +0x04: its first frame */
    u16 tile;                   /* +0x06: where its tiles go */
    u8 unknown_08[0x0C - 0x08];
    u8 item;                    /* +0x0C */
    u8 kind;                    /* +0x0D: shape and size, for Oam_SetShape */
    u8 unknown_0E[0x11 - 0x0E];
    u8 palette;                 /* +0x11: 0xFF for 256 colours */
    u8 unknown_12[0x14 - 0x12];
};

/* An animation, 8 bytes. */
struct Animation
{
    s16 x;                      /* +0x00 */
    s16 y;                      /* +0x02 */
    u16 firstPart;              /* +0x04 */
    u16 partCount;              /* +0x06 */
};

/* A part's flags. */
#define STATE_SHOWN         1

#define PALETTE_256     0xFF    /* a part's or an entry's palette: 256 colours */
#define STATE_BLENDED       2

/* One part as it runs, 16 bytes. */
struct AnimatorState
{
    u16 flags;                  /* +0x00: STATE_* */
    s16 scaleX;                 /* +0x02: 8.8, 0 for none */
    s16 scaleY;                 /* +0x04 */
    s16 frame;                  /* +0x06: the frame wanted, from the part's first */
    s16 shownFrame;             /* +0x08 */
    s16 dy;                     /* +0x0A: added to the part's y */
    s16 dx;                     /* +0x0C: added to the part's x */
    u16 angle;                  /* +0x0E: the part turned when not 0 */
};

struct Animator
{
    const struct AnimatorFrame *frames;     /* +0x00 */
    const u8 *tiles;                        /* +0x04 */
    void *unusedScreen;                     /* +0x08: the world's screen; read by nothing */
    const struct AnimatorPart *parts;       /* +0x0C */
    const struct Animation *animations;     /* +0x10 */
    struct AnimatorState *states;           /* +0x14: 48, allocated by Animator_Restart */
    u16 current;                            /* +0x18: the animation shown */
    u16 unusedOne;                          /* +0x1A: 1; read by nothing */
};

/* ---- engine_animator.c */

/* The current animation drawn into sprites 48 down. */
void Animator_Draw(struct Animator *animator, u32 setUp);
/* The animator stopped. */
void Animator_Stop(struct Animator *animator);
/* The current animation restarted. */
void Animator_Restart(struct Animator *animator);
/* Another animation started. */
void Animator_Start(struct Animator *animator, s32 animation);

#endif /* GUARD_ANIMATOR_H */
