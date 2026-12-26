/* rom:0x100290..0x100414 -- the car's window tint, lit by its heading.
 *
 * The tint chosen (gWindowTint, 0x03005590) picks a colour of the paints'
 * table (sPaintColours, rom:0x1F2138, entry tint * 16 + 268); its red, green
 * and blue are scaled by a light from 16 to 28 (the sine of the heading, or
 * of the garage's turn, halved nine times and made positive) into palette
 * entries 0xC0 and, a quarter turn on, 0xD0: written to the palette's shadow
 * while the screen fades, else to the shadow and the hardware
 * (Palette_SetEntry). Nothing is done in the garage before its third frame
 * nor while the front end leaves. Called by scene_frame.c for the car in the
 * garage and in the race. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "cars.h"
#include "palette.h"
#include "game_state.h"

#define TINT_ENTRY_A    0xC0
#define TINT_ENTRY_B    0xD0
#define LIGHT_LOW       16
#define LIGHT_HIGH      28

/* rom:0x100290 -- the car's two window colours (palette entries TINT_ENTRY_A
 * and TINT_ENTRY_B): the chosen tint lit by the sine of the car's heading
 * (the garage's angle in the garage) and of a quarter turn on, each clamped
 * between LIGHT_LOW and LIGHT_HIGH; written to the shadow palette only while
 * the screen fades. Nothing in the garage before the fade's third step, nor
 * once the screen is leaving. */
void Car_TintWindows(struct World *world, struct Entity *car, bool32 inGarage)
{
    s32 low = LIGHT_LOW;
    s32 high = LIGHT_HIGH;
    s32 tint = gWindowTint;
    s32 red, green, blue;
    s32 angle;
    s32 light;
    s32 r, g, b;
    u16 colour;

    if (inGarage && gPaletteFade.step <= 2)
        return;
    if (gExitCode != 0)
        return;
    colour = sPaintColours[tint * 16 + 268];
    red = (colour & 0x1F) << 3;
    green = (colour & 0x3E0) >> 2;
    blue = (colour & 0x7C00) >> 7;
    if (inGarage)
        angle = gGarageAngle;
    else
        angle = car->heading >> 8;

    light = Math_Sin(angle) >> 9;
    if (light < 0)
        light = -light;
    if (light < low)
        light = low;
    else if (light > high)
        light = high;
    /* matching: the light first in each product */
    r = light * red >> 8;
    g = light * green >> 8;
    b = light * blue >> 8;
    if (gScreenFade != 0)
        gPaletteShadow[TINT_ENTRY_A] = r | (g << 5) | (b << 10);
    else
    {
        /* matching: the stored colour passed on as the call's argument */
        Palette_SetEntry(TINT_ENTRY_A, gPaletteShadow[TINT_ENTRY_A] = r | (g << 5) | (b << 10));
    }

    light = Math_Sin(angle + 0x1000) >> 9;
    if (light < 0)
        light = -light;
    if (light < low)
        light = low;
    else if (light > high)
        light = high;
    /* matching: the light first in each product */
    r = light * red >> 8;
    g = light * green >> 8;
    b = light * blue >> 8;
    if (gScreenFade != 0)
        gPaletteShadow[TINT_ENTRY_B] = r | (g << 5) | (b << 10);
    else
    {
        Palette_SetEntry(TINT_ENTRY_B, gPaletteShadow[TINT_ENTRY_B] = r | (g << 5) | (b << 10));
    }
}
