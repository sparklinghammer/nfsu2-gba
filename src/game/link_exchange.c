/* rom:0x133FF8..0x1358DC -- the rest of the link library: one record
 * exchanged each frame between two consoles, the packets built and checked,
 * the serial and timer interrupts.
 *
 * Built without optimisation like link_serial.c (src/cflags.csv); the
 * structures are include/link_serial.h's. Each frame the game hands a
 * record to Link_SendRecord, which numbers it, keeps the last three sent and
 * runs Link_ExchangeRecords: the exchange waits for the serial interrupt, takes the
 * packets that arrived (Link_TakePackets), compares every player's newest
 * record number with its own and sends again, from the three it keeps,
 * whatever a player lacks. A packet (24 bytes) carries the record and a
 * checksum that makes its ten halfwords sum to -13; the interrupt sends one
 * halfword and receives one from each console per transfer, and the
 * console with id 0, the parent, starts each transfer.
 *
 * Link_StepPhases steps the link's phases once a frame and answers a word of
 * state bits, as Link_ExchangeRecords does at the end of an exchange. Readings by
 * the code; what the game does with the answers is read in link_lobby.c
 * and link_play.c. The names (Link_ for the exchange, Serial_ for the
 * port) were given in the two-hundred-and-sixty-fourth batch from these
 * readings.
 *
 * Shapes kept only to match, beyond the -O0 build: four locals that are
 * never used (the library declares them), Link_LeadExchange declared to return
 * an int it never sets, Link_StepPhases's copy of the serial registers made
 * twelve bytes long, and the 64-bit copy of SIOMULTI0-3. */
#include "global.h"
#include "link_serial.h"
#include "link_exchange.h"

#define HISTORY_SIZE        3
#define EXCHANGE_FRAMES     60
#define LAST_HALFWORD       9       /* a packet's tenth halfword, its last summed */
#define PACKET_HALFWORDS    10
#define TIMER_ON            0xC0    /* TM2CNT_H: the timer started, with its interrupt */
#define INDEX_END           11      /* both indices stop there */
#define SEND_IDLE           12      /* sendIndex before the first packet */
#define CLOCKS_TRANSFERS    8       /* SerialBuffer.parent, as the answer's bit 7 is read from it */
#define CHECKSUM_TOTAL      (-13)

/* rom:0x133FF8 -- this console leads the exchange, with count players. */
s32 Link_LeadExchange(u16 count) /* matching: declared to return an int it never sets */
{
    gLinkStatus.flags |= SERIAL_LEADS;
    gLinkStatus.playerCount = count;
}

/* rom:0x134044 -- where player id stands: 0 when its newest record is the
 * one before this console's next, 1 when it is level or ahead, 2 when it is
 * further behind (noting how far back to send again). */
s32 Link_GetPlayerStanding(s32 id)
{
    struct SerialRecord *player = &gLinkPlayers[id];
    s16 ahead = player->sequence - gLinkStatus.sequence;

    if (ahead == -1)
        return 0;
    else if (ahead < -1)
    {
        s16 room = gLinkStatus.rewind - gLinkStatus.firstSequence - 1;

        if (ahead < room)
            gLinkStatus.rewind = player->sequence;
        return 2;
    }
    return 1;
}

/* rom:0x1340E8 -- one exchange: until every player holds this console's
 * records, wait for the serial interrupt, take the packets that came, and
 * send an idle frame or a record again from the three kept. Answers 0 when
 * the link has failed or a leaving player's last record is reached, else
 * the packet bits: +0x004 in bits 0-6, bit 7 on the parent, +0x002 from bit
 * 8, bit 12 an error, bit 15 once +0x00D has counted to 8. */
