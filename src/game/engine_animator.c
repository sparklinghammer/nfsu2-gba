/* rom:0x145DF4..0x14625C -- the engine layer's sprite animator (its frame
 * drawn, stopped, restarted, switched to another animation) and a list
 * of sprites, each entry copied into the OAM shadow once a frame. The
 * animator uses sprites 48 down and affine matrices 1 up.
 * A list counts its sprites down from its last one (include/engine_oam.h
 * describes the shadow). */
#include "global.h"
#include "engine_oam.h"
#include "animator.h"
#include "effects.h"
#include "memory.h"

#define ANIMATOR_SPRITES    48

/* The animator's sprites hidden and its states freed. Written once and
 * inlined where the cartridge repeats it. */
static inline void AnimatorRelease(struct Animator *animator)
{
    Oam_HideRange(0, ANIMATOR_SPRITES);
    if (animator->states != NULL)
        Memory_Free(animator->states);
    animator->states = NULL;
}

/* The current animation restarted: its parts shown again, the other
 * sprites left off. Inlined likewise. */
static inline void AnimatorRestart(struct Animator *animator)
{
    struct Animation *animation = &animator->animations[animator->current];
    u32 parts = animation->partCount;
    u32 i;

    AnimatorRelease(animator);
    animator->states = Memory_AllocateBlock(ANIMATOR_SPRITES * sizeof(struct AnimatorState));
    for (i = 0; i < ANIMATOR_SPRITES; i++)
    {
        struct AnimatorState *state = &animator->states[i];

        if (i < parts)
            state->flags = STATE_SHOWN;
    }
}

/* rom:0x145DF4 -- the current animation drawn into sprites 48 down: each
 * part placed (or hidden), then either set up whole (`setUp`: shape,
 * palette and tiles) or brought up to date (its frame's tiles when the
 * frame changed, its blending, and an affine matrix from 1 up when it
 * turns or scales). */
void Animator_Draw(struct Animator *animator, u32 setUp)
{
    u32 current = animator->current;
    struct AnimatorState *state = animator->states;
    struct Animation *animation = &animator->animations[current];
    u32 parts = animation->partCount;
    struct AnimatorPart *part = &animator->parts[animation->firstPart];
    s32 x = animation->x;
    s32 y = animation->y;
    s32 matrix = 1;
    u32 sprite = ANIMATOR_SPRITES;
    u32 i;
    struct AnimatorFrame *frame;

    for (i = 0; i < parts; i++)
    {
        /* matching: both sums first, kept to 16 bits, then each one
         * sign-extended and moved by the state's offset */
        u16 sumX = part->x + x;
        u16 sumY = part->y + y;
        s32 partX = (s16)sumX;
        s32 spriteX = (u16)(partX + state->dx);
        s32 partY = (s16)sumY;
        s32 spriteY = (u16)(partY + state->dy);

        if (state->flags & STATE_SHOWN)
            Oam_SetPosition(sprite, spriteX, spriteY);
        else
            Oam_Hide(sprite);
        if (setUp)
        {
            frame = &animator->frames[part->frame];
            Oam_SetTile(sprite, part->tile);
            Oam_SetShape(sprite, part->kind);
            Oam_SetAffineIndex(sprite, 0);
            if (part->palette == PALETTE_256)
                Oam_SetColours256(sprite, TRUE);
            else
                Oam_SetColours256(sprite, FALSE);
            Oam_SetPalette(sprite, part->palette);
            Oam_SetAffineMode(sprite, OAM_PLAIN);
            Oam_SetFlips(sprite, 1);
            if (part->palette == PALETTE_256)
                Oam_CopyTiles(part->tile, 1, animator->tiles + frame->offset,
                              (frame->width * frame->height) >> 5);
            else
                Oam_CopyTiles(part->tile, 0, animator->tiles + frame->offset,
                              (frame->width * frame->height) >> 6);
        }
        else
        {
            frame = &animator->frames[part->frame];
            if (state->frame != state->shownFrame)
            {
                frame += state->frame;
                state->shownFrame = state->frame;
                if (part->palette == PALETTE_256)
                {
                    Oam_CopyTiles(part->tile, 1, animator->tiles + frame->offset,
                                  (frame->width * frame->height) >> 5);
                }
                else
                {
                    Oam_SetPalette(sprite, frame->palette);
                    Oam_CopyTiles(part->tile, 0, animator->tiles + frame->offset,
                                  (frame->width * frame->height) >> 6);
                }
            }
            if (state->flags & STATE_BLENDED)
                Oam_SetMode(sprite, OAM_BLENDED);
            else
                Oam_SetMode(sprite, OAM_OPAQUE);
            if (state->angle != 0)
            {
                Oam_SetAffineMode(sprite, OAM_AFFINE);
                Oam_SetAffineIndex(sprite, matrix);
                if (state->scaleX == 0 || state->scaleY == 0)
                    OamMatrix_RotateScale(matrix++, 256, 256, state->angle);
                else
                    OamMatrix_RotateScale(matrix++, state->scaleX, state->scaleY, state->angle);
            }
            else if (state->scaleX != 0 || state->scaleY != 0)
            {
                Oam_SetAffineMode(sprite, OAM_AFFINE);
                Oam_SetAffineIndex(sprite, matrix);
                OamMatrix_RotateScale(matrix++, state->scaleX, state->scaleY, 0);
            }
            else
            {
                Oam_SetAffineIndex(sprite, 0);
            }
        }
        part++;
        sprite--;
        state++;
    }
}

