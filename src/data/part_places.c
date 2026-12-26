/* rom:0x77C828..0x7848A0 -- the parts that are painted on a car: where each
 * goes in the car's atlas, which placements make each choice of the garage,
 * and a sharing of the choices that nothing reads
 * (specs/NFSU2_MODEL_FORMAT.md, section 8dg; car_parts.c pastes them).
 *
 * An atlas shows the car from above, its rear and its front below, and its
 * side at the bottom, so a bumper is two pictures: the face and the side.
 * The pictures are the world's (assetDirectory), named by their number. The
 * spoiler is a mesh and has no place here.
 *
 * Two slips of the cartridge are kept: see car 7's skirts and car 4's
 * seventeenth vinyl. */
#include "global.h"
#include "car_data.h"

#define PLACE(x, y, picture) { (x), (y), (picture), 0 }
#define NONE                (-1)        /* for a part that a car cannot wear */

/* ---- the body kits: twelve front bumpers, twelve rear ones, six skirts.
 * A car's pictures are in two runs: six kits of five pictures (the front's
 * face and side, the rear's face and side, the skirt), then six more of four,
 * without a skirt. */

#define BUMPER(x, y, sideX, sideY, picture) \
    PLACE(x, y, picture), PLACE(sideX, sideY, (picture) + 1)
#define SIX_BUMPERS(x, y, sideX, sideY, picture, step) \
    BUMPER(x, y, sideX, sideY, picture), \
    BUMPER(x, y, sideX, sideY, (picture) + (step)), \
    BUMPER(x, y, sideX, sideY, (picture) + 2 * (step)), \
    BUMPER(x, y, sideX, sideY, (picture) + 3 * (step)), \
    BUMPER(x, y, sideX, sideY, (picture) + 4 * (step)), \
    BUMPER(x, y, sideX, sideY, (picture) + 5 * (step))

/* The face's place, the side's, and the first picture of each run. */
#define FRONT_BUMPERS(x, y, sideX, sideY, kits, moreKits) \
    SIX_BUMPERS(x, y, sideX, sideY, kits, 5), \
    SIX_BUMPERS(x, y, sideX, sideY, moreKits, 4)
#define REAR_BUMPERS(x, y, sideX, sideY, kits, moreKits) \
    SIX_BUMPERS(x, y, sideX, sideY, (kits) + 2, 5), \
    SIX_BUMPERS(x, y, sideX, sideY, (moreKits) + 2, 4)
#define SIDE_SKIRTS(x, y, kits) \
    PLACE(x, y, (kits) + 4), PLACE(x, y, (kits) + 9), PLACE(x, y, (kits) + 14), \
    PLACE(x, y, (kits) + 19), PLACE(x, y, (kits) + 24), PLACE(x, y, (kits) + 29)

/* A car without a kit of its own. */
#define NO_PICTURE          PLACE(NONE, NONE, 0)
#define NO_SIDE_SKIRTS \
    NO_PICTURE, NO_PICTURE, NO_PICTURE, NO_PICTURE, NO_PICTURE, NO_PICTURE
#define NO_BUMPERS \
    NO_SIDE_SKIRTS, NO_SIDE_SKIRTS, NO_SIDE_SKIRTS, NO_SIDE_SKIRTS

/* ---- what every car shares: the same pictures, at places of its own. */

/* Six scoops by their own places: from 22 for the hood, from 28 for the roof. */
#define SCOOPS(picture, x1, y1, x2, y2, x3, y3, x4, y4, x5, y5, x6, y6) \
    PLACE(x1, y1, picture), PLACE(x2, y2, (picture) + 1), PLACE(x3, y3, (picture) + 2), \
    PLACE(x4, y4, (picture) + 3), PLACE(x5, y5, (picture) + 4), PLACE(x6, y6, (picture) + 5)
#define NO_SCOOPS(picture) \
    SCOOPS(picture, NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE, NONE)
#define HOOD                22
#define ROOF                28

/* Nineteen rims of 40 by 40, each at the two wheels of the side. */
#define RIM(x, secondX, y, number) \
    PLACE(x, y, 154 + (number)), PLACE(secondX, y, 154 + (number))
#define RIMS(x, secondX, y) \
    RIM(x, secondX, y, 0), RIM(x, secondX, y, 1), RIM(x, secondX, y, 2), \
    RIM(x, secondX, y, 3), RIM(x, secondX, y, 4), RIM(x, secondX, y, 5), \
    RIM(x, secondX, y, 6), RIM(x, secondX, y, 7), RIM(x, secondX, y, 8), \
    RIM(x, secondX, y, 9), RIM(x, secondX, y, 10), RIM(x, secondX, y, 11), \
    RIM(x, secondX, y, 12), RIM(x, secondX, y, 13), RIM(x, secondX, y, 14), \
    RIM(x, secondX, y, 15), RIM(x, secondX, y, 16), RIM(x, secondX, y, 17), \
    RIM(x, secondX, y, 18)

/* The neons' light under the car: the rear's strip, the front's (a wide one
 * or a narrow one) and the side's. */
#define WIDE_STRIP          933
#define SIDE_STRIP          934
#define NARROW_STRIP        935
#define NEONS(rearX, rearY, frontX, frontY, frontStrip, sideX, sideY) \
    PLACE(rearX, rearY, WIDE_STRIP), PLACE(frontX, frontY, frontStrip), \
    PLACE(sideX, sideY, SIDE_STRIP)

