/* rom:0x109508..0x109AE4 -- the link lobby: this console's record set up
 * with the profile's name, the session tested, the players counted.
 *
 * The link records (include/link.h) hold the profile's eight-letter name
 * in their first eight bytes in the lobby (model spec: "a link session is
 * open"); the same bytes carry the race's settings
 * and each frame's input afterwards (link_play.c).
 * Readings by the code. */
#include "global.h"
#include "link.h"
#include "world.h"
#include "front_end.h"
#include "link_exchange.h"
#include "memory.h"
#include "sound.h"
#include "pictures.h"
#include "game_state.h"
#include "race.h"
#include "save.h"
#include "menu_common.h"

void Link_LeadExchange(s32 playerCount);
struct SerialRecord;

#define NAME_LETTERS    8

/* The role and LINK_STARTED in a record's last halfword. */
#define HOST_STARTED_MASK   (LINK_ROLE_RESULT << 14 | LINK_STARTED)
#define HOST_STARTED        (LINK_ROLE_SETUP << 14 | LINK_STARTED)

/* Whether any player's flags have one of the bits of mask (link_session.c
 * has the same). */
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

/* rom:0x109508 -- this console's record cleared, role 1, with the
 * profile's name. */
void Lobby_ResetRecord(void)
{
    s32 i;

    Memory_Fill(&gLinkSelf, 0, sizeof(gLinkSelf), BY_BYTES);
    gLinkSelf.u.f.role = LINK_ROLE_SETUP;
    for (i = 0; i < NAME_LETTERS; i++)
        gLinkSelf.head.name[i] = gProfileName[i];
}

/* rom:0x109544 -- the lobby opened: the context's linkFailed cleared, the
 * record set up as above, and the cable put in multiplayer mode. */
void Lobby_SetUp(void)
{
    s32 i;

    gContext->linkFailed = 0;
    Memory_Fill(&gLinkSelf, 0, sizeof(gLinkSelf), BY_BYTES);
    gLinkSelf.u.f.role = LINK_ROLE_SETUP;
    for (i = 0; i < NAME_LETTERS; i++)
        gLinkSelf.head.name[i] = gProfileName[i];
    Serial_OpenMulti();
    gLinkMode = LINK_LOBBY;
}

/* rom:0x1095A0 -- whether the last exchange went through with a session
 * open. */
bool32 Lobby_IsConnected(void)
{
    if (gLastExchange == 0 && (gLinkStatus.flags & SERIAL_OPEN))
        return TRUE;
    return FALSE;
}

/* rom:0x1095C4 -- the same, and this console is the host. */
bool32 Lobby_IsHostConnected(void)
{
    if (gLastExchange == 0 && (gLinkStatus.flags & SERIAL_OPEN)
        && (gLinkStatus.flags & SERIAL_HOST))
        return TRUE;
    return FALSE;
}

/* rom:0x1095F0 -- when the first player's record says role 1 with
 * LINK_STARTED (the host has pressed A), the player count it announced handed to
 * Link_LeadExchange. */
bool32 Lobby_FollowHost(void)
{
    if ((gLinkPlayers[0].u.all & HOST_STARTED_MASK) == HOST_STARTED)
    {
        Link_LeadExchange(gLinkPlayers[0].head.setup.playerCount);
        return TRUE;
    }
    return FALSE;
}

/* rom:0x109620 -- whether any player sends LINK_LEAVING, as a console
 * does while it leaves (Lobby_LeaveSession). Nothing calls it. */
bool32 Link_IsAnyPlayerLeaving(void)
{
    return Link_AnyPlayerHasFlags(LINK_LEAVING);
}

/* rom:0x10962C -- this console's flags set to LINK_QUITTING alone, and one exchange:
 * it quits the link race (PauseMenu_Run's QUIT). */
void Link_SendQuit(void)
{
    gLinkSelf.u.f.flags = LINK_QUITTING;
    LinkRace_ExchangeOnce();
}

