/* rom:0x12CD00..0x12CED4 -- small helpers: the seed of Random_Below's generator,
 * strings, a window.
 *
 * The string routines are the textbook ones. Text_Reverse holds a copy of strlen and
 * Text_FormatNumber a copy of Text_Reverse, while both are also emitted where they
 * stand: this file is compiled with -finline-functions and -fno-builtin (src/cflags.csv
 * says why). matching: text.h, which declares these routines, is not included here nor
 * in career_strings.c: a declaration before the body changes which copies the compiler
 * emits. */
#include "global.h"
#include "fixed_math.h"
#include "gba_registers.h"

/* rom:0x12CD00 -- seeds the generator: an odd first word, each next one
 * the one before times 69069. */
void Twister_Seed(u32 seed)
{
    s32 i;

    gTwisterIndex = 0;
    gTwisterWords[0] = seed | 1;
    for (i = 1; i < TWISTER_WORDS; i++)
        gTwisterWords[i] = gTwisterWords[i - 1] * TWISTER_SEED_STEP;
}

/* rom:0x12CD30 -- copies a string, its end included. The game's own copy:
 * newlib's strcpy is linked as well (src/libc/strcpy.c), so this one had
 * another name; Text_Copy is ours. */
void Text_Copy(char *to, const char *from)
{
    while ((*to++ = *from++) != 0)
        ;
}

/* rom:0x12CD44 -- the length of a string. */
s32 strlen(const char *text)
{
    s32 length = 0;

    while (text[length] != 0)
        length++;
    return length;
}

/* rom:0x12CD5C -- reverses a string in place. */
void Text_Reverse(char *text)
{
    s32 i, j;
    char kept;

    for (i = 0, j = strlen(text) - 1; i < j; i++, j--)
    {
        kept = text[i];
        text[i] = text[j];
        text[j] = kept;
    }
}

/* rom:0x12CD94 -- the number written in decimal at the start of a string. */
s32 atoi(const char *text)
{
    s32 number = 0;

    while ((u8)(*text - '0') <= 9)
        number = number * 10 + (*text++ - '0');
    return number;
}

/* rom:0x12CDB8 -- writes a number in decimal: the digits from the last
 * to the first, the sign, then the string is reversed. */
void Text_FormatNumber(s32 number, char *text)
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
    Text_Reverse(text);
}

/* rom:0x12CE38 -- compares two strings: 0 when equal, else the difference
 * of the first two characters that differ. */
s32 strcmp(const u8 *a, const u8 *b)
{
    while (*a == *b)
    {
        if (*a == 0)
            return 0;
        a++;
        b++;
    }
    return *a - *b;
}

/* rom:0x12CE58 -- appends a string to another. */
void strcat(char *text, const char *more)
{
    s32 i, j;

    i = j = 0;
    while (text[i] != 0)
        i++;
    while ((text[i++] = more[j++]) != 0)
        ;
}

/* rom:0x12CE8C -- places window 0 and turns it on: its two enable bits
 * in WININ and BLDCNT are set, the other bits kept. */
void Window0_Place(u16 left, u16 top, u16 width, u16 height)
{
    REG_WIN0H = (left << 8) | (left + width);
    REG_WIN0V = (top << 8) | (top + height);
    REG_WININ |= 0x10;
    REG_BLDCNT |= 0x20;
}
