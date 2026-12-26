/* rom:0x10EE70..0x10F808 -- the profile packed into the save image
 * (Save_Pack, before Save_Write writes it) and the save image unpacked
 * into the profile (Save_Parse, which Save_Load calls once the sum
 * agrees). Readings by the code and by specs/NFSU2_SAVE_FORMAT.md
 * (sections 3, 4 and 5at). */
#include "global.h"
#include "save.h"
#include "hud.h"
#include "race.h"

/* A car's fifteen packed bytes (save spec, sections 3 and 5at), low bits
 * first. The look takes bytes 0 to 5; bytes 6 to 8 and 10 to 12 hold
 * twenty-four 2-bit upgrade parts, byte 9 eight bonus bits, bytes 13 and 14
 * four more 2-bit fields and two bits.
 * matching: bytes 0 and 1 are one u16 unit, byte 14 u8 fields and the
 * rest u32. Save_Pack loads the record bytes it packs into bytes 0, 1 and
 * 14 with ldrb and the others with ldrsb: the container is the width the
 * s8 value is converted to. As u8 fields, bytes 0 and 1 load the mask 7
 * twice; as one u16 unit, the first mask 7 serves the next field too, as
 * in the cartridge. */
struct SaveCar
{
    u16 frontBumper:4;          /* byte 0 */
    u16 rearBumper:4;
    u16 sideSkirt:3;            /* byte 1 */
    u16 spoiler:5;
    u32 rim:5;                  /* byte 2 */
    u32 vinyl:6;                /* bytes 2-3 */
    u32 paint:6;                /* bytes 3-4 */
    u32 tint:6;                 /* byte 4 */
    u32 hoodScoop:3;            /* bytes 4-5 */
    u32 roofScoop:3;            /* byte 5 */
    u32 neon:3;
    u32 part0:2;                /* byte 6 */
    u32 part1:2;
    u32 part2:2;
    u32 part3:2;
    u32 part4:2;                /* byte 7 */
    u32 part5:2;
    u32 part6:2;
    u32 part7:2;
    u32 part8:2;                /* byte 8 */
    u32 part9:2;
    u32 part10:2;
    u32 part11:2;
    u32 bonus0:1;               /* byte 9 */
    u32 bonus1:1;
    u32 bonus2:1;
    u32 bonus3:1;
    u32 bonus4:1;
    u32 bonus5:1;
    u32 bonus6:1;
    u32 bonus7:1;
    u32 part12:2;               /* byte 10 */
    u32 part13:2;
    u32 part14:2;
    u32 part15:2;
    u32 part16:2;               /* byte 11 */
    u32 part17:2;
    u32 part18:2;
    u32 part19:2;
    u32 part20:2;               /* byte 12 */
    u32 part21:2;
    u32 part22:2;
    u32 part23:2;
    u32 extra0:2;               /* byte 13 */
    u32 extra1:2;
    u32 extra2:2;
    u32 extra3:2;
    u8 flag0:1;                 /* byte 14 */
    u8 flag1:1;
    u8 unused:6;
} __attribute__((packed));

/* The save image, 0x1F8 bytes (save spec, section 3). */
struct SaveImage
{
    struct ProfileHeader header;        /* 0x000: the context's +0x4AC, whole */
    struct SaveCar cars[CAR_COUNT];     /* 0x040 */
    u8 musicVolume:4;                   /* 0x14E */
    u8 effectsVolume:4;
    u8 flag5858:1;                      /* 0x14F: the settings byte */
    u8 flag0050:1;
    u8 noView:1;                        /* gCameraOption (0x03005594)'s value, inverted */
    u8 language:3;
    u8 actionCam:1;
    u8 unused_14F:1;
    u8 raceMusic;                       /* 0x150: the context's raceMusic (+0x730) */
    u8 transmission;                    /* 0x151 */
    u8 unknown_152[0x158 - 0x152];
    u8 records[0x1EC - 0x158];          /* 0x158: the records block (Save_FillRecords) */
    u16 best22;                         /* 0x1EC: the mini-games' best scores */
    u16 best23;
    u16 best29;
    u16 best28;
    u32 sum;                            /* 0x1F4 */
};

extern struct
{
    u8 flag:1;                                  /* save byte 0, bit 0 (new_game.c) */
} __attribute__((packed)) gSaveLoaderFlag;    /* matching: one byte, read with ldrb */

void *memcpy(void *dest, const void *src, u32 size);  /* newlib's (src/libc/memcpy.c) */

#define NAME_LENGTH         8

/* rom:0x10EE70 -- the profile packed into the save image: the loader's
 * flag and the name put back into the profile header, the header packed
 * (Save_PackHeader) and copied whole; each car's live record packed into
 * its fifteen bytes, in the order Save_Parse reads them back; the records
 * block (save_records.c's Save_PackRecords); the volumes, the settings
 * byte, two context bytes and the mini-games' four best scores; then the
 * sum of the bytes before it, plus 0xBADDC0DE. The image is reached
 * through its structure alone (block is not used again), the cars'
 * records through gCarProfiles itself, as Save_Parse writes them. */
