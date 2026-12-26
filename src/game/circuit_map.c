/* rom:0x11F168..0x11F244 -- the menus' circuit map: the map picture of
 * the track under the cursor, turning (specs/NFSU2_MODEL_FORMAT.md,
 * section 8dw, "The track table's +0x08 is the circuit's map"). Readings
 * by the code. */
#include "global.h"
#include "fixed_math.h"
#include "world.h"
#include "race_data.h"
#include "race.h"
#include "cars.h"
#include "game_state.h"
#include "pictures.h"

extern const struct Vec3 sMapPosition;       /* where the map is put */
#define MAP_TILT        0x800

/* rom:0x11F168 -- the map of the track under the cursor, from the track
 * menu of the mode (or the career's event list), drawn turned by the frame
 * counter; nothing for a track without a map. */
void Map_DrawCircuit(void)
{
    struct Vec3 place;
    struct Transform tilt;
    struct Transform turn;
    u16 mode = gContext->gameMode;
    u16 track;
    u16 map;

    if (gContext->careerRace == 0)
        track = sTrackMenus[mode].tracks[gContext->menuScroll + gContext->menuCursor].track;
    else
        track = sCareerEventLists[mode].tracks[gContext->menuScroll + gContext->menuCursor].track;
    map = sTracks[track].map;
    if (map != 0)
    {
        s32 angle;

        place = sMapPosition;
        angle = MAP_TILT;       /* matching: set apart, it is loaded before the tilt's address */
        Matrix_TurnX(&tilt, angle);
        Matrix_TurnY(&turn, (gFrameCount << 4) & ANGLE_MASK);
        Matrix_MultiplyInPlace(&turn, &tilt);
        Matrix_SetTranslation(&turn, &place);
        gShownScreen.screen->centreX = 0xBE;
        Picture_DrawTurned(&gShownScreen, &sPictureDirectory[map], &turn, 0x4C);
    }
}
