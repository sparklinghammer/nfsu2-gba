/* rom:0x1358DC..0x135C60 -- Nintendo's EEPROM library, the cartridge's
 * EEPROM_V124 (its tag is in the image). The save (save_io.c) configures a
 * 4 Kbit chip and moves eight bytes a block through it.
 *
 * The chip sits on the cartridge bus at 0x0D000000 and talks one bit a
 * halfword (bit 0), by DMA 3: a request is a start pair (1, 1 to read,
 * 1, 0 to write), the block's address, most significant bit first, and for
 * a write the 64 data bits and a closing 0. A read answers four dummy bits
 * and the 64 data bits. After a write the chip holds bit 0 low until it is
 * done; the library waits for it with VCOUNT as a clock, up to 136 lines.
 * Readings by the code; the project's names are kept (Eeprom_ReadStatus
 * compares a block with the data written, it reads no status).
 *
 * Built with -O1 and without the prologue fix (src/cflags.csv), as the
 * library was: its leaves push lr. The Minish Cap decompilation
 * (zeldaret/tmc, src/eeprom.c, built with -O1) carries the same library;
 * it was read for the two buffer pointers, not copied. */
#include "global.h"
#include "save.h"
#include "gba_registers.h"

/* A chip's size: 512 bytes in 64 blocks (6 address bits), or 8 KB in
 * 1,024 blocks (14 address bits). */
struct EepromConfig
{
    u32 size;                           /* +0x00: bytes */
    u16 blocks;                         /* +0x04 */
    u16 waitState;                      /* +0x06: WAITCNT's ROM 2 bits */
    u8 addressBits;                     /* +0x08 */
};

/* The library's name. Emulators and copiers look for it to know the chip. */
const char sEepromTag[] = "EEPROM_V124";

const struct EepromConfig sEeprom4K = { 0x200, 64, 0x300, 6 };          /* 4 Kbit */
const struct EepromConfig sEeprom64K = { 0x2000, 1024, 0x300, 14 };     /* 64 Kbit */
extern const struct EepromConfig *gEepromConfig;        /* the chip configured */

#define EEPROM_PORT     ((u16 *)0x0D000000)
#define REG_EEPROM      (*(vu16 *)0x0D000000)

#define EEPROM_64KBIT       64
#define DMA_ENABLE          0x80000000
#define DMA_BUSY            0x8000
#define WAITCNT_ROM2_MASK   0xF8FF
#define BLOCK_HALFWORDS     4
#define BITS_PER_HALFWORD   16
#define READ_HALFWORDS      68          /* four dummy bits and the 64 data bits */
#define WRITE_HALFWORDS     67          /* beyond the address: start, 64 bits, end */
#define LINES_PER_FRAME     228
#define WRITE_TIMEOUT       136         /* lines, about 7.4 ms */
#define ERROR_ADDRESS       0x80FF
#define ERROR_TIMEOUT       0xC001
#define ERROR_VERIFY        0x8000
#define WRITE_TRIES         3

u16 Eeprom_ProgramBlockEx(u16 block, u16 *data, u8 waitForChip);
u16 Eeprom_ProgramBlock(u16 block, u16 *data);

/* rom:0x1358DC -- picks the chip by its size in Kbit; an unknown size takes
 * the 4 Kbit one and answers 1. */
u16 Eeprom_Configure(u16 size)
{
    u16 result = 0;

    if (size == EEPROM_4KBIT)
        gEepromConfig = &sEeprom4K;
    else if (size == EEPROM_64KBIT)
        gEepromConfig = &sEeprom64K;
    else
    {
        gEepromConfig = &sEeprom4K;
        result = 1;
    }
    return result;
}

/* rom:0x135924 -- one DMA 3 transfer of halfwords to or from the chip,
 * with the interrupts off and the chip's wait state set. */
void Eeprom_TransferDma(const u16 *source, u16 *destination, u16 halfwords)
{
    u16 ime;

    ime = REG_IME;
    REG_IME = 0;
    REG_WAITCNT = (REG_WAITCNT & WAITCNT_ROM2_MASK) | gEepromConfig->waitState;
    REG_DMA3SAD = (u32)source;
    REG_DMA3DAD = (u32)destination;
    REG_DMA3CNT = DMA_ENABLE | halfwords;
    while (REG_DMA3CNT_H & DMA_BUSY)
        ;
    REG_IME = ime;
}

/* rom:0x1359A4 -- reads one block of eight bytes, its last halfword first
 * off the wire. Answers 0x80FF for a block past the chip's end. */
