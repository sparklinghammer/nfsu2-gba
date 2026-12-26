/* rom:0x146FD0..0x1470F4 -- the engine layer's text helpers: a race
 * time written as "MM:SS:CC" through the IWRAM division, a string's
 * length, and a string's width in a style (include/engine_text.h). */
#include "global.h"
#include "engine_text.h"
#include "text.h"
#include "engine_calls.h"
#include "race.h"

/* rom:0x146FD0 -- `time` in hundredths of a second, its sign dropped and
 * held to 59:59:99, written to `out` as "MM:SS:CC" and a terminator. */
void Time_FormatHundredths(u8 *out, s32 time)
{
    s32 hundredths;
    s32 seconds;
    s32 minutes;

    if (time < 0)
        time = -time;
    if (time > LONGEST_TIME)
        time = LONGEST_TIME;

    time = DIVIDE(time, 100);
    hundredths = gDivisionRemainder;
    minutes = DIVIDE(time, 60);
    seconds = gDivisionRemainder;

    *out++ = DIVIDE(minutes, 10) + '0';
    *out++ = gDivisionRemainder + '0';
    *out++ = ':';
    *out++ = DIVIDE(seconds, 10) + '0';
    *out++ = gDivisionRemainder + '0';
    *out++ = ':';
    *out++ = DIVIDE(hundredths, 10) + '0';
    *out = gDivisionRemainder + '0';
    out[1] = '\0';
}

/* rom:0x14707C -- a string's length. */
s32 Text_Length(const u8 *text)
{
    return TextLength(text);
}

/* rom:0x147090 -- a string's width in texels in `style`. */
s32 Text_Width(const struct TextStyle *style, const u8 *text)
{
    return TextWidth(style, text);
}
