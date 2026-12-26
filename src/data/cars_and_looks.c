/* rom:0x78DE34..0x78E0D4 -- the cars and the looks the garage offers: the name
 * of each, and how far the career must go for it. The player owns a car for its
 * price; a look costs nothing (shop.c). */
#include "global.h"
#include "career.h"
#include "text_ids.h"

#define CAR_PRICE 10
#define NEVER 99            /* a step that a career does not reach by itself */

/* Each car's name, price, step of the cars' ladder, and whether it is one of
 * the five NFS cars, which share a name with another. */
const struct CarRecord sCarMenuNames[CAR_COUNT] =
{
    { TEXT_CARNAME1, CAR_PRICE, NEVER, TRUE },            /* 0, Nissan Skyline */
    { TEXT_CARNAME2, CAR_PRICE, 26, FALSE },              /* 1, Mazda RX-7 */
    { TEXT_CARNAME3, CAR_PRICE, 33, FALSE },              /* 2, Mazda RX-8 */
    { TEXT_CARNAME4, CAR_PRICE, 67, FALSE },              /* 3, Nissan Skyline */
    { TEXT_CARNAME5, CAR_PRICE, 79, TRUE },               /* 4, Nissan Skyline */
    { TEXT_CARNAME6, CAR_PRICE, 53, FALSE },              /* 5, Nissan 350Z */
    { TEXT_CARNAME7, CAR_PRICE, 0, FALSE },               /* 6, Nissan 240SX */
    { TEXT_CARNAME8, CAR_PRICE, 80, TRUE },               /* 7, Nissan 350Z */
    { TEXT_CARNAME9, CAR_PRICE, 47, FALSE },              /* 8, Toyota Supra */
    { TEXT_CARNAME10, CAR_PRICE, 43, TRUE },              /* 9, Mazda RX-8 */
    { TEXT_CARNAME11, CAR_PRICE, 62, FALSE },             /* 10, Subaru Impreza WRX STi */
    { TEXT_CARNAME12, CAR_PRICE, 21, FALSE },             /* 11, Lexus IS300 */
    { TEXT_CARNAME13, CAR_PRICE, 17, FALSE },             /* 12, Mitsubishi Eclipse GSX */
    { TEXT_CARNAME14, CAR_PRICE, 57, TRUE },              /* 13, Toyota Supra */
    { TEXT_CARNAME15, CAR_PRICE, 0, FALSE },              /* 14, Volkswagen Golf GTI */
    { TEXT_CARNAME16, CAR_PRICE, 37, FALSE },             /* 15, Audi TT */
    { TEXT_CARNAME17, CAR_PRICE, 73, FALSE },             /* 16, Mitsubishi Lancer EVO VIII */
    { TEXT_CARNAME18, CAR_PRICE, 9, FALSE },              /* 17, Toyota Celica */
};

/* A look at a level: its name, a value nothing reads, the step of the parts'
 * catalogue that opens it, the profile's field, the level, and how many
 * choices that level adds (read by nothing: see sPartLevelSteps). */
#define LOOK(name, value, gate, field, level, choices) \
    { name, value, 0, gate, field, level, choices, 0 }

/* The eleven looks of a level, by the step that opens each. */
#define LOOKS(level, front, rear, skirt, spoiler, rims, vinyls, paint, tint, hood, roof, neon) \
    LOOK(TEXT_UGFRONT_BUMPER, 350, front, LOOK_FRONT_BUMPER, level, 4), \
    LOOK(TEXT_UGREAR_BUMPER, 250, rear, LOOK_REAR_BUMPER, level, 4), \
    LOOK(TEXT_UGSIDE_SKIRT, 100, skirt, LOOK_SIDE_SKIRT, level, 2), \
    LOOK(TEXT_UGSPOILER, 350, spoiler, LOOK_SPOILER, level, 6), \
    LOOK(TEXT_UGRIMS, 250, rims, LOOK_RIMS, level, 5), \
    LOOK(TEXT_UGVINYLS, 100, vinyls, LOOK_VINYL, level, 10), \
    LOOK(TEXT_UGBODY_PAINTS, 350, paint, LOOK_PAINT, level, 16), \
    LOOK(TEXT_UGWINDOW_TINT, 250, tint, LOOK_TINT, level, 16), \
    LOOK(TEXT_UGHOOD_SCOOP, 100, hood, LOOK_HOOD_SCOOP, level, 2), \
    LOOK(TEXT_UGROOF_SCOOP, 100, roof, LOOK_ROOF_SCOOP, level, 2), \
    LOOK(TEXT_UGNEON, 100, neon, LOOK_NEON, level, 2)

const struct SaleRecord sLooksForSale[44] =
{
    LOOKS(1, 11, 12, 13, 5, 1, 25, 0, 0, 15, 29, 23),
    LOOKS(2, 39, 40, 41, 35, 31, 55, 19, 7, 45, 60, 49),
    LOOKS(3, 63, 64, 65, 77, 51, 71, 69, 36, 68, 75, 66),
    LOOKS(4, NEVER, NEVER, NEVER, NEVER, 61, 74, NEVER, NEVER, NEVER, NEVER, NEVER),
};
