/* The link session's records: this console's at gLinkSelf (0x03006520), one
 * for each player from gLinkPlayers (0x03006530), and the status at
 * gLinkStatus (0x03006550) (link_session.c, link_lobby.c, link_play.c;
 * specs/NFSU2_MODEL_FORMAT.md, "a link session is open").
 *
 * A record is 16 bytes. Its last halfword holds fourteen flags and a role;
 * its first twelve bytes are read three ways, by what the session is
 * doing: the profile's name in the lobby, the race the host chose in the
 * menus, and each car's input and position during a race. Readings by the
 * code that writes and reads them. */
#ifndef GUARD_LINK_H
#define GUARD_LINK_H

/* What the host chose for the race: link_play.c's LinkRace_ShareSettings writes it,
 * LinkRace_ChooseHost the player count, and link_lobby.c's Lobby_FollowHost reads the
 * player count back. */
struct LinkSetup
{
    u8 track:6;                 /* +0x00: a track index, the menu's plus the direction */
    u8 unknown_00:2;
    u8 car:5;                   /* +0x01: gLinkCarChoice (0x03005944), the car the link's car
                                   list set */
    u8 paint:3;                 /* +0x01 bits 5-7: the car's paint, read into gPlayerPaints (sent
                                   as 0) */
    u8 dragControls:1;          /* +0x02 bit 0: the gearbox in a drag race (gDragControls,
                                   0x0300556C) */
    u8 unknown_02_1:3;
    u8 gameMode:4;              /* +0x02 bits 4-7: the context's +0x4C */
    u8 playerCount:3;           /* +0x03 bits 0-2: the status's player count */
    u8 raceTraffic:2;           /* +0x03 bits 3-4: the context's traffic */
    u8 raceLaps:3;              /* +0x03 bits 5-7: the context's laps */
    u8 raceControls:2;          /* +0x04 bits 0-1: the gearbox in the other
                                   races (gRaceControls, 0x03005568) */
    u8 unknown_04_2:6;
};

/* One frame of a race (link_play.c, LinkRace_FillRecord). */
struct LinkFrame
{
    u16 buttons;                /* +0x00: the buttons held, gKeysHeld (0x03006708) */
    u16 oddFrame:1;             /* +0x02 bit 0: which coordinate +0x04 carries */
    u16 sector:15;              /* +0x02 bits 1-15: the car's sector */
    s32 coordinate;             /* +0x04: the car's +0x14 on odd frames, its +0x0C on even ones */
    s16 heading;                /* +0x08: the car's heading, without its low eight bits */
};

/* A console's own result, shared after the race (link_play.c, LinkRace_ShareResults, which
 * nothing calls: the game never sends it). */
struct LinkResult
{
    s32 raceTime;               /* +0x00: in hundredths, or the laps left in a lap knockout */
    s32 bestLap;                /* +0x04: in hundredths */
};

/* A record's role: what its first twelve bytes hold. */
enum
{
    LINK_ROLE_NONE,
    LINK_ROLE_SETUP,            /* the lobby's name or the race's settings */
    LINK_ROLE_FRAME,            /* a frame of the race */
    LINK_ROLE_RESULT            /* a race's result; never sent */
};

/* A record's flags. The game sets no other: 0x200 and up are never named, and the three
 * unused ones are tested by routines nothing calls (link_session.c). */
#define LINK_UNUSED_01  0x01
#define LINK_READY      0x02    /* its settings and its car are in the record: READY in the
                                   lobby, withdrawn by B there */
#define LINK_UNUSED_04  0x04
#define LINK_QUITTING   0x08    /* QUIT chosen in a link race's pause */
#define LINK_PAUSING    0x10    /* START pressed in a link race, until CONTINUE */
#define LINK_RACE_OVER  0x20    /* the race over on this console; never sent: Lobby_LeaveSession
                                   writes LINK_LEAVING over it before the next exchange */
#define LINK_STARTED    0x40    /* the host's: A pressed, the player count settled; until it is
                                   ready */
#define LINK_LEAVING    0x80    /* the session being closed; link_exchange.c stops ten records on */
#define LINK_UNUSED_100 0x100

