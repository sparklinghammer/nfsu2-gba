/* rom:0x109AE4..0x109D80 -- the records of a link session.
 *
 * A link session (the game's multiplayer over the cable) keeps one 16-byte
 * record for this console at gLinkSelf (0x03006520) and one for each player
 * from gLinkPlayers (0x03006530) on, with a word of status and the number of
 * players at gLinkStatus (0x03006550) (specs/NFSU2_MODEL_FORMAT.md, "a link
 * session is open"; specs/NFSU2_AUDIO.md and NFSU2_SAVE_FORMAT.md for the
 * 16-byte array). The flags are link.h's LINK_ constants. */
#include "global.h"
#include "link.h"
#include "pages.h"
#include "link_exchange.h"
#include "sound.h"
#include "pictures.h"
#include "cars.h"
#include "engine_calls.h"
#include "game_state.h"
#include "race.h"

struct SerialRecord;

#define FILL_PATTERN    0x0F0F0F0F

/* Whether any player's flags have one of the bits of mask. */
static inline bool32 AnyPlayerHas(u16 mask)
{
    u32 i;

    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        if (gLinkPlayers[i].u.f.flags & mask)
            return TRUE;
    }
    return FALSE;
}

/* rom:0x109AE4 -- the buttons of each player whose record is a frame, copied out. */
void LinkRace_CopyInputs(void)
{
    u32 i;

    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        if (LINK_ROLE_OF(gLinkPlayers[i]) == LINK_ROLE_BITS(LINK_ROLE_FRAME))
            gPlayerInputs[i] = gLinkPlayers[i].head.frame.buttons;
    }
}

/* rom:0x109B24 -- one exchange: 0 once a player is LINK_LEAVING, 1 when the
 * link answers, -1 when it does not. */
s32 LinkRace_ExchangeOnce(void)
{
    gLastExchange = Link_SendRecord((struct SerialRecord *)&gLinkSelf);
    if (gFramePhase <= 1)
        Main_LimitFrameRate(2);
    if (Link_AnyPlayerHasFlags(LINK_LEAVING))
        return 0;
    if (Link_ClearError() != 0)
        return -1;
    return 1;
}

/* rom:0x109B6C -- at or below zero, the session is left: the fade starts
 * if it has not, and Sound_StopAll runs. */
void LinkRace_LeaveOnFailure(s32 value)
{
    if (value <= 0)
    {
        gExitCode = 1;
        if (gScreenFade >= 0)
            gScreenFade = FADE_OUT;
        gCountdownTime = 0;
        Sound_StopAll();
    }
}

/* rom:0x109BA0 -- this console asks for a pause (Start in a link race). */
void Link_RequestPause(void)
{
    gLinkSelf.u.f.flags |= LINK_PAUSING;
}

/* rom:0x109BC0 -- this console's pause request withdrawn (CONTINUE). */
void Link_CancelPause(void)
{
    gLinkSelf.u.f.flags &= ~LINK_PAUSING;
}

/* rom:0x109BE4 -- whether any player has left the race (LINK_RACE_OVER). None ever
 * says so: see Link_SendRaceOver. */
bool32 Link_IsAnyRaceOver(void)
{
    return AnyPlayerHas(LINK_RACE_OVER);
}

/* rom:0x109C20 -- this console's flags set to LINK_RACE_OVER alone: it has left the
 * race. The other console never reads it: the race then ends in main_loop.c, which leaves the
 * session at once, and Lobby_LeaveSession writes LINK_LEAVING over it before anything
 * is exchanged. The other ends its own race, as it runs both cars itself. */
void Link_SendRaceOver(void)
{
    gLinkSelf.u.f.flags = LINK_RACE_OVER;
}

/* rom:0x109C38 -- this console's ready flag withdrawn and the frame
 * exchanged. */
void Link_WithdrawReady(void)
{
    gLinkSelf.u.f.flags &= ~LINK_READY;
    LinkRace_ExchangeFrame();
}

/* rom:0x109C64 -- the status's bit 0. */
bool32 Lobby_IsHost(void)
{
    if (gLinkStatus.flags & SERIAL_HOST)
        return TRUE;
    return FALSE;
}

/* rom:0x109C7C -- both drawing pages filled with 0x0F0F0F0F: 160 lines of
 * the page's width. */
void Pages_FillGrey(void)
{
    gIwramFill(gDrawPages.first, FILL_PATTERN, gDrawPages.width * 160);
    gIwramFill(gDrawPages.second, FILL_PATTERN, gDrawPages.width * 160);
}

/* rom:0x109CC0 -- the screen closed. Nothing calls it. */
void LinkSession_UnusedClose(void)
{
    /* matching: called without the world */
    ((void (*)(void))Screen_Close)();
}

/* rom:0x109CCC -- whether any player has flag 0x01, which nothing sets. Nothing calls it. */
bool32 Link_AnyPlayerHasFlag01(void)
{
    return AnyPlayerHas(LINK_UNUSED_01);
}

/* rom:0x109D08 -- whether any player has flag 0x04, which nothing sets. Nothing calls it. */
bool32 Link_AnyPlayerHasFlag04(void)
{
    return AnyPlayerHas(LINK_UNUSED_04);
}

/* rom:0x109D44 -- whether any player has flag 0x100, which nothing sets. Nothing calls
 * it. */
bool32 Link_AnyPlayerHasFlag100(void)
{
    return AnyPlayerHas(LINK_UNUSED_100);
}