const struct PartPlacement sPartPlacements[3168] =
{
    /* the front bumpers */
    /* 0, Nissan Skyline: the first is its livery, the developer's logo */
    BUMPER(9, 11, 223, 27, 34), BUMPER(NONE, NONE, NONE, NONE, 39),
    BUMPER(NONE, NONE, NONE, NONE, 44), BUMPER(NONE, NONE, NONE, NONE, 49),
    BUMPER(NONE, NONE, NONE, NONE, 54), BUMPER(NONE, NONE, NONE, NONE, 59),
    SIX_BUMPERS(NONE, NONE, NONE, NONE, 772, 4),
    FRONT_BUMPERS(169, 99, 5, 160, 64, 796),              /* 1, Mazda RX-7 */
    FRONT_BUMPERS(158, 81, 13, 159, 94, 868),             /* 2, Mazda RX-8 */
    FRONT_BUMPERS(205, 87, 8, 152, 124, 820),             /* 3, Nissan Skyline */
    NO_BUMPERS,                                           /* 4, Nissan Skyline */
    FRONT_BUMPERS(159, 84, 16, 157, 240, 270),            /* 5, Nissan 350Z */
    FRONT_BUMPERS(170, 95, 15, 156, 408, 438),            /* 6, Nissan 240SX */
    FRONT_BUMPERS(NONE, NONE, NONE, NONE, 462, 492),      /* 7, Nissan 350Z */
    FRONT_BUMPERS(168, 98, 19, 156, 210, 844),            /* 8, Toyota Supra */
    NO_BUMPERS,                                           /* 9, Mazda RX-8 */
    FRONT_BUMPERS(210, 92, 31, 159, 354, 384),            /* 10, Subaru Impreza WRX STi */
    FRONT_BUMPERS(176, 80, 0, 159, 690, 720),             /* 11, Lexus IS300 */
    FRONT_BUMPERS(177, 89, 20, 160, 516, 546),            /* 12, Mitsubishi Eclipse GSX */
    NO_BUMPERS,                                           /* 13, Toyota Supra */
    FRONT_BUMPERS(207, 22, 37, 154, 294, 324),            /* 14, Volkswagen Golf GTI */
    FRONT_BUMPERS(166, 89, 12, 151, 570, 600),            /* 15, Audi TT */
    FRONT_BUMPERS(206, 83, 32, 157, 630, 660),            /* 16, Mitsubishi Lancer EVO VIII */
    FRONT_BUMPERS(165, 91, 26, 163, 944, 974),            /* 17, Toyota Celica */
    /* the rear bumpers */
    REAR_BUMPERS(NONE, NONE, NONE, NONE, 34, 772),        /* 0, Nissan Skyline */
    REAR_BUMPERS(4, 97, 182, 154, 64, 796),               /* 1, Mazda RX-7 */
    REAR_BUMPERS(12, 88, 206, 144, 94, 868),              /* 2, Mazda RX-8 */
    REAR_BUMPERS(0, 88, 209, 143, 124, 820),              /* 3, Nissan Skyline */
    NO_BUMPERS,                                           /* 4, Nissan Skyline */
    REAR_BUMPERS(11, 92, 205, 148, 240, 270),             /* 5, Nissan 350Z */
    REAR_BUMPERS(2, 93, 206, 146, 408, 438),              /* 6, Nissan 240SX */
    REAR_BUMPERS(NONE, NONE, NONE, NONE, 462, 492),       /* 7, Nissan 350Z */
    REAR_BUMPERS(5, 96, 204, 152, 210, 844),              /* 8, Toyota Supra */
    NO_BUMPERS,                                           /* 9, Mazda RX-8 */
    REAR_BUMPERS(2, 97, 213, 147, 354, 384),              /* 10, Subaru Impreza WRX STi */
    REAR_BUMPERS(0, 81, 196, 143, 690, 720),              /* 11, Lexus IS300 */
    REAR_BUMPERS(2, 93, 205, 151, 516, 546),              /* 12, Mitsubishi Eclipse GSX */
    NO_BUMPERS,                                           /* 13, Toyota Supra */
    REAR_BUMPERS(4, 88, 223, 146, 294, 324),              /* 14, Volkswagen Golf GTI */
    REAR_BUMPERS(2, 89, 195, 153, 570, 600),              /* 15, Audi TT */
    REAR_BUMPERS(0, 86, 214, 144, 630, 660),              /* 16, Mitsubishi Lancer EVO VIII */
    REAR_BUMPERS(8, 93, 204, 148, 944, 974),              /* 17, Toyota Celica */
    /* the side skirts */
    SIDE_SKIRTS(NONE, NONE, 34),                          /* 0, Nissan Skyline */
    SIDE_SKIRTS(43, 160, 64),                             /* 1, Mazda RX-7 */
    SIDE_SKIRTS(53, 154, 94),                             /* 2, Mazda RX-8 */
    SIDE_SKIRTS(59, 153, 124),                            /* 3, Nissan Skyline */
    NO_SIDE_SKIRTS,                                       /* 4, Nissan Skyline */
    SIDE_SKIRTS(55, 157, 240),                            /* 5, Nissan 350Z */
    SIDE_SKIRTS(68, 156, 408),                            /* 6, Nissan 240SX */
    /* 7, Nissan 350Z: the first two are its livery, one picture twice;
     * the second has taken the place of kit two's skirt, 471 */
    PLACE(168, 91, 466), PLACE(91, 161, 466),
    PLACE(NONE, NONE, 476), PLACE(NONE, NONE, 481),
    PLACE(NONE, NONE, 486), PLACE(NONE, NONE, 491),
    SIDE_SKIRTS(53, 156, 210),                            /* 8, Toyota Supra */
    NO_SIDE_SKIRTS,                                       /* 9, Mazda RX-8 */
    SIDE_SKIRTS(73, 158, 354),                            /* 10, Subaru Impreza WRX STi */
    SIDE_SKIRTS(42, 158, 690),                            /* 11, Lexus IS300 */
    SIDE_SKIRTS(65, 162, 516),                            /* 12, Mitsubishi Eclipse GSX */
    NO_SIDE_SKIRTS,                                       /* 13, Toyota Supra */
    SIDE_SKIRTS(85, 156, 294),                            /* 14, Volkswagen Golf GTI */
    SIDE_SKIRTS(63, 158, 570),                            /* 15, Audi TT */
    SIDE_SKIRTS(69, 160, 630),                            /* 16, Mitsubishi Lancer EVO VIII */
    SIDE_SKIRTS(68, 162, 944),                            /* 17, Toyota Celica */
    /* the hood scoops */
    NO_SCOOPS(HOOD),                                      /* 0, Nissan Skyline */
    /* 1, Mazda RX-7 */
    SCOOPS(HOOD, 15, 34, 23, 25, 35, 18, 16, 34, 17, 26, 49, 15),
    /* 2, Mazda RX-8 */
    SCOOPS(HOOD, 11, 27, 18, 18, 29, 11, 18, 28, 18, 20, 40, 10),
    /* 3, Nissan Skyline */
    SCOOPS(HOOD, 15, 28, 24, 19, 39, 12, 23, 29, 25, 22, 48, 9),
    /* 4, Nissan Skyline */
    SCOOPS(HOOD, 15, 28, 24, 19, 39, 12, 23, 29, 25, 22, 48, 9),
    /* 5, Nissan 350Z */
    SCOOPS(HOOD, 13, 30, 15, 20, 29, 16, 18, 30, 20, 23, 32, 10),
    /* 6, Nissan 240SX */
    SCOOPS(HOOD, 17, 30, 26, 22, 39, 15, 28, 31, 24, 24, 44, 12),
    NO_SCOOPS(HOOD),                                      /* 7, Nissan 350Z */
    /* 8, Toyota Supra */
    SCOOPS(HOOD, 17, 33, 24, 25, 24, 17, 26, 33, 22, 26, 28, 15),
    /* 9, Mazda RX-8 */
    SCOOPS(HOOD, 11, 27, 18, 18, 29, 11, 18, 28, 18, 20, 40, 10),
    /* 10, Subaru Impreza WRX STi */
    SCOOPS(HOOD, 15, 32, 22, 24, 29, 16, 23, 32, 24, 26, 36, 16),
    /* 11, Lexus IS300 */
    SCOOPS(HOOD, 3, 24, 11, 16, 21, 10, 10, 25, 10, 18, 31, 5),
    /* 12, Mitsubishi Eclipse GSX */
    SCOOPS(HOOD, 7, 33, 14, 25, 22, 17, 15, 32, 14, 24, 28, 14),
    /* 13, Toyota Supra */
    SCOOPS(HOOD, 17, 33, 24, 25, 24, 17, 26, 33, 22, 26, 28, 15),
    /* 14, Volkswagen Golf GTI */
    SCOOPS(HOOD, 13, 28, 0, 19, 24, 12, 19, 28, 16, 22, 33, 9),
    /* 15, Audi TT */
    SCOOPS(HOOD, 2, 29, 12, 21, 26, 14, 9, 30, 11, 22, 31, 11),
    /* 16, Mitsubishi Lancer EVO VIII */
    SCOOPS(HOOD, 6, 26, 11, 17, 20, 10, 12, 26, 12, 19, 31, 7),
    /* 17, Toyota Celica */
    SCOOPS(HOOD, 7, 31, 13, 22, 26, 15, 14, 31, 14, 24, 36, 13),
    /* the rims */
    RIMS(32, 181, 161),                                   /* 0, Nissan Skyline */
    RIMS(17, 154, 161),                                   /* 1, Mazda RX-7 */
    RIMS(30, 183, 161),                                   /* 2, Mazda RX-8 */
    RIMS(32, 181, 161),                                   /* 3, Nissan Skyline */
    RIMS(32, 181, 161),                                   /* 4, Nissan Skyline */
    RIMS(31, 179, 160),                                   /* 5, Nissan 350Z */
    RIMS(43, 177, 160),                                   /* 6, Nissan 240SX */
    RIMS(31, 179, 160),                                   /* 7, Nissan 350Z */
    RIMS(35, 179, 160),                                   /* 8, Toyota Supra */
    RIMS(30, 183, 161),                                   /* 9, Mazda RX-8 */
    RIMS(49, 190, 163),                                   /* 10, Subaru Impreza WRX STi */
    RIMS(15, 169, 163),                                   /* 11, Lexus IS300 */
    RIMS(39, 172, 163),                                   /* 12, Mitsubishi Eclipse GSX */
    RIMS(35, 179, 160),                                   /* 13, Toyota Supra */
    RIMS(53, 194, 161),                                   /* 14, Volkswagen Golf GTI */
    RIMS(37, 171, 161),                                   /* 15, Audi TT */
    RIMS(43, 187, 161),                                   /* 16, Mitsubishi Lancer EVO VIII */
    RIMS(41, 179, 160),                                   /* 17, Toyota Celica */
    /* the roof scoops */
    NO_SCOOPS(ROOF),                                      /* 0, Nissan Skyline */
    /* 1, Mazda RX-7 */
    SCOOPS(ROOF, 118, 34, 119, 36, 118, 38, 119, 39, 118, 41, 120, 31),
    /* 2, Mazda RX-8 */
    SCOOPS(ROOF, 104, 29, 104, 29, 104, 33, 102, 33, 103, 36, 101, 25),
    /* 3, Nissan Skyline */
    SCOOPS(ROOF, 120, 28, 122, 29, 123, 32, 122, 33, 120, 34, 121, 25),
    /* 4, Nissan Skyline */
    SCOOPS(ROOF, 120, 28, 122, 29, 123, 32, 122, 33, 120, 34, 121, 25),
    /* 5, Nissan 350Z */
    SCOOPS(ROOF, 113, 29, 116, 31, 121, 34, 117, 33, 118, 35, 120, 26),
    /* 6, Nissan 240SX */
    SCOOPS(ROOF, 120, 30, 120, 32, 122, 35, 121, 36, 120, 37, 125, 27),
    NO_SCOOPS(ROOF),                                      /* 7, Nissan 350Z */
    /* 8, Toyota Supra */
    SCOOPS(ROOF, 134, 32, 131, 33, 130, 37, 130, 38, 130, 39, 131, 29),
    /* 9, Mazda RX-8 */
    SCOOPS(ROOF, 104, 29, 104, 29, 104, 33, 102, 33, 103, 36, 101, 25),
    /* 10, Subaru Impreza WRX STi */
    SCOOPS(ROOF, 124, 32, 123, 34, 120, 37, 121, 36, 121, 38, 122, 29),
    /* 11, Lexus IS300 */
    SCOOPS(ROOF, 108, 25, 109, 26, 111, 31, 105, 30, 108, 31, 108, 22),
    /* 12, Mitsubishi Eclipse GSX */
    SCOOPS(ROOF, 115, 31, 114, 32, 112, 36, 112, 36, 113, 38, 113, 28),
    /* 13, Toyota Supra */
    SCOOPS(ROOF, 134, 32, 131, 33, 130, 37, 130, 38, 130, 39, 131, 29),
    /* 14, Volkswagen Golf GTI */
    SCOOPS(ROOF, 112, 28, 109, 29, 111, 32, 113, 32, 111, 34, 114, 24),
    /* 15, Audi TT */
    SCOOPS(ROOF, 103, 30, 102, 31, 103, 34, 103, 34, 103, 36, 104, 27),
    /* 16, Mitsubishi Lancer EVO VIII */
    SCOOPS(ROOF, 108, 26, 108, 27, 111, 30, 122, 31, 117, 33, 114, 23),
    /* 17, Toyota Celica */
    SCOOPS(ROOF, 121, 33, 119, 34, 117, 37, 118, 36, 118, 39, 120, 29),
    /* the neons */
    /* 0, Nissan Skyline */
    NEONS(NONE, NONE, NONE, NONE, NARROW_STRIP, NONE, NONE),
    NEONS(7, 143, 179, 136, NARROW_STRIP, 47, 192),       /* 1, Mazda RX-7 */
    NEONS(4, 137, 157, 111, WIDE_STRIP, 68, 192),         /* 2, Mazda RX-8 */
    NEONS(4, 134, 210, 126, NARROW_STRIP, 66, 192),       /* 3, Nissan Skyline */
    NEONS(4, 134, 210, 126, NARROW_STRIP, 66, 192),       /* 4, Nissan Skyline */
    NEONS(9, 138, 163, 124, WIDE_STRIP, 65, 192),         /* 5, Nissan 350Z */
    NEONS(3, 136, 165, 122, WIDE_STRIP, 70, 192),         /* 6, Nissan 240SX */
    /* 7, Nissan 350Z */
    NEONS(NONE, NONE, NONE, NONE, NARROW_STRIP, NONE, NONE),
    NEONS(4, 142, 168, 121, WIDE_STRIP, 70, 191),         /* 8, Toyota Supra */
    NEONS(4, 137, 157, 111, WIDE_STRIP, 68, 192),         /* 9, Mazda RX-8 */
    NEONS(2, 142, 211, 126, NARROW_STRIP, 78, 191),       /* 10, Subaru Impreza WRX STi */
    NEONS(0, 129, 172, 115, WIDE_STRIP, 55, 192),         /* 11, Lexus IS300 */
    NEONS(0, 137, 173, 116, WIDE_STRIP, 68, 191),         /* 12, Mitsubishi Eclipse GSX */
    NEONS(4, 142, 211, 59, NARROW_STRIP, 70, 191),        /* 13, Toyota Supra */
    NEONS(4, 136, 168, 125, WIDE_STRIP, 83, 193),         /* 14, Volkswagen Golf GTI */
    NEONS(5, 132, 168, 121, WIDE_STRIP, 64, 193),         /* 15, Audi TT */
    NEONS(5, 135, 210, 125, NARROW_STRIP, 76, 193),       /* 16, Mitsubishi Lancer EVO VIII */
    NEONS(4, 139, 165, 119, WIDE_STRIP, 70, 192),         /* 17, Toyota Celica */
    /* the vinyls, a line each: one to three pictures, for the top, the side and the rest */
    /* 0, Nissan Skyline */
    PLACE(NONE, NONE, 173), PLACE(NONE, NONE, 174), PLACE(NONE, NONE, 175),       /* 1 */
    PLACE(NONE, NONE, 176), PLACE(NONE, NONE, 177), PLACE(NONE, NONE, 178),       /* 2 */
    PLACE(NONE, NONE, 179), PLACE(NONE, NONE, 180), PLACE(NONE, NONE, 181),       /* 3 */
    PLACE(NONE, NONE, 182), PLACE(NONE, NONE, 183), PLACE(NONE, NONE, 184),       /* 4 */
    PLACE(NONE, NONE, 185), PLACE(NONE, NONE, 186),                               /* 5 */
    PLACE(NONE, NONE, 187),                                                       /* 6 */
    PLACE(NONE, NONE, 188),                                                       /* 7 */
    PLACE(NONE, NONE, 189),                                                       /* 8 */
    PLACE(NONE, NONE, 190), PLACE(NONE, NONE, 191),                               /* 9 */
    PLACE(NONE, NONE, 192), PLACE(NONE, NONE, 193),                               /* 10 */
    PLACE(NONE, NONE, 194),                                                       /* 11 */
    PLACE(NONE, NONE, 195), PLACE(NONE, NONE, 196),                               /* 12 */
    PLACE(NONE, NONE, 197),                                                       /* 13 */
    PLACE(NONE, NONE, 198),                                                       /* 14 */
    PLACE(NONE, NONE, 199), PLACE(NONE, NONE, 200),                               /* 15 */
    PLACE(NONE, NONE, 201),                                                       /* 16 */
    PLACE(NONE, NONE, 892),                                                       /* 17 */
    PLACE(NONE, NONE, 893), PLACE(NONE, NONE, 894),                               /* 18 */
    PLACE(NONE, NONE, 895),                                                       /* 19 */
    PLACE(NONE, NONE, 896), PLACE(NONE, NONE, 897),                               /* 20 */
    PLACE(NONE, NONE, 898),                                                       /* 21 */
    PLACE(NONE, NONE, 899), PLACE(NONE, NONE, 900),                               /* 22 */
    PLACE(NONE, NONE, 901), PLACE(NONE, NONE, 902),                               /* 23 */
    PLACE(NONE, NONE, 903), PLACE(NONE, NONE, 904),                               /* 24 */
    PLACE(NONE, NONE, 905),                                                       /* 25 */
    PLACE(NONE, NONE, 906), PLACE(NONE, NONE, 907),                               /* 26 */
    PLACE(NONE, NONE, 908),                                                       /* 27 */
    PLACE(NONE, NONE, 909),                                                       /* 28 */
    PLACE(NONE, NONE, 910),                                                       /* 29 */
    PLACE(NONE, NONE, 911),                                                       /* 30 */
    PLACE(NONE, NONE, 912), PLACE(NONE, NONE, 913),                               /* 31 */
    PLACE(NONE, NONE, 914),                                                       /* 32 */
    PLACE(NONE, NONE, 915), PLACE(NONE, NONE, 916), PLACE(NONE, NONE, 917),       /* 33 */
    PLACE(NONE, NONE, 918), PLACE(NONE, NONE, 919),                               /* 34 */
    PLACE(NONE, NONE, 920), PLACE(NONE, NONE, 921),                               /* 35 */
    PLACE(NONE, NONE, 922), PLACE(NONE, NONE, 923),                               /* 36 */
    PLACE(NONE, NONE, 924), PLACE(NONE, NONE, 925),                               /* 37 */
    PLACE(NONE, NONE, 926),                                                       /* 38 */
    PLACE(NONE, NONE, 927),                                                       /* 39 */
    PLACE(NONE, NONE, 928), PLACE(NONE, NONE, 929),                               /* 40 */
    PLACE(NONE, NONE, 930),                                                       /* 41 */
    PLACE(NONE, NONE, 931),                                                       /* 42 */
    /* 1, Mazda RX-7 */
    PLACE(9, 20, 173), PLACE(13, 149, 174), PLACE(215, 19, 175),                  /* 1 */
    PLACE(12, 16, 176), PLACE(9, 152, 177), PLACE(215, 20, 178),                  /* 2 */
    PLACE(26, 34, 179), PLACE(67, 157, 180), PLACE(215, 28, 181),                 /* 3 */
    PLACE(27, 18, 182), PLACE(9, 151, 183), PLACE(218, 23, 184),                  /* 4 */
    PLACE(18, 22, 185), PLACE(6, 150, 186),                                       /* 5 */
    PLACE(5, 152, 187),                                                           /* 6 */
    PLACE(58, 150, 188),                                                          /* 7 */
    PLACE(59, 149, 189),                                                          /* 8 */
    PLACE(0, 19, 190), PLACE(17, 152, 191),                                       /* 9 */
    PLACE(14, 18, 192), PLACE(31, 142, 193),                                      /* 10 */
    PLACE(1, 155, 194),                                                           /* 11 */
    PLACE(53, 149, 195), PLACE(15, 14, 196),                                      /* 12 */
    PLACE(4, 150, 197),                                                           /* 13 */
    PLACE(0, 151, 198),                                                           /* 14 */
    PLACE(13, 30, 199), PLACE(49, 150, 200),                                      /* 15 */
    PLACE(53, 152, 201),                                                          /* 16 */
    PLACE(0, 153, 892),                                                           /* 17 */
    PLACE(0, 154, 893), PLACE(23, 25, 894),                                       /* 18 */
    PLACE(44, 154, 895),                                                          /* 19 */
    PLACE(20, 151, 896), PLACE(21, 26, 897),                                      /* 20 */
    PLACE(31, 157, 898),                                                          /* 21 */
    PLACE(22, 156, 899), PLACE(22, 32, 900),                                      /* 22 */
    PLACE(0, 150, 901), PLACE(29, 27, 902),                                       /* 23 */
    PLACE(41, 156, 903), PLACE(30, 21, 904),                                      /* 24 */
    PLACE(0, 150, 905),                                                           /* 25 */
    PLACE(30, 21, 906), PLACE(55, 143, 907),                                      /* 26 */
    PLACE(58, 155, 908),                                                          /* 27 */
    PLACE(61, 139, 909),                                                          /* 28 */
    PLACE(2, 153, 910),                                                           /* 29 */
    PLACE(4, 150, 911),                                                           /* 30 */
    PLACE(13, 24, 912), PLACE(41, 155, 913),                                      /* 31 */
    PLACE(58, 150, 914),                                                          /* 32 */
    PLACE(24, 23, 915), PLACE(51, 159, 916), PLACE(208, 27, 917),                 /* 33 */
    PLACE(26, 24, 918), PLACE(3, 155, 919),                                       /* 34 */
    PLACE(0, 150, 920), PLACE(27, 24, 921),                                       /* 35 */
    PLACE(7, 153, 922), PLACE(31, 24, 923),                                       /* 36 */
    PLACE(30, 150, 924), PLACE(32, 13, 925),                                      /* 37 */
    PLACE(33, 156, 926),                                                          /* 38 */
    PLACE(59, 151, 927),                                                          /* 39 */
    PLACE(48, 155, 928), PLACE(28, 31, 929),                                      /* 40 */
    PLACE(40, 152, 930),                                                          /* 41 */
    PLACE(0, 161, 931),                                                           /* 42 */
    /* 2, Mazda RX-8 */
    PLACE(2, 16, 173), PLACE(28, 153, 174), PLACE(185, 15, 175),                  /* 1 */
    PLACE(2, 9, 176), PLACE(45, 154, 177), PLACE(187, 16, 178),                   /* 2 */
    PLACE(20, 27, 179), PLACE(88, 153, 180), PLACE(223, 26, 181),                 /* 3 */
    PLACE(26, 12, 182), PLACE(26, 155, 183), PLACE(185, 18, 184),                 /* 4 */
    PLACE(21, 15, 185), PLACE(31, 150, 186),                                      /* 5 */
    PLACE(18, 153, 187),                                                          /* 6 */
    PLACE(75, 150, 188),                                                          /* 7 */
    PLACE(80, 147, 189),                                                          /* 8 */
    PLACE(6, 14, 190), PLACE(50, 151, 191),                                       /* 9 */
    PLACE(8, 12, 192), PLACE(49, 145, 193),                                       /* 10 */
    PLACE(30, 160, 194),                                                          /* 11 */
    PLACE(72, 149, 195), PLACE(9, 9, 196),                                        /* 12 */
    PLACE(18, 151, 197),                                                          /* 13 */
    PLACE(14, 151, 198),                                                          /* 14 */
    PLACE(9, 25, 199), PLACE(61, 150, 200),                                       /* 15 */
    PLACE(58, 155, 201),                                                          /* 16 */
    PLACE(48, 157, 892),                                                          /* 17 */
    PLACE(21, 152, 893), PLACE(17, 20, 894),                                      /* 18 */
    PLACE(70, 151, 895),                                                          /* 19 */
    PLACE(51, 151, 896), PLACE(18, 19, 897),                                      /* 20 */
    PLACE(54, 163, 898),                                                          /* 21 */
    PLACE(45, 156, 899), PLACE(11, 25, 900),                                      /* 22 */
    PLACE(13, 149, 901), PLACE(18, 22, 902),                                      /* 23 */
    PLACE(56, 160, 903), PLACE(21, 15, 904),                                      /* 24 */
    PLACE(14, 151, 905),                                                          /* 25 */
    PLACE(60, 145, 906), PLACE(61, 143, 907),                                     /* 26 */
    PLACE(67, 151, 908),                                                          /* 27 */
    PLACE(72, 141, 909),                                                          /* 28 */
    PLACE(29, 149, 910),                                                          /* 29 */
    PLACE(41, 149, 911),                                                          /* 30 */
    PLACE(20, 19, 912), PLACE(64, 155, 913),                                      /* 31 */
    PLACE(72, 149, 914),                                                          /* 32 */
    PLACE(16, 16, 915), PLACE(76, 154, 916), PLACE(178, 22, 917),                 /* 33 */
    PLACE(17, 20, 918), PLACE(18, 149, 919),                                      /* 34 */
    PLACE(21, 153, 920), PLACE(15, 18, 921),                                      /* 35 */
    PLACE(27, 153, 922), PLACE(19, 19, 923),                                      /* 36 */
    PLACE(56, 152, 924), PLACE(18, 8, 925),                                       /* 37 */
    PLACE(58, 151, 926),                                                          /* 38 */
    PLACE(60, 151, 927),                                                          /* 39 */
    PLACE(69, 153, 928), PLACE(13, 24, 929),                                      /* 40 */
    PLACE(72, 148, 930),                                                          /* 41 */
    PLACE(25, 164, 931),                                                          /* 42 */
    /* 3, Nissan Skyline */
    PLACE(8, 15, 173), PLACE(33, 146, 174), PLACE(235, 14, 175),                  /* 1 */
    PLACE(6, 10, 176), PLACE(34, 151, 177), PLACE(234, 15, 178),                  /* 2 */
    PLACE(22, 28, 179), PLACE(86, 154, 180), PLACE(232, 22, 181),                 /* 3 */
    PLACE(33, 12, 182), PLACE(23, 148, 183), PLACE(237, 17, 184),                 /* 4 */
    PLACE(19, 16, 185), PLACE(17, 146, 186),                                      /* 5 */
    PLACE(38, 147, 187),                                                          /* 6 */
    PLACE(80, 145, 188),                                                          /* 7 */
    PLACE(88, 147, 189),                                                          /* 8 */
    PLACE(11, 14, 190), PLACE(40, 145, 191),                                      /* 9 */
    PLACE(13, 12, 192), PLACE(49, 140, 193),                                      /* 10 */
    PLACE(23, 153, 194),                                                          /* 11 */
    PLACE(76, 145, 195), PLACE(17, 8, 196),                                       /* 12 */
    PLACE(18, 146, 197),                                                          /* 13 */
    PLACE(12, 146, 198),                                                          /* 14 */
    PLACE(21, 25, 199), PLACE(61, 147, 200),                                      /* 15 */
    PLACE(66, 149, 201),                                                          /* 16 */
    PLACE(7, 151, 892),                                                           /* 17 */
    PLACE(11, 150, 893), PLACE(19, 20, 894),                                      /* 18 */
    PLACE(64, 150, 895),                                                          /* 19 */
    PLACE(51, 148, 896), PLACE(20, 19, 897),                                      /* 20 */
    PLACE(56, 157, 898),                                                          /* 21 */
    PLACE(50, 152, 899), PLACE(16, 25, 900),                                      /* 22 */
    PLACE(15, 148, 901), PLACE(19, 21, 902),                                      /* 23 */
    PLACE(54, 153, 903), PLACE(12, 14, 904),                                      /* 24 */
    PLACE(8, 148, 905),                                                           /* 25 */
    PLACE(14, 15, 906), PLACE(80, 138, 907),                                      /* 26 */
    PLACE(86, 151, 908),                                                          /* 27 */
    PLACE(105, 137, 909),                                                         /* 28 */
    PLACE(10, 152, 910),                                                          /* 29 */
    PLACE(17, 151, 911),                                                          /* 30 */
    PLACE(8, 18, 912), PLACE(56, 151, 913),                                       /* 31 */
    PLACE(94, 144, 914),                                                          /* 32 */
    PLACE(23, 17, 915), PLACE(61, 157, 916), PLACE(216, 21, 917),                 /* 33 */
    PLACE(23, 19, 918), PLACE(14, 149, 919),                                      /* 34 */
    PLACE(16, 147, 920), PLACE(10, 18, 921),                                      /* 35 */
    PLACE(22, 148, 922), PLACE(18, 18, 923),                                      /* 36 */
    PLACE(50, 146, 924), PLACE(30, 7, 925),                                       /* 37 */
    PLACE(47, 151, 926),                                                          /* 38 */
    PLACE(72, 148, 927),                                                          /* 39 */
    PLACE(68, 151, 928), PLACE(26, 25, 929),                                      /* 40 */
    PLACE(61, 148, 930),                                                          /* 41 */
    PLACE(17, 161, 931),                                                          /* 42 */
    /* 4, Nissan Skyline */
    PLACE(8, 15, 173), PLACE(33, 146, 174), PLACE(235, 14, 175),                  /* 1 */
    PLACE(6, 10, 176), PLACE(34, 151, 177), PLACE(234, 15, 178),                  /* 2 */
    PLACE(6, 30, 179), PLACE(86, 154, 180), PLACE(232, 22, 181),                  /* 3 */
    PLACE(33, 12, 182), PLACE(23, 148, 183), PLACE(237, 17, 184),                 /* 4 */
    PLACE(19, 16, 185), PLACE(17, 146, 186),                                      /* 5 */
    PLACE(38, 147, 187),                                                          /* 6 */
    PLACE(80, 145, 188),                                                          /* 7 */
    PLACE(88, 147, 189),                                                          /* 8 */
    PLACE(11, 14, 190), PLACE(40, 145, 191),                                      /* 9 */
    PLACE(13, 12, 192), PLACE(49, 140, 193),                                      /* 10 */
    PLACE(23, 153, 194),                                                          /* 11 */
    PLACE(76, 145, 195), PLACE(17, 8, 196),                                       /* 12 */
    PLACE(18, 146, 197),                                                          /* 13 */
    PLACE(12, 146, 198),                                                          /* 14 */
    PLACE(21, 25, 199), PLACE(61, 147, 200),                                      /* 15 */
    PLACE(66, 149, 201),                                                          /* 16 */
    /* not named by its choice: see sPartChoices */
    PLACE(7, 151, 892),                                                           /* 17 */
    PLACE(11, 150, 893), PLACE(19, 20, 894),                                      /* 18 */
    PLACE(64, 150, 895),                                                          /* 19 */
    PLACE(51, 148, 896), PLACE(20, 19, 897),                                      /* 20 */
    PLACE(56, 157, 898),                                                          /* 21 */
    PLACE(50, 152, 899), PLACE(16, 25, 900),                                      /* 22 */
    PLACE(15, 148, 901), PLACE(19, 21, 902),                                      /* 23 */
    PLACE(54, 153, 903), PLACE(12, 14, 904),                                      /* 24 */
    PLACE(8, 148, 905),                                                           /* 25 */
    PLACE(14, 15, 906), PLACE(80, 138, 907),                                      /* 26 */
    PLACE(86, 151, 908),                                                          /* 27 */
    PLACE(105, 137, 909),                                                         /* 28 */
    PLACE(10, 152, 910),                                                          /* 29 */
    PLACE(17, 151, 911),                                                          /* 30 */
    PLACE(8, 18, 912), PLACE(56, 151, 913),                                       /* 31 */
    PLACE(94, 144, 914),                                                          /* 32 */
    PLACE(23, 17, 915), PLACE(61, 157, 916), PLACE(216, 21, 917),                 /* 33 */
    PLACE(23, 19, 918), PLACE(14, 149, 919),                                      /* 34 */
    PLACE(16, 147, 920), PLACE(10, 18, 921),                                      /* 35 */
    PLACE(22, 148, 922), PLACE(18, 18, 923),                                      /* 36 */
    PLACE(50, 146, 924), PLACE(30, 7, 925),                                       /* 37 */
    PLACE(47, 151, 926),                                                          /* 38 */
    PLACE(72, 148, 927),                                                          /* 39 */
    PLACE(68, 151, 928), PLACE(26, 25, 929),                                      /* 40 */
    PLACE(61, 148, 930),                                                          /* 41 */
    PLACE(17, 161, 931),                                                          /* 42 */
    /* 5, Nissan 350Z */
    PLACE(10, 16, 173), PLACE(21, 149, 174), PLACE(209, 14, 175),                 /* 1 */
    PLACE(12, 12, 176), PLACE(32, 152, 177), PLACE(210, 15, 178),                 /* 2 */
    PLACE(31, 30, 179), PLACE(77, 157, 180), PLACE(209, 23, 181),                 /* 3 */
    PLACE(23, 14, 182), PLACE(23, 151, 183), PLACE(209, 17, 184),                 /* 4 */
    PLACE(18, 18, 185), PLACE(18, 148, 186),                                      /* 5 */
    PLACE(35, 152, 187),                                                          /* 6 */
    PLACE(76, 150, 188),                                                          /* 7 */
    PLACE(83, 148, 189),                                                          /* 8 */
    PLACE(13, 14, 190), PLACE(41, 154, 191),                                      /* 9 */
    PLACE(12, 14, 192), PLACE(44, 141, 193),                                      /* 10 */
    PLACE(15, 155, 194),                                                          /* 11 */
    PLACE(73, 150, 195), PLACE(13, 10, 196),                                      /* 12 */
    PLACE(17, 150, 197),                                                          /* 13 */
    PLACE(14, 147, 198),                                                          /* 14 */
    PLACE(18, 25, 199), PLACE(64, 150, 200),                                      /* 15 */
    PLACE(64, 152, 201),                                                          /* 16 */
    PLACE(10, 153, 892),                                                          /* 17 */
    PLACE(8, 151, 893), PLACE(20, 22, 894),                                       /* 18 */
    PLACE(64, 149, 895),                                                          /* 19 */
    PLACE(49, 148, 896), PLACE(24, 20, 897),                                      /* 20 */
    PLACE(54, 155, 898),                                                          /* 21 */
    PLACE(35, 153, 899), PLACE(21, 26, 900),                                      /* 22 */
    PLACE(14, 151, 901), PLACE(26, 22, 902),                                      /* 23 */
    PLACE(57, 153, 903), PLACE(25, 17, 904),                                      /* 24 */
    PLACE(10, 149, 905),                                                          /* 25 */
    PLACE(21, 17, 906), PLACE(76, 143, 907),                                      /* 26 */
    PLACE(84, 153, 908),                                                          /* 27 */
    PLACE(105, 141, 909),                                                         /* 28 */
    PLACE(8, 151, 910),                                                           /* 29 */
    PLACE(12, 149, 911),                                                          /* 30 */
    PLACE(20, 20, 912), PLACE(42, 154, 913),                                      /* 31 */
    PLACE(91, 144, 914),                                                          /* 32 */
    PLACE(24, 18, 915), PLACE(70, 159, 916), PLACE(199, 21, 917),                 /* 33 */
    PLACE(19, 19, 918), PLACE(13, 149, 919),                                      /* 34 */
    PLACE(13, 148, 920), PLACE(21, 20, 921),                                      /* 35 */
    PLACE(16, 148, 922), PLACE(27, 20, 923),                                      /* 36 */
    PLACE(41, 147, 924), PLACE(25, 10, 925),                                      /* 37 */
    PLACE(50, 151, 926),                                                          /* 38 */
    PLACE(61, 148, 927),                                                          /* 39 */
    PLACE(66, 152, 928), PLACE(22, 26, 929),                                      /* 40 */
    PLACE(62, 150, 930),                                                          /* 41 */
    PLACE(13, 162, 931),                                                          /* 42 */
    /* 6, Nissan 240SX */
    PLACE(12, 16, 173), PLACE(21, 154, 174), PLACE(218, 17, 175),                 /* 1 */
    PLACE(14, 13, 176), PLACE(28, 154, 177), PLACE(220, 19, 178),                 /* 2 */
    PLACE(32, 31, 179), PLACE(87, 153, 180), PLACE(188, 24, 181),                 /* 3 */
    PLACE(28, 15, 182), PLACE(32, 154, 183), PLACE(219, 20, 184),                 /* 4 */
    PLACE(27, 18, 185), PLACE(28, 151, 186),                                      /* 5 */
    PLACE(15, 155, 187),                                                          /* 6 */
    PLACE(72, 152, 188),                                                          /* 7 */
    PLACE(85, 151, 189),                                                          /* 8 */
    PLACE(14, 17, 190), PLACE(61, 150, 191),                                      /* 9 */
    PLACE(15, 15, 192), PLACE(58, 145, 193),                                      /* 10 */
    PLACE(33, 150, 194),                                                          /* 11 */
    PLACE(79, 150, 195), PLACE(16, 11, 196),                                      /* 12 */
    PLACE(32, 149, 197),                                                          /* 13 */
    PLACE(21, 152, 198),                                                          /* 14 */
    PLACE(31, 28, 199), PLACE(69, 153, 200),                                      /* 15 */
    PLACE(67, 154, 201),                                                          /* 16 */
    PLACE(55, 155, 892),                                                          /* 17 */
    PLACE(30, 155, 893), PLACE(26, 22, 894),                                      /* 18 */
    PLACE(84, 150, 895),                                                          /* 19 */
    PLACE(63, 151, 896), PLACE(22, 22, 897),                                      /* 20 */
    PLACE(60, 162, 898),                                                          /* 21 */
    PLACE(51, 157, 899), PLACE(19, 27, 900),                                      /* 22 */
    PLACE(25, 149, 901), PLACE(25, 24, 902),                                      /* 23 */
    PLACE(63, 161, 903), PLACE(27, 19, 904),                                      /* 24 */
    PLACE(24, 151, 905),                                                          /* 25 */
    PLACE(26, 18, 906), PLACE(83, 148, 907),                                      /* 26 */
    PLACE(70, 153, 908),                                                          /* 27 */
    PLACE(83, 141, 909),                                                          /* 28 */
    PLACE(38, 152, 910),                                                          /* 29 */
    PLACE(50, 148, 911),                                                          /* 30 */
    PLACE(26, 21, 912), PLACE(76, 154, 913),                                      /* 31 */
    PLACE(87, 149, 914),                                                          /* 32 */
    PLACE(26, 20, 915), PLACE(83, 154, 916), PLACE(213, 25, 917),                 /* 33 */
    PLACE(23, 24, 918), PLACE(27, 152, 919),                                      /* 34 */
    PLACE(27, 151, 920), PLACE(22, 21, 921),                                      /* 35 */
    PLACE(30, 153, 922), PLACE(25, 22, 923),                                      /* 36 */
    PLACE(54, 153, 924), PLACE(22, 11, 925),                                      /* 37 */
    PLACE(58, 151, 926),                                                          /* 38 */
    PLACE(60, 153, 927),                                                          /* 39 */
    PLACE(73, 153, 928), PLACE(20, 29, 929),                                      /* 40 */
    PLACE(84, 150, 930),                                                          /* 41 */
    PLACE(25, 160, 931),                                                          /* 42 */
    /* 7, Nissan 350Z */
    PLACE(NONE, NONE, 173), PLACE(NONE, NONE, 174), PLACE(NONE, NONE, 175),       /* 1 */
    PLACE(NONE, NONE, 176), PLACE(NONE, NONE, 177), PLACE(NONE, NONE, 178),       /* 2 */
    PLACE(NONE, NONE, 179), PLACE(NONE, NONE, 180), PLACE(NONE, NONE, 181),       /* 3 */
    PLACE(NONE, NONE, 182), PLACE(NONE, NONE, 183), PLACE(NONE, NONE, 184),       /* 4 */
    PLACE(NONE, NONE, 185), PLACE(NONE, NONE, 186),                               /* 5 */
    PLACE(NONE, NONE, 187),                                                       /* 6 */
    PLACE(NONE, NONE, 188),                                                       /* 7 */
    PLACE(NONE, NONE, 189),                                                       /* 8 */
    PLACE(NONE, NONE, 190), PLACE(NONE, NONE, 191),                               /* 9 */
    PLACE(NONE, NONE, 192), PLACE(NONE, NONE, 193),                               /* 10 */
    PLACE(NONE, NONE, 194),                                                       /* 11 */
    PLACE(NONE, NONE, 195), PLACE(NONE, NONE, 196),                               /* 12 */
    PLACE(NONE, NONE, 197),                                                       /* 13 */
    PLACE(NONE, NONE, 198),                                                       /* 14 */
    PLACE(NONE, NONE, 199), PLACE(NONE, NONE, 200),                               /* 15 */
    PLACE(NONE, NONE, 201),                                                       /* 16 */
    PLACE(NONE, NONE, 892),                                                       /* 17 */
    PLACE(NONE, NONE, 893), PLACE(NONE, NONE, 894),                               /* 18 */
    PLACE(NONE, NONE, 895),                                                       /* 19 */
    PLACE(NONE, NONE, 896), PLACE(NONE, NONE, 897),                               /* 20 */
    PLACE(NONE, NONE, 898),                                                       /* 21 */
    PLACE(NONE, NONE, 899), PLACE(NONE, NONE, 900),                               /* 22 */
    PLACE(NONE, NONE, 901), PLACE(NONE, NONE, 902),                               /* 23 */
    PLACE(NONE, NONE, 903), PLACE(NONE, NONE, 904),                               /* 24 */
    PLACE(NONE, NONE, 905),                                                       /* 25 */
    PLACE(NONE, NONE, 906), PLACE(NONE, NONE, 907),                               /* 26 */
    PLACE(NONE, NONE, 908),                                                       /* 27 */
    PLACE(NONE, NONE, 909),                                                       /* 28 */
    PLACE(NONE, NONE, 910),                                                       /* 29 */
    PLACE(NONE, NONE, 911),                                                       /* 30 */
    PLACE(NONE, NONE, 912), PLACE(NONE, NONE, 913),                               /* 31 */
    PLACE(NONE, NONE, 914),                                                       /* 32 */
    PLACE(NONE, NONE, 915), PLACE(NONE, NONE, 916), PLACE(NONE, NONE, 917),       /* 33 */
    PLACE(NONE, NONE, 918), PLACE(NONE, NONE, 919),                               /* 34 */
    PLACE(NONE, NONE, 920), PLACE(NONE, NONE, 921),                               /* 35 */
    PLACE(NONE, NONE, 922), PLACE(NONE, NONE, 923),                               /* 36 */
    PLACE(NONE, NONE, 924), PLACE(NONE, NONE, 925),                               /* 37 */
    PLACE(NONE, NONE, 926),                                                       /* 38 */
    PLACE(NONE, NONE, 927),                                                       /* 39 */
    PLACE(NONE, NONE, 928), PLACE(NONE, NONE, 929),                               /* 40 */
    PLACE(NONE, NONE, 930),                                                       /* 41 */
    PLACE(NONE, NONE, 931),                                                       /* 42 */
    /* 8, Toyota Supra */
    PLACE(16, 18, 173), PLACE(35, 147, 174), PLACE(230, 18, 175),                 /* 1 */
    PLACE(19, 15, 176), PLACE(74, 153, 177), PLACE(231, 19, 178),                 /* 2 */
    PLACE(33, 34, 179), PLACE(73, 155, 180), PLACE(231, 27, 181),                 /* 3 */
    PLACE(32, 17, 182), PLACE(26, 149, 183), PLACE(230, 21, 184),                 /* 4 */
    PLACE(28, 21, 185), PLACE(37, 147, 186),                                      /* 5 */
    PLACE(20, 146, 187),                                                          /* 6 */
    PLACE(79, 151, 188),                                                          /* 7 */
    PLACE(78, 147, 189),                                                          /* 8 */
    PLACE(15, 17, 190), PLACE(61, 151, 191),                                      /* 9 */
    PLACE(13, 17, 192), PLACE(52, 140, 193),                                      /* 10 */
    PLACE(23, 153, 194),                                                          /* 11 */
    PLACE(74, 148, 195), PLACE(12, 13, 196),                                      /* 12 */
    PLACE(23, 148, 197),                                                          /* 13 */
    PLACE(21, 148, 198),                                                          /* 14 */
    PLACE(28, 29, 199), PLACE(67, 149, 200),                                      /* 15 */
    PLACE(73, 150, 201),                                                          /* 16 */
    PLACE(13, 154, 892),                                                          /* 17 */
    PLACE(14, 151, 893), PLACE(25, 24, 894),                                      /* 18 */
    PLACE(62, 150, 895),                                                          /* 19 */
    PLACE(47, 149, 896), PLACE(14, 24, 897),                                      /* 20 */
    PLACE(53, 157, 898),                                                          /* 21 */
    PLACE(49, 153, 899), PLACE(23, 30, 900),                                      /* 22 */
    PLACE(16, 151, 901), PLACE(29, 25, 902),                                      /* 23 */
    PLACE(60, 154, 903), PLACE(15, 19, 904),                                      /* 24 */
    PLACE(12, 148, 905),                                                          /* 25 */
    PLACE(18, 19, 906), PLACE(81, 139, 907),                                      /* 26 */
    PLACE(83, 152, 908),                                                          /* 27 */
    PLACE(101, 137, 909),                                                         /* 28 */
    PLACE(14, 152, 910),                                                          /* 29 */
    PLACE(22, 151, 911),                                                          /* 30 */
    PLACE(17, 23, 912), PLACE(62, 151, 913),                                      /* 31 */
    PLACE(85, 144, 914),                                                          /* 32 */
    PLACE(27, 21, 915), PLACE(67, 159, 916), PLACE(225, 26, 917),                 /* 33 */
    PLACE(28, 23, 918), PLACE(15, 150, 919),                                      /* 34 */
    PLACE(19, 147, 920), PLACE(13, 23, 921),                                      /* 35 */
    PLACE(26, 149, 922), PLACE(30, 23, 923),                                      /* 36 */
    PLACE(52, 148, 924), PLACE(37, 12, 925),                                      /* 37 */
    PLACE(52, 151, 926),                                                          /* 38 */
    PLACE(76, 148, 927),                                                          /* 39 */
    PLACE(68, 152, 928), PLACE(33, 29, 929),                                      /* 40 */
    PLACE(65, 149, 930),                                                          /* 41 */
    PLACE(21, 161, 931),                                                          /* 42 */
    /* 9, Mazda RX-8 */
    PLACE(11, 13, 173), PLACE(28, 153, 174), PLACE(185, 15, 175),                 /* 1 */
    PLACE(2, 9, 176), PLACE(45, 154, 177), PLACE(187, 16, 178),                   /* 2 */
    PLACE(23, 27, 179), PLACE(88, 153, 180), PLACE(223, 26, 181),                 /* 3 */
    PLACE(26, 12, 182), PLACE(26, 155, 183), PLACE(185, 18, 184),                 /* 4 */
    PLACE(22, 15, 185), PLACE(31, 150, 186),                                      /* 5 */
    PLACE(18, 153, 187),                                                          /* 6 */
    PLACE(75, 150, 188),                                                          /* 7 */
    PLACE(80, 147, 189),                                                          /* 8 */
    PLACE(4, 13, 190), PLACE(50, 151, 191),                                       /* 9 */
    PLACE(8, 12, 192), PLACE(49, 145, 193),                                       /* 10 */
    PLACE(30, 160, 194),                                                          /* 11 */
    PLACE(72, 149, 195), PLACE(12, 8, 196),                                       /* 12 */
    PLACE(18, 151, 197),                                                          /* 13 */
    PLACE(14, 151, 198),                                                          /* 14 */
    PLACE(9, 25, 199), PLACE(61, 150, 200),                                       /* 15 */
    PLACE(58, 155, 201),                                                          /* 16 */
    PLACE(48, 157, 892),                                                          /* 17 */
    PLACE(21, 152, 893), PLACE(17, 19, 894),                                      /* 18 */
    PLACE(70, 151, 895),                                                          /* 19 */
    PLACE(51, 151, 896), PLACE(18, 19, 897),                                      /* 20 */
    PLACE(54, 163, 898),                                                          /* 21 */
    PLACE(45, 156, 899), PLACE(11, 25, 900),                                      /* 22 */
    PLACE(13, 149, 901), PLACE(16, 20, 902),                                      /* 23 */
    PLACE(56, 160, 903), PLACE(21, 15, 904),                                      /* 24 */
    PLACE(14, 151, 905),                                                          /* 25 */
    PLACE(60, 145, 906), PLACE(61, 143, 907),                                     /* 26 */
    PLACE(67, 151, 908),                                                          /* 27 */
    PLACE(72, 141, 909),                                                          /* 28 */
    PLACE(29, 149, 910),                                                          /* 29 */
    PLACE(41, 149, 911),                                                          /* 30 */
    PLACE(20, 17, 912), PLACE(64, 155, 913),                                      /* 31 */
    PLACE(72, 149, 914),                                                          /* 32 */
    PLACE(18, 16, 915), PLACE(76, 154, 916), PLACE(178, 22, 917),                 /* 33 */
    PLACE(16, 19, 918), PLACE(18, 149, 919),                                      /* 34 */
    PLACE(21, 153, 920), PLACE(15, 18, 921),                                      /* 35 */
    PLACE(27, 153, 922), PLACE(19, 19, 923),                                      /* 36 */
    PLACE(56, 152, 924), PLACE(18, 8, 925),                                       /* 37 */
    PLACE(58, 151, 926),                                                          /* 38 */
    PLACE(60, 151, 927),                                                          /* 39 */
    PLACE(69, 153, 928), PLACE(13, 24, 929),                                      /* 40 */
    PLACE(72, 148, 930),                                                          /* 41 */
    PLACE(25, 164, 931),                                                          /* 42 */
    /* 10, Subaru Impreza WRX STi */
    PLACE(20, 20, 173), PLACE(40, 148, 174), PLACE(19, 14, 175),                  /* 1 */
    PLACE(19, 14, 176), PLACE(46, 152, 177), PLACE(229, 19, 178),                 /* 2 */
    PLACE(20, 34, 179), PLACE(97, 152, 180), PLACE(229, 27, 181),                 /* 3 */
    PLACE(25, 17, 182), PLACE(36, 151, 183), PLACE(229, 21, 184),                 /* 4 */
    PLACE(23, 20, 185), PLACE(35, 146, 186),                                      /* 5 */
    PLACE(31, 155, 187),                                                          /* 6 */
    PLACE(89, 146, 188),                                                          /* 7 */
    PLACE(94, 148, 189),                                                          /* 8 */
    PLACE(18, 16, 190), PLACE(51, 150, 191),                                      /* 9 */
    PLACE(13, 16, 192), PLACE(72, 143, 193),                                      /* 10 */
    PLACE(34, 156, 194),                                                          /* 11 */
    PLACE(86, 145, 195), PLACE(15, 13, 196),                                      /* 12 */
    PLACE(34, 147, 197),                                                          /* 13 */
    PLACE(31, 146, 198),                                                          /* 14 */
    PLACE(31, 28, 199), PLACE(76, 149, 200),                                      /* 15 */
    PLACE(80, 151, 201),                                                          /* 16 */
    PLACE(20, 153, 892),                                                          /* 17 */
    PLACE(23, 151, 893), PLACE(22, 24, 894),                                      /* 18 */
    PLACE(76, 150, 895),                                                          /* 19 */
    PLACE(58, 149, 896), PLACE(23, 24, 897),                                      /* 20 */
    PLACE(64, 156, 898),                                                          /* 21 */
    PLACE(59, 152, 899), PLACE(20, 29, 900),                                      /* 22 */
    PLACE(29, 149, 901), PLACE(24, 26, 902),                                      /* 23 */
    PLACE(70, 154, 903), PLACE(23, 19, 904),                                      /* 24 */
    PLACE(24, 148, 905),                                                          /* 25 */
    PLACE(23, 20, 906), PLACE(86, 139, 907),                                      /* 26 */
    PLACE(90, 151, 908),                                                          /* 27 */
    PLACE(111, 138, 909),                                                         /* 28 */
    PLACE(21, 153, 910),                                                          /* 29 */
    PLACE(33, 150, 911),                                                          /* 30 */
    PLACE(21, 23, 912), PLACE(66, 152, 913),                                      /* 31 */
    PLACE(98, 147, 914),                                                          /* 32 */
    PLACE(23, 20, 915), PLACE(78, 159, 916), PLACE(218, 25, 917),                 /* 33 */
    PLACE(25, 22, 918), PLACE(28, 149, 919),                                      /* 34 */
    PLACE(28, 148, 920), PLACE(22, 23, 921),                                      /* 35 */
    PLACE(34, 149, 922), PLACE(26, 22, 923),                                      /* 36 */
    PLACE(62, 145, 924), PLACE(26, 11, 925),                                      /* 37 */
    PLACE(62, 151, 926),                                                          /* 38 */
    PLACE(81, 148, 927),                                                          /* 39 */
    PLACE(82, 151, 928), PLACE(23, 29, 929),                                      /* 40 */
    PLACE(77, 149, 930),                                                          /* 41 */
    PLACE(29, 161, 931),                                                          /* 42 */
    /* 11, Lexus IS300 */
    PLACE(1, 13, 173), PLACE(29, 154, 174), PLACE(225, 11, 175),                  /* 1 */
    PLACE(0, 7, 176), PLACE(48, 154, 177), PLACE(225, 14, 178),                   /* 2 */
    PLACE(3, 26, 179), PLACE(74, 153, 180), PLACE(224, 20, 181),                  /* 3 */
    PLACE(12, 9, 182), PLACE(11, 152, 183), PLACE(222, 14, 184),                  /* 4 */
    PLACE(13, 12, 185), PLACE(31, 148, 186),                                      /* 5 */
    PLACE(29, 148, 187),                                                          /* 6 */
    PLACE(63, 148, 188),                                                          /* 7 */
    PLACE(58, 146, 189),                                                          /* 8 */
    PLACE(1, 11, 190), PLACE(34, 147, 191),                                       /* 9 */
    PLACE(3, 10, 192), PLACE(55, 146, 193),                                       /* 10 */
    PLACE(0, 158, 194),                                                           /* 11 */
    PLACE(62, 148, 195), PLACE(2, 5, 196),                                        /* 12 */
    PLACE(5, 151, 197),                                                           /* 13 */
    PLACE(4, 150, 198),                                                           /* 14 */
    PLACE(4, 21, 199), PLACE(49, 152, 200),                                       /* 15 */
    PLACE(51, 154, 201),                                                          /* 16 */
    PLACE(37, 156, 892),                                                          /* 17 */
    PLACE(26, 152, 893), PLACE(10, 17, 894),                                      /* 18 */
    PLACE(57, 150, 895),                                                          /* 19 */
    PLACE(54, 148, 896), PLACE(9, 16, 897),                                       /* 20 */
    PLACE(38, 165, 898),                                                          /* 21 */
    PLACE(38, 153, 899), PLACE(7, 23, 900),                                       /* 22 */
    PLACE(1, 152, 901), PLACE(10, 19, 902),                                       /* 23 */
    PLACE(41, 163, 903), PLACE(11, 13, 904),                                      /* 24 */
    PLACE(0, 151, 905),                                                           /* 25 */
    PLACE(8, 12, 906), PLACE(58, 142, 907),                                       /* 26 */
    PLACE(60, 151, 908),                                                          /* 27 */
    PLACE(57, 142, 909),                                                          /* 28 */
    PLACE(17, 154, 910),                                                          /* 29 */
    PLACE(34, 151, 911),                                                          /* 30 */
    PLACE(8, 15, 912), PLACE(49, 156, 913),                                       /* 31 */
    PLACE(57, 148, 914),                                                          /* 32 */
    PLACE(12, 14, 915), PLACE(64, 154, 916), PLACE(217, 17, 917),                 /* 33 */
    PLACE(9, 18, 918), PLACE(7, 152, 919),                                        /* 34 */
    PLACE(17, 153, 920), PLACE(8, 17, 921),                                       /* 35 */
    PLACE(25, 155, 922), PLACE(9, 16, 923),                                       /* 36 */
    PLACE(43, 151, 924), PLACE(10, 6, 925),                                       /* 37 */
    PLACE(57, 148, 926),                                                          /* 38 */
    PLACE(54, 150, 927),                                                          /* 39 */
    PLACE(60, 150, 928), PLACE(10, 23, 929),                                      /* 40 */
    PLACE(56, 150, 930),                                                          /* 41 */
    PLACE(4, 162, 931),                                                           /* 42 */
    /* 12, Mitsubishi Eclipse GSX */
    PLACE(14, 18, 173), PLACE(27, 151, 174), PLACE(227, 18, 175),                 /* 1 */
    PLACE(12, 14, 176), PLACE(64, 155, 177), PLACE(220, 18, 178),                 /* 2 */
    PLACE(13, 32, 179), PLACE(82, 161, 180), PLACE(219, 25, 181),                 /* 3 */
    PLACE(16, 14, 182), PLACE(28, 153, 183), PLACE(219, 20, 184),                 /* 4 */
    PLACE(15, 19, 185), PLACE(19, 151, 186),                                      /* 5 */
    PLACE(19, 154, 187),                                                          /* 6 */
    PLACE(80, 151, 188),                                                          /* 7 */
    PLACE(81, 151, 189),                                                          /* 8 */
    PLACE(12, 16, 190), PLACE(38, 151, 191),                                      /* 9 */
    PLACE(7, 15, 192), PLACE(46, 145, 193),                                       /* 10 */
    PLACE(24, 158, 194),                                                          /* 11 */
    PLACE(75, 150, 195), PLACE(12, 10, 196),                                      /* 12 */
    PLACE(27, 150, 197),                                                          /* 13 */
    PLACE(21, 149, 198),                                                          /* 14 */
    PLACE(18, 27, 199), PLACE(70, 152, 200),                                      /* 15 */
    PLACE(67, 154, 201),                                                          /* 16 */
    PLACE(13, 156, 892),                                                          /* 17 */
    PLACE(15, 154, 893), PLACE(15, 22, 894),                                      /* 18 */
    PLACE(67, 152, 895),                                                          /* 19 */
    PLACE(49, 153, 896), PLACE(18, 23, 897),                                      /* 20 */
    PLACE(52, 158, 898),                                                          /* 21 */
    PLACE(41, 158, 899), PLACE(12, 29, 900),                                      /* 22 */
    PLACE(17, 153, 901), PLACE(18, 24, 902),                                      /* 23 */
    PLACE(62, 156, 903), PLACE(17, 17, 904),                                      /* 24 */
    PLACE(17, 151, 905),                                                          /* 25 */
    PLACE(18, 17, 906), PLACE(75, 142, 907),                                      /* 26 */
    PLACE(76, 156, 908),                                                          /* 27 */
    PLACE(98, 143, 909),                                                          /* 28 */
    PLACE(13, 156, 910),                                                          /* 29 */
    PLACE(20, 152, 911),                                                          /* 30 */
    PLACE(12, 20, 912), PLACE(59, 156, 913),                                      /* 31 */
    PLACE(85, 148, 914),                                                          /* 32 */
    PLACE(16, 20, 915), PLACE(70, 162, 916), PLACE(211, 24, 917),                 /* 33 */
    PLACE(16, 22, 918), PLACE(17, 153, 919),                                      /* 34 */
    PLACE(15, 151, 920), PLACE(14, 22, 921),                                      /* 35 */
    PLACE(24, 151, 922), PLACE(18, 22, 923),                                      /* 36 */
    PLACE(45, 150, 924), PLACE(19, 11, 925),                                      /* 37 */
    PLACE(52, 153, 926),                                                          /* 38 */
    PLACE(66, 152, 927),                                                          /* 39 */
    PLACE(66, 155, 928), PLACE(16, 29, 929),                                      /* 40 */
    PLACE(66, 151, 930),                                                          /* 41 */
    PLACE(21, 164, 931),                                                          /* 42 */
    /* 13, Toyota Supra */
    PLACE(16, 19, 173), PLACE(35, 147, 174), PLACE(230, 18, 175),                 /* 1 */
    PLACE(5, 14, 176), PLACE(74, 153, 177), PLACE(231, 19, 178),                  /* 2 */
    PLACE(30, 32, 179), PLACE(73, 155, 180), PLACE(231, 27, 181),                 /* 3 */
    PLACE(16, 16, 182), PLACE(26, 149, 183), PLACE(230, 21, 184),                 /* 4 */
    PLACE(12, 21, 185), PLACE(37, 147, 186),                                      /* 5 */
    PLACE(20, 146, 187),                                                          /* 6 */
    PLACE(79, 151, 188),                                                          /* 7 */
    PLACE(78, 147, 189),                                                          /* 8 */
    PLACE(15, 17, 190), PLACE(61, 151, 191),                                      /* 9 */
    PLACE(13, 17, 192), PLACE(52, 140, 193),                                      /* 10 */
    PLACE(23, 153, 194),                                                          /* 11 */
    PLACE(74, 148, 195), PLACE(12, 13, 196),                                      /* 12 */
    PLACE(23, 148, 197),                                                          /* 13 */
    PLACE(21, 148, 198),                                                          /* 14 */
    PLACE(28, 29, 199), PLACE(67, 149, 200),                                      /* 15 */
    PLACE(73, 150, 201),                                                          /* 16 */
    PLACE(13, 154, 892),                                                          /* 17 */
    PLACE(14, 151, 893), PLACE(24, 24, 894),                                      /* 18 */
    PLACE(62, 150, 895),                                                          /* 19 */
    PLACE(47, 149, 896), PLACE(14, 24, 897),                                      /* 20 */
    PLACE(53, 157, 898),                                                          /* 21 */
    PLACE(49, 153, 899), PLACE(23, 30, 900),                                      /* 22 */
    PLACE(16, 151, 901), PLACE(29, 25, 902),                                      /* 23 */
    PLACE(60, 154, 903), PLACE(15, 19, 904),                                      /* 24 */
    PLACE(12, 148, 905),                                                          /* 25 */
    PLACE(18, 19, 906), PLACE(81, 139, 907),                                      /* 26 */
    PLACE(83, 152, 908),                                                          /* 27 */
    PLACE(101, 137, 909),                                                         /* 28 */
    PLACE(14, 152, 910),                                                          /* 29 */
    PLACE(22, 151, 911),                                                          /* 30 */
    PLACE(17, 23, 912), PLACE(62, 151, 913),                                      /* 31 */
    PLACE(85, 144, 914),                                                          /* 32 */
    PLACE(27, 21, 915), PLACE(67, 159, 916), PLACE(225, 26, 917),                 /* 33 */
    PLACE(28, 23, 918), PLACE(15, 150, 919),                                      /* 34 */
    PLACE(19, 147, 920), PLACE(13, 23, 921),                                      /* 35 */
    PLACE(26, 149, 922), PLACE(30, 23, 923),                                      /* 36 */
    PLACE(52, 148, 924), PLACE(37, 12, 925),                                      /* 37 */
    PLACE(52, 151, 926),                                                          /* 38 */
    PLACE(76, 148, 927),                                                          /* 39 */
    PLACE(68, 152, 928), PLACE(33, 29, 929),                                      /* 40 */
    PLACE(65, 149, 930),                                                          /* 41 */
    PLACE(21, 161, 931),                                                          /* 42 */
    /* 14, Volkswagen Golf GTI */
    PLACE(2, 16, 173), PLACE(39, 147, 174), PLACE(93, 84, 175),                   /* 1 */
    PLACE(0, 9, 176), PLACE(49, 149, 177), PLACE(213, 0, 178),                    /* 2 */
    PLACE(0, 29, 179), PLACE(103, 152, 180), PLACE(9, 156, 181),                  /* 3 */
    PLACE(6, 12, 182), PLACE(42, 149, 183), PLACE(4, 148, 184),                   /* 4 */
    PLACE(2, 16, 185), PLACE(33, 147, 186),                                       /* 5 */
    PLACE(39, 148, 187),                                                          /* 6 */
    PLACE(96, 148, 188),                                                          /* 7 */
    PLACE(92, 147, 189),                                                          /* 8 */
    PLACE(0, 12, 190), PLACE(57, 148, 191),                                       /* 9 */
    PLACE(0, 12, 192), PLACE(74, 141, 193),                                       /* 10 */
    PLACE(40, 153, 194),                                                          /* 11 */
    PLACE(92, 147, 195), PLACE(0, 8, 196),                                        /* 12 */
    PLACE(42, 147, 197),                                                          /* 13 */
    PLACE(35, 146, 198),                                                          /* 14 */
    PLACE(6, 24, 199), PLACE(84, 147, 200),                                       /* 15 */
    PLACE(78, 148, 201),                                                          /* 16 */
    PLACE(27, 151, 892),                                                          /* 17 */
    PLACE(30, 150, 893), PLACE(0, 20, 894),                                       /* 18 */
    PLACE(81, 149, 895),                                                          /* 19 */
    PLACE(67, 147, 896), PLACE(5, 19, 897),                                       /* 20 */
    PLACE(72, 155, 898),                                                          /* 21 */
    PLACE(58, 152, 899), PLACE(0, 25, 900),                                       /* 22 */
    PLACE(33, 147, 901), PLACE(5, 21, 902),                                       /* 23 */
    PLACE(76, 153, 903), PLACE(5, 14, 904),                                       /* 24 */
    PLACE(32, 144, 905),                                                          /* 25 */
    PLACE(5, 15, 906), PLACE(92, 138, 907),                                       /* 26 */
    PLACE(93, 151, 908),                                                          /* 27 */
    PLACE(108, 138, 909),                                                         /* 28 */
    PLACE(33, 152, 910),                                                          /* 29 */
    PLACE(38, 145, 911),                                                          /* 30 */
    PLACE(0, 17, 912), PLACE(78, 152, 913),                                       /* 31 */
    PLACE(97, 146, 914),                                                          /* 32 */
    PLACE(0, 16, 915), PLACE(92, 155, 916), PLACE(174, 21, 917),                  /* 33 */
    PLACE(3, 20, 918), PLACE(37, 148, 919),                                       /* 34 */
    PLACE(37, 147, 920), PLACE(1, 18, 921),                                       /* 35 */
    PLACE(42, 148, 922), PLACE(6, 18, 923),                                       /* 36 */
    PLACE(62, 147, 924), PLACE(5, 7, 925),                                        /* 37 */
    PLACE(70, 150, 926),                                                          /* 38 */
    PLACE(87, 147, 927),                                                          /* 39 */
    PLACE(79, 148, 928), PLACE(6, 25, 929),                                       /* 40 */
    PLACE(81, 148, 930),                                                          /* 41 */
    PLACE(34, 160, 931),                                                          /* 42 */
    /* 15, Audi TT */
    PLACE(11, 16, 173), PLACE(30, 151, 174), PLACE(199, 16, 175),                 /* 1 */
    PLACE(11, 12, 176), PLACE(43, 151, 177), PLACE(197, 18, 178),                 /* 2 */
    PLACE(16, 31, 179), PLACE(81, 159, 180), PLACE(198, 26, 181),                 /* 3 */
    PLACE(15, 16, 182), PLACE(23, 151, 183), PLACE(193, 19, 184),                 /* 4 */
    PLACE(14, 18, 185), PLACE(22, 151, 186),                                      /* 5 */
    PLACE(12, 158, 187),                                                          /* 6 */
    PLACE(66, 153, 188),                                                          /* 7 */
    PLACE(7, 151, 189),                                                           /* 8 */
    PLACE(6, 18, 190), PLACE(36, 156, 191),                                       /* 9 */
    PLACE(11, 14, 192), PLACE(55, 151, 193),                                      /* 10 */
    PLACE(28, 158, 194),                                                          /* 11 */
    PLACE(82, 152, 195), PLACE(11, 11, 196),                                      /* 12 */
    PLACE(9, 151, 197),                                                           /* 13 */
    PLACE(19, 153, 198),                                                          /* 14 */
    PLACE(5, 28, 199), PLACE(66, 151, 200),                                       /* 15 */
    PLACE(33, 147, 201),                                                          /* 16 */
    PLACE(40, 155, 892),                                                          /* 17 */
    PLACE(21, 151, 893), PLACE(10, 22, 894),                                      /* 18 */
    PLACE(60, 156, 895),                                                          /* 19 */
    PLACE(62, 149, 896), PLACE(13, 22, 897),                                      /* 20 */
    PLACE(56, 163, 898),                                                          /* 21 */
    PLACE(30, 155, 899), PLACE(10, 28, 900),                                      /* 22 */
    PLACE(10, 150, 901), PLACE(14, 24, 902),                                      /* 23 */
    PLACE(62, 162, 903), PLACE(17, 17, 904),                                      /* 24 */
    PLACE(16, 152, 905),                                                          /* 25 */
    PLACE(9, 18, 906), PLACE(70, 149, 907),                                       /* 26 */
    PLACE(66, 153, 908),                                                          /* 27 */
    PLACE(63, 140, 909),                                                          /* 28 */
    PLACE(9, 153, 910),                                                           /* 29 */
    PLACE(48, 156, 911),                                                          /* 30 */
    PLACE(13, 20, 912), PLACE(70, 154, 913),                                      /* 31 */
    PLACE(66, 147, 914),                                                          /* 32 */
    PLACE(13, 19, 915), PLACE(79, 155, 916), PLACE(20, 24, 917),                  /* 33 */
    PLACE(16, 21, 918), PLACE(20, 154, 919),                                      /* 34 */
    PLACE(20, 153, 920), PLACE(7, 23, 921),                                       /* 35 */
    PLACE(42, 156, 922), PLACE(14, 23, 923),                                      /* 36 */
    PLACE(55, 152, 924), PLACE(14, 10, 925),                                      /* 37 */
    PLACE(55, 152, 926),                                                          /* 38 */
    PLACE(49, 152, 927),                                                          /* 39 */
    PLACE(52, 147, 928), PLACE(13, 26, 929),                                      /* 40 */
    PLACE(69, 153, 930),                                                          /* 41 */
    PLACE(19, 155, 931),                                                          /* 42 */
    /* 16, Mitsubishi Lancer EVO VIII */
    PLACE(0, 14, 173), PLACE(35, 143, 174), PLACE(221, 11, 175),                  /* 1 */
    PLACE(5, 7, 176), PLACE(39, 147, 177), PLACE(222, 12, 178),                   /* 2 */
    PLACE(9, 28, 179), PLACE(94, 150, 180), PLACE(220, 20, 181),                  /* 3 */
    PLACE(16, 10, 182), PLACE(32, 146, 183), PLACE(215, 16, 184),                 /* 4 */
    PLACE(11, 14, 185), PLACE(32, 143, 186),                                      /* 5 */
    PLACE(43, 145, 187),                                                          /* 6 */
    PLACE(90, 145, 188),                                                          /* 7 */
    PLACE(96, 143, 189),                                                          /* 8 */
    PLACE(6, 13, 190), PLACE(66, 145, 191),                                       /* 9 */
    PLACE(1, 10, 192), PLACE(71, 135, 193),                                       /* 10 */
    PLACE(27, 151, 194),                                                          /* 11 */
    PLACE(80, 144, 195), PLACE(2, 6, 196),                                        /* 12 */
    PLACE(30, 145, 197),                                                          /* 13 */
    PLACE(23, 146, 198),                                                          /* 14 */
    PLACE(22, 22, 199), PLACE(65, 144, 200),                                      /* 15 */
    PLACE(67, 145, 201),                                                          /* 16 */
    PLACE(21, 147, 892),                                                          /* 17 */
    PLACE(24, 148, 893), PLACE(17, 18, 894),                                      /* 18 */
    PLACE(73, 147, 895),                                                          /* 19 */
    PLACE(56, 144, 896), PLACE(14, 18, 897),                                      /* 20 */
    PLACE(62, 155, 898),                                                          /* 21 */
    PLACE(60, 149, 899), PLACE(9, 23, 900),                                       /* 22 */
    PLACE(25, 143, 901), PLACE(15, 19, 902),                                      /* 23 */
    PLACE(65, 152, 903), PLACE(15, 12, 904),                                      /* 24 */
    PLACE(24, 142, 905),                                                          /* 25 */
    PLACE(17, 13, 906), PLACE(80, 133, 907),                                      /* 26 */
    PLACE(89, 149, 908),                                                          /* 27 */
    PLACE(111, 132, 909),                                                         /* 28 */
    PLACE(24, 146, 910),                                                          /* 29 */
    PLACE(32, 144, 911),                                                          /* 30 */
    PLACE(8, 16, 912), PLACE(66, 148, 913),                                       /* 31 */
    PLACE(90, 139, 914),                                                          /* 32 */
    PLACE(17, 15, 915), PLACE(77, 152, 916), PLACE(212, 20, 917),                 /* 33 */
    PLACE(14, 19, 918), PLACE(26, 147, 919),                                      /* 34 */
    PLACE(26, 142, 920), PLACE(12, 17, 921),                                      /* 35 */
    PLACE(34, 146, 922), PLACE(16, 16, 923),                                      /* 36 */
    PLACE(57, 144, 924), PLACE(14, 5, 925),                                       /* 37 */
    PLACE(60, 150, 926),                                                          /* 38 */
    PLACE(84, 145, 927),                                                          /* 39 */
    PLACE(75, 148, 928), PLACE(15, 23, 929),                                      /* 40 */
    PLACE(80, 145, 930),                                                          /* 41 */
    PLACE(29, 155, 931),                                                          /* 42 */
    /* 17, Toyota Celica */
    PLACE(11, 16, 173), PLACE(26, 145, 174), PLACE(222, 19, 175),                 /* 1 */
    PLACE(17, 14, 176), PLACE(60, 149, 177), PLACE(222, 18, 178),                 /* 2 */
    PLACE(11, 33, 179), PLACE(95, 155, 180), PLACE(221, 26, 181),                 /* 3 */
    PLACE(19, 16, 182), PLACE(26, 147, 183), PLACE(221, 21, 184),                 /* 4 */
    PLACE(17, 20, 185), PLACE(24, 145, 186),                                      /* 5 */
    PLACE(25, 150, 187),                                                          /* 6 */
    PLACE(81, 146, 188),                                                          /* 7 */
    PLACE(82, 146, 189),                                                          /* 8 */
    PLACE(11, 15, 190), PLACE(44, 149, 191),                                      /* 9 */
    PLACE(8, 15, 192), PLACE(50, 139, 193),                                       /* 10 */
    PLACE(27, 152, 194),                                                          /* 11 */
    PLACE(78, 145, 195), PLACE(9, 11, 196),                                       /* 12 */
    PLACE(27, 146, 197),                                                          /* 13 */
    PLACE(24, 146, 198),                                                          /* 14 */
    PLACE(17, 27, 199), PLACE(69, 146, 200),                                      /* 15 */
    PLACE(68, 147, 201),                                                          /* 16 */
    PLACE(16, 150, 892),                                                          /* 17 */
    PLACE(17, 149, 893), PLACE(17, 23, 894),                                      /* 18 */
    PLACE(63, 149, 895),                                                          /* 19 */
    PLACE(50, 146, 896), PLACE(19, 23, 897),                                      /* 20 */
    PLACE(59, 156, 898),                                                          /* 21 */
    PLACE(43, 152, 899), PLACE(15, 28, 900),                                      /* 22 */
    PLACE(19, 146, 901), PLACE(19, 24, 902),                                      /* 23 */
    PLACE(62, 153, 903), PLACE(21, 18, 904),                                      /* 24 */
    PLACE(13, 146, 905),                                                          /* 25 */
    PLACE(19, 19, 906), PLACE(78, 139, 907),                                      /* 26 */
    PLACE(80, 150, 908),                                                          /* 27 */
    PLACE(106, 140, 909),                                                         /* 28 */
    PLACE(17, 151, 910),                                                          /* 29 */
    PLACE(27, 147, 911),                                                          /* 30 */
    PLACE(12, 21, 912), PLACE(64, 152, 913),                                      /* 31 */
    PLACE(86, 145, 914),                                                          /* 32 */
    PLACE(19, 20, 915), PLACE(78, 156, 916), PLACE(218, 24, 917),                 /* 33 */
    PLACE(15, 22, 918), PLACE(22, 148, 919),                                      /* 34 */
    PLACE(18, 146, 920), PLACE(12, 24, 921),                                      /* 35 */
    PLACE(27, 149, 922), PLACE(21, 22, 923),                                      /* 36 */
    PLACE(42, 148, 924), PLACE(20, 11, 925),                                      /* 37 */
    PLACE(54, 151, 926),                                                          /* 38 */
    PLACE(67, 147, 927),                                                          /* 39 */
    PLACE(65, 151, 928), PLACE(18, 29, 929),                                      /* 40 */
    PLACE(64, 148, 930),                                                          /* 41 */
    PLACE(22, 158, 931),                                                          /* 42 */
};