/* rom:0x10964C -- the number of players who are LINK_READY, or 0 unless
 * all of them have it. */
u32 Link_AreAllPlayersReady(void)
{
    u32 count = 0;
    u32 i;

    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        if (gLinkPlayers[i].u.f.flags & LINK_READY)
            count++;
    }
    if (gLinkStatus.playerCount == count)
        return count;
    return 0;
}

/* rom:0x109694 -- does nothing; the end of a link's circuit, sprint or drag and the
 * results screen call it. */
void LinkRace_ResultsHook(void)
{
}

/* rom:0x109698 -- the session left: LINK_LEAVING sent until the link
 * answers 0, then the record's flags and role cleared and no link race. */
void Lobby_LeaveSession(void)
{
    s32 answer;

    gLinkSelf.u.f.flags = LINK_LEAVING;
    do
        answer = Link_FlushRecord((struct SerialRecord *)&gLinkSelf);
    while (answer != 0);
    gLinkSelf.u.f.flags = 0;
    gLinkSelf.u.f.role = LINK_ROLE_NONE;
    gLinkMode = answer;
    gPlayerIndex = answer;
}

/* rom:0x1096E4 -- the same after Screen_Close, and gUnusedLeaveValue
 * (0x03006194) cleared. */
void Lobby_CloseAndLeave(void)
{
    s32 answer;

    /* matching: called without the world */
    ((void (*)(void))Screen_Close)();
    gLinkSelf.u.f.flags = LINK_LEAVING;
    do
        answer = Link_FlushRecord((struct SerialRecord *)&gLinkSelf);
    while (answer != 0);
    gLinkSelf.u.f.flags = 0;
    gLinkSelf.u.f.role = LINK_ROLE_NONE;
    gLinkMode = answer;
    gPlayerIndex = answer;
    gUnusedLeaveValue = answer;
}

/* rom:0x10973C -- does nothing. Nothing calls it. */
void Link_UnusedEmpty(void)
{
}

/* rom:0x109740 -- whether a session is open. */
bool32 Link_IsSessionOpen(void)
{
    return gLinkStatus.flags & SERIAL_OPEN;
}

/* rom:0x109754 -- whether any player asks for a pause (LINK_PAUSING). */
bool32 Link_IsAnyPlayerPausing(void)
{
    return AnyPlayerHas(LINK_PAUSING);
}

/* Whether the first player asking for a pause is the one at the status's selfIndex. */
static inline bool32 FlaggedPlayerIsNoted(void)
{
    u32 i;

    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        if (gLinkPlayers[i].u.f.flags & LINK_PAUSING)
        {
            if (i == gLinkStatus.selfIndex)
                return TRUE;
            return FALSE;
        }
    }
    return FALSE;
}

/* rom:0x109790 -- the same search written out; Link_IsOtherPausing has it
 * inlined. */
bool32 Link_IsSelfPausing(void)
{
    u32 i;

    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        if (gLinkPlayers[i].u.f.flags & LINK_PAUSING)
        {
            if (i == gLinkStatus.selfIndex)
                return TRUE;
            return FALSE;
        }
    }
    return FALSE;
}

/* rom:0x1097D8 -- the opposite. */
bool32 Link_IsOtherPausing(void)
{
    return !FlaggedPlayerIsNoted();
}

/* rom:0x10982C -- whether any player has quit (LINK_QUITTING). */
bool32 Link_IsAnyPlayerQuitting(void)
{
    return AnyPlayerHas(LINK_QUITTING);
}

/* rom:0x109868 -- the index of the first player asking for a pause, or 0. */
u32 Link_FindPausingPlayer(void)
{
    u32 i;

    for (i = 0; i < gLinkStatus.playerCount; i++)
    {
        if (gLinkPlayers[i].u.f.flags & LINK_PAUSING)
            return i;
    }
    return 0;
}

/* rom:0x1098A4 -- the lobby's opener: the choice cleared, the scene's
 * kind set to 29, and the lobby opened as Lobby_SetUp does. */
