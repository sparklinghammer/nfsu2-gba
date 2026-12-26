/* util.c's string helpers as inline functions, for the screens of state
 * 17 that write a number into a buffer of their own (util.c and
 * career_strings.c keep them as functions; these screens hold them in
 * place, the cartridge's code repeating them at each use). */
#ifndef GUARD_NUMBER_TEXT_H
#define GUARD_NUMBER_TEXT_H

static inline s32 StringLength(const char *text)
{
    s32 length = 0;

    while (text[length] != 0)
        length++;
    return length;
}

static inline void ReverseString(char *text)
{
    s32 i, j;
    char kept;

    for (i = 0, j = StringLength(text) - 1; i < j; i++, j--)
    {
        kept = text[i];
        text[i] = text[j];
        text[j] = kept;
    }
}

/* A number in decimal, with a minus sign when below zero. */
static inline void FormatNumber(s32 number, char *text)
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
    ReverseString(text);
}

#endif /* GUARD_NUMBER_TEXT_H */
