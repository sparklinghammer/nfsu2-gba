/* rom:0x10793C..0x107EB0 -- a steering step, a row of small callbacks,
 * and the text resolver and styled drawer.
 *
 * Text_ResolveString picks a string by id in one of five tables by
 * language (specs/NFSU2_TEXT_AND_EVENTS.md; decode_front_end.RESOLVER);
 * a translated string of one letter or none gives the "missing" string.
 * Text_DrawStyled draws a string or a string id with one of two styles
 * (decode_front_end.TEXT_DRAWER). The callbacks between are bodies of one
 * line, most of them hidden in the listing's padding. Their callers were
 * read on 2026-11-27 by a scan of the whole image (every Thumb bl, ARM
 * branch and word equal to an address or to it plus one): five are
 * called, the others not at all, and each comment says which. */
#include "global.h"
#include "pages.h"
#include "engine_text.h"
#include "game_state.h"
#include "link.h"
#include "memory.h"
#include "pictures.h"
#include "text.h"
#include "scene.h"

/* An object steered by Steering_GetTurnStep. */
struct Steered
{
    u8 unknown_00[0x2C];
    s32 turn;                   /* +0x2C */
};

/* A record of twelve bytes with a halfword at +0x08 (Record12_UnusedGetHalfword). */
struct Record12
{
    u8 unknown_00[0x08];
    u16 halfword;
    u8 unknown_0A[0x0C - 0x0A];
};

extern const char *const sStringsEnglish[];     /* English */
extern const char *const sStringsFrench[];      /* French */
extern const char *const sStringsItalian[];     /* Italian */
extern const char *const sStringsGerman[];      /* German */
extern const char *const sStringsOther[];       /* any other language */
extern const char sMissingText[];               /* the string for a missing translation */

#define LEFT            0x20
#define RIGHT           0x10
#define TURN_LIMIT      0x80000
#define TURN_STEP       0xC800
#define LAST_STRING_ID  0xFFFF

/* rom:0x10793C -- the turning step for the buttons held: left or right
 * starts from straight and steps until the turn reaches its limit;
 * neither straightens. Nothing calls it. */
s32 Steering_GetTurnStep(void *unused0, void *unused1, struct Steered *steered, u32 buttons)
{
    s32 step = 0;

    if (buttons & LEFT)
    {
        if (steered->turn > 0)
            steered->turn = 0;
        if (steered->turn > -TURN_LIMIT)
            step = -TURN_STEP;
    }
    else if (buttons & RIGHT)
    {
        if (steered->turn < 0)
            steered->turn = 0;
        if (steered->turn < TURN_LIMIT)
            step = TURN_STEP;
    }
    else
    {
        steered->turn = 0;
    }
    return step;
}

/* rom:0x107994 -- answers 0. Nothing calls it. */
s32 Text_UnusedZero(void)
{
    return 0;
}

/* rom:0x107998 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty1(void)
{
}

/* rom:0x10799C -- does nothing; RaceScreen_Open calls it four times and
 * UndergroundTitle_Open once. */
void RaceScreen_SetPicture(struct World *world, s32 picture)
{
}

/* rom:0x1079A0 -- answers 1; UndergroundTitle_Run calls it. */
s32 UndergroundTitle_Hook(struct World *world, s32 unused)
{
    return 1;
}

/* rom:0x1079A4 -- the frame's link exchange (LinkRace_ExchangeFrame), called
 * by the runners of the program states (the language, the logos, the
 * credits, the results, the legal screen, the garage and others). */
s32 State_ExchangeLinkFrame(void)
{
    return LinkRace_ExchangeFrame();
}

/* rom:0x1079B0 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty2(void)
{
}

/* rom:0x1079B4 -- answers 1. Nothing calls it. */
s32 Text_UnusedOne1(void)
{
    return 1;
}

/* rom:0x1079B8 -- a record's halfword at +0x08. Nothing calls it. */
u16 Record12_UnusedGetHalfword(const struct Record12 *records, s32 index)
{
    return records[index].halfword;
}