u16 Eeprom_ReadBlock(u16 block, u16 *data)
{
    u16 buffer[READ_HALFWORDS];
    u16 *bit;
    u8 i;
    u8 j;
    u16 value;

    if (block >= gEepromConfig->blocks)
        return ERROR_ADDRESS;

    /* matching: the byte address stepped twice, as the library does */
    bit = (u16 *)((u8 *)buffer + ((gEepromConfig->addressBits << 1) + 1));
    bit = (u16 *)((u8 *)bit + 1);
    for (i = 0; i < gEepromConfig->addressBits; i++)
    {
        *bit-- = block;
        block >>= 1;
    }
    *bit-- = 1;
    *bit = 1;

    Eeprom_TransferDma(buffer, EEPROM_PORT, gEepromConfig->addressBits + 3);
    Eeprom_TransferDma(EEPROM_PORT, buffer, READ_HALFWORDS);

    bit = buffer + 4;
    data += BLOCK_HALFWORDS - 1;
    for (i = 0; i < BLOCK_HALFWORDS; i++)
    {
        value = 0;
        for (j = 0; j < BITS_PER_HALFWORD; j++)
        {
            value <<= 1;
            value |= *bit++ & 1;
        }
        *data-- = value;
    }
    return 0;
}

/* rom:0x135A54 -- writes one block and waits for the chip to finish. */
u16 Eeprom_ProgramBlock(u16 block, u16 *data)
{
    return Eeprom_ProgramBlockEx(block, data, TRUE);
}

/* rom:0x135A68 -- writes one block. The chip answers busy (bit 0 low)
 * until the write is done; with waitForChip the library waits for the
 * end, otherwise only for the first ready answer. Answers 0xC001 if the
 * chip never answered within 136 lines. */
u16 Eeprom_ProgramBlockEx(u16 block, u16 *data, u8 waitForChip)
{
    u16 buffer[0x52];
    u16 *bit;
    u8 i;
    u8 j;
    u16 value;
    u16 result;
    vu16 ready;
    vu16 lastLine;
    vu16 line;
    vu32 lines;

    if (block >= gEepromConfig->blocks)
        return ERROR_ADDRESS;

    /* matching: the byte address stepped twice, as in Eeprom_ReadBlock */
    bit = (u16 *)((u8 *)buffer + ((gEepromConfig->addressBits << 1) + 0x83));
    bit = (u16 *)((u8 *)bit + 1);
    *bit-- = 0;
    for (i = 0; i < BLOCK_HALFWORDS; i++)
    {
        value = *data++;
        for (j = 0; j < BITS_PER_HALFWORD; j++)
        {
            *bit-- = value;
            value >>= 1;
        }
    }
    for (i = 0; i < gEepromConfig->addressBits; i++)
    {
        *bit-- = block;
        block >>= 1;
    }
    *bit-- = 0;
    *bit = 1;

    Eeprom_TransferDma(buffer, EEPROM_PORT, gEepromConfig->addressBits + WRITE_HALFWORDS);

    result = 0;
    ready = 0;
    lastLine = REG_VCOUNT;
    lines = 0;
    for (;;)
    {
        if (ready == 0 && (REG_EEPROM & 1))
        {
            ready++;
            if (!waitForChip)
                break;
        }
        line = REG_VCOUNT;
        if (line != lastLine)
        {
            if (line > lastLine)
                lines += line - lastLine;
            else
                lines += line + (LINES_PER_FRAME - lastLine);
            if (lines > WRITE_TIMEOUT)
            {
                if (ready == 0 && !(REG_EEPROM & 1))
                    result = ERROR_TIMEOUT;
                break;
            }
            lastLine = line;
        }
    }
    return result;
}

/* rom:0x135BC8 -- reads a block back and compares it with data: 0 if they
 * agree, 0x8000 if not, 0x80FF for a block past the chip's end. */
u16 Eeprom_ReadStatus(u16 block, u16 *data)
{
    u16 result = 0;
    u16 stored[BLOCK_HALFWORDS];
    u16 *read;
    u8 i;

    if (block >= gEepromConfig->blocks)
        return ERROR_ADDRESS;

    Eeprom_ReadBlock(block, stored);
    read = stored;
    for (i = 0; i < BLOCK_HALFWORDS; i++)
    {
        if (*data++ != *read++)
        {
            result = ERROR_VERIFY;
            break;
        }
    }
    return result;
}

/* rom:0x135C20 -- writes a block and reads it back, up to three tries. */
u16 Eeprom_WriteBlock(u16 block, u16 *data)
{
    u8 i;
    u16 result;

    for (i = 0; i < WRITE_TRIES; i++)
    {
        result = Eeprom_ProgramBlock(block, data);
        if (result != 0)
            continue;
        result = Eeprom_ReadStatus(block, data);
        if (result == 0)
            break;
    }
    return result;
}
