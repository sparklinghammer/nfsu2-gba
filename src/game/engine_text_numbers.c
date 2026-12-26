/* rom:0x147320..0x14752C -- the engine layer's number and string
 * helpers: a race time written as "MM:SS" and a whole number written in
 * decimal (both through the IWRAM division), and a string appended or
 * copied with its length answered. The results tables write their times
 * with the first (src/game/results_table.c), the garage its prices and
 * counts with the second. Then the layer stepper, Layers_Animate: each
 * animated, scrolling layer's clock and frame, and its position, which
 * follows the camera or moves by the layer's velocity. Nothing calls it. */
#include "global.h"
#include "world.h"
#include "text.h"
#include "engine_calls.h"
#include "race.h"

#define LARGEST_POWER       1000000     /* the first digit's place, 7 digits */

/* rom:0x147320 -- `time` in hundredths of a second, its sign dropped and
 * held to 59:59:99, written to `out` as "MM:SS" and a terminator (the
 * hundredths dropped; src/game/engine_text_format.c writes them). */
void Time_FormatMinutes(u8 *out, s32 time)
{
    s32 minutes;
    s32 seconds;

    if (time < 0)
        time = -time;
    if (time > LONGEST_TIME)
        time = LONGEST_TIME;

    time = DIVIDE(time, 100);
    minutes = DIVIDE(time, 60);
    seconds = gDivisionRemainder;

    *out++ = DIVIDE(minutes, 10) + '0';
    *out++ = gDivisionRemainder + '0';
    *out++ = ':';
    *out++ = DIVIDE(seconds, 10) + '0';
    *out = gDivisionRemainder + '0';
    out[1] = '\0';
}

/* rom:0x14739C -- `value` written to `out` in decimal with a terminator:
 * a minus sign when negative, then its digits without leading zeros (up
 * to seven). */
void Text_FormatDecimal(u8 *out, s32 value)
{
    s32 leading = TRUE;
    s32 place = LARGEST_POWER;
    s32 i;

    if (value < 0)
    {
        *out++ = '-';
        value = -value;
    }
    if (value <= 9)
    {
        out[0] = value + '0';
        out[1] = '\0';
        return;
    }
    for (i = 0; i < 7; i++)
    {
        s32 digit = DIVIDE(value, place);

        if (digit != 0 || !leading)
        {
            leading = FALSE;
            *out++ = digit + '0';
        }
        value = gDivisionRemainder;
        place /= 10;
    }
    *out = '\0';
}

/* rom:0x147424 -- `text` appended to `string`; the joined string's
 * length answered. */
s32 Text_Append(u8 *string, const u8 *text)
{
    s32 length = 0;

    while (*string != '\0')
    {
        length++;
        string++;
    }
    for (;;)
    {
        *string++ = *text;
        if (*text == '\0')
            break;
        length++;
        text++;
    }
    return length;
}

/* rom:0x14744C -- `text` copied to `out`; its length answered. */
s32 Text_CopyCounted(u8 *out, const u8 *text)
{
    s32 length = 0;

    for (;;)
    {
        *out++ = *text;
        if (*text == '\0')
            break;
        text++;
        length++;
    }
    return length;
}

#define LAYER_FOLLOWS_CAMERA    8
#define CLOCK_TICK              0x100

/* rom:0x147468 -- `count` layers stepped: their clocks and frames, and
 * their positions.
 * matching: the places are read as u16 where the structures have s16, which
 * the renderer reads. Each branch writes its y as it writes its x, and agbcc's
 * cross-jumping merges the two "& ((height << 8) - 1)" tails into the
 * one the camera's branch jumps to. The other branch's sums are then made
 * in 16 bits, a halfword of the state read straight into the addition
 * (state->x, then state->y), and reload1.c loads both into the next of
 * its spill registers, taken in turn (r0, r1, r2, r4): r4, then r0, so
 * that the counter's 1 comes in r1, as on the cartridge. A shared s32 y
 * stored once after both branches gives the same instructions with y in
 * a register of its own, and the 1 in r0. */
void Layers_Animate(const struct PictureEntry *layer, struct TextureAnimation *state, u32 count,
                    s32 cameraX, s32 cameraY)
{
    u32 i;

    for (i = 0; i < count; layer++, state++, i++)
    {
        u16 flags = layer->flags;
        s32 speed = layer->speed;

        if (speed < 0)
            speed = (Random_Next() * -speed) >> 16;
        state->time += speed;
        if (state->time > 0xFF)
        {
            state->time -= CLOCK_TICK;
            state->frame = state->frame + layer->frameStep;
            if (state->frame >= layer->frames * layer->frameStep)
                state->frame = 0;
        }
        if (flags & LAYER_FOLLOWS_CAMERA)
        {
            state->scrollX = (-(cameraX * layer->parallaxX) >> 8) & ((layer->width << 8) - 1);
            state->scrollY = ((cameraY * layer->parallaxY) >> 8) & ((layer->height << 8) - 1);
        }
        else
        {
            state->scrollX = ((u16)state->scrollX + (u16)layer->scrollX)
                             & ((layer->width << 8) - 1);
            state->scrollY = ((u16)state->scrollY + (u16)layer->scrollY)
                             & ((layer->height << 8) - 1);
        }
    }
}