/* rom:0x1079C4 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty3(void)
{
}

/* rom:0x1079C8 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty4(void)
{
}

/* rom:0x1079CC -- does nothing. Nothing calls it. */
void Text_UnusedEmpty5(void)
{
}

/* rom:0x1079D0 -- answers 1. Nothing calls it. */
s32 Text_UnusedOne2(void)
{
    return 1;
}

/* rom:0x1079D4 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty6(void)
{
}

/* rom:0x1079D8 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty7(void)
{
}

/* rom:0x1079DC -- does nothing. Nothing calls it. */
void Text_UnusedEmpty8(void)
{
}

/* rom:0x1079E0 -- answers 1. Nothing calls it. */
s32 Text_UnusedOne3(void)
{
    return 1;
}

/* rom:0x1079E4 -- does nothing. Nothing calls it. */
void Text_UnusedEmpty9(void)
{
}

/* rom:0x1079E8 -- string `id` in `language`: English (0), French (1),
 * Italian (2), German (3), or the table for any other. A translation of
 * one letter or none gives the "missing" string. */
const char *Text_ResolveString(s32 language, s32 id)
{
    const char *const *table;
    const char *const *slot;

    /* matching: the cases in this order, the cartridge's order of the bodies */
    switch (language)
    {
    case LANGUAGE_ENGLISH:
        return sStringsEnglish[id];
    case LANGUAGE_GERMAN:
        table = sStringsGerman;
        slot = &table[id];
        if (strlen(*slot) > 1)
            return *slot;
        return sMissingText;
    case LANGUAGE_FRENCH:
        table = sStringsFrench;
        slot = &table[id];
        if (strlen(*slot) > 1)
            return *slot;
        return sMissingText;
    case LANGUAGE_ITALIAN:
        table = sStringsItalian;
        slot = &table[id];
        /* matching: this case's test the other way round */
        if (strlen(*slot) <= 1)
            return sMissingText;
        return *slot;
    default:
        return sStringsOther[id];
    }
}

/* rom:0x107A70 -- text drawn on the shown page at (x, y) in style 2 or
 * 0x30, the style's font taken from the style table; text is a string
 * when above 0xFFFF, else a string id resolved in the current language.
 * Other styles draw nothing. */
void Text_DrawStyled(s32 style, u32 text, s32 x, s32 y, s32 align, s32 colour)
{
    struct TextStyle params;
    const struct TextStyle *source;
    const struct PictureEntry *entry = &sPictureDirectory[style];
    const u8 *font = entry->offset + sAssetStore;

    if (style == STYLE_LARGE)
        source = &sLargeStyle;
    else if (style == STYLE_SMALL)
        source = &sSmallStyle;
    else
        return;
    Memory_Copy(&params, source, sizeof(params), BY_WORDS);
    params.glyphs = font;
    if (text > LAST_STRING_ID)
        Text_Draw(&params, (const char *)text, SHOWN_PAGE, gDrawPages.width, x, y, align,
                  colour);
    else
        Text_Draw(&params, Text_ResolveString(gLanguage, text), SHOWN_PAGE,
                  gDrawPages.width, x, y, align, colour);
}

/* rom:0x107B34 -- the same text drawn on both pages. */
void Text_DrawLine(s32 style, u32 text, s32 x, s32 y, s32 align, s32 colour)
{
    struct TextStyle params;
    const struct TextStyle *source;
    const struct PictureEntry *entry = &sPictureDirectory[style];
    const u8 *font = entry->offset + sAssetStore;

    if (style == STYLE_LARGE)
        source = &sLargeStyle;
    else if (style == STYLE_SMALL)
        source = &sSmallStyle;
    else
        return;
    Memory_Copy(&params, source, sizeof(params), BY_WORDS);
    params.glyphs = font;
    if (text > LAST_STRING_ID)
    {
        Text_Draw(&params, (const char *)text, gDrawPages.first, gDrawPages.width, x, y, align,
                  colour);
        Text_Draw(&params, (const char *)text, gDrawPages.second, gDrawPages.width, x, y, align,
                  colour);
    }
    else
    {
        text = (u32)Text_ResolveString(gLanguage, text);
        Text_Draw(&params, (const char *)text, gDrawPages.first, gDrawPages.width, x, y, align,
                  colour);
        Text_Draw(&params, (const char *)text, gDrawPages.second, gDrawPages.width, x, y, align,
                  colour);
    }
}

