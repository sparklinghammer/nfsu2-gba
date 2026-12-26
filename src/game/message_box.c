/* rom:0x118160..0x118D60 -- the message box: a window drawn over the page
 * shown, with a title, an optional second line, buttons, and a loop of
 * its own until a button is pressed.
 *
 * The window (gMessageBox, 0x03006330) is drawn into its own pixels, then
 * copied onto the page every frame; what it covers is saved first
 * (gWindowBackup, 0x03006320) and put back when it closes. The title is
 * wrapped at 182 pixels, and the window grows by 16 pixels a line. A text is
 * a string when above 0xFFFF, else a string id (the text table's keys).
 * Readings by the code. */
#include "global.h"
#include "message_box.h"
#include "pages.h"
#include "engine_text.h"
#include "world.h"
#include "engine_calls.h"
#include "front_end.h"
#include "game_state.h"
#include "link.h"
#include "memory.h"
#include "pictures.h"
#include "text.h"
#include "sound.h"
#include "link_exchange.h"

struct MessageBox
{
    s16 x;                      /* +0x00: on the page */
    s16 y;                      /* +0x02 */
    s16 width;                  /* +0x04 */
    s16 height;                 /* +0x06 */
    u8 *page;                   /* +0x08: the page it is copied onto */
    u8 *pixels;                 /* +0x0C: its own, width x height */
    u32 fill;                   /* +0x10: a colour up to 0xFF, else pixels to copy */
    u16 unusedColour;           /* +0x14: every caller gives the frame's colour again; read by
                                   nothing */
    u16 colour;                 /* +0x16: the frame's */
    u8 unknown_18[0x1A - 0x18];
    s16 buttonCount;            /* +0x1A */
    const struct MessageButton *buttons;    /* +0x1C */
    struct TextStyle *style;    /* +0x20 */
    u32 text;                   /* +0x24: the title */
    u32 more;                   /* +0x28: a line under it, or -1 */
    u32 footer;                 /* +0x2C: text under the frame's line, or 0xFFFF */
    u8 unknown_30[0x32 - 0x30];
    s16 selected;               /* +0x32: the button under the cursor */
};

extern struct MessageBox gMessageBox;
extern u8 *gWindowBackup;                       /* what the window covers */

#define LAST_STRING_ID  0xFFFF
#define NO_LINE         MESSAGE_NO_LINE
#define NO_FOOTER       0xFFFF
#define WRAP_WIDTH      182
#define LINE_HEIGHT     16
#define PAGE_WIDTH      240
#define HIGHLIGHT       8
#define STILL_OPEN      (-1)
#define LINK_LOST       MESSAGE_LINK_LOST

#define TEXT(id)    Text_ResolveString(gLanguage, (id))

void MessageBox_Draw(struct MessageBox *box);
s32 MessageBox_ReadInput(struct MessageBox *box);

/* The steps of an open box. They are inline functions defined here, so the
 * two dialogs below have them in place, and the compiler writes them once
 * more at the end of the file (MessageBox_Open (0x08118BF8) to
 * Race_SetTimeLimit (0x08118D60)). */

/* rom:0x118BF8 -- the box opened: its pixels and the save of what it
 * covers allocated, that part of the page saved, the box drawn, the
 * buttons pressed forgotten. */
inline s32 MessageBox_Open(struct MessageBox *box)
{
    box->pixels = Memory_Allocate(box->width * box->height);
    gWindowBackup = Memory_Allocate(box->width * box->height);
    Rect_CopyHalfwords((u16 *)gWindowBackup,
                       (const u16 *)(box->page + box->y / 2 * 480 + box->x / 2 * 2), box->width,
                       box->height, PAGE_WIDTH, box->width);
    MessageBox_Draw(box);
    gKeysPressed = 0;
    return 1;
}

/* rom:0x118C74 -- the box closed: its pixels given back and the page put
 * back as it was. */
inline s32 MessageBox_Close(struct MessageBox *box)
{
    if (box->pixels != NULL)
        Memory_Free(box->pixels);
    box->pixels = NULL;
    Rect_CopyHalfwords((u16 *)(box->page + box->y * PAGE_WIDTH + box->x),
                       (const u16 *)gWindowBackup, box->width, box->height, box->width, PAGE_WIDTH);
    if (gWindowBackup != NULL)
        Memory_Free(gWindowBackup);
    gWindowBackup = NULL;
    gKeysPressed = 0;
    return 1;
}

