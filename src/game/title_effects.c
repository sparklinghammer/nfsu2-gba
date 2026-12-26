/* rom:0x10BE80..0x10CCAC -- a row of the title film drawn, three pictures
 * spawned around a point, the title screen opened, run and left, and the
 * title script.
 *
 * TitleScript_Run plays the byte script at sTitleScript (rom:0x78BE48)
 * (specs/NFSU2_MODEL_FORMAT.md, section 8er): the view's heading, distance
 * and tilt, the paint and window tint shown, and the film's frames drawn ten rows
 * a frame. Title_Run, the title's frame, runs it until it ends or a button is
 * pressed, then grows and fades the three pictures, fades out with the
 * music and sets STATE_LEGAL. The four public inline functions after Title_Run
 * in the cartridge are the script's helpers.
 *
 * Title_DrawPictures spawns pictures 35 to 37 of the menus' directory as three
 * effects of group gEffectGroup (0x03000060), scaled by size and placed apart by
 * 0x4000 and 0x1000 over size. Title_Open, its opener (specs/NFSU2_MODEL_FORMAT.md,
 * section 8dw), keeps the live settings in the context (keptCar to keptMusicVolume)
 * and resets them, puts car 2 in the garage with profile 2 kept aside and cleared,
 * sets up the scene of the track the table at sTitleTracks (0x0878BEBC) names,
 * dresses and stages the car with the film from its start (TitleFilm_DrawRow), loads
 * the three pictures' tiles and asks for music 3. TitleFilm_DrawRow, first in the
 * file, writes one of the film's rows into the staged atlas. Title_Leave undoes
 * Title_Open: the garage's profile back from its copy, the car, paint and neon kept
 * in the context restored for the player, the neons copied and World_FreeBlocks run.
 * Title_Run calls Title_DrawPictures. */
#include "global.h"
#include "car_state.h"
#include "effects.h"
#include "car_data.h"
#include "race_data.h"
#include "cars.h"
#include "engine_oam.h"
#include "game_state.h"
#include "memory.h"
#include "palette.h"
#include "race.h"
#include "sound.h"
#include "track.h"
#include "scene.h"
#include "pictures.h"
#include "save.h"
#include "gba_registers.h"
#include "title_script.h"

extern const s32 sTitleTracks[8];           /* the title's track, then seven never read */
extern u8 gTitleEnding;
extern s32 gTitleWaitStart;
extern s32 gTitleHeading;
extern s32 gTitleCameraDistance;            /* written by the script's commands 3, 4 and 7 and
                                               read by no other routine: the camera never uses
                                               it (scripts/title_script_model.py) */
extern s32 gTitleScriptIndex;
extern s32 gUnusedTitleFive;
extern s32 gUnusedTitleHundred;
extern s32 gUnusedTitleOne;
extern s32 gAtlasTexels;                    /* the atlas's texels */
extern s32 gUnusedTitleZero;
extern u16 gTitleGrowth;
extern s16 gGrowthWait;                     /* counts down from 1 between two growths of the
                                               pictures */
extern s32 gFilmFrame;                      /* the film's current frame (TitleFilm_DrawRow) */
extern u32 gFilmRowsDrawn;                  /* the film's rows drawn of the current frame */
extern const u8 sTitleScript[];             /* the title script (section 8er) */
extern u8 sTitleFilm[];                     /* the title film's rows; matching: not const, so that
                                               the film's offset is read again after each store */

void TitleFilm_DrawRow(struct World *world, s32 row);
void VBlankIntrWait(void);

#define FIRST_PICTURE   35
#define CENTRE_X        56
#define CENTRE_Y        48
#define TOP_Y           16
#define TITLE_CAR       2
#define TITLE_MUSIC     3

#define RECORD_HEAD     3       /* a film record's row number and 16-bit length */

