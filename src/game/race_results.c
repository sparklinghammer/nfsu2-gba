/* rom:0x10A050..0x10A3FC -- a race's results kept, points given by
 * place, the records beaten, and the results filled from the cars.
 *
 * Two blocks of the same shape hold four cars' results: gRaceResults
 * (0x03005820), the race's own (link_play.c reads its words), and gResultsCopy
 * (0x03005910), the copy the results screens read. Results_CopyCars copies the
 * cars racing from one to the other; Results_ScorePlaces gives each car points
 * by place (as many as the cars racing for the first, one less for each place
 * after) and copies the points; Results_CheckRecords compares the race with the
 * records (gRecords, global.h) and plays music 8 when one is beaten;
 * Race_GatherResults fills the race's block from the cars when the race ends
 * (main_loop.c). results_screen.c follows it, with Results_SortColumn, which
 * sorts the copy by one of its columns. Nothing in the image leads to
 * Results_ScorePlaces, so the points stay at 0. Readings by the code; the
 * results, the sort and the records are compared with mGBA
 * (scripts/results_model.py). */
#include "global.h"
#include "car_state.h"
#include "world.h"
#include "race_data.h"
#include "career.h"
#include "hud.h"
#include "race.h"
#include "sound.h"

#define RECORD_MUSIC    8

/* rom:0x10A050 -- the cars racing's results copied for the screens. */
void Results_CopyCars(void *unused)
{
    s32 i;

    for (i = 0; i < gOpponentCount + 1; i++)
    {
        gResultsCopy.drivenCars[i] = gRaceResults.drivenCars[i];
        gResultsCopy.first[i] = gRaceResults.first[i];
        gResultsCopy.second[i] = gRaceResults.second[i];
        gResultsCopy.cars[i] = gRaceResults.cars[i];
        gResultsCopy.order[i] = gRaceResults.order[i];
    }
}

/* rom:0x10A0C0 -- points by place, then copied for the screens (no caller). */
void Results_ScorePlaces(void)
{
    s32 cars = gOpponentCount + 1;
    s32 i;

    Results_SortColumn(SORT_FIRST, FALSE);
    for (i = 0; i < gOpponentCount + 1; i++)
        gRaceResults.points[gResultsCopy.order[i]] += cars - i;
    Results_SortColumn(SORT_ORDER, FALSE);
    for (i = 0; i < gOpponentCount + 1; i++)
        gResultsCopy.points[i] = gRaceResults.points[i];
}

/* rom:0x10A138 -- the race against the records: the score against the
 * first records (Race_IsDrift's races), or a time against the second
 * ones; then, for a career event, against the event's record. Music 8
 * when one is beaten. */
void Results_CheckRecords(void)
{
    bool32 beaten = FALSE;
    s32 slot;
    s32 value;

    if (Race_IsDrift())
    {
        if (gContext->careerRace == 0)
        {
            u8 event = gContext->eventIndex;

            if (gRaceScore > gRecords[event])
            {
                beaten = TRUE;
                gRecords[event] = gRaceScore;
            }
        }
    }
    else
    {
        slot = sCircuitRecordSlots[(gCircuitRecord - 1) >> 1] + RECORDS_SECOND;
        Results_SortColumn(SORT_ORDER, FALSE);
        value = gResultsCopy.second[gContext->resultsCar];
        if ((!Race_IsLapKnockOut() || !Results_FindPlayerRow()) && value < gRecords[slot])
        {
            beaten = TRUE;
            gRecords[slot] = value;
        }
    }
    if (gContext->careerRace)
    {
        slot = (gEventNumber = sModeEvents[gCareerMode][MODE_FIRST_EVENT] + gEventIndex)
             + RECORDS_EVENTS;
        if (Race_IsDrift())
        {
            if (gRaceScore > gRecords[slot])
            {
                beaten = TRUE;
                gRecords[slot] = gRaceScore;
            }
        }
        else
        {
            Results_SortColumn(SORT_ORDER, FALSE);
            if (Race_IsLapKnockOut())
                value = Time_ToHundredths(gContext->knockOutFinish[gContext->resultsCar]);
            else
                value = gResultsCopy.first[gContext->resultsCar];
            if ((!Race_IsLapKnockOut() || Career_TestWin()) && value < gRecords[slot])
            {
                beaten = TRUE;
                gRecords[slot] = value;
            }
        }
    }
    if (beaten)
        Music_Request(RECORD_MUSIC);
}

/* rom:0x10A2D0 -- the race's results from the cars: for each car its
 * first time (what is left of its laps where Race_IsLapKnockOut answers,
 * else its frames as a time; a car still racing is first finished by
 * RaceTime_ForecastWhole), its second time and its index. Then, unless the
 * results came by the link, one is taken off the player's time while
 * another car has the same.
 *
 * Matching: every arm stores both of its times, the first one from each
 * answer of Race_IsLapKnockOut. Written once after the arms, the stores
 * share their index and no pointer walks the columns; the cartridge
 * walks them with one (the second time at +0, the first at +16) and
 * keeps two copies of the laps' read. */
void Race_GatherResults(struct World *world)
{
    struct Entity *entity = world->entities;
    s32 i;

    for (i = 0; i < gOpponentCount + 1; i++)
    {
        struct CarState *car = entity->car;

        if (entity->state == ENTITY_FINISHED || entity->state == ENTITY_OUT)
        {
            if (Race_IsLapKnockOut())
                gRaceResults.first[i] = (s8)car->lapsLeft;
            else
                gRaceResults.first[i] = Time_ToHundredths(car->result);
            gRaceResults.second[i] = Time_ToHundredths(car->bestLap);
        }
        else if (Race_IsLapKnockOut())
        {
            if (Race_IsLapKnockOut())
                gRaceResults.first[i] = (s8)car->lapsLeft;
            else
                gRaceResults.first[i] = Time_ToHundredths(car->result);
            gRaceResults.second[i] = Time_ToHundredths(car->bestLap);
        }
        else
        {
            RaceTime_ForecastWhole(world, entity, gRaceFrames);
            gRaceResults.first[i] = Time_ToHundredths(car->result);
            gRaceResults.second[i] = Time_ToHundredths(car->bestLap);
        }
        gRaceResults.cars[i] = i;
        entity++;
    }
    if (gContext->linkResults == 0)
    {
        bool32 again;

        do
        {
            again = FALSE;
            for (i = 0; i < gOpponentCount + 1; i++)
            {
                s32 player = gContext->resultsCar;

                if (i != player && gRaceResults.first[i] == gRaceResults.first[player])
                {
                    gRaceResults.first[player] = gRaceResults.first[i] - 1;
                    again = TRUE;
                    break;
                }
            }
        } while (again);
    }
}