/* rom:0x118CD4 -- the box copied onto the page. */
inline void MessageBox_Put(struct MessageBox *box)
{
    u8 *pixels = box->pixels;

    if (pixels != NULL)
    {
        s32 x = box->x;
        s32 y = box->y;
        s32 width = box->width;
        s32 height = box->height;

        Rect_CopyHalfwords((u16 *)(box->page + y * PAGE_WIDTH + x), (const u16 *)pixels, width,
                           height, width, PAGE_WIDTH);
    }
}

/* rom:0x118D10 -- a frame of an open box: redrawn when the screen asks for
 * it, copied onto the page, its input read. */
inline s32 MessageBox_Frame(struct MessageBox *box)
{
    if (Screen_NeedsRedraw())
        MessageBox_Draw(box);
    MessageBox_Put(box);
    return MessageBox_ReadInput(box);
}

/* rom:0x118160 -- a button: a frame in the window's colour, a second
 * frame round it in colour 8 when it is selected, and its text. */
void MessageBox_DrawButton(struct MessageBox *box, const struct MessageButton *button,
                           bool32 selected)
{
    s32 placeX = button->x;
    s32 placeY = button->y;
    s32 x, y;
    const char *text;
    s32 half, left, right, top, bottom;
    s32 frame;          /* the frame's lowest line */
    u8 unused[16];

    if (placeX < 0)
        x = box->width + placeX;
    else if (placeX > 0)
        x = placeX;
    else
        x = box->width >> 1;
    if (placeY < 0)
        y = box->height + placeY;
    else if (placeY > 0)
        y = placeY;
    else
        y = box->height >> 1;
    if (button->text > LAST_STRING_ID)
        text = (const char *)button->text;
    else
        text = TEXT(button->text);

    half = button->width >> 1;
    left = x - half;
    right = x + half;
    top = y - 1;
    bottom = button->height + y;
    frame = bottom + 3;
    BytePage_DrawLine(box->pixels, box->width, box->colour, left, top, right, top);
    BytePage_DrawLine(box->pixels, box->width, box->colour, right, top, right, frame);
    BytePage_DrawLine(box->pixels, box->width, box->colour, right, frame, left, frame);
    BytePage_DrawLine(box->pixels, box->width, box->colour, left, frame, left, top);
    if (selected)
    {
        BytePage_DrawLine(box->pixels, box->width, HIGHLIGHT, left - 1, y - 2, right + 1, y - 2);
        BytePage_DrawLine(box->pixels, box->width, HIGHLIGHT, right + 1, y - 2, right + 1,
                          bottom + 4);
        BytePage_DrawLine(box->pixels, box->width, HIGHLIGHT, right + 1, bottom + 4, left - 1,
                          bottom + 4);
        BytePage_DrawLine(box->pixels, box->width, HIGHLIGHT, left - 1, bottom + 4, left - 1,
                          y - 2);
        Text_DrawAligned(box->style, text, box->pixels, box->width, x, y, ALIGN_CENTRE, 0);
    }
    else
    {
        Text_DrawAligned(box->style, text, box->pixels, box->width, x, y, ALIGN_CENTRE, HIGHLIGHT);
    }
}

/* rom:0x1182FC -- the window drawn into its pixels: the fill, the title
 * (wrapped; centred when it fits one line), the line under it, the
 * buttons, the frame, the line under the title and the footer. */
