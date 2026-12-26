/* rom:0x107EB0..0x108300 -- a race's display set up from its sprite
 * group.
 *
 * The world's sprite group (race_scene.c) holds 16-byte items, one for each
 * element drawn over the race; Hud_ResetItems shows every item of the group,
 * hides the one the race mode does not use, and hands the group on. Three
 * functions then give a set of items to their drawers with the car being
 * followed (gViewTarget, 0x030059C4), one set for each kind of race. The
 * numbers are the items' places in the group; a drawer's name says what the
 * item shows (hud_items.c, hud_gauges.c, and hud_modes.c for Hud_SetLanguage),
 * but for three: Hud_SetBar is the nitrous left, and in a drift Hud_SetNumber
 * is the points not yet banked (gUnbankedPoints) and Hud_SetNumber6 the score
 * (gRaceScore). */
#include "global.h"
#include "world.h"
#include "hud.h"
#include "race.h"

/* rom:0x107EB0 -- every item of the group shown and cleared, then the one
 * the race mode has no use for hidden. */
void Hud_ResetItems(struct Animator *sprites)
{
    const struct Animation *header = &sprites->animations[sprites->current];
    struct AnimatorState *item = sprites->states;
    u32 i;

    for (i = 0; i < header->partCount; i++)
    {
        item->flags |= STATE_SHOWN;
        item->angle = 0;
        item->frame = 0;
        item->scaleX = 0;
        item->scaleY = 0;
        item++;
    }
    /* matching: the cases in this order, the cartridge's order of the bodies */
    switch (gRaceMode)
    {
    case MODE_DRAG:
    case MODE_LINK_DRAG:
        sprites->states[31].flags &= ~STATE_SHOWN;
        break;
    case MODE_DRIFT:
        sprites->states[29].flags &= ~STATE_SHOWN;
        break;
    case MODE_LAP_KNOCKOUT:
    case MODE_LINK_LAP_KNOCKOUT:
        sprites->states[24].flags &= ~STATE_SHOWN;
        break;
    case MODE_CIRCUIT:
    case MODE_LINK_CIRCUIT:
        sprites->states[24].flags &= ~STATE_SHOWN;
        break;
    case MODE_TIME_TRIAL:
        sprites->states[15].flags &= ~STATE_SHOWN;
        break;
    case MODE_FREE_RUN:
        sprites->states[20].flags &= ~STATE_SHOWN;
        break;
    }
    RaceMessages_StopAll(sprites);
}

/* rom:0x107F74 -- one race kind's items given to their drawers. */
void Hud_SetUpDrag(struct Animator *sprites)
{
    void *car = gShownScreen.entities[gViewTarget].car;
    struct AnimatorState *items = sprites->states;

    Hud_SetLanguage(0, &items[9], car);
    Hud_SetTimeSpent(0, &items[11], car);
    Hud_SetUnitsAndShowNext(0, &items[22], car);
    Hud_SetRecord(0, &items[15], car);
    Hud_SetTachometer(0, &items[28], car);
    Hud_SetSpeed(0, &items[24], car);
    Hud_SetGear(0, &items[27], car);
    Hud_SetPlace(0, &items[19], car);
    Hud_SetBar(0, &items[29], car);
    Hud_SetHeatOffset(0, &items[10], car);
}

/* rom:0x10801C -- a second race kind's items. */
void Hud_SetUpDrift(struct Animator *sprites)
{
    void *car = gShownScreen.entities[gViewTarget].car;
    struct AnimatorState *items = sprites->states;

    Hud_SetLanguage(0, &items[3], car);
    Hud_SetTimeLeft(0, &items[16], car);
    Hud_SetEngineGauge(0, &items[2], car);
    Hud_SetUnits(0, &items[0], car);
    Hud_SetSpeed(0, &items[21], car);
    Hud_SetGear(0, &items[24], car);
    Hud_SetLap(0, &items[14], car);
    Hud_SetBar(0, &items[1], car);
    Hud_SetNumber(0, &items[25], car);
    Hud_SetNumber6(0, &items[8], car);
    Hud_SetMultiplier(0, &items[20], car);
}

/* rom:0x1080CC -- a third race kind's items. */
void Hud_SetUpLapRace(struct Animator *sprites)
{
    void *car = gShownScreen.entities[gViewTarget].car;
    struct AnimatorState *items = sprites->states;

    Hud_SetLanguage(0, &items[3], car);
    Hud_SetLanguage(0, &items[5], car);
    Hud_SetTimeSpent(0, &items[9], car);
    Hud_SetRecord(0, &items[13], car);
    Hud_SetUnits(0, &items[0], car);
    Hud_SetEngineGauge(0, &items[2], car);
    Hud_SetSpeed(0, &items[19], car);
    Hud_SetGear(0, &items[22], car);
    Hud_SetPlace(0, &items[7], car);
    Hud_SetLap(0, &items[17], car);
    Hud_SetBar(0, &items[1], car);
}

/* rom:0x108178 -- the race mode's items set up, unless gHudShown (0x03005858)
 * is 0, then the group handed on. Modes 5 and 6 have their sets written here. */
void Hud_SetUpMode(struct Animator *sprites)
{
    if (gHudShown != 0)
    {
        /* matching: the cases in this order, the cartridge's order of the bodies */
        switch (gRaceMode)
        {
        case MODE_DRAG:
        case MODE_LINK_DRAG:
            Hud_SetUpDrag(sprites);
            break;
        case MODE_DRIFT:
            Hud_SetUpDrift(sprites);
            break;
        case MODE_CIRCUIT:
        case MODE_LAP_KNOCKOUT:
        case MODE_LINK_CIRCUIT:
        case MODE_LINK_LAP_KNOCKOUT:
            Hud_SetUpLapRace(sprites);
            break;
        case MODE_TIME_TRIAL:
        {
            void *car = gShownScreen.entities[gViewTarget].car;
            struct AnimatorState *items = sprites->states;

            Hud_SetLanguage(0, &items[3], car);
            Hud_SetTimeLeft(0, &items[5], car);
            Hud_SetUnits(0, &items[0], car);
            Hud_SetEngineGauge(0, &items[2], car);
            Hud_SetSpeed(0, &items[11], car);
            Hud_SetGear(0, &items[14], car);
            Hud_SetLap(0, &items[9], car);
            Hud_SetBar(0, &items[1], car);
            break;
        }
        case MODE_FREE_RUN:
        {
            void *car = gShownScreen.entities[gViewTarget].car;
            struct AnimatorState *items = sprites->states;

            Hud_SetLanguage(0, &items[3], car);
            Hud_SetTimeSpent(0, &items[5], car);
            Hud_SetRecord(0, &items[9], car);
            Hud_SetUnits(0, &items[0], car);
            Hud_SetEngineGauge(0, &items[2], car);
            Hud_SetSpeed(0, &items[15], car);
            Hud_SetGear(0, &items[18], car);
            Hud_SetLap(0, &items[13], car);
            Hud_SetBar(0, &items[1], car);
            break;
        }
        }
    }
    RaceMessages_Step(sprites);
}
