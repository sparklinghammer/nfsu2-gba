/* rom:0x126E14..0x1271F8 -- the link lobby's MULTIPLAYER screen: its frame,
 * which follows the lobby's step (gLobbyChoice, 0x030061C0), and its drawing:
 * whether the link is up (ACCEPT or CONNECTING....) and how many players are
 * ready. Then the lobby's frame (MultiplayerScreen_Run): once the session is
 * set, the host's choices and each racing player's car are taken from the
 * players' records and the front end leaves for a race. The screen with the
 * players' names is front_end_menus.c's first function. The helpers called are
 * link_lobby.c's, link_session.c's and link_play.c's. Readings by the code. */
#include "global.h"
#include "career.h"
#include "link.h"
#include "front_end.h"
#include "world.h"
#include "race_data.h"
#include "race.h"
#include "cars.h"
#include "pictures.h"
#include "sound.h"
#include "text.h"
#include "game_state.h"
#include "link_exchange.h"
#include "text_ids.h"

#define NAME_LETTERS                8

void LinkSetup_Draw(struct World *world);

/* rom:0x126E14 -- the MULTIPLAYER screen's frame. At step 0, once the session is open,
 * the players' names are copied from their records and the lobby goes on
 * (Lobby_GoToStep1); at step 1, once the host has pressed A, the race is set up and the
 * screen leaves, to SCREEN_RACE_TYPE or out of the front end (EXIT_TO_GARAGE). B goes
 * back. */
s32 LinkSetup_Run(struct World *world)
{
    s32 i;

    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    switch (gLobbyChoice)
    {
    case 0:
        if (Lobby_IsConnected())
        {
            for (i = 0; i < gLinkStatus.playerCount; i++)
            {
                struct LinkRecord *player = &gLinkPlayers[i];
                s32 j;

                for (j = 0; j < NAME_LETTERS; j++)
                    gPlayerNames[i][j] = player->head.name[j];
                gPlayerNames[i][j] = 0;
            }
            Lobby_GoToStep1(world);
        }
        break;
    case 1:
        if (Lobby_FollowHost())
        {
            Lobby_GoToStep2(world);
            Sound_PlayEvent(SOUND_ACCEPT, 1);
            if (Lobby_IsHost())
                FrontEnd_GoToScreen(SCREEN_RACE_TYPE);
            else
            {
                gContext->requestedScreen = SCREEN_LOBBY;
                gExitCode = EXIT_TO_GARAGE;
                gContext->garageMode = PANEL_LIST;
                return 1;
            }
        }
        else if (Lobby_IsHost() && Lobby_IsHostConnected())
            LinkRace_ChooseHost();
        break;
    }
    LinkSetup_Draw(world);
    if (gKeysPressed & BUTTON_B)
    {
        FrontEnd_GoBack();
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

/* rom:0x126F40 -- MULTIPLAYER: whether the link is up, how many are ready. */
void LinkSetup_Draw(struct World *world)
{
    s32 y = MENU_Y;
    s32 hints = HINT_BACK;

    ShownPage_CopyImage(gPictureBuffer);
    DrawTitle(TEXT_MULTIPLAYER);
    if (Lobby_IsHostConnected())
    {
        Text_DrawStyled(STYLE_LARGE, TEXT_ACCEPT, 120, y + 36, ALIGN_CENTRE, 0);
        hints |= HINT_SELECT;
    }
    else
        Text_DrawStyled(STYLE_LARGE, TEXT_CONNECTING, 120, y + 36, ALIGN_CENTRE, 0);
    if (gLinkStatus.playerCount != 0)
        Text_DrawStyled(STYLE_LARGE, TEXT_PLAYERS_CONNECTED1 - 1 + gLinkStatus.playerCount, 120,
                        y + 54, ALIGN_CENTRE, 0);
    else
        Text_DrawStyled(STYLE_LARGE, TEXT_WAITING_FOR_PLAYERS, 120, y + 54, ALIGN_CENTRE, 0);
    FrontEnd_DrawHints(world, hints);
}

/* rom:0x12702C -- the link lobby's frame. Once the session is set and the
 * screen's first frame is past, the host's choices are taken from player
 * 0's record (track, mode, traffic, laps) and each racing player's car,
 * and the front end leaves for a race (EXIT_TO_RACE); B leaves the lobby. */
s32 MultiplayerScreen_Run(struct World *world)
{
    s32 i;

    if (gContext->screenStarted == 0)
        gContext->screenStarted = 1;
    MultiplayerScreen_Draw(world);
    if (gScreenFade != 0)
        return 0;
    if (Link_AreAllPlayersReady() && gContext->screenStarted == 1)
    {
        s32 self = gLinkStatus.selfIndex;
        struct LinkRecord *host = gLinkPlayers;     /* matching: set after the player's index is
                                                       read */

        gPlayerIndex = self;
        gCircuitRecord = host->head.setup.track;
        gScene = sTracks[host->head.setup.track].scene;
        gTrackGroup = sTracks[host->head.setup.track].group;
        gRaceMode = host->head.setup.gameMode;
        gTrafficLevel = host->head.setup.raceTraffic;
        gLapsChosen = host->head.setup.raceLaps;
        gRaceLaps = host->head.setup.raceLaps;
        for (i = 0; i < gLinkStatus.playerCount; i++)
        {
            struct LinkRecord *player = &gLinkPlayers[i];

            if (player->u.f.role == LINK_ROLE_SETUP)
            {
                gPlayerCars[i] = player->head.setup.car;
                gPlayerPaints[i] = player->head.setup.paint;
                if (Race_IsDrag())
                    gCarTransmissions[i] = player->head.setup.dragControls;
                else
                    gCarTransmissions[i] = player->head.setup.raceControls;
            }
        }
        gOpponentCount = gLinkStatus.playerCount - 1;
        gRaceOpponents = gOpponentCount;
        gExitCode = EXIT_TO_RACE;
        gContext->requestedScreen = SCREEN_MAIN_MENU;
        gContext->screenStarted = 2;
        Results_PlaceCars();
        Race_SetUpHook(0);
        return 1;
    }
    if (gKeysPressed & BUTTON_B)
    {
        Link_WithdrawReady();
        gExitCode = EXIT_BACK_TO_GARAGE;
        gContext->garageMode = PANEL_LIST;
        Sound_PlayEvent(SOUND_BACK, 1);
    }
    return 0;
}

