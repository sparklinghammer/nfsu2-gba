/* The exchange over the cable, a record a console a frame (link_serial.c,
 * link_exchange.c); link_serial.h has its structures. */
#ifndef GUARD_LINK_EXCHANGE_H
#define GUARD_LINK_EXCHANGE_H

/* gLinkStatus.flags: how this console stands in the session. */
#define SERIAL_HOST     0x01            /* the console with id 0 */
#define SERIAL_LEADS    0x02            /* Link_LeadExchange */
#define SERIAL_ERROR    0x04
#define SERIAL_OPEN     0x08
#define SERIAL_STARTED  0x10            /* the first record has been sent */

#define LINK_TIMEOUT    54000           /* gLinkFrames at which a lobby closes: fifteen minutes */

struct SerialRecord;

/* gLinkMode's values. */
enum
{
    LINK_NONE,
    LINK_LOBBY,
    LINK_RACE
};

/* ---- the variables */

extern s32 gLinkMode;                       /* 0 alone, 1 in the lobby, 2 in a link race */
extern s32 gLinkFrames;                     /* the link's frame count */
extern s32 gLastExchange;                   /* what the last exchange answered */
extern s32 gLobbyChoice;                    /* the lobby's step: 0, 1 or 2 (link_lobby.c) */
extern s32 gLinkCarChoice;                  /* the car chosen in the link's list */
extern char gPlayerNames[][9];              /* the players' names, eight letters each */
extern s32 gUnusedLeaveFlag;                /* written when a lobby or the garage is left, */
extern s32 gUnusedLeaveValue;               /* never read */

/* ---- link_exchange.c */

/* This frame's record sent. */
s32 Link_SendRecord(struct SerialRecord *record);
/* Record sent again each frame while the session is open and this console leads it. */
s32 Link_FlushRecord(struct SerialRecord *record);
/* 1, with the state cleared, after an error. */
s32 Link_ClearError(void);
/* A frame taken from the exchange's timer. */
void Link_CountDownTimer(void);

/* ---- link_serial.c */

/* The game's frame limiter. */
void Main_LimitFrameRate(u16 frames);
/* The serial port back to general use. */
void Serial_CloseMulti(void);
/* A session opened in multi-player mode. */
s32 Serial_OpenMulti(void);
/* One round of the connection. */
s32 Link_ConnectRound(struct SerialRecord *self);

#endif /* GUARD_LINK_EXCHANGE_H */
