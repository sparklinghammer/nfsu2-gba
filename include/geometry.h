/* Two plain shapes every part of the game uses. */
#ifndef GUARD_GEOMETRY_H
#define GUARD_GEOMETRY_H

/* A place, a way or a speed on the plan: the height is left out. */
struct Point2
{
    s32 x;                      /* +0x00 */
    s32 z;                      /* +0x04 */
};

/* A rectangle of the screen. The renderer stops before its right and bottom;
 * engine_line.c and engine_picture.c draw up to them. */
struct Window
{
    s32 left;                   /* +0x00 */
    s32 top;                    /* +0x04 */
    s32 right;                  /* +0x08 */
    s32 bottom;                 /* +0x0C */
};

#endif /* GUARD_GEOMETRY_H */
