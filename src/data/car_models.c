/* rom:0x7848A0..0x784DF8 -- how each of the eighteen cars looks and sounds
 * (struct CarModel, car_data.h). Several cars share a name: the cartridge has
 * eighteen shapes for thirteen. Places are from the car's middle, x across
 * and mirrored for the other side, y negative upwards, z forwards. */
#include "global.h"
#include "car_data.h"
#include "model_numbers.h"

/* A car's mesh is the same in a race and in the garage, with a front bumper
 * or without. */
#define MESHES(number) \
    .raceMesh = (number), .raceDressedMesh = (number), \
    .garageMesh = (number), .garageDressedMesh = (number)

/* What no car has of its own. */
#define ALL_CARS \
    .paintRow = 1, \
    .headLight = { -25, -26, 110 }, \
    .engineSound = 20, .otherEngineSound = 20, \
    .trafficSpeed = 1600

const struct CarModel sCarModels[18] =
{
    {                                   /* 0, Nissan Skyline */
        .unusedBit = 1 << 0, .atlas = 2, MESHES(MODEL_CAR_0), ALL_CARS,
        .unusedFront = { -48, -8, 80 }, .pieces = { -48, -8, -30 },
        .tailLight = { -30, -36, -65 }, .secondZ = -63, .secondY = -50,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 1, Mazda RX-7 */
        .unusedBit = 1 << 1, .atlas = 4, MESHES(MODEL_CAR_1), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -38, -60 }, .secondZ = -53, .secondY = -43,
        .exhaust = { -35, -25, -70 },
    },
    {                                   /* 2, Mazda RX-8 */
        .unusedBit = 1 << 2, .atlas = 6, MESHES(MODEL_CAR_2), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -34, -65 }, .secondZ = -57, .secondY = -43,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 3, Nissan Skyline */
        .unusedBit = 1 << 3, .atlas = 8, MESHES(MODEL_CAR_3), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -36, -40, -64 }, .secondZ = -58, .secondY = -46,
        .exhaust = { -35, -25, -70 },
    },
    {                                   /* 4, Nissan Skyline */
        .unusedBit = 1 << 4, .atlas = 10, MESHES(MODEL_CAR_4), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -36, -40, -64 }, .secondZ = -58, .secondY = -46,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 5, Nissan 350Z */
        .unusedBit = 1 << 5, .atlas = 12, MESHES(MODEL_CAR_5), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -30, -66 }, .secondZ = -52, .secondY = -40,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 6, Nissan 240SX */
        .unusedBit = 1 << 6, .atlas = 14, MESHES(MODEL_CAR_6), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -36, -60 }, .secondZ = -60, .secondY = -45,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 7, Nissan 350Z */
        .unusedBit = 1 << 7, .atlas = 16, MESHES(MODEL_CAR_7), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -34, -32, -65 }, .secondZ = -60, .secondY = -47,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 8, Toyota Supra */
        .unusedBit = 1 << 8, .atlas = 18, MESHES(MODEL_CAR_8), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -36, -70 }, .secondZ = -63, .secondY = -44,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 9, Mazda RX-8 */
        .unusedBit = 1 << 9, .atlas = 20, MESHES(MODEL_CAR_9), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -36, -65 }, .secondZ = -60, .secondY = -47,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 10, Subaru Impreza WRX STi */
        .unusedBit = 1 << 10, .atlas = 202, MESHES(MODEL_CAR_10), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -34, -36, -70 }, .secondZ = -63, .secondY = -43,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 11, Lexus IS300 */
        .unusedBit = 1 << 11, .atlas = 204, MESHES(MODEL_CAR_11), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -33, -33, -72 }, .secondZ = -63, .secondY = -47,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 12, Mitsubishi Eclipse GSX */
        .unusedBit = 1 << 12, .atlas = 206, MESHES(MODEL_CAR_12), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -36, -65 }, .secondZ = -63, .secondY = -44,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 13, Toyota Supra */
        .unusedBit = 1 << 13, .atlas = 208, MESHES(MODEL_CAR_13), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -30, -36, -70 }, .secondZ = -60, .secondY = -47,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 14, Volkswagen Golf GTI */
        .unusedBit = 1 << 14, .atlas = 940, MESHES(MODEL_CAR_14), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -34, -36, -65 }, .secondZ = -39, .secondY = -67,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 15, Audi TT */
        .unusedBit = 1 << 15, .atlas = 941, MESHES(MODEL_CAR_15), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -34, -35, -66 }, .secondZ = -60, .secondY = -44,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 16, Mitsubishi Lancer EVO VIII */
        .unusedBit = 1 << 16, .atlas = 942, MESHES(MODEL_CAR_16), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -32, -36, -70 }, .secondZ = -60, .secondY = -47,
        .exhaust = { 22, -25, -70 },
    },
    {                                   /* 17, Toyota Celica */
        .unusedBit = 1 << 17, .atlas = 943, MESHES(MODEL_CAR_17), ALL_CARS,
        .unusedFront = { -32, 0, 110 }, .pieces = { -32, 0, -60 },
        .tailLight = { -35, -36, -64 }, .secondZ = -60, .secondY = -45,
        .exhaust = { 22, -25, -70 },
    },
};
