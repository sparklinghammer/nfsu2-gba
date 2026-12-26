/* rom:0x12C974..0x12CA6C -- the profile's 38 small settings, as the save
 * keeps them.
 *
 * In play each setting is a byte of the context (profileNibbles). The save holds
 * them four bits each in five words of the profile header (+0x4BC),
 * eight a word, the first in the word's top four bits
 * (specs/NFSU2_SAVE_FORMAT.md, section 5k; decode_save.NIBBLE_PACK and
 * NIBBLE_UNPACK).
 *
 * Both functions keep their two intermediate values in the context
 * itself, at nibbleWork and nibbleShifted, and not in variables. */
#include "global.h"
#include "save.h"

#define NIBBLES_A_WORD 8
#define NIBBLE_BITS 4
#define NIBBLE_MASK 0xF

/* How far left the nibble in this slot of a word sits. */
#define NIBBLE_SHIFT(slot) ((NIBBLES_A_WORD - 1 - (slot)) * NIBBLE_BITS)

/* rom:0x12C974 -- the 38 bytes into the five words, for saving. */
void Profile_PackNibbles(void)
{
    s32 word = 0;
    s32 slot = 0;
    s32 i;

    for (i = 0; i < PACKED_NIBBLE_WORDS; i++)
        gContext->header.nibbles[i] = 0;
    for (i = 0; i < PROFILE_NIBBLE_COUNT; i++)
    {
        if (slot == NIBBLES_A_WORD)
        {
            slot = 0;
            word++;
        }
        gContext->nibbleWork = gContext->profileNibbles[i] & NIBBLE_MASK;
        gContext->nibbleShifted = gContext->nibbleWork << NIBBLE_SHIFT(slot);
        gContext->header.nibbles[word] |= gContext->nibbleShifted;
        slot++;
    }
}

/* rom:0x12C9F4 -- the five words back into the 38 bytes, after loading. */
void Profile_UnpackNibbles(void)
{
    s32 word = 0;
    s32 slot = 0;
    s32 i;

    for (i = 0; i < PROFILE_NIBBLE_COUNT; i++)
        gContext->profileNibbles[i] = 0;
    for (i = 0; i < PROFILE_NIBBLE_COUNT; i++)
    {
        if (slot == NIBBLES_A_WORD)
        {
            slot = 0;
            word++;
        }
        gContext->nibbleWork = gContext->header.nibbles[word];
        gContext->nibbleShifted = gContext->nibbleWork >> NIBBLE_SHIFT(slot);
        gContext->profileNibbles[i] = gContext->nibbleShifted & NIBBLE_MASK;
        slot++;
    }
}
