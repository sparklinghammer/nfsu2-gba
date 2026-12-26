/* Text: drawn in the game's two fonts, looked up by its id, put together. */
#ifndef GUARD_TEXT_H
#define GUARD_TEXT_H

/* The two styles a text is drawn in (sLargeStyle, sSmallStyle): each is the
 * number of its font's picture in sPictureDirectory. */
#define STYLE_LARGE     2
#define STYLE_SMALL     0x30

/* How a text is placed at its x: from it, on both sides of it, or up to it. */
#define ALIGN_LEFT      0
#define ALIGN_CENTRE    1
#define ALIGN_RIGHT     (-1)

struct TextStyle;
struct World;

/* ---- the variables */

extern const char sSpaceText[];             /* " " */
extern const char sDoubleSpaceText[];       /* "  " */
extern const char sPercentText[];           /* "%" */

/* ---- career_strings.c */

/* Text_FormatNumber (util.c), written again for this file. */
void CareerText_FormatNumber(s32 number, char *text);

/* ---- engine_text.c */

/* `text` drawn at (x, y) of a page `lineWidth` texels wide. */
void Text_DrawAligned(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth, s32 x,
                      s32 y, s32 align, s32 colour);
/* `text` drawn from `page` and wrapped. */
s32 Text_WrapIntoPage(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                      s32 maxWidth, s32 maxLines, s32 colour);

/* ---- engine_text_calls.c */

/* `text` wrapped at spaces into lines `maxWidth` texels wide, at most `maxLines` of them. */
s32 Text_WrapIntoPageAt(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                        s32 x, s32 y, s32 maxWidth, s32 maxLines, s32 colour);
/* Text_WrapIntoPageAt into VRAM. */
s32 Text_WrapIntoVramAt(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                        s32 x, s32 y, s32 maxWidth, s32 maxLines, s32 colour);

/* ---- engine_text_format.c */

/* A string's width in texels in `style`. */
s32 Text_Width(const struct TextStyle *style, const u8 *text);

/* ---- engine_text_numbers.c */

/* A time in hundredths written as minutes and seconds. */
void Time_FormatMinutes(u8 *out, s32 time);
/* `value` written to `out` in decimal with a terminator. */
void Text_FormatDecimal(u8 *out, s32 value);

/* ---- engine_text_vram.c */

/* `text` drawn into VRAM at (x, y) of a page `lineWidth` texels wide. */
void Text_Draw(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth, s32 x, s32 y,
               s32 align, s32 colour);
/* `text` drawn into VRAM from `page`, wrapped at spaces into lines `maxWidth` texels wide. */
s32 Text_WrapIntoVram(const struct TextStyle *style, const u8 *text, u8 *page, s32 lineWidth,
                      s32 maxWidth, s32 maxLines, s32 colour);

/* ---- legal_text.c */

/* A text cut into rows, drawn from firstRow up to lastRow. */
s32 Text_DrawLegalLine(s32 x, s32 y, const u8 *text, u8 firstRow, u8 lastRow, s32 draw, s32 style,
                       s32 centred);

/* ---- nitrous_tuning.c */

/* A number drawn digit by digit from (x, y), ten pixels a digit. */
void FrontEnd_DrawNumber(struct World *world, s32 number, s32 x, s32 y, u8 centred);
/* A text drawn in lines of at most 31 characters, 12 pixels apart. */
s32 Text_DrawWrapped(s32 x, s32 y, const char *text, u8 first, u8 last, s32 unused);

/* ---- text_draw.c */

/* String `id` in `language`. */
const char *Text_ResolveString(s32 language, s32 id);
/* Text drawn on the shown page at (x, y) in one of the two styles. */
void Text_DrawStyled(s32 style, u32 text, s32 x, s32 y, s32 align, s32 colour);
/* Text drawn on both pages at (x, y) in one of the two styles. */
void Text_DrawLine(s32 style, u32 text, s32 x, s32 y, s32 align, s32 colour);
/* Text drawn on both pages, wrapped at `maxWidth`. */
void Text_DrawStyled2(s32 style, const char *text, s32 x, s32 y, s32 maxWidth, s32 maxLines,
                      s32 colour);

/* ---- underground_lists.c */

/* A text drawn in short lines, from `first` to `last`. */
s32 Text_DrawWrappedNarrow(s32 x, s32 y, const u8 *text, s8 first, s8 last, s32 draw);

/* ---- util.c */

/* Copies a string, its end included. */
void Text_Copy(char *to, const char *from);
/* The length of a string. */
s32 strlen(const char *text);
/* Writes a number in decimal. */
void Text_FormatNumber(s32 number, char *text);
/* Appends a string to another. */
void strcat(char *text, const char *more);

#endif /* GUARD_TEXT_H */
