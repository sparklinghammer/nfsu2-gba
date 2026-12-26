/* NOT MATCHED. Render_DrawEntities (rom:0x14AA98, 1,296 bytes): the
 * entities of the list Render_AddEntities sorted from the farthest, drawn in
 * that order into the box (or the whole screen for an entity whose flag 1
 * says so). Each entity is turned into the view; then
 * - a portal entity (flag 16) nearer than 13,999 draws its own box with
 *   Render_DrawBox, its sector being the entity's kind;
 * - any other entity nearer than 9,999 whose height on screen reaches the
 *   box's rows is marked drawn (flag 4) and drawn as a scaled picture
 *   (Render_DrawScaledPicture, 0x0814D67C) when it has no model or is far
 *   (beyond 4,096), else as one or two models (Render_ModelEnd), the second
 *   given by the field at +0x64. The sprite record is chosen by detail and
 *   by the entity's animation frame.
 * Render_DrawBox (render_box.c) calls it. Kept so that the next try starts
 * from it, not part of the build. Written on 2026-11-26
 * (two-hundred-and-thirty-eighth batch, docs/NFSU2_DECOMPILATION.md); ARM C,
 * to be compiled as src/game/render_reciprocal.c is.
 *
 * What matches: the head (the list's first entity, the screen's centre and
 * focal length and the view spilled in the cartridge's order), the screen
 * bounds, the portal box and the frame of 140 bytes. The frame proves two
 * unions declared for the whole routine: the portal's box, the picture and
 * the model's drawing structure all sit at sp + 72, the picture's rectangle
 * and the models' two lists at sp + 40 (32 bytes, 16 of them never
 * touched); block-scoped variables get slots of their own (176 bytes).
 * What does not (117 lines, 1,300 bytes for 1,296, after a hill climb over
 * the order of twelve groups of statements, two-hundred-and-thirty-ninth
 * batch): the registers. The cartridge keeps the entity's flags in r5 and
 * spills the texture's address to the stack, and it reads the entity's kind
 * twice, before and after the flags are marked; this build keeps the
 * texture in r9 and the flags in r8. The sprite's half size is
 * (scale << 9) >> 16 there, not folded into the scale's shift.
 *
 * Reworked in the four-hundred-and-forty-first batch: 96 lines (53
 * with the registers masked), from 117 and 75; 1,300 bytes for 1,296.
 * Four changes, each read in the cartridge:
 * - the kind's first read is the test's own (`entity->kind != 0 &&
 *   lod > 4096`), the variable is read once, after the sprite's
 *   step. The cartridge reads +0x36 at 0x0814AC9C, stores the drawn
 *   mark at 0x0814ACAC and reads +0x36 again at 0x0814ACD4. agbcc's
 *   gcse kills a load only on a store that true_dependence says may
 *   overlap it, and the mark at +0x0A cannot: read into the variable
 *   both times (or once before the mark), the two loads are one
 *   expression and PRE keeps the first. Read in the test, the load is
 *   a HImode move (insn 337 of the .gcse dump), the variable's a sign
 *   extension (insn 393): two expressions, two loads;
 * - the model number is a variable of its own (`model`), so that the
 *   kind is set once; the flags now live in r5, as there;
 * - the second model's test is `second != 0`, the one-model arm in
 *   the else: the cartridge's `beq` at 0x0814AE74 jumps to that arm,
 *   placed last (0x0814AECC);
 * - the picture's fields are written in the cartridge's order (shift,
 *   rectangle, its four sides, texture, then u, v, width and height,
 *   the texture's height) through a pointer to the part: the
 *   cartridge computes `add ip, sp, #88` before the small size's test
 *   and writes the part with `str r0, [ip]` and `stmib ip, {r0, r9,
 *   sl}`. Written straight into draw.picture.part: 163 lines.
 * And the previous picture's size is width * height (+0x0C loaded
 * first). Left: the kind in sl where the cartridge has r5, the texture
 * in r9 where the cartridge spills it (sp + 4, screen at sp + 0), and
 * the registers that follow. Without effect: the mark's five spellings
 * (through `world->entities[index]`: 220 lines; `flags | 4`: 138 lines
 * at 1,296 bytes), the test's read as `entity->kind`, `(s16)` or
 * `(u16)`, the mark before or after the lod's test, the texture's
 * declaration at 20 places and the kind's at 14 (none below 96).
 * Scratch re441.py to
 * re441h.py; the form before the kind's change (98 lines) keeps the
 * cartridge's 1,296 bytes.
 *
 * Reworked in the four-hundred-and-forty-second batch: 59 lines (39
 * with the registers masked), from 96 and 53; 1,288 bytes for 1,296.
 * Three changes:
 * - `kind++` in place again, without `model`: the cartridge adds to
 *   the kind's own register (`addge r5, r5, #1` at 0x0814AE60). The
 *   kind's two sets raise its priority above the width's, and it
 *   takes r5 as there (85 lines, 1,296 bytes);
 * - `lod = depth` right after the depth is computed, `lod` declared
 *   with the entity's locals: the cartridge tests 13,999 and 9,999 on
 *   ip (0x0814ABE8, 0x0814AC38), the register that then becomes the
 *   level of detail (`movne ip, #0` at 0x0814AC98), while the depth
 *   itself is spilled (`str ip, [sp, #8]`) and reloaded in the
 *   picture's branch (`ldr r2, [sp, #8]` at 0x0814AD40). With the copy
 *   made there, the depth's tests read the copy's register (66 lines);
 *   the same copy after the screen's bounds, 99;
 * - the sprite's half size before its row (`lsl r3, r3, #9; asr r0,
 *   r3, #16` before the row's add at 0x0814AC68).
 * Left: the texture in r9 where the cartridge spills it, the width in
 * r8 (r9 there) and the picture's right side spilled (r8 there). Without
 * effect: the reciprocal table not const; the picture's scale reused
 * (182 lines); the early tests or the first reciprocal written with
 * `lod` (66 each); the texture's assignment in two other shapes (64 to
 * 142); the picture's nine declarations in 60 orders on the 85-line
 * text (84 at best) and 200 on this one (58 at best, with more lines
 * masked). Scratch re442.py to re442e.py.
 *
 * Read in the four-hundred-and-forty-third batch: the small sprite's
 * test. The cartridge branches twice (`blt` at 0x0814ADD0, then
 * `cmp r5, #0; bne` at 0x0814ADD8) and the flag's test a third time,
 * all three to 0x0814AE04; agbcc here makes `cmpge r5, #0` of the
 * first two. The test written seven other ways (> 4095, unsigned, !kind,
 * the kind first, the operands negated, `== 0` on the flag): 59 each;
 * the flag first, 67. Read from memory (`entity->kind == 0`), so that
 * fold keeps the && a short circuit: 142 lines (1,284 bytes); the
 * earlier `kind == 0 || lod > 4096` read from memory too, 85 to 162.
 * Scratch re443.py, re443b.py.
 *
 * To try it: a file of its own at 0x14AA98, its cflags.csv row as
 * render_reciprocal.c's; the scratchpad generator of the climb took the
 * statement groups of this text. */
