/* rom:0x121D24..0x122498 -- a package group drawn (SCREEN_PACKAGE_GROUP, from
 * PERFORMANCE; its frame PackageGroup_Run is at the end of performance.c):
 * the group's name and the car's points in it (the context's groupPoints, by
 * the group kept at packageGroup), then a row for each of the group's packages
 * and one for its prize: the package's name, a picture (locked when the
 * step its level falls in is not yet in the catalogue, or the prize's
 * mini-game not yet won; fitted or not by the garage car's profile), its
 * level and the level's name (UNMODIFIED for none); under the row at the
 * cursor its cost (COST: 4 PTS.) when that level is open and not yet paid
 * for (Profile_GetNibble), and the arrows either side of it; then the
 * hints and the points' gauges (stat_gauges.c's PackageGroup_DrawGauges). The prize's
 * part (miniGamePrizePart) is set here: the group's first part plus its packages
 * times its levels. Readings by the code, the texts' names from
 * reports/strings_keyed.json. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "career.h"
#include "pictures.h"
#include "screens.h"
#include "text.h"
#include "cars.h"
#include "game_state.h"
#include "save.h"
#include "text_ids.h"
#include "menu_common.h"

/* The level of the part being changed: shown on the car, fitted to it, and the
 * highest there is. */
#define SHOWN_LEVEL         gKeptProfile.packageLevels[(s16)gContext->packageField]
#define FITTED_LEVEL        gCarProfiles[gGarageCar].packageLevels[(s16)gContext->packageField]
#define HIGHEST_LEVEL       sFieldMaxLevels[(s16)gContext->packageField]

/* A part of the group shown, the group, and the part a mini-game gave. */
#define GROUP_PART(i)       sPartsForSale[gContext->groupFirstPart + (i)]
#define SHOWN_GROUP         sPackageGroups[gContext->packageGroup]
#define PRIZE_PART          sPartsForSale[gContext->miniGamePrizePart]

#define COLOUR_TITLE        COLOUR_RED
#define ROW_HEIGHT          20
#define LEVEL_COST          4

