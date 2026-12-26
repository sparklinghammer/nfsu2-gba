/* The three window tints (augmented build only; scripts/build_augmented.py).
 *
 * The cartridge names three, WINDOW TINT 1 to 3, in its four languages and sells none: the
 * garage's TINTS gives the windows one of the 48 colours of the paints. Here the three
 * follow those colours, as the tint's values 48 to 50: grey glass, each darker than the one
 * before. The paints have no dark grey: their Steel Grey is a blue-green one on glass.
 *
 * They are sold as any look (Shop_BuyLook): for nothing, once the parts' catalogue has
 * reached their gate. The gates are the tints' own, one a level: tint 1 opens with the first
 * sixteen colours, 2 with the next sixteen, 3 with the last.
 *
 * The save. Its six bits could hold 48 to 50, but the cartridge would then read past its
 * tables: bright green glass called HOOD SCOOP 1. So the tint is written there as one of the
 * paints' dark colours, and its number apart, two bits a car, in the six bits that the game
 * leaves at 0 in the fifteenth byte of each car: those of the cars 10 to 15, as the licence
 * has those of the cars 0 to 9 (license.c). With none of the three on any car they stay at
 * 0, and the save is the cartridge's. */
#include "global.h"
#include "career.h"
#include "cars.h"
#include "fixed_math.h"
#include "front_end.h"
#include "game_state.h"
#include "pages.h"
#include "palette.h"
#include "save.h"
#include "screens.h"
#include "text_ids.h"
#include "world.h"

#define COLOURS             48          /* the paints', which the tint shares */
#define TINTS               3
#define IS_TINT(value)      ((u32)((value) - COLOURS) < TINTS)

/* Car_TintWindows's own. */
#define TINT_ENTRY_A        0xC0
#define TINT_ENTRY_B        0xD0
#define LIGHT_LOW           16
#define LIGHT_HIGH          28
#define QUARTER_TURN        0x1000

#define FIRST_CODE_CAR      10
#define CARS_A_CODE         3
#define TINT_BITS           2
#define CODE_AT(car)        (0x40 + 15 * (FIRST_CODE_CAR + (car) / CARS_A_CODE) + 14)
#define CODE_SHIFT(car)     (2 + (car) % CARS_A_CODE * TINT_BITS)   /* above two flags */

/* How bright each glass is, of 256, before the light, which leaves a half of it or more. */
static const u8 sGlass[TINTS] = { 104, 52, 16 };

/* The colour that the cartridge shows in its place: Steel Grey, Steel Blue, the darkest. */
static const u8 sNearestColours[TINTS] = { 27, 16, 24 };

/* What TINTS shows: the paints' names, as before, then the three. */
const u32 sTintTexts[COLOURS + TINTS] =
{
    TEXT_UGBODY_PAINTS1, TEXT_UGBODY_PAINTS2, TEXT_UGBODY_PAINTS3, TEXT_UGBODY_PAINTS4,
    TEXT_UGBODY_PAINTS5, TEXT_UGBODY_PAINTS6, TEXT_UGBODY_PAINTS7, TEXT_UGBODY_PAINTS8,
    TEXT_UGBODY_PAINTS9, TEXT_UGBODY_PAINTS10, TEXT_UGBODY_PAINTS11, TEXT_UGBODY_PAINTS12,
    TEXT_UGBODY_PAINTS13, TEXT_UGBODY_PAINTS14, TEXT_UGBODY_PAINTS15, TEXT_UGBODY_PAINTS16,
    TEXT_UGBODY_PAINTS17, TEXT_UGBODY_PAINTS18, TEXT_UGBODY_PAINTS19, TEXT_UGBODY_PAINTS20,
    TEXT_UGBODY_PAINTS21, TEXT_UGBODY_PAINTS22, TEXT_UGBODY_PAINTS23, TEXT_UGBODY_PAINTS24,
    TEXT_UGBODY_PAINTS25, TEXT_UGBODY_PAINTS26, TEXT_UGBODY_PAINTS27, TEXT_UGBODY_PAINTS28,
    TEXT_UGBODY_PAINTS29, TEXT_UGBODY_PAINTS30, TEXT_UGBODY_PAINTS31, TEXT_UGBODY_PAINTS32,
    TEXT_UGBODY_PAINTS33, TEXT_UGBODY_PAINTS34, TEXT_UGBODY_PAINTS35, TEXT_UGBODY_PAINTS36,
    TEXT_UGBODY_PAINTS37, TEXT_UGBODY_PAINTS38, TEXT_UGBODY_PAINTS39, TEXT_UGBODY_PAINTS40,
    TEXT_UGBODY_PAINTS41, TEXT_UGBODY_PAINTS42, TEXT_UGBODY_PAINTS43, TEXT_UGBODY_PAINTS44,
    TEXT_UGBODY_PAINTS45, TEXT_UGBODY_PAINTS46, TEXT_UGBODY_PAINTS47, TEXT_UGBODY_PAINTS48,
    TEXT_UGWINDOW_TINT1, TEXT_UGWINDOW_TINT2, TEXT_UGWINDOW_TINT3
};

