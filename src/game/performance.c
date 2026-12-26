/* rom:0x12111C..0x121C9C -- the PERFORMANCE screen and the points behind it. A car's
 * performance is ten groups of packages (EXHAUST, ENGINE, DRIVETRAIN, CHASSIS, RIMS &
 * TIRES, TURBO, SUSPENSION, BRAKES, CONTROLS, NITROUS; sPackageGroups (0x0878E10C)),
 * each package a sale record (sPartsForSale, 0x0878E184) fitted at a level kept in the
 * car's profile (packageLevels). A group's points are its fitted packages'
 * (Performance_SumGroup, Performance_KeepGroupSum into the context's groupPoints), shown as a
 * number and as three gauges (Performance_DrawGauges, and stat_gauges.c for one row). A
 * group's own screen (14) is last: its frame here (PackageGroup_Run), its draw in
 * package_screen.c. Readings by the code; the groups' names are their texts. */
#include "global.h"
#include "message_box.h"
#include "world.h"
#include "career.h"
#include "front_end.h"
#include "memory.h"
#include "pictures.h"
#include "save.h"
#include "screens.h"
#include "text.h"
#include "sound.h"
#include "cars.h"
#include "game_state.h"
#include "text_ids.h"

/* rom:0x12111C -- the points a group of packages adds to the current car:
 * for each of its packages fitted (the car's level for it, 1 on), the
 * points of that package at that level, and the points of the group's last
 * part when the package after them is fitted too. */
s32 Performance_SumGroup(s32 group)
{
    s32 points = 0;
    u16 first = sPackageGroups[group].firstPart;
    u8 field = sPartsForSale[first].profileField;
    u16 last = first + sPackageGroups[group].count * sPackageGroups[group].levels;
    s32 i;
    u8 level;

    for (i = 0; i < sPackageGroups[group].count; i++)
    {
        level = gCarProfiles[gCurrentCar].packageLevels[field + i];
        if (level != 0)
        {
            level--;
            points += sPartsForSale[first + i + level * sPackageGroups[group].count].points;
        }
    }
    level = gCarProfiles[gCurrentCar].packageLevels[field + i];
    if (level != 0)
        points += sPartsForSale[last].points;
    return points;
}

/* rom:0x121200 -- the same sum kept in the context: the current car's
 * points in a group of packages, at its groupPoints. */
void Performance_KeepGroupSum(u8 group)
{
    u16 first;
    u8 field;
    u16 last;
    s32 i;
    u8 level;

    gContext->groupPoints[group] = 0;
    first = sPackageGroups[group].firstPart;
    field = sPartsForSale[first].profileField;
    last = first + sPackageGroups[group].count * sPackageGroups[group].levels;
    for (i = 0; i < sPackageGroups[group].count; i++)
    {
        level = gCarProfiles[gCurrentCar].packageLevels[field + i];
        if (level != 0)
        {
            level--;
            gContext->groupPoints[group] +=
                sPartsForSale[first + i + level * sPackageGroups[group].count].points;
        }
    }
    level = gCarProfiles[gCurrentCar].packageLevels[field + i];
    if (level != 0)
        gContext->groupPoints[group] += sPartsForSale[last].points;
}

#define STEP            10
#define STEPS           4

s32 Performance_Draw(struct World *world, s8 top, s8 end);

/* The level of the part being changed: shown on the car, fitted to it, and the
 * highest there is. */
#define SHOWN_LEVEL         gKeptProfile.packageLevels[(s16)gContext->packageField]
#define FITTED_LEVEL        gCarProfiles[gGarageCar].packageLevels[(s16)gContext->packageField]
#define HIGHEST_LEVEL       sFieldMaxLevels[(s16)gContext->packageField]

/* The part under the cursor, and the group of parts shown. */
#define CURSOR_PART         sPartsForSale[gContext->groupFirstPart + gContext->menuCursor]
#define SHOWN_GROUP         sPackageGroups[gContext->packageGroup]

#define PERFORMANCE_GROUPS  10
#define GROUP_ROWS          8               /* the rows on screen */
#define NAME_X              108
#define POINTS_X            216
#define STAT_PERCENT_X           220
#define ARROW_X             228
#define FIRST_ROW_Y         40
#define LAST_ARROW_Y        124

/* rom:0x121324 -- the PERFORMANCE screen's frame (Performance_Draw draws it): on entry
 * the garage takes the current car, keeps a copy of its profile (gKeptProfile,
 * 0x030058C0) and sums its ten groups' points. Eight groups are on screen, from the
 * context's menuScroll to menuEnd. A opens SCREEN_PACKAGE_GROUP, the group kept at
 * packageGroup; B leaves for the garage (EXIT_BACK_TO_GARAGE, its car panel) through
 * SCREEN_CHALLENGE when careerRace is 1, else SCREEN_MAIN_MENU, returning 1; up and
 * down move the cursor, the window scrolling at its ends. */