void Save_Pack(u8 *block)
{
    struct SaveImage *image = (struct SaveImage *)block;
    u32 i;
    u32 sum;
    u8 *byte;
    u16 n;

    gContext->header.loaderFlag = gSaveLoaderFlag.flag;
    for (i = 0; i < NAME_LENGTH; i++)
        gContext->header.name[i] = gProfileName[i];
    Save_PackHeader();
    memcpy(image, &gContext->header, sizeof(struct ProfileHeader));
    for (i = 0; i < CAR_COUNT; i++)
    {
        struct SaveCar *car = &image->cars[i];

        car->frontBumper = gCarProfiles[i].partLevels[LOOK_FRONT_BUMPER];
        car->rearBumper = gCarProfiles[i].partLevels[LOOK_REAR_BUMPER];
        car->sideSkirt = gCarProfiles[i].partLevels[LOOK_SIDE_SKIRT];
        car->spoiler = gCarProfiles[i].partLevels[LOOK_SPOILER];
        car->rim = gCarProfiles[i].partLevels[LOOK_RIMS];
        car->vinyl = gCarProfiles[i].partLevels[LOOK_VINYL];
        car->paint = gCarProfiles[i].partLevels[LOOK_PAINT];
        car->tint = gCarProfiles[i].partLevels[LOOK_TINT];
        car->hoodScoop = gCarProfiles[i].partLevels[LOOK_HOOD_SCOOP];
        car->roofScoop = gCarProfiles[i].partLevels[LOOK_ROOF_SCOOP];
        car->neon = gCarProfiles[i].partLevels[LOOK_NEON];
        car->part0 = gCarProfiles[i].packageLevels[0];
        car->part1 = gCarProfiles[i].packageLevels[1];
        car->part2 = gCarProfiles[i].packageLevels[2];
        car->bonus1 = gCarProfiles[i].packageLevels[3];
        car->part3 = gCarProfiles[i].packageLevels[4];
        car->part4 = gCarProfiles[i].packageLevels[5];
        car->part5 = gCarProfiles[i].packageLevels[6];
        car->bonus0 = gCarProfiles[i].packageLevels[7];
        car->part6 = gCarProfiles[i].packageLevels[8];
        car->part7 = gCarProfiles[i].packageLevels[9];
        car->part8 = gCarProfiles[i].packageLevels[10];
        car->bonus2 = gCarProfiles[i].packageLevels[11];
        car->part9 = gCarProfiles[i].packageLevels[12];
        car->part10 = gCarProfiles[i].packageLevels[13];
        car->part11 = gCarProfiles[i].packageLevels[14];
        car->bonus3 = gCarProfiles[i].packageLevels[15];
        car->part12 = gCarProfiles[i].packageLevels[16];
        car->part13 = gCarProfiles[i].packageLevels[17];
        car->bonus4 = gCarProfiles[i].packageLevels[18];
        car->part14 = gCarProfiles[i].packageLevels[19];
        car->part15 = gCarProfiles[i].packageLevels[20];
        car->part16 = gCarProfiles[i].packageLevels[21];
        car->bonus5 = gCarProfiles[i].packageLevels[22];
        car->part17 = gCarProfiles[i].packageLevels[23];
        car->part18 = gCarProfiles[i].packageLevels[24];
        car->part19 = gCarProfiles[i].packageLevels[25];
        car->bonus6 = gCarProfiles[i].packageLevels[26];
        car->part20 = gCarProfiles[i].packageLevels[27];
        car->part21 = gCarProfiles[i].packageLevels[28];
        car->part22 = gCarProfiles[i].packageLevels[29];
        car->bonus7 = gCarProfiles[i].packageLevels[30];
        car->part23 = gCarProfiles[i].packageLevels[31];
        car->extra0 = gCarProfiles[i].packageLevels[32];
        car->extra1 = gCarProfiles[i].packageLevels[33];
        car->flag0 = gCarProfiles[i].packageLevels[34];
        car->extra2 = gCarProfiles[i].packageLevels[35];
        car->extra3 = gCarProfiles[i].packageLevels[36];
        car->flag1 = gCarProfiles[i].packageLevels[37];
    }
    Save_PackRecords(image->records);
    image->musicVolume = gMusicVolume;
    image->effectsVolume = gEffectsVolume;
    image->flag5858 = gHudShown;
    image->flag0050 = gMetricUnits;
    image->language = gLanguage;
    image->noView = !gCameraOption;
    image->actionCam = gContext->actionCam;
    image->raceMusic = gContext->raceMusic;
    image->transmission = gContext->transmission;
    image->best22 = gContext->engineTuningBest;
    image->best23 = gContext->nitrousTuningBest;
    image->best29 = gContext->menu.dynoRun.best;
    image->best28 = gContext->pressureTuningBest;
    sum = 0;
    byte = (u8 *)image;
    for (n = 0; n < SUM_BYTES; n++)
        sum += *byte++;
    sum += SUM_KEY;
    image->sum = sum;
}