void MessageBox_Draw(struct MessageBox *box)
{
    s32 x, width, height, half;
    s32 titleBottom;
    s32 top = 1;
    s32 gap = 2;
    s32 lineHeight;
    u8 at;
    s32 i;
    s32 right, bottom;
    s32 count;
    struct TextStyle *style;
    u8 *pixels;
    const char *text;

    style = box->style;
    pixels = box->pixels;

    if (pixels == NULL)
        return;
    x = box->x;
    width = box->width;
    height = box->height;
    if (box->fill <= 0xFF)
    {
        u32 fill = box->fill << 8 | box->fill;

        fill |= fill << 16;
        Memory_Fill(pixels, fill, width * height, BY_WORDS);
    }
    else
    {
        Memory_Copy(pixels, (const void *)box->fill, width * height, BY_WORDS);
    }

    lineHeight = box->style->cellHeight;
    titleBottom = (gContext->messageLines - 1) * LINE_HEIGHT + lineHeight;
    if (box->more != NO_LINE)
        titleBottom = titleBottom + gap + lineHeight;
    half = (s16)width >> 1;

    if (box->text > LAST_STRING_ID)
    {
        if (gContext->messageLines > 1)
            at = x - 16;
        else
            at = half - (u8)Text_Width(&sSmallStyle, (const char *)box->text) / 2;
        Text_WrapIntoPageAt(style, (const char *)box->text, box->pixels, width, at, top, width - 8,
                     gContext->messageLines, 8);
    }
    else
    {
        text = TEXT(box->text);
        if (gContext->messageLines > 1)
            at = x - 16;
        else
            at = half - (u8)Text_Width(&sSmallStyle, TEXT(box->text)) / 2;
        Text_WrapIntoPageAt(style, text, box->pixels, width, at, top, width - 8,
                            gContext->messageLines, 8);
    }

    if (box->more != NO_LINE)
    {
        /* The test reads the title, not the second line: a second line
         * given as a string under a title given as an id is drawn as an
         * id (the cartridge's own slip; every caller passes ids). */
        if (box->text > LAST_STRING_ID)
            Text_DrawAligned(style, (const char *)box->more, box->pixels, width, half,
                         top + gap + box->style->cellHeight, ALIGN_CENTRE, 8);
        else
            Text_DrawAligned(style, TEXT(box->more), box->pixels, width, half,
                         top + gap + box->style->cellHeight, ALIGN_CENTRE, 8);
    }

    count = box->buttonCount;
    right = width - 1;
    bottom = height - 1;
    if (count != 0)
        for (i = 0; i < box->buttonCount; i++)
            MessageBox_DrawButton(box, &box->buttons[i], i == box->selected);

    BytePage_DrawLine(box->pixels, box->width, box->colour, 0, 0, right, 0);
    BytePage_DrawLine(box->pixels, box->width, box->colour, right, 0, right, bottom);
    BytePage_DrawLine(box->pixels, box->width, box->colour, 0, bottom, right, bottom);
    BytePage_DrawLine(box->pixels, box->width, box->colour, 0, 0, 0, bottom);
    BytePage_DrawLine(box->pixels, box->width, box->colour, 0, titleBottom, right, titleBottom);

    if (box->footer == NO_FOOTER)
        return;
    if (box->footer > LAST_STRING_ID)
        Text_WrapIntoPageAt(style, (const char *)box->footer, box->pixels, width, half, titleBottom,
                            width,
                     (box->height - titleBottom - 2) / style->cellHeight, 0);
    else
        Text_WrapIntoPageAt(style, TEXT(box->footer), box->pixels, width, half, titleBottom, width,
                     (box->height - titleBottom - 2) / style->cellHeight, 0);
}

/* rom:0x11860C -- a frame's input: A answers the button selected, B
 * answers 0, right and left move between the buttons; -1 while none is
 * pressed. */
s32 MessageBox_ReadInput(struct MessageBox *box)
{
    Keys_PickOne();
    if (gKeysPressed & BUTTON_A)
    {
        Sound_PlayEvent(SOUND_ACCEPT, 1);
        return gMessageBox.selected;
    }
    if (gKeysPressed & BUTTON_B)
    {
        Sound_PlayEvent(SOUND_CANCEL, 1);
        return 0;
    }
    if ((gKeysPressed & BUTTON_RIGHT)
        && gMessageBox.selected < gMessageBox.buttonCount - 1)
    {
        Sound_PlayEvent(SOUND_MOVE, 1);
        gMessageBox.selected++;
        MessageBox_Draw(&gMessageBox);
    }
    if ((gKeysPressed & BUTTON_LEFT) && gMessageBox.selected > 0)
    {
        Sound_PlayEvent(SOUND_MOVE, 1);
        gMessageBox.selected--;
        MessageBox_Draw(&gMessageBox);
    }
    return STILL_OPEN;
}

/* rom:0x1186B4 -- a confirmation: the title, a second line unless more is
 * -1, and two buttons; it runs its own frames (the link kept alive,
 * callback called each frame) until a button is pressed, and answers the
 * button, 0 for B, or 2 when the link is lost. */
