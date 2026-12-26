/* rom:0x784DF8..0x786618 -- how each of the eighteen cars handles, and what
 * its parts add (struct CarHandling, car_data.h; car_handling.c's
 * Car_SetUpHandling). Most of the cars differ by little: the three with a
 * body of their own are the Subaru, the Lexus and the Mitsubishi Eclipse, and
 * the first Toyota Supra has its mass. */
#include "global.h"
#include "car_data.h"
#include "cars.h"

/* A part's percent of a level, added to each of the car's five scales in
 * thousandths: its mass, its engine's force, its gears (a higher one is
 * longer), its grip and its brakes. By PART_ (car_state.h). */
const s32 sPartPercents[10][5] =
{
    { -150, 0, 0, 0, 0 },               /* PART_CHASSIS */
    { 0, 150, 0, 0, 0 },                /* PART_DRIVETRAIN */
    { 0, 0, 0, 0, 0 },                  /* PART_NITROUS */
    { 0, 120, 120, 0, 0 },              /* PART_ENGINE */
    { 0, 150, 60, 0, 0 },               /* PART_TURBO */
    { 0, 0, 0, 150, 0 },                /* PART_SUSPENSION */
    { 0, 0, 0, 0, 150 },                /* PART_BRAKES */
    { 0, 0, 60, 0, 0 },                 /* PART_EXHAUST */
    { 0, 0, 0, 350, 150 },              /* PART_TIRES */
    { 0, 0, 0, 0, 0 },                  /* PART_CONTROLS */
};

/* A number in 1/32768ths, and a length in inches in them, in metres. */
#define Q15(x)          ((s32)((x) * 32768))
#define INCHES(x)       Q15((x) * 0.0254)

/* The mass in kilograms, the wheelbase in metres and the part of it ahead of
 * the centre of mass. */
#define BODY(kilograms, metres, ahead) \
    .mass = (kilograms), .unusedMass = (kilograms), \
    .frontAxleDistance = Q15((metres) * (ahead)), \
    .rearAxleDistance = Q15((metres) * (1 - (ahead))), \
    .wheelbase = Q15(metres), \
    .unused_018 = 1, .unused_01C = 30

/* The rims in inches and the tyres' profile. */
#define RIMS(inches, profile) \
    .unusedRim = INCHES(inches), .unusedProfile = (profile)

#define SHARES(front) \
    .unusedFrontShare = Q15(-(front)), .unusedRearShare = Q15((front) - 5)

/* Every car has the same gearbox: an engine's turn by a wheel's, the sizes
 * of a gear and the last drive multiplied. */
#define GEARBOX \
    .gearRatios = \
    { \
        Q15(-17.4251), 0, \
        Q15(16.97472), Q15(10.99123), Q15(7.94048), \
        Q15(6.13126), Q15(4.93671), Q15(4.02385), \
    }, \
    .gears = 7, .driveFactor = Q15(0.9)

/* An axle, its places in 1/20480ths of a metre: the wheels stand 78 cm to each
 * side and a tyre's radius is 40 cm. The springs' numbers are 2,731 newtons a metre
 * each, the dampers' 171 newtons for a metre a second, a brake's 4.3 newton seconds
 * a frame; a grip of 4096 holds as much as the tyre carries (car_state.h). */
#define AXLE(stiffness, damping, y, z, driveShare, brake, grip) \
    { (stiffness), (damping), 0x2000, { 16053, (y), (z) }, (driveShare), (brake) << 12, (grip) }

/* The same axle in a drift race: the front brakes hardly, the rear hard. */
#define DRIFT_FRONT(driveShare) { (driveShare), 32 << 12, 3840 }
#define DRIFT_REAR(driveShare)  { (driveShare), 160 << 12, 3840 }

/* What no car has of its own. */
#define ALL_CARS \
    .inertia = 53 << 12,                /* 2,895 kilogram square metres */ \
    .drag = 4, \
    .driftCentre = { 0, -0x1000, 0x1000 }, \
    .yawDamping = 0x800

/* driveShare is of 8192: what the front axle has, the rear has not. ratingB
 * is the first gauge the player sees, ratingA the second, ratingC the third:
 * each without parts, then with all of them. */
