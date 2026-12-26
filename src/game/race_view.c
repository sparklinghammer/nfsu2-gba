/* rom:0x101E24..0x102138 -- the sky band, the line interrupt, and a car's
 * place in the race.
 *
 * Sky_DrawBand draws the scene's sky picture across the top 64 lines of
 * the page, scrolled by the camera's heading and clipped to a window,
 * and clears the lines it does not cover. Three small functions switch the
 * display's line interrupt on and off (DISPSTAT bit 5). Race_KeepCarPlace
 * counts a car's place among the cars racing. Readings by the code; the
 * meaning of the globals it reads is not checked in a running game. */
#include "global.h"
#include "car_state.h"
#include "scene.h"
#include "pages.h"
#include "race.h"
#include "engine_calls.h"
#include "iwram_routines.h"
#include "palette.h"
#include "gba_registers.h"

extern const u8 Render_CopyRows[];          /* its bytes in the cartridge
                                               (src/game/render_rows.c) */

void Iwram_Call6(u32 routine, void *dest, const void *src, s32 width, s32 height, s32 srcWidth,
                  s32 destWidth);

#define DISPSTAT_VCOUNT_IRQ 0x20
#define SKY_LINES           64
#define SKY_ROUTINE         IWRAM_ROUTINE(Render_CopyRows)

/* rom:0x101E24 -- the sky band drawn above the horizon. */
void Sky_DrawBand(struct World *world)
{
    const struct PictureEntry *entry;
    const struct SceneDescription *scene;
    s32 width;
    s32 height;
    s32 lineWidth;
    s32 scroll;
    s32 y;
    s32 top;
    s32 bottom;
    s32 rows;
    s32 firstY;
    s32 cut;
    const u16 *source;
    u16 *page;
    s32 centre = 80;

    if (world->skyShown == 0)
        return;
    scene = gSceneDescription;
    entry = &world->directory[scene->skyPicture];
    width = entry->width;
    height = entry->height;
    lineWidth = gDrawPages.width;
    scroll = ((width * (gViewHeading.y & ANGLE_MASK)) * 4 >> 14) % width - gViewShake[0];
    /* matching: 80 held in a local, so it is added before height is taken */
    y = gHorizonLine + centre - height + scene->skyOffset + gViewShake[1];
    top = gRaceWindow.top;
    bottom = gRaceWindow.bottom;
    if (gViewMode)
        y += 12;

    if (y > top - height && y < bottom)
    {
        source = (const u16 *)(world->store + entry->offset);
        rows = height - 1;
        firstY = y;
        if (y < top)
        {
            cut = top - y;
            source += (width >> 1) * cut;
            rows -= cut;
            y = top;
        }
        else if (y > bottom - height)
        {
            cut = y - (bottom - height);
            rows -= cut;
        }
        if (rows > 0)
        {
            page = (u16 *)world->screen->pixels + ((y * lineWidth) >> 1);
            source += scroll >> 1;
            Iwram_Call6(SKY_ROUTINE, page, source, lineWidth, rows, width, lineWidth);
        }
        y = firstY;
        if (y > top)
        {
            rows = y - top;
            if (rows > 0)
            {
                page = (u16 *)world->screen->pixels + ((top * lineWidth) >> 1);
                gIwramFill(page, 0, rows * lineWidth);
            }
        }
        y += height;
        if (y < SKY_LINES)
        {
            rows = SKY_LINES - y;
            if (rows > 0)
            {
                page = (u16 *)world->screen->pixels + (((y - 1) * lineWidth) >> 1);
                gIwramFill(page, 0, rows * lineWidth);
            }
        }
    }
    else
    {
        gIwramFill(world->screen->pixels, 0, lineWidth * SKY_LINES);
    }
}

/* rom:0x101FCC -- the line interrupt switched on with its handler's
 * block. */
void LineInterrupt_Enable(void *unused)
{
    gGradientNext = gSkyGradient;
    REG_DISPSTAT |= DISPSTAT_VCOUNT_IRQ;
}

/* rom:0x101FEC -- the line interrupt switched off. */
void LineInterrupt_Disable(void)
{
    REG_DISPSTAT &= ~DISPSTAT_VCOUNT_IRQ;
}

/* rom:0x102000 -- LineInterrupt_Enable again. Its callers in race_open.c hand it
 * the world and the scene. */
void LineInterrupt_EnableAgain(struct World *unused, const struct SceneDescription *unusedScene)
{
    gGradientNext = gSkyGradient;
    REG_DISPSTAT |= DISPSTAT_VCOUNT_IRQ;
}

/* rom:0x102020 -- the place of car `index` among the cars racing, kept in
 * its block's place. */
void Race_KeepCarPlace(struct World *world, s32 index)
{
    s32 cars = gOpponentCount + 1;
    struct Entity *entity = world->entities;
    struct CarState *car = world->entities[index].car;
    s32 own;
    s32 ownLaps;
    s32 i;

    if (world->entities[index].status == 0)
        return;
    car->place = 1;
    if (Race_IsDrag())
    {
        if (!(gTrackGroup & 1))
            car->place = cars;
        own = world->entities[index].z;
        for (i = 0; i < cars; i++)
        {
            if (i != index && entity->car != NULL && entity->status != 0
                && own < world->entities[i].z)
            {
                if (gTrackGroup & 1)
                    car->place++;
                else
                    car->place--;
            }
            entity++;
        }
    }
    else
    {
        own = car->lapDistance;
        ownLaps = car->lapsForPlace;
        for (i = 0; i < cars; i++)
        {
            if (i != index && entity->car != NULL && entity->status != 0)
            {
                struct CarState *other = entity->car;

                if (ownLaps > other->lapsForPlace
                    || (ownLaps == other->lapsForPlace && own < other->lapDistance))
                    car->place++;
            }
            entity++;
        }
    }
}