/* ---- the choices: 104 a car, in the order car_setup.c reads them. Each
 * names its run among the placements above, where a kind's cars follow one
 * another. */

#define TWO(first)          { 2, (first) }, { 2, (first) + 2 }
#define SIX_PAIRS(first)    TWO(first), TWO((first) + 4), TWO((first) + 8)
#define SIX_ONES(first) \
    { 1, (first) }, { 1, (first) + 1 }, { 1, (first) + 2 }, \
    { 1, (first) + 3 }, { 1, (first) + 4 }, { 1, (first) + 5 }

/* The first placement of each kind, and how many a car has of it. */
#define FRONT_CHOICES(car)  SIX_PAIRS(24 * (car)), SIX_PAIRS(24 * (car) + 12)
#define REAR_CHOICES(car)   SIX_PAIRS(432 + 24 * (car)), SIX_PAIRS(432 + 24 * (car) + 12)
#define SKIRT_CHOICES(car)  SIX_ONES(864 + 6 * (car))
#define HOOD_CHOICES(car)   SIX_ONES(972 + 6 * (car))
#define RIM_CHOICES(car) \
    SIX_PAIRS(1080 + 38 * (car)), SIX_PAIRS(1080 + 38 * (car) + 12), \
    SIX_PAIRS(1080 + 38 * (car) + 24), { 2, 1080 + 38 * (car) + 36 }