s32 Performance_Run(struct World *world)
{
    if (gContext->screenStarted == 0)
    {
        s32 i;

        gContext->screenStarted = 1;
        gGarageCar = gCurrentCar;
        Memory_Copy(&gKeptProfile, &gCarProfiles[gCurrentCar], sizeof(struct CarProfile), BY_BYTES);
        for (i = 0; i < PERFORMANCE_GROUPS; i++)
            Performance_KeepGroupSum(i);
        Animator_Draw(&world->sprites, TRUE);
    }
    Performance_Draw(world, gContext->menuScroll, gContext->menuEnd);
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        gContext->packageGroup = gContext->menuCursor + gContext->menuScroll;
        FrontEnd_GoToScreen(SCREEN_PACKAGE_GROUP);
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->careerRace == 1)
            gContext->requestedScreen = SCREEN_CHALLENGE;
        else
            gContext->requestedScreen = SCREEN_MAIN_MENU;
        gExitCode = EXIT_BACK_TO_GARAGE;
        gContext->garageMode = 1;
        return 1;
    }
    if (gKeysPressed & BUTTON_UP)
    {
        if (gContext->menuCursor == 0)
        {
            if (gContext->menuScroll != 0)
            {
                gContext->menuScroll--;
                gContext->menuEnd--;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gContext->menuCursor--;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        if (gContext->menuCursor == GROUP_ROWS - 1)
        {
            if (gContext->menuEnd < PERFORMANCE_GROUPS)
            {
                gContext->menuScroll++;
                gContext->menuEnd++;
                Sound_PlayEvent(SOUND_MOVE, 1);
            }
        }
        else
        {
            gContext->menuCursor++;
            Sound_PlayEvent(SOUND_MOVE, 1);
        }
    }
    return 0;
}

/* rom:0x121508 -- the gauges of the groups from top to end: each group's
 * points (the context's groupPoints) shown by three gauges of four steps of ten,
 * three sprites a row (stat_gauges.c's PackageGroup_DrawGauges does one row). */
void Performance_DrawGauges(struct World *world, s8 top, s8 end)
{
    struct AnimatorState *gauges = ((struct Animator *)&world->sprites)->states;
    u32 i;

    for (i = top; i < end; i++)
    {
        s32 value = gContext->groupPoints[i];
        s32 first;
        s32 second = 0;
        s32 third;

        if (value < STEPS * STEP)
            first = value / STEP;
        else
            first = STEPS;
        if (value >= STEPS * STEP)
        {
            if (value < 2 * STEPS * STEP)
                second = (value - STEPS * STEP) / STEP;
            else
                second = STEPS;
        }
        if (value >= 2 * STEPS * STEP)
            third = (value - 2 * STEPS * STEP) / STEP;
        else
            third = 0;
        gauges->frame = first;
        gauges++;
        gauges->frame = second;
        gauges++;
        gauges->frame = third;
        gauges++;
    }
    Animator_Draw(&world->sprites, FALSE);
}

/* rom:0x1215AC -- PERFORMANCE drawn: the car's name, the groups from top
 * to end (each its name, its points and a "%", the cursor's blinking), the
 * arrows when the list scrolls, then the groups' gauges (Performance_DrawGauges). */
s32 Performance_Draw(struct World *world, s8 top, s8 end)
{
    char text[52];
    s32 y = 0x18;
    s32 i;

    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, TEXT_PERFORMANCE);
    FrontEnd_DrawPoints(world);
    Text_DrawStyled(STYLE_SMALL, sCarMenuNames[gCurrentCar].name, 36, y, ALIGN_LEFT, COLOUR_RED);
    y = FIRST_ROW_Y;
    for (i = top; i < end; i++)
    {
        s32 colour;

        if (gContext->menuCursor + top == i)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        Text_DrawStyled(STYLE_SMALL, sPackageGroups[i].name, NAME_X, y, ALIGN_RIGHT, colour);
        Text_FormatNumber(gContext->groupPoints[i], text);
        Text_DrawStyled(STYLE_SMALL, (u32)text, POINTS_X, y, ALIGN_RIGHT, colour);
        Text_DrawStyled(STYLE_SMALL, (u32)sPercentText, STAT_PERCENT_X, y, ALIGN_LEFT, colour);
        y += LIST_ROW_HEIGHT;
    }
    if (top > 0)
        FrontEnd_DrawUpArrow(world, ARROW_X, FIRST_ROW_Y, 0, TRUE);
    else
        FrontEnd_DrawUpArrow(world, ARROW_X, FIRST_ROW_Y, 0, FALSE);
    if (end < PERFORMANCE_GROUPS)
        FrontEnd_DrawDownArrow(world, ARROW_X, LAST_ARROW_Y, 0, TRUE);
    else
        FrontEnd_DrawDownArrow(world, ARROW_X, LAST_ARROW_Y, 0, FALSE);
    FrontEnd_DrawHints(world, HINTS_MENU);
    Performance_DrawGauges(world, top, end);
    return 0;
}

