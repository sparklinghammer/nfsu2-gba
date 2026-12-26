/* rom:0x10FB14..0x111FEC -- the records packed into the save image and back.
 *
 * gRecords holds 108 words (include/global.h): twelve scores, sixteen times
 * of a second table and one word for each of the career's eighty events. The
 * save keeps them in a 148-byte block: the twelve scores and events 15 to 29
 * (scores too) as halfwords, every other entry as a time in centiseconds cut
 * into its minutes (two or three bits) and seconds (six bits) through the
 * IWRAM division and its remainder (gIwramDivide, 0x030066F4,
 * gDivisionRemainder (0x030066E0)); the hundredths are dropped. Save_Pack
 * (save_parse.c) calls Save_PackRecords; Save_FillRecords, the second
 * function, puts the block back. The layout was read from the packer's
 * stores, field by field: twelve drift scores, sixteen times (the four
 * drags, then twelve circuits), then the eighty events. */
#include "global.h"
#include "save.h"
#include "engine_calls.h"

/* The records block of the save image, 148 bytes at the image's +0x158
 * (specs/NFSU2_SAVE_FORMAT.md section 4), laid out as this routine stores
 * it. Each time is its minutes and its seconds; a field's comment gives
 * its first bit. matching: packed and aligned to two bytes, so that a
 * field crossing a halfword boundary is stored as two bytes and one inside
 * a halfword as a halfword, as the cartridge does (aligned to four, agbcc
 * stores whole words). The unused fields are bits no store touches. */
