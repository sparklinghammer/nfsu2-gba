/* The messages shown in a race (race_messages.c): each race kind has a table
 * of sixteen, a message being one of the six slots, the item of the display it
 * lights and that item's frame. */
#ifndef GUARD_RACE_MESSAGES_H
#define GUARD_RACE_MESSAGES_H

/* The messages the race starts, by what starts them. */
#define RACE_MESSAGE_DISQUALIFIED   0
#define RACE_MESSAGE_TIMED_OUT      1
#define RACE_MESSAGE_WRONG_WAY      2
#define RACE_MESSAGE_ENGINE_HOT     3       /* nitrous.c: the engine near its limit */
#define RACE_MESSAGE_ENGINE_BLOWN   4       /* and past it, which ends the race */
#define RACE_MESSAGE_SHIFT_UP       9       /* shift_hint.c */
#define RACE_MESSAGE_SHIFT_DOWN     10
#define RACE_MESSAGE_SHIFT_NOW      13
#define RACE_MESSAGE_CRASHED        15      /* nitrous.c: a drag ended by a contact */

struct RaceMessage
{
    u8 slot;                    /* +0x00: 0xFF for a message the race kind does not have */
    u8 item;                    /* +0x01 */
    u8 frame;                   /* +0x02 */
    u8 unknown_03;
};

extern const struct RaceMessage sDragMessages[16];
extern const struct RaceMessage sDriftMessages[16];
extern const struct RaceMessage sTimeTrialMessages[16];
extern const struct RaceMessage sFreeRunMessages[16];
extern const struct RaceMessage sLapRaceMessages[16];

const struct RaceMessage *RaceMessage_Get(u32 index);   /* hud_modes.c */

#endif /* GUARD_RACE_MESSAGES_H */