s32 MessageBox_Confirm(u32 text, s32 more, void (*callback)(void), u16 fill, u16 colour,
                       u16 unusedColour, u8 selected)
{
    struct TextStyle style;
    const struct PictureEntry *entry = &sPictureDirectory[STYLE_SMALL];
    const u8 *font = entry->offset + sAssetStore;
    s32 grow;
    s32 status;
    s32 answer;

    Sound_PlayEvent(SOUND_ACCEPT, 1);
    Memory_Copy(&style, &sSmallStyle, sizeof(style), BY_WORDS);
    style.glyphs = font;
    gContext->messageLines = Text_Width(&sSmallStyle, TEXT(text)) / WRAP_WIDTH + 1;
    gMessageBox.x = 20;
    gMessageBox.y = 56 - (gContext->messageLines - 1) * 8;
    gMessageBox.width = 190;
    grow = (gContext->messageLines - 1) * LINE_HEIGHT;
    gMessageBox.height = grow + 34;
    if (more != NO_LINE)
        gMessageBox.height = grow + (36 + style.cellHeight);
    gMessageBox.selected = selected;
    gMessageBox.fill = fill;
    gMessageBox.colour = colour;
    gMessageBox.unusedColour = unusedColour;
    if (!(gFramePhase & 1))
        gMessageBox.page = gDrawPages.first;
    else
        gMessageBox.page = gDrawPages.second;
    gMessageBox.style = &style;
    gMessageBox.text = text;
    gMessageBox.more = more;
    gMessageBox.footer = NO_FOOTER;
    gMessageBox.buttonCount = 2;
    gMessageBox.buttons = sConfirmButtons;
    MessageBox_Open(&gMessageBox);

    while ((status = State_ExchangeLinkFrame()) > 0)
    {
        if (gLinkMode == LINK_NONE)
            Input_ReadFrame();
        else
            Keys_Read();
        answer = MessageBox_Frame(&gMessageBox);
        if (callback != NULL)
            callback();
        if (answer != STILL_OPEN)
            goto close;
    }
    Lobby_Exit(status);
    answer = LINK_LOST;
    gContext->confirmLinkStatus = status;

close:
    MessageBox_Close(&gMessageBox);
    return answer;
}

/* rom:0x11894C -- a message: the same window with one button (OK); 0
 * when it is closed or the link is lost. */
s32 MessageBox_Show(s32 text, s32 more, void (*callback)(void), u16 fill, u16 colour,
                    u16 unusedColour)
{
    struct TextStyle style;
    const struct PictureEntry *entry = &sPictureDirectory[STYLE_SMALL];
    const u8 *font = entry->offset + sAssetStore;
    s32 grow;
    s32 status;
    s32 answer;

    Sound_PlayEvent(SOUND_ACCEPT, 1);
    Memory_Copy(&style, &sSmallStyle, sizeof(style), BY_WORDS);
    style.glyphs = font;
    if (text > LAST_STRING_ID)
        gContext->messageLines = Text_Width(&sSmallStyle, (const char *)text) / WRAP_WIDTH + 1;
    else
        gContext->messageLines = Text_Width(&sSmallStyle, TEXT(text)) / WRAP_WIDTH + 1;
    gMessageBox.x = 20;
    gMessageBox.y = 56 - (gContext->messageLines - 1) * 8;
    gMessageBox.width = 190;
    grow = (gContext->messageLines - 1) * LINE_HEIGHT;
    gMessageBox.height = grow + 34;
    if (more != NO_LINE)
        gMessageBox.height = grow + (42 + style.cellHeight);
    gMessageBox.selected = 0;
    gMessageBox.fill = fill;
    gMessageBox.colour = colour;
    gMessageBox.unusedColour = unusedColour;
    if (!(gFramePhase & 1))
        gMessageBox.page = gDrawPages.first;
    else
        gMessageBox.page = gDrawPages.second;
    gMessageBox.style = &style;
    gMessageBox.text = text;
    gMessageBox.more = more;
    gMessageBox.footer = NO_FOOTER;
    gMessageBox.buttonCount = 1;
    gMessageBox.buttons = sMessageButton;
    MessageBox_Open(&gMessageBox);

    while ((status = State_ExchangeLinkFrame()) > 0)
    {
        if (gLinkMode == LINK_NONE)
            Input_ReadFrame();
        else
            Keys_Read();
        answer = MessageBox_Frame(&gMessageBox);
        if (callback != NULL)
            callback();
        if (answer != STILL_OPEN)
            goto close;
    }
    Lobby_Exit(status);
    answer = 0;

close:
    MessageBox_Close(&gMessageBox);
    return answer;
}
