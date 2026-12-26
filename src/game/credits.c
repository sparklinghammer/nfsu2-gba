/* rom:0x109D80..0x10A050 -- the credits' state.
 *
 * The credits are pages of lines. Each language has a table of one byte a
 * page, the number of lines on it, ended by a zero, and a table of pointers
 * to the lines themselves, numbered across all pages. A line starts with a
 * style digit ('0' and '1': a name or a heading) or with 'x', a legal notice
 * long enough to be cut into rows (specs/NFSU2_MODEL_FORMAT.md, sections
 * 8eg, 8em and 8eq; scripts/export_unkeyed_text.py reads the same tables
 * from CREDIT_ARMS and CREDIT_DEFAULT). A page stays 180 frames; B leaves. */
#include "global.h"
#include "world.h"
#include "front_end.h"
#include "game_state.h"
#include "pictures.h"
#include "text.h"
#include "sound.h"
#include "text_ids.h"

extern s32 gCreditsTimer;                   /* 0x03000000: frames before the next page */
extern s32 gCreditsPage;                    /* 0x03000004: the next page to draw */
extern s32 gCreditsLine;                    /* 0x03000008: the next line to draw */

/* The page tables: one byte a page, the lines on it, a zero after the last. */
extern const u8 sCreditsPagesEnglish[];     /* English, also given to German */
extern const u8 sCreditsPagesFrench[];      /* French */
extern const u8 sCreditsPagesItalian[];     /* Italian */
/* The line tables: one pointer a line, numbered across the pages. */
extern const u8 *const sCreditsLinesEnglish[]; /* English */
extern const u8 *const sCreditsLinesFrench[]; /* French */
extern const u8 *const sCreditsLinesItalian[]; /* Italian */
extern const u8 *const sCreditsLinesLanguage3[]; /* the word before Italian's: an empty line, then
                                               Italian one place late; the arm for language 3,
                                               which Credits_Run never asks for (section 8eg) */

void VBlankIntrWait(void);

#define PAGE_FRAMES         180
#define LEGAL_MARK          'x'
#define LINE_HEIGHT         16
#define SCREEN_MIDDLE       120

/* rom:0x109FF8 -- one line of the credits in one of the four lists.
 * Nothing calls this copy (section 8eg); Credits_Run has it inlined. The
 * inline keyword does both: the body is inlined where it is used, and the
 * function itself is emitted after the file's other functions (util.c,
 * Text_Reverse). Language 3 has no return: the cartridge's inlined copy
 * leaves the line pointer as it was. */
inline const u8 *Credits_GetLine(s32 language, s32 line)
{
    /* matching: the cases in this order, the cartridge's order of the four bodies */
    switch (language)
    {
    case LANGUAGE_ENGLISH:
        return sCreditsLinesEnglish[line];
    case LANGUAGE_GERMAN:
        return sCreditsLinesLanguage3[line];
    case LANGUAGE_FRENCH:
        return sCreditsLinesFrench[line];
    case LANGUAGE_ITALIAN:
        return sCreditsLinesItalian[line];
    }
}

/* rom:0x109D80 -- one frame of the credits: a page drawn when the last one
 * has stayed long enough, the screen left when the pages run out or B is
 * pressed, and the screen before it reopened once the fade is over. */
s32 Credits_Run(struct World *world)
{
    s32 language;
    const u8 *pages;
    s32 timer;
    s32 y;
    s32 i;
    const u8 *text;
    u8 style;

    /* German (3) has no arm and gets the English credits (section 8eg).
       matching: case 0 written with default, and first: the cartridge tests
       below 1 and falls into the English arm */
    switch (gLanguage)
    {
    case LANGUAGE_ENGLISH:
    default:
        language = LANGUAGE_ENGLISH;
        pages = sCreditsPagesEnglish;
        break;
    case LANGUAGE_FRENCH:
        language = LANGUAGE_FRENCH;
        pages = sCreditsPagesFrench;
        break;
    case LANGUAGE_ITALIAN:
        language = LANGUAGE_ITALIAN;
        pages = sCreditsPagesItalian;
        break;
    }

    VBlankIntrWait();
    State_ExchangeLinkFrame();
    FrontEnd_DrawString(world, TEXT_CREDITS);
    FrontEnd_DrawHints(world, HINT_BACK);

    if (gExitCode != 0)
    {
        if (gScreenFade == 0)
        {
            Screen_Close(world);
            gSceneKind = gSceneKinds[--gSceneKindCount];
            gContext->requestedScreen = SCREEN_OPTIONS;
            State_Set(STATE_FRONT_END_BACK);
        }
        return TRUE;
    }

    timer = gCreditsTimer;
    if (timer == 0)
    {
        if (pages[gCreditsPage] == 0)
        {
            gExitCode = 1;
            gScreenFade = FADE_OUT;
        }
        else
        {
            gCreditsTimer = PAGE_FRAMES;
            Pages_CopyImageRect(world, gPictureBuffer, 0, 30, 232, 116);
            y = 71 - pages[gCreditsPage] * 8;     /* the page centred */
            for (i = 0; i < pages[gCreditsPage]; i++)
            {
                text = Credits_GetLine(language, gCreditsLine++);
                if (*text == LEGAL_MARK)
                {
                    if (i == 0)
                        y = 30;
                    text++;
                    style = *text++;
                    /* the byte after 'x' taken as the style without a check
                       (section 8em: the French NISSAN line loses its quote) */
                    y += Text_DrawLegalLine(16, y, text, 0, 8, TRUE, (u8)(style << 4), FALSE);
                }
                else
                {
                    s32 lineStyle = (*text++ - '0') << 4;

                    Text_DrawLine(STYLE_LARGE, (u32)text, SCREEN_MIDDLE, y, ALIGN_CENTRE,
                                  lineStyle);
                }
                y += LINE_HEIGHT;
            }
            gCreditsPage++;
        }
    }
    else
    {
        gCreditsTimer = timer - 1;
    }

    if ((gKeysPressed & BUTTON_B) && gScreenFade == 0)
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        gExitCode = 1;
        gScreenFade = FADE_OUT;
    }
    return TRUE;
}

/* rom:0x109F98 -- the credits' opener: the background, the heading, and the
 * three counters cleared. */
s32 Credits_Open(struct World *world)
{
    gExitCode = 0;
    gScreenFade = FADE_IN;
    Background_OpenInBank1(world, 1, 5);
    FrontEnd_DrawString(world, TEXT_CREDITS);
    FrontEnd_DrawHints(world, HINT_BACK);
    gCreditsTimer = 0;
    gCreditsPage = 0;
    gCreditsLine = 0;
    return TRUE;
}

/* rom:0x109FEC -- the credits screen closed. */
void Credits_Close(struct World *world)
{
    Screen_Close(world);
}