#define ROOF_CHOICES(car)   SIX_ONES(1764 + 6 * (car))
#define NEON_CHOICE(car)    { 3, 1872 + 3 * (car) }

/* A vinyl's number of pictures, and its first among the car's sixty-nine. */
#define VINYLS_OF(car)      (1926 + 69 * (car))
#define VINYLS_1_TO_16(first) \
    { 3, (first) + 0 }, { 3, (first) + 3 }, { 3, (first) + 6 }, { 3, (first) + 9 }, \
    { 2, (first) + 12 }, { 1, (first) + 14 }, { 1, (first) + 15 }, { 1, (first) + 16 }, \
    { 2, (first) + 17 }, { 2, (first) + 19 }, { 1, (first) + 21 }, { 2, (first) + 22 }, \
    { 1, (first) + 24 }, { 1, (first) + 25 }, { 2, (first) + 26 }, { 1, (first) + 28 }
#define VINYLS_18_TO_42(first) \
    { 2, (first) + 30 }, { 1, (first) + 32 }, { 2, (first) + 33 }, { 1, (first) + 35 }, \
    { 2, (first) + 36 }, { 2, (first) + 38 }, { 2, (first) + 40 }, { 1, (first) + 42 }, \
    { 2, (first) + 43 }, { 1, (first) + 45 }, { 1, (first) + 46 }, { 1, (first) + 47 }, \
    { 1, (first) + 48 }, { 2, (first) + 49 }, { 1, (first) + 51 }, { 3, (first) + 52 }, \
    { 2, (first) + 55 }, { 2, (first) + 57 }, { 2, (first) + 59 }, { 2, (first) + 61 }, \
    { 1, (first) + 63 }, { 1, (first) + 64 }, { 2, (first) + 65 }, { 1, (first) + 67 }, \
    { 1, (first) + 68 }