u32 Link_ExchangeRecords(void)
{
    u32 unused;                 /* matching: never used */
    s32 sent;
    u32 i;

    gLinkStatus.timer = EXCHANGE_FRAMES;
    gLinkStatus.firstSequence = gLinkStatus.sequence;
    gSerialBuffer->idleFrames = 0;
    do
    {
        Serial_WaitFlag();
        gSerialBuffer->sendIndex = -1;
        Link_TakePackets(gLinkPlayers);
        for (i = 0; i < gLinkStatus.playerCount; i++)
        {
            struct SerialRecord *player = &gLinkPlayers[i];

            if (player->flags & 0x80)
            {
                u16 last = player->sequence + 10;

                if (last < gLinkStatus.lastSequence || gLinkStatus.lastSequence == 0)
                    gLinkStatus.lastSequence = last;
            }
        }
        sent = 0;
        {
            u32 answers = 0;

            gLinkStatus.rewind = gLinkStatus.sequence;
            for (i = 0; i < gLinkStatus.playerCount; i++)
                answers |= Link_GetPlayerStanding(i);
            gSerialBuffer->results |= answers;
            if (answers & 1)
            {
                Serial_SendIdle();
                if (gSerialBuffer->idleFrames == 0)
                    gSerialBuffer->idleRuns++;
                gSerialBuffer->idleFrames++;
                sent = 1;
            }
            else if (answers & 2)
            {
                gLinkStatus.sequence = gLinkStatus.rewind;
                gSerialBuffer->rewinds++;
            }
            if (gLinkStatus.firstSequence != gLinkStatus.sequence)
            {
                u16 back = gLinkStatus.firstSequence - gLinkStatus.sequence - 1;

                gOutgoingRecord = gSentRecords[back];
                gLinkStatus.sequence++;
                Link_BuildPacket(&gOutgoingRecord, 0);
                Serial_SendIdle();
                gSerialBuffer->idleFrames++;
                sent = 1;
            }
        }
        Link_CheckTimeout();
    } while (sent && !(gLinkStatus.flags & SERIAL_ERROR));

    if ((gLinkStatus.lastSequence != 0 && gLinkStatus.sequence == gLinkStatus.lastSequence)
     || (gLinkStatus.flags & SERIAL_ERROR))
    {
        Serial_Stop();
        gLinkStatus.flags &= SERIAL_ERROR;
        return 0;
    }
    gOutgoingRecord = gNewestRecord;
    Link_BuildPacket(&gOutgoingRecord, 0);
    Serial_SendIdle();
    Link_WaitSending();
    gSentRecords[2] = gSentRecords[1];
    gSentRecords[1] = gSentRecords[0];
    gSentRecords[0] = gOutgoingRecord;
    return gSerialBuffer->received
         | (gSerialBuffer->parent == CLOCKS_TRANSFERS ? 0x80 : 0)
         | (gSerialBuffer->seen << 8)
         | (gSerialBuffer->error ? 0x1000 : 0)
         | (gSerialBuffer->phaseFrames >> 3 << 15);
}

/* rom:0x13453C -- this frame's record sent: numbered, the first one also
 * filling the three kept and handing the transfers to the timer handler
 * (Link_HandOverTransfers); the exchange's answer goes to the status's +0x10. */
s32 Link_SendRecord(struct SerialRecord *record)
{
    gNewestRecord = *record;
    gNewestRecord.sequence = gLinkStatus.sequence;
    if (!(gLinkStatus.flags & SERIAL_STARTED))
    {
        gSentRecords[0] = gNewestRecord;
        gSentRecords[1] = gNewestRecord;
        gSentRecords[2] = gNewestRecord;
        Link_HandOverTransfers(gLinkStatus.playerCount);
        gLinkStatus.sequence = 1;
        gNewestRecord.sequence = gLinkStatus.sequence;
        gLinkStatus.flags |= SERIAL_STARTED;
    }
    gLinkStatus.exchange = Link_ExchangeRecords();
    gLinkStatus.sequence++;
    return 0;
}

/* rom:0x134634 -- record sent again each frame while the session is open
 * and this console leads it, then the library's state cleared. */
s32 Link_FlushRecord(struct SerialRecord *record)
{
    while ((gLinkStatus.flags & SERIAL_OPEN) && (gLinkStatus.flags & SERIAL_LEADS))
        Link_SendRecord(record);
    Link_ClearState();
    return 0;
}

