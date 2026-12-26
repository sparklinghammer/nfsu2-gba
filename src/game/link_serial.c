/* rom:0x133AF0..0x133FF8 -- the link library's first routines: the game's
 * frame limiter, the library's state cleared, the serial port stopped, a
 * session opened in multi-player mode, and the connection step that finds
 * the players.
 *
 * The link library (the serial layer, 0x08133AF0 to Eeprom_Configure
 * (0x081358DC), which names itself by the string MultiSioSync4Sio32Load010918
 * at rom:0x756DE0) is built without optimisation: every function keeps a
 * frame in r7 and every value goes through memory, so it is compiled with -O0
 * (src/cflags.csv). It writes its status (gLinkStatus, 0x03006550, 28 bytes;
 * link.h's LinkStatus as the game reads it) through sixteen-bit bit fields,
 * which is why a store reads the halfword, clears it whole and puts the new
 * value in; include/link_serial.h describes its memory, and link_exchange.c
 * holds the rest of the library.
 *
 * Link_ClearState clears the status, the two players' records (gLinkPlayers, 0x03006530,
 * 32 bytes) and the buffer that gSerialBuffer (0x030065C0) points to (264 bytes) with
 * the BIOS's CpuSet, then stops the port (Serial_Stop). Serial_CloseMulti puts the port
 * back to general use (RCNT 0) with SIOCNT in multi-player mode; Serial_OpenMulti sets
 * multi-player mode, clears the state, marks a session open and starts the port
 * (Serial_StartMultiPlayer). Link_CheckTimeout notes an error once the status's timer
 * has run out. Link_ConnectRound is one round of the connection, run each frame until it
 * answers 0. Main_LimitFrameRate, before these, sleeps in the BIOS's Halt until the
 * interrupt handler has run the frames asked for (specs/NFSU2_AUDIO.md, "Where the audio
 * frame actually runs"); the Halt is a swi 2 written in the function, as the SDK's
 * SystemCall macro writes it. */
#include "global.h"
#include "link_serial.h"
#include "link_exchange.h"
#include "game_state.h"

#define PLAYERS_BYTES   0x20
#define HANDLER_RAN     1

/* The BIOS's Halt (SWI 2): the CPU sleeps until an interrupt. */
#define Halt()          asm volatile ("swi 0x2")

/* rom:0x133AF0 -- the game's frame limiter: sleep until the handler has run
 * more than frames times since the last call, then start counting again. */
void Main_LimitFrameRate(u16 frames)
{
    do
    {
        gFrameFlags &= ~HANDLER_RAN;
        while (1)   /* matching: while (1), not for (;;): its exit test leaves a dead branch */
        {
            Halt();
            if (gFrameFlags & HANDLER_RAN)
                break;
        }
    } while (frames >= gAudioTick);
    gAudioTick = 0;
}

/* rom:0x133B5C -- 1, with the error bit set, once the timer has run out;
 * 0 otherwise. */
s32 Link_CheckTimeout(void)
{
    if (gLinkStatus.timer < 0)
    {
        gLinkStatus.flags |= SERIAL_ERROR;
        return 1;
    }
    return 0;
}

/* rom:0x133B98 -- the library's state cleared. */
void Link_ClearState(void)
{
    CPU_FILL16(0, &gLinkStatus, sizeof(gLinkStatus));
    CPU_FILL16(0, gLinkPlayers, PLAYERS_BYTES);
    CPU_FILL16(0, gSerialBuffer, sizeof(struct SerialBuffer));
    Serial_Stop();
}

/* rom:0x133BF4 -- the serial port back to general use. */
void Serial_CloseMulti(void)
{
    REG_RCNT = 0;
    REG_SIOCNT = SIO_MULTI_MODE;
}

/* rom:0x133C18 -- a session opened in multi-player mode; 0. */
s32 Serial_OpenMulti(void)
{
    REG_SIOCNT = SIO_MULTI_MODE;
    Link_ClearState();
    gLinkStatus.flags = SERIAL_OPEN;
    Serial_StartMultiPlayer(0);
    return 0;
}

