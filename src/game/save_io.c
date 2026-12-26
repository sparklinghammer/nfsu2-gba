/* rom:0x10F808..0x10FB14 -- the save read from and written to the
 * cartridge's 4-kbit EEPROM: 504 bytes in 63 blocks of eight, a sum at
 * +0x1F4 (the bytes before it plus 0xBADDC0DE), the sound muted and the
 * interrupts that would disturb the EEPROM's timing off meanwhile. Readings
 * by the code and by specs/NFSU2_SAVE_FORMAT.md (Save_Pack's and
 * Save_Parse's layout). Other files declare Save_Write as returning
 * nothing; it answers whether the writing went through. */
#include "global.h"
#include "link_serial.h"
#include "career.h"
#include "memory.h"
#include "save.h"
#include "sound.h"
#include "sound_driver.h"
#include "gba_registers.h"

extern s32 gSaving;                         /* set while the save is written */

void VBlankIntrWait(void);

#define SAVE_BYTES          0x1F8
#define SAVE_BLOCKS         63              /* of 8 bytes */
#define EEPROM_FAILED       0x8000
#define IE_DURING_SAVE      0xFF5A          /* the vertical and horizontal blanks, the line and the
                                               serial interrupts off */
#define SETTLE_FRAMES       30

extern struct
{
    u8 flag:1;                                  /* save byte 0, bit 0 (new_game.c) */
} gSaveLoaderFlag;

#define READ_TRIES          50

/* rom:0x10F808 -- the save read from the EEPROM, eight bytes a block, each
 * block tried up to fifty times until it reads back clean, with the same
 * interrupts off as for writing. When it read and its sum (the bytes before
 * +0x1F4, plus 0xBADDC0DE) is the one kept at +0x1F4, the profile is parsed
 * from it (Save_Parse) and the context's saveLoaded set. Otherwise a new profile
 * is made (Profile_Reset, each car's slot 6 from its table) and written.
 * Answers whether a save was read. */
bool32 Save_Load(void)
{
    void (*serial)(void) = gInterruptHandlers.serial;
    s32 music = gMusicPlaying;
    u8 *block = Memory_AllocateBlock(SAVE_BYTES);
    u8 *data;
    u32 enabled;
    u16 status;
    u8 i;
    u8 try;

    gSaving = 1;
    Sound_Mute();
    enabled = REG_IE;
    REG_IME = 0;
    REG_IE = enabled & IE_DURING_SAVE;
    REG_IME = 1;
    Eeprom_Configure(EEPROM_4KBIT);
    status = 0;
    data = block;
    for (i = 0; i < SAVE_BLOCKS; i++)
    {
        for (try = 0; try < READ_TRIES; try++)
        {
            Eeprom_ReadBlock(i, (u16 *)data);
            status = Eeprom_ReadStatus(i, (u16 *)data);
            if (status == 0)
                break;
        }
        data += 8;
        if (status & EEPROM_FAILED)
        {
            REG_WAITCNT = WAITCNT_GAME;
            break;
        }
    }
    REG_IME = 0;
    REG_IE = enabled;
    REG_WAITCNT = WAITCNT_GAME;
    gInterruptHandlers.serial = serial;
    REG_IME = 1;
    gSaving = 0;
    Sound_Start();
    Music_Request(music);
    if (!(status & EEPROM_FAILED))
    {
        u32 sum = 0;
        u8 *byte = block;
        u16 n;

        for (n = 0; n < SUM_BYTES; n++)
            sum += *byte++;
        sum += SUM_KEY;
        if (sum == *(u32 *)(block + SUM_BYTES))
        {
            Save_Parse(block);
            gContext->saveLoaded = 1;
            Memory_Free(block);
            return TRUE;
        }
    }
    Memory_Free(block);
    gSaveLoaderFlag.flag = 0;
    gContext->saveLoaded = 0;
    Profile_Reset();
    {
        s32 car;

        for (car = 0; car < CAR_COUNT; car++)
            gCarProfiles[car].partLevels[LOOK_PAINT] = sNewProfileCarBytes[car];
    }
    Save_Write();
    return FALSE;
}

/* rom:0x10F9D4 -- the profile packed (Save_Pack) and written to the
 * EEPROM, eight bytes a block, with the sound muted and the interrupts that
 * could disturb the EEPROM's timing off; outside a mini-game's save it
 * first waits thirty frames. The interrupts, the wait states, the serial
 * handler, the sound and the music are put back after. Answers whether the
 * writing went through. */
bool32 Save_Write(void)
{
    void (*serial)(void) = gInterruptHandlers.serial;
    s32 music = gMusicPlaying;
    u8 *block = Memory_AllocateBlock(SAVE_BYTES);
    u8 *data;
    u32 enabled;
    u16 status;
    u8 i;

    if (gContext->miniGameSaving == 0)
    {
        s32 frame;

        for (frame = SETTLE_FRAMES - 1; frame >= 0; frame--)
            VBlankIntrWait();
    }
    gSaving = 1;
    Save_Pack(block);
    Sound_Mute();
    enabled = REG_IE;
    REG_IME = 0;
    REG_IE = IE_DURING_SAVE & enabled;
    REG_IME = 1;
    Eeprom_Configure(EEPROM_4KBIT);
    data = block;
    for (i = 0; i < SAVE_BLOCKS; i++)
    {
        status = Eeprom_WriteBlock(i, (u16 *)data);
        data += 8;
        if (status & EEPROM_FAILED)
        {
            REG_WAITCNT = WAITCNT_GAME;
            break;
        }
    }
    REG_IME = 0;
    REG_IE = enabled;
    REG_WAITCNT = WAITCNT_GAME;
    gInterruptHandlers.serial = serial;
    REG_IME = 1;
    gSaving = 0;
    Sound_RestartDriver();
    Music_Request(music);
    Effects_RefreshVolume();
    Music_RefreshVolume();
    Memory_Free(block);
    if (!(status & EEPROM_FAILED))
        return TRUE;
    return FALSE;
}