/* rom:0x134688 -- 1, with the state cleared, after an error; 0 otherwise. */
s32 Link_ClearError(void)
{
    if (gLinkStatus.flags & SERIAL_ERROR)
    {
        Link_ClearState();
        return 1;
    }
    return 0;
}

/* rom:0x1346B8 -- a frame taken from the exchange's timer. */
void Link_CountDownTimer(void)
{
    gLinkStatus.timer--;
}

/* rom:0x1346D4 to 0x134740 -- the status's flags, one each. Nothing calls
 * them (no bl, no ARM branch and no word equal to their addresses in the
 * image): the library reads gLinkStatus.flags itself. */
s32 Link_IsHost(void)
{
    return gLinkStatus.flags & SERIAL_HOST;
}

s32 Link_IsLeading(void)
{
    return gLinkStatus.flags & SERIAL_LEADS;
}

s32 Link_IsOpen(void)
{
    return gLinkStatus.flags & SERIAL_OPEN;
}

s32 Link_IsStarted(void)
{
    return gLinkStatus.flags & SERIAL_STARTED;
}

/* The name of the SDK's link library, whose own file starts here. */
const char sLinkLibraryTag[32] = "MultiSioSync4Sio32Load010918";

/* rom:0x134764 -- the serial port started in multi-player mode: the buffer
 * cleared and its packets laid out, the serial interrupt handled by
 * Serial_HandleInterrupt, the phase set to -1. */
void Serial_StartMultiPlayer(s32 joined)
{
    u32 unused;                 /* matching: never used */

    REG_IME = 0;
    REG_IE &= ~(INTR_SERIAL | INTR_TIMER2);
    REG_IME = 1;
    REG_RCNT = 0;
    REG_SIOCNT = SIO_MULTI_MODE;
    REG_SIOCNT |= 0x4003;       /* the interrupt on, 115,200 bauds */
    CPU_FILL16(0, gSerialBuffer, sizeof(struct SerialBuffer));
    gSerialBuffer->joined = joined;
    gSerialBuffer->sendIndex = SEND_IDLE;
    gSerialBuffer->receiveIndex = INDEX_END;
    gSerialBuffer->building = gSerialBuffer->packets;
    gSerialBuffer->sending = gSerialBuffer->packets + 1;
    gSerialBuffer->filling = gSerialBuffer->packets + 2;
    gSerialBuffer->spare = gSerialBuffer->packets + 4;
    gSerialBuffer->ready = gSerialBuffer->packets + 6;
    REG_IME = 0;
    REG_IE |= INTR_SERIAL;
    gInterruptHandlers.serial = Serial_HandleInterrupt;
    gSerialBuffer->phase = -1;
    REG_IME = 1;
}

/* rom:0x13488C -- +0x00B set on the parent. */
void Link_MarkParent(void)
{
    if (gSerialBuffer->parent != 0)
        gSerialBuffer->parentMarked = 1;
}

/* rom:0x1348BC -- the serial port stopped: its interrupt and timer 2's off
 * and acknowledged, the timer stopped. */
void Serial_Stop(void)
{
    REG_IME = 0;
    REG_IE &= ~(INTR_SERIAL | INTR_TIMER2);
    REG_IME = 1;
    REG_SIOCNT = SIO_MULTI_MODE | 3;
    REG_TM2CNT = 0;
    REG_IF = INTR_SERIAL | INTR_TIMER2;
    gSerialBuffer->parentMarked = 0;
}

/* rom:0x134924 -- the link's phases stepped once a frame. In phase 0 the
 * console with id 0 waits for every console to be ready (SD) and becomes
 * the parent: timer 2 then starts the transfers instead of the serial
 * interrupt. Phase 1 counts eight frames once the players have joined;
 * phase 2 (and 1) takes the packets into records. Answers the packet bits,
 * as Link_ExchangeRecords does, with bit 13 when this console's id is 2 or 3. */
