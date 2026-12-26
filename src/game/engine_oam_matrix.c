/* rom:0x1455F0..0x1456EC -- the engine layer's sprites: the 32 affine
 * matrices in the OAM shadow's spare halfwords, set from four values, a
 * scale and an angle, two scales, or a matrix in memory (include/
 * engine_oam.h describes the shadow). */
#include "global.h"
#include "engine_oam.h"
#include "fixed_math.h"

/* rom:0x1455F0 -- a matrix from its four values. */
s32 OamMatrix_Set(u32 matrix, s32 pa, s32 pb, s32 pc, s32 pd)
{
    struct OamMatrix *m;

    if (matrix > MATRICES - 1)
        return OAM_FAILED;
    m = &OAM_MATRICES[matrix];
    m->pa = pa;
    m->pb = pb;
    m->pc = pc;
    m->pd = pd;
    return 0;
}

/* rom:0x14561C -- a matrix that scales by scaleX and scaleY (8.8) and
 * turns by angle: the sine and cosine are 1.14. */
s32 OamMatrix_RotateScale(u32 matrix, s32 scaleX, s32 scaleY, s32 angle)
{
    s32 pa, pb, pc, pd;
    struct OamMatrix *m;

    pa = Math_Cos(angle) * scaleX >> 14;
    pb = Math_Sin(angle) * scaleX >> 14;
    pc = -Math_Sin(angle) * scaleY >> 14;
    pd = Math_Cos(angle) * scaleY >> 14;
    if (matrix <= MATRICES - 1)
    {
        m = &OAM_MATRICES[matrix];
        m->pa = pa;
        m->pb = pb;
        m->pc = pc;
        m->pd = pd;
        return 0;
    }
    return OAM_FAILED;
}

/* rom:0x145688 -- a matrix meant to scale only. The cartridge stores the
 * vertical scale in pc and zero in pd, which squashes the sprite onto a
 * line unless a caller passes it on purpose; kept as it is. */
s32 OamMatrix_Scale(u32 matrix, s32 scaleX, s32 scaleY)
{
    s32 pa = scaleX, pb = 0, pc = scaleY, pd = 0;
    struct OamMatrix *m;

    if (matrix <= MATRICES - 1)
    {
        m = &OAM_MATRICES[matrix];
        m->pa = pa;
        m->pb = pb;
        m->pc = pc;
        m->pd = pd;
        return 0;
    }
    return OAM_FAILED;
}

/* rom:0x1456B4 -- a matrix from a 3x3 matrix in memory (its first two
 * rows' first two values, 14.18 brought to 8.8). */
s32 OamMatrix_FromMatrix(u32 matrix, const s32 *from)
{
    s32 pa = from[0] >> 6;
    s32 pb = from[1] >> 6;
    s32 pc = from[3] >> 6;
    s32 pd = from[4] >> 6;
    struct OamMatrix *m;

    if (matrix <= MATRICES - 1)
    {
        m = &OAM_MATRICES[matrix];
        m->pa = pa;
        m->pb = pb;
        m->pc = pc;
        m->pd = pd;
        return 0;
    }
    return OAM_FAILED;
}