/* rom:0x10BE80 -- one row of the title film's current frame written into
 * the player's staged atlas (specs/NFSU2_MODEL_FORMAT.md, section 8du).
 * The frame's records, from gFilmFrame, are a row number, a 16-bit
 * length and that many bytes; they are walked to the row's record, the
 * destination moving one atlas row a record. The record's runs follow:
 * a skip, then a count of texels copied, until the atlas's width is
 * passed.
 *
 * matching: the record's step adds its head to the offset first
 * (`next`), then the length, as the cartridge does; one sum lets fold
 * add the length and 3 first. The row, no longer needed after the walk,
 * is the column from there on: the cartridge keeps both in r4, and a
 * column of its own leaves the row r5. A run that passes the width
 * returns instead of breaking out: stmt.c rolls a loop's exit test to
 * the bottom with every jump to the loop's end found near its top, so a
 * break went with the column's test and jump.c's copy of that test then
 * peeled the first run; the return's jump is not to the loop's end. */
void TitleFilm_DrawRow(struct World *world, s32 row)
{
    const struct CarModel *model = &sCarModels[gCurrentCar];
    const struct PictureEntry *atlas = &world->assetDirectory[model->atlas];
    u8 *texels = gAtlasBlock[gPlayerIndex];
    s32 at = gFilmFrame;
    u8 count;

    while (sTitleFilm[at] != row)
    {
        s32 length = sTitleFilm[at + 1] | sTitleFilm[at + 2] << 8;
        s32 next = at + RECORD_HEAD;

        at = next + length;
        texels += atlas->width;
    }
    at += RECORD_HEAD;
    row = 0;
    while (row < atlas->width)
    {
        row += sTitleFilm[at++];
        if (row >= atlas->width)
            return;
        count = sTitleFilm[at++];
        while (count != 0)
        {
            count--;
            texels[row++] = sTitleFilm[at++];
        }
    }
}

/* A picture's tiles loaded at tile, from the asset store. */
static inline void LoadTiles(s32 tile, const struct PictureEntry *entry, const u8 *store)
{
    Oam_CopyTiles(tile, 0, entry->offset + store, entry->width * entry->height * 6 >> 6);
}

/* One of the three effects of the caller's group, from its picture.
 * matching: a macro, so that the coordinates are read after the spawn, as
 * the cartridge reads them back from the stack; an inline function holds
 * them in registers across the call. */
#define SPAWN_PICTURE(entry, frameNumber, size, atX, atY, value10) \
    do                                                             \
    {                                                              \
        struct Effect *effect = Effects_SpawnRefused(group);       \
                                                                   \
        if (effect != NULL)                                        \
        {                                                          \
            effect->flags = EFFECT_ONCE | EFFECT_BLENDED;                                \
            effect->angle = 0;                                \
            effect->frame = (frameNumber);                         \
            effect->scaleX = (size);                               \
            effect->scaleY = (size);                               \
            effect->kind = (value10);                        \
            effect->x = (atX);                                     \
            effect->y = (atY);                                     \
            effect->palette = (entry)->palette;              \
        }                                                          \
    } while (0)

/* The four public inline functions below are inlined where they are
 * used and, being public, also compiled at the end of the file: that is
 * why TitleFilm_SkipFrame (rom:0x10CB58) to 0x10CCAC follow Title_Run. */
#define HEADING_TURN    100     /* the script's heading: a turn in 100 steps */
#define DISTANCE_UNIT   500
#define DISTANCE_STEP   500
#define TILT_TOP        (-0xA000)
#define TILT_STEP       0x800
#define ROWS_A_FRAME    10      /* the film's rows drawn a frame, five each side of the middle */

/* rom:0x10CB58 -- the film moved past its current frame: one record a row
 * of the car's atlas, three bytes and the length at +1 (16 bits). Inline:
 * the script's command 8 has it twice. */
inline void TitleFilm_SkipFrame(struct World *world)
{
    const struct CarModel *model = &sCarModels[gCurrentCar];
    const struct PictureEntry *atlas = &world->assetDirectory[model->atlas];
    s32 rows;

    for (rows = atlas->height; rows != 0; rows--)
        gFilmFrame += 3 + (sTitleFilm[gFilmFrame + 1] | (sTitleFilm[gFilmFrame + 2] << 8));
}