extern u16 gPartBought;                     /* the part being bought */

#define SOUND_BOUGHT        0

/* rom:0x121740 -- a package group's frame (PackageGroup_Draw draws it), the
 * group kept at the context's packageGroup by PERFORMANCE. Up and down move over
 * the group's packages, and the row after them when the group has a prize;
 * left and right choose a level for the package in the kept profile
 * (gKeptProfile, 0x030058C0), up to its field's highest. A on a level already
 * fitted says PART ALREADY INSTALLED; otherwise it buys the level
 * (Shop_BuyPart, the prize's part for the prize row) and, when the shop
 * agrees, fits it to the garage's car and sums the group's points again. B
 * puts the level back when it was changed, or else writes the save and goes
 * back. */
s32 PackageGroup_Run(struct World *world)
{
    /* matching: unused. The cartridge's frame is 20 bytes, 8 for the
     * message box's stacked arguments and 12 that nothing reads or
     * writes, a package group's size: the source kept a group here. */
    struct PackageGroup group;

    if (gContext->screenStarted == 0)
    {
        gContext->screenStarted = 1;
        gContext->groupFirstPart = SHOWN_GROUP.firstPart;
        gContext->packageField = CURSOR_PART.profileField;
        gOnGroupPrize = 0;
        gPartBought = 0;
        Animator_Draw(&world->sprites, TRUE);
        gContext->levelChanged = 0;
    }
    PackageGroup_Draw(world);
    if (gKeysPressed & BUTTON_A)
    {
        if (FITTED_LEVEL
         == SHOWN_LEVEL)
            MessageBox_Show(TEXT_UPGRADE_ALREADY_INSTALLED, MESSAGE_NO_LINE, NULL, BOX_FILL,
                            BOX_COLOUR, BOX_COLOUR);
        else
        {
            gContext->levelBefore = SHOWN_LEVEL;
            gContext->levelBought = Package_GetLevelToBuy(gContext->packageGroup,
                                                 gContext->groupFirstPart + gContext->menuCursor,
                                                 gContext->levelBefore);
            if (gOnGroupPrize)
                gPartBought = gContext->miniGamePrizePart;
            else
                gPartBought = gContext->groupFirstPart
                              + (gContext->levelBought - 1) * SHOWN_GROUP.count
                                  + gContext->menuCursor;
            if (!Shop_BuyPart(gPartBought, gContext->levelBefore, gOnGroupPrize,
                              gContext->packageGroup))
            {
                Sound_PlayEvent(SOUND_BOUGHT, 1);
                FITTED_LEVEL = gContext->levelBefore;
                Performance_KeepGroupSum(gContext->packageGroup);
            }
        }
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        if (gContext->levelChanged)
        {
            SHOWN_LEVEL
                = FITTED_LEVEL;
            gContext->packageField = CURSOR_PART.profileField;
            gOnGroupPrize = 0;
            gContext->levelChanged = 0;
        }
        else
        {
            Save_Write();
            FrontEnd_GoBack();
        }
    }
    if (gKeysPressed & BUTTON_UP)
    {
        gContext->menuCursor--;
        if (gContext->menuCursor < 0)
            gContext->menuCursor = 0;
        else
        {
            Sound_PlayEvent(SOUND_MOVE, 1);
            SHOWN_LEVEL
                = FITTED_LEVEL;
            gContext->packageField = CURSOR_PART.profileField;
            gOnGroupPrize = 0;
            gContext->levelChanged = 0;
        }
    }
    if (gKeysPressed & BUTTON_DOWN)
    {
        gContext->menuCursor++;
        if (gContext->menuCursor > SHOWN_GROUP.count)
            gContext->menuCursor = SHOWN_GROUP.count;
        else
        {
            Sound_PlayEvent(SOUND_MOVE, 1);
            SHOWN_LEVEL
                = FITTED_LEVEL;
            if (gContext->menuCursor == SHOWN_GROUP.count
             && SHOWN_GROUP.hasPrize)
            {
                gContext->packageField = sPartsForSale[gContext->miniGamePrizePart].profileField;
                gOnGroupPrize = 1;
            }
            else
                gContext->packageField = CURSOR_PART.profileField;
            gContext->levelChanged = 0;
        }
    }
    if (gKeysPressed & BUTTON_LEFT)
    {
        SHOWN_LEVEL--;
        if (SHOWN_LEVEL < 0)
            SHOWN_LEVEL = 0;
        else
            Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    if (gKeysPressed & BUTTON_RIGHT)
    {
        SHOWN_LEVEL++;
        if (SHOWN_LEVEL > HIGHEST_LEVEL)
            SHOWN_LEVEL = HIGHEST_LEVEL;
        else
            Sound_PlayEvent(SOUND_ACCEPT, 1);
    }
    return 0;
}
