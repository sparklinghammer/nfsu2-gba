/* rom:0x0FDC60..0x0FDF24 -- the logos' runner.
 *
 * The logos' state shows one picture a stage, from two tables
 * (specs/NFSU2_MODEL_FORMAT.md, "The logos"): the picture at sLogoPictures
 * (rom:0x786C60) and its palette bank at sLogoBanks (rom:0x786C6C), -1 ending
 * the pictures. Stage 0 is picture 18 with bank 4, stage 1 picture 17 with
 * bank 3. Each stage fades in over 60 frames, lasts 300 frames (stage 0) or
 * 480, and fades out over its last 60; then the next stage's picture is
 * decoded and copied onto both drawing pages. Stage 0 adds one line by the
 * language (none for English), stage 1 three lines of text. After the last
 * stage the program goes to STATE_TITLE. Readings by the code. */
#include "global.h"
#include "world.h"
#include "pages.h"
#include "game_state.h"
#include "palette.h"
#include "pictures.h"
#include "text.h"
#include "engine_calls.h"
#include "text_ids.h"

extern const s32 sLogoPictures[];           /* one picture a stage, -1 after the last */
extern const s32 sLogoBanks[];              /* one palette bank a stage */

#define NO_PICTURE          (-1)
#define TEXT(id)            ((const char *)(id))    /* a string id passed where a text goes */

#define FIRST_STAGE_LAST    299         /* stage 0 lasts 300 frames */
#define STAGE_LAST          479         /* the others 480 */
#define FADE_IN_LAST        60
#define FIRST_FADE_OUT      239
#define FADE_OUT_AFTER      419

/* The language's line under the first logo: pictures of the menus'
 * directory, by the language (English has none). */
#define LINE_FRENCH         41
#define LINE_ITALIAN        43
#define LINE_GERMAN         42
#define LINE_FRENCH_MORE    224
#define LINE_X              7
#define LINE_Y              0x8E

/* The program sent to state: state.c's State_Set, inlined. */
static inline void SetState(s32 state)
{
    gState.next = NO_STATE;
    gState.current = state;
    gScreenFade = FADE_OUT;
    gMainPhase = MAIN_OPEN_STATE;
}

/* A picture put at (x, y) on both pages by the second blitter:
 * picture_draw.c's Pages_Blit2Picture, inlined. */
static inline void DrawOnBothPages(s32 picture, s32 x, s32 y)
{
    const struct PictureEntry *entry = &sPictureDirectory[picture];
    const u8 *source = entry->offset + sAssetStore;
    u8 *dest = gDrawPages.first;
    s32 lineWidth = gDrawPages.width;
    s32 start = lineWidth * y + x;

    dest += start;
    Picture_DrawKeyed(dest, lineWidth, source, entry->width, entry->height, 0);
    dest = gDrawPages.second;
    dest += start;
    Picture_DrawKeyed(dest, lineWidth, source, entry->width, entry->height, 0);
}

/* rom:0x0FDC60 -- the logos' runner: the stage's frames counted, the next
 * stage's picture set up when one ends, and the palette faded. */
s32 Logos_Run(struct World *world)
{
    struct ProgramState *state = &gState;
    s32 time;

    State_ExchangeLinkFrame();
    state->timer++;
    time = state->timer;        /* matching: the counter read back from memory */
    if (state->stage == 0 ? time > FIRST_STAGE_LAST : time > STAGE_LAST)
    {
        const struct PictureEntry *entry;
        const u8 *source;
        void *background;
        s32 picture;

        state->timer = 0;
        state->stage++;
        picture = sLogoPictures[state->stage];
        if (picture == NO_PICTURE)
        {
            SetState(STATE_TITLE);
            return 1;
        }
        entry = &sPictureDirectory[picture];
        source = entry->offset + sAssetStore;
        if (entry->flags & PICTURE_PACKED)
            Asset_Decode(source, gPictureBuffer);
        background = gPictureBuffer;
        gIwramCopy(gDrawPages.first, background, gDrawPages.width * gDrawPages.height);
        gIwramCopy(gDrawPages.second, background, gDrawPages.width * gDrawPages.height);
        if (state->stage == 0)
        {
            switch (gLanguage)
            {
            case LANGUAGE_GERMAN:
                DrawOnBothPages(LINE_GERMAN, LINE_X, LINE_Y);
                break;
            case LANGUAGE_ITALIAN:
                DrawOnBothPages(LINE_ITALIAN, LINE_X, LINE_Y);
                break;
            case LANGUAGE_FRENCH:
                DrawOnBothPages(LINE_FRENCH, LINE_X, LINE_Y);
                DrawOnBothPages(LINE_FRENCH_MORE, 0x36, 0x74);
                break;
            }
        }
        else if (state->stage == 1)
        {
            Text_DrawLine(STYLE_SMALL, (u32)TEXT(TEXT_PUBLIC_SERVICE_TITLE_1), 0x78, 6,
                          ALIGN_CENTRE, 0);
            Text_DrawLine(STYLE_SMALL, (u32)TEXT(TEXT_PUBLIC_SERVICE_TITLE_2), 0x78, 0x10,
                          ALIGN_CENTRE, 0);
            Text_DrawStyled2(STYLE_SMALL, TEXT(TEXT_PUBLIC_SERVICE_TEXT_1), 0, 0x1E, 0xF0, 0xF, 8);
        }
    }
    if (state->timer <= FADE_IN_LAST)
    {
        Palette_FadeUp(sPaletteBanks[sLogoBanks[state->stage]], 1);
    }
    else
    {
        time = state->timer;    /* matching: read again, as the cartridge does */
        if (state->stage == 0 ? time > FIRST_FADE_OUT : time > FADE_OUT_AFTER)
            Palette_Darken(1);
    }
    return 1;
}
