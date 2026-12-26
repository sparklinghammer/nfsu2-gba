/* rom:0x78BEDC..0x78BF00 -- the garage's list of cars (garage.c): the car of each row,
 * and whether a car still locked shows its name there. */
#include "global.h"
#include "screens.h"

const u8 sGarageListCars[CAR_COUNT] =
{
    6,      /* Nissan 240SX */
    14,     /* Volkswagen Golf GTI */
    17,     /* Toyota Celica */
    12,     /* Mitsubishi Eclipse GSX */
    11,     /* Lexus IS300 */
    1,      /* Mazda RX-7 */
    2,      /* Mazda RX-8 */
    15,     /* Audi TT */
    9,      /* Mazda RX-8 */
    8,      /* Toyota Supra */
    5,      /* Nissan 350Z */
    13,     /* Toyota Supra */
    10,     /* Subaru Impreza WRX STi */
    3,      /* Nissan Skyline */
    16,     /* Mitsubishi Lancer EVO VIII */
    4,      /* Nissan Skyline */
    0,      /* Nissan Skyline */
    7,      /* Nissan 350Z */
};

const u8 sCarRowNamedWhenLocked[CAR_COUNT] =
{
    TRUE, TRUE, TRUE, TRUE, FALSE, TRUE, TRUE, FALSE, FALSE,
    TRUE, TRUE, FALSE, FALSE, TRUE, FALSE, FALSE, FALSE, FALSE,
};