/* ---- the garage */

/* In place of the garage's Steps_FindStep, whose steps end at 48: tint 1 to 3 is of the
 * level 1 to 3, which gives its gate and the number written before its name. */
s32 Tints_FindStep(u16 look, u8 value)
{
    if (look == LOOK_TINT && IS_TINT(value))
        return value - COLOURS + 1;
    return Steps_FindStep(look, value);
}

/* In place of CarMenu_Draw's FrontEnd_DrawRightArrow: dark at the end of the list, which is
 * no longer the paints'. */
void Tints_DrawRightArrow(struct World *world, u16 x, u16 y, u8 large, u8 lit)
{
    if ((s16)gContext->packageField == LOOK_TINT)
        lit = gKeptProfile.partLevels[LOOK_TINT] < COLOURS + TINTS - 1;
    FrontEnd_DrawRightArrow(world, x, y, large, lit);
}

/* ---- the glass */

/* A palette entry given the glass's grey in the light of an angle. */
static void Glass_Light(s32 entry, s32 glass, s32 angle)
{
    s32 light = Math_Sin(angle) >> 9;
    s32 grey;

    if (light < 0)
        light = -light;
    if (light < LIGHT_LOW)
        light = LIGHT_LOW;
    else if (light > LIGHT_HIGH)
        light = LIGHT_HIGH;
    grey = light * glass >> 8;
    gPaletteShadow[entry] = grey | grey << 5 | grey << 10;
    if (gScreenFade == 0)
        Palette_SetEntry(entry, gPaletteShadow[entry]);
}

/* In place of Car_TintWindows, in the garage and in a race: the same light and the same
 * waits, on one of the three. */
void Tints_LightWindows(struct World *world, struct Entity *car, bool32 inGarage)
{
    s32 angle;

    if (!IS_TINT(gWindowTint))
    {
        Car_TintWindows(world, car, inGarage);
        return;
    }
    if ((inGarage && gPaletteFade.step <= 2) || gExitCode != 0)
        return;
    angle = inGarage ? gGarageAngle : car->heading >> 8;
    Glass_Light(TINT_ENTRY_A, sGlass[gWindowTint - COLOURS], angle);
    Glass_Light(TINT_ENTRY_B, sGlass[gWindowTint - COLOURS], angle + QUARTER_TURN);
}

/* ---- the save */

/* In place of Save_Write's Save_Pack: the cars lend it their nearest colours, then what
 * they have is added, and what that adds to the sum. */
void Tints_Pack(u8 *image)
{
    s8 kept[CAR_COUNT];
    s32 car;
    s32 code;

    for (car = 0; car < CAR_COUNT; car++)
    {
        s8 *tint = &gCarProfiles[car].partLevels[LOOK_TINT];

        kept[car] = *tint;
        if (IS_TINT(*tint))
            *tint = sNearestColours[*tint - COLOURS];
    }
    Save_Pack(image);
    for (car = 0; car < CAR_COUNT; car++)
    {
        gCarProfiles[car].partLevels[LOOK_TINT] = kept[car];
        if (!IS_TINT(kept[car]))
            continue;
        code = (kept[car] - COLOURS + 1) << CODE_SHIFT(car);
        image[CODE_AT(car)] |= code;
        *(u32 *)(image + SUM_BYTES) += code;
    }
}

/* In place of Save_Load's Save_Parse. A number that does not go with the car's colour was
 * not written by this build: the colour stays. */
void Tints_Parse(u8 *image)
{
    s32 car;
    s32 tint;

    Save_Parse(image);
    for (car = 0; car < CAR_COUNT; car++)
    {
        s8 *level = &gCarProfiles[car].partLevels[LOOK_TINT];

        tint = image[CODE_AT(car)] >> CODE_SHIFT(car) & ((1 << TINT_BITS) - 1);
        if (tint != 0 && *level == sNearestColours[tint - 1])
            *level = COLOURS + tint - 1;
    }
}
