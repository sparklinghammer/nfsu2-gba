/* rom:0x137C8C..0x137CE0 -- the sound driver: the current player's tempo
 * read and set, with the row timing (specs/NFSU2_AUDIO.md section 39).
 * The effects tick before it, Player_TickEffects, ends src/game/sound_gain.c. */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);

#define MIN_TEMPO           32

/* rom:0x137C8C -- the current player's tempo. */
s32 Player_GetTempo(void)
{
    return gSoundPlayer->tempo;
}

/* rom:0x137C98 -- a tempo set from the module (32 and above; a lower
 * value is ignored) and the row timing computed again (section 39). */
void Player_SetTempo(s32 tempo)
{
    gSoundPlayer->tempoFixed = 1;
    if (tempo >= MIN_TEMPO)
    {
        gSoundPlayer->tempo = tempo;
        gSoundPlayer->rowDivisor = Div((tempo * 50) << 16, 125) >> 16;
        gSoundPlayer->rowLength = Div(gSoundPlayer->speed * gSoundEngine->mixRate,
                                           gSoundPlayer->rowDivisor);
    }
}