struct RecordsBlock
{
    u16 first[12];              /* +0x00: the first table, twelve scores */
    u32 second4Seconds:6;  /* bit 192: byte 0x18 bit 0 */
    u32 second5Seconds:6;  /* bit 198: byte 0x18 bit 6 */
    u32 second6Seconds:6;  /* bit 204: byte 0x19 bit 4 */
    u32 second7Seconds:6;  /* bit 210: byte 0x1A bit 2 */
    u32 second8Seconds:6;  /* bit 216: byte 0x1B bit 0 */
    u32 second0Minutes:2;  /* bit 222: byte 0x1B bit 6 */
    u32 second9Seconds:6;  /* bit 224: byte 0x1C bit 0 */
    u32 second10Seconds:6;  /* bit 230: byte 0x1C bit 6 */
    u32 second11Seconds:6;  /* bit 236: byte 0x1D bit 4 */
    u32 second12Seconds:6;  /* bit 242: byte 0x1E bit 2 */
    u32 second13Seconds:6;  /* bit 248: byte 0x1F bit 0 */
    u32 second1Minutes:2;  /* bit 254: byte 0x1F bit 6 */
    u32 second14Seconds:6;  /* bit 256: byte 0x20 bit 0 */
    u32 second15Seconds:6;  /* bit 262: byte 0x20 bit 6 */
    u32 second0Seconds:6;  /* bit 268: byte 0x21 bit 4 */
    u32 second1Seconds:6;  /* bit 274: byte 0x22 bit 2 */
    u32 second2Seconds:6;  /* bit 280: byte 0x23 bit 0 */
    u32 second2Minutes:2;  /* bit 286: byte 0x23 bit 6 */
    u32 second3Seconds:6;  /* bit 288: byte 0x24 bit 0 */
    u32 second4Minutes:3;  /* bit 294: byte 0x24 bit 6 */
    u32 second5Minutes:3;  /* bit 297: byte 0x25 bit 1 */
    u32 second6Minutes:3;  /* bit 300: byte 0x25 bit 4 */
    u32 second7Minutes:3;  /* bit 303: byte 0x25 bit 7 */
    u32 second8Minutes:3;  /* bit 306: byte 0x26 bit 2 */
    u32 second9Minutes:3;  /* bit 309: byte 0x26 bit 5 */
    u32 second10Minutes:3;  /* bit 312: byte 0x27 bit 0 */
    u32 second11Minutes:3;  /* bit 315: byte 0x27 bit 3 */
    u32 second3Minutes:2;  /* bit 318: byte 0x27 bit 6 */
    u32 second12Minutes:3;  /* bit 320: byte 0x28 bit 0 */
    u32 second13Minutes:3;  /* bit 323: byte 0x28 bit 3 */
    u32 second14Minutes:3;  /* bit 326: byte 0x28 bit 6 */
    u32 second15Minutes:3;  /* bit 329: byte 0x29 bit 1 */
    u32 unused0:4;            /* not stored */
    u32 event0Minutes:2;  /* bit 336: byte 0x2A bit 0 */
    u32 event1Minutes:2;  /* bit 338: byte 0x2A bit 2 */
    u32 event2Minutes:2;  /* bit 340: byte 0x2A bit 4 */
    u32 event3Minutes:2;  /* bit 342: byte 0x2A bit 6 */
    u32 event4Minutes:2;  /* bit 344: byte 0x2B bit 0 */
    u32 event5Minutes:2;  /* bit 346: byte 0x2B bit 2 */
    u32 event6Minutes:2;  /* bit 348: byte 0x2B bit 4 */
    u32 event7Minutes:2;  /* bit 350: byte 0x2B bit 6 */
    u32 event8Minutes:2;  /* bit 352: byte 0x2C bit 0 */
    u32 event9Minutes:2;  /* bit 354: byte 0x2C bit 2 */
    u32 event10Minutes:2;  /* bit 356: byte 0x2C bit 4 */
    u32 event11Minutes:2;  /* bit 358: byte 0x2C bit 6 */
    u32 event12Minutes:2;  /* bit 360: byte 0x2D bit 0 */
    u32 event13Minutes:2;  /* bit 362: byte 0x2D bit 2 */
    u32 event14Minutes:2;  /* bit 364: byte 0x2D bit 4 */
    u16 eventScores[15];        /* +0x2E: events 15 to 29, scores */
    u32 event0Seconds:6;  /* bit 608: byte 0x4C bit 0 */
    u32 event1Seconds:6;  /* bit 614: byte 0x4C bit 6 */
    u32 event2Seconds:6;  /* bit 620: byte 0x4D bit 4 */
    u32 event3Seconds:6;  /* bit 626: byte 0x4E bit 2 */
    u32 event4Seconds:6;  /* bit 632: byte 0x4F bit 0 */
    u32 unused1:2;            /* not stored */
    u32 event5Seconds:6;  /* bit 640: byte 0x50 bit 0 */
    u32 event6Seconds:6;  /* bit 646: byte 0x50 bit 6 */
    u32 event7Seconds:6;  /* bit 652: byte 0x51 bit 4 */
    u32 event8Seconds:6;  /* bit 658: byte 0x52 bit 2 */
    u32 event9Seconds:6;  /* bit 664: byte 0x53 bit 0 */
    u32 unused2:2;            /* not stored */
    u32 event10Seconds:6;  /* bit 672: byte 0x54 bit 0 */
    u32 event11Seconds:6;  /* bit 678: byte 0x54 bit 6 */
    u32 event12Seconds:6;  /* bit 684: byte 0x55 bit 4 */
    u32 event13Seconds:6;  /* bit 690: byte 0x56 bit 2 */
    u32 event14Seconds:6;  /* bit 696: byte 0x57 bit 0 */
    u32 unused3:2;            /* not stored */
    u32 event30Minutes:3;  /* bit 704: byte 0x58 bit 0 */
    u32 event31Minutes:3;  /* bit 707: byte 0x58 bit 3 */
    u32 event32Minutes:3;  /* bit 710: byte 0x58 bit 6 */
    u32 event33Minutes:3;  /* bit 713: byte 0x59 bit 1 */
    u32 event34Minutes:3;  /* bit 716: byte 0x59 bit 4 */
    u32 event35Minutes:3;  /* bit 719: byte 0x59 bit 7 */
    u32 event36Minutes:3;  /* bit 722: byte 0x5A bit 2 */
    u32 event37Minutes:3;  /* bit 725: byte 0x5A bit 5 */
    u32 event38Minutes:3;  /* bit 728: byte 0x5B bit 0 */
    u32 event39Minutes:3;  /* bit 731: byte 0x5B bit 3 */
    u32 unused4:2;            /* not stored */
    u32 event40Minutes:3;  /* bit 736: byte 0x5C bit 0 */
    u32 event41Minutes:3;  /* bit 739: byte 0x5C bit 3 */
    u32 event42Minutes:3;  /* bit 742: byte 0x5C bit 6 */
    u32 event43Minutes:3;  /* bit 745: byte 0x5D bit 1 */
    u32 event44Minutes:3;  /* bit 748: byte 0x5D bit 4 */
    u32 event45Minutes:3;  /* bit 751: byte 0x5D bit 7 */
    u32 event46Minutes:3;  /* bit 754: byte 0x5E bit 2 */
    u32 event47Minutes:3;  /* bit 757: byte 0x5E bit 5 */
    u32 event48Minutes:3;  /* bit 760: byte 0x5F bit 0 */
    u32 event49Minutes:3;  /* bit 763: byte 0x5F bit 3 */
    u32 unused5:2;            /* not stored */
    u32 event50Minutes:3;  /* bit 768: byte 0x60 bit 0 */
    u32 event51Minutes:3;  /* bit 771: byte 0x60 bit 3 */
    u32 event52Minutes:3;  /* bit 774: byte 0x60 bit 6 */
    u32 event53Minutes:3;  /* bit 777: byte 0x61 bit 1 */
    u32 event54Minutes:3;  /* bit 780: byte 0x61 bit 4 */
    u32 event55Minutes:3;  /* bit 783: byte 0x61 bit 7 */
    u32 event56Minutes:3;  /* bit 786: byte 0x62 bit 2 */
    u32 event57Minutes:3;  /* bit 789: byte 0x62 bit 5 */
    u32 event58Minutes:3;  /* bit 792: byte 0x63 bit 0 */
    u32 event59Minutes:3;  /* bit 795: byte 0x63 bit 3 */
    u32 unused6:2;            /* not stored */
    u32 event60Minutes:3;  /* bit 800: byte 0x64 bit 0 */
    u32 event61Minutes:3;  /* bit 803: byte 0x64 bit 3 */
    u32 event62Minutes:3;  /* bit 806: byte 0x64 bit 6 */
    u32 event63Minutes:3;  /* bit 809: byte 0x65 bit 1 */
    u32 event64Minutes:3;  /* bit 812: byte 0x65 bit 4 */
    u32 event65Minutes:3;  /* bit 815: byte 0x65 bit 7 */
    u32 event66Minutes:3;  /* bit 818: byte 0x66 bit 2 */
    u32 event67Minutes:3;  /* bit 821: byte 0x66 bit 5 */
    u32 event68Minutes:3;  /* bit 824: byte 0x67 bit 0 */
    u32 event69Minutes:3;  /* bit 827: byte 0x67 bit 3 */
    u32 unused7:2;            /* not stored */
    u32 event70Minutes:3;  /* bit 832: byte 0x68 bit 0 */
    u32 event71Minutes:3;  /* bit 835: byte 0x68 bit 3 */
    u32 event72Minutes:3;  /* bit 838: byte 0x68 bit 6 */
    u32 event73Minutes:3;  /* bit 841: byte 0x69 bit 1 */
    u32 event74Minutes:3;  /* bit 844: byte 0x69 bit 4 */
    u32 event75Minutes:3;  /* bit 847: byte 0x69 bit 7 */
    u32 event76Minutes:3;  /* bit 850: byte 0x6A bit 2 */
    u32 event77Minutes:3;  /* bit 853: byte 0x6A bit 5 */
    u32 event78Minutes:3;  /* bit 856: byte 0x6B bit 0 */
    u32 event79Minutes:3;  /* bit 859: byte 0x6B bit 3 */
    u32 unused8:2;            /* not stored */
    u32 event30Seconds:6;  /* bit 864: byte 0x6C bit 0 */
    u32 event31Seconds:6;  /* bit 870: byte 0x6C bit 6 */
    u32 event32Seconds:6;  /* bit 876: byte 0x6D bit 4 */
    u32 event33Seconds:6;  /* bit 882: byte 0x6E bit 2 */
    u32 event34Seconds:6;  /* bit 888: byte 0x6F bit 0 */
    u32 unused9:2;            /* not stored */
    u32 event35Seconds:6;  /* bit 896: byte 0x70 bit 0 */
    u32 event36Seconds:6;  /* bit 902: byte 0x70 bit 6 */
    u32 event37Seconds:6;  /* bit 908: byte 0x71 bit 4 */
    u32 event38Seconds:6;  /* bit 914: byte 0x72 bit 2 */
    u32 event39Seconds:6;  /* bit 920: byte 0x73 bit 0 */
    u32 unused10:2;            /* not stored */
    u32 event40Seconds:6;  /* bit 928: byte 0x74 bit 0 */
    u32 event41Seconds:6;  /* bit 934: byte 0x74 bit 6 */
    u32 event42Seconds:6;  /* bit 940: byte 0x75 bit 4 */
    u32 event43Seconds:6;  /* bit 946: byte 0x76 bit 2 */
    u32 event44Seconds:6;  /* bit 952: byte 0x77 bit 0 */
    u32 unused11:2;            /* not stored */
    u32 event45Seconds:6;  /* bit 960: byte 0x78 bit 0 */
    u32 event46Seconds:6;  /* bit 966: byte 0x78 bit 6 */
    u32 event47Seconds:6;  /* bit 972: byte 0x79 bit 4 */
    u32 event48Seconds:6;  /* bit 978: byte 0x7A bit 2 */
    u32 event49Seconds:6;  /* bit 984: byte 0x7B bit 0 */
    u32 unused12:2;            /* not stored */
    u32 event50Seconds:6;  /* bit 992: byte 0x7C bit 0 */
    u32 event51Seconds:6;  /* bit 998: byte 0x7C bit 6 */
    u32 event52Seconds:6;  /* bit 1004: byte 0x7D bit 4 */
    u32 event53Seconds:6;  /* bit 1010: byte 0x7E bit 2 */
    u32 event54Seconds:6;  /* bit 1016: byte 0x7F bit 0 */
    u32 unused13:2;            /* not stored */
    u32 event55Seconds:6;  /* bit 1024: byte 0x80 bit 0 */
    u32 event56Seconds:6;  /* bit 1030: byte 0x80 bit 6 */
    u32 event57Seconds:6;  /* bit 1036: byte 0x81 bit 4 */
    u32 event58Seconds:6;  /* bit 1042: byte 0x82 bit 2 */
    u32 event59Seconds:6;  /* bit 1048: byte 0x83 bit 0 */
    u32 unused14:2;            /* not stored */
    u32 event60Seconds:6;  /* bit 1056: byte 0x84 bit 0 */
    u32 event61Seconds:6;  /* bit 1062: byte 0x84 bit 6 */
    u32 event62Seconds:6;  /* bit 1068: byte 0x85 bit 4 */
    u32 event63Seconds:6;  /* bit 1074: byte 0x86 bit 2 */
    u32 event64Seconds:6;  /* bit 1080: byte 0x87 bit 0 */
    u32 unused15:2;            /* not stored */
    u32 event65Seconds:6;  /* bit 1088: byte 0x88 bit 0 */
    u32 event66Seconds:6;  /* bit 1094: byte 0x88 bit 6 */
    u32 event67Seconds:6;  /* bit 1100: byte 0x89 bit 4 */
    u32 event68Seconds:6;  /* bit 1106: byte 0x8A bit 2 */
    u32 event69Seconds:6;  /* bit 1112: byte 0x8B bit 0 */
    u32 unused16:2;            /* not stored */
    u32 event70Seconds:6;  /* bit 1120: byte 0x8C bit 0 */
    u32 event71Seconds:6;  /* bit 1126: byte 0x8C bit 6 */
    u32 event72Seconds:6;  /* bit 1132: byte 0x8D bit 4 */
    u32 event73Seconds:6;  /* bit 1138: byte 0x8E bit 2 */
    u32 event74Seconds:6;  /* bit 1144: byte 0x8F bit 0 */
    u32 unused17:2;            /* not stored */
    u32 event75Seconds:6;  /* bit 1152: byte 0x90 bit 0 */
    u32 event76Seconds:6;  /* bit 1158: byte 0x90 bit 6 */
    u32 event77Seconds:6;  /* bit 1164: byte 0x91 bit 4 */
    u32 event78Seconds:6;  /* bit 1170: byte 0x92 bit 2 */
    u32 event79Seconds:6;  /* bit 1176: byte 0x93 bit 0 */
} __attribute__((packed, aligned(2)));

