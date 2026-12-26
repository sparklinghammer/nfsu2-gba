/* rom:0x1267F0..0x126BF4 -- the front end's navigation: one button kept of
 * those pressed, a screen opened at once or with a fade, the way back, and
 * the points shown at the top right.
 *
 * A screen change keeps the screen left, its cursor, its window and its
 * menuEnd on a stack of twenty in the context (stackDepth), asks for
 * the new screen (currentScreen) with the screen table's bytes 6 and
 * 7 as its pending window and menuEnd, starts the fade-out (-16 in gScreenFade
 * (0x030057DC)) and marks the change pending (changePending); going back pops the
 * stack into the pending fields. The front end copies the pending fields on
 * entry (specs/NFSU2_MODEL_FORMAT.md, "The forced tour"). The screen table at
 * sScreenTable (rom:0x78D014) has eight bytes a screen: the background
 * picture, the palette bank, then these two. Readings by the code. */
#include "global.h"
#include "front_end.h"
#include "world.h"
#include "pictures.h"
#include "sound.h"
#include "text.h"
#include "link.h"
#include "game_state.h"
#include "text_ids.h"

extern const struct ScreenInfo sScreenTable[SCREEN_COUNT];

#define NO_SCREEN       0xFF

/* rom:0x1267F0 -- one button kept of those pressed this frame: the last
 * of A, B, L, R, Start, Select, Up, Down, Left, Right that is down. */
void Keys_PickOne(void)
{
    if (gKeysPressed & BUTTON_A)
        gKeysPressed = BUTTON_A;
    if (gKeysPressed & BUTTON_B)
        gKeysPressed = BUTTON_B;
    if (gKeysPressed & BUTTON_L)
        gKeysPressed = BUTTON_L;
    if (gKeysPressed & BUTTON_R)
        gKeysPressed = BUTTON_R;
    if (gKeysPressed & BUTTON_START)
        gKeysPressed = BUTTON_START;
    if (gKeysPressed & BUTTON_SELECT)
        gKeysPressed = BUTTON_SELECT;
    if (gKeysPressed & BUTTON_UP)
        gKeysPressed = BUTTON_UP;
    if (gKeysPressed & BUTTON_DOWN)
        gKeysPressed = BUTTON_DOWN;
    if (gKeysPressed & BUTTON_LEFT)
        gKeysPressed = BUTTON_LEFT;
    if (gKeysPressed & BUTTON_RIGHT)
        gKeysPressed = BUTTON_RIGHT;
}

/* rom:0x126888 -- a screen opened at once, without the stack or a fade. */
void FrontEnd_GoToScreenNow(u8 screen)
{
    gContext->screenStarted = 0;
    gContext->currentScreen = screen;
    gContext->requestedScreen = NO_SCREEN;
    gContext->changePending = 0;
    gContext->menuScroll = sScreenTable[screen].scroll;
    gContext->menuEnd = sScreenTable[screen].end;
}

/* rom:0x1268EC -- the stack emptied and the cursor and window reset. */
void Context_ResetStack(void)
{
    gContext->stackDepth = 0;
    gContext->menuCursor = 0;
    gContext->pendingCursor = 0;
    gContext->menuScroll = 0;
    gContext->menuEnd = 6;
    gContext->pendingScroll = 0;
    gContext->pendingEnd = 6;
}

/* rom:0x126944 -- screen asked for: the one shown pushed with its cursor
 * and window, the fade started; nothing when the stack is full. */
void FrontEnd_GoToScreen(u8 screen)
{
    if (gContext->stackDepth < SCREEN_STACK)
    {
        gContext->leftScreen = gContext->currentScreen;
        gContext->screenStack[gContext->stackDepth] = gContext->currentScreen;
        gContext->cursorStack[gContext->stackDepth] = gContext->menuCursor;
        gContext->scrollStack[gContext->stackDepth] = gContext->menuScroll;
        gContext->endStack[gContext->stackDepth] = gContext->menuEnd;
        gContext->stackDepth++;
        gContext->currentScreen = screen;
        gContext->pendingCursor = 0;
        gContext->pendingScroll = sScreenTable[screen].scroll;
        gContext->pendingEnd = sScreenTable[screen].end;
        gScreenFade = FADE_OUT;
        gContext->changePending = 1;
    }
}

/* rom:0x126A34 -- back to the screen on top of the stack, with its cursor
 * and window; at SCREEN_MAIN_MENU the title's music starts again. */
void FrontEnd_GoBack(void)
{
    if (gContext->stackDepth != 0)
    {
        gContext->leftScreen = gContext->currentScreen;
        gContext->stackDepth--;
        gContext->currentScreen = gContext->screenStack[gContext->stackDepth];
        gContext->pendingCursor = gContext->cursorStack[gContext->stackDepth];
        gContext->pendingScroll = gContext->scrollStack[gContext->stackDepth];
        gContext->pendingEnd = gContext->endStack[gContext->stackDepth];
        gScreenFade = FADE_OUT;
        gContext->changePending = 1;
    }
    if (gContext->currentScreen == SCREEN_MAIN_MENU)
    {
        Lobby_LeaveSession();
        Music_Request(MUSIC_TITLE);
    }
}

/* rom:0x126AFC -- the points at the top right ("10 PTS."), and a picture
 * beside them chosen by the context's careerDone. */
void FrontEnd_DrawPoints(struct World *world)
{
    char number[12];
    char text[52];

    Text_FormatNumber(gContext->points, number);
    Text_Copy(text, number);
    strcat(text, sSpaceText);
    strcat(text, Text_ResolveString(gLanguage, TEXT_PTS));
    if (gContext->titleAsLine)
        Text_DrawLine(STYLE_SMALL, (u32)text, 208, 5, ALIGN_RIGHT, 0);
    else
        Text_DrawStyled(STYLE_SMALL, (u32)text, 208, 5, ALIGN_RIGHT, 0);
    if (gContext->titleAsLine)
    {
        if (gContext->careerDone)
            Pages_Blit2Picture(world, PICTURE_DONE, 214, 3);
        else
            Pages_Blit2Picture(world, PICTURE_CAR, 214, 3);
    }
    else if (gContext->careerDone)
        Picture_DrawWithFlags(world, PICTURE_DONE, 214, 3);
    else
        Picture_DrawWithFlags(world, PICTURE_CAR, 214, 3);
}