#define CAR_PARTS(car, vinyl17) \
    { \
        FRONT_CHOICES(car), REAR_CHOICES(car), SKIRT_CHOICES(car), HOOD_CHOICES(car), \
        RIM_CHOICES(car), ROOF_CHOICES(car), NEON_CHOICE(car), \
        VINYLS_1_TO_16(VINYLS_OF(car)), { 1, (vinyl17) }, VINYLS_18_TO_42(VINYLS_OF(car)), \
    }
#define VINYL_17_OF(car)    (VINYLS_OF(car) + 29)

const struct PartChoice sPartChoices[18][PART_CHOICES] =
{
    CAR_PARTS(0, VINYL_17_OF(0)),                         /* 0, Nissan Skyline */
    CAR_PARTS(1, VINYL_17_OF(1)),                         /* 1, Mazda RX-7 */
    CAR_PARTS(2, VINYL_17_OF(2)),                         /* 2, Mazda RX-8 */
    CAR_PARTS(3, VINYL_17_OF(3)),                         /* 3, Nissan Skyline */
    /* car 4's seventeenth vinyl takes the place of car 1's: a slip of the cartridge */
    CAR_PARTS(4, VINYL_17_OF(1)),                         /* 4, Nissan Skyline */
    CAR_PARTS(5, VINYL_17_OF(5)),                         /* 5, Nissan 350Z */
    CAR_PARTS(6, VINYL_17_OF(6)),                         /* 6, Nissan 240SX */
    CAR_PARTS(7, VINYL_17_OF(7)),                         /* 7, Nissan 350Z */
    CAR_PARTS(8, VINYL_17_OF(8)),                         /* 8, Toyota Supra */
    CAR_PARTS(9, VINYL_17_OF(9)),                         /* 9, Mazda RX-8 */
    CAR_PARTS(10, VINYL_17_OF(10)),                       /* 10, Subaru Impreza WRX STi */
    CAR_PARTS(11, VINYL_17_OF(11)),                       /* 11, Lexus IS300 */
    CAR_PARTS(12, VINYL_17_OF(12)),                       /* 12, Mitsubishi Eclipse GSX */
    CAR_PARTS(13, VINYL_17_OF(13)),                       /* 13, Toyota Supra */
    CAR_PARTS(14, VINYL_17_OF(14)),                       /* 14, Volkswagen Golf GTI */
    CAR_PARTS(15, VINYL_17_OF(15)),                       /* 15, Audi TT */
    CAR_PARTS(16, VINYL_17_OF(16)),                       /* 16, Mitsubishi Lancer EVO VIII */
    CAR_PARTS(17, VINYL_17_OF(17)),                       /* 17, Toyota Celica */
};

/* The choices shared out by step, read by nothing. The first six rows add up
 * to the choices of a kind, in the order of the table above: twelve, twelve,
 * six, six, nineteen and six. The vinyls' forty-two follow; the 16s are the
 * paints' or the tints', whose forty-eight choices go by sixteen. The game
 * reads sPartLevelSteps instead, which shares them otherwise. */
const u8 sUnusedChoiceSteps[8][7] =
{
    { 0, 0, 3, 3, 3, 3, 0 },            /* front bumpers */
    { 0, 3, 0, 3, 3, 3, 0 },            /* rear bumpers */
    { 2, 0, 2, 0, 2, 0, 0 },            /* side skirts */
    { 2, 2, 0, 2, 0, 0, 0 },            /* hood scoops */
    { 5, 5, 5, 0, 4, 0, 0 },            /* rims */
    { 2, 2, 2, 0, 0, 0, 0 },            /* roof scoops */
    { 10, 10, 10, 12, 0, 0, 16 },       /* vinyls, then a 16 */
    { 0, 16, 16, 0, 0, 0, 0 },          /* the 16s: paints or tints */
};