#include "global.h"

extern const s32 sReciprocals[];
extern s32 gDrawListFirst;

struct RenderEntity
{
    u8 unknown_00[0x04];
    u16 nextDrawn;              /* +0x04 */
    u8 unknown_06[0x0A - 0x06];
    u16 flags;                  /* +0x0A */
    s32 x;                      /* +0x0C */
    s32 y;                      /* +0x10 */
    s32 z;                      /* +0x14 */
    u8 unknown_18[0x36 - 0x18];
    s16 kind;                   /* +0x36 */
    u8 unknown_38[0x44 - 0x38];
    u16 animationTime;          /* +0x44: in 256ths of a frame */
    u16 frame;                  /* +0x46 */
    u16 sprite;                 /* +0x48 */
    u8 unknown_4A[0x64 - 0x4A];
    s16 second;                 /* +0x64 */
    u8 unknown_66[0x70 - 0x66];
    s16 scale;                  /* +0x70 */
    u8 unknown_72[0x84 - 0x72];
    u32 texture;                /* +0x84 */
    u8 part;                    /* +0x88 */
    u8 unknown_89[0xA4 - 0x89];
};

struct RenderSprite
{
    u8 unknown_00[0x02];
    u16 flags;                  /* +0x02 */
    u8 unknown_04[0x08 - 0x04];
    u32 offset;                 /* +0x08 */
    u16 width;                  /* +0x0C */
    u16 height;                 /* +0x0E */
    u8 unknown_10[0x1A - 0x10];
    u16 smallWidth;             /* +0x1A */
    u16 smallHeight;            /* +0x1C */
    u8 shift;                   /* +0x1E */
    u8 unknown_1F[0x24 - 0x1F];
};

struct RenderRect { s32 left, top, right, bottom; };

struct RenderScreen
{
    u8 unknown_00[0x04];
    struct RenderRect *rect;    /* +0x04 */
    s16 centreX;                /* +0x08 */
    s16 centreY;                /* +0x0A */
    u8 unknown_0C[0x1C - 0x0C];
    s32 focal;                  /* +0x1C */
};

struct RenderView { s32 m[9]; s32 t[3]; };

struct RenderBox
{
    u16 sector;                 /* +0x00 */
    s16 left;                   /* +0x02 */
    s16 right;                  /* +0x04 */
    s16 top;                    /* +0x06 */
    s16 bottom;                 /* +0x08 */
    u16 flags;                  /* +0x0A */
    u16 kind;                   /* +0x0C */
    u16 parent;                 /* +0x0E */
};