/* rom:0x10CBB4 -- the tiles of the title's three pictures (menus' pictures
 * 35 to 37) loaded at tiles 0, 0x20 and 0x60, as Title_Open loads them. */
inline void Title_LoadPictureTiles(void)
{
    const u8 *store = sAssetStore;
    const struct PictureEntry *entry = &sPictureDirectory[FIRST_PICTURE];

    LoadTiles(0, entry, store);
    entry++;
    LoadTiles(0x20, entry, store);
    entry++;
    LoadTiles(0x60, entry, store);
}

/* rom:0x10CC1C -- the view's distance moved 500 towards 500 times step;
 * TRUE once it has gone past and is set there. The first argument is not
 * read. Inline (commands 4 and 7).
 * matching: both steps answer a byte (bool8); answering a word, agbcc
 * jumps straight from each answer to its use, where the cartridge sets the
 * answer in r0 and tests it. */
inline bool8 TitleCamera_MoveDistance(void *unused, s32 step)
{
    s32 target = step * DISTANCE_UNIT;

    if (gTitleCameraDistance < target)
    {
        gTitleCameraDistance += DISTANCE_STEP;
        if (gTitleCameraDistance > target)
        {
            gTitleCameraDistance = target;
            return TRUE;
        }
    }
    else
    {
        gTitleCameraDistance -= DISTANCE_STEP;
        if (gTitleCameraDistance < target)
        {
            gTitleCameraDistance = target;
            return TRUE;
        }
    }
    return FALSE;
}

/* rom:0x10CC60 -- the view's tilt moved 0x800 towards -0xA000 less step
 * twentieths of 0x4000; TRUE once it has gone past and is set there. The
 * first argument is not read. Inline (commands 6 and 7). */
inline bool8 TitleCamera_MoveTilt(void *unused, s32 step)
{
    s32 target = TILT_TOP - step * 5 * 0x4000 / 100;

    if (gViewTilt < target)
    {
        gViewTilt += TILT_STEP;
        if (gViewTilt > target)
        {
            gViewTilt = target;
            return TRUE;
        }
    }
    else
    {
        gViewTilt -= TILT_STEP;
        if (gViewTilt < target)
        {
            gViewTilt = target;
            return TRUE;
        }
    }
    return FALSE;
}

/* rom:0x10BF48 -- three pictures around (56, 48) at size. */
void Title_DrawPictures(s32 size)
{
    s32 x[3];
    s32 y[3];
    const struct PictureEntry *entry;
    struct EffectGroup *group;
    s32 apart;

    apart = 0x4000 / size;
    x[1] = CENTRE_X;
    x[0] = CENTRE_X - apart;
    x[2] = apart + CENTRE_X;
    apart = 0x1000 / size;
    y[0] = CENTRE_Y - apart;
    y[1] = TOP_Y;
    y[2] = y[0];
    entry = &sPictureDirectory[FIRST_PICTURE];
    group = &gEffectGroup;
    SPAWN_PICTURE(entry, 0, size, x[0], y[0], 7);
    entry++;
    SPAWN_PICTURE(entry, 0x20, size, x[1], y[1], 3);
    entry++;
    SPAWN_PICTURE(entry, 0x60, size, x[2], y[2], 7);
}