u32 Link_StepPhases(struct SerialRecord *records)
{
    struct SioMulti sio;        /* matching: twelve bytes, of which four are copied */

    memcpy(&sio, &REG_SIO, 4);  /* SIOCNT and SIOMLT_SEND */
    switch (gSerialBuffer->phase)
    {
    case -1:
        sio.id = 0;
        sio.error = 0;
        gSerialBuffer->phase = 0;
        /* fall through */
    case 0:
        if (sio.id == 0)
        {
            if (!sio.sd || sio.start)
                break;
            if (!sio.si && gSerialBuffer->sendIndex == SEND_IDLE)
            {
                REG_IME = 0;
                REG_IE &= ~INTR_SERIAL;
                REG_IE |= INTR_TIMER2;
                REG_IME = 1;
                REG_SIO.irq = 0;
                REG_TM2CNT = 0;
                REG_IF = INTR_SERIAL | INTR_TIMER2;
                gSerialBuffer->parent = CLOCKS_TRANSFERS;
            }
        }
        gSerialBuffer->phase = 1;
        /* fall through */
    case 1:
        if (gSerialBuffer->joined != 0 && gSerialBuffer->inSync == 0)
        {
            if (gSerialBuffer->phaseFrames < 8)
                gSerialBuffer->phaseFrames++;
            else
                gSerialBuffer->phase = 2;
        }
        /* fall through */
    case 2:
        Link_TakePackets(records);
        break;
    }
    gSerialBuffer->packetCount++;
    return gSerialBuffer->received
         | (gSerialBuffer->allArrived << 4)
         | (gSerialBuffer->moreBit << 5)
         | (gSerialBuffer->inSync << 6)
         | (gSerialBuffer->parent == CLOCKS_TRANSFERS ? 0x80 : 0)
         | (gSerialBuffer->joined << 8)
         | (gSerialBuffer->error ? 0x1000 : 0)
         | (sio.id > 1 ? 0x2000 : 0)
         | (gSerialBuffer->phaseFrames >> 3 << 15);
}

/* rom:0x134BB4 -- record put in the packet being built, with its number,
 * its check bits and the checksum that makes its halfwords sum to -13. */
void Link_BuildPacket(struct SerialRecord *record, s32 more)
{
    u32 sum;
    u32 i;

    sum = 0;
    gSerialBuffer->building->more = more;
    gSerialBuffer->building->sync = gSerialBuffer->inSync;
    gSerialBuffer->building->number = gSerialBuffer->packetCount;
    gSerialBuffer->building->check = gSerialBuffer->seen ^ gSerialBuffer->received;
    gSerialBuffer->building->checksum = 0;
    CPU_COPY32(record, &gSerialBuffer->building->record, sizeof(struct SerialRecord));
    for (i = 0; i < PACKET_HALFWORDS; i++)
        sum += ((u16 *)gSerialBuffer->building)[i];
    gSerialBuffer->building->checksum = ~sum - 12;
    gSerialBuffer->packetReady = 1;
}

/* rom:0x134CF0 -- the packets that arrived taken: the receiving pair made
 * ready, each packet whose checksum holds copied into records (the
 * player's slot) and marked in +0x004, the packets cleared. On the parent
 * the players are in sync once their bits agree; a child takes the sync
 * bit from the packet. Answers +0x004. */
