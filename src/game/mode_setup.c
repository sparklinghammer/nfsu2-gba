/* rom:0x0FC460..0x0FC568 -- a race's opponents and laps set by its mode.
 * Readings by the code. */
#include "global.h"
#include "race.h"
#include "cars.h"

#define OPPONENTS           3

/* rom:0x0FC460 -- the race set by its mode: three opponents and four cars (a drift
 * racing alone), the laps chosen for a circuit and a drift, one lap for a sprint and a
 * drag, three for a lap knock-out; then the cars' places and their effects reset
 * (Results_PlaceCars, Race_SetUpHook). Mode 7 only sets the cars; a link's circuit
 * takes the laps chosen and its other modes one lap, for the link game set up
 * elsewhere. */
void Race_SetUpByMode(void)
{
    switch (gRaceMode)
    {
    case MODE_SPRINT:
    case MODE_DRAG:
        gRaceOpponents = OPPONENTS;
        gOpponentCount = OPPONENTS;
        gRaceLaps = 1;
        Results_PlaceCars();
        Race_SetUpHook(0);
        break;
    case MODE_DRIFT:
        gRaceOpponents = OPPONENTS;
        gOpponentCount = 0;
        gRaceLaps = gLapsChosen;
        Results_PlaceCars();
        Race_SetUpHook(0);
        break;
    case MODE_LAP_KNOCKOUT:
        gRaceOpponents = OPPONENTS;
        gOpponentCount = OPPONENTS;
        gRaceLaps = 3;
        Results_PlaceCars();
        Race_SetUpHook(0);
        break;
    case MODE_CIRCUIT:
        gRaceOpponents = OPPONENTS;
        gOpponentCount = OPPONENTS;
        gRaceLaps = gLapsChosen;
        Results_PlaceCars();
        Race_SetUpHook(0);
        break;
    case 7:
        gRaceOpponents = OPPONENTS;
        gOpponentCount = OPPONENTS;
        break;
    case MODE_LINK_CIRCUIT:
        gRaceLaps = gLapsChosen;
        break;
    case MODE_LINK_SPRINT:
    case MODE_LINK_DRAG:
    case MODE_LINK_LAP_KNOCKOUT:
        gRaceLaps = 1;
        break;
    }
}
