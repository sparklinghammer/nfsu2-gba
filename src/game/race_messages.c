/* rom:0x1088A4..0x108AEC -- the race's messages: reset, shown each frame,
 * stopped and started.
 *
 * Six message slots at gMessageSlots (0x030061A0) each show one item of the
 * race display (race_hud.c) with a frame, blinking for a time. Sixteen
 * messages are described for each kind of race, in one of five tables picked
 * by the race tests (Race_IsDrag, Race_IsDrift, Race_IsTimeTrial,
 * Race_IsFreeRun): which slot, which item, which frame. Starting a message
 * copies its item and frame into its slot and sets the slot's timer; the item
 * blinks with the timer's bit 2 until the timer runs out. The messages that
 * the race starts are named in race_messages.h. */
#include "global.h"
#include "world.h"
#include "race_messages.h"
#include "hud.h"
#include "race.h"

/* matching: packed, although it has only bytes and is four bytes long
   either way. agbcc builds the address of a packed structure's field as
   the array's address plus the field's offset, and then adds the index;
   for a plain structure it folds the offset into the store, which the
   cartridge does not do. */
struct MessageSlot
{
    u8 item;                    /* +0x00: 0xFF for none */
    u8 frame;                   /* +0x01 */
    u8 timer;                   /* +0x02: the item shown while bit 2 is set; counts down */
    u8 unknown_03;
} __attribute__((packed));

extern struct MessageSlot gMessageSlots[6];

#define SLOT_COUNT      6
#define NONE            0xFF
#define MESSAGE_COUNT   16

#define LONGEST         0xF4        /* the longest a message is shown, in frames */
#define BLINKING        6           /* the timer's bits 1 and 2, set when a message starts */

/* The race kind's sixteen messages, picked by the race tests. */
static inline const struct RaceMessage *PickMessages(void)
{
    if (Race_IsDrag())
        return sDragMessages;
    if (Race_IsDrift())
        return sDriftMessages;
    if (Race_IsTimeTrial())
        return sTimeTrialMessages;
    if (Race_IsFreeRun())
        return sFreeRunMessages;
    return sLapRaceMessages;
}

/* Message `index` of the race kind's table, as RaceMessage_Get picks it. */
static inline const struct RaceMessage *PickMessage(u32 index)
{
    return &PickMessages()[index];
}

/* rom:0x1088A4 -- every slot stopped, and every message item of the race
 * kind hidden and cleared: its position and its frame. The slots are
 * cleared from the last one down: gcc turns both loops round, since
 * nothing reads their counters. */
void RaceMessages_StopAll(struct Animator *sprites)
{
    struct AnimatorState *items = sprites->states;
    const struct RaceMessage *message;
    s32 i;

    for (i = 0; i < SLOT_COUNT; i++)
        gMessageSlots[i].timer = 0;
    message = PickMessages();
    for (i = 0; i < MESSAGE_COUNT; i++)
    {
        if (message->slot != NONE)
        {
            struct AnimatorState *item = &items[message->item];

            item->flags &= ~STATE_SHOWN;
            item->dx = 0;
            item->dy = 0;
            item->angle = 0;
            item->scaleX = 0;
            item->scaleY = 0;
            item->frame = 0;
        }
        message++;
    }
}

/* rom:0x10893C -- each running slot's item blinked with its frame, and
 * its time counted down. */
void RaceMessages_Step(struct Animator *sprites)
{
    struct MessageSlot *slot = gMessageSlots;
    struct AnimatorState *items = sprites->states;
    s32 i;

    for (i = 0; i < SLOT_COUNT; i++)
    {
        if (slot->timer != 0)
        {
            if (slot->item != NONE)
            {
                struct AnimatorState *item = &items[slot->item];

                if ((slot->timer >> 2) & 1)
                {
                    item->flags |= STATE_SHOWN;
                    item->frame = slot->frame;
                }
                else
                {
                    item->flags &= ~STATE_SHOWN;
                }
            }
            slot->timer--;
        }
        slot++;
    }
}

/* rom:0x108994 -- message `index` stopped, and its item hidden. */
void RaceMessage_Stop(u32 index)
{
    const struct RaceMessage *message;

    if (index > MESSAGE_COUNT - 1)
        return;
    message = PickMessage(index);
    if (message->slot == NONE)
        return;
    gMessageSlots[message->slot].timer = 0;
    if (gMessageSlots[message->slot].item != NONE)
    {
        struct Animator *sprites = &gShownScreen.sprites;
        struct AnimatorState *items = sprites->states;
        struct AnimatorState *item = &items[message->item];

        item->flags &= ~STATE_SHOWN;
    }
}

/* rom:0x108A28 -- message `index` started for `time` frames (at most
 * 0xF4): over the message in its slot when force is set, else only when
 * the slot is free. */
void RaceMessage_Launch(u32 index, s32 time, bool32 force)
{
    const struct RaceMessage *message;

    if (index > MESSAGE_COUNT - 1)
        return;
    message = PickMessage(index);
    if (message->slot == NONE)
        return;
    if (time > LONGEST)
        time = LONGEST;
    if (force)
    {
        gMessageSlots[message->slot].item = message->item;
        gMessageSlots[message->slot].frame = message->frame;
        gMessageSlots[message->slot].timer = time | BLINKING;
    }
    else
    {
        if (gMessageSlots[message->slot].timer != 0)
            return;
        gMessageSlots[message->slot].item = message->item;
        gMessageSlots[message->slot].frame = message->frame;
        gMessageSlots[message->slot].timer = time | BLINKING;
    }
}
