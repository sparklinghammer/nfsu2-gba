/* The link library's view of its memory (the serial layer,
 * Main_LimitFrameRate (0x08133AF0) to Eeprom_Configure (0x081358DC), which
 * names itself MultiSioSync4Sio32Load010918 at rom:0x756DE0; link_serial.c
 * and link_exchange.c). The game reads the same status and records through
 * link.h; this header is the library's own description, as the library writes
 * them: through sixteen- and eight-bit bit fields, because it is built
 * without optimisation and a store into such a field reads the unit, clears
 * it and puts the value in.
 *
 * The library exchanges one 16-byte record per frame between two consoles
 * over the multi-player link. A record goes out in a 24-byte packet (a
 * number, four check bits, a checksum and the record), sent a halfword at a
 * time by the serial interrupt (Serial_HandleInterrupt) or, once Link_HandOverTransfers has run,
 * by the handler it installs (Link_HandleTimerInterrupt). Readings by the code; names
 * given here are what the code does with each field, unknown_XXX where that
 * is not plain. */
#ifndef GUARD_LINK_SERIAL_H
#define GUARD_LINK_SERIAL_H

#include "gba_registers.h"

/* The status at gLinkStatus (0x03006550), 28 bytes. */
struct SerialStatus
{
    u16 flags:16;               /* +0x00: SERIAL_ bits (link_exchange.h) */
    u16 playerCount:16;         /* +0x02 */
    u16 id:16;                  /* +0x04: this console's id (Link_ConnectRound) */
    u16 lastCount:16;           /* +0x06: the count seen last (Link_ConnectRound) */
    u16 sequence:16;            /* +0x08: the number of this console's next record */
    u16 firstSequence:16;       /* +0x0A: the sequence when an exchange began */
    u16 rewind:16;              /* +0x0C: the oldest record a player still lacks */
    u16 lastSequence:16;        /* +0x0E: ten past the record of a player whose flag
                                   bit 7 is set; 0 while none is */
    u32 exchange;               /* +0x10: what Link_ExchangeRecords returned */
    s32 timer;                  /* +0x14: frames left; below 0 the exchange has failed */
    u16 stable:16;              /* +0x18: frames with the same count (Link_ConnectRound) */
    u16 retries:16;             /* +0x1A (Link_ConnectRound) */
};


/* A record as the library carries it: link.h's LinkRecord. */
struct SerialRecord
{
    u8 data[8];                 /* +0x00: the game's */
    u8 kind:2;                  /* +0x08: 2 in the connection step's record */
    u8 tag:6;                   /* 25 there */
    u8 unknown_09[0x0C - 0x09];
    u16 flags:14;               /* +0x0C */
    u16 role:2;
    u16 sequence:16;            /* +0x0E: the sender's status +0x08 */
};

/* A packet on the wire: ten halfwords summed to -13, and a record. */
struct SerialPacket
{
    u8 number:8;                /* +0x00: the buffer's packet count */
    u8 check:4;                 /* +0x01: the buffer's +0x02 ^ +0x04 */
    u8 more:1;                  /* Link_BuildPacket's second argument */
    u8 syncReply:1;             /* gathered by the parent into the buffer's +0x007; nothing sets
                                   it */
    u8 sync:1;                  /* the buffer's +0x0A */
    u8 unknown_01_7:1;
    u16 checksum:16;            /* +0x02: ~(sum of the halfwords) - 12 */
    struct SerialRecord record; /* +0x04 */
    u8 unknown_14[0x18 - 0x14];
};

/* The buffer gSerialBuffer (0x030065C0) points to, 264 bytes. */
struct SerialBuffer
{
    u8 parent:8;                /* +0x000: 8 once this console clocks the transfers */
    s8 phase:8;                 /* +0x001: -1 at the start, then 0, 1, 2 (Link_StepPhases) */
    u8 seen:8;                  /* +0x002: the packets received so far, a bit each */
    u8 joined:8;                /* +0x003: Serial_StartMultiPlayer's argument, then +0x002 added */
    u8 received:8;              /* +0x004: the packets whose checksum held this frame */
    u8 packetReady:8;           /* +0x005: a packet is built and waits to be sent */
    u8 packetArrived:8;         /* +0x006: ten halfwords have arrived */
    u8 syncReplies:8;           /* +0x007: the consoles whose packet had syncReply; the parent is in
                                   sync when its bits 1 to 3 are joined's */
    u8 allArrived:8;            /* +0x008: on the parent, every joined console's packet came in one
                                   frame; bit 4 of the exchange's answer */
    u8 moreBit:8;               /* +0x009: the last packet's "more" bit */
    u8 inSync:8;                /* +0x00A: in sync (the packet's sync bit) */
    u8 parentMarked:8;          /* +0x00B: set by Link_MarkParent on the parent */
    u8 error;                   /* +0x00C: SIOCNT's error bit */
    u8 phaseFrames:8;           /* +0x00D: frames counted up to 8 in phase 1 */
    u8 interrupted:8;           /* +0x00E: a serial interrupt came */
    volatile s8 busy:8;         /* +0x00F: Link_HandleTimerInterrupt is sending a packet */
    u8 packetCount:8;           /* +0x010 */
    u8 unknown_011[0x1C - 0x11];
    s32 sendIndex;              /* +0x01C: the next halfword to send; SEND_IDLE at first */
    s32 receiveIndex;           /* +0x020: the next halfword to receive; -1 waiting */
    struct SerialPacket *building;  /* +0x024: the packet Link_BuildPacket fills */
    struct SerialPacket *sending;   /* +0x028: the packet on the wire */
    struct SerialPacket *filling;   /* +0x02C: two packets, filled by the interrupt */
    struct SerialPacket *spare;     /* +0x030 */
    struct SerialPacket *ready;     /* +0x034: two packets, read by Link_TakePackets */
    u8 unknown_038[0x40 - 0x38];
    struct SerialPacket packets[8]; /* +0x040: one, one, then three pairs */
    volatile s8 timerMode:8;    /* +0x100: set by Link_HandOverTransfers */
    u8 playerCount:8;           /* +0x101: set by Link_HandOverTransfers */
    u8 idleFrames:8;            /* +0x102: idle frames sent in this exchange */
    u8 idleRuns:8;              /* +0x103: the runs of idle frames sent (Link_GetPlayerStanding) */
    u8 rewinds:8;               /* +0x104: rewinds */
    u8 results:8;               /* +0x105: Link_GetPlayerStanding's answers, gathered */
    u8 unknown_106[0x108 - 0x106];
};

