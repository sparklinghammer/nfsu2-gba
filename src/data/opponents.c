/* rom:0x77C72C..0x77C828 -- the opponents' cars and the cars' first paints
 * (race_open.c, car_dress.c, car_repaint.c, profile_flags.c). */
#include "global.h"
#include "car_data.h"
#include "model_numbers.h"
#include "cars.h"
#include "save.h"

/* An opponent's paint, a row of sixteen colours of sCarPaints, by the
 * number drawn at random below 17. */
const u8 sOpponentPaintRows[17] =
{
    0, 1, 3, 4, 6, 9, 11, 13, 15, 32, 33, 35, 36, 38, 43, 45, 47,
};

/* The paint of each car in a new profile. */
const u8 sNewProfileCarBytes[18] =
{
    11, 1, 2, 3, 4, 5, 6, 13, 8, 9, 10, 11, 12, 13, 14, 15, 0, 4,
};

/* How each car looks when another drives it: its page, its mesh, the car it
 * drives as, a field nothing is known to read, and its engine's sound. */
const struct Opponent sOpponents[18] =
{
    { 0x2F0, MODEL_CAR_3, 3, 0, 20 },   /* 0 */
    { 0x2F1, MODEL_CAR_1, 1, 1, 20 },   /* 1 */
    { 0x2F2, MODEL_CAR_2, 2, 2, 20 },   /* 2 */
    { 0x2F3, MODEL_CAR_3, 3, 0, 20 },   /* 3 */
    { 0x2F4, MODEL_CAR_5, 5, 1, 20 },   /* 4 */
    { 0x2F5, MODEL_CAR_6, 6, 1, 20 },   /* 5 */
    { 0x2F6, MODEL_CAR_5, 7, 2, 20 },   /* 6 */
    { 0x2F7, MODEL_CAR_8, 5, 0, 20 },   /* 7 */
    { 0x2F8, MODEL_CAR_10, 10, 1, 20 },   /* 8 */
    { 0x2F9, MODEL_CAR_11, 11, 2, 20 },   /* 9 */
    { 0x2FA, MODEL_CAR_12, 12, 0, 20 },   /* 10 */
    { 0x2FB, MODEL_CAR_14, 14, 1, 20 },   /* 11 */
    { 0x2FC, MODEL_CAR_15, 15, 2, 20 },   /* 12 */
    { 0x2FD, MODEL_CAR_16, 16, 0, 20 },   /* 13 */
    { 0x2FE, MODEL_CAR_17, 17, 1, 20 },   /* 14 */
    { 0x2FF, MODEL_CAR_6, 3, 2, 20 },   /* 15 */
    { 0x300, MODEL_CAR_1, 1, 0, 20 },   /* 16 */
    { 0x301, MODEL_CAR_2, 2, 0, 20 },   /* 17 */
};