s32 Link_TakePackets(struct SerialRecord *records)
{
    s32 sum;
    s32 unused = 0;             /* matching: set and never read */
    u8 arrived;
    struct SerialPacket *packet;
    s32 i;
    u32 j;

    REG_IME = 0;
    if (gSerialBuffer->timerMode != 0)
        gSerialBuffer->ready = gSerialBuffer->filling;
    else
    {
        packet = gSerialBuffer->ready;
        gSerialBuffer->ready = gSerialBuffer->spare;
        gSerialBuffer->spare = packet;
    }
    arrived = gSerialBuffer->packetArrived;
    gSerialBuffer->packetArrived = 0;
    REG_IME = 1;
    gSerialBuffer->received = 0;
    gSerialBuffer->inSync = 0;
    if (arrived)
    {
        for (i = 1; i >= 0; i--)
        {
            packet = &gSerialBuffer->ready[i];
            sum = 0;
            for (j = 0; j < PACKET_HALFWORDS; j++)
                sum += ((u16 *)packet)[j];
            if ((s16)sum == CHECKSUM_TOTAL)
            {
                gSerialBuffer->received |= 1 << i;
                gSerialBuffer->syncReplies |= packet->syncReply << i;
                CPU_COPY32(&packet->record, &records[i], sizeof(struct SerialRecord));
            }
            CPU_FILL16(0, &packet->record, sizeof(struct SerialRecord));
        }
    }
    gSerialBuffer->seen |= gSerialBuffer->received;
    gSerialBuffer->joined |= gSerialBuffer->seen;
    if (gSerialBuffer->received & 1)
    {
        if (gSerialBuffer->parent == CLOCKS_TRANSFERS)
        {
            if ((gSerialBuffer->received & 3) && gSerialBuffer->received == gSerialBuffer->joined)
                gSerialBuffer->allArrived = 1;
            if ((gSerialBuffer->syncReplies & 0xE) == (gSerialBuffer->joined & 0xE))
                gSerialBuffer->inSync = 1;
        }
        else
            gSerialBuffer->inSync = packet->sync;
        gSerialBuffer->moreBit = packet->more;
    }
    return gSerialBuffer->received;
}

/* rom:0x134FB0 -- the frame's transfer started. The parent swaps in the
 * packet that came and the one built, and starts sending (SIO_IDLE first,
 * timer 2 on); a child raises the serial flag for the BIOS's IntrWait if no
 * interrupt came this frame. */
void Link_StartTransfer(void)
{
    struct SerialPacket *swap;

    if (gSerialBuffer->parent != 0)
    {
        if (gSerialBuffer->phase > 0 && gSerialBuffer->parentMarked != 0)
        {
            gSerialBuffer->receiveIndex = -1;
            swap = gSerialBuffer->spare;
            gSerialBuffer->spare = gSerialBuffer->filling;
            gSerialBuffer->filling = swap;
            if (gSerialBuffer->packetReady != 0)
            {
                swap = gSerialBuffer->sending;
                gSerialBuffer->sending = gSerialBuffer->building;
                gSerialBuffer->building = swap;
                gSerialBuffer->packetReady = 0;
                gSerialBuffer->sendIndex = 0;
            }
            gSerialBuffer->error = REG_SIO.error;
            REG_SIO.send = SIO_IDLE;
            REG_SIOCNT |= SIO_START;
            REG_TM2CNT_H = TIMER_ON;    /* timer 2 on, with its interrupt */
        }
    }
    else
    {
        if (gSerialBuffer->interrupted == 0)
        {
            REG_IME = 0;
            INTR_CHECK |= INTR_SERIAL;
            REG_IME = 1;
        }
        gSerialBuffer->interrupted = 0;
    }
}

/* rom:0x1350D8 -- the serial interrupt (Serial_StartMultiPlayer installs it). A
 * transfer brings one halfword from each console: SIO_IDLE from the parent
 * after ten starts a new packet; the next halfword of the packet being
 * sent goes out, the two received are stored at the receive index, and the
 * tenth marks the packet arrived. The parent starts the next transfer. */
