/* rom:0x14DF5C..0x14DFB0 -- a textured span of the ARM renderer written in
 * halfwords: the texel at (u >> 9, v >> 9) of a texture whose rows are
 * 1 << shift texels long, then u and v stepped. ARM C, compiled as
 * render_reciprocal.c is (src/cflags.csv). Its byte-wide twin,
 * Render_DrawFlatSpan, is in render_flat.c (written with explicit register
 * variables); the span after this one is render_span8.c. Readings by the
 * code. */
#include "global.h"
#include "render.h"

/* rom:0x14DF5C -- count texels of texture written to dest, one halfword
 * each. The index is the row's start plus the column, in that order: the
 * column first gives another operand order. */
void Render_SpanTexels16(const struct Span *span, const u16 *texture, u16 *dest, s32 count)
{
    s32 u = span->u;
    s32 v = span->v;
    s32 du = span->du;
    s32 dv = span->dv;
    s32 shift = span->shift;

    for (; count != 0; count--)
    {
        *dest++ = texture[((v >> 9) << shift) + (u >> 9)];
        u += du;
        v += dv;
    }
}
