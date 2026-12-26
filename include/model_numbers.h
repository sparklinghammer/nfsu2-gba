/* The game's models by number (src/data/models.c): an entity's mesh, 0 for none.
 *
 * The names are what the models look like: the cartridge has none. The cars are numbered
 * as sCarModels' are (car_models.c says which car each one is). */
#ifndef GUARD_MODEL_NUMBERS_H
#define GUARD_MODEL_NUMBERS_H

enum
{
    MODEL_NONE,

    /* the cars: the near model, then the one for a distance, which no screen has shown */
    MODEL_CAR_0,
    MODEL_CAR_0_FAR,
    MODEL_CAR_1,
    MODEL_CAR_1_FAR,
    MODEL_CAR_2,
    MODEL_CAR_2_FAR,
    MODEL_CAR_3,
    MODEL_CAR_3_FAR,
    MODEL_CAR_4,
    MODEL_CAR_4_FAR,
    MODEL_CAR_5,
    MODEL_CAR_5_FAR,
    MODEL_CAR_6,
    MODEL_CAR_6_FAR,
    MODEL_CAR_7,
    MODEL_CAR_7_FAR,
    MODEL_CAR_8,
    MODEL_CAR_8_FAR,
    MODEL_CAR_9,
    MODEL_CAR_9_FAR,
    MODEL_CAR_10,
    MODEL_CAR_10_FAR,
    MODEL_CAR_11,
    MODEL_CAR_11_FAR,
    MODEL_CAR_12,
    MODEL_CAR_12_FAR,
    MODEL_CAR_13,
    MODEL_CAR_13_FAR,

    /* a large vehicle with a nose as a wedge; nothing names it */
    MODEL_WEDGE_VEHICLE,

    /* the traffic; the sport utility is never drawn at random */
    MODEL_AMBULANCE,
    MODEL_BUS,
    MODEL_SALOON,
    MODEL_FIRE_ENGINE,
    MODEL_HATCHBACK,
    MODEL_DELIVERY_VAN,
    MODEL_PICKUP,
    MODEL_SPORT_UTILITY,

    /* the side of the road; no list of things placed has any */
    MODEL_STREET_LAMP_TWO_ARMS,
    MODEL_LAMP_POST,
    MODEL_STREET_LAMP_ONE_ARM,
    MODEL_TELEPHONE_KIOSK,
    MODEL_SKIP,
    MODEL_WORKS_VEHICLE,

    /* the spoilers, in the order of the garage's list */
    MODEL_SPOILER_1,
    MODEL_SPOILER_2,
    MODEL_SPOILER_3,
    MODEL_SPOILER_4,
    MODEL_SPOILER_5,
    MODEL_SPOILER_6,
    MODEL_SPOILER_7,
    MODEL_SPOILER_8,
    MODEL_SPOILER_9,
    MODEL_SPOILER_10,
    MODEL_SPOILER_11,
    MODEL_SPOILER_12,
    MODEL_SPOILER_13,
    MODEL_SPOILER_14,
    MODEL_SPOILER_15,
    MODEL_SPOILER_16,
    MODEL_SPOILER_17,
    MODEL_SPOILER_18,
    MODEL_SPOILER_19,

    /* the landmarks; the skyscraper and the fountain are placed nowhere */
    MODEL_CLOCK_TOWER,
    MODEL_SKYSCRAPER,
    MODEL_STATUE,
    MODEL_LION,
    MODEL_FOUNTAIN,
    MODEL_OBSERVATION_TOWER,

    /* the cars, the rest */
    MODEL_CAR_14,
    MODEL_CAR_14_FAR,
    MODEL_CAR_15,
    MODEL_CAR_15_FAR,
    MODEL_CAR_16,
    MODEL_CAR_16_FAR,
    MODEL_CAR_17,
    MODEL_CAR_17_FAR,

    /* a flat square: the menus turn a track's map on it (Map_DrawCircuit) */
    MODEL_FLAT_SQUARE,

    /* the garage's, for a car that is locked */
    MODEL_QUESTION_MARK,
    MODEL_COUNT
};

#endif /* GUARD_MODEL_NUMBERS_H */
