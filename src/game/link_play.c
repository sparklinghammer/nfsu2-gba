/* rom:0x108FB8..0x109508 -- a link race: chosen, started, run and left.
 *
 * The link session's records (include/link.h): this console's at gLinkSelf
 * (0x03006520), the players' from gLinkPlayers (0x03006530), the status at
 * gLinkStatus (0x03006550). The host announces the player count when A is
 * pressed and then the race it chose (track, mode, laps, traffic); each
 * console adds its car. Each frame of the race this console's
 * buttons and its car's sector, heading and one coordinate go into its
 * record, and one exchange runs while a session is open. Leaving sends
 * LINK_LEAVING until the link answers 0. LinkRace_ShareResults would give every
 * console each car's time and best lap, as its own player's console counted
 * them; nothing calls it. Readings by the code. */
#include "global.h"
#include "link.h"
#include "world.h"
#include "race_data.h"
#include "game_state.h"
#include "link_exchange.h"
#include "memory.h"
#include "sound.h"
#include "race.h"

#define EXIT_LINK_LEFT  10      /* any code but 0: the state is set just after */

struct SerialRecord;
void VBlankIntrWait(void);

/* Whether this console hosts the session. */
static inline bool32 IsHost(void)
{
    if (gLinkStatus.flags & SERIAL_HOST)
        return TRUE;
    return FALSE;
}

/* Whether the last exchange went through and this console hosts an open
 * session (link_lobby.c's Lobby_IsHostConnected tests the same, written in one
 * condition). */
static inline bool32 IsSessionHost(void)
{
    /* matching: the host test through IsHost, which keeps its answer as a value */
    if (gLastExchange == 0 && (gLinkStatus.flags & SERIAL_OPEN) && IsHost())
        return TRUE;
    return FALSE;
}

/* rom:0x108FB8 -- the host, once A is pressed, marks the session started
 * (role 1, LINK_STARTED) and announces the player count. */
void LinkRace_ChooseHost(void)
{
    if (IsSessionHost() && (gKeysPressed & BUTTON_A))
    {
        gLinkSelf.u.f.role = LINK_ROLE_SETUP;
        gLinkSelf.u.f.flags = LINK_STARTED;
        gLinkSelf.head.setup.playerCount = gLinkStatus.playerCount;
    }
}

/* rom:0x10902C -- this frame's record: the buttons held always; while no
 * flag is set, the car's heading and sector, and one of its two
 * coordinates, the frame counter's bit 0 saying which. */
void LinkRace_FillRecord(s32 player)
{
    struct Entity *car = &gShownScreen.entities[gPlayerIndex];

    gLinkSelf.head.frame.buttons = gKeysHeld;
    if (gLinkSelf.u.f.flags == 0)
    {
        gLinkSelf.head.frame.heading = car->heading >> 8;
        gLinkSelf.head.frame.sector = car->sector;
        gLinkSelf.head.frame.oddFrame = gFramePhase & 1;
        if (gLinkSelf.head.frame.oddFrame)
            gLinkSelf.head.frame.coordinate = car->z;
        else
            gLinkSelf.head.frame.coordinate = car->x;
    }
}

/* rom:0x1090A8 -- this console's result sent (role 3: its race time and best
 * lap), the exchange run until every player's has come (or answers 0 or less, which
 * is returned), then every car's result copied from its player's record.
 * Nothing calls it. */
s32 LinkRace_ShareResults(void)
{
    s32 result;
    u32 count;
    u32 i;

    gLinkSelf.u.f.role = LINK_ROLE_RESULT;
    gLinkSelf.head.result.raceTime = gRaceResults.first[gPlayerIndex];
    gLinkSelf.head.result.bestLap = gRaceResults.second[gPlayerIndex];
    do
    {
        result = LinkRace_ExchangeOnce();
        if (result <= 0)
            return result;
        Main_LimitFrameRate(2);
        count = 0;
        for (i = 0; i < gLinkStatus.playerCount; i++)
        {
            if (LINK_ROLE_OF(gLinkPlayers[i]) == LINK_ROLE_BITS(LINK_ROLE_RESULT))
                count++;
        }
    } while (count < gLinkStatus.playerCount);
    for (i = 0; i < gOpponentCount + 1; i++)
    {
        gRaceResults.first[i] = gLinkPlayers[i].head.result.raceTime;
        gRaceResults.second[i] = gLinkPlayers[i].head.result.bestLap;
    }
    return 1;
}

/* rom:0x109154 -- one frame's exchange: through one of two link routines
 * by whether this console leads; 0 once a player is LINK_LEAVING, -1 when
 * the link fails, else 1. Without a session, a frame is waited for when
 * the context's frameWait asks for it. */
s32 LinkRace_ExchangeFrame(void)
{
    u8 unused[16];

    if (gLinkStatus.flags & SERIAL_OPEN)
    {
        if (gLinkStatus.flags & SERIAL_LEADS)
        {
            gLastExchange = Link_SendRecord((struct SerialRecord *)&gLinkSelf);
            Main_LimitFrameRate(2);
        }
        else
        {
            gLastExchange = Link_ConnectRound((struct SerialRecord *)&gLinkSelf);
        }
        if (Link_AnyPlayerHasFlags(LINK_LEAVING))
            return 0;
        if (Link_ClearError() != 0)
            return -1;
        Main_LimitFrameRate(0);
    }
    else if (gContext->frameWait)
    {
        VBlankIntrWait();
    }
    return 1;
}