/* rom:0x10C018 -- the title screen's opener. */
bool32 Title_Open(struct World *world)
{
    const struct CarModel *model = &sCarModels[gCurrentCar];
    s32 track = sTitleTracks[0];
    s32 four = 4;   /* matching: a constant held from the top, set again where it is used */
    const struct PictureEntry *atlas;

    gContext->keptCar = gCurrentCar;
    gContext->keptPaint = gPlayerPaint;
    gContext->keptWindowTint = gWindowTint;
    gContext->keptMusicVolume = gMusicVolume;
    gTitleEnding = 0;
    gPlayerPaint = 0;
    gWindowTint = 0;
    gPlayerCars[0] = 0;
    gPlayerPaints[0] = 0;
    gPlayerTints[0] = 0;
    gCurrentCar = TITLE_CAR;
    gGarageCar = TITLE_CAR;
    gScene = sTracks[track].scene;
    gTrackGroup = sTracks[track].group;
    gExitCode = 0;
    gScreenFade = FADE_IN;
    gFramePhase = 0;
    gTitleWaitStart = 0;
    gTitleHeading = 0;
    gTitleCameraDistance = 0;
    gTitleScriptIndex = 0;
    gUnusedTitleFive = 5;
    gUnusedTitleHundred = 100;
    gUnusedTitleOne = 1;
    gPlayerIndex = 0;
    gPlayerCars[0] = TITLE_CAR;
    Memory_Copy(&gKeptProfile, &gCarProfiles[TITLE_CAR], sizeof(struct CarProfile), BY_BYTES);
    Memory_Fill(&gCarProfiles[gGarageCar], 0, sizeof(struct CarProfile), BY_BYTES);
    GarageScene_Open(world, &sTrackScenes[gScene]);
    Car_Redress(world, 1);
    Palette_LoadPlayerPaints();
    gCarProfiles[gGarageCar].partLevels[LOOK_SPOILER] = 1;
    Car_StageAtlas(world);
    gViewHeading.y = 0x2000;
    gCameraHeight = Ground_GetHeight(world, gCameraSector, gCameraX >> 8, gCameraZ >> 8);
    atlas = &world->assetDirectory[model->atlas];
    gAtlasTexels = atlas->width * atlas->height;
    gUnusedTitleZero = 0;
    gTitleGrowth = 1;
    gGrowthWait = four;
    Car_StageAtlas(world);
    gTitleScriptIndex = 0;
    gFilmFrame = 0;
    gFilmRowsDrawn = 0;
    Title_LoadPictureTiles();
    world->entities->car->body.velocity.z = 0x2000;
    Music_RefreshVolume();
    Music_Request(TITLE_MUSIC);
    return TRUE;
}

/* rom:0x10C2C4 -- the title left: the garage's profile and the player's
 * car, paint and neon as Title_Open found them. */
void Title_Leave(struct World *world)
{
    Memory_Copy(&gCarProfiles[gGarageCar], &gKeptProfile, sizeof(struct CarProfile), BY_BYTES);
    gGarageCar = gCurrentCar = gContext->keptCar;
    gPlayerPaint = gContext->keptPaint;
    gWindowTint = gContext->keptWindowTint;
    gPlayerCars[0] = gCurrentCar;
    gPlayerPaints[0] = gPlayerPaint;
    gPlayerTints[0] = gWindowTint;
    Car_CopyNeons(world, 1);
    World_FreeBlocks(world);
}

/* Row `step` above the middle of what is drawn, and row `step` below it.
 * matching: the step is a parameter; written as a constant in the
 * expression, agbcc folds it in after the drawn rows' half, where the
 * cartridge takes it from the middle first. */
static inline void DrawRowAbove(struct World *world, const struct PictureEntry *atlas, s32 step)
{
    TitleFilm_DrawRow(world, atlas->height / 2 - step - gFilmRowsDrawn / 2);
}

/* The film's next row below the middle of the atlas drawn. */
static inline void DrawRowBelow(struct World *world, const struct PictureEntry *atlas, s32 step)
{
    TitleFilm_DrawRow(world, atlas->height / 2 + step + gFilmRowsDrawn / 2);
}

/* Ten rows of the film's frame drawn, five each side of the middle going
 * outwards. */
static inline void DrawTenRows(struct World *world, const struct PictureEntry *atlas)
{
    DrawRowAbove(world, atlas, 0);
    DrawRowAbove(world, atlas, 1);
    DrawRowAbove(world, atlas, 2);
    DrawRowAbove(world, atlas, 3);
    DrawRowAbove(world, atlas, 4);
    DrawRowBelow(world, atlas, 0);
    DrawRowBelow(world, atlas, 1);
    DrawRowBelow(world, atlas, 2);
    DrawRowBelow(world, atlas, 3);
    DrawRowBelow(world, atlas, 4);
    gFilmRowsDrawn += ROWS_A_FRAME;
}