struct RenderWorld
{
    u8 unknown_00[0x04];
    u32 texels;                         /* +0x04 */
    u8 unknown_08[0x24 - 0x08];
    struct RenderSprite *sprites;       /* +0x24 */
    u8 unknown_28[0x3C - 0x28];
    struct RenderEntity *entities;      /* +0x3C */
    u8 unknown_40[0x50 - 0x40];
    struct RenderScreen *screen;        /* +0x50 */
    const struct RenderView *view;      /* +0x54 */
    s16 screenLeft;                     /* +0x58 */
    s16 screenRight;                    /* +0x5A */
    u8 unknown_5C[0x7C - 0x5C];
    u8 *models;                         /* +0x7C: 40 bytes each */
    u32 modelPoints;                    /* +0x80 */
    u32 modelIndices;                   /* +0x84 */
    u32 modelTexIndices;                /* +0x88 */
    u8 unknown_8C[0x90 - 0x8C];
    u32 modelTexPoints;                 /* +0x90 */
    u8 unknown_94[0x9C - 0x94];
    u32 modelSizes;                     /* +0x9C */
    u32 modelProjected;                 /* +0xA0: the models' points on screen */
    u8 unknown_A4[0xE2 - 0xA4];
    u16 left;                           /* +0xE2 */
    u16 right;                          /* +0xE4 */
    u16 top;                            /* +0xE6 */
    u16 bottom;                         /* +0xE8 */
    u8 unknown_EA[0xFC - 0xEA];
    u8 *parts;                          /* +0xFC: 48 bytes each */
};

struct RenderPart { s32 u, v, width, height, unknown_10; };

struct RenderPicture
{
    u8 unknown_00[0x08];
    struct RenderScreen *surface;       /* +0x08 */
    struct RenderRect *rect;            /* +0x0C */
    struct RenderPart part;             /* +0x10 */
    u16 shift;                          /* +0x24 */
    u16 textureHeight;                  /* +0x26 */
    u32 texture;                        /* +0x28 */
};

struct ModelDraw
{
    u8 unknown_00[0x08];
    struct RenderScreen *screen;        /* +0x08 */
    u8 *model;                          /* +0x0C */
    u32 points;                         /* +0x10 */
    u32 texPoints;                      /* +0x14 */
    u8 unknown_18[0x20 - 0x18];
    u32 indices;                        /* +0x20 */
    u32 texIndices;                     /* +0x24 */
    u8 unknown_28[0x2C - 0x28];
    u32 sizes;                          /* +0x2C */
    u32 projected;                      /* +0x30 */
    u32 texture;                        /* +0x34 */
    u16 widthShift;                     /* +0x38 */
    u16 textureHeight;                  /* +0x3A */
    u8 *part;                           /* +0x3C */
    s32 focal;                          /* +0x40 */
};

void Render_DrawBox(struct RenderWorld *world, struct RenderBox *box, s32 pass);
s32 Render_DrawScaledPicture(struct RenderPicture *picture, struct RenderWorld *world);
s32 Render_ModelEnd(struct ModelDraw *draw);

#define NONE 0xFFFF