/* rom:0x146050 -- the animator stopped. */
void Animator_Stop(struct Animator *animator)
{
    AnimatorRelease(animator);
}

/* rom:0x146070 -- the current animation restarted. */
void Animator_Restart(struct Animator *animator)
{
    AnimatorRestart(animator);
}

/* rom:0x1460BC -- another animation started. */
void Animator_Start(struct Animator *animator, s32 animation)
{
    animator->current = animation;
    AnimatorRestart(animator);
}

/* rom:0x146108 -- the list's entries copied into the shadow: an active one
 * set field by field (its own affine matrix when it turns or scales), an
 * inactive one hidden. */
void SpriteList_Flush(struct EffectGroup *list)
{
    s32 count = list->count;
    struct Effect *entry = list->entries;
    s32 sprite = list->lastSprite;

    for (; count != 0; count--, entry++, sprite--)
    {
        if (entry->active == 1)
        {
            Oam_SetPosition(sprite, entry->x, entry->y);
            Oam_SetTile(sprite, entry->frame);
            Oam_SetShape(sprite, entry->kind);
            if (entry->flags & EFFECT_BLENDED)
                Oam_SetMode(sprite, OAM_BLENDED);
            else
                Oam_SetMode(sprite, OAM_OPAQUE);
            if (entry->flags & EFFECT_FLAT)
            {
                Oam_SetAffineMode(sprite, OAM_PLAIN);
                Oam_SetAffineIndex(sprite, 0);
            }
            else
            {
                Oam_SetAffineIndex(sprite, sprite & 31);
                OamMatrix_RotateScale(sprite & 31, entry->scaleX, entry->scaleY, entry->angle);
                Oam_SetAffineMode(sprite, OAM_AFFINE_DOUBLE);
            }
            if (entry->palette == PALETTE_256)
            {
                Oam_SetColours256(sprite, TRUE);
            }
            else
            {
                Oam_SetColours256(sprite, FALSE);
                Oam_SetPalette(sprite, entry->palette);
            }
            if (entry->flags & EFFECT_ONCE)
                entry->active = 0;
        }
        else
        {
            Oam_Hide(sprite);
        }
    }
}

/* rom:0x1461DC -- a list of `count` cleared entries from sprite `last`
 * down, or NULL when the heap is full. */
struct EffectGroup *SpriteList_Create(struct EffectGroup *list, s32 count, s32 last)
{
    u32 bytes;

    list->count = count;
    list->lastSprite = last;
    bytes = count * sizeof(struct Effect);
    list->entries = Memory_AllocateBlock(bytes);
    if (list->entries == NULL)
        return NULL;
    Memory_Fill(list->entries, 0, bytes, BY_HALFWORDS);
    return list;
}

/* rom:0x14620C -- the list's entries freed. */
void SpriteList_Free(struct EffectGroup *list)
{
    Memory_Free(list->entries);
}

/* rom:0x146218 -- the list's first unused entry, marked shown, or NULL
 * when all are in use. The name comes from the sound-effect survey: the
 * effects take their entries from such a list (gEffectGroup). */
struct Effect *Effects_SpawnRefused(struct EffectGroup *list)
{
    s32 count = list->count;
    struct Effect *entry = list->entries;

    for (; count != 0; count--, entry++)
    {
        if (entry->active == 0)
        {
            entry->active = 1;
            return entry;
        }
    }
    return NULL;
}

/* rom:0x14623C -- entry `index` of the list given back. */
void SpriteList_Release(struct EffectGroup *list, s32 index)
{
    if (index < list->count && list->entries != NULL)
        list->entries[index].active = 0;
}