s32 Lobby_Open(struct World *world)
{
    s32 i;

    gLobbyChoice = 0;
    gKeptSceneKind = 29;
    gContext->linkFailed = 0;
    Memory_Fill(&gLinkSelf, 0, sizeof(gLinkSelf), BY_BYTES);
    gLinkSelf.u.f.role = LINK_ROLE_SETUP;
    for (i = 0; i < NAME_LETTERS; i++)
        gLinkSelf.head.name[i] = gProfileName[i];
    Serial_OpenMulti();
    gLinkMode = LINK_LOBBY;
    return 1;
}

/* rom:0x109914 -- the lobby's runner: once a session is open the choice is
 * made (Lobby_GoToStep1); otherwise B leaves, with a sound and a fade. */
s32 Lobby_Run(struct World *world)
{
    s32 answer = gLastExchange;
    bool32 linked = answer == 0 && (u16)(gLinkStatus.flags & SERIAL_OPEN) != 0;

    if (linked)
    {
        Lobby_GoToStep1(world);
    }
    else if (gScreenFade == 0 && (gKeysPressed & BUTTON_B))
    {
        Sound_PlayEvent(SOUND_BACK, 1);
        gUnusedLeaveFlag = 1;
        gExitCode = 1;
        gScreenFade = FADE_OUT;
    }
    return 1;
}

/* rom:0x10998C -- the lobby's choice set to 1; answers 1. */
s32 Lobby_GoToStep1(struct World *world)
{
    gLobbyChoice = 1;
    return 1;
}

/* rom:0x109998 -- the lobby's choice set to 2; answers 1. */
s32 Lobby_GoToStep2(struct World *world)
{
    gLobbyChoice = 2;
    return 1;
}

/* rom:0x1099A8 -- the lobby left: to the main menu with the title's music, or, when
 * failed is set, to SCREEN_LINK_ERROR after the sound is stopped; then the
 * session is left as Lobby_LeaveSession does. */
void Lobby_Exit(s32 failed)
{
    s32 answer;

    if (gScreenFade >= 0)
        gScreenFade = FADE_OUT;
    if (failed == 0)
    {
        FrontEnd_GoToScreen(SCREEN_MAIN_MENU);
        Context_ResetStack();
        Music_Request(MUSIC_TITLE);
    }
    else
    {
        Sound_StopAll();
        FrontEnd_GoToScreen(SCREEN_LINK_ERROR);
        Context_ResetStack();
    }
    gContext->linkFailed = failed;
    gLinkSelf.u.f.flags = LINK_LEAVING;
    do
        answer = Link_FlushRecord((struct SerialRecord *)&gLinkSelf);
    while (answer != 0);
    gLinkSelf.u.f.flags = 0;
    gLinkSelf.u.f.role = LINK_ROLE_NONE;
    gLinkMode = answer;
    gPlayerIndex = answer;
}

/* rom:0x109A3C -- whether any player's flags have one of the bits of
 * mask. */
bool32 Link_AnyPlayerHasFlags(u16 mask)
{
    return AnyPlayerHas(mask);
}

/* rom:0x109A78 -- this console's record cleared with role 2, and the
 * exchange run until every player has role 2 (or answers 0 or less,
 * which is returned). */
s32 Link_WaitForAllPlayers(void)
{
    s32 result;
    u32 count;
    u32 i;

    Memory_Fill(&gLinkSelf, 0, sizeof(gLinkSelf), BY_BYTES);
    gLinkSelf.u.f.role = LINK_ROLE_FRAME;
    do
    {
        result = LinkRace_ExchangeOnce();
        if (result <= 0)
            return result;
        Main_LimitFrameRate(2);
        count = 0;
        for (i = 0; i < gLinkStatus.playerCount; i++)
        {
            if (LINK_ROLE_OF(gLinkPlayers[i]) == LINK_ROLE_BITS(LINK_ROLE_FRAME))
                count++;
        }
    } while (count < gLinkStatus.playerCount);
    return 1;
}