void Render_DrawEntities(struct RenderWorld *world, struct RenderBox *box)
{
    union
    {
        struct RenderBox box;
        struct RenderPicture picture;
        struct ModelDraw model;
    } draw;
    union
    {
        struct RenderRect rect;
        struct
        {
            u16 models[2];
            u16 parts[2];
        } list;
        u8 unused[32];
    } shape;
    s32 centreX, centreY, focal;
    const struct RenderView *view;
    s32 px, py, depth;
    u32 texture;
    struct RenderScreen *screen;
    u32 index = gDrawListFirst;

    centreX = world->screen->centreX;
    centreY = world->screen->centreY;
    focal = world->screen->focal;
    view = world->view;
    while (index != NONE)
    {
        struct RenderEntity *entity = &world->entities[index];
        u32 flags = entity->flags;
        s32 x, z;
        u32 left, right, top, bottom;
        s32 lod;

        if (flags & 1)
        {
            world->screen->rect->left = world->screenLeft;
            screen = world->screen;
            world->left = world->screenLeft;
            world->right = world->screenRight;
            world->screen->rect->right = world->screenRight;
        }
        else
        {
            world->left = box->left;
            world->screen->rect->left = box->left;
            world->screen->rect->right = box->right;
            world->right = box->right;
            screen = world->screen;
        }
        x = view->t[0] + (entity->x >> 8);
        z = view->t[2] + (entity->z >> 8);
        px = (x * view->m[0] + z * view->m[6]) >> 14;
        left = world->left;
        right = world->right;
        top = world->top;
        depth = (x * view->m[2] + z * view->m[8]) >> 14;
        lod = depth;
        py = view->t[1] + (entity->y >> 8);
        bottom = world->bottom;
        if (flags & 16)
        {
            if ((u32)depth <= 13999)
            {
                draw.box.kind = 0;
                draw.box.flags = 0;
                draw.box.parent = NONE;
                draw.box.sector = entity->kind;
                draw.box.left = left;
                draw.box.right = right;
                draw.box.top = top;
                draw.box.bottom = bottom;
                Render_DrawBox(world, &draw.box, 0);
            }
        }
        else if ((u32)depth <= 9999)
        {
            s32 scale = sReciprocals[depth] * focal >> 8;
            s32 size = (scale << 9) >> 16;
            s32 y = centreY + (scale * py >> 16);

            if (y > (s32)(top - size) && y < (s32)(bottom + size))
            {
                struct RenderSprite *sprite = &world->sprites[entity->sprite];
                s32 kind;
                s32 scaled;

                entity->flags |= 4;
                if (flags & 2)
                    lod = 0;
                if (entity->kind != 0 && lod > 4096)
                {
                    if (flags & 64)
                        lod = 512;
                    else
                        sprite++;
                }
                sprite += entity->frame + (entity->animationTime >> 8);
                kind = entity->kind;
                scaled = entity->scale;
                if (flags & 8)
                {
                    texture = entity->texture;
                    if (lod > 4096)
                        texture += sprite[-1].width * sprite[-1].height;
                }
                else
                    texture = world->texels + sprite->offset;
                if (kind == 0 || lod > 4096)
                {
                    s32 width = sprite->width;
                    s32 halfWidth = scaled * width;
                    s32 s = sReciprocals[depth] * focal >> 8;
                    s32 height = sprite->height;
                    s32 sl = centreX + ((px - (halfWidth >> 9)) * s >> 16);
                    s32 tall = scaled * height;
                    s32 sr = centreX + ((px + (halfWidth >> 9)) * s >> 16);
                    s32 st = centreY + ((py - ((tall >> 9) << 1)) * s >> 16);
                    s32 sb = centreY + (py * s >> 16);
                    struct RenderPart *part = &draw.picture.part;

                    draw.picture.surface = screen;
                    if (sprite->smallWidth != 0 || sprite->smallHeight != 0)
                    {
                        width = sprite->smallWidth;
                        height = sprite->smallHeight;
                    }
                    if (depth >= 4096 && kind == 0 && !(sprite->flags & 16))
                    {
                        sprite++;
                        width >>= 2;
                        height >>= 2;
                        texture = world->texels + sprite->offset;
                    }
                    draw.picture.shift = sprite->shift;
                    draw.picture.rect = &shape.rect;
                    shape.rect.left = sl;
                    shape.rect.top = st;
                    shape.rect.right = sr;
                    shape.rect.bottom = sb;
                    draw.picture.texture = texture;
                    part->u = 0;
                    part->v = 0;
                    part->width = width;
                    part->height = height;
                    draw.picture.textureHeight = sprite->height;
                    Render_DrawScaledPicture(&draw.picture, world);
                }
                else
                {
                    s32 n, i;
                    u32 part = entity->part;

                    if (lod >= 512)
                        kind++;
                    if (part != 255)
                    {
                        s32 second = entity->second;

                        if (second != 0)
                        {
                            if (second < 0)
                            {
                                shape.list.models[0] = -second;
                                shape.list.models[1] = kind - 1;
                                shape.list.parts[0] = entity->part + 1;
                                shape.list.parts[1] = entity->part;
                            }
                            else
                            {
                                shape.list.models[0] = kind - 1;
                                shape.list.models[1] = second;
                                shape.list.parts[0] = entity->part;
                                shape.list.parts[1] = entity->part + 1;
                            }
                            n = 2;
                        }
                        else
                        {
                            shape.list.models[0] = kind - 1;
                            shape.list.parts[0] = entity->part;
                            n = 1;
                        }
                        draw.model.screen = screen;
                        draw.model.texture = texture;
                        draw.model.points = world->modelPoints;
                        draw.model.projected = world->modelProjected;
                        draw.model.indices = world->modelIndices;
                        draw.model.texIndices = world->modelTexIndices;
                        draw.model.texPoints = world->modelTexPoints;
                        draw.model.sizes = world->modelSizes;
                        draw.model.widthShift = sprite->shift;
                        draw.model.focal = focal;
                        draw.model.textureHeight = sprite->height;
                        for (i = 0; i < n; i++)
                        {
                            draw.model.part = world->parts + shape.list.parts[i] * 48;
                            draw.model.model = world->models + shape.list.models[i] * 40;
                            Render_ModelEnd(&draw.model);
                        }
                    }
                }
            }
        }
        index = entity->nextDrawn;
    }
}
