/* The saved game: its header, records and cars, packed and written to the EEPROM. */
#ifndef GUARD_SAVE_H
#define GUARD_SAVE_H

#define EEPROM_4KBIT    4
#define SUM_BYTES       0x1F4           /* the bytes a save's checksum adds, */
#define SUM_KEY         0xBADDC0DE      /* and what it adds to their sum */

struct CarProfile;

/* ---- the variables */

extern u8 gProfileName[9];                  /* the profile's name, eight letters */
extern struct CarProfile gKeptProfile;      /* the garage car's profile, kept aside */
extern const u8 sNewProfileCarBytes[18];    /* a new profile's byte for each car */
extern const s32 sNewRecordsByEvent[];      /* a new profile's records: one an event, */
extern const s32 sNewRecordsFirst[];        /* twelve more, */
extern const s32 sNewRecordsNext[];         /* and sixteen more */

/* ---- eeprom.c */

/* Picks the chip by its size in Kbit. */
u16 Eeprom_Configure(u16 size);
/* Reads one block of eight bytes, its last halfword first off the wire. */
u16 Eeprom_ReadBlock(u16 block, u16 *data);
/* Reads a block back and compares it with data. */
u16 Eeprom_ReadStatus(u16 block, u16 *data);
/* Writes a block and reads it back, up to three tries. */
u16 Eeprom_WriteBlock(u16 block, u16 *data);

/* ---- profile_nibbles.c */

/* The 38 bytes into the five words, for saving. */
void Profile_PackNibbles(void);
/* The five words back into the 38 bytes, after loading. */
void Profile_UnpackNibbles(void);

/* ---- save_header.c */

/* Copies the profile into its header, field by field, then packs the 38 settings. */
void Save_PackHeader(void);
void Save_UnpackHeader(void);

/* ---- save_io.c */

/* The save read from the EEPROM, eight bytes a block. */
bool32 Save_Load(void);
/* The profile packed (Save_Pack) and written to the EEPROM, eight bytes a block. */
bool32 Save_Write(void);

/* ---- save_parse.c */

/* The profile packed into the save image. */
void Save_Pack(u8 *block);
/* The save image unpacked. */
void Save_Parse(u8 *block);

/* ---- save_records.c */

/* The records packed into the save image's block. */
void Save_PackRecords(u8 *records);
/* The save image's records block put back into gRecords, the reverse of Save_PackRecords. */
void Save_FillRecords(const u8 *image);

#endif /* GUARD_SAVE_H */
