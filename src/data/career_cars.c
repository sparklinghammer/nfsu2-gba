/* rom:0x78BFA0..0x78C08C -- the cars the career would have sold, a shop left unfinished:
 * five have a price, two ask for a level, none has a name. */
#include "global.h"
#include "career.h"
#include "car_data.h"

/* The car of each row of the shop's list. */
const u8 sCarListCars[20] =
{
     7,  8, 10,  0,  2,  0,  0,  0,  0,  0,
     0,  0,  0,  0,  0,  0,  0,  0,  0,  0,
};

#define CAR(price, level)   { 0, { 0 }, price, { 0 }, level }

/* By car. A name of 0 is the first of the cartridge's texts, not a car's. */
const struct UndergroundCar sUndergroundCars[CAR_COUNT] =
{
    CAR(8000, 0),       /* 0, Nissan Skyline */
    CAR(8500, 0),       /* 1, Mazda RX-7 */
    CAR(9000, 0),       /* 2, Mazda RX-8 */
    CAR(14000, 14),     /* 3, Nissan Skyline */
    CAR(13000, 10),     /* 4, Nissan Skyline */
    CAR(0, 0),          /* 5, Nissan 350Z */
    CAR(0, 0),          /* 6, Nissan 240SX */
    CAR(0, 0),          /* 7, Nissan 350Z */
    CAR(0, 0),          /* 8, Toyota Supra */
    CAR(0, 0),          /* 9, Mazda RX-8 */
    CAR(0, 0),          /* 10, Subaru Impreza WRX STi */
    CAR(0, 0),          /* 11, Lexus IS300 */
    CAR(0, 0),          /* 12, Mitsubishi Eclipse GSX */
    CAR(0, 0),          /* 13, Toyota Supra */
    CAR(0, 0),          /* 14, Volkswagen Golf GTI */
    CAR(0, 0),          /* 15, Audi TT */
    CAR(0, 0),          /* 16, Mitsubishi Lancer EVO VIII */
    CAR(0, 0),          /* 17, Toyota Celica */
};
