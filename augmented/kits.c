/* The three performance kits (augmented build only; scripts/build_augmented.py): STREET,
 * PRO and EXTREME, which the cartridge only names, sell a whole level of packages at once.
 * They are three more rows of PERFORMANCE, under its ten groups.
 *
 * A kit costs what its packages cost one by one, by the shop's own rules (Shop_BuyPart):
 * four points for each that the player does not own, nothing for the others, and no sale
 * while the catalogue keeps the level closed. Where the car has as good a package or a
 * better one, that one stays and nothing is sold. The mini-games' prizes are left out. What
 * a kit writes is what the packages write: it has no memory of its own, and the cartridge
 * reads the save. */
#include "global.h"
#include "career.h"
#include "cars.h"
#include "engine_oam.h"
#include "front_end.h"
#include "game_state.h"
#include "menu_common.h"
#include "message_box.h"
#include "pictures.h"
#include "save.h"
#include "screens.h"
#include "sound_driver.h"
#include "text.h"
#include "text_ids.h"
#include "world.h"
#include "extras.h"

#define KITS                3           /* a kit's number is its level's, less one */
#define ROWS                (PACKAGES_COUNT + KITS)
#define ROWS_SHOWN          8
#define PACKAGE_PRICE       4           /* Shop_BuyPart's */

/* Performance_Draw's own places. */
#define FIRST_ROW_Y         40
#define GAUGES_A_ROW        3
#define ARROW_X             228
#define ARROW_DOWN_Y        124

/* NEW SOUNDS' chime for what is bought (sounds.c, out of another feature's reach). */
#define EFFECT_CHIME        14
#define CHIME_CHANNEL       3
#define CHIME_RATE          20392
#define GAIN_STEP           9

#define NAME_X              6
#define MARK_X              213
#define PRICE_X             226

s32 Performance_Draw(struct World *world, s8 top, s8 end);
void VBlankIntrWait(void);
s32 Kits_DrawPerformance(struct World *world, s8 top, s8 end);

/* What a kit has left to do on the garage's car. */
struct KitWork
{
    s32 toFit;                          /* the packages under its level */
    s32 toBuy;                          /* those of them that the player does not own */
    bool32 locked;
};

static const u16 sKitNames[KITS] =
{
    TEXT_STREET_PERFORMANCE_KIT, TEXT_PRO_PERFORMANCE_KIT, TEXT_EXTREME_PERFORMANCE_KIT
};

static const struct SaleRecord *Kit_GetPackage(s32 kit, s32 group, s32 row)
{
    const struct PackageGroup *packages = &sPackageGroups[group];

    return &sPartsForSale[packages->firstPart + kit * packages->count + row];
}

/* Whether the garage's car has less than this package. */
static bool32 Package_IsMissing(s32 kit, const struct SaleRecord *package)
{
    return gCarProfiles[gGarageCar].packageLevels[package->profileField] <= kit;
}

static void Kit_Count(s32 kit, struct KitWork *work)
{
    s32 group;
    s32 row;

    work->toFit = 0;
    work->toBuy = 0;
    work->locked = FALSE;
    for (group = 0; group < PACKAGES_COUNT; group++)
    {
        for (row = 0; row < sPackageGroups[group].count; row++)
        {
            const struct SaleRecord *package = Kit_GetPackage(kit, group, row);

            if (!Package_IsMissing(kit, package))
                continue;
            work->toFit++;
            if (!Profile_GetNibble(package->profileField, kit))
                work->toBuy++;
            if (!Catalogue_TestGate(package->gate))
                work->locked = TRUE;
        }
    }
}

/* Each package marked as owned and fitted, as PackageGroup_Run does. The profile kept aside
 * follows: a group's screen shows its levels, and does not copy it again. */
static void Kit_Fit(s32 kit)
{
    s32 group;
    s32 row;

    for (group = 0; group < PACKAGES_COUNT; group++)
    {
        for (row = 0; row < sPackageGroups[group].count; row++)
        {
            const struct SaleRecord *package = Kit_GetPackage(kit, group, row);

            if (!Package_IsMissing(kit, package))
                continue;
            Profile_SetNibble(package->profileField, kit);
            gCarProfiles[gGarageCar].packageLevels[package->profileField] = kit + 1;
            gKeptProfile.packageLevels[package->profileField] = kit + 1;
        }
        Performance_KeepGroupSum(group);
    }
}

/* The list as it is now, shown at once: the save holds the console for most of a second. It is
 * drawn on the hidden page, which is then the one shown, as it is from the next frame on. */
static void List_Show(struct World *world)
{
    Kits_DrawPerformance(world, gContext->menuScroll, gContext->menuEnd);
    VBlankIntrWait();
    Oam_Flush();
    Bitmap_ShowPage(~gFramePhase & 1);
}