/* rom:0x10C358 -- a frame of the title script (sTitleScript, rom:0x78BE48,
 * its counter at gTitleScriptIndex (0x03006204)): commands run until one has
 * to wait for a later frame, then the view's heading is set from the script's
 * and the car's, and the camera's height read from the ground under it. The
 * camera itself is placed earlier in the next frame, by Camera_PlaceView in the
 * garage's view 4: on a circle round the car whose radius is gViewTilt, at this
 * heading. scripts/title_script_model.py works both out to the unit. */
void TitleScript_Run(struct World *world)
{
    const struct CarModel *model = &sCarModels[gCurrentCar];
    const struct PictureEntry *atlas = &world->assetDirectory[model->atlas];
    bool32 ended = FALSE;

    while (!ended)
    {
        switch (sTitleScript[gTitleScriptIndex])
        {
        case SCRIPT_WAIT:
            if (gTitleWaitStart + sTitleScript[gTitleScriptIndex + 1] < gFramePhase)
            {
                gTitleWaitStart = gFramePhase;
                gTitleScriptIndex += 2;
                continue;
            }
            break;
        case SCRIPT_TURN:
            if (sTitleScript[gTitleScriptIndex + 2] == 0)
            {
                /* down: past the target, the turn is over */
                if (gTitleHeading >= sTitleScript[gTitleScriptIndex + 1])
                {
                    if (gTitleHeading - 2 > sTitleScript[gTitleScriptIndex + 1])
                        gTitleHeading -= 2;
                    else
                    {
                        gTitleHeading = sTitleScript[gTitleScriptIndex + 1];
                        gTitleScriptIndex += 3;
                    }
                }
                else
                    gTitleHeading -= 2;
            }
            else
            {
                /* up */
                if (gTitleHeading <= sTitleScript[gTitleScriptIndex + 1])
                {
                    if (gTitleHeading + 2 < sTitleScript[gTitleScriptIndex + 1])
                        gTitleHeading += 2;
                    else
                    {
                        gTitleHeading = sTitleScript[gTitleScriptIndex + 1];
                        gTitleScriptIndex += 3;
                    }
                }
                else
                    gTitleHeading += 2;
            }
            while (gTitleHeading >= HEADING_TURN)
                gTitleHeading -= HEADING_TURN;
            while (gTitleHeading < 0)
                gTitleHeading += HEADING_TURN;
            gTitleWaitStart = gFramePhase;
            break;
        case SCRIPT_SET_HEADING:
            gTitleHeading = sTitleScript[gTitleScriptIndex + 1];
            gTitleScriptIndex += 2;
            continue;
        case SCRIPT_SET_DISTANCE:
            gTitleCameraDistance = sTitleScript[gTitleScriptIndex + 1] * DISTANCE_UNIT;
            gTitleWaitStart = gFramePhase;
            gTitleScriptIndex += 2;
            continue;
        case SCRIPT_MOVE_DISTANCE:
            if (TitleCamera_MoveDistance(world, sTitleScript[gTitleScriptIndex + 1]))
                gTitleScriptIndex += 2;
            gTitleWaitStart = gFramePhase;
            break;
        case SCRIPT_SET_TILT:
            gViewTilt = TILT_TOP - sTitleScript[gTitleScriptIndex + 1] * 5 * 0x4000 / 100;
            gTitleScriptIndex += 2;
            gTitleWaitStart = gFramePhase;
            continue;
        case SCRIPT_MOVE_TILT:
            if (TitleCamera_MoveTilt(world, sTitleScript[gTitleScriptIndex + 1]))
                gTitleScriptIndex += 2;
            gTitleWaitStart = gFramePhase;
            break;
        case SCRIPT_MOVE_BOTH:
            {
                bool8 arrived = TitleCamera_MoveDistance(world,
                                                         sTitleScript[gTitleScriptIndex + 1]);

                arrived &= TitleCamera_MoveTilt(world, sTitleScript[gTitleScriptIndex + 2]);
                if (arrived)
                    gTitleScriptIndex += 3;
            }
            gTitleWaitStart = gFramePhase;
            break;
        case SCRIPT_FILM:
            if (gFilmRowsDrawn == atlas->height)
            {
                TitleFilm_SkipFrame(world);
                gFilmRowsDrawn = 0;
                gTitleScriptIndex += 3;
                continue;
            }
            if (sTitleScript[gTitleScriptIndex + 1] <= 1)
            {
                /* bumpers: the whole frame at once */
                do
                    DrawTenRows(world, atlas);
                while (gFilmRowsDrawn != atlas->height);
                TitleFilm_SkipFrame(world);
                gFilmRowsDrawn = 0;
                gTitleScriptIndex += 3;
                continue;
            }
            DrawTenRows(world, atlas);
            break;
        case SCRIPT_SET_PAINT:
            gPlayerPaint = sTitleScript[gTitleScriptIndex + 1];
            Car_Redress(world, 0);
            gTitleScriptIndex += 2;
            continue;
        case SCRIPT_SET_TINT:
            gWindowTint = sTitleScript[gTitleScriptIndex + 1];
            Car_Redress(world, 0);
            gTitleScriptIndex += 2;
            continue;
        case SCRIPT_END:
        case SCRIPT_END_TOO:
        default:
            gTitleEnding = 1;
            ended = TRUE;
            continue;
        }
        break;
    }
    gViewHeading.y = gTitleHeading * 0x4000 / HEADING_TURN;
    gViewHeading.y = (gViewHeading.y + (world->entities->heading >> 8)) & 0x3FFF;
    gCameraHeight = Ground_GetHeight(world, gCameraSector, gCameraX >> 8, gCameraZ >> 8);
}