void Serial_HandleInterrupt(void)
{
    u16 received[4];
    struct SerialPacket *swap;
    s32 i;
    u32 unused;                 /* matching: never used */

    *(u64 *)received = *(u64 *)&REG_SIOMULTI;   /* matching: SIOMULTI0-3 in one copy */
    gSerialBuffer->error = REG_SIO.error;
    if (received[0] == SIO_IDLE && gSerialBuffer->receiveIndex > LAST_HALFWORD)
    {
        gSerialBuffer->receiveIndex = -1;
        swap = gSerialBuffer->spare;
        gSerialBuffer->spare = gSerialBuffer->filling;
        gSerialBuffer->filling = swap;
        if (gSerialBuffer->packetReady != 0)
        {
            swap = gSerialBuffer->sending;
            gSerialBuffer->sending = gSerialBuffer->building;
            gSerialBuffer->building = swap;
            gSerialBuffer->packetReady = 0;
            gSerialBuffer->sendIndex = 0;
        }
        REG_IME = 0;
        INTR_CHECK |= INTR_SERIAL;
        REG_IME = 1;
    }
    if (gSerialBuffer->sendIndex < PACKET_HALFWORDS)
        REG_SIO.send = ((u16 *)gSerialBuffer->sending)[gSerialBuffer->sendIndex];
    if (gSerialBuffer->sendIndex < INDEX_END)
        gSerialBuffer->sendIndex++;
    if (gSerialBuffer->receiveIndex < 0)
        goto stored;            /* matching: an if around the store puts the pool after it */
    for (i = 0; i < 2; i++)
        ((u16 *)&gSerialBuffer->filling[i])[gSerialBuffer->receiveIndex] = received[i];
    if (gSerialBuffer->receiveIndex == LAST_HALFWORD)
        gSerialBuffer->packetArrived = 1;
stored:
    if (gSerialBuffer->receiveIndex < INDEX_END)
        gSerialBuffer->receiveIndex++;
    if (gSerialBuffer->receiveIndex > gHighestReceived)
        gHighestReceived = gSerialBuffer->receiveIndex;
    if (gSerialBuffer->parent != 0)
        REG_TM2CNT_H = 0;
    if (gSerialBuffer->sendIndex < INDEX_END && gSerialBuffer->parent != 0)
    {
        REG_SIOCNT |= SIO_START;
        REG_TM2CNT_H = TIMER_ON;
    }
    gSerialBuffer->interrupted = 1;
}

/* rom:0x135308 -- the players in a mask of answers: its set bits counted
 * from bit 0, or 0 when a set bit comes after a clear one. */
s32 Link_CountPlayers(register u32 mask)
{
    s32 count = 0;
    s32 gaps = 0;
    u32 i;

    for (i = 0; i < 32; i++)
    {
        if (mask & 1)
        {
            count++;
            if (gaps != 0)
                return 0;
        }
        else
            gaps++;
        mask >>= 1;
    }
    return count;
}

/* rom:0x135360 -- the serial flag waited for in the BIOS's IntrWait flags
 * (or an error), taken off and counted. */
void Serial_WaitFlag(void)
{
    while (!(INTR_CHECK & INTR_SERIAL))
    {
        if (Link_CheckTimeout())
            return;
    }
    REG_IME = 0;
    INTR_CHECK &= ~INTR_SERIAL;
    REG_IME = 1;
    gSerialWaits++;
}

/* rom:0x1353CC -- wait for the timer handler to start sending (or an error). */
void Link_WaitSending(void)
{
    while (gSerialBuffer->busy == 0)
    {
        if (Link_CheckTimeout())
            return;
    }
}

/* rom:0x1353F8 -- 1 when every player sent SIO_IDLE. */
s32 Link_AreAllIdle(register u16 *data)
{
    s32 i;

    for (i = 0; i < gSerialBuffer->playerCount; i++)
    {
        if (data[i] != SIO_IDLE)
            return 0;
    }
    return 1;
}

/* rom:0x13544C -- the interrupt handler Link_HandOverTransfers installs. A packet
 * starts only once every player is idle; it then goes out a halfword at a
 * time, SIO_FILLER after it, while the halfwords received are stored as in
 * Serial_HandleInterrupt. After the eleventh the serial flag is raised for IntrWait. */