/* SIOCNT and SIOMLT_SEND as bit fields. Twelve bytes, from SIOCNT to RCNT:
 * Link_StepPhases keeps a copy of that size on its stack. */
struct SioMulti
{
    u16 baudRate:2;             /* +0x00: SIOCNT */
    u16 si:1;
    u16 sd:1;                   /* all consoles ready */
    u16 id:2;
    u16 error:1;
    u16 start:1;                /* a transfer is running */
    u16 unused_8:4;
    u16 mode:2;
    u16 irq:1;
    u16 unused_15:1;
    u16 send:16;                /* +0x02: SIOMLT_SEND */
    u8 unknown_04[0x0C - 0x04];
};

/* The interrupt handlers' table at gInterruptHandlers (0x03005890)
 * (system_setup.c). */
struct Handlers
{
    void (*serial)(void);       /* Interrupt_DoNothing until the library puts its own */
    void (*frame)(void);        /* Main_TickFrame */
    void *lineInterrupt;        /* +0x08: VCount: the sky's line interrupt (Sky_LineInterrupt's
                                   IWRAM copy) */
};

extern struct SerialStatus gLinkStatus;     /* 0x03006550 */
extern struct SerialRecord gLinkPlayers[];  /* 0x03006530: two records */
extern struct SerialBuffer *gSerialBuffer;
extern struct SerialRecord gOutgoingRecord;     /* the record on its way out */
extern struct SerialRecord gNewestRecord;       /* this console's newest record */
extern struct SerialRecord gSentRecords[];      /* the last three sent, newest first */
extern struct Handlers gInterruptHandlers;
extern u32 gHighestReceived;    /* the highest receive index seen */
extern s32 gSerialWaits;        /* serial interrupts waited for */

#define REG_SIO         (*(struct SioMulti *)0x04000128)
#define INTR_CHECK      (*(vu16 *)0x03007FF8)   /* the BIOS's IntrWait flags */

#define INTR_TIMER2     0x20
#define INTR_SERIAL     0x80
#define SIO_MULTI_MODE  0x2000
#define SIO_START       0x80
#define SIO_IDLE        0xFEFE  /* what a console sends between packets */
#define SIO_FILLER      0xABAB  /* what the timer handler sends after a packet */

/* The BIOS's CpuSet, as the SDK's CpuClear and CpuCopy32 macros write it. */
void CpuSet(const void *src, void *dest, u32 control);

#define CPU_FILL16(value, dest, size)                                           \
{                                                                               \
    vu16 _value = (vu16)(value);                                                \
    CpuSet((void *)&_value, (void *)(dest), 0x01000000 | ((size) / 2 & 0x1FFFFF)); \
}

#define CPU_COPY32(src, dest, size) \
    CpuSet((void *)(src), (void *)(dest), 0x04000000 | ((size) / 4 & 0x1FFFFF))

/* newlib's memcpy, by its code (0x08150038). */
void *memcpy(void *dest, const void *src, u32 size);

s32 Link_CheckTimeout(void);
void Link_ClearState(void);
s32 Link_LeadExchange(u16 count);
s32 Link_GetPlayerStanding(s32 id);
u32 Link_ExchangeRecords(void);
void Serial_Stop(void);
void Serial_StartMultiPlayer(s32 joined);
void Link_MarkParent(void);
u32 Link_StepPhases(struct SerialRecord *records);
void Link_BuildPacket(struct SerialRecord *record, s32 more);
s32 Link_TakePackets(struct SerialRecord *records);
void Link_StartTransfer(void);
void Serial_HandleInterrupt(void);
s32 Link_CountPlayers(register u32 mask);
void Serial_WaitFlag(void);
void Link_WaitSending(void);
s32 Link_AreAllIdle(register u16 *data);
void Link_HandleTimerInterrupt(void);
void Link_HandOverTransfers(u8 players);
void Serial_SendIdle(void);

#endif /* GUARD_LINK_SERIAL_H */