#define CENTISECONDS_A_MINUTE   6000
#define CENTISECONDS_A_SECOND   100

/* A time in centiseconds kept as its minutes and seconds. */
#define PACK_TIME(minutes, seconds, time)                   \
    {                                                       \
        minutes = DIVIDE(time, CENTISECONDS_A_MINUTE);      \
        seconds = DIVIDE(gDivisionRemainder, CENTISECONDS_A_SECOND); \
    }

/* The same time put back together, in centiseconds. */
#define UNPACK_TIME(time, minutes, seconds) \
    time = (minutes) * CENTISECONDS_A_MINUTE + (seconds) * CENTISECONDS_A_SECOND

/* rom:0x10FB14 -- the records packed into the save image's block. */
void Save_PackRecords(u8 *records)
{
    struct RecordsBlock *block = (struct RecordsBlock *)records;
    s32 i;

    for (i = 0; i < 12; i++)
        block->first[i] = gRecords[RECORDS_FIRST + i];
    PACK_TIME(block->second0Minutes, block->second0Seconds, gRecords[RECORDS_SECOND + 0]);
    PACK_TIME(block->second1Minutes, block->second1Seconds, gRecords[RECORDS_SECOND + 1]);
    PACK_TIME(block->second2Minutes, block->second2Seconds, gRecords[RECORDS_SECOND + 2]);
    PACK_TIME(block->second3Minutes, block->second3Seconds, gRecords[RECORDS_SECOND + 3]);
    PACK_TIME(block->second4Minutes, block->second4Seconds, gRecords[RECORDS_SECOND + 4]);
    PACK_TIME(block->second5Minutes, block->second5Seconds, gRecords[RECORDS_SECOND + 5]);
    PACK_TIME(block->second6Minutes, block->second6Seconds, gRecords[RECORDS_SECOND + 6]);
    PACK_TIME(block->second7Minutes, block->second7Seconds, gRecords[RECORDS_SECOND + 7]);
    PACK_TIME(block->second8Minutes, block->second8Seconds, gRecords[RECORDS_SECOND + 8]);
    PACK_TIME(block->second9Minutes, block->second9Seconds, gRecords[RECORDS_SECOND + 9]);
    PACK_TIME(block->second10Minutes, block->second10Seconds, gRecords[RECORDS_SECOND + 10]);
    PACK_TIME(block->second11Minutes, block->second11Seconds, gRecords[RECORDS_SECOND + 11]);
    PACK_TIME(block->second12Minutes, block->second12Seconds, gRecords[RECORDS_SECOND + 12]);
    PACK_TIME(block->second13Minutes, block->second13Seconds, gRecords[RECORDS_SECOND + 13]);
    PACK_TIME(block->second14Minutes, block->second14Seconds, gRecords[RECORDS_SECOND + 14]);
    PACK_TIME(block->second15Minutes, block->second15Seconds, gRecords[RECORDS_SECOND + 15]);
    PACK_TIME(block->event0Minutes, block->event0Seconds, gRecords[RECORDS_EVENTS + 0]);
    PACK_TIME(block->event1Minutes, block->event1Seconds, gRecords[RECORDS_EVENTS + 1]);
    PACK_TIME(block->event2Minutes, block->event2Seconds, gRecords[RECORDS_EVENTS + 2]);
    PACK_TIME(block->event3Minutes, block->event3Seconds, gRecords[RECORDS_EVENTS + 3]);
    PACK_TIME(block->event4Minutes, block->event4Seconds, gRecords[RECORDS_EVENTS + 4]);
    PACK_TIME(block->event5Minutes, block->event5Seconds, gRecords[RECORDS_EVENTS + 5]);
    PACK_TIME(block->event6Minutes, block->event6Seconds, gRecords[RECORDS_EVENTS + 6]);
    PACK_TIME(block->event7Minutes, block->event7Seconds, gRecords[RECORDS_EVENTS + 7]);
    PACK_TIME(block->event8Minutes, block->event8Seconds, gRecords[RECORDS_EVENTS + 8]);
    PACK_TIME(block->event9Minutes, block->event9Seconds, gRecords[RECORDS_EVENTS + 9]);
    PACK_TIME(block->event10Minutes, block->event10Seconds, gRecords[RECORDS_EVENTS + 10]);
    PACK_TIME(block->event11Minutes, block->event11Seconds, gRecords[RECORDS_EVENTS + 11]);
    PACK_TIME(block->event12Minutes, block->event12Seconds, gRecords[RECORDS_EVENTS + 12]);
    PACK_TIME(block->event13Minutes, block->event13Seconds, gRecords[RECORDS_EVENTS + 13]);
    PACK_TIME(block->event14Minutes, block->event14Seconds, gRecords[RECORDS_EVENTS + 14]);
    for (i = 0; i < 15; i++)
        block->eventScores[i] = gRecords[RECORDS_EVENTS + 15 + i];
    PACK_TIME(block->event30Minutes, block->event30Seconds, gRecords[RECORDS_EVENTS + 30]);
    PACK_TIME(block->event31Minutes, block->event31Seconds, gRecords[RECORDS_EVENTS + 31]);
    PACK_TIME(block->event32Minutes, block->event32Seconds, gRecords[RECORDS_EVENTS + 32]);
    PACK_TIME(block->event33Minutes, block->event33Seconds, gRecords[RECORDS_EVENTS + 33]);
    PACK_TIME(block->event34Minutes, block->event34Seconds, gRecords[RECORDS_EVENTS + 34]);
    PACK_TIME(block->event35Minutes, block->event35Seconds, gRecords[RECORDS_EVENTS + 35]);
    PACK_TIME(block->event36Minutes, block->event36Seconds, gRecords[RECORDS_EVENTS + 36]);
    PACK_TIME(block->event37Minutes, block->event37Seconds, gRecords[RECORDS_EVENTS + 37]);
    PACK_TIME(block->event38Minutes, block->event38Seconds, gRecords[RECORDS_EVENTS + 38]);
    PACK_TIME(block->event39Minutes, block->event39Seconds, gRecords[RECORDS_EVENTS + 39]);
    PACK_TIME(block->event40Minutes, block->event40Seconds, gRecords[RECORDS_EVENTS + 40]);
    PACK_TIME(block->event41Minutes, block->event41Seconds, gRecords[RECORDS_EVENTS + 41]);
    PACK_TIME(block->event42Minutes, block->event42Seconds, gRecords[RECORDS_EVENTS + 42]);
    PACK_TIME(block->event43Minutes, block->event43Seconds, gRecords[RECORDS_EVENTS + 43]);
    PACK_TIME(block->event44Minutes, block->event44Seconds, gRecords[RECORDS_EVENTS + 44]);
    PACK_TIME(block->event45Minutes, block->event45Seconds, gRecords[RECORDS_EVENTS + 45]);
    PACK_TIME(block->event46Minutes, block->event46Seconds, gRecords[RECORDS_EVENTS + 46]);
    PACK_TIME(block->event47Minutes, block->event47Seconds, gRecords[RECORDS_EVENTS + 47]);
    PACK_TIME(block->event48Minutes, block->event48Seconds, gRecords[RECORDS_EVENTS + 48]);
    PACK_TIME(block->event49Minutes, block->event49Seconds, gRecords[RECORDS_EVENTS + 49]);
    PACK_TIME(block->event50Minutes, block->event50Seconds, gRecords[RECORDS_EVENTS + 50]);
    PACK_TIME(block->event51Minutes, block->event51Seconds, gRecords[RECORDS_EVENTS + 51]);
    PACK_TIME(block->event52Minutes, block->event52Seconds, gRecords[RECORDS_EVENTS + 52]);
    PACK_TIME(block->event53Minutes, block->event53Seconds, gRecords[RECORDS_EVENTS + 53]);
    PACK_TIME(block->event54Minutes, block->event54Seconds, gRecords[RECORDS_EVENTS + 54]);
    PACK_TIME(block->event55Minutes, block->event55Seconds, gRecords[RECORDS_EVENTS + 55]);
    PACK_TIME(block->event56Minutes, block->event56Seconds, gRecords[RECORDS_EVENTS + 56]);
    PACK_TIME(block->event57Minutes, block->event57Seconds, gRecords[RECORDS_EVENTS + 57]);
    PACK_TIME(block->event58Minutes, block->event58Seconds, gRecords[RECORDS_EVENTS + 58]);
    PACK_TIME(block->event59Minutes, block->event59Seconds, gRecords[RECORDS_EVENTS + 59]);
    PACK_TIME(block->event60Minutes, block->event60Seconds, gRecords[RECORDS_EVENTS + 60]);
    PACK_TIME(block->event61Minutes, block->event61Seconds, gRecords[RECORDS_EVENTS + 61]);
    PACK_TIME(block->event62Minutes, block->event62Seconds, gRecords[RECORDS_EVENTS + 62]);
    PACK_TIME(block->event63Minutes, block->event63Seconds, gRecords[RECORDS_EVENTS + 63]);
    PACK_TIME(block->event64Minutes, block->event64Seconds, gRecords[RECORDS_EVENTS + 64]);
    PACK_TIME(block->event65Minutes, block->event65Seconds, gRecords[RECORDS_EVENTS + 65]);
    PACK_TIME(block->event66Minutes, block->event66Seconds, gRecords[RECORDS_EVENTS + 66]);
    PACK_TIME(block->event67Minutes, block->event67Seconds, gRecords[RECORDS_EVENTS + 67]);
    PACK_TIME(block->event68Minutes, block->event68Seconds, gRecords[RECORDS_EVENTS + 68]);
    PACK_TIME(block->event69Minutes, block->event69Seconds, gRecords[RECORDS_EVENTS + 69]);
    PACK_TIME(block->event70Minutes, block->event70Seconds, gRecords[RECORDS_EVENTS + 70]);
    PACK_TIME(block->event71Minutes, block->event71Seconds, gRecords[RECORDS_EVENTS + 71]);
    PACK_TIME(block->event72Minutes, block->event72Seconds, gRecords[RECORDS_EVENTS + 72]);
    PACK_TIME(block->event73Minutes, block->event73Seconds, gRecords[RECORDS_EVENTS + 73]);
    PACK_TIME(block->event74Minutes, block->event74Seconds, gRecords[RECORDS_EVENTS + 74]);
    PACK_TIME(block->event75Minutes, block->event75Seconds, gRecords[RECORDS_EVENTS + 75]);
    PACK_TIME(block->event76Minutes, block->event76Seconds, gRecords[RECORDS_EVENTS + 76]);
    PACK_TIME(block->event77Minutes, block->event77Seconds, gRecords[RECORDS_EVENTS + 77]);
    PACK_TIME(block->event78Minutes, block->event78Seconds, gRecords[RECORDS_EVENTS + 78]);
    PACK_TIME(block->event79Minutes, block->event79Seconds, gRecords[RECORDS_EVENTS + 79]);
}

