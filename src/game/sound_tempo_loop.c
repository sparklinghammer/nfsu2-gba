/* rom:0x1381E8..0x138220 -- the sound driver: the row timing worked out
 * from the current tempo, again and again. Nothing in the cartridge calls
 * it (no BL and no literal address) and it never returns; the period
 * table follows it (specs/NFSU2_AUDIO.md section 34). The effects' row
 * before it, Effect_ApplyRow, is src/game/asm/effect_apply_row.s.
 * Readings by the code. */
#include "global.h"
#include "sound_driver.h"

s32 Div(s32 numerator, s32 denominator);

/* rom:0x1381E8 -- sound_tempo.c's Player_SetTempo without its test, in an
 * endless loop: the row divisor from the player's tempo, then the row's
 * length in samples from the speed and the mixing rate. */
void Player_SetTempoForever(void)
{
    for (;;)
    {
        gSoundPlayer->rowDivisor = Div((gSoundPlayer->tempo * 50) << 16, 125) >> 16;
        gSoundPlayer->rowLength = Div(gSoundPlayer->speed * gSoundEngine->mixRate,
                                           gSoundPlayer->rowDivisor);
    }
}