/* rom:0x10C9BC -- the title's frame, reached through the front end's table at
 * 0x08786CE4 (specs/NFSU2_AUDIO.md, "Why no scan found the handler either"). Once the
 * script has ended or the car has stopped racing, its nitrous flame is lit and the
 * three pictures grow (4 every second frame); past 48 they fade, past 63 the title is
 * left with a fade out. A button leaves it too. While the fade out runs the music's
 * volume follows it; when it is over, the title is undone, the music volume restored,
 * the title's music asked for and STATE_LEGAL set. */
s32 Title_Run(struct World *world)
{
    u8 unused[32];  /* matching: the cartridge reserves 32 bytes of stack here and never uses
                       them */

    VBlankIntrWait();
    gRacePhase = RACE_RUNNING;
    TitleScene_RunFrame(&gShownScreen);
    if (world->entities[gPlayerIndex].state != 1)
        gTitleEnding = 1;
    if (gTitleEnding != 0)
    {
        world->entities[gPlayerIndex].car->nitrous = 1;
        Title_DrawPictures(0x2000 / gTitleGrowth);
        if (gGrowthWait == 0)
        {
            gGrowthWait = 1;
            gTitleGrowth += 4;
        }
        else
            gGrowthWait--;
        if (gTitleGrowth > 63)
        {
            if (gExitCode == 0)
            {
                gScreenFade = FADE_OUT;
                gExitCode = 1;
            }
        }
        else if (gTitleGrowth > 48)
            REG_BLDALPHA = ((gTitleGrowth - 48) << 8) | (64 - gTitleGrowth);
    }
    if (gExitCode != 0)
    {
        gCameraHeight = Ground_GetHeight(world, gCameraSector, gCameraX >> 8, gCameraZ >> 8);
        gMusicVolume = gContext->keptMusicVolume * ABS(gScreenFade) >> 4;
        Music_RefreshVolume();
        if (gScreenFade == 0)
        {
            Title_Leave(world);
            gMusicVolume = gContext->keptMusicVolume;
            Music_RefreshVolume();
            Music_Request(MUSIC_TITLE);
            State_Set(STATE_LEGAL);
        }
    }
    else
    {
        TitleScript_Run(world);
        if (gKeysPressed != 0)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
    }
    return 1;
}