#define CONNECT_KIND        2
#define CONNECT_TAG         25
#define CONNECT_ROLE        1
#define STEADY_FRAMES       30

/* rom:0x133C58 -- one round of the connection. This console's record goes
 * out marked with a kind of 2 and a tag of 25. Unless the last round was
 * answered (bit 8 of the status's exchange word) by a child (bit 7 clear),
 * the round waits two frames and starts a transfer; otherwise it waits for
 * the serial interrupt, reopening the session if 21 frames pass. It then
 * reads who answered (Link_StepPhases), this console's id from SIOCNT and the
 * players counted from the answer bits, and keeps that count only when
 * every player's record carries the same marks and a role of 1 and this
 * console's own bit is among them. The same count of two or more for more
 * than 30 rounds opens the session: the console with id 0 becomes the host
 * and the answer is 0. Otherwise 2, the session reopened now and then. */
s32 Link_ConnectRound(struct SerialRecord *self)
{
    u32 i;
    u16 count;
    struct SerialRecord *record;

    gNewestRecord = *self;
    gNewestRecord.kind = CONNECT_KIND;
    gNewestRecord.tag = CONNECT_TAG;
    gOutgoingRecord = gNewestRecord;
    Link_BuildPacket(&gOutgoingRecord, 0);
    self->sequence = 0;
    gLinkStatus.sequence = 0;
    if (!(gLinkStatus.exchange & 0x100) || (gLinkStatus.exchange & 0x80))
    {
        Main_LimitFrameRate(2);
        Link_StartTransfer();
        gLinkStatus.timer = 10;
        gLinkStatus.retries++;
    }
    else
    {
        gLinkStatus.timer = 21;
        while (!(INTR_CHECK & INTR_SERIAL))
        {
            if (gLinkStatus.timer < 0)
            {
                Link_ClearState();
                Serial_OpenMulti();
                break;
            }
        }
        INTR_CHECK &= ~INTR_SERIAL;
    }
    if (gLinkStatus.timer < 0)
        gLinkStatus.exchange = 0;
    else
        gLinkStatus.exchange = Link_StepPhases(gLinkPlayers);
    Link_MarkParent();
    count = 0;
    gLinkStatus.playerCount = 0;
    if (gLinkStatus.exchange & 0x100)
    {
        gLinkStatus.flags &= ~SERIAL_HOST;
        gLinkStatus.id = REG_SIO.id;
        if (((gLinkStatus.exchange & 0xF00) >> 8) == (gLinkStatus.exchange & 0xF))
            count = Link_CountPlayers(gLinkStatus.exchange & 0xF);
        if (gLinkStatus.exchange & 0x1000)
            count = 0;
        for (i = 0; i < count; i++)
        {
            record = &gLinkPlayers[i];
            if (record->role != CONNECT_ROLE || record->kind != CONNECT_KIND
                || record->tag != CONNECT_TAG)
                count = 0;
        }
        /* matching: % 16 rather than & 0xF, which fold() would turn into a shift of the
         * answer bits */
        if (!(gLinkStatus.exchange & ((1u << gLinkStatus.id) % 16)))
            count = 0;
        if (count == gLinkStatus.lastCount)
        {
            gLinkStatus.stable++;
            if (count > 1)
            {
                if (gLinkStatus.stable > STEADY_FRAMES)
                {
                    if (gLinkStatus.id == 0)
                        gLinkStatus.flags |= SERIAL_HOST;
                    gLinkStatus.playerCount = count;
                    return 0;
                }
            }
            else if (gSerialBuffer->phase > 1)
            {
                Link_ClearState();
                Serial_OpenMulti();
            }
        }
        else
        {
            if (gSerialBuffer->phase > 1)
            {
                Link_ClearState();
                Serial_OpenMulti();
            }
            gLinkStatus.stable = 0;
        }
        gLinkStatus.lastCount = count;
    }
    else
    {
        if (!(gLinkStatus.retries & 0x1F))
        {
            Link_ClearState();
            Serial_OpenMulti();
        }
        gLinkStatus.lastCount = 0;
    }
    return 2;
}