const struct CarHandling sCarHandling[18] =
{
    {                                   /* 0, Nissan Skyline */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 556, 556, 746, 746, 890, 1024, 1024, 1151, 252 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 7, 10 }, .ratingB = { 7, 10 }, .ratingC = { 4, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 1, Mazda RX-7 */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 570, 570, 850, 850, 1156, 1283, 1283, 1314, 294 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 6, 10 }, .ratingB = { 6, 9 }, .ratingC = { 4, 9 },
        .axles =
        {
            AXLE(64, 40, -2048, 22467, 1024, 128, 3712),
            AXLE(64, 30, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(3584), DRIFT_REAR(4608) },
        ALL_CARS,
    },
    {                                   /* 2, Mazda RX-8 */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 570, 570, 850, 850, 1156, 1283, 1283, 1314, 294 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 4, 7 }, .ratingB = { 4, 9 }, .ratingC = { 6, 10 },
        .axles =
        {
            AXLE(48, 30, -2048, 22467, 1024, 128, 3712),
            AXLE(40, 26, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -2048, 4096 },
        .driftTunes = { DRIFT_FRONT(3584), DRIFT_REAR(4608) },
        ALL_CARS,
    },
    {                                   /* 3, Nissan Skyline */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 556, 556, 746, 746, 890, 1024, 1024, 1151, 252 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 7, 10 }, .ratingB = { 7, 10 }, .ratingC = { 4, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 4, Nissan Skyline */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 556, 556, 746, 746, 890, 1024, 1024, 1151, 252 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 7, 10 }, .ratingB = { 5, 10 }, .ratingC = { 3, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 5, Nissan 350Z */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 739, 739, 992, 992, 1098, 1240, 1240, 1367, 309 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 9 }, .ratingB = { 3, 9 }, .ratingC = { 5, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 1024, 128, 3712),
            AXLE(44, 30, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(3584), DRIFT_REAR(4608) },
        ALL_CARS,
    },
    {                                   /* 6, Nissan 240SX */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 739, 739, 992, 992, 1098, 1240, 1240, 1367, 309 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 9 }, .ratingB = { 3, 7 }, .ratingC = { 5, 9 },
        .axles =
        {
            AXLE(48, 30, -4096, 22467, 1024, 128, 3712),
            AXLE(32, 20, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -2048, 4096 },
        .driftTunes = { DRIFT_FRONT(3584), DRIFT_REAR(4608) },
        ALL_CARS,
    },
    {                                   /* 7, Nissan 350Z */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 739, 739, 992, 992, 1098, 1240, 1240, 1367, 309 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 9 }, .ratingB = { 3, 9 }, .ratingC = { 5, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 1024, 128, 3712),
            AXLE(44, 30, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(3584), DRIFT_REAR(4608) },
        ALL_CARS,
    },
    {                                   /* 8, Toyota Supra */
        BODY(1375, 2.35, 0.39), .unused_014 = Q15(0.99), .unused_030 = Q15(1.9),
        RIMS(17, 42), SHARES(2.25),
        GEARBOX,
        .unusedPowerRevs = 7300, .unusedTorqueRevs = 4300,
        .revRangeBase = 8000, .idleSpeed = 850,
        .curve = { 589, 589, 765, 765, 937, 976, 976, 968, 213 },
        .unused_0B4 = (s32)(1528.8 * 65536 + 0.5),
        .ratingA = { 6, 7 }, .ratingB = { 4, 10 }, .ratingC = { 4, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 1024, 128, 3712),
            AXLE(44, 30, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 9, Mazda RX-8 */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 800,
        .curve = { 570, 570, 850, 850, 1156, 1283, 1283, 1314, 294 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 4, 7 }, .ratingB = { 4, 9 }, .ratingC = { 6, 10 },
        .axles =
        {
            AXLE(64, 40, -2048, 22467, 1024, 128, 3712),
            AXLE(64, 30, -4096, -22467, 7168, 96, 4224),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(3584), DRIFT_REAR(4608) },
        ALL_CARS,
    },
    {                                   /* 10, Subaru Impreza WRX STi */
        BODY(1420, 2.272, 0.39), .unused_014 = Q15(0.99), .unused_030 = Q15(1.9),
        RIMS(16, 40), SHARES(2.275),
        GEARBOX,
        .unusedPowerRevs = 8000, .unusedTorqueRevs = 5800,
        .revRangeBase = 8000, .idleSpeed = 850,
        .curve = { 626, 626, 788, 788, 943, 1161, 1161, 1232, 276 },
        .unused_0B4 = (s32)(1528.8 * 65536 + 0.5),
        .ratingA = { 4, 7 }, .ratingB = { 6, 9 }, .ratingC = { 7, 10 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 6144, 128, 3712),
            AXLE(44, 30, -4096, -22467, 2048, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(6144), DRIFT_REAR(2048) },
        ALL_CARS,
    },
    {                                   /* 11, Lexus IS300 */
        BODY(1252, 2.418, 0.5), .unused_014 = 0x7FFF, .unused_030 = Q15(1.78),
        RIMS(17, 42), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 8000, .idleSpeed = 850,
        .curve = { 664, 664, 787, 787, 893, 946, 946, 941, 210 },
        .unused_0B4 = 1524 << 16,
        .ratingA = { 6, 7 }, .ratingB = { 6, 9 }, .ratingC = { 6, 10 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 12, Mitsubishi Eclipse GSX */
        BODY(1295, 2.418, 0.5), .unused_014 = 0x7FFF, .unused_030 = Q15(1.82),
        RIMS(17, 42), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 7000, .idleSpeed = 850,
        .curve = { 576, 576, 735, 735, 936, 1111, 1111, 1061, 233 },
        .unused_0B4 = 1524 << 16,
        .ratingA = { 3, 7 }, .ratingB = { 1, 10 }, .ratingC = { 3, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 6144, 128, 3712),
            AXLE(44, 30, -4096, -22467, 2048, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(6144), DRIFT_REAR(2048) },
        ALL_CARS,
    },
    {                                   /* 13, Toyota Supra */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 7000, .idleSpeed = 850,
        .curve = { 625, 625, 784, 784, 925, 1052, 1052, 1033, 234 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 7 }, .ratingB = { 2, 10 }, .ratingC = { 2, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 14, Volkswagen Golf GTI */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 7000, .idleSpeed = 850,
        .curve = { 625, 625, 784, 784, 925, 1052, 1052, 1033, 234 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 7 }, .ratingB = { 2, 6 }, .ratingC = { 2, 8 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 15, Audi TT */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 7000, .idleSpeed = 850,
        .curve = { 625, 625, 784, 784, 925, 1052, 1052, 1033, 234 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 7 }, .ratingB = { 2, 9 }, .ratingC = { 2, 10 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 16, Mitsubishi Lancer EVO VIII */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 7000, .idleSpeed = 850,
        .curve = { 625, 625, 784, 784, 925, 1052, 1052, 1033, 234 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 7 }, .ratingB = { 6, 10 }, .ratingC = { 4, 10 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
    {                                   /* 17, Toyota Celica */
        BODY(1540, 2.35, 0.39), .unused_014 = Q15(0.985), .unused_030 = Q15(2.0),
        RIMS(18, 45), SHARES(2.3),
        GEARBOX,
        .unusedPowerRevs = 6700, .unusedTorqueRevs = 3700,
        .revRangeBase = 7000, .idleSpeed = 850,
        .curve = { 625, 625, 784, 784, 925, 1052, 1052, 1033, 234 },
        .unused_0B4 = 1532 << 16,
        .ratingA = { 5, 8 }, .ratingB = { 4, 8 }, .ratingC = { 4, 9 },
        .axles =
        {
            AXLE(64, 40, -4096, 22467, 4096, 128, 3712),
            AXLE(44, 30, -4096, -22467, 4096, 96, 3712),
        },
        .centre = { 0, -4096, 4096 },
        .driftTunes = { DRIFT_FRONT(4096), DRIFT_REAR(4096) },
        ALL_CARS,
    },
};
