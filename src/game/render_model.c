/* rom:0x14CED0..0x14D034 -- the ARM renderer's models: their polygons drawn
 * once Render_ModelBegin (0x0814CD58, asm/render_model_begin.s)
 * has projected their points. ARM C, compiled as render_reciprocal.c is
 * (src/cflags.csv). The name is Underground 1's routine's place in the
 * drawing (docs/NFSU2_DECOMPILATION.md): this is the whole drawing of a
 * model. */
#include "global.h"
#include "render.h"

s32 Render_ModelBegin(const struct ModelDraw *draw);

/* rom:0x14CED0 -- the model's points projected, then each of its polygons
 * that faces the eye (by the turn from its second vertex to its third)
 * handed to the drawer; 0 always. A textured model without texture points
 * is not drawn.
 * matching: the three vertices are reached through pointers; the polygon
 * is declared before what it is drawn with (the stack's order). */
s32 Render_ModelEnd(const struct ModelDraw *draw)
{
    struct Polygon polygon;
    struct TexturedDraw span;
    const struct Model *model = draw->model;
    const struct RaceScreen *screen = draw->screen;
    s32 count;
    const u16 *indices;
    const u16 *texIndices;
    const struct TexPoint *texPoints;
    const u8 *sizes;
    const struct ScreenPoint *projected;

    if (!Render_ModelBegin(draw))
        return 0;
    count = model->polygonCount;
    indices = draw->indices + model->firstIndex;
    texIndices = draw->texIndices + model->firstTexIndex;
    texPoints = draw->texPoints;
    sizes = draw->sizes + model->firstSize;
    projected = draw->projected;
    if (model->flags & MODEL_TEXTURED)
    {
        if (texPoints == NULL)
            return 0;
        texPoints += model->firstTexPoint;
    }
    span.screen = screen;
    span.shape.polygon = &polygon;
    span.widthShift = draw->widthShift;
    span.textureHeight = draw->textureHeight;
    span.texture = draw->texture;
    for (; count != 0; count--)
    {
        const struct ScreenPoint *p0 = &projected[indices[0]];
        const struct ScreenPoint *p1 = &projected[indices[1]];
        const struct ScreenPoint *p2 = &projected[indices[2]];
        s32 turn = (p2->x - p0->x) * (p1->y - p0->y) - (p1->x - p0->x) * (p2->y - p0->y);
        s32 size = *sizes++;

        if (turn >= 0)
        {
            polygon.count = size;
            polygon.indices = indices;
            polygon.points = projected;
            polygon.texIndices = texIndices;
            polygon.clip = 0;
            polygon.texPoints = texPoints;
            Render_DrawTexturedPolygon(&span);
        }
        indices += size;
        texIndices += size;
    }
    return 0;
}