/* rom:0x111480 -- the save image's records block put back into gRecords,
 * the reverse of Save_PackRecords: each time becomes its minutes times
 * 6,000 plus its seconds times 100 (the hundredths were dropped when it
 * was packed). Every time is stored through gRecords itself, as the
 * packer reads it; each store then expands to its own load of the array's
 * address, and cse.c, which empties its table every 1,000 insns of a
 * block, empties it between event 77's seconds and event 78's, where the
 * cartridge works byte 0x92's address out again
 * (docs/NFSU2_DECOMPILATION.md, the hundred-and-eightieth and
 * two-hundred-and-fifty-second batches). */
void Save_FillRecords(const u8 *image)
{
    const struct RecordsBlock *block = (const struct RecordsBlock *)image;
    s32 i;

    for (i = 0; i < 12; i++)
        gRecords[RECORDS_FIRST + i] = block->first[i];
    UNPACK_TIME(gRecords[RECORDS_SECOND + 0], block->second0Minutes, block->second0Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 1], block->second1Minutes, block->second1Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 2], block->second2Minutes, block->second2Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 3], block->second3Minutes, block->second3Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 4], block->second4Minutes, block->second4Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 5], block->second5Minutes, block->second5Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 6], block->second6Minutes, block->second6Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 7], block->second7Minutes, block->second7Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 8], block->second8Minutes, block->second8Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 9], block->second9Minutes, block->second9Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 10], block->second10Minutes, block->second10Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 11], block->second11Minutes, block->second11Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 12], block->second12Minutes, block->second12Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 13], block->second13Minutes, block->second13Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 14], block->second14Minutes, block->second14Seconds);
    UNPACK_TIME(gRecords[RECORDS_SECOND + 15], block->second15Minutes, block->second15Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 0], block->event0Minutes, block->event0Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 1], block->event1Minutes, block->event1Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 2], block->event2Minutes, block->event2Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 3], block->event3Minutes, block->event3Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 4], block->event4Minutes, block->event4Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 5], block->event5Minutes, block->event5Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 6], block->event6Minutes, block->event6Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 7], block->event7Minutes, block->event7Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 8], block->event8Minutes, block->event8Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 9], block->event9Minutes, block->event9Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 10], block->event10Minutes, block->event10Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 11], block->event11Minutes, block->event11Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 12], block->event12Minutes, block->event12Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 13], block->event13Minutes, block->event13Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 14], block->event14Minutes, block->event14Seconds);
    for (i = 0; i < 15; i++)
        gRecords[RECORDS_EVENTS + 15 + i] = block->eventScores[i];
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 30], block->event30Minutes, block->event30Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 31], block->event31Minutes, block->event31Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 32], block->event32Minutes, block->event32Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 33], block->event33Minutes, block->event33Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 34], block->event34Minutes, block->event34Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 35], block->event35Minutes, block->event35Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 36], block->event36Minutes, block->event36Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 37], block->event37Minutes, block->event37Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 38], block->event38Minutes, block->event38Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 39], block->event39Minutes, block->event39Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 40], block->event40Minutes, block->event40Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 41], block->event41Minutes, block->event41Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 42], block->event42Minutes, block->event42Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 43], block->event43Minutes, block->event43Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 44], block->event44Minutes, block->event44Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 45], block->event45Minutes, block->event45Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 46], block->event46Minutes, block->event46Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 47], block->event47Minutes, block->event47Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 48], block->event48Minutes, block->event48Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 49], block->event49Minutes, block->event49Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 50], block->event50Minutes, block->event50Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 51], block->event51Minutes, block->event51Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 52], block->event52Minutes, block->event52Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 53], block->event53Minutes, block->event53Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 54], block->event54Minutes, block->event54Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 55], block->event55Minutes, block->event55Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 56], block->event56Minutes, block->event56Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 57], block->event57Minutes, block->event57Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 58], block->event58Minutes, block->event58Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 59], block->event59Minutes, block->event59Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 60], block->event60Minutes, block->event60Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 61], block->event61Minutes, block->event61Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 62], block->event62Minutes, block->event62Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 63], block->event63Minutes, block->event63Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 64], block->event64Minutes, block->event64Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 65], block->event65Minutes, block->event65Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 66], block->event66Minutes, block->event66Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 67], block->event67Minutes, block->event67Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 68], block->event68Minutes, block->event68Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 69], block->event69Minutes, block->event69Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 70], block->event70Minutes, block->event70Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 71], block->event71Minutes, block->event71Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 72], block->event72Minutes, block->event72Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 73], block->event73Minutes, block->event73Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 74], block->event74Minutes, block->event74Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 75], block->event75Minutes, block->event75Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 76], block->event76Minutes, block->event76Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 77], block->event77Minutes, block->event77Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 78], block->event78Minutes, block->event78Seconds);
    UNPACK_TIME(gRecords[RECORDS_EVENTS + 79], block->event79Minutes, block->event79Seconds);
}