/* rom:0x10F418 -- the save image unpacked: the profile header copied into
 * the context and unpacked (Save_UnpackHeader), the name copied out with
 * its terminator, the loader's flag kept; each car's fifteen packed bytes
 * spread over its live record, one byte a field; the records block
 * (Save_FillRecords); the volumes, the settings byte, two context bytes and
 * the mini-games' four best scores. */
void Save_Parse(u8 *block)
{
    struct SaveImage *image = (struct SaveImage *)block;
    u32 i;

    memcpy(&gContext->header, block, sizeof(struct ProfileHeader));
    Save_UnpackHeader();
    for (i = 0; i < NAME_LENGTH; i++)
        gProfileName[i] = gContext->header.name[i];
    gProfileName[i] = 0;
    gSaveLoaderFlag.flag = gContext->header.loaderFlag;
    for (i = 0; i < CAR_COUNT; i++)
    {
        struct SaveCar *car = &image->cars[i];

        gCarProfiles[i].partLevels[LOOK_FRONT_BUMPER] = car->frontBumper;
        gCarProfiles[i].partLevels[LOOK_REAR_BUMPER] = car->rearBumper;
        gCarProfiles[i].partLevels[LOOK_SIDE_SKIRT] = car->sideSkirt;
        gCarProfiles[i].partLevels[LOOK_SPOILER] = car->spoiler;
        gCarProfiles[i].partLevels[LOOK_RIMS] = car->rim;
        gCarProfiles[i].partLevels[LOOK_VINYL] = car->vinyl;
        gCarProfiles[i].partLevels[LOOK_PAINT] = car->paint;
        gCarProfiles[i].partLevels[LOOK_TINT] = car->tint;
        gCarProfiles[i].partLevels[LOOK_HOOD_SCOOP] = car->hoodScoop;
        gCarProfiles[i].partLevels[LOOK_ROOF_SCOOP] = car->roofScoop;
        gCarProfiles[i].partLevels[LOOK_NEON] = car->neon;
        gCarProfiles[i].packageLevels[0] = car->part0;
        gCarProfiles[i].packageLevels[1] = car->part1;
        gCarProfiles[i].packageLevels[2] = car->part2;
        gCarProfiles[i].packageLevels[3] = car->bonus1;
        gCarProfiles[i].packageLevels[4] = car->part3;
        gCarProfiles[i].packageLevels[5] = car->part4;
        gCarProfiles[i].packageLevels[6] = car->part5;
        gCarProfiles[i].packageLevels[7] = car->bonus0;
        gCarProfiles[i].packageLevels[8] = car->part6;
        gCarProfiles[i].packageLevels[9] = car->part7;
        gCarProfiles[i].packageLevels[10] = car->part8;
        gCarProfiles[i].packageLevels[11] = car->bonus2;
        gCarProfiles[i].packageLevels[12] = car->part9;
        gCarProfiles[i].packageLevels[13] = car->part10;
        gCarProfiles[i].packageLevels[14] = car->part11;
        gCarProfiles[i].packageLevels[15] = car->bonus3;
        gCarProfiles[i].packageLevels[16] = car->part12;
        gCarProfiles[i].packageLevels[17] = car->part13;
        gCarProfiles[i].packageLevels[18] = car->bonus4;
        gCarProfiles[i].packageLevels[19] = car->part14;
        gCarProfiles[i].packageLevels[20] = car->part15;
        gCarProfiles[i].packageLevels[21] = car->part16;
        gCarProfiles[i].packageLevels[22] = car->bonus5;
        gCarProfiles[i].packageLevels[23] = car->part17;
        gCarProfiles[i].packageLevels[24] = car->part18;
        gCarProfiles[i].packageLevels[25] = car->part19;
        gCarProfiles[i].packageLevels[26] = car->bonus6;
        gCarProfiles[i].packageLevels[27] = car->part20;
        gCarProfiles[i].packageLevels[28] = car->part21;
        gCarProfiles[i].packageLevels[29] = car->part22;
        gCarProfiles[i].packageLevels[30] = car->bonus7;
        gCarProfiles[i].packageLevels[31] = car->part23;
        gCarProfiles[i].packageLevels[32] = car->extra0;
        gCarProfiles[i].packageLevels[33] = car->extra1;
        gCarProfiles[i].packageLevels[34] = car->flag0;
        gCarProfiles[i].packageLevels[35] = car->extra2;
        gCarProfiles[i].packageLevels[36] = car->extra3;
        gCarProfiles[i].packageLevels[37] = car->flag1;
    }
    Save_FillRecords(image->records);
    gMusicVolume = image->musicVolume;
    gEffectsVolume = image->effectsVolume;
    gHudShown = image->flag5858;
    gMetricUnits = image->flag0050;
    gLanguage = image->language;
    gCameraOption = !image->noView;
    gContext->actionCam = image->actionCam;
    gContext->raceMusic = image->raceMusic;
    gContext->transmission = image->transmission;
    gContext->engineTuningBest = image->best22;
    gContext->nitrousTuningBest = image->best23;
    gContext->menu.dynoRun.best = image->best29;
    gContext->pressureTuningBest = image->best28;
}
