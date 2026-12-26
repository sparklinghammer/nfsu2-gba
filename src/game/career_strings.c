/* rom:0x117F18..0x118014 -- two empty hooks and this module's own copies of
 * util.c's string helpers: strlen and atoi (hidden in padding the listing
 * took for data, CareerText_Length (0x08117F20) and CareerText_ToNumber
 * (0x08117F70)), Text_Reverse and Text_FormatNumber. Built with
 * -finline-functions (src/cflags.csv), as util.c is: each copy holds the one
 * before it in place. Readings by the code. */
#include "global.h"
#include "world.h"
#include "screens.h"

/* rom:0x117F18 -- RivalChallenge_Run's drawer (underground_events.c
 * passes it the screen and the window's rows): answers 0 and draws
 * nothing in this build. */
s32 RivalChallenge_Draw(struct World *world, s32 first, s32 last)
{
    return 0;
}

/* rom:0x117F1C -- the text of a rival's message, chosen for
 * RivalMessage_Run (underground_lists.c): string 0 in this build. */
s32 RivalMessage_ChooseText(void)
{
    return 0;
}

/* rom:0x117F20 (hidden in padding) -- util.c's strlen, again. Nothing
 * calls it: CareerText_Reverse holds its own copy in place. */
s32 CareerText_Length(const char *text)
{
    s32 length = 0;

    while (text[length] != 0)
        length++;
    return length;
}

/* rom:0x117F38 -- util.c's Text_Reverse, again. Nothing calls it: the
 * number's formatting below holds its own copy in place. */
void CareerText_Reverse(char *text)
{
    s32 i, j;
    char kept;

    for (i = 0, j = CareerText_Length(text) - 1; i < j; i++, j--)
    {
        kept = text[i];
        text[i] = text[j];
        text[j] = kept;
    }
}

/* rom:0x117F70 (hidden in padding) -- util.c's atoi, again. Nothing
 * calls it. */
s32 CareerText_ToNumber(const char *text)
{
    s32 number = 0;

    while ((u8)(*text - '0') <= 9)
        number = number * 10 + (*text++ - '0');
    return number;
}

/* rom:0x117F94 -- util.c's Text_FormatNumber, again; the results screens
 * and DrawsRow_Draw call this copy. */
void CareerText_FormatNumber(s32 number, char *text)
{
    s32 i;
    s32 sign = number;

    if (number < 0)
        number = -number;
    i = 0;
    do
    {
        text[i++] = number % 10 + '0';
    } while ((number /= 10) > 0);
    if (sign < 0)
        text[i++] = '-';
    text[i] = 0;
    CareerText_Reverse(text);
}
