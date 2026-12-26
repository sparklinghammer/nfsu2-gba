/* rom:0x78D35C..0x78D454 -- the garage's menu of looks (garage_menu.c): the top menu
 * and the two it opens, then their rows. The choices' names are in menu_texts.c. */
#include "global.h"
#include "screens.h"
#include "text_ids.h"

/* A menu's count of rows, its rows' numbers in the next table, and the menu to go
 * back to. The code reads the first row's number and counts on from it. */
const struct GarageMenu sGarageMenus[GARAGE_MENU_COUNT] =
{
    [GARAGE_MENU_TOP] = { 4, { 0, 1, 2, 3 }, NO_MENU },
    [GARAGE_MENU_AERODYNAMICS] = { 6, { 4, 5, 6, 7, 8, 9 }, GARAGE_MENU_TOP },
    [GARAGE_MENU_ACCESSORIES] = { 3, { 10, 11, 12 }, GARAGE_MENU_TOP },
};

#define NO_SUBMENU      0xFF

/* A row that opens a menu, and one that changes a look: whether the cars with no
 * body kit may (garage_menu.c), and the turn the car is shown at. */
#define MENU(name, submenu) \
    { name, NO_FIELD, FALSE, submenu, FALSE, 0, NULL }
#define LOOK(name, field, anyCar, angle, options) \
    { name, field, anyCar, NO_SUBMENU, FALSE, angle, options }

/* The same, for the two rows that share the paints' names. */
#define PAINTED(name, field, angle) \
    { name, field, TRUE, NO_SUBMENU, TRUE, angle, sPaintTexts }

const struct GarageRow sGarageRows[13] =
{
    MENU(TEXT_AERODYNAMICS, GARAGE_MENU_AERODYNAMICS),
    MENU(TEXT_ACCESSORIES, GARAGE_MENU_ACCESSORIES),
    PAINTED(TEXT_UGBODY_PAINTS, LOOK_PAINT, 0x1800),
    LOOK(TEXT_UGVINYLS, LOOK_VINYL, TRUE, 0x1000, sVinylTexts),
    LOOK(TEXT_UGFRONT_BUMPER, LOOK_FRONT_BUMPER, FALSE, 0x2000, sFrontBumperTexts),
    LOOK(TEXT_UGREAR_BUMPER, LOOK_REAR_BUMPER, FALSE, 0x0, sRearBumperTexts),
    LOOK(TEXT_UGSIDE_SKIRT, LOOK_SIDE_SKIRT, FALSE, 0x1000, sSideSkirtTexts),
    LOOK(TEXT_UGSPOILER, LOOK_SPOILER, TRUE, 0x400, sSpoilerTexts),
    LOOK(TEXT_UGHOOD_SCOOP, LOOK_HOOD_SCOOP, TRUE, 0x2000, sHoodScoopTexts),
    LOOK(TEXT_UGROOF_SCOOP, LOOK_ROOF_SCOOP, TRUE, 0x2000, sRoofScoopTexts),
    PAINTED(TEXT_UGWINDOW_TINT, LOOK_TINT, 0x1800),
    LOOK(TEXT_UGRIMS, LOOK_RIMS, TRUE, 0x1000, sRimTexts),
    LOOK(TEXT_UGNEON, LOOK_NEON, TRUE, 0x1800, sNeonTexts),
};