/* The save, then the purchase's sound: the save starts the sound driver again, which takes no
 * effect before its second interrupt. */
static void Kit_Save(void)
{
    List_Show(&gShownScreen);
    Save_Write();
    if (EXTRA(EXTRA_SOUNDS) == 0)
        return;
    VBlankIntrWait();
    VBlankIntrWait();
    Effects_Play(EFFECT_CHIME, CHIME_RATE, CHIME_CHANNEL, gEffectsVolume * GAIN_STEP);
}

/* A on a kit: the shop's questions in the shop's order, each under the kit's name. The save
 * is written at once, as for a car: B writes it on a group's screen, not on this one. */
static void Kit_Buy(s32 kit)
{
    struct KitWork work;
    u32 name = sKitNames[kit];

    Kit_Count(kit, &work);
    if (work.toFit == 0)
        SHOW(name, TEXT_UPGRADE_ALREADY_INSTALLED);
    else if (work.locked)
        SHOW(name, TEXT_PART_IS_LOCKED);
    else if (gContext->points < work.toBuy * PACKAGE_PRICE)
        SHOW(name, TEXT_NOT_ENOUGH_POINTS);
    else if (CONFIRM(name, work.toBuy != 0 ? TEXT_PURCHASE : TEXT_SURE_INSTALL_PART))
    {
        gContext->points -= work.toBuy * PACKAGE_PRICE;
        Kit_Fit(kit);
        if (work.toBuy == 0)
            SHOW(name, TEXT_UPGRADE_INSTALLED);
        Kit_Save();
    }
}

/* The gauges of the first rows shown, and of no other: they are sprites, three a row. */
static void Gauges_Show(struct World *world, s32 rows)
{
    struct AnimatorState *gauges = world->sprites.states;
    s32 i;

    for (i = 0; i < ROWS_SHOWN * GAUGES_A_ROW; i++)
        gauges[i].flags = i < rows * GAUGES_A_ROW ? STATE_SHOWN : 0;
}

/* A kit's row: its name, then its price, or when there is nothing to pay a package's mark:
 * locked, fitted or not. There is no room for both beside the French names. */
static void Kit_Draw(struct World *world, s32 kit, s32 y, s32 colour)
{
    struct KitWork work;
    char text[32];

    Kit_Count(kit, &work);
    Text_DrawStyled(STYLE_SMALL, sKitNames[kit], NAME_X, y, ALIGN_LEFT, colour);
    if (work.toFit == 0)
        Picture_DrawWithFlags(world, PICTURE_FITTED, MARK_X, y - 2);
    else if (work.locked)
        Picture_DrawWithFlags(world, PICTURE_LOCKED, MARK_X, y - 2);
    else if (work.toBuy == 0)
        Picture_DrawWithFlags(world, PICTURE_NOT_FITTED, MARK_X, y - 2);
    else
    {
        Text_FormatNumber(work.toBuy * PACKAGE_PRICE, text);
        strcat(text, sSpaceText);
        strcat(text, Text_ResolveString(gLanguage, TEXT_PTS));
        Text_DrawStyled(STYLE_SMALL, (u32)text, PRICE_X, y, ALIGN_RIGHT, colour);
    }
}

/* In place of Performance_Run's Performance_Draw, which would take the kits for groups. */
s32 Kits_DrawPerformance(struct World *world, s8 top, s8 end)
{
    s32 groupsEnd = end < PACKAGES_COUNT ? end : PACKAGES_COUNT;
    s32 i;

    Gauges_Show(world, groupsEnd - top);
    Performance_Draw(world, top, groupsEnd);
    for (i = groupsEnd; i < end; i++)
        Kit_Draw(world, i - PACKAGES_COUNT, FIRST_ROW_Y + (i - top) * LIST_ROW_HEIGHT,
                 i == gContext->menuCursor + top && MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW);
    FrontEnd_DrawDownArrow(world, ARROW_X, ARROW_DOWN_Y, 0, end < ROWS);
    return 0;
}

/* In place of Performance_Run's FrontEnd_GoToScreen: A on a kit's row opens no screen. */
void Kits_GoToScreen(u8 screen)
{
    if (gContext->packageGroup < PACKAGES_COUNT)
    {
        FrontEnd_GoToScreen(screen);
        return;
    }
    /* the gauges would show over the box: the next list drawn gives them back */
    Gauges_Show(&gShownScreen, 0);
    Animator_Draw(&gShownScreen.sprites, FALSE);
    Oam_Flush();
    Kit_Buy(gContext->packageGroup - PACKAGES_COUNT);
}