void Link_HandleTimerInterrupt(void)
{
    u16 received[4];
    struct SerialPacket *swap;
    s32 i;
    u32 unused;                 /* matching: never used */
    vu16 *palette = (vu16 *)0x05000000; /* matching: never used; a debugging colour, perhaps */

    *(u64 *)received = *(u64 *)&REG_SIOMULTI;   /* matching: SIOMULTI0-3 in one copy */
    gSerialBuffer->error = REG_SIO.error;
    if (gSerialBuffer->sendIndex < 0)
    {
        if (Link_AreAllIdle(received))
        {
            gSerialBuffer->receiveIndex = -1;
            swap = gSerialBuffer->spare;
            gSerialBuffer->spare = gSerialBuffer->filling;
            gSerialBuffer->filling = swap;
            if (gSerialBuffer->packetReady != 0)
            {
                swap = gSerialBuffer->sending;
                gSerialBuffer->sending = gSerialBuffer->building;
                gSerialBuffer->building = swap;
                gSerialBuffer->packetReady = 0;
            }
            gSerialBuffer->busy = 1;
            gSerialBuffer->sendIndex = 1;
            REG_SIO.send = ((u16 *)gSerialBuffer->sending)[0];
        }
        else
            REG_SIO.send = SIO_IDLE;
    }
    else
    {
        if (gSerialBuffer->sendIndex < INDEX_END)
        {
            if (gSerialBuffer->sendIndex < PACKET_HALFWORDS)
                REG_SIO.send = ((u16 *)gSerialBuffer->sending)[gSerialBuffer->sendIndex];
            else
                REG_SIO.send = SIO_FILLER;
            gSerialBuffer->sendIndex++;
        }
        else
            REG_SIO.send = SIO_FILLER;
    }
    if (gSerialBuffer->receiveIndex >= 0)
    {
        for (i = 0; i < 2; i++)
            ((u16 *)&gSerialBuffer->filling[i])[gSerialBuffer->receiveIndex] = received[i];
        if (gSerialBuffer->receiveIndex == LAST_HALFWORD)
            gSerialBuffer->packetArrived = 1;
    }
    if (gSerialBuffer->receiveIndex < INDEX_END)
        gSerialBuffer->receiveIndex++;
    REG_TM2CNT_H = 0;
    if (gSerialBuffer->sendIndex < INDEX_END)
    {
        if (gSerialBuffer->parent != 0)
        {
            REG_SIOCNT |= SIO_START;
            REG_TM2CNT_H = TIMER_ON;
        }
    }
    else
    {
        REG_IME = 0;
        INTR_CHECK |= INTR_SERIAL;
        REG_IME = 1;
        gSerialBuffer->busy = 0;
    }
}

/* rom:0x1356FC -- the transfers handed to Link_HandleTimerInterrupt for players
 * consoles: the interrupt raised once, the port restarted, and on the
 * parent timer 2 instead of the serial interrupt. */
void Link_HandOverTransfers(u8 players)
{
    REG_IME = 0;
    gSerialBuffer->sendIndex = SEND_IDLE;
    gSerialBuffer->receiveIndex = -1;
    gSerialBuffer->playerCount = players;
    gSerialBuffer->packetArrived = 1;
    gSerialBuffer->timerMode = 1;
    INTR_CHECK |= INTR_SERIAL;
    gInterruptHandlers.serial = Link_HandleTimerInterrupt;
    REG_RCNT = 0;
    REG_SIOCNT = SIO_MULTI_MODE;
    REG_SIOCNT |= 0x4003;       /* the interrupt on, 115,200 bauds */
    REG_IF = INTR_SERIAL | INTR_TIMER2;
    if (gSerialBuffer->parent != 0)
    {
        REG_IE &= ~INTR_SERIAL;
        REG_IE |= INTR_TIMER2;
        REG_SIO.irq = 0;
        REG_TM2CNT = 0;
    }
    REG_IME = 1;
}

/* rom:0x13582C -- an idle halfword sent: the parent starts the transfer,
 * a child waits for the serial interrupt. */
void Serial_SendIdle(void)
{
    if (gSerialBuffer->parent != 0)
    {
        gSerialBuffer->error = REG_SIO.error;
        REG_SIO.send = SIO_IDLE;
        REG_SIOCNT |= SIO_START;
        REG_TM2CNT_H = TIMER_ON;
    }
    else
    {
        REG_SIO.send = SIO_IDLE;
        REG_IME = 0;
        REG_IE |= INTR_SERIAL;
        REG_IME = 1;
    }
}