/* rom:0x121D24 -- the package group drawn. */
s32 PackageGroup_Draw(struct World *world)
{
    char text[32];
    char number[20];
    s32 y = 24;
    s32 i;
    u16 part;                   /* matching: one variable for both parts, the loop's and the
                                   cursor's */
    s32 colour;
    s32 arrowY;

    gContext->miniGamePrizePart = gContext->groupFirstPart
                          + SHOWN_GROUP.count * SHOWN_GROUP.levels;
    ShownPage_CopyImage(gPictureBuffer);
    FrontEnd_DrawString(world, SHOWN_GROUP.name);
    FrontEnd_DrawPoints(world);
    Text_DrawStyled(STYLE_SMALL, sCarMenuNames[gCurrentCar].name, 26, y, ALIGN_LEFT, COLOUR_TITLE);
    Text_DrawStyled(STYLE_SMALL, SHOWN_GROUP.name, 106, 36, ALIGN_RIGHT, 0);
    Text_FormatNumber(gContext->groupPoints[gContext->packageGroup], text);
    Text_DrawStyled(STYLE_SMALL, (u32)text, 216, 36, ALIGN_RIGHT, 0);
    Text_DrawStyled(STYLE_SMALL, (u32)sPercentText, 220, 36, ALIGN_LEFT, 0);
    /* the group's packages, then its prize */
    y = 54;
    for (i = 0; i < SHOWN_GROUP.count; i++)
    {
        if (gContext->menuCursor == i)
            colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
        else
            colour = COLOUR_ROW;
        Text_DrawStyled(STYLE_SMALL, GROUP_PART(i).name, 113, y, ALIGN_RIGHT,
                        colour);
        gContext->levelBefore = gKeptProfile.packageLevels[GROUP_PART(i).profileField];
        gContext->levelBought = Package_GetLevelToBuy(gContext->packageGroup,
                                                      gContext->groupFirstPart + i,
                                                      gContext->levelBefore);
        /* the part of the level the row's step falls in */
        part = gContext->groupFirstPart + (gContext->levelBought - 1) * SHOWN_GROUP.count + i;
        if (!Catalogue_TestGate(sPartsForSale[part].gate) && gContext->levelBought)
            Picture_DrawWithFlags(world, PICTURE_LOCKED, 124, y - 2);
        else if (gContext->levelBefore
                 == gCarProfiles[gGarageCar].packageLevels[GROUP_PART(i).profileField])
            Picture_DrawWithFlags(world, PICTURE_FITTED, 124, y - 2);
        else
            Picture_DrawWithFlags(world, PICTURE_NOT_FITTED, 124, y - 2);
        Text_FormatNumber(gContext->levelBought, text);
        Text_DrawStyled(STYLE_SMALL, (u32)text, 128, y, ALIGN_LEFT, colour);
        if (gContext->levelBefore == 0)
            Text_DrawStyled(STYLE_SMALL, TEXT_UNMODIFIED, 150, y, ALIGN_LEFT, colour);
        else
            Text_DrawStyled(STYLE_SMALL,
                            GROUP_PART(i).name + gContext->levelBefore,
                            150, y, ALIGN_LEFT, colour);
        y += ROW_HEIGHT;
    }
    if (i == gContext->menuCursor)
        colour = MENU_BLINK_LIT() ? COLOUR_LIT : COLOUR_ROW;
    else
        colour = COLOUR_ROW;
    Text_DrawStyled(STYLE_SMALL, PRIZE_PART.name, 113, y, ALIGN_RIGHT,
                    colour);
    gContext->levelBefore = gKeptProfile.packageLevels[PRIZE_PART.profileField];
    gContext->levelBought = gContext->levelBefore;
    if (!MiniGames_TestSpent(gContext->packageGroup) && gContext->levelBought)
        Picture_DrawWithFlags(world, PICTURE_LOCKED, 124, y - 2);
    else if (gContext->levelBefore
             == gCarProfiles[gGarageCar].packageLevels[PRIZE_PART.profileField])
        Picture_DrawWithFlags(world, PICTURE_FITTED, 124, y - 2);
    else
        Picture_DrawWithFlags(world, PICTURE_NOT_FITTED, 124, y - 2);
    Text_FormatNumber(gContext->levelBought, text);
    Text_DrawStyled(STYLE_SMALL, (u32)text, 128, y, ALIGN_LEFT, colour);
    if (gContext->levelBefore == 0)
        Text_DrawStyled(STYLE_SMALL, TEXT_UNMODIFIED, 150, y, ALIGN_LEFT, colour);
    else
        Text_DrawStyled(STYLE_SMALL,
                        PRIZE_PART.name + gContext->levelBefore,
                        150, y, ALIGN_LEFT, colour);
    /* the row under the cursor: its cost when its level is open and not yet paid for */
    gContext->levelBefore = SHOWN_LEVEL;
    gContext->levelBought = Package_GetLevelToBuy(gContext->packageGroup,
                                         gContext->groupFirstPart + gContext->menuCursor,
                                         gContext->levelBefore);
    if (gContext->levelBought)
    {
        u8 open;

        if (gOnGroupPrize)
            open = MiniGames_TestSpent(gContext->packageGroup);
        else
        {
            part = gContext->groupFirstPart + (gContext->levelBought - 1) * SHOWN_GROUP.count
                 + gContext->menuCursor;
            open = Catalogue_TestGate(sPartsForSale[part].gate);
        }
        if (open)
        {
            s32 owned = Profile_GetNibble(gContext->packageField, gContext->levelBefore - 1);

            if (!owned)
            {
                Text_Copy(text, Text_ResolveString(gLanguage, TEXT_COST));
                strcat(text, sSpaceText);
                Text_FormatDecimal(number, LEVEL_COST);
                strcat(text, number);
                strcat(text, sSpaceText);
                strcat(text, Text_ResolveString(gLanguage, TEXT_PTS));
                Text_DrawStyled(STYLE_SMALL, (u32)text, 136, y + 14, ALIGN_LEFT, COLOUR_TITLE);
            }
        }
    }
    /* the arrows either side of the level under the cursor */
    arrowY = gContext->menuCursor * ROW_HEIGHT + 53;
    if (SHOWN_LEVEL == 0)
        FrontEnd_DrawLeftArrow(world, 113, arrowY + 2, FALSE, FALSE);
    else
        FrontEnd_DrawLeftArrow(world, 113, arrowY + 2, FALSE, TRUE);
    if (SHOWN_LEVEL == HIGHEST_LEVEL)
        FrontEnd_DrawRightArrow(world, 140, arrowY + 2, FALSE, FALSE);
    else
        FrontEnd_DrawRightArrow(world, 140, arrowY + 2, FALSE, TRUE);
    FrontEnd_DrawHints(world, HINTS_MENU);
    PackageGroup_DrawGauges(world);
    return 0;
}