/* rom:0x1091E4 -- the race's settings in this console's record: role 1,
 * LINK_READY; the host adds the track (its mode's menu entry plus the
 * direction), the mode, the laps and the traffic; every console its car
 * and two more fields. */
s32 LinkRace_ShareSettings(struct World *world)
{
    gLobbyChoice = 3;
    gLinkSelf.u.f.role = LINK_ROLE_SETUP;
    gLinkSelf.u.f.flags = LINK_READY;
    if (gLinkStatus.flags & SERIAL_HOST)
    {
        struct Context *context = gContext;

        gLinkSelf.head.setup.raceLaps = context->raceLaps;
        gLinkSelf.head.setup.track =
            sTrackMenus[context->gameMode].tracks[context->eventIndex].track
                                   + context->raceDirection;
        gLinkSelf.head.setup.gameMode = context->gameMode;
        gLinkSelf.head.setup.raceTraffic = context->raceTraffic;
    }
    gLinkSelf.head.setup.car = gLinkCarChoice;
    gLinkSelf.head.setup.paint = 0;
    gLinkSelf.head.setup.dragControls = gDragControls;
    gLinkSelf.head.setup.raceControls = gRaceControls;
    return 1;
}

/* rom:0x109300 -- the race left: back to the front end, on its main menu,
 * or, when failed is set, on SCREEN_LINK_ERROR after the sound is stopped; then
 * LINK_LEAVING is sent until the link answers 0 and the record is cleared. */
void LinkRace_Leave(s32 failed)
{
    s32 answer;

    if (gScreenFade >= 0)
        gScreenFade = FADE_OUT;
    if (failed == 0)
    {
        gExitCode = EXIT_LINK_LEFT;
        gContext->requestedScreen = SCREEN_MAIN_MENU;
        gContext->linkFailed = failed;
        State_Set(STATE_FRONT_END);
    }
    else
    {
        Sound_StopAll();
        gExitCode = EXIT_LINK_LEFT;
        gContext->requestedScreen = SCREEN_LINK_ERROR;
        gContext->linkFailed = failed;
        State_Set(STATE_FRONT_END);
    }
    gLinkSelf.u.f.flags = LINK_LEAVING;
    do
        answer = Link_FlushRecord((struct SerialRecord *)&gLinkSelf);
    while (answer != 0);
    gLinkSelf.u.f.flags = 0;
    gLinkSelf.u.f.role = LINK_ROLE_NONE;
    gLinkMode = answer;
    gPlayerIndex = answer;
}

/* rom:0x1093C4 -- the same as LinkRace_Leave, byte for byte. */
void LinkRace_LeaveAgain(s32 failed)
{
    s32 answer;

    if (gScreenFade >= 0)
        gScreenFade = FADE_OUT;
    if (failed == 0)
    {
        gExitCode = EXIT_LINK_LEFT;
        gContext->requestedScreen = SCREEN_MAIN_MENU;
        gContext->linkFailed = failed;
        State_Set(STATE_FRONT_END);
    }
    else
    {
        Sound_StopAll();
        gExitCode = EXIT_LINK_LEFT;
        gContext->requestedScreen = SCREEN_LINK_ERROR;
        gContext->linkFailed = failed;
        State_Set(STATE_FRONT_END);
    }
    gLinkSelf.u.f.flags = LINK_LEAVING;
    do
        answer = Link_FlushRecord((struct SerialRecord *)&gLinkSelf);
    while (answer != 0);
    gLinkSelf.u.f.flags = 0;
    gLinkSelf.u.f.role = LINK_ROLE_NONE;
    gLinkMode = answer;
    gPlayerIndex = answer;
}

/* rom:0x109488 -- this console's record cleared with role 2, and the
 * exchange run as the host does it: 0 once a player is LINK_LEAVING, -1 when
 * the link fails. The loop's last test names Link_IsAnyPlayerPausing without calling
 * it: the function's address is never zero, so the loop runs until the
 * exchange ends it. */
s32 LinkRace_HostWaitLeave(void)
{
    s32 result;

    Memory_Fill(&gLinkSelf, 0, sizeof(gLinkSelf), BY_BYTES);
    gLinkSelf.u.f.role = LINK_ROLE_FRAME;
    for (;;)
    {
        gLastExchange = Link_SendRecord((struct SerialRecord *)&gLinkSelf);
        if (gFramePhase <= 1)
            Main_LimitFrameRate(2);
        if (Link_AnyPlayerHasFlags(LINK_LEAVING))
            result = 0;
        else if (Link_ClearError() != 0)
            result = -1;
        else
            result = 1;
        if (result <= 0)
            return result;
        if (!Link_IsAnyPlayerPausing)      /* the cartridge's own slip: no call */
            return 1;
        Main_LimitFrameRate(2);
    }
}