/* The role read in the record's high byte, its top two bits. */
#define LINK_ROLE_OF(record)    ((record).u.b.high & 0xC0)
#define LINK_ROLE_BITS(role)    ((role) << 6)

struct LinkRecord
{
    union
    {
        u8 name[8];             /* in the lobby: the profile's eight letters */
        struct LinkSetup setup;
        struct LinkFrame frame;
        struct LinkResult result;
    } head;                     /* +0x00, twelve bytes */
    union
    {
        struct
        {
            u16 flags:14;
            u16 role:2;
        } f;
        struct
        {
            u8 low;
            u8 high;            /* the role in its top two bits */
        } b;
        u16 all;
    } u;                        /* +0x0C; agbcc rounds the union to four bytes, so it
                                   also covers +0x0E and the record stays 16 bytes */
};

struct LinkStatus
{
    u16 flags;                  /* +0x00: bit 0 this console is the host, bit 1 it leads
                                   the exchange, bit 3 a session is open */
    u16 playerCount;            /* +0x02 */
    u16 selfIndex;              /* +0x04: this console's index among the players */
};

extern struct LinkRecord gLinkSelf;         /* 0x03006520 */
extern struct LinkRecord gLinkPlayers[];    /* 0x03006530 */
extern struct LinkStatus gLinkStatus;       /* 0x03006550 */

struct World;

/* ---- link_lobby.c */

/* Whether the last exchange went through with a session open. */
bool32 Lobby_IsConnected(void);
bool32 Lobby_IsHostConnected(void);
/* The lobby moved on when the host has pressed A. */
bool32 Lobby_FollowHost(void);
/* The other players told this one quits. */
void Link_SendQuit(void);
/* The number of players ready, or 0 unless all of them are. */
u32 Link_AreAllPlayersReady(void);
/* An empty routine. */
void LinkRace_ResultsHook(void);
/* The session left. */
void Lobby_LeaveSession(void);
/* Whether a session is open. */
bool32 Link_IsSessionOpen(void);
/* Whether any player asks for a pause (LINK_PAUSING). */
bool32 Link_IsAnyPlayerPausing(void);
bool32 Link_IsSelfPausing(void);
/* Whether any player has quit (LINK_QUITTING). */
bool32 Link_IsAnyPlayerQuitting(void);
/* The lobby's opener. */
s32 Lobby_Open(struct World *world);
/* The lobby's choice set to 1. */
s32 Lobby_GoToStep1(struct World *world);
/* The lobby's choice set to 2. */
s32 Lobby_GoToStep2(struct World *world);
/* The lobby left. */
void Lobby_Exit(s32 failed);
/* Whether any player's flags have one of the bits of mask. */
bool32 Link_AnyPlayerHasFlags(u16 mask);
/* The exchange run until every player answers. */
s32 Link_WaitForAllPlayers(void);

/* ---- link_play.c */

void LinkRace_ChooseHost(void);
/* This frame's record. */
void LinkRace_FillRecord(s32 player);
/* One frame's exchange. */
s32 LinkRace_ExchangeFrame(void);
/* The race's settings in this console's record. */
s32 LinkRace_ShareSettings(struct World *world);
/* The race left. */
void LinkRace_Leave(s32 failed);
void LinkRace_LeaveAgain(s32 failed);

/* ---- link_session.c */

/* For each player in role 2, its first halfword copied out. */
void LinkRace_CopyInputs(void);
/* One exchange. */
s32 LinkRace_ExchangeOnce(void);
/* At or below zero, the session is left. */
void LinkRace_LeaveOnFailure(s32 value);
/* This console asks for a pause (Start in a link race). */
void Link_RequestPause(void);
/* This console's pause request withdrawn (CONTINUE). */
void Link_CancelPause(void);
/* Whether any player has left the race (LINK_RACE_OVER, which is never sent). */
bool32 Link_IsAnyRaceOver(void);
/* The race over here noted in this console's record (never sent: see LINK_RACE_OVER). */
void Link_SendRaceOver(void);
/* This console's ready flag withdrawn and the frame exchanged. */
void Link_WithdrawReady(void);
/* Whether this console is the host. */
bool32 Lobby_IsHost(void);

#endif /* GUARD_LINK_H */