/* rom:0x107C24 -- the same through the second drawer, with one argument
 * more. */
void Text_DrawStyled2(s32 style, const char *text, s32 x, s32 y, s32 maxWidth, s32 maxLines,
                  s32 colour)
{
    struct TextStyle params;
    const struct TextStyle *source;
    const struct PictureEntry *entry = &sPictureDirectory[style];
    const u8 *font = entry->offset + sAssetStore;

    if (style == STYLE_LARGE)
        source = &sLargeStyle;
    else if (style == STYLE_SMALL)
        source = &sSmallStyle;
    else
        return;
    Memory_Copy(&params, source, sizeof(params), BY_WORDS);
    params.glyphs = font;
    if ((u32)text > LAST_STRING_ID)
    {
        Text_WrapIntoVramAt(&params, text, gDrawPages.first, gDrawPages.width, x, y, maxWidth,
                     maxLines, colour);
        Text_WrapIntoVramAt(&params, text, gDrawPages.second, gDrawPages.width, x, y, maxWidth,
                     maxLines, colour);
    }
    else
    {
        text = Text_ResolveString(gLanguage, (s32)text);
        Text_WrapIntoVramAt(&params, text, gDrawPages.first, gDrawPages.width, x, y, maxWidth,
                     maxLines, colour);
        Text_WrapIntoVramAt(&params, text, gDrawPages.second, gDrawPages.width, x, y, maxWidth,
                     maxLines, colour);
    }
}

/* rom:0x107D24 -- Text_DrawStyled with the font from scenes 0 to 3's
 * directory. Nothing calls it. */
void Text_DrawSceneStyled(s32 style, const char *text, s32 x, s32 y, s32 align, s32 colour)
{
    struct TextStyle params;
    const struct TextStyle *source;
    const struct PictureEntry *entry = &sScenePictures[style];
    const u8 *font = entry->offset + sSceneAssetStore;

    if (style == STYLE_LARGE)
        source = &sLargeStyle;
    else if (style == STYLE_SMALL)
        source = &sSmallStyle;
    else
        return;
    Memory_Copy(&params, source, sizeof(params), BY_WORDS);
    params.glyphs = font;
    if ((u32)text > LAST_STRING_ID)
        Text_Draw(&params, text, SHOWN_PAGE, gDrawPages.width, x, y, align,
                  colour);
    else
        Text_Draw(&params, Text_ResolveString(gLanguage, (s32)text), SHOWN_PAGE,
                  gDrawPages.width, x, y, align, colour);
}

/* rom:0x107DE8 -- a second copy of Text_DrawSceneStyled, the same code. Nothing
 * calls it. */
void Text_DrawSceneStyledCopy(s32 style, const char *text, s32 x, s32 y, s32 align, s32 colour)
{
    struct TextStyle params;
    const struct TextStyle *source;
    const struct PictureEntry *entry = &sScenePictures[style];
    const u8 *font = entry->offset + sSceneAssetStore;

    if (style == STYLE_LARGE)
        source = &sLargeStyle;
    else if (style == STYLE_SMALL)
        source = &sSmallStyle;
    else
        return;
    Memory_Copy(&params, source, sizeof(params), BY_WORDS);
    params.glyphs = font;
    if ((u32)text > LAST_STRING_ID)
        Text_Draw(&params, text, SHOWN_PAGE, gDrawPages.width, x, y, align,
                  colour);
    else
        Text_Draw(&params, Text_ResolveString(gLanguage, (s32)text), SHOWN_PAGE,
                  gDrawPages.width, x, y, align, colour);
}

/* rom:0x107EAC -- answers 0: no screen asks to be drawn again. */
s32 Screen_NeedsRedraw(void)
{
    return 0;
}
