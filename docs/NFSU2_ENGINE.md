# NFSU2 (GBA): the engine, as the decompilation reads it

This page describes the program of *Need for Speed: Underground 2* on the
Game Boy Advance as a program: its layers, how control flows through
them, the memory it keeps, the structures behind that memory, and each
subsystem with the functions that make it up. The whole program is in
`src/` and `include/`, which rebuild the cartridge byte for byte (SHA-256
`cf9be79f…4ded`). Read this page before working on a routine, then the
sources themselves.

To find a function, open the [function index](NFSU2_FUNCTION_INDEX.md): all
of them, in C or in assembly, by file and address, with what each does and
who uses it. Its [tables of routines](NFSU2_FUNCTION_INDEX.md#the-tables-of-routines)
give the routine of each state, screen, dialog and entity type. To find a variable, the [RAM map](NFSU2_RAM_MAP.md).

It does not repeat the evidence. Each statement points to where it was
established: the specs under `specs/` (research logs), the
[overview](NFSU2_OVERVIEW.md) (what is known, by subject), the
[cartridge map](NFSU2_ROM_MAP.md), the [IWRAM code](NFSU2_IWRAM_CODE.md)
and the [decompilation log](NFSU2_DECOMPILATION.md). Where a page and the
sources disagree, the sources decide. The scripts named `probe_…` and `…_model.py` run the
game on an emulator or work out what it does; most stay in the project's working folder
and are not in the published repository.

Three kinds of statement are kept apart, as the project's rules ask:

- **what the code does**, read in the sources: the rule here, said without a mark;
- **measured**: compared with the game running, on the mGBA emulator, with the
  script that does it and the bounds of what was compared. Nothing here was
  measured on a console;
- **reading**: what a thing is for, or its name, worked out from the shape of the
  code and not checked against the running game. These are marked.

## 1. The image in one table

The cartridge is 8 MiB. The code is Thumb from `0x080FBE74` to `0x08149060` (but for the sound driver's ARM routines
at `0x08141320` and its two packed mixers), then the renderer's ARM to `0x0814E140`, then agbcc's library, Thumb
again, to `0x08150138`; the start-up code and all the data are around it. The layers below are `ghidra/modules.csv`;
each was cut where the call graph allows it ("a layer": nothing in it calls below its start).

| Start | Layer | What it is | Language | Evidence |
|---|---|---|---|---|
| `0x08000000` | `header` | the cartridge header | data | `rom:0x000000..0x0000C0` |
| `0x080000C0` | `crt0` | the ARM start-up code and the interrupt handler (`src/crt0.s`) | ARM | `map_cartridge.store_code` |
| `0x08000210` | `data_front` | the first megabyte, all sound: the effects, the nine pieces of music, the instruments (`src/data/sounds.s`) | data | cartridge map |
| `0x080FBE74` | `main` | the main loop, the frame tick, the scene set-up | Thumb | a clean cut of the call graph at `0x080FCB0C` |
| `0x080FCB0C` | `game` | the game: states, front end, race, career, save, link, physics | Thumb | no clean cut of the call graph inside it: its files are its units ([section 7](#7-the-c-sources)) |
| `0x08133AF0` | `serial` | the link cable driver (`MultiSioSync4Sio32Load010918`) and the frame limiter | Thumb | declared library string |
| `0x081358DC` | `eeprom` | the save chip (`EEPROM_V124`) | Thumb | declared library string |
| `0x08135C60` | `syscall_cpuset` | BIOS calls `CpuSet`, `SoftReset`, `VBlankIntrWait` | Thumb | `swi 0x0B`, `swi 0x05` |
| `0x08135C84` | `sound_driver` | the music and effects player | Thumb | [audio spec](../specs/NFSU2_AUDIO.md) |
| `0x08141300` | `syscall_div` | BIOS `Div`, `DivArm` and their remainder forms | Thumb | `swi 0x06`, `swi 0x07` |
| `0x08141320` | `sound_arm` | the sound driver's DMA and timing routines | ARM behind Thumb veneers | audio spec section 57 |
| `0x08141584` | `syscall_lz77` | BIOS `LZ77UnCompWram`, `LZ77UnCompVram` | Thumb | `swi 0x11`, `swi 0x12` |
| `0x0814158C` | `sound_mixer_packed` | the two mixers, stored LZ77-packed, run from RAM; built from `src/packed/` | packed ARM | `src/packed.csv` |
| `0x081418DC` | `engine` | the library the game stands on: palettes, pictures, OAM, text, atlases, memory, random numbers | Thumb | a layer |
| `0x08149060` | `renderer` | the world renderer, copied to IWRAM `0x03000304` and run there | ARM | [IWRAM code](NFSU2_IWRAM_CODE.md) |
| `0x0814E140` | `runtime` | agbcc's own library: libgcc (`_call_via_rN`, division, soft doubles and floats) and newlib (`memcpy`, `memset`, `strcpy`) | Thumb, built by `old_agbcc` without interwork | 51 returns by `pop {pc}` against 9 `bx`; entirely in source, its C and assembly identical (`src/libgcc/`, `src/libc/`) |
| `0x08150138` | `data_back` | the asset stores: pictures, textures, tracks, the title film, text | data | cartridge map |

All the code of the cartridge is in `src/`: 1,517 functions and two routines stored packed, 1,499 of them
in C or in the assembly their authors wrote, and the 18 of `src/game/asm/`
([section 7](#the-functions-kept-in-assembly)). All the data is there too, in `src/data/`
([section 7](#the-tables-in-source)): the sources give every byte of the
cartridge up to `0x0878E8F0`, and only zeros follow. `scripts/map_code.py` lists what they
would not give (`left_to_listings`, empty), and the image they make is identical to the
cartridge. The texts, pictures, plans, models and sounds are the game's: the sources list
them, and the build reads them from a cartridge one has.

**Calls go towards higher addresses.** No function of a layer calls one of a
layer before it: none of the library layers (`serial` to `runtime`) calls back
into the game, and `game` only puts the address of `Main_TickFrame`, of `main`,
in the interrupts' table (`Interrupts_SetUp`). Inside the `game` layer,
225,252 bytes, the files call each other both ways.

## 2. How the program runs

### Start-up and the frame

`crt0` (`src/crt0.s`, ARM, `0x080000C0..0x08000210`): `Crt0_Start`
sets the IRQ and system stacks, puts `Crt0_IrqHandler` in the BIOS's
interrupt vector and calls the game's start, `Main_Start`.
`Crt0_IrqHandler` lets interrupts nest and calls the handler table at
`gInterruptHandlers` (`0x03005890`) (timer 2 or serial, VBlank, VCount, in that order of
priority), keeping IE to the game's five interrupts (`0x20A5`); a
game pak interrupt cuts the sound and stops the machine.
`Main_SetUpScene` (`0x080FBE74`) gives the settings their first values: the
scene and its tables, the two volumes, the difficulty, the traffic, the
language, three opponents, four laps, the car, the records. `Main_Loop` (`0x080FC568`) is the
main loop, run by the phase at `gMainPhase` (`0x030059D0`) (model spec §8dw).
`Main_TickFrame` (`0x080FC2D8`) is the VBlank interrupt's routine: it advances the tick
`gAudioTick` (`0x03005560`), `gFrameCount`, `gLinkFrames` and, while a race runs, `gRaceFrames`;
makes the sound driver's three calls (`Driver_HandOverFrame`, `Driver_Tick`,
`Driver_FlipBuffers`); starts the sky's gradient again; counts the link's timer
down; and restarts the console when A, B, SELECT and START are held together.
`Main_LimitFrameRate` (`0x08133AF0`, `link_serial.c`) is the frame limiter: it sleeps
in the BIOS's Halt, a `swi 2`, until the interrupt's handler sets bit 0 of
`gFrameFlags` (`0x0300590C`), again until `gAudioTick` has passed the count it is
given, then puts that tick back to 0. The link code calls it with 2 when
the word at `gFramePhase` (`0x030057D8`) is 1 or less (`LinkRace_ExchangeOnce`).

**Around a scene** (C, `system_setup.c`, the first functions of the `game` layer): the 128 sprites are reset
(`Sprites_ResetAll`); a routine of 0x48 bytes is copied from `Sky_LineInterrupt` (`0x08133AA8`) to IWRAM
`gSkyLineInterruptCopy` (`0x030001C0`) and a table of three words at `gInterruptHandlers` (`0x03005890`) is filled
with an empty handler (`0x080FCD28`), `Main_TickFrame` and that routine (`Interrupts_SetUp`); the routine (ARM,
`Sky_LineInterrupt` in `sky_interrupt.c`, compiled by `agbcc_arm`) is the line interrupt of the sky: up to line 79 it
writes the next colour from the pointer at `gGradientNext` (`0x030058A8`) into palette entry 0 and moves the VCOUNT
match two lines down; the display mode is set once by `Main_Start`, 3 when the pages' byte `+0x08` at `gDrawPages`
(`0x03006670`) is 15 and 4 otherwise (`Display_SetBitmapMode` does the same, called by nothing); each frame the page
to draw into is chosen and stored in the view's first word at `gRaceView` (`0x03000080`) (`Pages_ChooseDrawPage`), and
this console's input is recorded, from the link in a link race (`Input_ReadFrame`). The seven blocks taken at the
start would be given back after the main loop, which never ends (`Scene_FreeBlocks` is called by nothing). Palettes
are copied into a shadow behind `gPaletteShadow` (`0x0300594C`) (`Palette_Load`, `Palette_CopyToShadow`).

`gMainPhase` (`0x030059D0`) is the main loop's phase: 0 opens a state, 1 runs
it, 4 opens a race, 5 runs it (`MAIN_OPEN_STATE` and the others, `global.h`). So the race is a
phase, not a state; code that changes the state puts the phase back to 0.

### Program states

The program is a machine of **26 states** (model spec §8dw, §8dy;
`read_state_changes.py`). `gState` (`0x03006080`) is a structure whose
first byte is the current state:

- `State_Set` (`0x080FDF24`, C, `state.c`) changes it: it writes `0xFF`
  to `gState.next` (`+0x01`), starts the fade out and sets the main loop's phase
  to 0; `State_SetNext` and `State_GetNext` write and read `next`;
- each state has an **opening routine** and a **running routine**, in
  two tables at `rom:0x786C78` and `rom:0x786CE0` (`sStateOpeners`,
  `sStateRunners`, `src/data/state_tables.c`), called by `State_Open` (`0x080FDF60`, which also
  sets the phase to 1) and `State_Run` (`0x080FDF98`), both C; a null
  word means the state has no such routine and the call answers 0.

Seventeen of the twenty-six have routines:

| State | Name in `global.h` | What it is |
|---:|---|---|
| 0 | `STATE_LOGOS` | the logos |
| 1 | `STATE_TITLE` | the title and its film |
| 2 | `STATE_LANGUAGE` | the choice of a language, the first state |
| 3 | `STATE_NAME_ENTRY` | the name of the player |
| 4 | `STATE_FRONT_END_FIRST` | the front end as the program starts, or after the underground mode's dialogs |
| 5 | `STATE_UNUSED_5` | set by nothing |
| 6 | `STATE_RESULTS` | a race's results |
| 8 | `STATE_CREDITS` | the credits |
| 13 | `STATE_GARAGE` | the garage |
| 14 | `STATE_EMPTY` | routines that do nothing |
| 15 | `STATE_PAUSE` | a race's pause |
| 16, 17 | `STATE_DIALOGS_OPEN`, `STATE_DIALOGS` | the dialogs of the unfinished underground mode |
| 18 | `STATE_LEGAL` | the legal screen |
| 19, 20 | `STATE_FRONT_END`, `STATE_FRONT_END_BACK` | the front end, on its first screen or on the one it left |
| 25 | `STATE_UNDERGROUND_TITLE` | the underground mode's title |

**States 16, 17 and 25** (C, `career_screens.c`, `career_dialogs.c`):
`Dialogs_OpenFirst` sets the dialog shown (`gDialog`, `0x03006300`) to
`DIALOG_START` and the one to go back to (`gDialogBack`, `0x030062F0`) to
`DIALOG_NONE`; `UndergroundTitle_Open` opens
background 1 in bank 5 under the title UNDERGROUND MODE, and
`UndergroundTitle_Run` leaves on B once the fade is over, to the race, after which
state 17 opens on `gDialogToOpen` (`0x030062F8`): `DIALOG_CHALLENGE` for a free
race, else `DIALOG_EVENTS`. `screens.h` names the twenty-one dialogs. Each has
a box, two arrow frames at the right, a
title at (120, 18) and lines from (40, 39), 16 pixels apart; the
arrows light when a list has rows above or below. Among the dialogs:
UNDERGROUND MODE (CREATE NEW, CUSTOMIZE CAR), two lists under it,
CUSTOMIZE CAR (TRADE CARS, UPGRADE) and the "traded / upgraded"
message, whose A or B goes to `DIALOG_CAR_TRADE`. `DrawsRow_FindWindow` keeps a
window of four rows around a chosen row within the context's `+0x089`
rows.

**The underground mode, worked out and played.** Nothing in the cartridge opens state 17 for a new
game: no menu sets it, and the garage and the name entry it leaves for never come back to it.
`scripts/underground_model.py` works the mode out frame by frame (its draws, fees, prizes, races'
outcome and its twenty-one dialogs). `scripts/probe_underground.py` opens it on mGBA by
writing memory, then plays it with the buttons.

| What the mode is | Rule |
|---|---|
| the start | 10,000 points, ten rivals drawn among twenty, the player last |
| a race | against the rival just before the player, or the one two places before ("easier": it pays a place better, but not when the player is last) |
| a race won | the two exchange places; the fee is always taken, the prize grows towards the top (`sPrizeRecords`: 500 to 750 points, then 1,000 to 10,000) |
| who won | the player's time is compared with the first opponent's alone (`Results_IsFirstAhead`); a drift must beat a score, higher towards the top |
| the other events | one (then four) run at the same time between other rivals; heads or tails says who won them |
| a challenge | after a race, one time in three, the rival behind challenges the player, who then picks the track and the laps; no more than two in a row |
| no points for the fee | a free race, with the fee as its purse |
| the ten rivals beaten | four rows of twenty are drawn, one a mode |
| the four rows won, or six losses in the last place | a message, and the game is deleted |

Over 31 games, 31,208 readings hold 107,768 frames, none apart: 808 results
(623 won, 223 of them challenges), one game played whole in 127 events, won to its
last message. 74 races are really run by the game, then cut short by writing; the others are left
out, their results written. Seven readings damaged on purpose, one at a time, are each reported.

- **Tracks past the list.** `DRAW_RACE_SETTINGS` draws a sprint's track below 6, a drag's below 8 and a
  drift's below 16, where the lists (`sTrackMenus`) have 1, 4 and 12. The rest of a list is zeros, and
  track 0 is the menus' world: the cars are put on the garage's stand. A drift there is
  timed out at once, and a drag is disqualified at ten minutes. A sprint there never ends (below).
- **The reward shown by mistake.** `Reward_CountUnlocked` is empty, so `FeeScreen_Run` reads what
  `gDialogScratchB` held: a drift's score to beat. `DIALOG_REWARD` opened 39 times, always after a
  drift.
- **The wrong car.** `Event_SetUpRace` puts the row of the car list in `gCurrentCar`, not the car.
- **A bit of the player's name.** `EventSlots_SetUp` clears `keepWon` of slot 21, not 1: that is a bit
  of the name's second letter (`+0x0F1`). Nothing writes that name, so it was zero here.
- **The level falls.** Winning the four rows sets the level to 67; it was 127 in the game played.
- **The save holds none of it** but the points, cut to ten bits: the opening choice writes the save
  and reads it back, so 16,700 points read 316 until the kept copy is given back.
- **After the first row** the message leads to the opening choice, not to the menu, as
  `gDialogScratchB` is 0.

**The car trade, the exit, and races driven to their end.** `DIALOG_CAR_TRADE` and
`DIALOG_CAR_TRADED` open only from each other, and `DIALOG_EXIT` from nothing: the probe opens them
by writing (`--trades`). With `--drive` the simple pilot drives the mode's races to their own end,
nothing written. 24 more games, 38,103 frames, 358 results: none apart, nor in the 31 games
read again.

| What the trade does | Rule |
|---|---|
| the list `gDialogListLength` asks for | 0: the first 14 cars; 1 and 2: 27 and 39 rows of upgrades, which have no text |
| A on a car | taken if its level (`sUndergroundCars`) is reached: 14 for car 3, 10 for car 4, 0 for the others |
| A on an upgrade | always taken |
| what is taken | its row goes to `gDialogScratchB` for the next dialog's text, and that is all: no points are paid, no car or part changes |
| the purchase itself | `CarList_TryTakeCar` checks the level and the price (8,000 to 14,000 points), but nothing calls it |
| the exit | leaves for the garage on its first frame, with `DIALOG_MENU` to open on the way back |

The probe opened the trade 57 times: 31 cars and 93 upgrades taken, 5 presses on a locked car.

| Race driven to its end | Races | How it ended |
|---|---|---|
| circuit | 15 | 14 finished, 1 disqualified at ten minutes (the pilot was stuck) |
| sprint, on its one track | 8 | finished |
| drag | 3 | failed |
| drift | 10 | timed out |

- **Second, and the race is won.** In one circuit the player came second behind the second
  opponent, ahead of the first: the mode counted a win, as only the first opponent is looked at.
- **A sprint in the menus' world never ends.** `Hud_SetTimeSpent`, the routine that draws the time
  spent, is also the one that disqualifies after ten minutes. A sprint's display has no such time.
  With the clock written near the limit, the sprint was still running 109 seconds past it; the
  probe ends these races by writing the phase. In the same way `Hud_SetTimeLeft` is what times a
  race out.

**The dialogs' pages.** `scripts/dialog_page_model.py` draws each dialog's page texel by texel, and
`probe_underground.py --pages` compares it with the page the game has drawn. `Pages_ChooseDrawPage`
shows one page and draws the other by the parity of `gFramePhase`, so the page a frame drew is known.

- **The background is noise.** `ShownPage_CopyFullPicture` unpacks a packed picture into a buffer, then
  copies the packed bytes instead of that buffer. Picture 1 is packed, so the dialogs are drawn over
  38,400 bytes of the cartridge read as texels. Only these dialogs call it: no other screen suffers.
  The right picture is shown only until the first dialog is drawn.
- **The texts have moved.** `UndergroundMenu_Draw` counts its rows from `TEXT_U_VIEW_CHALLENGE_BOARD`, and the texts
  after it are not its rows: the list was probably sorted again since. The rows read VIEW CHALLENGE BOARD, UNDERGROUND
  CHALLENGE, then "CONGRATULATIONS, YOU ARE THE ULTIMATE UNDERGROUND RACER". CREATE NEW is followed by CUSTOMIZE CAR
  where the kept game is gone on with.
- **Text 0 stands for what was removed.** YOU HAVE DRIVEN OVER 500 MILES! is the title above
  the rivals, the text of a rival's message, the name of every car to trade and of each track past a
  list. The message that ends the game is text 1: ACCELERATION.
- **Five dialogs draw nothing**: the list of sixteen rows, the notice of a challenge, the events' board,
  the free race and the exit. The two pages already drawn go on being shown in turn.
- **The lit arrow** is the background put back over the brown square. `gIwramCopy` goes by words and drops
  the low bits of its addresses: the 32 bytes start two pixels to the left, at 208.
- **The box with a second line** (DELETE CURRENT GAME?) is 190 by 49. `Memory_Fill` goes by words, so
  its last two texels are not filled: one is under the frame, the other, the corner, stays 0.

In 44 games, in the four languages, the 30,582 pages read are the pages worked out, 2,279 of them
different (counted game by game), and so are the four message boxes. The palette was
compared 315 times, in the two games with races run. The sixteen
dialogs that draw were all seen. One case was not met: a reward of a level, whose number
`Reward_Draw` reads from a buffer nobody wrote.

**The dialogs' sounds.** `scripts/underground_model.py` lists what each frame asks of the sound driver (`sounds`), and
`probe_underground.py --sounds` compares the four effect channels with the game's after every video frame, the message
boxes and the saves included. Three effects serve the whole mode, all on the channel 0: 13 for a row moved, 14 for a
choice, 15 for going back.

| Where | What is asked for | What is heard |
|---|---|---|
| a rival's message, A | `EventSlots_SetUp` saves, then 14 | nothing: 14 is refused |
| the menu, the next event | `Events_PrepareAfterRace` saves, then 14 | nothing |
| the menu, the game saved | the save, then 14 as the box opens, then 14 for its button | the button only |
| the kept game gone on with | 14, then the save is read (`Underground_RestoreState`) | 14, cut after one video frame |
| back from a free race, A | 14, then the save | 14, whole: the save waits thirty frames first |
| the events' board come to from the menu, A | nothing | nothing |
| the car trade | nothing, whatever the button | nothing; only the screen after it asks for 14 |
| the list without texts, B | 14, where every other dialog goes back with 15 | 14 |

- **Why a save silences.** `Save_Write` and `Save_Load` both start the driver afresh and ask for the music again.
  Until the next mixing opens it, the player has no effect channel and `Effects_Play` answers -4. `Save_Write` waits
  thirty video frames before it stops the sound, `Save_Load` does not wait.
- **So two sounds are lost at every event**, the rival's message and the next event.
- **Two cases are read in the code, and were not met:** CREATE NEW saves, then asks for 14, which must be lost too;
  the message that ends the mode asks for 14, then saves. The probe stops there.
- **Left and right use the sound of a choice**, 14, not that of a row.

In 42 games, 49,986 frames of the dialogs and 1,118 saves, the channels are those worked out at 272,285
readings, none apart. Of 5,640 effects asked for, 738 are refused; the others are all seen to start. The effects'
volume is written to 8.

**The mode's races, worked out whole.** `scripts/probe_underground_races.py` lets the game run the mode's races,
driven by the simple pilot, and compares each with the race's models: every car and every vehicle to the unit, and the
effect channels after every video frame.

| Race | Compared | Frames | Readings exact | In the menus' world |
|---|---|---|---|---|
| circuit | 24 | 64,621 | 234,814 | 0 |
| sprint | 5 | 4,963 | 18,822 | 6 |
| drag | 11 | 3,411 | 12,351 | 6 |
| drift | 8 | 28,656 | 105,830 | 3 |

None is apart, over 38 games. They run the same engine as the career's, with the same sounds. Four rules
show here. Two are of the sprint, which no menu gives:

- **A sprint has no catch-up.** `CatchUp_ScaleSpeed` asks `Race_IsCircuit` then `Race_IsDrag`: a sprint is neither, so
  an opponent gets half its throttle whatever the difficulty and the places.
- **A sprint ends on the line whatever the lap's stage**, as a drag does (`FinishLine_Run`): met from behind, it ends
  too.
- **A drag's traffic comes from the spawn points alone.** `PlayerCar_Drive` does not call `Traffic_SpawnByPlayer` in a
  drag, and the points' reach is doubled, 163 m instead of 115. This is the career's own case: its drags all have
  light traffic (`sEventRecords`). Twelve drags opened from the menus with light or heavy traffic
  (`probe_race_sounds.py --traffic`), 3,206 frames and 12,969 readings, have their cars, vehicles and channels exact.
- **A car thrown backwards makes the gearbox read before its curve.** In the third gear or above, after a shock that
  turns the wheels backwards, the speed asked of the torque curve is under zero. `Car_ReadCurve` holds only the upper
  end, so it takes `revBoost`, `shiftSpeed` and the words before them in `CarState` as samples, and the car may change
  down. Met once, in a circuit: 1,322 frames into a race of 3,931.

`gFramePhase` starts again from zero as a race opens: a reading of the dialogs before it may bear the number of one of
its frames. The four channels are silent 1 to 4 video frames after a finish, and 207 to 220 after a race lost (a
drag's wreck, a drift out of time). In the menus' world, which has no path, the races are not compared. The pilot won
two of the drags, with every package at level 3 and the nitrous.

The mode was opened by writing memory, on an emulator.

**The career's eighty events, worked out whole.** `scripts/probe_career_events.py` reads an event of `sEventRecords`,
writes its settings as the race is made ready (track and direction, kind, laps, opponents, drive scale, parts,
traffic, time limit), and compares the race with the models: every car and vehicle to the unit, the effect channels
after every video frame.

| Event | Races | Frames | Readings exact | Shortcuts taken |
|---|---|---|---|---|
| drag | 15 | 2,682 | 10,477 | 0 |
| drift | 15 | 107,105 | 383,388 | 0 |
| time trial | 10 | 35,092 | 124,113 | 0 |
| circuit | 26 | 186,772 | 728,500 | 76 |
| lap knock-out | 14 | 12,855 | 50,356 | 11 |

None is apart: 344,506 frames and 1,296,834 readings. 21 more races, with the opponents' force lowered to see them
beaten, are exact too (46,158 frames). All the events but the drifts have light traffic. What these races show:

- **A lap knock-out has no catch-up**, as a sprint has none: `CatchUp_ScaleSpeed` knows only `Race_IsCircuit` and
  `Race_IsDrag`. The opponents neither wait for the player nor are pushed when behind.
- **A lap knock-out puts out one car a lap.** As the line is run, the car alone with the most laps left is finished;
  an opponent's entity is taken away. The simple pilot is put out on the first lap of all 14 events. With the
  opponents' force at 6/256 it won one of them, the others leaving one by one.
- **A shortcut is taken a point further on.** On the frame an opponent enters or leaves a branch, it aims at the point
  after the one it steps to (`track_walls.c`, `point++`), and only then follows the branch as any other path.
- **Four spawn points sleep.** Their placement lacks `STATUS_RUN`, so `World_RunEntities` passes them over, and
  `Render_AddEntities` runs them itself when their sector is drawn: segment 9 of Old City, 7 of Archway, 6 and 7 of
  the reversed Fairground Drag. Their counter goes down only while the player looks their way, and their vehicle is
  made after the others have moved.
- **A frame with nothing to draw ends within one video frame.** Met once, in a drift: the step falls to 237 and
  `gFrameRate` is held at 100. The state read in it is that of the frame before, buttons included.

A race with fewer than three opponents hangs at its start unless `gRaceResults.order` is set as `Results_PlaceCars`
does. The events were set by writing memory, not opened from the career's menus; the player's parts were level 3 in
two events out of three, the starting ones in the others. Two long drifts were stopped at 40,000 video frames, before
their last sound. On an emulator.

**What a race frame draws, worked out.** `scripts/drawn_sectors_model.py` follows the renderer from the camera to the
mark it leaves on the entities (`FLAG_DRAWN`), and `scripts/probe_drawn_sectors.py` compares it on the career's eighty
events:

1. `Render_ListBoxes` starts from the camera's sector (or its `drawn`) and gives a box of the screen to each open side
   seen through a box, five steps away at most. An end nearer than 64 units is cut there, and its box then reaches the
   window's edge on that side. The list grows while it holds twenty boxes or fewer: 26 is the most met.
2. `Render_MergeBoxes` makes one box of those of a same sector, from the leftmost to the rightmost. A sector's group
   has room for seven. Seen more often, as once in City Hall, it spills into the next sector's group, and the game
   reads it back.
3. `Render_DrawBoxes` draws them from the last to the first. The entities of a sector with a corner nearer than 512
   units wait for a second pass, over the whole picture, unless the side it is seen through has the flag 0x800.
4. An entity ahead of the eye, nearer than 9,999 units (125 m) and not wholly above or below the window is marked,
   **whatever its place from left to right**. A piece of the track is drawn as a box of its own up to 13,999 units.

| Compared on mGBA | Count | Apart |
|---|---|---|
| Lists of boxes, every sector, rectangle and step | 344,506 | 0 |
| Marks of the scenery | 2,677,722 | 0 |
| Marks of the opponents and vehicles, by the record they take a frame later | 441,521 (150,484 in sight) | 0 |
| Frames of the races driven again with their own camera and drawing | 344,426 | 0 |

A frame draws 8.4 sectors on average. What it showed:

- **A side too far ends its sector's walk.** One end further than 0x6000 units ahead, and `Render_AddBoxes` leaves:
  the sides after it in the sector's list are not looked at, even near ones.
- **The near cut divides by one too many.** `Render_DivideLong24` takes entry n of the table, 2^24 / (n + 1): the edge
  of a box cut near the eye moves by a few pixels. A plain division gives one list in four hundred wrong.
- **The scenery keeps its mark out of sight.** Only its own routine clears it, and the renderer calls that routine
  only when it comes to the sector.
- **Read in the middle of the drawing, a box names another sector.** `Render_DrawBox` writes the chained sector, or
  the one seen through a floor, in the box while it draws it: 3,563 frames were read then.
- **A finished opponent disappears at the end of its path.** `Car_RunOnPath` takes it out of its sector's list, and
  does not put it back once `Car_FollowPath` answers 2. It stays where it stopped, drawn no more, and the cars still
  meet it.
- **A mark read too early.** The drawing comes to an entity, its routine clears the mark, then the mark is set: 23
  marks of the scenery were read before that was done, never in two frames running.
- No track uses the hidden plane (0x40) nor a sector inside another (`inner`).

`simulate_race.compare_exact` takes only the first frame's camera from the recording: the camera, the action camera's
triggers (104 frames in view 7), the sectors drawn, the marks and the four sleeping spawn points are worked out. 26
shorter recordings, most with weakened opponents, are exact (49,969 frames), and so are four
races of the underground mode played again. On an emulator.

**The races seen from the car.** With the CAMERA option at 1 (view 0), the horizon goes round a loop of one frame: the
camera lowers the picture's centre by `gHorizonLine`, kept within 64 lines, then `Entity_TransformFromCorners` works
out the car's transform and leaves in `gHorizonLine` what the next frame's camera reads. In a race that transform is
the body's orientation (`gSkipGrounding`), so the car's model is enough. `drawn_sectors_model.Race` follows it, and
the eighty events raced again in that view (`probe_drawn_sectors.py --bumper`) are exact:

| Compared on mGBA, seen from the car | Count | Apart |
|---|---|---|
| Frames driven again: cars, vehicles, camera and horizon | 399,451 | 0 |
| Lists of boxes | 399,531 | 0 |
| Marks of the scenery, opponents and vehicles | 3,585,660 | 0 |
| Readings of the sound driver's effect channels | 1,247,486 | 0 |

A frame read before its drawing is over is told by the game's own lists, `gEntitiesAdded` and `gDrawListFirst`: 135
marks of the scenery were read so. A vehicle that a sleeping spawn point makes as the drawing comes to it is drawn
from the next frame on only.

The horizon went from -67 to 68 lines before it is kept within 64. 100 frames were seen from the action camera, which
gives the view back to the car. The whole race is thus worked out from its first frame in both views the option
offers.

**The pixels of the track, worked out.** `scripts/sector_pixels_model.py` draws the sky, the walls, the floors and the
ceilings of a frame as the renderer does, and `scripts/probe_sector_pixels.py` compares the page byte for byte. The
probe stops the game as `Render_DrawBoxes` is called, reads the page, has the routine draw without the entities
(`World.routines` at 0, which `Render_DrawBox` itself tests) and reads the page again.

| Compared on mGBA: 30 tracks, the two views of the CAMERA option | Count | Apart |
|---|---|---|
| Pages, every byte | 1,558 | 0 |
| Bytes the drawing changed in them | 41,260,289 | 0 |
| Skies (`Sky_DrawBand`), where they are drawn | 1,514 | 0 |

They hold 14,155 walls (270,233 columns), 9,249 floors and 1,202 ceilings (163,990 rows).

- **Two pixels at a time, each way its own.** A wall's column is two pixels wide, its left pixel from the texel at its
  left edge and its right pixel from the one at its middle; it is left undrawn only where both texels are 0. A floor's
  texel covers two pixels.
- **A wall has no perspective down, a floor has it every 16 texels.** A wall's column steps evenly through its texels.
  A floor's row of 32 texels or fewer is even from end to end.
- **The end of a long row may come from elsewhere in the texture.** Its last 16 texels are aimed at their own end even
  when fewer are left. That end can lie past the horizon: the depth's inverse is then negative, and the game reads
  before `sReciprocals`. Four texels of one page showed it, and the model reads the same bytes.
- **The walls kept for after the sector seen through it** are told by eight bits, counted from the sector's
  last wall: one more than seven walls before the last would be lost.
- **No sky without an open sector.** `World.skyShown` is set when a sector looked through has no ceiling; under a roof
  the page keeps what it had. The sky's picture is drawn one line short, and what is above it, and below it down to
  line 64, is cleared 32 bytes at a time.

- **A side that names a picture may be an opening.** Bit 0 of its flags says so, and no wall is drawn: 681 of the
  4,184 sides that name one, in the five worlds. 16 more belong to sectors that a chain of others stands for.
- **The drawer of a wall looks at no kind of page**: 32 walls name a floor's page and read it through a table that is not
  its own (model spec [§8fd](../specs/NFSU2_MODEL_FORMAT.md)).

**Every picture of the walls, seen.** A race shows the walls it passes. `scripts/probe_wall_pages.py` holds the game as
`Render_DrawBoxes` is called, puts the eye before a wall of each picture that a city names, and has the cartridge draw.
The 144 pictures that a wall can show were drawn, on 220 pages, no byte apart. Among them are 55 of the 57 pages with a
bent table that only the first, second and fourth cities name. Of the two others, 94 is named by an opening alone, and
173 by one wall that uses the straight part of its table. The played pages above, 30 tracks in both views, showed
53 of the 57. Two more, 107 and 112, stand where a race could pass, and 92 in a room that nothing leads to: at least
24 sectors of the four cities are so.

The entities drawn over it are `scripts/entity_pixels_model.py`'s (below). On an emulator.

**The pixels of the entities, worked out.** `scripts/entity_pixels_model.py` draws the frame again with what stands in
the sectors, as `Render_DrawBox` does when `World.routines` is set, and `scripts/probe_sector_pixels.py` stops the
game a third time, as its own drawing ends, to compare the whole page.

| Compared on mGBA: 30 tracks, the two views of the CAMERA option | Count | Apart |
|---|---|---|
| Whole pages, every byte | 1,623 | 0 |
| Bytes the entities changed in them | 2,388,513 | 0 |
| Models drawn (`Render_ModelEnd`), their polygons | 2,429, 60,263 | 0 |
| Stretched pictures (`Render_DrawScaledPicture`) | 779 | 0 |
| Pieces of the track drawn as sectors | 1,227 | 0 |

- **Where in the frame.** A box whose sector has no corner near the eye draws its entities with it, after the sector
  seen through it and before its walls kept for later; the others wait for a second pass over every box, after the
  whole scenery. Each entity is listed once a frame (`gEntitiesAdded`), from the farthest to the nearest.
- **A model is drawn a texel a pixel, nothing left out.** Its points are turned by its ground record's transform; a
  polygon is drawn when it turns towards the eye, cut to the rectangle (the left and right first, then the top and the
  bottom) and filled row by row from its highest point, the two sides stepping one edge at a time. Texel 0 is drawn
  like any other.
- **A picture is drawn two pixels a texel, texel 0 left out.** It covers its size on the screen; it is written a byte
  at a time to video memory, which puts the byte in both halves of the halfword.
- **An entity drawn over the whole width leaves the rectangle so** for the walls its box draws after it.
- **The routines of what sleeps run as the list is made**; the model draws the entities as they are once the frame is
  drawn, which the probe reads.

On an emulator.

**The pixels of the garage, worked out.** The garage draws its room with the race's renderer: `GarageScene_RunFrame`
fills the page's lines 22 to 125 with colour 1, then calls the IWRAM frame routine. `scripts/probe_garage_pixels.py`
walks the menus as `probe_menu_saves.py` does, with seeded random buttons, and stops the game in the garage as
`probe_sector_pixels.py` does; the same two models draw the room and the car.

| Compared on mGBA: 30 walks, 18 of them into the garage | Count | Apart |
|---|---|---|
| Pages without the car, every byte | 1,012 | 0 |
| Bytes the room's drawing changed | 14,487,894 | 0 |
| Whole pages, every byte | 1,012 | 0 |
| Bytes the car changed | 3,698,473 | 0 |
| Models drawn, their polygons | 1,017, 26,947 | 0 |

The pages were taken in the garage's panels 0, 1 and 3 (275, 215 and
522). The room is one box, a floor drawn twice a page (2,024 floors, 109,486 rows), no wall and
no ceiling; the car is the only entity.

- **A frame drawn while the room is made again.** When the car is changed, `World.boxes` is 0 for a frame: the
  renderer reads its box, then a plane, from address 0, in the BIOS. The probe counts these frames apart (13) and
  checks that they change no byte of the page; the model does not read the BIOS.

On an emulator.

**The garage's panel 2, measured by writing memory.** Panel 2 (`PANEL_UNUSED_2`) is one nothing in the game reaches:
no store in the sources, which rebuild the cartridge byte for byte, writes 2 to `garageMode` (context `+0x482`). The
code still runs it: `Garage_Run` draws the room and the car as for the car's menu, `Garage_DrawCarPanel` draws nothing
for it, `Garage_DrawFrame` draws the hint BACK alone, and B goes back to the car's menu. With `--unused-panel`,
`probe_garage_pixels.py` writes 2 into `garageMode` whenever the walk is on the car's menu (panel 1), and compares the
pages in the same way.

| Compared on mGBA: 26 walks, 14 of them into the garage, panel 2 written 1,575 times | Count | Apart |
|---|---|---|
| Pages of panel 2, every byte | 1,243 | 0 |
| Pages of panel 0 on the same walks | 157 | 0 |
| Bytes the room's drawing changed | 21,324,766 | 0 |
| Bytes the car changed | 5,431,727 | 0 |
| Models drawn, their polygons | 1,400, 39,330 | 0 |

The room and the car of every garage panel are compared. What the frame draws over them, a hint and a title, is
the subject of the next paragraphs. A measure made by writing memory, on an emulator.

**The garage's texts, worked out.** After the room and the car, a garage frame writes over them on the same page:
`Garage_DrawCarPanel` by the panel (`garageMode`), then `Garage_DrawArrows` on the cars' list only; on the looks
(panel 3) `CarMenu_Run` draws its menu (`CarMenu_Draw`) after the room and before it reads the buttons.
`scripts/garage_text_model.py` draws them over the page the renderer left:

- the cars' list (0): once the panel's wait is at most 2, the car's name small at (120, 24), blinking white and green
  by `gRaceFrames`, "????" for a locked car whose row hides its name, NFS large and green for an NFS car; its state in
  red at (120, 40), locked, owned or "COST n PTS" (`Car_GetLockState`: the car's gate against `carProgress`, gate 99
  by the distance driven); the three gauges' labels at x = 60; the arrows (pictures 196, 197) at 100 less and 124
  plus half the name's width while the wait is below 0;
- a car's menu (1): the name in red at (8, 28), then VISUAL, PERFORMANCE and RETURN TO EVENT GRID, 12 lines apart,
  blinking under the cursor, VISUAL grey for the list's last two rows, the last grey outside a career race;
- panel 2: nothing;
- the looks (3): the name, then the menu's rows (`sGarageMenus`, `sGarageRows`; a body kit's row grey for the cars
  4, 9 and 13), or the level tried at y = 116 (its option centred with its step's number, a picture for locked,
  fitted or not, the large arrows dark at either end, PART IS LOCKED or UPGRADE INSTALLED under it); the hints.

With L or R held the frame ends before the car's panel (the looks draw only their hints).
`probe_garage_pixels.py --texts` reads what they read once the renderer has drawn, lets the frame finish (until
`gFramePhase` moves on) and compares the page.

| Compared on mGBA: 26 walks, 14 of them into the garage | Pages | Apart |
|---|---|---|
| The cars' list (0) | 443 | |
| A car's menu (1) | 124 | |
| The looks (3) | 452 | |
| All, every byte | 1,019 | 0 |

Counted apart: 7 pages that are the model's with the blink's next count (the interrupt came between
the probe's read and the drawing); 1 page on the cars' list with the wait at 2, read while the next frame was
drawing the garage's frame over it (each byte the finished frame's or the picture's). Not compared: 183 frames
with a fade running, 12 that outlast 20 video frames, 0 where B leaves the looks (the renderer
then runs again over the page).

**The garage's frame** (`Garage_DrawFrame`, `legal_screen.c`) is drawn on both pages, so it stays on screen while
the renderer redraws the middle: two bands of the picture `gPictureBuffer` holds (picture 65 on every page read),
(0, 0) 216 by 20 and (15, 144) 224 by 15, copied by `Pages_CopyImageRect`; then, with `titleAsLine` set, the title
large at (20, 3), the points and the car or the star, and the hints, each through `Text_DrawLine` and
`Pages_Blit2Picture`. The title is GARAGE, SELECT CAR in a link game (no points then). The hints: on the cars' list
PURCHASE until a car is owned (or while `gFirstCarBought` is set), then BACK with UPGRADE for an owned car or
PURCHASE; BACK alone on panel 2; BACK and SELECT elsewhere.

It is drawn when the garage opens, when A or B changes the list for the car's menu and back, when a car is bought,
and on the list once the panel's wait reaches 1 after a move. Entering and leaving the looks do not draw it: the
looks show the car's menu's frame, title GARAGE. The frame's VISUAL title (for `garageMode` 3) is never drawn: no
caller runs with that panel, and panel 2's BACK only with memory written. `garage_text_model.frame` draws it;
`probe_garage_pixels.py --texts` compares the bands (the top 20 lines and the 16 from 144) of each page.

| The frame's bands, on the same pages | Pages |
|---|---|
| Exact, drawn with what the page reads (the looks with the car's menu) | 982 |
| Exact, drawn for another row: the row just moved, the wait above 2 | 37 |
| Apart | 0 |

On an emulator.

**The pixels of the title film, worked out.** `TitleScene_RunFrame` draws a track with the race's renderer: the
world's entities run, the view placed, the other cars' lamps, the sky (`Sky_DrawBand`) and the IWRAM frame routine,
then the page's top 24 lines and its last 22 filled with colour 0xC1. `scripts/probe_title_pixels.py` boots the
cartridge, takes the language screen and stops the game every so many video frames of the film, as
`probe_sector_pixels.py` does.

| Compared on mGBA: 10 runs of 7,000 video frames from boot, a page every 5 to 37 | Count | Apart |
|---|---|---|
| Skies, where they are drawn | 2,112 | 0 |
| Pages without the entities, every byte | 2,112 | 0 |
| Bytes the scenery's drawing changed | 53,020,625 | 0 |
| Whole pages, every byte | 2,112 | 0 |
| Bytes the entities changed | 10,827,936 | 0 |
| Models (polygons), pictures, pieces of the track | 4,224 (67,948), 1,181, 1,168 | 0 |

They hold 14,576 walls and 11,422 floors. The bands of colour 0xC1 are filled after the page is read. While the world
is made ready, a frame may be drawn with `World.boxes` at 0, as in the garage (1 seen; the film has one track only):
`probe_sector_pixels.compare` counts such frames for every scene (`unready`) and checks they change no byte.

On an emulator.

**The pixels of the menu screens, worked out.** A list screen's drawer (`front_end_menus.c`, `front_end_states.c`,
`MiniGames_Draw`, `OptionsMenu_Draw`, `TwoRows_Draw`) copies `gPictureBuffer` over the page it draws on, then draws
its title at (20, 3), its rows 18 lines apart from (36, 28) and the button hints right-aligned at (230, 146); the main
menu adds the points at (208, 5) and the car or the star beside them. A row is gold (8), a locked mini-game grey (48);
the row under the cursor is white (0) while `MENU_BLINK_LIT()`, `((gFrameCount >> 3) & 7) > 2`, holds.
`scripts/menu_page_model.py` draws these pages again from what the drawer reads; `scripts/probe_menu_pages.py` walks
the menus at random on mGBA and compares them.

The count cannot be read before the frame. A front-end frame may last from less than a video frame to many of them (a
fade's tail, a background unpacked when a screen opens), and the interrupt moves `gFrameCount` on between two rows of
one page. So the probe plants a hook in its copy of the cartridge: `Text_DrawStyled`'s second to sixth instructions
become `ldr r7, =hook` and `bx r7` (r7 is already pushed and set again right after; the cartridge is full up to
0x78E8F0, out of a `bl`'s reach). The hook notes, for each text, `gFrameCount`, `gFramePhase`, the context's cursor,
window, shown, left and pending screens and the page drawn on, in a ring in the unused tail of the second page (words
only: a byte written to video memory fills both bytes of its halfword), then does the five instructions and jumps
back. The page drawn on is not always the phase's: a state opened in the frame (`RaceScene_Open`) chooses it again.

| Compared on mGBA: 39 walks of 260 buttons, 161,226 video frames | Pages, every byte | Apart |
|---|---|---|
| main menu | 3,446 | 0 |
| race now | 1,637 | 0 |
| options | 148 | 0 |
| mini-games | 771 | 0 |
| profile | 247 | 0 |
| mini-game pause | 1,663 | 0 |
| All | 7,912 | 0 |

Counted apart: 1 page that is the model's once one text takes the count just before the hook's, where the blink turns
(the interrupt came between the drawer's read and the hook's); 17 pages of a frame that opened a state, the next frame
drawing on the same page (7 of them no longer the model's when read); 12 frames that hand over to a state or a box,
120 that ask a box inside the frame, 3,829 front-end frames that draw no text, 14 with a buffer that holds none of the
packed pages. The buffer is not always the screen's picture: a mini-game's pause keeps the mini-game's (13 pages). Not
seen in these walks: race type, language, credits, after event, edit license.

These are the screens this first count holds; the other screens the walks reach follow, each with its own count.
On an emulator.

**The career's menus, worked out.** UNDERGROUND CHALLENGE (`ChallengeMenu_Draw`) and CIRCUIT (`CircuitMenu_Draw`)
write each label large and right-aligned at (84, y), then a progress gauge at (88, y + 4): picture 4, and picture
4 + n over it, n tenths full (`ChallengeMenu_DrawGauge`). Its percentage is `300 / count * done / 3` in whole numbers,
written right-aligned at (212, y + 2), with the star (151) at (218, y) at 100: one drag won of fifteen shows 6 %,
two 13 %. The circuit row counts the three levels' events together (fifty), BONUS one step for each mini-game spent
(`miniGamesSpent`, ten bits), and a mode with no event open (`eventsDone` 0xFF) counts none.

The events list (`EventsList_Draw`) writes the mode's title, then the map of the track under the cursor
(`Map_DrawCircuit`): the menus' model 0x4C textured with the track's map (pictures 204 to 218, 64 by 68), turned about
y by `gFrameCount << 4` over a tilt of 0x800 and placed at `sMapPosition` (0, 0, 200), drawn by `Render_ModelEnd` as a
race draws an entity's model, centre (0xBE, 0x50), focal 0x96. Then the arrows when the mode has more than nine
events, and nine events small, 12 lines apart: grey past the events done, white under the cursor (blinking only when
open), a tick (picture 225) after a won one. `scripts/menu_page_model.py` draws the map with
`entity_pixels_model.Scene.model`, the model's rotation given whole.

Two things the model needs the probe to read. The map's count is read after the title, and the title and the map can
each span an interrupt: a second hook, on the five instructions where `Map_DrawCircuit` loads `gFrameCount` (r0 set
again after them, r2 and r3 free until the next call), notes the count and `gFramePhase`, in one of two places by the
phase's parity, since a menu frame may end within a video frame and the next one draw its map before the probe looks.
And the window the polygons are kept to is the shared one at 0x03005580: the menus first set it to (0, 24, 239, 141),
but after some scenes its right edge is 240, and one walk in 39 drew all its maps a column wider.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| challenge | 1,073 | 0 |
| circuit | 939 | 0 |
| events | 2,681 | 0 |
| These three and the six above | 12,561 | 0 |

Counted apart: 1 page at the blink's edge, 38 with a buffer that holds none of the packed pages (they are explained
[below](#program-states), with the unpacking of a picture). The track choice's map (`careerRace` 0, `sTrackMenus`) is
drawn by the same code; it is compared below. On an emulator.

**An event's details, worked out.** EVENT INFO (`EventInfo_Draw`) and the random race (`RandomRace_Draw`) draw one
page: the title, the hints (drawn second, before the body), YOUR CAR at (16, 24) and the car's name in red (24) 8
pixels after it, then, from (108, 40), labels right-aligned in white and values from (112, y) in gold, 12 lines apart.
First the event's kind: DRAG or DRIFT, or for a circuit event its type from `sEventRecords` (CIRCUIT, TIME TRIAL or
LAP KO; any other draws nothing) with its LEVEL a line below; for the random race the mode's name, none for the
sprint. Then its name, and a line lower DIRECTION, OPPONENTS, LAPS (not for a drag) and TRAFFIC. EVENT INFO reads the
event's record by `gCareerMode` and `gEventIndex`, which its frame copies from the context's `gameMode` and
`eventIndex` only as the screen opens (`screenStarted` 0). Back from a race, the context's `gameMode` holds the race's
mode (`Career_TranslateMode`): a level-2 event's page is still drawn from `gCareerMode` 3 while the context says 0,
the circuit. The probe reads the globals once the frame is drawn: a menu's frame may have started, and copied them,
before the probe looks. The random race reads the context's `eventIndex`, `raceDirection`, `raceOpponents`, `raceLaps`
and `raceTraffic`.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| event info | 583 | 0 |
| random race | 466 | 0 |
| These two and the nine above | 13,610 | 0 |

**The mini-games in the walks, worked out.** `scripts/probe_menu_pages.py` follows the mini-games' screens as
`scripts/probe_minigame_pages.py` does, with its `Watch`: the frames of a walk shown to the same follower and compared
with `scripts/minigame_page_model.py`. Screen 32 (`MiniGameRules_Run`) explains the game named by `rulesGame`
(`+0x6F4`): 0 Nitrous Tuning, 1 a drag race, 2 a drift race, with the title from `sMiniGameTitles` (`rom:0x78CF3C`)
and the paragraphs from `sMiniGameRules` (`rom:0x78CF48`, sixteen words a game: a line's y, then its text, ended by a
y of 0). Opened before an event (`rulesFromEvent`, `+0x75C`), a drift's rules end with SCORE TO BEAT in gold,
right-aligned at x 120, and the record at x 124 (`sFixedRecords[eventIndex]` in the career, `gRecords[eventIndex]`
otherwise); a drag's end with nothing. Otherwise HI SCORE follows, Nitrous Tuning's best for game 0 and 0 for the
races. Only Nitrous Tuning's second paragraph goes a line lower in French, Italian and German. B's hint is drawn
unless the screen was opened from the career without an event.

A frame that hands over to a race may have its page cleared by the
race's opening before it is read (two pages, their top 51 and 68 lines all `0x1F`), so it is counted apart
(`frames_handed_over`): the program state still says "front end" then, and `gMainPhase` tells. A state other
than the front end makes the follower forget the screen's picture, whose palette a race replaces.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| the four games | 5,580 | 0 |
| the four screens that explain them | 962 | 0 |
| of which screen 32 (Nitrous Tuning, a drag, a drift) | 414 | 0 |
| the mini-games' pause (compared by both models) | 1,682 | 0 |
| palettes outside a fade | 5,977 | 0 |
| All the menu screens of `menu_page_model.py` | 13,610 | 0 |

Counted apart: 5 frames handed over to a race, 56 frames before the follower saw a screen open.
On an emulator.

**The name entry, worked out.** `NameEntry_Run` (screen 20, and the name entry's state) copies the background, draws
its title (HOMETOWN when the context's `keyboardMode` is set, else ENTER NAME) and its hints (A alone while
`Profile_Exists` fails and no letter is typed, A and B otherwise), and only then runs `NameEntry_Frame`, which
handles the button first: the eight letters of `nameTyped` small and centred from (125, 24), ten pixels apart, and
the cursor's frame from (40, 40), sixteen pixels a key (picture 24), or around one of the last row's three wide keys,
53 pixels apart (picture 23). So the hints read the letters typed before the button, and the letters and the cursor
the state after it. The letters go through `Text_DrawLine`, under the hook on `Text_DrawStyled`; the frame through
`Pages_Blit2Picture`, on both pages, texel 0 left out. A frame that ends the entry (END with a letter typed, or B
with none and a profile saved) returns before drawing the keyboard. The probe reads the letters and the cursor once
the frame is drawn, and takes a frame to end the entry only when it sets the exit code or asks for a screen: through
the fade that follows, the screen goes on drawing its keyboard.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| name entry | 426 | 0 |
| All the menu screens of `menu_page_model.py` | 14,036 | 0 |
| The mini-games' screens (`minigame_page_model.py`) | 8,224 | 0 |

On an emulator.

**The garage's parts, worked out.** PERFORMANCE (`Performance_Draw`, screen 13) and a package group
(`PackageGroup_Draw`, screen 14) draw before their frame handles the button. PERFORMANCE writes the title, the
points, the car's name in red at (36, 24), then eight of the ten groups of `sPackageGroups` (`rom:0x78E10C`) from
`menuScroll`, 12 lines apart from y = 40: the group's name right-aligned at 108, its points (`groupPoints`, `+0x282`)
right-aligned at 216 and `sPercentText` at 220, the row under the cursor blinking; then the arrows at (228, 40) and
(228, 124), lit while the list goes on that way. The points are summed as the screen opens
(`Performance_KeepGroupSum`), before it draws, so the probe reads them once the frame is drawn.

A package group writes its name as the title, the points, the car at (26, 24), the group's name and points at y = 36,
then from y = 54, 20 lines apart, a row for each package and one for the mini-game's prize (part `firstPart + count
* levels` of `sPartsForSale`, `rom:0x78E184`): the part's name right-aligned at 113; a picture at (124, y - 2), the
lock (70) while the level shown's part has a gate past `partsProgress` (`Catalogue_TestGate`) or, for the prize,
while its mini-game is not played (`miniGamesSpent`), else fitted (67) when the level shown in `gKeptProfile` is the
garage car's, or not (68); the level at 128; the level's name at 150, the part's text number plus the level
(UNMODIFIED for 0). Under the prize's row, COST 4 PTS. in red at (136, y + 14) when the level under the cursor is open
and its bit of `profileNibbles` not set (`Profile_GetNibble`); the small arrows (220 to 223) at (113, y) and (140, y)
beside the cursor's row, lit unless the level is 0, or the field's highest (`sFieldMaxLevels`). The gauges of both
screens are sprites. `Package_GetLevelToBuy` gives back its third argument: the level shown is the level bought.

A package group's first frame sets `groupFirstPart` and `packageField` before drawing. A look read before the
frame may be many frames old (a fade's tail), so the look names the screen the frame runs (the screen left while
`changePending` is set, not the one asked for), and a screen drawn that is not it is taken as opening.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| PERFORMANCE | 159 | 0 |
| package group | 243 | 0 |
| All the menu screens of `menu_page_model.py` | 14,438 | 0 |
| The mini-games' screens (`minigame_page_model.py`) | 8,224 | 0 |

On an emulator.

**The profile and the statistics, worked out.** VIEW PROFILE (`ViewProfile_Draw`, screen 25) and PLAYER STATS
(`PlayerStats_Draw`, screen 30) draw before their frame handles the button, and draw no points. VIEW PROFILE writes,
large, four labels right-aligned at 148 (colour 0) and their values left-aligned at 156 in gold, at y = 28, 64, 82
and 100: `gProfileName` (`0x03005530`); the cars owned (`Car_CountOwned`, the bits of `ownedCars`, `+0x1F4`) then
`sSlashText` and 18; the events done (`Career_CountEventsDone`, the modes' `eventsDone` but those at 0xFF) out of
80; the career's percentage (the same sum times 100 over 80) then `sPercentText`. Its hints are BACK and EDIT NAME.

PLAYER STATS writes, small, the statistics from `menuScroll` to `menuEnd`, 12 lines apart from y = 28: the label
from `sStatTexts` (`rom:0x78D51C`) right-aligned at 124 in colour 0, the value left-aligned at 132 in gold. The rows
skip the eighth counter: they read `stats` (`+0x75E`) 0 to 6, then 8; the ninth row is the ride style. With
`gMetricUnits` (`0x03000050`) the distance and the fastest speed are multiplied by `0x1999` and shifted by 12, a
little under 1.6 (100 miles show as 159 km). The distance carries `sDoubleSpaceText` and `sKmText` or `sMilesText`;
the speed's unit (`TEXT_UNITS_KPH` or `TEXT_UNITS_MPH`) is a second text at 156. The ride style is worked out as the
row is drawn (`Car_GradeParts`, written back to `stats[9]`): each of the current car's `partLevels` but slots 6 and 7
graded 0 to 3 against two steps of `sPartLevelSteps` (`rom:0x78E0DF`), the best grade, or 4 when all nine are at 3;
it names UNIMPRESSIVE, DECENT, SWEET, IMPRESSIVE or OUTSTANDING.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| VIEW PROFILE | 105 | 0 |
| PLAYER STATS | 55 | 0 |
| All the menu screens of `menu_page_model.py` | 14,598 | 0 |
| The mini-games' screens (`minigame_page_model.py`) | 8,224 | 0 |

On an emulator.

**The challenge's list, worked out.** The BONUS list (`ChallengeList_Draw`, screen 39, from CHALLENGE) draws before
its frame handles the button, and draws no points. It writes the title BONUS and the arrows at (20, 28) and
(20, 124), the up arrow lit while `menuScroll` is past 0, the down one while `menuEnd` is at most 9; then, small,
12 lines apart from (36, 28), the rows from `menuScroll` to `menuEnd` of ten. Each row is one text built in a buffer:
the kind from `sEventKindTexts` (`rom:0x78D894`, ENGINE TUNING, NITROUS, DYNO RUN, PRESSURE TUNING) by row % 4,
`sSpaceText`, then row / 4 + 1. A row is open (`EventSlotLocked`) when the mode ((row + 4) % 10) / 2 has done its
fifth event (an even slot) or its tenth (an odd one), `eventsDone` at 0xFF counting as none: open rows are gold,
others grey (0x30); under the cursor an open row blinks and a closed one is white. A row whose mini-game is spent
(`miniGamesSpent`) gets the tick after its text, 4 pixels on (`Text_Width` of the small style).

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| The challenge's list | 13 | 0 |
| All the menu screens of `menu_page_model.py` | 14,611 | 0 |
| The mini-games' screens (`minigame_page_model.py`) | 8,224 | 0 |

On an emulator.

**MULTIPLAYER, worked out.** The link's first screen (`LinkSetup_Run`, screen 33) follows the lobby's step first
(`gLobbyChoice`: the players' names copied once the session opens, the race set up once the host has pressed A),
then draws (`LinkSetup_Draw`), then handles B. It draws no points. It writes the title MULTIPLAYER, then, large,
centred at 120, in colour 0: ACCEPT at y = 64 when `Lobby_IsHostConnected` (`gLastExchange`, `0x030061BC`, at 0, and
`gLinkStatus` (`0x03006550`) flags with both `SERIAL_OPEN` and `SERIAL_HOST`), the hints then adding SELECT to BACK;
else CONNECTING..... At y = 82, `TEXT_PLAYERS_CONNECTED1 - 1 + playerCount`, or WAITING FOR PLAYERS with none.

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| MULTIPLAYER | 40 | 0 |
| All the menu screens of `menu_page_model.py` | 14,651 | 0 |
| The mini-games' screens (`minigame_page_model.py`) | 8,224 | 0 |

One console, no cable: the walks see only CONNECTING.... and WAITING FOR PLAYERS. The host's ACCEPT and the players
counted are drawn by the model from the code, and two linked emulators show them
([the link, played](#the-link-session-multiplayer)). On an emulator.

**A page drawn while a picture unpacks.** The probe reads `gPictureBuffer` once the frame is drawn, to
know which packed page the drawer copied (`ShownPage_CopyImage`). On 49 pages (circuit,
event info, events, challenge, VIEW PROFILE and the mini-game's pause) the buffer holds no packed page whole: it
is the screen's own page but for its first bytes (up to the fourth line), which are the first bytes of
another packed page, the next screen's. `Picture_Decode` unpacks a page from its start, and it has already begun
when the probe reads. Drawn on the screen's own page, all 49 are the model's. The probe takes a buffer that is a
packed page's first bytes then another's last as the second one, the one the frame drew on, and counts such reads
(`unpacking`, 53, some of them on the mini-games' screens, which their own follower compares).

| Compared on mGBA: 39 walks of 260 buttons, 161,261 video frames | Pages, every byte | Apart |
|---|---|---|
| Pages whose background was being unpacked | 49 | 0 |
| All the menu screens of `menu_page_model.py` | 14,700 | 0 |
| The mini-games' screens (`minigame_page_model.py`) | 8,224 | 0 |

No front-end page is left out for its background. On an emulator.

**The track choice and its map, worked out.** The menus' walker
(`probe_menu_saves.py`) backs out of the race screens (`RACE_SCREENS`) unless asked to go on.
`probe_menu_pages.py --races` lets the walk go on through RACE NOW's custom race, the race type,
the track choice and the races themselves. The track choice (`TrackChoice_Draw`, screen 3) writes RACE NOW, then the
map of the track under the cursor (`Map_DrawCircuit`, the same as the events list's, with `careerRace` 0: the track
of the mode's menu, `sTrackMenus`), then the arrows when the menu has more than nine tracks, then the tracks, small,
12 lines apart from (36, 28). A track is open when its gate (`sTrackGates`, `rom:0x77C488`, twelve a menu) is set in
the context's `progressGates` (`+0x264`): open tracks are gold, others grey; under the cursor an open track blinks
and a closed one is white. Every track of the seven menus has a map, so every page compared carries one.

| Compared on mGBA | Walks, video frames | Pages, every byte | Apart |
|---|---|---|---|
| The track choice, with its map (`--races`) | 39, 163,156 | 607 | 0 |
| All the menu screens but the custom race's (`--races`) | 39, 163,156 | 9,513 | 0 |
| The mini-games' screens (`--races`) | 39, 163,156 | 5,379 | 0 |
| All the menu screens (the walks without `--races`) | 39, 161,261 | 14,700 | 0 |

On an emulator.

**The custom race's settings, worked out.** After the track choice, RACE NOW's custom race shows its settings
(`CustomRace_Run`, screen 4), drawn by the generic menu (`MenuRows_Draw`) before the buttons are handled. It writes
RACE NOW, then each of the context's `menu.rows` (`+0x4F4`, sixteen bytes a row: label, lowest, highest, shown, kind,
`isList`, the list's texts), the label large at (40, 39 + 18 i), blinking under the cursor, and the value in gold at
140: the number shown, or the text the row's list gives for it. On the first frame (`screenStarted` 0) the rows are
set by the mode before the drawing: the direction always (`sDirectionTexts`); the laps (1 to 4) for a circuit, a
drift, a time trial and a free run; the opponents (1 to 3) for a lap knock-out; the traffic (`sTrafficTexts`) for a
circuit and a drag outside a link game, a lap knock-out, a time trial and a free run; the catch-up row
(`TEXT_CATCH_UP_UNUSED`, `sCatchUpTexts`, `rom:0x78D540`) for a circuit and a drag outside a link game and a lap
knock-out. A sprint has no settings. Later frames draw the rows the context holds; left and right change the value
under the cursor only after the drawing, so the rows read before the frame are the ones drawn.

| Compared on mGBA | Walks, video frames | Pages, every byte | Apart |
|---|---|---|---|
| The custom race's settings (`--races`) | 39, 163,156 | 292 | 0 |
| The track choice, with its map (`--races`) | 39, 163,156 | 607 | 0 |
| All the menu screens (`--races`) | 39, 163,156 | 9,805 | 0 |
| All the menu screens (the walks without `--races`) | 39, 161,261 | 14,700 | 0 |

Every front-end screen both kinds of walks reach is modelled. On an emulator.

**State 0, the logos** (C, `logos.c`): one stage a picture, from the
tables at `rom:0x786C60` (pictures 18 and 17, -1 after the last) and
`rom:0x786C6C` (banks 4 and 3). `gState.stage` (`+0x02`) is the stage
and `gState.timer` (`+0x04`) its frames: 300 for stage 0, 480 for the
next, a palette fade in over the first 60 and a fade out at the end. A
new stage's picture is decoded if packed and copied onto both pages;
stage 0 adds the language's line (pictures 41 and 224 French, 43
Italian, 42 German), stage 1 three lines of text (strings `0x14C` to
`0x14E`). After the last stage, state 1.

**State 2, the language choice** (C, `language.c`): flags 200 to 203
in a square (English and French above, Italian and German below). The
context's `menuCursor` (`+0x3F8`, signed) holds the choice, bit 0
the column and bit 1 the row; the chosen flag blinks with the frame
counter's bit 4 and the choice is written to `gLanguage` every frame.
Up and down change the row, left and right the column, A starts the
fade out; input is read from frame 16 to 419 of `gState.timer`, and at
480 the save is written and the program returns to state 0.

**The results' step.** `gState` also holds a signed halfword at
`+0x14` (`gState.step`), which the results, the name entry and the mini-games use as they
like. The results' pages of `race_phase.c`, one a race mode, share one shape:

```c
switch (gState.step)
{
case 0:            /* the summary, under the mode's name */
    Results_DrawSummary(world, modeName);
    break;
case 1:
case 2:            /* the menu over it */
    ResultsMenu_Draw(world);
    break;
}
Results_DrawFinishTable(world, modeName);   /* the finish table, every frame */
```

### A screen and its pictures

Every state's routines are handed the **world** (`struct
World`, `world.h`), which serves a screen as it serves a race: the asset store at `+0x00`, the
picture directory at `+0x20`, two palette banks at `+0x30` and `+0x34`,
the view and its page (`gRaceView`) at `+0x50`, and the sprite group at
`+0xA4`. There is one, `gShownScreen` (`0x030000C0`).

- **Opening** (C, `background.c`): `Background_Open(world, picture,
  bank, group)` sets the phase to 1, starts the fade in, fills the
  world from the template at `sScreenTemplate` (`0x08786BF8`), points it at bank `bank` of
  `sPaletteBanks` and at the menus' `sPictureDirectory`, loads the
  palette, decodes the background (if packed) into the buffer behind
  `gPictureBuffer` (`0x030059C0`), copies it to both pages and builds the sprite group
  unless `group` is `0xFFFF`. `Background_OpenInBank1` uses bank 1;
  `Screen_OpenMenuBackground` repoints the world and redraws without the template;
  `Screen_OpenFromScene` opens a screen from the scene description behind
  `gSceneDescription` (`0x030057D0`).
- **The pages** (`gDrawPages`, `0x03006670`): the line width in bytes, the height,
  then the two pages at `+0x0C` and `+0x10`. Whole pages, rectangles and
  buffers are copied or filled through the routines behind `gIwramCopy` (`0x03006700`)
  (copy) and `gIwramFill` (`0x030066FC`) (fill), through `Memory_Copy`, or through two
  blitters: `Iwram_Call6`, which runs a routine of the IWRAM renderer by
  its index (here `Render_CopyRect` (`0x0814D578`)), and `Picture_DrawKeyed` (C, `draw_pages.c`).
- **Pictures** (C, `picture_draw.c`): a menu picture is a 36-byte entry
  of the directory: flags at `+0x02` (bit 6 for LZSS), offset into the
  store at `+0x08`, width and height at `+0x0C` and `+0x0E`.
  `Picture_Draw` clips a picture to the window (lines 16 to 143) and
  hands one that may cross a side to `Picture_DrawClipped`, which clips
  all four sides and blits; the others draw a picture whole, a
  rectangle of it, or row by row, onto one page or both.
- Two copies hand their routine the wrong source (a packed picture's raw
  bytes, or a page over the buffer): slips the C keeps.

### The world's entities

The world (`struct World`, at `gShownScreen`
(`0x030000C0`)) keeps an array of 164-byte entity records at `+0x3C`: first the
track's placements, `+0xF8` of them, then a pool of `+0xFA` (32 in every
race measured; model spec §8dc). Each of the `+0xDA` sectors keeps the
head of a list at `+0x0C`; an entity is chained through its `+0x02` and
stands in the sector at its `+0x78`. A record's `+0x08` holds its flags
(bit 0 in use; bits 0 and 1 both to be run), `+0x4E` its type, which
picks its routine in the table at `sEntityRoutines` (`0x08786D48`), and `+0x8C` a block it
owns (a car's state, for a car: its place at `+0xC0`).

C (`entities.c`): the array set up from the placements, the blocks
given back, a free pool record handed out (`Entity_Allocate`), an entity
linked into its sector or out of it, every running entity's routine run.

Three routines of the table (C, `entity_triggers.c`) show its pattern:
an entity's `+0x4A` is its state, 0 before it is set up (`Entity_PutOnGround`,
or `Car_SetUpEntity` for a car), 1 while it runs, 2 and 4 once a car's race
is over. The proximity trigger (`Trigger_RunProximity`) calls
`Camera_FollowEntity` (`0x081004D8`) with 0x80 while the player's car is within 181 whole units
(squared distance in units of 4096 at most 0x7FFF) and the mode
`gViewMode` (`0x030057A8`) is not 7; farther, if it is the entity followed
(`gFollowedEntity`, `0x030060BC`) in mode 7, it lets it go and sets the mode back to 0 or 2.
A car (`Car_RunOnPath`) is moved by `Sector_RemoveEntity` and `Sector_AddEntity`,
stopped when `Car_FollowPath` answers 2 outside display states 0, 1, 6 and
11, marked in its flags (`+0x0A` bit 0) when it is the player's, and has
its rims drawn when `Math_IsTurnSideways` answers for its heading.

A racing car's entity is set up by `Car_SetUpEntity` (C, `car_entity.c`):
a state block of 0x4F8 bytes is allocated and hung at `+0x8C`; the
entity goes to its placement (world `+0x38`); the block's first word is
the heading in 2608ths of 2^15 a turn step; `+0x40` and `+0x44` are ten
times the handling record's `+0x0C` and `+0x08` times its `+0x00` over its
`+0x10`; neutral (gear 1); the race's laps at `+0xDD` and `+0xDE`; a random
value 0 to 15 at `+0x4F4`; its lane at `+0xD8` (2 in race mode 13 or
where `Race_IsModeFourteen` answers); four body corners (x of -32 and 32, z of
85 and -42) for `Car_PutCornersOnGround`; ten words at `+0x3F8`, all `gForcedPartLevel` (`0x03006150`)
when it is not negative, else the first car's; the handling of record 14
then its own through `Car_SetUpHandling`, with `Race_BracketPhase` between;
each wheel's grip (`+0x80`) times 5/4; settled by `Car_SettleInPlace`; flag
0x20; the player's rims set up. Other routines of the table pass an
entity on to `Traffic_RunSpawnPoint` or `Traffic_RunSpawnPointAhead`, or
only answer 1.

**The laps** (C, `car_checkpoint.c`: `FinishLine_Run` and the checkpoint): a car state's `+0xDC` holds the lap's stage
in bits 0-1 (1 past the first three lines of the path, 2 on reaching its last four, `path_lines.c`; forced to 2 in the
races of `Race_IsSprint` and `Race_IsDrag`), bit 2 while the car stands on the checkpoint and bit 4 on the finish
line. On the line, at stage 2, a lap is done: its best lap (`+0xCC`) and the lap's start (`+0xD0`) are kept in frames,
`+0xDD` (laps left, copied to `+0xDE`) counts down, and at none left the entity's state becomes 2; in
`Race_IsLapKnockOut`'s races the frame goes to the context's `+0x3CC` and the first to finish gets -1 in `+0xD4`, and
the car with the most laps left, alone with them, finishes too. An entity of type 22 (`Burst_Spawn`; only a thrown
object asks for one, so none is ever made) is spawned 0x2000 above another, with a random `+0x70` of 512 give or take
256, or 0x300, or as a pair 0x8000 apart. The world's track nodes (`track_nodes.c`): points at `+0x10`, nodes at
`+0x14`, edges at `+0x18`; a strength over the squared distance from an entity is written onto the edges round each
node's points, held under 0x1000. Two entity routines spread a rising value that way (`Burst_Run`,
`Burst_RunLooping`): their animation time (`+0x44`, in 256ths of a frame, as the renderer adds its high byte to the
sprite's frame) grows by the frame's step / 4, or by 0x80, with event sound 7 as it starts, and (end - time) * 4 goes
out from the node of their sector, the end being 256 times the frame count (`+0x10`) of their picture; at the end the
first is taken out and the second starts again, both spreading 0 first.

**The ground and the track map** (C, `track_ground.c`, `track_map.c`): a sector is a track node (48 bytes),
which another node can stand for (`+0x20`, when its `+0x08` is 0 and bit
5 of `+0x12` clear). The ground's height at a place is its first point's
`+0x38` plus the node's `+0x26` (plus a plane's and an edge's `+0x06` on a
plane of the world's `+0x1C`, 20 bytes) moved along the plane by
-(dx * nx + dz * nz) / ny, 1/ny read from the table at `sReciprocals` (`0x0875B738`); it is
given in 256ths, and can be taken at a place ahead of another (the IWRAM
sector search finding its sector). A quad's normal is worked out in
doubles and scaled to 4096 (`Quad_GetNormal`, called by nothing). A wall from one point to the next is met
within a squared distance (`Wall_PushOut`): the way out is kept at `gWallWayOut` (`0x03006508`) and the
depth at `gWallDepth` (`0x03006510`). The track can be drawn as lines into a bitmap (each
node's outline at 1/40 scale round a place, sides shown by bit 12 of
their edge's `+0x0E`), clipped to 1..239 by 1..159; nothing asks for that drawing (`Map_DrawNode`).

**Walls, the path and traffic** (C, `track_walls.c`, `traffic.c`; the vehicles' own routine, `Traffic_RunVehicle`,
is [kept in assembly](#the-functions-kept-in-assembly)): a sector's walls are its sides flagged by bit 12; a mover
is tested against them within 10000 squared (`Sector_FindSideMet`), and one moving into a wall (its
velocity against the wall's normal at the point's `+0x34`) has its
velocity handed to `Math_PullBack` with 0x80. The path is the world's segments (`+0x40`, 8 bytes each) and their
points (`+0x44`, 24 bytes each). A driven car (`Car_FollowPath`) aims at its place
projected on the path's line moved on by its speed (1600 to 3200),
carried round onto the next line when it overshoots, and moved sideways
by its lane (128 a lane, 256 for the race's first 100 frames); at a
point with a branch it may turn into another segment (by a chance of
the career's mode, `sBranchChances`). The traffic's level (C,
`traffic.c`; spec section 8db) is a row of eight words at
`rom:0x78C190` picked by `gTrafficLevel` (`0x03000078`): the cap on vehicles alive, the
reach a spawn point works within (doubled in the races
`Race_IsDrag` picks), the frames between two spawns and five
more; a link race has none. A spawn point (placement type 45 or 46,
kind 0; type 42, kind 2) spawns a vehicle every reload frames while
the player is in reach; the player brings one every reload frames on
its own (but in a drag or a drift, where its car does not ask for them) while fewer than four are alive and no spawn
point was in reach (`Traffic_SpawnByPlayer`). The spawner, `Traffic_Spawn`, takes a free
entity and a 40-byte drive block. For the player it reads the path's
direction against the car's heading, draws a lane, walks the path until a
point is past `0x18FFFFF` (squared, whole units) from the player, and puts
the vehicle there, set aside by its lane's offset, unless a car racing or
another vehicle is within `0x8FFFF` (squared, 1/256ths); at a spawn point
it starts from the segment's first point towards its second, at half speed
for kind 0. The model is drawn by the frame counter among seven.

A first set of these routines is there and never runs: a traffic car's own move
(`TrafficCar_Move`: up to twice its car's `trafficSpeed` plus 500 a level of difficulty, 122/256 of
its velocity lost a frame, stopped by walls), an entity stepped from point to point at its
period (`+0x76`, frames; `Entity_StepAlongPath`, `Traffic_StepAlongPath`), a velocity pushed out of every wall of a
sector by 200 less the depth, in 1/64ths (`Sector_PushOutOfWalls`), an angle to the nearest eighth or sixteenth of a
turn, turned by a row of `sEighthRows` (`0x0878E66C`) or `sSixteenthRows` (`0x0878E6AC`), and one entity copied onto
another (`Entity_CopyMotionMarked`).

**An entity seen from the view, a car on the ground** (C,
`entity_ground.c`): an entity's transform is the view's turned by the
entity's `+0x30` and `+0x32` (or, for a car while `gSkipGrounding` (`0x03006158`) is set, by
its body's rotation at its state's `+0x140`); one further ahead than
0xDAC is not drawn unless bit 1 of its `+0x0A` is set. The sector search
can look two levels below the last sector, through each open side's
child. A car's four corners are turned by its heading and put on the
ground; each wheel then falls (its speed at `+0x14` growing by
(200 << 14) / step) and bounces back by a 32nd, and the body rides on a
spring over it (`+0x64`, its speed `+0x74`): pushed by -112/100 of the gap
plus ten times the car's stiffness (its handling record's first word / 4,
332-byte records at `sCarHandling` (`0x08784EC0`)), in 64 bits, and losing 96/256 of its
speed a frame. The routine answers how many wheels touch the ground.

**Pictures at points of the world** (C, `projected_effects.c` and
`entity_grounds.c`): a point is
projected through a transform (one of the frame's 64 ground records at
world `+0xFC`, 48 bytes each, handed out by `gGroundRecordCount` (`0x0300553C`)), kept between 8
and 4000 ahead, and scaled by the screen's focal length over its distance;
on screen, an effect of the race's group (`gEffectGroup`, `0x03000060`) shows a picture of
the race's directory (`sRacePictures`, `0x081F2B38`) there, its zoom the reciprocal of its
width. Cars use it for their two head lamps when they face the view (their
car's `+0x24`), their rear lamps while they brake (`+0x2A`, their state's
`+0x34`), and their exhaust flames (`+0x34`, picture 0x35; with nitrous,
state `+0x4F1`, one flame loops, otherwise the other plays once;
`car_parts.c` lights that one, clearing `+0x44C`, when the car's `+0x58` changes).

**The rain** (C, `rain.c`): while `gRaining` (`0x030058FC`) is set (1 for heavy rain),
32 drops are drawn by the race group's effects 12 to 43, their places and
speeds behind the two pointers at `gRainDrops` (`0x03005850`). Each frame a drop falls by
its speed (four times as fast in heavy rain, gaining speed every other
frame), drifts left with the view car's `+0x24` / 8192 (plus or minus its
`+0xB8` / 32768 while L or R alone is held), starts again above the screen
once below line 160 and wraps across its width; under a covered sector
(the view car's node `+0x04`) the drops are put out of sight. A glow can
also be drawn at a ground record's place (`Glow_DrawAtOrigin`).
The rain never falls: no `bl` and no word of the cartridge points to `Rain_Scatter` or
`Rain_Move` (`scripts/reached_by.py`), and the only words that hold `gRaining`'s address are the
two routines' own literal pools and `sUnusedMenuSettings`, the table of a menu nothing opens.

**A car's race time** (C, `race_time.c`; its lines and its laps, `path_lines.c`): the lap's length is the distance of
the last point of the path's first segment. A car's race time is forecast as the time so far plus the time still to
run at its pace, in 64 bits, either over the whole race (`gRaceLaps` (`0x030058A4`) laps less its laps left, plus its
distance in the lap) or from the lap's start, held under 359,999 frames, in its state's `+0xD4`, with the best lap in
`+0xCC`. The path's lines (`gGates`, `0x030060C0`, 24 bytes: a start, an end, a normal) tell which one a car has
crossed. Each frame `Car_UpdateLapProgress` tests five lines of each set (the main set and a second one after it) from
two ahead of the car's line back, takes a crossed line and its link, counts the laps at line 0, moves the car's stage
(two bits of `+0xDC`) and reads its distance in the lap (`+0xC4`) between the points of its line and the next, the
larger of the two sets' values. (`Cars_PushApart`, `cars_push.c`, which pushes apart cars closer than 256 and trades
their velocities along the way between them, is called by nothing.)

**Nitrous and the engine's heat** (C, `nitrous.c`): a car's nitrous is set
from its part's level (state `+0x400`, 0 to 100, full in the race modes 8
to 12): `0x50000` of it (`+0x4E8`), burnt at 0x9C0 - level * 1712 / 100 a
frame (`+0x4EC`), with a power of 0x1500 + level * 2048 / 100 (`+0x4EE`).
While it burns (`+0x4F1`) each frame uses its dose over the frame rate,
counted on the race screen (`gContext` (`0x030058AC`) `+0x2F4`). The engine heats
(`+0x4E4`) while the car runs above its limit (`+0x54` against `+0x474` +
200) and cools by `+0x4F2` a frame otherwise; above `0x50000` the player
is warned (message 3), at `0x6FFFF` the race ends (message 4, display state
8, the car noted in `gEndingCar` (`0x030059A0`)); the low three bits of `+0x4D4` end it
in the same way. Entities can be moved and turned by their velocity,
whole or for the frame's step (`entity_movers.c`).

**The cars' contacts** (C, `car_bump.c`, `car_wall_hit.c`, `car_contacts.c`): `Car_MeetFollowingCars` tests a car
against the cars after it over a step: within 0xFFFF in height and 0x300
in squared distance (in 1/4096ths), the two cars' paths (their places and
their places plus their velocities times the step) closing within 4,000,
then their ends along their headings (`sCarEnds`, 832 ahead and -576
behind) two by two within 1,840; a contact goes to `Car_Collide` with the
midpoint and the normal from the car to the other. `Entity_BumpCars` (`car_wall_hit.c`)
is its twin for an entity (a vehicle of the traffic) against
every car: within 0xFFFF in height and 0x800 in squared distance, the two paths within 4,000 and
then the entity's ends against the car's within 1,840, or, for an entity with a reach (its
`+0x7C` 1 or 3), its centre and the end of its reach within 2,600; a contact goes to
`Car_PushBody` and throws the entity (state 3). The tests by oriented boxes (`Car_TouchesEntity`,
`Car_CollideEntities`, `Box_HitsSegment` with `sCarBoxCorners`, `0x0878E624`) are called by nothing; they take the
two velocities for the boxes' sizes. A racing car's routine each frame
`+0x7C` 1 or 3), its centre and the end of its reach within 2,600; a contact goes to
`Car_PushBody` and throws the entity (state 3). A racing car's routine each frame
(`RacingCar_Run`) moves it outside display states 0, 1 and 6, marks the car
`gViewTarget` (`0x030059C4`) names and, unless `gSkipGrounding` is set, puts four body corners
on the ground (`Car_SettleOnGround`) and takes the mean of its four wheels' heights
(`+0x84` to `+0x90`) for the entity's. The flag is always set where entities run: see "The
springs the game never runs" below.

**A car's distance in the lap, a first version that nothing calls** (C, `car_transform.c`, `Entity_StepAlongSegment`;
the race uses `Car_UpdateLapProgress`): an entity's step (`+0x90`) is its point of its path segment; each frame it is
projected onto the line from that point to the next (`Segment_NearestPoint`); when the projection falls off it
(`Box_Contains`), the next line or the previous one is tried and the step moved by one. The car's `+0xC4` is the
point's distance from the start (its `+0x10`) plus the next point's distance less it, times the squared distance from
the line's start to the projection over the line's squared length (a 64-bit product and quotient). The world's first
entity is led along its segment point by point (`Path_StepFirstEntity`). A racing car's routine by state
(`RacingCar_RunByState`): set up in state 0, run in states 2 and 0x100; when its car finishes (state 2), the race is
ended once (`gExitCode`, `0x03005950`, a fade from -16, then display state 4 outside a link race with the car's number
in `gEndingCar` (`0x030059A0`)).

**Helpers of the world** (C, `world_helpers.c`): an entity is put on its sector's ground
(`Entity_PutOnGround`) or at a point of the path, its car's body 0x19 units above
(`Entity_PutOnPath`), and its corners on the ground (`Entity_PutPointsOnGround`); the
sector that holds a place is searched from another (`World_FindSectorFrom`); an entity's transform is built from the
view without the distance test (`Entity_PlaceInViewTurned`); the counter `gGroundRecordCount` (`0x0300553C`) hands out
0 to 62, then 0xFF, so the last of the 64 ground records is never given; `Math_IsTurnSideways` tells a turn off
straight on and straight back by more than a sixteenth. The rest is called by nothing: damage counted into an
entity's health (`+0x60` into `+0x6C`, `Entity_TakeDamage`), an entity copied onto another, a turn over a quarter,
the sector tests as functions of their own, and the test of a place between the two parallel lines of a gate
(`gGates`, `0x030060C0`, 24 bytes: two points and a normal at `+0x10`; `Gate_Contains`).

**Thrown objects and pieces** (C, `thrown_object.c`, `pieces.c`): an object of type 51 is spawned 0x5000 above an
entity with its velocity, then aimed at a target (the way to it, 0x4000 higher, over 128); it moves by its velocity
times the frame's step / 256 and ends when its timer (`+0x90`) runs out, when it is below the ground, at an obstacle,
or at the entity its `+0x80` keys, which it pushes. Nothing the game runs spawns one (see [Code that never
runs](#code-that-never-runs)). Pieces (type 52) are thrown off an entity up and sideways at random; each frame they
move, their `+0x44` grows by 0x80 up to 256 times the frame count of the race's picture 5 (`RACE_PICTURE_PARTICLE`),
and they are taken out; meanwhile they are drawn with a frame of 0x1E8 + 4 times the level's high byte.

### The race display

The display drawn over a race is the world's sprite group (C,
`race_hud.c`, `hud_items.c`): 16-byte items, each showing the frame at
its `+0x06` (a digit, for the numbers). At the start every item is shown
and the one the race mode (`gRaceMode`, `0x030058A0`) has no use for is hidden; then,
unless `gHudShown` (`0x03005858`) is 0, a set of items chosen by race mode is handed
to its drawers with the followed car's state (`gViewTarget`, `0x030059C4`). The drawers
write digits obtained from a division routine called through
`gIwramDivide` (`0x030066F4`) (remainder at `gDivisionRemainder` (`0x030066E0`)):

- the speed, three digits: state `+0x5C` / `0x163C`, times 256/411 when
  the settings' bit at `gMetricUnits` (`0x03000050`) is clear (a unit change, by the
  numbers);
- the car's place, and the number of cars still racing;
- a six-digit number from `gRaceScore` (`0x03006384`): a points race's score (C,
  `drift_score.c`, `drift_bank.c`; a drift). At
  the start `Race_SetTimeLimit` sets the time limit `gTimeLimit` (`0x03006368`) (the career
  event's, or the circuit's by its record pair times `gLapsChosen` (`0x030057C0`) times
  60), the multiplier `gDriftMultiplier` (`0x0300636C`) to 1 and clears the score, the points
  `gUnbankedPoints` (`0x03006378`) and the flags `gDriftState` (`0x03006364`). A frame (`Drift_ScoreFrame`, at
  the end of `drift_score.c`) counts points while the car slides more than about 5 degrees
  off its heading above a speed, with the square of the speed and the
  angle, and raises the multiplier to 5 by the thresholds at
  `rom:0x78C13C`; `Drift_BankPoints` banks them (score += points times
  multiplier, at most 999,999) at 9,999 or when the slide ends;
- the time left, `m:ss` from the event's limit (`sTimeLimits` (`0x0877B8D8`) by event,
  or `sLapTimeLimits` (`0x0877B878`) by track, times the laps) less the race's frames (`gRaceFrames`, `0x030059C8`) in
  hundredths; at zero this drawer itself times the race out (`RACE_TIMED_OUT`); the digits blink every
  eight frames under ten seconds;
- the time spent, blinking after 9:50; after ten minutes this drawer itself disqualifies the player;
- the record to beat, from `gRecords`;
- the tachometer: a needle angle from the engine's turn (state `+0x54`)
  against `+0x46C`, its offset by the engine's sine, and a light
  coloured by gear;
- the gear (1 to 6, reverse and neutral as frames 10 and 11), the lap
  against the race's laps, a gauge, a bar, the units' sign by language
  (C, `hud_gauges.c`).

**Messages** (C, `race_messages.c`): six slots at `gMessageSlots` (`0x030061A0`) each
show one item with a frame, blinking with the timer's bit 2 and counted
down each frame; sixteen messages for each kind of race (which slot,
item and frame) sit in five tables picked by the race tests (`src/data/race_message_tables.c`).
Starting a
message copies its item and frame into its slot and sets the timer to
the time asked (at most `0xF4` frames) with bits 1 and 2, over a running
message or only into a free slot; stopping one clears the timer and
hides the item; the reset clears every slot and every message item. The
relays in `hud_gauges.c` start a message for the player only.

**The display worked out.** `scripts/hud_model.py` gives every field the drawers write, in the
order they write them (the record's digits aside: they come from the save). `Hud_SetUpMode` runs
after `Countdown_Run`, so the speed, gear, engine, nitrous and heat are the car's after its move;
the place and the lap are the frame before's, as `Race_KeepCarPlace` and `Car_UpdateLapProgress`
run after the display; the time is `gRaceFrames` as the interrupt left it.
`Animator_Draw` then copies `frame` into `shownFrame` for each shown item. In the 59 races
(circuits, drags, drifts), the probe reads the 48 items at the end of each frame:

| Reading | Frames |
|---|---|
| the frame before's display: read after the cars moved, before the display (`items_late`) | 60,196 |
| this frame's display (`items_own`) | 11,710 |
| read while `Hud_SetUpMode` runs: a first part of the writes is this frame's (`items_inside`) | 245 |
| a place the car took and left between two readings (`items_place_between`) | 4 |
| a speed and an engine gauge between the two readings' (`items_apart`) | 2 |

Three writes are split by slow calls, and the readings fall between them: in miles,
`Hud_SetSpeed` writes 0 into the first digit before its two divisions; `Hud_SetTachometer`
writes the needle's `dy`, calls `Math_Sin`, then writes `dx`; the blinking time's four digits are
shown or hidden one at a time. The last 2 frames show a car the readings never held:
the frame read before them had not finished the cars' move. On an emulator.

**The messages worked out.** `scripts/messages_model.py` follows the six slots through a frame of
`Race_RunFrame`: the cars' starts while they move, the display's starts and `RaceMessages_Step`,
then the wrong way and the disqualification after the display.

- In a drag a gear-up press asks `Car_GetShiftHint` with the new gear and the engine as the car
  leaves the frame: "shift now" (13) within 199 of `shiftSpeed`, "down" (10) below, "up" (9)
  above, or "up" with the gear taken back when the gearbox is manual and the throttle on. Each
  is forced over the slot for 0x40 frames.
- Outside a drag and the countdown, "wrong way" (2) is started for 60 frames into a free slot
  while `gWrongWay` is set, and stopped otherwise. `gWrongWayCount` counts up to 24 frames while
  the context's `lastPlayerProgress` is above `playerProgress` (the pair is taken again every
  (opponents + 1)th frame), sets `gWrongWay` there, and counts down to 0, clearing it.
- A started timer is the time with bits 1 and 2 set; the step shows the item with its frame while
  bit 2 is set, hides it otherwise, and counts down.

The probe chains the slots from frame to frame in the 59 races: 72,157 readings, 1,738 with a message running (the
wrong way in circuits, 48 shift hints in the drags, all predicted). A reading holds the frame's slots (70,762), the
slots the frame began with (1,393), or, twice, one frame further. The counter is chained the same way; 27 readings
follow a progress pair no reading holds. None of these races ran out of time, was disqualified or overheated; the next
paragraph brings those ends about. On an emulator.

**The race's ends brought about.** Six more races make them
happen; `probe_race_camera.py --write` writes `gTimeLimit` or `gRaceFrames` at a frame, and a
held key stops the drag's pilot from shifting up (it shifts on a new press of R only).

| Race | What is done | End | Message |
|---|---|---|---|
| a drift on the financial district | `gTimeLimit` set to 1 500 hundredths at frame 300 | timed out (9) | 1, forced for 1 000 frames, kept at 0xF4 |
| a circuit on the financial district | `gRaceFrames` set to 35 900 at frame 300 | disqualified (10), past 60 000 hundredths | 0, forced, then the start of 64 frames that waits for a free slot |
| the warehouse drag | R held from frame 100 | the engine blown (8) | 3 while above 0x50000, then 4 forced for 0xFF frames |
| the main street drag | R held from frame 250 | none: already in top gear, the engine stays within 200 of `shiftSpeed` to the finish | none |
| the freeway and fairground drags | LEFT or RIGHT held from frame 200 | crashed (8) into a wall or a car | 15, forced for 0x400 frames |

- `Car_HeatEngine` (`heat_engine`) adds `heatRise << 17` divided by the frame's rate, halved less
  a quarter, while the engine runs more than 200 above `shiftSpeed`, and takes `heatFallRate` off
  otherwise. The heat is predicted from the frame before's in 4,837 readings of the 65 races;
  15 are read before the car moved.
- The probe records the ends' phases (8, 9, 10) up to the race's last frame, as it does the finish.
- Chained with these starts, the six races' 2,410 readings hold the model's slots with no difference
  (1,103 with a message running). On an emulator.

**A drift lost the wrong way round.** Batch 704 turns the pilot round (`probe_race_camera.py --wrong-way`): it
drives the lap backwards with the keys alone, nothing written in memory.

- The arrow shows once the car has gone back for 25 frames. From then on a drift adds each frame's step to the
  context's `wrongWayTime`; past 0xFFFF, four seconds, the race is disqualified (10). That is five seconds or more in
  all. Message 0 is asked for in every frame of that phase. A circuit only shows the arrow, and a drag shows nothing.
- **Stopping does not stop the count.** The time runs as long as the arrow shows, and each frame without going back
  takes one off `gWrongWayCount`: it takes 24 of them, about a second, to clear both. A car stopped after three
  seconds of arrow still loses. A frame that goes back after one that does not clears the time at once, though: a car
  that hesitates starts its four seconds again, 35 times on Financial.
- **The way out waits.** While the time is still past the limit, `gCountdownTime` is set to 0xC000 again every frame.
  The three seconds before the exit start only once the time is cleared. A player who goes on driving back can hold
  the exit off as long; here the pilot lets the keys go and the car coasts.

| Drift | Arrow shown, frame | Lost | Way out held | Last frame |
|---|---|---|---|---|
| Docks | 111 | 183 | 17 frames | 257 |
| Financial | 108 | 317 | 44 frames | 422 |
| City Hall | 106 | 178 | 11 frames | 248 |

The results give no place, time or lap, and a line says that the event is failed in place of the score; no record is
kept. `wrong_way_time` (`scripts/messages_model.py`) and `race_end_model.py` follow the 930 frames of the three
drifts, and 500 of a circuit driven backwards. One reading of the time follows a progress that no reading holds;
nothing else is apart. On an emulator.

**From the end to the exit, worked out.** `scripts/race_end_model.py` follows `gCountdownTime`,
the exit code, the screen's fade and the frame rate.

- A lost race (phases 8 to 10) sets the time to `RACE_END_TIME` (0xC000), and a drift still going the wrong way sets
  it again each frame; `Race_RunFrame` runs it
  down by the frame's step, after the display, and once less than a step is left clears it, sets
  the exit code to 1 and the fade to -16. About 46 frames at the usual step.
- The finish does not go through it: the player's car past its line (state `ENTITY_FINISHED`)
  sets the exit code and fades out in its own routine (`RacingCar_RunByState`), a frame after the
  line; the phase becomes `RACE_FINISHED` only once the fade is over.
- `Game_RunFrame` moves the fade two steps a frame towards 0 and sets `gFrameRate` to `0x639C`
  over the step (`0x200` when the timer read 0), within 10 to 100, or 15 in a link race.
- Before the race runs, `gCountdownTime` is the start's countdown, cleared as the race starts.

The probe chains them in the 65 races (the 59 and the six lost on purpose): 74,632 readings,
none apart; 253 in a lost race, 796 while the screen fades. The frame rate matches the step in
every reading. A frame is mostly run with the step read the reading before; 3 readings hold it
run with their own, 23 one frame ahead. On an emulator.

**The player's statistics, worked out.** `scripts/stats_model.py` follows the context's four
running sums (`raceDistance`, `raceNitrous`, `raceRubber`, `raceFastest` at `+0x2F0`) and the
PLAYER STATS (`+0x75E`), which they carry from race to race.

| Statistic | Counted by | Each frame |
|---|---|---|
| DISTANCE DRIVEN | `PlayerCar_Drive` | `raceDistance += speed >> 12` outside a link race; the stat is its top half |
| FASTEST SPEED | `PlayerCar_Drive` | the highest `speed` since the race's set-up, over 0x2393: miles an hour ([a slip](#the-fastest-speed-can-fall)) |
| RUBBER BURNT | `PlayerCar_Drive` | one more frame when the four wheels' mean squared slip is above 250000 (0x22551 in a drift), over 64 |
| NITROUS USED | `Nitrous_Burn` | while it burns, `(nitrousDrain << 8)` over the frame rate's share; the top half |
| BEST JUMP | `Car_RunPhysics` | `gFramesInAir << 4` when the car lands after more than 4 frames, if longer |
| NUMBER OF COLLISIONS | `car_bump.c`, `car_wall_hit.c` | each contact: counted, not worked out |

Only the player's car adds to them (over the link, [both cars do](#a-linked-race-against-the-models)): the opponents'
speed never reaches the distance. The nitrous
burns by the flag the frame finds, the one of the reading before. In the 65 races,
75,820 readings hold the counters and the stats the model gives; 2 were read before
the frame, 6 (the industrial tour's, as in the display) follow a car no reading holds. The
car landed 31 times after more than four frames, each best jump as worked out; 2,541 contacts
were counted. On an emulator.

<a id="the-fastest-speed-can-fall"></a>**The fastest speed can fall.** The statistic is kept in miles an hour (`speed /
0x2393`), but `PlayerCar_SetUp` turns it back into a speed with `SPEED_UNIT` (0x163C), a kilometre an hour. Each race so
starts with a speed to beat at 62 % of the one kept, and any faster frame writes its own, lower or not: the statistic is
the fastest of the last race that went past 62 % of it, not of all. Seen in two drags in a row: 157, then 146. A slip
of the game's, which the C keeps and the [augmented build](NFSU2_AUGMENTED_BUILD.md#the-slips-put-right) puts right.

**The results, worked out.** `scripts/results_model.py` fills `gRaceResults` as
`Race_GatherResults` does when the main loop leaves a race that is not lost (phases 7 to 10
gather nothing): a car past its line gives its `result` and `bestLap` in hundredths
(`frames * 100 / 60`, the product kept in 32 bits, so that a missing best lap of 0x7FFFFFFF
wraps); a car still racing is first forecast over the whole race (`RaceTime_ForecastWhole`: the
lap's length from the path's first segment, the time so far scaled to the rest, at most
0x57E3F frames); outside a link race the player's first time is taken one lower while another
car has it. The main loop then counts a win (`Career_TestWin`: not lost and first by time) or a
loss in PLAYER STATS, nothing in a free run.

`probe_race_camera.py --after` runs the game on past the race and keeps the results' blocks, the
stats and the context's results fields; `--car` picks the player's model and `--difficulty` the
race's (`gDifficulty`, written while the race is made ready). The cars move once more after the
race's last frame is read, without the time counting, before the results are gathered: the probe
reads their blocks again then (their distances and laps left; a finished car's time) and takes
`gRaceFrames` from that last frame. In 27 races left (circuits and drags, six cars, the
lowest difficulty), the 88 rows of results are as worked out, 12 of them forecast
for a car still racing, and each of the 27 outcomes is counted as worked out, 3 of them
wins (drags at the lowest difficulty with car 17). Writing `gOpponentCount` while the race is
made ready stops the race at its countdown: it is not a way to fewer opponents.

**The copy the screens sort.** `Results_SortColumn` tries every pair of rows both ways, so a swap when row j is the
smaller leaves the largest first: its flag (`largestFirst`) puts the largest first, and `FALSE`, as the main loop and
the summary call it, the smallest. The screens sort the copy again on most frames, and a reading taken between two
video frames often lands inside a sort, even inside a swap (`Results_SwapRows` writes the second times, the driven
cars, the cars, the points, the first times and the order in turn, row j before row i). `results_model.sort_steps`
lists those states; each of the 121 changes of the copy read past the race is one or two sorts of the copy before it,
or a fresh copy of the results, read whole or inside its last sort. On an emulator. The screens' drawing is compared
[below](#a-screen-and-its-pictures), with the results screen's pages.

**The records, worked out.** `results_model.check_records` is `Results_CheckRecords`: a drift's
score against the circuit's, or the player's best lap against the track's (in a lap knock-out
only when the player is first), then in a career event the score or the race's time against the
event's. Only a strictly better figure beats a record. The probe keeps the 108 words of
`gRecords` with the race's last frame and after it, `gMusicPlaying` and what the routine reads.
In 24 races the 108 words are as worked out, 11 races beat one or two records, and music 8 is asked
for in those and no other; a lap of 2,540 leaves a record of 2,540 alone and beats one of 2,541.

Those races are brought about by writes in memory, so they prove the routine and not a way to
play: the records are written first (they are all 0 here, as no new profile was made, and no
time can beat 0), as are the career event's fields, a drift's time limit and, for a lap
knock-out won, the player's `lapsLeft`. A drift made by writing `gRaceMode` alone is not a true
one: the race was set up for a circuit, and `gOpponentCount` stays at 3 where a
drift has 0. The results then read three cars through a null pointer, in the protected BIOS,
whose last opcode after an interrupt, 0xE55EC002, gives the times of -28,797,607 read. So the probe
writes `gOpponentCount` at 0 and `gContext->gameMode` at 3 (`--write`); the latter sends
`Career_TestWin` to the drift's own test, `Career_TestDriftWin`, also as worked out.

`Results_ScorePlaces`, the points by place, is reached by nothing: no call and no table of the
image leads to it, and the points stay at 0 in every race read. On an emulator.

**What a career race pays, worked out.** `scripts/career_model.py` is `Career_RecordResults` and
the routines it calls, on the results screen's first frame, once the fade in is over.

| The race | What changes |
|---|---|
| the event is the next of its list, and won | 8 points, the event counted, a step on both ladders, the event's gate and flags, the next event opened, the save, then a win in PLAYER STATS |
| the event is the next of its list, and lost | a loss in PLAYER STATS |
| the event is already done | only `raceWon`: neither win nor loss is counted |

- **The two ladders** rise together, a step a paid win. A step of the first opens a look, and
  steps 30 and 60 the second and third level of every performance package. A step of the second
  opens a car. One message tells each opening.
- **Nine looks of level 4 never open.** Their step is 99, and the eighty events give eighty steps.
- **The fifth list** opens when circuit level 1 or circuit level 2 is finished.
- **A drift's event** asks for a score strictly above its own of `sFixedRecords`: 7,500 loses the
  second one, 7,501 wins it.
- **The mini-games.** A first win of a list's fifth or tenth event goes to a mini-game before the
  results (`MiniGames_Unlock`), unless the game is already marked as played. Only a score above
  its record marks it (`MiniGame_AwardPart`).
- **500 miles.** A player who passes 499 miles in the race, career or not, is told that the first
  car of the menu has opened.
- **The second reward slip** (`Event_GiveFlagRewards`) is reached by one event only, the
  fourteenth drag, whose second level is 0: it changes nothing.

`probe_race_camera.py --accept messages` presses A at each message box past the race, keeps the
texts shown and stops when the screen's first frame is over. In 36 races (33 events and 3 races
outside the career) every field is as worked out, and so are the 91 messages, in order. Of the
events, 23 are won and 21 paid; 2 go through a mini-game. The careers' states are written in memory
(`--write done_2:14:100` and the like), not reached by playing.

**A win can be lost.** The outcome waits for the results' fade in, but A is read during the fade.
Two presses of A then turn the page and choose the first line, RESTART: the screen is left
before `Career_RecordResults` runs. Nothing is paid, counted or said, and the race starts again.
`--accept early` shows it in 3 races, one of them the last drag event, won. The fade is some 24 video frames
long, about 0.4 second. On an emulator.

**The results screen's pages, worked out.** `scripts/results_page_model.py` draws the page of
`Results_DrawModePicture` texel by texel, from the results, the step, the cursor and the cartridge's
fonts, texts and pictures. `probe_race_camera.py --accept pages` goes round the screen (summary,
menu, QUIT's confirmation, and back) and keeps each page shown, the palette and the objects.

| What the screen shows | How it is drawn |
|---|---|
| the background, picture 20 | copied over the hidden page at each frame; the next frame shows it |
| the title, then the summary (step 0) or the menu (steps 1 and 2) | `STYLE_SMALL` under a `STYLE_LARGE` title; the menu has a fourth line, GARAGE, in a career event |
| the cursor's line | white 5 frames of 8 counted by eights, gold otherwise: `(gFrameCount >> 3 & 7) > 2` |
| the finish table, or the drift's score with the score to beat | FAILED, TIMED OUT, DISQUALIFIED or KNOCKED OUT in red instead, for a race lost |
| a message box | drawn on the page already shown, over it: 34 lines high for a text on one line, 50 on two |
| the fade | every colour up from black by 4 of 31 a frame |

Over 32 races, 5,259 pages read, none apart:

| Pages read | Count |
|---|---|
| whole | 4,825 |
| under a message box | 128, and 41 read before the box is put |
| with the drivers' names alone | 52 |
| read while the game draws on them | 128: each texel is the old page's or the new one's |
| before the background is whole | 85: the race's last picture, not worked out |

The 19,644 palettes follow `gScreenFade`, 41 of them read inside a step. The races cover the seven
modes, the four languages, races won and lost (failed, timed out, disqualified, knocked out) and the
career. A sprint's screen has one page, and a picture at its bottom left; no menu offers a
sprint, so its mode is written in memory, as are the free run, the time trial and the languages.

- **The drivers' names are on both pages.** They are the only texts drawn with `Text_DrawLine`, which
  writes on the two pages; the rest goes to the hidden page. So the first page shown holds the
  background and the names alone for a moment.
- **No sprite is seen.** `Results_Open` starts a sprite group, but in every settled frame the 128
  objects are off the screen.
- **A slip in French.** A time is `mm'ss"`, and the drawers write the `"` at `text[5]`, over the
  text's terminating zero. The text then goes on with what the stack held. It was a zero in every
  page read, so nothing shows.
- **The background's last five texels** are not its own: its packed stream stops short, and the
  unpacker goes on with the bytes of the next picture.

A link race's results are compared [with the link's screens](#the-link-session-multiplayer). On an emulator.

**The drifts' own runs.** `simulate_race.race_settings` sets
`gOpponentCount` to 0 while a drift is made ready, so a drift has its one car:

| What was played | Result |
|---|---|
| 22 drifts of `probe_race_camera.py`, 32,381 frames | camera, drawing, display, messages, ends and statistics exact |
| the same 22 circuits in `simulate_race.py --drift`, 33,724 frames | the car and its points exact from the grid to the end |
| 9 drifts of `probe_drift_bank.py`, 17,340 frames | exact, the four banks and the time-outs included |

With these drifts in the 59 races (65 with those lost on purpose), the counts are
72,422 frames of camera; 72,304 of display, 2 of them showing a car state no reading holds;
74,715 readings of the messages; 74,845 of the ends; 74,772 of the statistics. Three readings fall
in the middle of the game's writes, which the model follows: the points' digits, written one at a
time; the countdown's third digit, put out of use as the race starts; and "wrong way", started
after the display. On an emulator.

Text is drawn on one page or both, in style 2 or `0x30`, from the menus'
or the scenes' font directory (`text_draw.c`).

### A car's parts and the track's path

**A part choice pasted** (C, `car_setup.c`): a choice names a run of
placements at `sPartPlacements` (`0x0877C828`); each placement's asset is pasted at its
(x, y) in the car's atlas, by the paste routine when both bounds given
are negative, the spare routine when both are given, and the only
routine (inside `high..high`) when only the high one is. The key is 0,
or `0xE0` and `0xF0` for an asset of class 14 or 15.

**The opponents' catch-up** (C, `catch_up.c`): while racing and in the
race kinds of `Race_IsCircuit` and `Race_IsDrag`, an opponent's
speed is halved, scaled by the difficulty (`gDifficulty`, `0x030057B4`), then pushed on
when the player's place in the race (`+0xC0`, kept by `Race_KeepCarPlace`;
1 for the first) is lower
than its own, and held back (by up to half) otherwise; their laps left
(`+0xDD`) are compared too. **The drive-force table** (C, `catch_up.c`,
`Race_BracketPhase`): before a race, the context's `+0x29C` gets the
car's drive force at twenty speeds, each found by running the gearbox
seven times and reading the torque curve, then scaled by three products
in 1/32768ths (0x9999 and the gear's ratio, the handling record's
`+0x58`, 1.0) with the engine speed times 16 taken off.

**The gearbox** (C, `gearbox.c`): a car state's `+0x58` is the gear
engaged. While `+0xB4` counts down
nothing changes; then the car shifts up from first, or above the
shifting speed (`+0x464`) below its top gear (the handling record at
`sCarHandling` (`0x08784EC0`), `+0x54`), and from third up shifts down when the torque
curve times the ratio (`+0x420`) gives more in the gear
below at the engine speed it would have there. Each try waits 5 frames.

**The gear change hint** (C, `shift_hint.c`, `Car_GetShiftHint`): between
first and the top gear, the engine speed (`+0x54`) against the shifting
point (`+0x474`) picks the race display's message: 13 within 199 of it,
9 above, 10 below; with the third argument and `+0x30` set, 9 whatever
the speed.

**The player's lanes in a drag** (C, `ai_lanes.c` and `ai_steer.c`; despite the files' names, only the player's car
calls them): at the start the car's heading from its velocity (`gAheadHeading`, `0x0300613C`) chooses which axis of
the body's position is "across" (`gLaneBase`, `0x0300615C`, 0 or 2) and the side lanes count from (`gSideLaneStep`,
`0x03006160`, 1 or -1), and the sixteen lane positions of `sLanePositions` (`0x0878707C`) are moved by that and by the
car's offset across the path into `gLanePositions` (`0x030060F0`). The steering then: while the car is in the air
(`gFramesInAir`, `0x03006480`), only the lane nearest the car's offset is chosen (`+0x4DC`); otherwise that choice is
made when the state's flag 8 is set and the body's `+0x54` across is within 0x7FF (flag 8 then cleared; flag 1 sets it
again); flags 2 and 4 move the lane by one and slow the body's velocity by a quarter; a lane reached within 127 is
kept in `+0x4D8`, and the driver's keys (bits 5 and 4) move one lane past it at most; away from its lane by more than
128 the car is pushed across by `3072 * side` (times the body's `+0x54` on the other axis over 0x8000, when it is
below that), its velocity slowed by 1/128 and a push back of 0x6400 returned while its `+0x2C` is not past 0x800 the
same way; in the lane the push stops and the velocity across loses a quarter; the turn towards the heading (four times
the difference, wrapped to a half turn) is added to the body's `+0x4C`.

**A race's cars** (`Race_SetUpCars`, [kept in assembly](#the-functions-kept-in-assembly)): the random numbers are
seeded from `gFrameCount`, and the first one
picks a group of three opponents (`Random_Next() % 6 * 3`); the player's
slot takes its dressed atlas, mesh and spoiler, the others an opponent
record of `sOpponents` (`0x0877C750`) (page, mesh, car); slot types are 0 for the
player (and every car of a link race), 41 for an opponent and 14 for an
empty slot. **The player's car dressed again** (C, `car_dress.c`) takes
the garage's meshes (the cars' table `+0x10`, `+0x12`). **The rims**
(C, `Car_SetUpRims`, `Car_DrawRims`): the profile's rim choice (byte 5)
names a 40 × 40 asset, decoded into the car state's `+0xA4` and staged
onto the grey ramp; each frame the middle 30 × 30, turned by the state's
`+0xA8`, is blitted through the IWRAM routine at `Render_BlitTurned` (`0x0814D8D4`) onto both
wheels at once.

**A car dressed** (C, `Car_SetUp`, `car_setup.c`): outside a link race,
the car's atlas picture (the cars' table `+0x08`) is noted in the
player's entity (`+0x48`), the old atlas block is given back and a new
one allocated, and the atlas is decoded into it. Cars 0 and 7 then take
a fixed livery when the current car is 0 or 7; the others paste the
profile's part choices (bytes 1, 2, 3, 9, 6, 10: bumpers, skirt, hood
scoop, vinyl, roof scoop) from `sPartChoices` (`0x08782B28`, 104
choices a car) as above. Then the colour bases
(`0xD0 + 16 × (player % 3)` and `0xC0`) and the neons (choice 61, only
inside `0xC1`). It answers whether a front bumper was pasted.

**The track's path** (C, `track_path.c`): segments at world `+0x40`
(8 bytes, the first point's index at `+0x04`) and points at world
`+0x44` (24 bytes: x, z, a direction at `+0x0A`, a quarter turn off the
cars' headings). A car holds its segment at `+0x72` and its point at
`+0x92`. Measured from them: the car's offset
across the path (its offset from the point turned by the
direction; `Path_GetSideOffset`, read as the player's car is set up) and its lane (that offset in 256ths, rounded,
plus 2; `Path_GetLane`, read as any car is). A search returns the nearest of the four values of
`sLaneCentres` (`0x0878706C`) that a mask allows (`Lanes_NearestMasked`, for the player's car). The other measures
are asked by nothing: the path's direction as a heading (`Path_GetDirection`), whether the car faces more than 60
degrees away from it (`Path_GetFacing`), whether another car stands within `0x17F` units on both axes and about 36
degrees ahead (`Car_IsNearAhead`), the nearest of the sixteen `sLanePositions` (`0x0878707C`; `Lanes_Nearest`).

### A car's state, colours and curves

A car's state block, behind its entity's `+0x8C` (`struct CarState`, `car_state.h`): its place at `+0xC0`, a curve
of ten words from `+0x47C` sampled every eighth of `+0x46C` and read by linear
interpolation, two tilts at `+0x38` and `+0x3C` eased a quarter of the
way to a target each time and bounded, and the rims' picture at `+0xA4`.
`Garage_LoadNeons` writes five colours of the chosen neon into palette
entries `0x9B..0x9F` (black when off, and always off in a link race);
each player's paint is copied into the palette's shadow from `0xD0`,
sixteen colours from the cars' table's paint row (`0x087848A0 + 0x0A`).
`Curve_Read` (`curve.c`) reads a second kind of curve, with its own
bounds, for the opponents (`Car_DriveToAim`). `car_curves.c`'s own reader of the first curve, its easing of the tilts
and its turns of a vector are called by nothing: the routines that need them hold them in line.

### The track's geometry and moving parts

The world also holds the track (C, `race_cars.c`,
`track_platforms.c`):

| Offset | Records | What they are |
|---|---|---|
| `+0x10` | 68 bytes | the walls' points: x, z, a platform (`+0x2A`), a height (`+0x38`) |
| `+0x14` | 48 bytes | the sectors: first point and number of points |
| `+0x18` | 32 bytes | platforms: a height (`+0x06`) added to what stands on them, flags (`+0x0E`) |
| `+0x1C` | 20 bytes | floors: a normal at `+0x0C` |
| `+0x48` | 8 bytes | one animation state a picture: time, frame, scroll x and y |

A sector's floor normal comes from three of its points (two triangles, averaged, for four), as a unit vector with
twelve bits of fraction. Four functions raise or lower one group of platforms and work the floors over them out again.
Four pictures of the track are animated each frame (frame step and scroll, from the picture's entry). **The camera
kept off the walls** (C, `collisions.c`): `Camera_PlaceView` hands the camera's move to `Sector_BounceOffWalls`, which
walks the walls of the camera's sector (`gCameraSector`). When the move runs into a wall less than 100 away (a
negative dot product with the wall's normal; `Wall_BounceVelocity`), the normal scaled by 18/1024 of that product is
added to it; a bounce strength is worked out and clamped to -25..-16, then replaced by -18. The cars' own bounces are
`car_wall_hit.c` and `body_walls.c`.

### A race's set-up and view

C (`race_scene.c`, `race_view.c`): both pages cleared and the blend
registers set; the IWRAM renderer prepared (0x52E4 bytes at
`gRendererIwram` (`0x03000220`), 0x1480 copied from the cartridge); sprite tiles loaded
from the race's picture directory (`sRacePictures`, `0x081F2B38`, asset store
`sRaceAssetStore` (`0x081E25F8`)); the world's sprite group built from a descriptor; the
entities set up and put into their sectors; the engine sound started.
Each frame the sky picture is drawn over the top 64 lines, scrolled by
the low 14 bits of the heading at `0x03000210 + 4` and clipped to the
window at `gRaceWindow` (`0x03005580`); the line interrupt (`DISPSTAT` bit 5) is
switched on and off around it; and a car's place is counted
(`Race_KeepCarPlace`).

### The credits (state 8)

`Credits_Open` (C, `credits.c`) opens background 1 in bank 5, draws the
heading (string `0x70`) and clears three counters: `gCreditsTimer`,
`gCreditsPage`, `gCreditsLine`. `Credits_Run` (C), once a frame:

1. picks the language's two tables (English for 0 and for German, 3;
   French for 1; Italian for 2): a page table of one byte a page, ended
   by a zero, and a table of pointers to the lines;
2. when the timer is zero, draws the next page (its lines centred
   vertically, from `71 - 8 * lines`) and sets the timer to 180 frames;
   otherwise counts it down;
3. a line starting with `'x'` is a legal notice, cut into rows by
   `Text_DrawLegalLine`; any other starts with its style digit and is
   drawn centred by `Text_DrawLine`;
4. when the page table ends, or B is pressed (sound 15), it sets the
   exit code and starts the fade out; once the fade is over it pops the
   scene number to return to from the stack at `gSceneKinds` (`0x03006188`) (count at
   `gSceneKindCount` (`0x0300617C`)) into `gSceneKind` (`0x0300004C`), asks for front-end screen 6 and goes
   to state 20.

`Credits_GetLine` (`0x08109FF8`, C) is the same line lookup as a function
of its own; `Credits_Run` holds it in line, so the function itself never runs (model spec §8eg).

### The front end

**42 screens**, each with a background picture and a palette bank in
the screen table at `rom:0x78D014`. A screen opens another through
`FrontEnd_GoToScreen` (`0x08126944`); `FrontEnd_GoToScreenNow`,
`FrontEnd_GoBack` (the back routine, text spec) and `Context_ResetStack`
(`map_context.STACK_RESET`) are in `front_end_navigation.c`: a
change pushes the screen shown, its cursor (`menuCursor`), its window
(`menuScroll`, `+0x3FA`) and its end (`menuEnd`, `+0x3FB`) on a stack of twenty (`stackDepth`,
`+0x46D`), asks for the new screen (`currentScreen`, `+0x412`) with the
screen table's bytes 6 and 7 as pending values (`+0x3F9`, `+0x3FC`,
`+0x3FD`), starts the fade-out and sets `changePending` (`+0x416`); back
pops the stack into the pending fields. Each screen ends with the button
hints (`FrontEnd_DrawHints`, `front_end_hints.c`). The context's `+0x414` holds the screen to open next
(`requestedScreen`); the front end leaves by an exit code in
`gExitCode` (`0x03005950`) (13 → state 8, 8 and 9 → state 13, 5 → state 14, 7 → a
race). The link code writes 1 there when a session ends
(`LinkRace_LeaveOnFailure`). Model spec §8dx.

The list screens (C, `front_end_menus.c`): a list
screen draws its background, its title (a string id, the text table's
key, through `FrontEnd_DrawString`: `Text_DrawLine` when the context's
`titleAsLine`, `+0x41C`, is set) and its rows from a table of string ids,
18 pixels apart from (36, 28); the row under `menuCursor` (`+0x3F8`)
blinks, colour 0 for 40 frames of every 64 (`MENU_BLINK_LIT`). The lists: RACE NOW
(random, custom), the six race modes (two in a link session), the four
languages, the challenge's pause menu, PROFILE, EDIT LICENSE.
`Settings_Snapshot` copies the eighteen menu rows' values (`menu.rows`,
`+0x4F4`, text spec §7b) into `gSettings` and sets word 0;
`Settings_Apply` takes the traffic and the difficulty back from it when
word 0 is clear. A screen's first frame sets `screenStarted` (`+0x411`).
The link lobby's screens (`front_end_lobby.c`, `MultiplayerScreen_Draw`): ACCEPT or
CONNECTING...., how many players are ready, and each ready player's name
(eight letters at `gPlayerNames` (`0x030057F0`)) beside READY; the lobby's frame
(`MultiplayerScreen_Run`) takes the host's track, mode, traffic and laps and
each racer's car from the link records when the race starts. Every
screen ends with `FrontEnd_DrawHints(screen, value)`, whose value is a
halfword.

**The mini-games' screens** (C, `engine_tuning_draw.c`, `engine_tuning.c`,
`nitrous_tuning.c`): Engine Tuning (screen 22) draws two profiles of 400 heights
(`rom:0x78C389`, `rom:0x78C519`) as slope pictures (`EngineTuning_Draw`
draws nine pieces of each curve, fills the space between them,
and centres the score at the top; its frame, `EngineTuning_Run`,
moves the place by the
speed, measures the gap between the curves 100 heights ahead, scores the
car inside it, fills the bar outside it and ends the run when the bar
reaches `0x7200`); `EngineTuning_SetPalette` would take its palette from a row of 24
colours of `rom:0x78C6A9` chosen by `+0x6D8`, but nothing calls it; a mini-game's results screen shows the
score `+0x6C8` and, in the career or from the challenge's list, the
record, and a score above it puts a part on sale (`firstPart + partRow *
partStep` of the mini-game's record at `rom:0x78E10C`); Nitrous Tuning (screen 23) draws
numbers with `FrontEnd_DrawNumber` (digits from picture 0x60, ten
pixels apart) and its texts with `Text_DrawWrapped` (lines of 31
letters cut between words). Nitrous Tuning's frame runs a count-down, a run
in which pressing two buttons in turn raises a level and scores, and
eight rounds; Pressure Tuning (screen 28) (`pressure_tuning_draw.c` and `pressure_tuning.c`)
draws each part once on each page, a bit of
`gGearPartsPerPage` (`0x03006410`) saying it is; its frame lights the lamps, then raises a
needle faster with each gear until A, scoring its distance to the
gear's target (`rom:0x78CA48`), over ten gears. Dyno Run (screen 29)
(`dyno_run.c`) keeps its state where the menu's rows are (a
union at the context's `+0x4F4`, to `+0x690`): eight lamps, each
showing a button (A, B, L or R) and moving along one of two routes of
byte positions; pressing the lamp's button while it is within 13
pixels of the target raises a bar and scores, a wrong or missing press
lowers it, the bar drains faster as the game goes on, and an empty bar
ends it. Each
mini-game keeps a best score (`+0x6C8`, `+0x71C`, `+0x5BC`, `+0x6AC`),
which a new profile clears.

**What a mini-game gives, worked out.** `scripts/minigame_model.py` runs the four games frame by
frame, and `scripts/probe_minigames.py` plays them on mGBA beside it, from BONUS or MINI GAMES, with
nothing written in memory. There are ten, two for each of the career's lists. Each opens with the
list's fifth or tenth event and puts one group's prize on sale:

| BONUS's row | Game | Score to beat | Opened by | Group |
|---|---|---|---|---|
| 1 | Engine Tuning | 3,000 | circuit level 1, event 5 | exhaust |
| 2 | Nitrous Tuning | 300 | circuit level 1, event 10 | engine |
| 3 | Dyno Run | 100 | circuit level 2, event 5 | drivetrain |
| 4 | Pressure Tuning | 5,000 | circuit level 2, event 10 | chassis |
| 5 | Engine Tuning | 5,000 | circuit level 3, event 5 | tires |
| 6 | Nitrous Tuning | 500 | circuit level 3, event 10 | turbo |
| 7 | Dyno Run | 150 | drag, event 5 | suspension |
| 8 | Pressure Tuning | 7,500 | drag, event 10 | brakes |
| 9 | Engine Tuning | 10,000 | drift, event 5 | controls |
| 10 | Nitrous Tuning | 600 | drift, event 10 | nitrous |

- **The part is not given, it goes on sale.** The message names it, but it still costs 4 points in
  its group's screen. The score must be above the record: 300 does not win the first Nitrous
  Tuning, 301 does.
- **MINI GAMES wins nothing.** It only keeps the best score. From the career or BONUS a score
  counts both ways.
- **Left by the pause, a game changes and saves nothing**, the best score included.
- **Engine Tuning** gives at most a point a frame, at 30 frames a second: half for being on the
  road, half for being in its middle. 10,000 points take five minutes and a half at the least.
- **Nitrous Tuning** stops at 1,048 points, when its eight tanks are empty. The button must be
  pressed ten times a second to get close (961); at six a second the game ends at 249.
- **Dyno Run** gives 3 points for a lamp pressed dead on the target, 2 within 7 pixels, 1 within
  13. PERFECT is already written a pixel away, for 2 points.
- **Pressure Tuning** gives 0 to 300 points by the needle's distance to the middle, times the gear's
  number. A miss ends the game. Ten gears stopped as well as the needle's steps allow give 16,038.

In 30 games the 99,724 frames compared are the game's. In 26 played to their end and 4 left by the
pause, the best scores, the prizes and the save are as worked out, and so are the 10 parts bought
after a win. The career's events are put done on the chip. The way in through a race won is read in
the code. An emulator observation.

**The mini-games' pages, worked out.** `scripts/minigame_page_model.py` draws the pages of the four games,
of the screens that explain them and of their pause, texel by texel, from the values the drawers
read; `scripts/probe_minigame_pages.py` plays the games on mGBA and compares each page drawn:

| Game | What a frame draws |
|---|---|
| Engine Tuning | the lines 16 to 143 whole, and what is laid over them; the rest only when the game opens |
| Nitrous Tuning | the whole page |
| Dyno Run | the graph and what moved: the background put back at the old places, then each thing at its new one |
| Pressure Tuning | each part once on each page, when its bit asks for it |

- **The engine's ten palettes are never shown.** A stretch of the engine's run has its row of colours in
  `sEngineTuningPalettes`, but nothing calls `EngineTuning_SetPalette`. Only a hit changes colours: the entries
  `0x92` and 35 flash for 60 frames.
- **A page can be one line too long.** `Picture_Draw` cuts a picture at line 16 without moving its `y`, so its
  last line is looked for too low: as many lines past 143 as were cut at the top. Engine Tuning's
  red fill reached line 144 in one game, and four texels stayed there until the end.
- **After a pause Pressure Tuning has lost its lever.** `PressureTuning_Draw` asks for the dial, the score, the
  lamps and the background again, but not for the gear lever and its word. They come back when they
  next change (68 frames later in the two games looked at).
- **Left from MINI GAMES, a game is covered by the screen before it.** The game sets `changePending` itself and
  leaves `leftScreen` as it was, so the fade runs the drawer of the pause or of the rules, over the game's own
  background and in its colours.
- **The needle is two texels wide**: `BytePage_DrawLine` writes bytes, and the video memory takes a byte into both
  halves of its halfword.
- **The needle's red is not a red.** The entry `0x20` is given 252 where 31 is the most: it runs into the green.

In 20 games, in the four languages, the 67,069 pages known from their first frame are the pages worked
out, 47,994 of them different (counted game by game), and so are 65,875 palettes read out of a fade and
the message of the 10 parts won. In 28 frames of a rules screen the page was not known, as the probe had
missed the one before; they are not compared. The pause's blink follows the console's own clock: a
frame may have its row lit or not. An emulator observation.

**The mini-games' sounds, worked out.** `scripts/minigame_model.py` lists what each frame asks of the
sound driver, `scripts/sound_effects_model.py` plays it on the four effect channels, and
`scripts/probe_minigame_sounds.py` compares the channels with the game's after each of the screen's frames:

| Game | Effect | When |
|---|---|---|
| Engine Tuning | 20, looped | from the opening; its rate is `revs * 600 / 8000 + 480`, in 8 Hz, given again every frame |
| | 2 | the road's edge is hit, when the flash of the hit before is over |
| | 4 | the engine is blown; the engine's sound is stopped |
| Nitrous Tuning | none | the game itself has no sound |
| Dyno Run | 5, at a gain of 16 | a lamp hit |
| | 1 | a wrong press |
| | 2 | a lamp gone without a press |
| Pressure Tuning | 11 | with 180, 120 and 60 frames left |
| | 6 | a shift that gives points |
| | 3 | a shift that gives none |
| the rules, the pause | 13, 14, 15 | the cursor moved, accepted, gone back |

- **The cancel sound of a game left is never heard.** Leaving a game of BONUS or MINI GAMES saves first, and
  `Save_Write` starts the driver afresh. `Sound_PlayEvent(SOUND_CANCEL)` comes just after, while the player has no
  effect channel yet: `Effects_Play` answers -4. Seen in the 20 games of 20.
- **Starting an effect and giving its rate are not at the same gain.** `Sound_PlayEvent` starts the engine at
  90, and `Sound_SetEffectRate` puts 64 in its place in the same frame.
- **The engine opens on the game before.** `EngineTuning_Open` gives the rate from `gMiniGameRevs` as the last game
  left it, then sets it to 1000: the right rate comes with the first frame.
- **The last beep of the countdown is cut by the shift.** The effects 11 and 6 share the channel 2.

In 20 games the channels are those worked out at 105,965 readings, none apart, over 376 effects started.
6,603 more readings, under a message or on a menu, are not compared. With `--heard`, each of the nine
effects is silenced once on a saved state: every time the bytes made by the mixer change. An emulator observation.

**A race's sounds, worked out.** `scripts/race_sound_model.py` gives the calls each frame of a race makes
to the sound driver, from the player's car as `scripts/simulate_race.py` drives it outside the console.
`scripts/probe_race_sounds.py` compares the four effect channels with the game's after every video frame.

| Effect | Under a roof | Channel | When | Rate and gain (setting at 8) |
|---|---|---|---|---|
| 20, the engine | 27 | 1 | all along, looped | `engineSpeed * 700 / curveRange + 400`, in 8 Hz: 3,200 to 8,800 Hz; 64 |
| 16, the tyres | 26 | 0 | their mean slip is past the limit of the smoke (lower in a drift) | `speed / 5000 + 2000`, in 8 Hz; 64 |
| 1, a knock | 22 | 3 | a wall just touched at 25.6 m/s or less; a shock; a landing after 5 to 8 frames in the air | its own; 72 |
| 3, a hard knock | 24 | 3 | the same above those limits | its own; 72 |
| 5, a change of gear | 5 | 2 | the gear changes, the nitrous not burning | 9,600 Hz; 64 |
| 6, the same, for a car with more nitrous | 6 | 2 | the nitrous parts are worth 64 or more | 9,600 Hz; 64 |
| 10, the nitrous | 29 | 2 | it starts to burn | its own; 72 |
| 8, the nitrous let go | 8 | 2 | it stops | its own; 72 |

A shock is heard by its impulse: past `0x4000` against a car and hard past `0x30000`; past `0x800` and hard past
`0x5000` against a vehicle of the traffic.

- **The eight other sounds are those of a covered road.** `Camera_PlaceView` sets the context's `altEventSounds` while
  the camera's sector has a ceiling. Twenty-four of the 32 tracks have such sectors on their way; the docks have none.
  On going in or coming out, the nitrous and the tyres start again at once with their other sound, the engine on the
  next frame.
- **A knock too soft to be heard still cuts the one before.** Each shock silences the effects 3 and 1 first, and only
  then looks at its impulse.
- **A wall is heard once.** `playerHitting` keeps it quiet until the car has run a frame without touching one.
- **The two sounds of a gear end at the same gain.** `Sound_PlayEvent` gives 16 to the effect 5 and 72 to the effect
  6; `Sound_SetEffectRate(5, 1200)` follows both times and puts 64, on the channel they share.
- **A gear, the nitrous and its end share a channel**, so each cuts the last.
- **The beeps of the countdown are refused**: they ask for the event 0.
- **The order matters to the roof.** The car, the walls and the other cars are run before the camera is placed, the
  traffic after. A vehicle met on the frame the camera goes in already has the covered sound.
- **The effects' setting counts twice.** The gain above is the channel's, already made from the setting.
  `Mixer_MixEffects` scales it again by the driver's volume, 8 times the setting: at 8 the 72 is mixed as 72, at 4 the
  36 as 18, at 1 the 9 as 1. Half the setting is a quarter of the loudness.
- **The mixing may cut a call in two.** `Effects_Play` writes the sample and the gain before the position. The
  interrupt fell between them 18 times, and mixed a frame of the new effect from the old one's place.

In 36 races, 29,158 frames driven again from the buttons held, the channels are those worked out at 115,552 readings,
none apart, over 3,610 effects started; the camera went under a roof or came out 43 times. With `--heard`, each effect
met is silenced once on a saved state: every time the bytes made by the mixer change. The camera's sector is read in
the game. The pause silences the four channels, and going back starts the engine's again. They are silent 2 to 4 video
frames after a finish; after a drag lost on a wreck (`RACE_FAILED`), some 210. An emulator observation.

**The front end's states** (C, `front_end_states.c`): state 4 (the
menus' first opening, after the legal screen) opens by keeping the settings, drawing the
shown screen's background, emptying the stack of screens and passing
the gearbox setting (`+0x772`) on to the race (`gRaceControls` (`0x03005568`) and the
player's byte of `gCarTransmissions` (`0x03005524`)); state 19 opens the screen asked for
with the cursor at the top, and music 7 on screen 0. A mini-game's pause
(screen `0x28`: CONTINUE, QUIT) is a screen of two rows whose row under the cursor blinks (the frame
counter's bits 3-5 above 2). `FrontEnd_Run`, the frame of states 4,
19 and 20, ignores the buttons while a fade runs, changes the screen
when the fade out ends (the new screen's picture, palette and sprites
loaded unless it is the screen left), runs the screen's own frame from
the table at `rom:0x78D8A4` and then acts on the front end's exit code
(13 the credits, 8 and 9 the garage, 5 state 14, 7 a race);
a link lobby left without one for fifteen minutes goes back to the
main menu. Screen 0, the main menu (`MainMenu_Run`, `MainMenu_Draw`), lists
six entries, the seventh of its table, TUNING MENU, never shown (texts at `rom:0x78D454`); A seeds the
random numbers from a frame counter and opens RACE NOW (screen 1), the career (screen 15),
the mini-games (screen 11), the garage (exit code 8), the profile (screen `0x18`) or the link
(screen `0x21`). Screen 1 offers the quick race, drawn by
`Race_PickRandomMode` (`race_random.c`: a mode other than 1, a
direction, opponents, laps, traffic and an opened track of the mode's
menu) and shown on screen `0x29`, or the custom race, whose type screen
2 sets and whose track screen 3 picks from the mode's menu (a closed
track refused). `Race_SetUpFromContext` then hands the context's choices to the
race's globals (mode, circuit = track + direction, scene, group,
opponents, car, laps, traffic).

**The message box** (C, `message_box.c`, `include/message_box.h`): every
question and message of the front end ("are you sure?", a car bought, a
reward) is a window at (20, 56 - 8 a line), 190 pixels wide, drawn into
pixels of its own and copied onto the page each frame; the page under it
is saved first (`gWindowBackup`, `0x03006320`) and put back when it closes. Its title is
wrapped at 182 pixels (the context's `messageLines`, `+0x74F`, counts
its lines), centred when it fits one; a second line, buttons placed from
the window's edges and framed, a frame and a footer follow.
`MessageBox_Confirm` (two buttons) and `MessageBox_Show` (one) run their
own frames until A (the button selected) or B (0) is pressed, right and
left moving between the buttons; the link is kept alive meanwhile, and a
lost link closes them (2 for a confirmation, its status at the
context's `+0x3C8`). The window's record is at `gMessageBox` (`0x03006330`); the
buttons at `rom:0x77C278` and `rom:0x77C2B8`.

### A race, from the career's side

The flow, in order:

1. `Career_TranslateMode` (`0x0812B8B4`) turns the context's
   game mode (`+0x4C`) into the career's mode (`gCareerMode`, `0x03006488`), the event's
   index in its mode (`gEventIndex`, `0x03006484`) and among the eighty
   (`gEventNumber`, `0x0300648C`), and sets the race from the event's record: direction,
   laps, opponents, traffic, the record's bytes 12 and 13.
2. The race runs (`Race_RunFrame`, `race_frame.c`). Its phase is the
   context's `+0x755`; phases 8, 9 and 10 are the three ways a race is
   lost (`Race_TestStateEight` to `Ten`).
3. `Career_RecordResults` reads the result: a win adds the
   mode's points (`rom:0x78E614`), counts the event, raises the parts
   catalogue and the car ladder (`Career_AdvanceProgressA` and `B`),
   calls `Event_GiveFlagRewards`, announces what
   opened ("UNLOCKED: …"), and keeps the statistics (wins at counter 5,
   losses at 6).
4. `MiniGames_Unlock` sends the program to a mini-game's screen
   after the fifth or tenth event of a mode, once; anything else goes to
   the results, state 6 (as `Career_ShowResults` also does).

**The race's end** (C, `race_progress.c`, `race_results.c`, `results_screen.c`). Each car's distance run is its laps
done times the distance of the path's last point plus its distance in the lap (state `+0xC4`); each car keeps the
leader's lead on it, plus 1000, in `+0xD4` (`Race_ComputeLeads`, which nothing calls: `Race_KeepCarPlace` gives the
places). The race's results are four rows of six columns at `gRaceResults` (`0x03005820`) (the model driven, the car's
index, its points, the car in each place, a second time and a first time), copied to `gResultsCopy` (`0x03005910`) for
the screens (`Results_CopyCars`). A count of points by place, as many as the cars racing for the first and one less
for each place after, is there and called by nothing (`Results_ScorePlaces`). The records (`Results_CheckRecords`):
the score of score races against the first records (index context `+0x4A`), a time against the second ones (the table
at `sCircuitRecordSlots` (`0x0877C4DC`)), and in a career event the event's record (28 on); music 8 plays when one is
beaten. State 6's opener `Results_Open` sorts and copies the results, keeps the first record before the race in
context `+0x780`, compares the records unless the race was lost (phases 8 to 10), notes a won career event in
`gResultsCursor` (`0x030061C8`), draws the mode's picture, calls `LinkRace_ResultsHook` in race modes 8 to 10, and
saves with context `+0x785` set around the save. The results are sorted on one column, the largest or the smallest
first (`Results_SortColumn`); the times are written as `mm:ss` (`Time_FormatMinutes`), with `'` and `"` in French. The
screen's menu (`ResultsMenu_Draw`) has two lines from the table at `sMenuRowTexts` (`0x0878D50C`), QUIT, and GARAGE in
a career event; the cursor (`gResultsCursor`, `0x030061C8`, the second line after a won career event) blinks, lit 40
frames of every 64.

## 3. Memory

### ROM

Code and data as in section 1; every table is [in source](#the-tables-in-source). The ones this page refers to most,
each declared in a header of `include/`:

| Address | Name | Shape | Read in |
|---|---|---|---|
| `0x081DE018` | `sPaletteBanks` | 512 bytes a bank, 256 colours | model spec §8dw |
| `0x081E0018` | `sPictureDirectory` | the menus' pictures, 36 bytes each | model spec §8dw, `read_picture_sites.DIRECTORY_POINTER` |
| `0x08786C78`, `0x08786CE0` | `sStateOpeners`, `sStateRunners` | one routine a state, or 0 | model spec §8dw |
| `0x0877B834` | `sMusicModules` | nine words: the music modules' addresses | audio spec, `find_music_map.POINTER_TABLE` |
| `0x0877B858` | `sEffectChannels` | one byte an effect id: its channel (32 bytes) | audio spec, `find_sound_effects.CHANNEL_TABLE` |
| `0x0878B618`, `B880`, `BB20` | `sCreditsLinesEnglish`, `sCreditsLinesFrench`, `sCreditsLinesItalian` | pointers to the English, French and Italian lines | model spec §8eg, `credits.c` |
| `0x0878BD88`, `BDC8`, `BE08` | `sCreditsPagesEnglish`, `sCreditsPagesFrench`, `sCreditsPagesItalian` | one byte a page: its lines | idem |
| `0x0877C2E4` | `sModeEvents` | five pairs: first event, number of events | text spec |
| `0x0877C2EE` | `sCareerEventLists` | five modes of a word and twenty pairs of string ids | `profile_flags.c` |
| `0x0878D9D4` | `sEventRecords` | eighty records of fourteen bytes | text spec, "The parameters" |
| `0x0878DE34` | `sCarMenuNames` | eighteen records of eight bytes | save spec |
| `0x0878DEC4` | `sLooksForSale` | 44 records of twelve bytes, eleven a group | `shop.c`, `career_progress.c` |
| `0x0878E184` | `sPartsForSale` | records of twelve bytes | `shop.c` |
| `0x0878E0DF` | `sPartLevelSteps` | four bytes a part slot | `profile_flags.c`, `part_grade.c` |
| `0x0875B738` | `sReciprocals` | 32,767 words, entry `n` = `2^24 / (n + 1)` | model spec, `vector_math.c`, `render_reciprocal.c` |

**The event record**, fourteen bytes (`EVENT_*` in `include/global.h`):

| Byte | Meaning | Read by |
|---|---|---|
| 0 | the unlock entry | text spec |
| 1 | direction | `Career_TranslateMode` |
| 2 | laps | idem |
| 3 | traffic | idem |
| 4 | opponents | idem |
| 5 | type: one bit, 1 drag, 2 drift, 4, 8, 16 the circuit lists | idem |
| 6 | non-zero when the event gives a flag | `Event_PickFlag`, called by nothing |
| 7, 8 | a small field of `+0x264` and the level the win raises it to | `Event_GiveFlagRewards` |
| 9, 10 | a second pair (used by event 13 only) | idem |
| 11 | flags ORed into `+0x260` | idem |
| 12, 13 | the opponents' engine force in 256ths, less 16, copied to `gDriveScale` (`0x03006164`), and the level of their ten groups of parts, copied to `gForcedPartLevel` (`0x03006150`) | `Career_TranslateMode` |

### IWRAM (`0x03000000`, 32 KB)

The renderer's ARM code is copied to `0x03000304` (0x5200 bytes) and
runs there. Every named global, with its room before the
next name and the C types that declare it, is in the generated
[RAM map](NFSU2_RAM_MAP.md) (`scripts/ram_map.py --write`). The ones
this page refers to most (`ghidra/symbols.csv`):

| Address | Name | What it holds |
|---|---|---|
| `0x03000000` | `gCreditsTimer` | frames before the next credits page |
| `0x03000004` | `gCreditsPage` | the next credits page (model spec §8em) |
| `0x03000008` | `gCreditsLine` | the next credits line |
| `0x03000048` | `gMusicPlaying` | the music module playing, -1 for none |
| `0x03005544` | `gCarProfiles` | a pointer to the eighteen car records of 51 bytes (`struct CarProfile`) |
| `0x0300554C` | `gEffectsVolume` | the effects setting |
| `0x030057B0` | `gLanguage` | 0 English, 1 French, 2 Italian, 3 German (model spec §8eg) |
| `0x030058AC` | `gContext` | the pointer to the context block (below) |
| `0x030058F8` | `gCurrentCar` | the car in use |
| `0x0300595C` | `gMusicVolume` | the music setting |
| `0x03005960` | `gRecords` | 108 words of records to beat, in three tables (12, 16, 80) |
| `0x030059D0` | `gMainPhase` | the main loop's phase |
| `0x03006080` | `gState` | the program state (`struct ProgramState`) |
| `0x03006490` | `gTwisterIndex` | the second generator's next word |
| `0x030064A0` | `gTwisterWords` | its 25 words |
| `0x03006060` | `gSoundConfig` | the sound driver's configuration (`struct SoundConfig`) |
| `0x03006520` | `gLinkSelf` | this console's 16-byte link record |
| `0x03006530` | `gLinkPlayers` | the players' link records |
| `0x03006550` | `gLinkStatus` | the link status and the number of players |

Others this page meets:
`gFramePhase` (`0x030057D8`, the frames since the race or the screen opened, whose parity
chooses the page drawn on), `gScreenFade` (`0x030057DC`, the screen
fade counter), `gRaceMode` (`0x030058A0`), `gExitCode` (`0x03005950`,
the front end's exit code), `gEventIndex`, `gCareerMode` and
`gEventNumber` (`0x03006484`/`88`/`8C`, the career's event indices),
`gKeysPressed` (`0x03006704`; 2 is B), `gSceneKindCount` and
`gSceneKinds` (`0x0300617C`, `0x03006188`, a stack of scene numbers to
return to), `gDriverBlock` (`0x0300605C`, the block handed to the
sound driver), `gPaletteShadow` (`0x0300594C`), `gDrawPages`
(`0x03006670`, the two drawing pages), `gShownScreen` (`0x030000C0`),
`gIwramCopy` and `gIwramFill` (`0x03006700`, `0x030066FC`, the copy
and fill routines' pointers), `gSceneDescription` (`0x030057D0`),
`gInterruptHandlers` (`0x03005890`), `gPlayerInputs` (`0x030059A8`),
`gKeysHeld` (`0x03006708`) and `gLinkMode` (`0x030057D4`, 2 in a link
race).

No global is named in EWRAM: the game keeps its large blocks there
behind IWRAM pointers, and they are described by their structures
(the context below, the allocator's blocks). Five names of
`symbols.csv` have no C declaration, because only routines
[kept in assembly](#the-functions-kept-in-assembly) use them: `gSoundMixedRuns` (`mixer_mix_music.s`) and the four
clipping buffers (`gClipPointsA`, `gClipPointsB`, `gClipTexPointsA`, `gClipTexPointsB`; `render_clip_polygon.s`).

### EWRAM: the context

`gContext` points to one block that most of the game reads: the profile,
the career, the settings and the race being built. `struct Context` in
`include/global.h` declares it, and
[the named RAM](NFSU2_RAM_MAP.md#the-structures-behind-the-pointers) lists its
fields by offset, with those of the world, the entities and the cars. That
list is generated from the headers, so it keeps up with them.

### The save

**What a race leaves on the chip, worked out.** `scripts/save_model.py` is `Save_Pack` and
`Save_Parse` as one list of bit fields, and `scripts/probe_saved_race.py` compares it with the
chip after a race, then switches the console off and on. A race is saved twice:

| When | What the image holds |
|---|---|
| the results screen opens (`Results_Open`) | the race's records and PLAYER STATS, the career as it was before |
| its first frame, a career's next event won (`Career_RecordResults`) | the points, the event, both ladders and the gates too, but not the win |

- **The last win is not saved.** `Career_RecordResults` writes the save, and only then adds the win
  to TOTAL WINS. Switched off there, the console comes back with the event won and paid, and one
  win fewer. It did so after all 20 paid wins compared. A loss is counted after the save in the same way.
  Anything that saves later keeps the count: the next race's results, a setting, a purchase (read
  in the code).
- **A record loses its hundredths.** A time is kept in minutes and whole seconds: a lap of 1:16.08
  comes back as 1:16.00, so the record is a little harder to beat once the console has been
  switched off and on.
- **What does not fit is cut.** The points keep ten bits (1,028 comes back as 4), a drift's score
  sixteen (92,120 comes back as 26,584). The minutes of the first four tracks' best laps and of
  the fifteen drags keep two bits, which is what their first record, 3:59, needs.
- **Left out**: the RIDE STYLE counter, worked out again when its page is drawn, the one counter
  nobody draws, and all of the underground mode but its points.

Over 38 races, the 60 images are the game's byte for byte. 1,011 readings of the chip, some
taken while it was being written, hold the new image's first blocks and the old one's others. The
38 profiles read back after the restart are as worked out. A cartridge started with an erased chip
saves the new profile worked out from its tables. The careers' states are written in memory, on an
emulator; what a mini-game gives is worked out [with the mini-games](#the-front-end).

**Everywhere else the game saves**, the underground mode apart. `scripts/probe_menu_saves.py` walks the menus with
buttons drawn at random, writes nothing in memory, and compares the chip after every save with `save_model.pack` of
the profile.

| Where | When `Save_Write` runs |
|---|---|
| the language screen, at every start | as it ends, on A; it waits for A without a limit, its cursor on the language saved |
| AUDIO, SELECT LANGUAGE, from the options or the pause | A, always: the test for a changed volume always answers yes |
| SETTINGS, from the options or the pause | A, only if one of the five settings changed |
| the keyboard, with a profile | the name finished, on the way back to VIEW PROFILE |
| the garage's list | right after a car is bought; the first one makes the profile exist |
| the looks' menu | B on its first level, not when a look is fitted |
| a group of parts | B out of the group, not when a part is bought |
| GO UNDERGROUND | the first time only |
| a mini-game | when it ends, won or lost; left by its pause, it saves nothing |
| DELETE ALL GAME DATA | after the profile is reset |

AUDIO, SETTINGS and SELECT LANGUAGE do not save in a link game. What can be lost, because it waits
in memory for the next save:

- **A part bought is not saved until its group is left.** Switched off on the group's screen, the
  console comes back with the 4 points and without the part. A look fitted is lost in the same way.
- **The car chosen in the garage is not saved on leaving it.** The console comes back to the old car
  unless something else has saved since.
- **A race given up counts as a loss, without a save** (free runs excepted). Switching off removes
  that loss, as it does a race's last one.
- **B in SETTINGS or AUDIO puts the old values back**, so nothing there waits for a save.

The age and the home town are never asked for. EDIT LICENSE is the only screen that opens them, and
nothing in the sources opens EDIT LICENSE. The age stays at 21, and the save has no place for it.

Over 24 walks and 34,363 buttons, 545 saves are the profile's image byte for byte, and the 24
profiles read back after a restart are the chip's. 288 of those saves wrote what the chip already
held. The walks reached 41 places besides races, not the link. An emulator observation.

**A save as a file.** `scripts/save_file.py` writes the `.sav` an emulator keeps from a readable JSON file, and reads
one back into it. `scripts/probe_save_file.py` compares its files with the game's. The game reads the file, every byte
of the chip is then turned into its opposite, and A on the language's choice makes the game save: the 504 bytes of the
image are the file's, and the last eight, which nothing writes, stay turned. That holds for 200 profiles drawn at
random by opposite pairs, in which each of the 3,765 bits that the game's own values set is 0 in one file and 1 in
another. An erased chip, or a file with one bit wrong, gets the new profile's file. 163 files saved on six walks of
the menus are the same once read and written again, and the stand-alone mGBA leaves the files expected on the disk.

`Save_Load` checks the sum and no value. A look past the last that the garage offers (`sGarageFieldMaxLevels`, 47 for
the paint and the tint) is read past the car's choices of parts: a vinyl 63 on car 17 stops the garage in `Car_SetUp`,
and car 0 goes on. So `save_file.py` refuses what the game never gives. Within these bounds 48 saves, with each level
of each look, open the garage, and 48 a race.

A new profile is made before the language is asked, so in English and in miles: French, Italian or German chosen then
does not bring kilometres. DELETE ALL GAME DATA, with one of those chosen, does (`Profile_Reset`, `profile_flags.c`).
An emulator observation, but for that last point, read in the code.

The EEPROM holds 512 bytes ([save spec](../specs/NFSU2_SAVE_FORMAT.md)). The profile header is the context's `+0x4AC`,
copied whole: `Save_PackHeader` fills it from the context before a save and `Save_UnpackHeader` reads it back after a
load, each ending with the nibble packer (`Profile_PackNibbles`, `Profile_UnpackNibbles`). `Save_Pack` and
`Save_Parse` are in `save_parse.c`, `Save_Load` and `Save_Write` in `save_io.c`, `Save_PackRecords` and
`Save_FillRecords` in `save_records.c`; the `eeprom` layer reads and writes the chip by DMA. The checksum is the first
500 bytes summed, plus `0xBADDC0DE` (`Save_Checksum`, `new_game.c`, is the same sum as a function that nothing calls);
bit 0 of save byte 0 is a one-bit field at `gSaveLoaderFlag` (`0x03006268`), tested by `Profile_Exists` and cleared by
`Profile_Delete` before the profile is reset and the save written. A new game (`NewGame_Start`) seeds a second
twister, `random.c`'s generator on its own words, with the frame counter times 1234 (kept at `+0x044`), gives 10,000
points and puts car 14 in the garage with its profile cleared; `Draws_MakeRow` and `Draws_MakeFourRows` draw the
numbers 0 to 19 without repeats into `+0x08A` (rows of ten or twenty, each ended by 22). `Event_SetUpRace` sets a race
up from the event chosen and names its three rivals from two lists of twenty by the current mode's row of draws
(`+0x048` bits 5-9 the next place, bits 0-4 the last); after the race `Event_StoreWin` sets or clears `+0x048`'s bit
10 by the result and the row's end, and `Event_RecordResult` counts the rival's races, the mode's wins and losses
(`+0x100`), takes the fee and gives the prize (`event_prizes.c`: `Event_GetFee`, `Event_GetPrize`, by the level of the
row of draws) and raises the level at `+0x03D`. `+0x048` is the first of eight event slots of 8 bytes (`struct
EventSlot`). The underground mode's state is kept in a copy inside the context (`+0x110` to `+0x1D1`, the draws packed
in three bytes a place) and given back from it (`event_prizes.c`).

## 4. The structures, as C declares them

In the headers of `include/`, one a subject. The RAM map lists
[the fields by offset](NFSU2_RAM_MAP.md#the-structures-behind-the-pointers) of the largest.

- **`struct ProgramState`** (`gState`, `global.h`): `current` at `+0x00`, `next` at
  `+0x01` (`0xFF` after `State_Set`), `stage` at `+0x02`, `timer` at `+0x04`, the screens' cursor from `+0x08`,
  `step` at `+0x14`.
- **`struct World`** (`gShownScreen`, `world.h`, 256 bytes): the race's world, the garage's, and the screen
  the front end shows: section 2, "A screen and its pictures" and "The track's geometry and moving parts".
- **`struct PictureEntry`** (`world.h`, 36 bytes): an entry of the directories of pictures and textures: flags,
  offset, width, height, frames, the speeds of an animated texture, format.
- **`struct Context`** (`gContext`, `global.h`): section 3.
- **`struct ProfileHeader`** (`global.h`; context `+0x4AC`, 64 bytes): the career's
  state packed in bit fields: the flags at `+0x74D` and `+0x74E`, both
  progress steps, ten bits of points, the eighteen bits of owned cars
  (across two words), the mini-game masks, five bits of `+0x260`, the
  name, the 38 nibbles in five words, the sixteen three-bit fields, the
  eight statistics, the current car and the events done.
- **`struct CarRecord`** (`sCarMenuNames`, `global.h`, 8 bytes): name (a string id),
  price, ladder gate, and `isNfsCar`, set for the five cars that the garage marks NFS.
- **`struct SaleRecord`** (parts and looks, `global.h`, 12 bytes): name, points added to
  the performance group, gate, the
  car profile's field, and a kind (1 to 4) that picks the word after a
  look's name.
- **`struct CarProfile`** (`gCarProfiles`, `global.h`, 51 bytes, packed): a byte,
  then the levels of the eleven looks (`partLevels`), a byte, then the levels of the 38 performance packages
  (from `packageLevels`, `+0x0D`).
- **`struct Entity`** (`entity.h`, 164 bytes) and **`struct CarState`** (`car_state.h`, 0x4F8 bytes, behind a car's
  `+0x8C`): section 2, "The world's entities" and "A car's state, colours and curves".
- **`struct CarHandling`** and **`struct CarModel`** (`car_data.h`): how each of the eighteen cars drives, and what it
  is drawn with.
- **`struct Vec3`** (`fixed_math.h`): three fixed-point words; matrices (`Mat3`) are nine words,
  row by row.
- **`struct RigidBody`** (`car_state.h`, 0xC4 bytes): momentum and inverse mass,
  angular momentum and inverse inertia, the velocities derived from them,
  an orientation matrix and its quaternion. Its units are measured: section 5, "Car physics".
- **`struct LinkRecord`** (`link.h`, 16 bytes): twelve bytes whose meaning
  goes by the record's role (a name, a race's settings, a frame, a result), then at `+0x0C` fourteen bits of flags and
  two of role.
- **`struct SoundConfig`** (`gSoundConfig`, `sound_driver.h`, 28
  bytes): a work buffer and its size, a block and its size (`0x2000`),
  the instrument table (`0x080431FC`), the effect bank (`0x08000210`),
  and the mixer kind (audio spec section 34).

## 5. The subsystems

Each subsystem with its functions and the files that hold them. A routine is in C unless the text says that it is
kept in assembly.

### Career and progress

- **Modes and events.** Five game modes, eighty events (15, 15, 15, 20,
  15). `Career_TranslateMode`, `Career_TestModeDone`,
  `Career_TestAllModesDone` (`career_results.c`
  and `profile_flags.c`).
- **Results.** `Career_RecordResults` (`profile_flags.c`),
  `Career_TestWin`, `MiniGames_Unlock`, `Career_ShowResults`
  (`career_results.c`).
- **Rewards and progress.** `Event_GiveFlagRewards`,
  `Career_AdvanceProgressA` (parts and looks), `Career_AdvanceProgressB`
  (cars), the new profile's progress (`Career_ResetProgress`) and everything
  opened at once (`UnlockAll_Run`, never called) (
  `career_progress.c`).
- **Gates.** `MiniGames_TestMask`, `Catalogue_TestGate`,
  `Car_TestLadderLock`, `MiniGames_TestSpent`, `MiniGames_Set`,
  `MiniGames_SetSpent` (`progress_gates.c`). A thing is open when its
  gate is not above the counter; car gate 99 opens on counter 0 above 499.
- **The cartridge's slip.** `Event_GiveFlagRewards` writes an event's
  second reward to the first one's field; no event's data shows it.

### Shop and garage

`Shop_BuyCar`, `Shop_BuyPart`, `Shop_BuyLook` and the
seven setters that open one thing each, called by nothing (`shop.c`); the part grades of
the current car (`Car_GradeParts`, `part_grade.c`). The garage's screen is `garage.c`
(`Garage_Open`, `Garage_Run`), its frame and its hints `legal_screen.c`, its menus `garage_menu.c`. The car it shows:
`Car_SetUp` (`car_setup.c`), `Car_StageAtlas`, `Car_SetUpRims`, `Car_DrawRims` (`car_dress.c`), `Car_Redress`
(`car_repaint.c`), `Car_TintWindows` (`car_tint.c`), `Car_CopyNeons` (`car_neons.c`), `Garage_LoadNeons`
(`car_effects.c`). Formats: [customisation spec](../specs/NFSU2_CUSTOMISATION.md).

### The profile

`Car_GetOwned`, `Car_CountOwned`, `Car_GetLockState`, `Car_ClearOwned`,
`Car_SetOwned`, `Car_TestOwned`, `Profile_ClearNibbles`,
`Profile_SetNibble`, `Profile_GetNibble` and `Profile_Reset` (a new
profile: car 6, volumes 4 and 8, ten points, the records to beat copied
from the cartridge) (`profile_flags.c`).

### Random numbers

Two generators. The engine's (`engine_random.c`) is a table: `Random_Next` (`0x08143ECC`) moves a position on by one
and answers the value there, among the 256 of `sRandomTable` (0 to 32,767), read in turn and round again;
`Random_Seed` (`0x08143EEC`) sets the position from its argument's low eight bits. The 256 values are 256 calls in a
row of Visual C++'s `rand()`, from the state `0x3D57BCAF` (`src/data/math_tables.s`). A race sets the position from
`gFrameCount` (`Race_SetUpCars`), so its random numbers have 256 possible beginnings.

The second one works on 25 words: `Twister_Seed` (`util.c`) and `Random_Below`
(`random.c`), whose constants are those of the TT800 generator as
remembered, not checked against a published copy. It draws the quick race and, on words of its own
(`Random2_Below`, `new_game.c`), the underground mode.

### Text

`Text_ResolveString` (`0x081079E8`, `text_draw.c`) picks a string by
id in the English, French, Italian or German table (or a fifth for any
other language), and gives the "missing" string at `sMissingText` (`0x0878B490`) for a
translation of one letter or none; `Text_DrawStyled` draws a string,
or a string id it resolves, in style 2 or `0x30` (a 24-byte style with
its font from the style table); `Text_DrawStyled`, `Text_DrawLine`, `Text_Draw` and
`Text_DrawGlyph` draw it, the glyph drawer adding a style value to each
texel (a palette offset; model spec §8eq). Beside them: the legal lines of
the credits (`Text_DrawLegalLine`, `legal_text.c`) and the string helpers of `util.c`,
`Text_Copy` (a byte copy), `strlen`, `strcat`, `Text_Reverse`,
`Text_FormatNumber`; `strcmp`, `atoi` and a number drawn at a fixed place
(`Results_DrawNumber`, `race_phase.c`) are called by nothing.

### Fixed-point mathematics

Numbers carry twelve bits of fraction (`FX_ONE` is `0x1000`). The game
layer has its own vector routines (`vector_math.c`):
`Math_SubVector`, `Math_AddVector`, `Math_MulVectorMatrix`,
`Math_ScaleVector`, `Math_CrossVector`, `Math_DotVector`,
`Math_Reciprocal` (from the table at `sReciprocals` (`0x0875B738`)),
and three that nothing calls: `Math_NormalizeVector4`, `Math_MakeRotationY` and a binary search of an
`s16` table (`Math_SearchSineTable`). The engine layer has the rest: matrices and
`Math_TransformVector` (`engine_matrix.c`), the square root (`Math_SquareRoot`, `engine_root.c`), the sine, the cosine
and the arc tangent (`Math_Sin`, `Math_Cos`, `Math_ArcTangent`, `engine_trig.c`).

### Car physics (reading)

A car's body is a rigid body (`struct RigidBody`). The player's car is driven by `PlayerCar_Drive`,
an opponent by `Car_DriveToAim` (both [kept in assembly](#the-functions-kept-in-assembly)), and each hands its body to
`Car_RunPhysics` (`car_frame.c`) for the frame's steps.
`Car_ApplyWheelGrip` (`car_physics.c`), which only `Car_DriveToAim` calls, turns two
wheels' slip into a friction force capped by load times grip and applies
it to the body; `Body_UpdateVelocities` derives the velocity and the angular velocity from the
momenta after a shock (`Car_BounceAtPoint`, `Car_PushBody`). The names are readings; the units and the rules below are
compared with the game, in two ways: models in metres, kilograms and newtons, close to the game
(`predict_car_motion.py`, `predict_car_shocks.py`, `traffic_model.py`), and models in the game's own whole numbers,
equal to it to the unit (`player_model.py`, `opponent_model.py`, `vehicle_model.py`).

**The units.** A place is in 1/256ths of a unit and 80 units make a metre, so 20,480 of
its steps do (`UNITS_A_METRE`).

| Quantity | Unit | Where |
|---|---|---|
| a place | 20,480 a metre | `struct Entity`, `RigidBody.position` |
| a velocity | 640 a metre a second | `RigidBody.velocity` |
| a wheel's `spin` | at the tyre's edge: 128 times a velocity on the player's car, 256 times on an opponent's | `struct Wheel` |
| `along`, `speed` | 20,480 a metre a second, `SPEED_UNIT` (5,692) a km/h, 9,107 a mile an hour | `struct CarState` |
| `engineSpeed`, `curveRange`, `shiftSpeed` | turns a minute | `struct CarState` |
| `ratio` | the engine's turns for one of the wheels', in 1/32,768ths | `struct CarState` |
| `mass` | three times the kilograms | `struct RigidBody` |
| `gBodyPull` | 20 a metre a second squared: 61.4 in a race (`RACE_PULL`), six times the earth's, 35.8 in the menus' world | `cars.h` |
| a force (a spring's push, a tyre's hold) | 34.13 newtons | `Car_RunPhysics` |
| an angular velocity | 128 a radian a second | `struct RigidBody` |
| `inertia` | 75 a kilogram square metre: 2,895 of them for every car | `struct RigidBody` |
| `stiffness` | 2,731 newtons a metre | `struct Wheel`, `struct Axle` |
| `damping` | 171 newtons for a metre a second | the same |
| `gripFactor` | the most a tyre holds over what it carries: 1/4,096ths for the player, 1/1,024ths for an opponent | the same |
| `brakeForce` | 4,096 takes 0.05 m/s off the rim, 4.3 newton seconds, a frame | the same |
| `curve` | about a newton metre of torque, at 21 frames a game second | `struct CarHandling` |

**The game's second is not a real one.** `gFrameRate` is 25,500 over the timer's count for
the last frame. The timer counts 16,384 a second, so `gFrameRate` is 1.556 times the frames
really drawn. A frame's step is one over it, and a car then covers 0.64 of the way that its
speed, as shown, would give. The race's clock counts real time.
The main loop does not wait for the screen, so whatever takes the processor's time moves the race:
with the same keys, a lit neon has the car wrecked two video frames sooner in one drag, by the time
its colours take in the fade-in (save spec, section 5n).

**The statistics' distance** adds `speed / 4096` once a frame drawn, 65,536 a mile, without
the step. It would be right at 8.2 frames a second; at the 16 measured it counts twice the
way that the speed shown gives.

**The tyre.** The engine's turns come from the wheels' spin by 0x109A and the ratio: that is a
tyre of 34.5 cm. The cars agree on how long a metre is: their wheels stand 1.57 m apart
and their axles 2.19 m, for a wheelbase of 2.35 m in their record.

**The y axis points down.** A fall is a velocity above 0 and a spring pushes towards minus.

**The springs.** Each pushes the car up by its depth and its damper. The Skyline's are
175,000 newtons a metre in front and 120,000 behind; its 1,540 kg press them by 16 cm.

**The tyres.** A tyre holds the car by a sixteenth of its slip, until that reaches its grip:
0.91 of what it carries for the Skyline, at 35,000 newtons at most. A car at rest reaches it
at 15 m/s of slip, so a tyre slides gently and never lets go at once.

**The opponents' tyres** (`Car_ApplyWheelGrip`) follow other rules. There are two, in the
middle of the axles, and their springs are taken as always pressed by 27 cm. Each holds by an
eighth of its slip, twice the player's, up to 51 m/s of slip: 140,000 newtons. Past it the
hold falls to half. The grip factor should set that limit, but every car's gives more, so it
never counts. An opponent's rim answers as 170 kg, the player's as 85.

**The engine.** A frame gives each of the player's rims, in metres a second, 0.00035 times the
throttle (1.2 at most), the torque, the gear's ratio and the wheel's share. The engine's speed
moves by 1,000 turns a minute at most; what is left over pushes or holds the wheels. When a
higher gear is engaged the code counts 2,000 turns too many (`1000 - rise`, where the other
side has `rise - 1000`), so each such change gives the wheels a push.

**The turns.** The steering gains 4.4 degrees a frame, up to 48. The game takes some of the
turning off when the car turns away from where it goes (`sYawDampingCurve`), but only past 15
degrees of drift: `Curve_Read` gives the first sample over a curve's whole first step.

**What forgets the step.** The engine, the brakes, the yaw's damping and the air's drag act
once a frame drawn. A car then pulls and brakes harder when the console draws faster. The
brakes do not slow the car themselves: they slow the wheels, which then slip.

**The air** hardly counts, by a slip of the original. `PlayerCar_Drive` works out what to take
from the speed's square, then takes it along the way from the car's place to its centre of mass
(20 cm ahead and, on most cars, 20 cm up), which was still in the variable, and not along the
velocity. So the air pulls towards the car's tail whichever way it goes, speeds up a car in
reverse, and presses it on the ground a little. At 180 km/h it takes 0.02 metres a second a
frame; along the velocity it would take 0.19. The opponents have none.

**On the screen** a game second is 1.556 real ones, so the fall seen is 25 metres a second
squared: two and a half times the earth's.

Measured on mGBA by `scripts/measure_car_physics.py`, one race of 270 frames drawn at 15.8 a
second: the distance moved is 0.9997 of what the velocity says, `gFrameRate` is 1.546 times
the frames drawn, the tyre has 33.6 cm (the wheels slip a little), the statistics add 1.0006
times what is said above.

`scripts/measure_car_forces.py` measures the forces the same way, on one car driven straight
and then lifted six metres and let go. The springs carry 0.985 of the weight; the car falls at
61.1 metres a second squared (61.4 from the code); the speed gained and lost is 1.03 times
what the tyres' slip gives; the brakes take 24 metres a second squared between 100 and 40
km/h.

`scripts/predict_car_motion.py` goes further. It holds the player's and the opponents' physics
written in metres, kilograms and newtons, works out each frame from the one before and compares
(mGBA, one race: 343 frames of the player's car, 1,849 of three opponents', without those where
a car touches something). The figures are what the car did over what the model says:

| | Player | Opponents |
|---|---|---|
| speed gained along the car | 1.002 | 1.001 |
| speed gained across it | 1.004 | 0.999 |
| turning gained | 0.996 | 0.996 |
| slip of the tyres | 1.002 | 1.000 |
| the engine's push, in the air | 1.000 | see below |

A port can start from that script and from those below. The lean of the body drawn in a race
is the body's own rotation, which they work out: see "the lean on the screen" below.

**What drives the opponents.** Their rims gain, each frame, the drive table at the rims' speed
(`driveForces`, worked out before the race) times the throttle, the wheel's share, the car's
`driveScale` and the catch-up. The throttle is 1.2 nearly always. They go through no gearbox.
The table is steep, and the line drawn between two of its points goes over 32 bits in places:
the drive then jumps.

**The catch-up**, on a circuit, works on the gap between the last lines the two cars crossed:

| The opponent is | Its drive |
|---|---|
| in front of the player | a 16th less every 51 m, down to a half at 410 m |
| a lap in front | a half |
| behind, up to 150 m | nothing more |
| behind, up to 880 m | 1 % less to 9 % more, by the row read |
| behind, at about 885 m, for 13 m | 5.4 times; 10.6 at the easy difficulty |
| a lap behind | a fifth more |

So the catch-up mostly waits for the player. The last but one line is a slip: `band` is not held
to the 13 rows of `sCatchUpSpeedGains`, the words after the table are read, and one of them is
an address. Made to happen on mGBA, by writing the distances of the two cars: the rim gained
1.705 and 5.005 m/s in a frame, as the rule says. The difficulty comes first: 0.51, 1 or 1.2 of the drive.

**The opponents' brakes** are never used in a race. `Car_DriveToAim` brakes before a corner of
the path, but above a speed that the corner sets, and the sharpest corner of the 32 tracks (40
degrees) sets it at 303 km/h. The limit is lower in the menus' world. What stops an opponent is
the player's car: at less than 4.8 m in front of it, its wheels are blocked.

**A drag race** has the same catch-up with its own three tables, and two things of its own:

- **HARD is easier than DEFAULT.** The drive is scaled by 0.17 at EASY, 1 at DEFAULT and 0.55 at
  HARD, where a circuit has 0.51, 1 and 1.2: the last two look exchanged. On Main Street the
  first opponent does its first 400 m in 14.9, 9.0 and 10.8 seconds.
- **An opponent also gives way to the other opponents.** With any car just in front it gets no
  drive. Past 184 km/h it brakes as well: 25.6 m/s a frame behind the player's car, 6.4 behind
  another opponent.

Behind the player nothing changes up to 350 m. There the row read is again an address, for some
13 m: 13 times the drive at EASY, 3 at DEFAULT, then a drive backwards at DEFAULT and HARD.

`scripts/predict_opponents_drive.py` compares all this with races on mGBA, rim by rim, to
0.01 m/s in a frame:

| | Frames of an opponent | The same in the model |
|---|---|---|
| a circuit, DEFAULT | 1,992 | 1,961 |
| six drags on four tracks, the three difficulties | 9,624 | 9,571 |
| of these, behind another car | 164 | 163 |

In the others the gap to the player crosses one of the catch-up's steps, or a car has just gone
over the first line. None braked for a corner; the fastest did 226 km/h in a drag.

**The shocks.** Against a wall a car is felt at two points: 60 cm ahead of its place, within
1.25 m of the wall's line, and its place, for the corners. The wall gives back 25 to 16
sixteenths of the speed met, the most for a slow shock, the least past 10 m/s. That is for a
car of 1,365 kg: the impulse forgets the mass, so a heavier car comes off less and meets the
wall again a frame later.

Between two cars (`Car_MeetFollowingCars`), each is two points, 65 cm ahead and 45 cm
behind, and two points within 1.44 m touch. Each car takes 20 to 17 sixteenths of the speed
they closed at, whatever they weigh: they part faster than they met. Three slips show:

- the push is cut to its sign before it turns the cars, so they turn by 3 radians a second
  for a metre of offset when it goes towards -x or -z of the map, and not at all otherwise;
- once a car has touched one, each next one near it (5.5 m) that it closes on is pushed too;
- half the way of the frame is looked at, so two fast cars can go a little into each other.

`scripts/predict_car_shocks.py` finds the shocks from the plan's walls and the cars' places and
works out each car's speed after them (mGBA, one race, opponents put near the player's car):

| | Shocks | What the cars did over what the model says |
|---|---|---|
| walls | 204 | 1.003 |
| between cars | 28 | 1.000 |
| the turning, between cars | 28 | 0.997 |
| none said | 2,049 | no jump missed |

**A whole race outside the game.** `scripts/simulate_race.py` joins these models and adds the choice of the way
(`Car_FollowPath`, `Car_DriveToAim`), the laps, the places and the ground. It starts from the grid and is given back
the length of each frame and the entity the dust and the thrown pieces leave free. The opponents and the traffic of
this paragraph are the models in metres, and the player's car is the one recorded on mGBA; races to the unit are
[further down](#car-physics-reading), under "The opponents to the unit". Nineteen races on eight tracks, one to three
laps, the player's car parked or driven round, with the light traffic (nine), the medium (four) or the heavy (six):

| | Opponents' frames | The same in the model |
|---|---|---|
| the point of the path, shortcuts included | 87,332 | all but 10 |
| the lane | 87,332 | all |
| the throttle | 87,332 | all but 4 |
| the speed, one frame on, within 0.5 m/s | 87,332 | all but 61 |
| a shortcut drawn, taken or not | 92 draws | all |
| a vehicle of the traffic, one frame on | 106,410 | all but 2, to the last unit |

Those start again from the game at each frame. The traffic run alone from the start, among the
recorded cars, is right from the first frame to the last in thirteen races. In the others one
vehicle taken out a frame too early or too late changes the next ones: with the heavy traffic at
the city hall, only 11 % are still in their place.

Left alone from the grid to the finish, the opponents finish within
2.2 % of their time in the game (the median; 2.8 % on average, 12.7 % at most) when they draw
their shortcuts themselves, within 1.5 % (12 % at most) when given those of the game. A twentieth
race (the docks, heavy traffic), played to test the finished model, was as right frame by frame but had
one opponent 18 % late. A race is
sensitive: a car a few metres off meets another vehicle, or comes to a shortcut on another draw.

**The player's car from the buttons alone.** `scripts/player_model.py` follows
`asm/player_car_drive.s` and what it calls, in the game's whole numbers and with what 32 bits keep
of them: the steering, the pedals, both gearboxes, the nitrous, the engine, the four wheels, the
sectors, the walls, the shocks with the other cars. In the same nineteen races:

| | Frames | The same in the model |
|---|---|---|
| every number of the car's state, one frame on | 33,912 | all but 1, to the last unit |
| the random numbers the dust takes (8 while the tyres smoke) | 33,912 | all |

In the one frame left, it touches an opponent that has finished: these opponents' model takes those away.
Driven from the grid by the buttons held, the car keeps the game's place up to the first meeting with an opponent or a
vehicle that these models in metres have some metres off. With the opponents and the traffic in the game's whole
numbers too, it keeps it to the end in every race compared: the figures are under
"The opponents to the unit". When nothing of the race is
given back but the grid, the length of each frame and the free entity, the player driven by a
simple pilot, the opponents finish within 4.4 % (the median; 13.4 % at most).

A thing it showed besides the air: in a shock between cars the turning counts for an 85th of what
it should, so only the speeds of the two centres matter.

**A drag race.** With the player's lanes and gears of a drag (`ai_lanes.c`, `ai_steer.c`,
`shift_hint.c` and their part of `asm/player_car_drive.s`), both models run a drag as well
(`--track main_street_drag`). Ten drags on six tracks (Main Street both ways, the warehouses, the
fairground, the freeway both ways), five with the player starting at once and five with it
300 frames late:

| | Frames | The same in the model |
|---|---|---|
| every number of the player's car, one frame on | 7,039 | all, to the last unit |
| an opponent's point, lane and throttle | 18,362 | all |
| an opponent's speed, one frame on, within 0.5 m/s | 18,362 | all but 15 |

With the opponents in whole numbers, every drag compared follows the game to its end from the buttons alone ("The
opponents to the unit"). The opponents in metres, left alone from the grid with the player late, finish within 0.6 %
of their time in the game (the median of 15; 3.8 % at most). What it showed:

- **The gears are always by hand.** Whatever the option, a drag has no automatic box, and the
  buttons are read from the rows after the gearbox's three (`traffic_tests.c`). A shift up near
  the shifting point (within 199 turns a minute, `Car_GetShiftHint`) scales the engine's force by
  1.5 for some 14 frames; with the manual box and the throttle held, by 0.1 for half as long,
  and the gear goes back.
- **The steering is the lane's.** `Car_SteerToLane` adds its push to the steering before the
  buttons' value is read: the player only chooses the lane.
- **An opponent's distance in the lap overflows.** Its squares and product keep 32 bits, so at
  Main Street's start the distance is -59,160 units where whole numbers give 126,401. The
  catch-up reads that distance; a model in wider numbers gives the opponents a wrong gap from the
  first frame.
- **A drag counts no lap.** No line is taken off the count, the stage is always done, and line 0
  backwards is measured from the first line.
- **The opponents keep out of each other's lane.** One refuses a lane another opponent holds, and
  does not take the middle lane before a bend. On the warehouses' track an opponent that starts in
  lane 6 runs into a wall some 60 frames in, in the game as well.
- **Any contact ends a drag** (`Race_EndOnContact`, `nitrous.c`): a car that touches a wall, a car
  or an entity loses it at once. On the fairground's track backwards the late player's car met a
  wall 463 frames in, and the race stopped there. A linked drag is left out: a car that touches
  something there drives on.

**A drift.** A drift is the player's car alone on one of the twelve circuits (`--drift`): no
opponent and no traffic. The car has no nitrous: `asm/player_car_drive.s` skips that block. It takes
the second set of its handling record (`car_handling.c`): its own centre, drive shares, brakes and
grip. Its tyres burn rubber from a slip of 140,625 (some 9.4 m/s), where it is 250,000 elsewhere.
`scripts/drift_model.py` counts the points as `drift_score.c` and `drift_bank.c` do. Fourteen
drifts were played on ten circuits; the 90 seconds ran out before the lap's end, or the pilot braked
until the game stopped the run:

| | Frames | The same in the model |
|---|---|---|
| every number of the player's car, one frame on | 20,966 | all, to the last unit |
| the points' counters, one frame on | 20,966 | all |
| the car from its buttons alone, and its points, from the grid to the end | 14 drifts | all 14, score included |

What it showed:

- **A slide** starts above 55 km/h, the tyres burning rubber, the car going more than 5 degrees
  (0xE2) off its heading. It lasts while the car turns by more than 63 (1.4 degrees) a frame or
  still burns rubber, and a quarter of a second more.
- **The points of a frame** grow with the square of the speed over 43 km/h, with the angle in
  degrees and with the angle again (up to 22.5 degrees), and are scaled by the frame's length.
- **The multiplier** rises to 2, 3, 4 and 5 as the slide's points reach 200, 400, 800 and 1,600.
  At the slide's end the points are banked, times the multiplier. A wall loses them and puts the
  multiplier back to 1: 21 times in these drifts.
- **The multiplier falls** by one each time a second and a half goes by under 55 km/h, as the menus'
  values were kept (`gSettings` word 0): twice here, from 3 to 1, after the pilot braked.
- **The clock runs during the frame.** The waits are counted in `gRaceFrames`, which the screen's
  interrupt advances 60 times a second, about three or four times a game frame. The points read it
  one or two counts past the frame before's end, and in 9 frames of 20,966 it moved inside the
  routine, between the multiplier's part and the slide's. No rule on the frames' lengths gives it
  (88 % at best). The recording keeps the counters at each video frame: the first one where a wait,
  the heading kept or the slide's flag differs gives the count read. Each statement reads the clock
  again: at a slide's start a screen came once between the slide's wait and the multiplier's, and
  that count is read back from the multiplier's wait. When the routine has written nothing at one
  screen's end and everything at the next, it may have read either count, and the recording cannot
  tell which: the model takes the earlier one only when only that one gives the game's counters
  (6 frames of 53,976, in 36 drifts).

**The banks no pilot reaches.** The simple pilot makes some 80 points a slide, and its time runs
out before the lap is done. `scripts/probe_drift_bank.py` writes in the memory to bring the rare
banks about, then works out each frame of the points from the game's counters of the frame before,
leaving out the frames a write fell in. Six drifts, 12,173 frames of 12,173 right:

| Written | Drifts | What the game did | Model |
|---|---|---|---|
| `gUnbankedPoints` (`0x03006378`) at 9,999 in a slide | 2 | banked at once, the slide going on: 10,000 or 10,001 points | 4 of 4 |
| the same, `gRaceScore` (`0x03006384`) at 999,000 | 1 | the score held at 999,999 | 1 of 1 |
| `gTimeLimit` (`0x03006368`) far off, 3,000 points waiting between slides | 2 | `FinishLine_Run` banks them: 3,017 × 5 and 3,019 × 5 | 2 of 2 |
| nothing | 1 | the time runs out (`RACE_TIMED_OUT`) | - |

At the time-out nothing banks the points that wait: 47 were lost in one drift, and while the
screen fades the slide still counts them (19, then 20) without ever banking them. Only crossing the
line banks them.

**The time-out.** `Hud_SetTimeLeft` decides it, once a game frame: the time left is `gTimeLimit`
less `gRaceFrames * 100 / 60`, in hundredths, and below zero the race is `RACE_TIMED_OUT`
(`drift_model.time_left`; `last_clock` gives the last count with time left, 5,400 for a limit of
9,000). The clock is the screen interrupt's, so the frame cannot be told to one: the HUD reads it at
a moment the video frames do not show. In four drifts on four circuits
(`probe_drift_bank.py --kind timeout`) the game timed out in the first frame whose last clock read
was past 5,400, or the next one, as the model allows.

**The lean on the screen.** A career race opens with `gSkipGrounding` (`0x03006158`) set
(`RaceScene_OpenCareer`). `RacingCar_Run` then never calls `Car_SettleOnGround`, and
`Car_BuildTransform` draws each car with its body's rotation, `body.orientation` times 4. The
wheels on the ground, the ground and wheel heights and the springs' speeds
(`CarState+0x060..+0x090`) stay as they were set up: 4 wheels on the ground, every other word 0,
in six drifts, a circuit and a drag on mGBA. The
two tilts (`tiltX`, `tiltZ`) are only read on the other branch, and their only writer,
`Car_EaseTilt`, has no caller. The lean drawn is the orientation the models already work out to
the unit.

**The springs the game never runs.** `Car_SettleOnGround` is not the physics' springs (those are
`Car_RunPhysics`'s, above): it lays four body corners over four falling wheels, for the drawing.
`RacingCar_Run` calls it only while `gSkipGrounding` is clear and the race is neither opening nor
driven, in `RACE_COUNTDOWN` (1) or `RACE_FROZEN` (6), since `PlayerCar_Drive` sets the flag again
each frame it runs. No scene reaches that:

| Opener | Flag | Frame | Entities run |
|---|---|---|---|
| `RaceScene_OpenCareer` (every race, `MAIN_OPEN_RACE`) | set | `Race_RunFrame` | yes |
| `GarageScene_Open` (the title) | set | `TitleScene_RunFrame` | yes |
| `RaceScene_OpenWithPlayer` (the career's garage, two other states' openers) | clear | `GarageScene_RunFrame` | no |

`World_RunEntities` has two callers, `Race_RunFrame` and `TitleScene_RunFrame`. In the career's
garage on mGBA the flag is 0 and the race phase 1 for 260 frames, and the springs' words stay at
their set-up values: 4 wheels on the ground, every other word 0. There the garage car is drawn by
the other branch of `Car_BuildTransform`, from four ground heights of 0: level. In a race's
countdown the phase is 11 (`RACE_HELD`), not 1, and the car is driven.

`scripts/springs_model.py` follows the routine in whole numbers, and `scripts/probe_springs.py`
makes the game run it: at one frame of a race it writes 0 in the flag and `RACE_FROZEN` in
`gRacePhase`, and compares the player's car with the model each frame after. The opponents keep
their own routine. The wheels start at the set-up 0 and fall to the ground or are put on it:

| Probes | Frames | Result |
|---|---|---|
| twelve tracks, one write each (frames 150 to 900) | 2,388 | every frame exact: the four wheels' speeds, the body's heights and speeds, the wheels' heights, the wheels on the ground and the car's height |

On eleven the ground was level under the four corners; on `freeway` the four heights differed
(35,071 to 34,106) and the car had no wheel on the ground for two frames. Over wheels on a level
ground at 0 (`industrial_tour`) the body's height overshoots to 4,088 and settles at 3,437, where
the pull of -112/100 of the gap meets ten times the stiffness (heights grow downward).

**The eighteen cars.** `--car` puts any of the eighteen models in the player's hands
(`gPlayerCars[0]`, `0x03006168`). `--parts` fits every package of the current car's profile at one
level: the 38 bytes from `packageLevels`, three levels a group. The race turns them into the ten
parts' points (`player_car.c`, `Performance_SumGroup`). No line of the model is one car's own: it
reads the car's handling record and its parts from the state. Eighty-five races were played, with
the simple pilot or one that holds A and L (the nitrous, in an automatic gearbox) on the straights:

| | Races | Frames right, one frame on | From the buttons alone, to the end |
|---|---|---|---|
| the eighteen cars, no parts: a circuit, a drag and a drift each | 54 | 60,352 of 60,352 | circuits 18, drifts 18 with their score, drags 18 |
| tuned at levels 1, 2 or 3, the nitrous burnt on the circuits | 31 | 34,178 of 34,178 | circuits 24, drifts 4, drags 3 |

Six of these twenty-one drags need the opponents in whole numbers, below. With the opponents in metres, some 40 cm
from the game's after 60 frames, the player's car touches one where the game's did not.

**The opponents to the unit.** `scripts/opponent_model.py` moves the opponents in the game's own
whole numbers, as the player's model does the player's car. It follows `Car_FollowPath`
(`track_walls.c`), then `Car_DriveToAim` (`asm/car_drive_to_aim.s`, read in
`docs/attempts/ai_drive_08104B80.c`): the brakes before a bend, the change of lane, the steering, the
throttle, `CatchUp_ScaleSpeed`, `Opponent_CheckCarsAhead`, the drive on the rims,
`Car_ApplyWheelGrip` on wheels 0 and 2, `Car_BounceOffWalls`, `Body_Step` at twice the step, the
body laid on the ground's normal and its quaternion rebuilt (`Quat_FromMatrix`), and
`Car_MeetFollowingCars`. After every car it runs `FinishLine_Run`, `Car_UpdateLapProgress` and
`Race_KeepCarPlace`. `simulate_race.py`'s `exact` runs a race from the grid this way, the player's
car by the buttons held:

| Races on mGBA | Frames | Every car to the unit, to the end |
|---|---|---|
| seven drags on Main Street, the six that the opponents in metres lose among them | 3,291 | all seven |
| four circuits of the docks, no traffic | 5,636 | all four, the opponents' finishes to the frame |
| twelve circuits on twelve tracks, light, medium and heavy traffic | 16,596 | all twelve, and every vehicle (51,852 vehicle-frames, 1,559 thrown) |
| four more drags, with no traffic | 1,989 | all four |
| three opponents stuck by the probe (`probe_stuck_car.py`) | 3,479 | all three, put back on their path and on to the finish |
| six circuits played on to the player's finish (`--whole`), four with traffic | 18,564 | all six, to the last frame: the player's car after its finish, the opponents after theirs (33,965 car-frames) |
| three drags on to their last frame | 1,869 | all three, the player's car after its finish |

What the whole numbers take from the game:
- **The drive table is read one word past its end.** `Curve_Read` takes the sample after the one
  the speed falls in; over the last stretch, past the top speed, that is the word after the 21
  samples: `gContext->raceDistance` (`+0x2F0`), the statistic of the distance the player has driven
  (`+= speed >> 12` each frame, `player_car_drive.s`). An opponent at full speed is pushed by how far
  the player has gone in the career. The recording keeps that word (104 bytes from `+0x28C`).
- **The drive on a rim is signed.** `driveScale` (`CarState+0x1A0`) is declared unsigned, but the
  product is shifted with `asr`: past the top speed the curve's drive is negative, and it slows the
  rims a little instead of throwing them forward.
- **The laps and places are counted after every car.** `Race_RunFrame` runs the entities, then
  `Car_UpdateLapProgress` for each car, then the places. An opponent's catch-up reads the gap and
  the places of the frame before; the finish line runs after the opponents, so they see the player
  finish a frame late.
- **A drag's cars are at the lap's last stage every frame.** `FinishLine_Run` sets bits 0-1 of
  `lineFlags` to 2 for a sprint or a drag before testing the sector, whatever lines were crossed.
- **A drag's places go by z.** `Race_KeepCarPlace` counts the cars further along z, the way round
  given by `gTrackGroup`'s parity: Main Street's group is odd, so place 1 is the greatest z.
- **The emulator's snapshot is taken in the middle of a frame.** The core stops while the screen is
  drawn: the physics is done, but the laps and places may not be, or be half done. The model
  works them out from the places instead of reading them.
- **The path's angles are the renderer's.** `Car_FollowPath` and `Car_IsNearAhead` call
  `Render_ArcTangent` (`render_trig.c`), whose division is a product by `sReciprocals` with the
  divisor held from 1 to 0x7FFE, not `Math_ArcTangent`.

- **A car stuck is put back.** After 250 frames stopped, or 150 out of sight and away from the
  player, `Car_FollowPath` clears `stuckFrames` and calls `Entity_PutOnPath` with the next point:
  the place is the point's, the heading its direction, the sector its own, the height the ground's,
  the body 0x1900 above it; the speed and the rotation are kept. `probe_stuck_car.py` writes 251 in
  an opponent's `stuckFrames` (`CarState+0x4C8`) and follows the race on.
- **A finished car reads past its path.** On a track whose path is one segment, an opponent that
  has finished goes on round it, and `Car_FollowPath` reads the two points after the last: the
  next track's header and first placement, read as points. The model reads them too.

- **A finished player's car is let go and braked.** `RacingCar_RunByState` runs a finished car
  (`ENTITY_FINISHED`) as before, then sets `gExitCode` (`0x03005950`) and fades the screen out; the
  race leaves `RACE_RUNNING` once the fade is over. From the next frame `PlayerCar_Drive` skips the
  steering and the pedals (lines 423 and 474 of its reading), sets `braking` and reads `KEY_LEFT`
  for the buttons in the rest of the frame (the hand-brake, the nitrous, the gears); `lastButtons`
  keeps the buttons held. `player_model.drive(..., exiting=True)` does the same, and `exact` sets
  it from the frame after the player's car is first seen finished. The game shows seven or eight
  frames of it: in three drags and five circuits, every one to the unit. `simulate_race.py
  --whole` plays a circuit on until the race is left.

On `city_hall` the simple pilot left the player's car against an obstacle from about frame 2,100
to the end of the 30,000 video frames: 4,800 frames of contact, followed to the unit. On an
emulator. The obstacle was the far edge of the first ramp's gap, hit too low.

**The ramps, jumped.** City Hall crosses the same street twice by a ramp 6.4 m high, a gap of 15.4 m and a floor 1.6 m
high on the other side, whose edge stops a car under 2.4 m (`track_platforms.c`, edges 6 to 19). The simple pilot is
too slow for it because it weaves: it steers by the heading alone, lets the wheel go too late, swings by 50 degrees
either way and keeps lifting off, at 15 to 24 m/s. With `--steady` it steers by the heading the car will have 0.2 s
later at its present turn (`simulate_race.turned_on`): it reaches the edges at 47 to 55 m/s and clears both. In the
model, the recorded car taken 6 m before each edge at other speeds clears it every time from 38 m/s at the edge, never
under 34; between the two it hangs on how it meets the far edge. Financial District's ramp is a step down of 3.2 m:
every speed tried, from 15 m/s, passes. Four races of one player to the finish, both circuits both ways: 5,214 frames,
every car to the unit, the jumps included.

**The title film's car.** The title (`Title_Open`) stages the player's car on the `stadium` path as
an entity of type 41 (`Car_RunOnPath`), and `TitleScene_RunFrame` runs it: the opponents' routine,
`Car_FollowPath` then `Car_DriveToAim`, but in the menus' world, where `gWorldIsRace`
(`0x0300616C`) is clear. Four branches of the routine read the flag:

| Line of the reading | In a race | Behind the menus |
|---|---|---|
| `Car_FollowPath`, the drive | `Car_DriveToAim` once, with `gFrameRate` | twice, each with twice `gFrameRate` |
| 355, a sharp bend's speed | `0x1B0000` | `0xB0000` |
| 480, the drive into each rim | shifted by 8 | shifted by 12: sixteen times weaker |
| 510 and 544, the body | the opponents' grip (`Car_ApplyWheelGrip`), then laid on the ground | `gBodyPull` and the player's four wheels (`Car_RunPhysics`), not laid on the ground |

`Car_SetUpEntity` also doubles each wheel's `gripFactor` there (`car_handling.c`). Once the title
script has ended (`gTitleEnding`, `0x030061D4`), `Title_Run` lights the car's nitrous flame every
frame. `opponent_model.Race(..., in_race=False, pull=...)` follows the four branches, and
`scripts/probe_title_car.py` boots the cartridge, takes the language screen with A and compares
each run of the film from its first frame, every field of the car: three runs, 1,606 frames, all
exact, through rates from 10 to 32. The film ends on its script, at frame 604 of 646, never on
the path's end. On an emulator.

**The title script and its camera.** Two routines move the title's view. `TitleScript_Run`
(`title_effects.c`) plays the 116-byte script at the end of `Title_Run`; `Camera_PlaceView`
(`asm/camera_place_view.s`) places the camera at the start of the next frame, from
`TitleScene_RunFrame`, with the garage flag set and `gViewMode` at 4. In that view the garage's
idle turn and the pad are skipped, and the camera stands on a circle round the car:

| What | How it is worked out |
|---|---|
| `gCameraX` | the car's x plus `sin(heading) * gViewTilt >> 14` |
| `gCameraZ` | the car's z plus `cos(heading) * gViewTilt >> 14`, plus `0x2000` |
| `gCameraSector` | searched 72 units ahead of the camera, from the sector it stood in |
| `gViewHeading.y` | the script's heading in hundredths of a turn, plus the car's, at the end of the script |
| `gCameraHeight` | the ground under the camera, read last by the script |

The tilt is the circle's radius: the script's tilt commands move the camera nearer or further.
`gTitleCameraDistance`, which commands 3, 4 and 7 set, is read by nothing: its five literal pool
entries (`0x0810C26C`, `0x0810C4E8`, `0x0810C524`, `0x0810C61C`, `0x0810CC44`) are all in the
title's own routines, which write it or test it against their own target. The distance moves only
take time. Once the script has ended, `Title_Run` grows the three pictures by 4 every second frame
and sets `gExitCode` past 63; from then on the script no longer runs and the view keeps its last
heading.

`scripts/title_script_model.py` works out the script, the camera and the title's end, and
`probe_title_car.py` compares them with the car: over the same three runs, 1,606 frames, the
car, the camera's place and sector and the script's fifteen globals are the game's at every frame.
56 frames were read while `Title_Run` was running: inside `Car_Redress` after a paint was
written, inside a bumper's 200 rows, or between the script and `gFramePhase++`. Each holds one of
the states the model passes through, which it lists. On an emulator.

**The title's pictures.** Once the script has ended, `Title_Run` draws `Title_DrawPictures`
(`src/game/title_effects.c`) every frame before it grows them: the menus' pictures 35 to 37
(`sPictureDirectory`) as the first three entries of the effect group, blended, all of size
`0x2000 / gTitleGrowth` as it stands before the frame adds to it, round (56, 48):

| Picture | Place | Tile | Kind |
|---|---|---|---|
| 35 | `0x4000 / size` left of 56, `0x1000 / size` above 48 | 0 | 7 |
| 36 | (56, 16) | 0x20 | 3 |
| 37 | `0x4000 / size` right of 56, `0x1000 / size` above 48 | 0x60 | 7 |

They start at size 0x2000, all three on the centre, and spread out as they shrink.
`effects_model.title_pictures` gives them, and `probe_title_car.py` compares their fields on each
frame they are drawn: `SpriteList_Flush` puts them out of use at the frame's end but leaves their
fields in place. Each frame is read as the model's step for it starts, so its pictures are the step
before's. The 41 frames of the title's end, sizes 0x2000 down to 112, are exact.
On an emulator.

**The race's camera to the unit.** `Camera_PlaceView` runs right after the entities in
`Race_RunFrame`, so each frame's camera comes from the one before and from that frame's player
car. `scripts/race_camera_model.py` follows it in the game's integers:

| Step | What the routine does |
|---|---|
| depth | while the nitrous burns, `gRaceView.depth` goes down by 4 a frame towards 150 less a 32nd of `0x800` less the gap between the car's heading and its velocity's angle; otherwise back up by 4 to 150 |
| too far | more than 1,024 units from the car (not in view 3), the camera is put on it, in its sector |
| heading | the car's in view 0; otherwise `Render_ArcTangent` from the camera's last place to the car, not kept to a turn; Select adds half a turn |
| place | the view's offset (`sViewOffsetsZ`, plus `(128 - depth) << 9`) turned by the heading; view 0 stands there, the others make up 210/256 of the way |
| walls | the move is pushed by each wall of the camera's sector it runs into, 18/1024 of the move along the normal, and the push is kept only when it points towards the car |
| sector | after the move, a camera lost from its sector takes the car's; the sector 72 units ahead is searched from its own, then two steps away (`World_FindNestedSector`), else its own is kept |
| height | half way to the ground under the offset place, except in views 0 and 4 |

`scripts/probe_race_camera.py` plays a circuit with the simple pilot, every package at level 3,
L held 60 frames in 300 (the nitrous) and Select 20 in 250, and chains the camera from the cars
on show before the countdown to the player's finish without ever setting it back: the 22
circuits in view 2 and five of them in view 0 (the CAMERA option at 1), 27 races and 34,252
frames (877 of them with the cars on show), every value exact (place, sector, height, heading,
depth, move, view). They took the nitrous 4,359 times, Select 2,466 times, a push away from the
car 20 times and the nested search 7 times (2 of them found nothing).

What no race reaches, the probe writes in the emulator's memory (`--poke`): the view, the switch
back behind the car (`gViewWasNone` at 1 with the option at 0, `Camera_PlaceBehindCar`) and the
camera 2,000 or 3,000 units from the car. Two races, 2,408 frames, are exact with every view
from 0 to 5, the switch back, the reset on the car (twice in view 2, never in view 3) and two
walls' pushes kept. A write is read in its frame or up to two frames later; and while the camera
stood 2,000 units away in view 3 the game ran one or two video frames a frame instead of three
to five, so 45 frames were read after the car moved and before the camera did. The probe counts
both (`late_writes`, `read_inside`).

**The drag's shake and the action camera.** In a drag `Camera_PlaceView` shakes the view:
`gViewShake` (both halves) is the speed along the heading (`along >> 15`) times a draw of
`Random_Next` less `0x3FFF`, times 3, over 2^20; 0 in any other race. The camera's draw is the
frame's last, except while the player's car burns rubber (`gContext->burningRubber`): its
transform, built after the camera (`Entity_TransformFromCorners`, `Car_BuildTransform`), throws
two pieces of smoke, four draws each, so the frame makes nine draws and the camera's is the
first. With the ACTION CAM, an entity near the car fixes the view on it (view 7,
`Camera_FollowEntity`); `View_RunModeRoutine` then runs `View_SetUpOnFollowed` instead of
`Camera_PlaceView`: the heading from where the camera was to the car, the camera on the entity
at the ground's height, the depth back to 150, the shake left as it was. When the car leaves it,
the view goes back through `View_Switch`: with the option at 0, view 2 and the camera put behind
the car at once; with the option at 1, view 0 (the camera not moved, then put on the car as too
far). The four drags, with the option at 0 and at 1, 3,186 frames, are exact, shake included
(2,108 frames shaken, 12 entries in view 7 and 8 exits); which entity takes the view, and when,
is read from the recording, like the keys. The 22 circuits run as drifts, 32,429 frames, are
exact too. On an emulator.

**What the camera hands the drawing.** The routine ends by setting up the frame's view
(`race_camera_model.screen`):

| Value | In a race (`Camera_PlaceView`) | On an entity (`View_SetUpOnFollowed`) |
|---|---|---|
| `gViewWindow`'s matrix | `Matrix_TurnY` by minus the heading | the same |
| its place | minus the camera's x and z, and minus the car's height plus 16 and `sViewOffsetsY` (256ths) | minus the entity's x (negated before the shift) and z, the ground less `gViewHeight` |
| `gHorizonLine` | 0 outside view 0, kept within 64 lines | left as it was |
| `gRaceWindow` | the page, less its last line | the same |
| the centre | the page's middle, lowered by the horizon (and 8 in view 0), both shaken | the page's middle, lowered by the horizon and 8 |

In views 0 and 1 the horizon the camera reads is the one the player's car's transform set the
frame before (`Entity_TransformFromCorners`, after the camera: the ground's slope, `m[7]` times
-128 over 2^14). The window is not what the frame leaves: `Render_DrawBox` sets it to each box it
draws, so the frame ends on the last box's (71,533 frames of 72,171 kept the camera's). The
59 races, 72,275 frames, are exact, the screen included (72,171 frames
compared); 2 frames read while the routine ran hold its transform half written or turned for the
offset, and are counted (`screen_inside`). On an emulator.

**The player's car's transform and the bumper view's horizon.** Right after the camera,
`Entity_TransformFromCorners` builds the player's car's ground record through
`Car_BuildTransform` (`scripts/car_transform_model.py`): the car's rotation followed by the
view's, and the car's place moved by the view's and turned by its first and third columns. In
views 0 and 1 it then sets `gHorizonLine` to the record's `m[7]` times -128 over 2^14, which the
next frame's camera reads. The rotation has two forms:

| `gSkipGrounding` | Rotation | Where |
|---|---|---|
| 1 | the body's orientation (`body.orientation`, 4096ths) times 4 | every race and the title film (`RaceScene_OpenCareer`, `GarageScene_Open`) |
| 0 | two axes from the slopes of the four ground heights, normalised, their cross product negated, turned by the tilts and the heading; gPlayerTilt set on the way | the garage and the screens opened by `RaceScene_OpenWithPlayer` |

With the horizon worked out too, the 59 races are exact: 72,171 records of the
player's car compared, the horizon of views 0 and 1 included. 15 frames were read after the
camera and before the car was built (they hold the last frame's record, `car_inside`) and one, in
the written race where the game ran a frame a video frame, at a point not known (`car_unread`).
Outside the repository the same model was run on the title film (974 frames, exact) and in the
garage, the slopes' form: 873 readings of 898 exact, 24 built with the view of the reading
before, one not explained; the garage's floor is flat, so the slopes themselves are checked by
the tests only. On an emulator.

**The smoke of a car burning rubber.** While one of the first four cars burns rubber
(`gContext->burningRubber` above 0), `Car_BuildTransform` throws two pieces a frame
(`Piece_Throw`), worked out by `scripts/pieces_model.py`:

| | Value |
|---|---|
| place | the car's, plus its model's pieces point (`sCarModels[car].pieces`, 12 higher) and that point mirrored across, turned by the car's rotation |
| draws | four a piece (`Random_Next`): fall, size, speed across, speed along |
| fall | `(-0x200 - (draw >> 5)) >> 2` |
| size | `((draw - 0x3FFF) >> 6) + 0x200` |
| speed across and along | the car's over 196 (towards 0), plus `(draw - 0x3FFF) >> 6` |
| each later frame (`Piece_Run`) | moved by its speed times `gFrameStep` over 256, half a picture frame older; taken out at 12 frames (picture 5 of the race has 6) |

Nothing else moves them: no fall speed is added, and the ground is never met. The probe reads
the pool's pieces each frame and chains them from the first: over the 59 races 80,300 pieces
were thrown and 958,525 readings of a piece compared, all exact. The drifts throw nearly all of
them; a drag only at its start. Frames read in the middle of the game's frame are named: 8 read
before or between the two throws (their random index 8 or 4 draws short, `pieces_unread`), 9 read
while the entities ran (each piece moved or not yet, `pieces_running`), and 2, in the race where
the camera was written far off and the game ran a frame a video frame, taken from the game
(`pieces_reseeded`). On an emulator.

The opponents never throw any: `burningRubber` is set only by `PlayerCar_Drive`, which runs for
a car with a player (`RacingCar_Run`), so out of a link race only the player's car burns
rubber. Every piece of the 59 races was the player's.

**The frame's ground records.** `GroundRecords_Reset` sets gGroundRecordCount back to 0 each
frame; every entity drawn then takes the next of the world's 64 records (`World.grounds`, 48
bytes: a rotation and a place seen from the view), and keeps its number in `ground` (`+0x88`,
0xFF once 63 are taken: the last record is never given). `scripts/ground_records_model.py` works each one out:

| Taken by | When | Record |
|---|---|---|
| a piece (`Piece_Run`, `Entity_TakeGroundStraight`) | while the entities run, before the camera | the view's own rotation, the last frame's view |
| the player's car (`Entity_TransformFromCorners`) | after the camera | two: its own (`car_transform_model`) and the next, its spoiler's when it has one: its own moved to its model's `(0, secondY, secondZ)` (`Math_TransformVector`) |
| an opponent (`Race_RunFrame`, which holds `Opponents_Run` in line), a traffic vehicle (`Traffic_RunVehicles`) | after the camera, when it has a mesh and the last drawing marked it in sight (`FLAG_DRAWN`) | `Entity_TransformFromView` with this frame's view |
| the scenery the drawing runs as it comes to it | during the drawing | the same |

`Entity_TransformFromView` places the entity by the view (its place moved by the view's, turned
by the view's first and third columns) and leaves the record as it was when the entity is
further ahead than 0xDAC and not always drawn (`FLAG_ALWAYS`). A car's rotation, while
gSkipGrounding is set, is its body's orientation times 4 followed by the view's; any other
entity's is a turn about x by its pitch, the view's, then a turn about y by its yaw, with the
renderer's own routines (`Render_RotationX`, `Matrix_Multiply`, `Render_RotationY`).

The probe reads the records taken and the entities holding a number each frame. An entity that
took none this frame keeps an older number, so a record counts as the game's when one of its
holders gives it; a free entity (its status 0) keeps the number of the last record it took.
Over the 59 races, 922,661 records were worked out exact, 2,232 left as they were by an entity
too far ahead; a race with a spoiler written into the garage car's profile (`--spoiler`) gave
its 499 spoiler records exact.

**The order of the numbers.** The counter hands the numbers out in the frame's order, so who
took a record also says which number it got (`ground_records_model.in_order`):

1. the pieces that ran, from 0, in the order of the entity pool (`World_RunEntities` runs it
   from the first entity on; a piece thrown this frame has not run yet, its time still 0);
2. the player's car's two, right after the last piece;
3. the opponents that take one, by their numbers;
4. the traffic vehicles that take one;
5. what the drawing runs.

The probe checks this order on every frame it compares: 72,149 frames in the 59 races. In the
race where the camera is written far off, two readings fall right after the counter is set
back: 11 records left by an entity too far ahead were written after them and are not compared
(`ground_unread`), and 22 frames that hold a frame never read are taken from the game
(`ground_reseeded`), as its pieces are. Which opponents and vehicles take one is not predicted:
the drawing sets `FLAG_DRAWN` and the next take clears it, and a reading of a long frame may fall
between the two. On an emulator.

**The smoke drawn.** Right after taking its record, each piece is drawn by
`Glow_DrawAtOrigin` (`src/game/rain.c`), worked out by `pieces_model.glow`:

| Step | Value |
|---|---|
| place | the record's origin (`Math_TransformVector` of a zero point): across, height, depth |
| kept | a depth from 8 to 3999, and a centre `(x * scale >> 16) + 112`, `(y * scale >> 16) + 80` inside the screen's 240 by 160, edges left out |
| scale | `(sReciprocals[depth] >> 8) * focal`, the focal being `gRaceView.focal` (`+0x1C`, the camera's depth) as the last frame's camera left it: the pieces run before the camera |
| sprite | the first entry of `gEffectGroup` not held by a lasting effect (`Effects_SpawnRefused`), shown once and blended (flags 3), kind 1, palette of the race's picture 5 |
| frame | `0x1E8 + 4 * (time >> 8)`, the time after this frame's step |
| size | 0x30 either way: the edges `((x -/+ 0x30) * scale) >> 16` give the width; zoom `sReciprocals[width] >> 10`, moved by `(width >> 1) - 8` |

The sprites shown once are put out of use by `SpriteList_Flush`, entry after entry, just before
gFramePhase moves on; a reading of the frame's end may fall during it. The probe reads the
effect group each frame: over the 59 races 135,361 sprites of the pieces were worked out
exact, in the entries the model gives them, and 1,369 frames were read while or after
the flush put them out of use, their values kept. On an emulator.

**The lamps and the exhaust flames.** After the camera, the cars draw their lamps through
`Glow_Draw` and the player's exhaust flames through `World_DrawProjectedPicture`
(`src/game/projected_effects.c`), worked out by `scripts/effects_model.py`. Both project like
the smoke, but with this frame's focal and the race screen's centre (`gRaceView.centreX`, `centreY`):

| Sprite | When | Point, size, picture |
|---|---|---|
| head lamps | the car turned more than 0x1000 from the camera's angle: it faces it | `headLight` 5 inward and 20 ahead, and its mirror; size 0x20, frame 430, kind 2, race picture 0, blended |
| rear lamps | otherwise, while `braking` | `tailLight` and its mirror; the caller's size, frame 0x19E, kind 1, picture 1, blended |
| flame A | the player's car seen from behind, nitrous on, outside RACE_HELD | `exhaust`; size 0x30, frame `0x1D0 + 4 * (flame >> 8)`, kind 1, picture 53, shown in view 2 only; loops |
| flame B | the same without nitrous, while lit (a gear change lights it at 0) | the same; plays once and goes out |

The lamps need gSparksShown. The player's car draws them from `Entity_TransformFromCorners`
while a view is shown, against `0x4000 - gGarageAngle`, size 32; the other cars from
`Race_RunFrame`, against `0x3FFF - gGarageAngle`, size 64 (32 once the entity's speed field,
0 for a car, passes 127). The flames move on 0x100 a frame in any view, but not in RACE_FROZEN.
The probe reads gGarageAngle and gSparksShown each frame: over the 59 races 29,588 sprites
of the lamps and flames were found exact, each car's as a run of the effect group, and the
flames left as the model leaves them. One frame of the race with the camera written far off
leaves flame B a step further than the model, in view 3, where nothing is drawn (`flames_unsettled`). On an emulator.

**The countdown's digit, and the whole group.** `Countdown_Run` (`src/game/countdown.c`) runs
after the world is drawn. While the race counts down or is held and no fade runs, it spawns the
digit: race picture 23 at (56, 6), tile 446, kind 3, blended, zoomed by
`((gCountdownTime >> 10) << 4) + 64`, the time as it stands before the frame adds
`50000 / gFrameRate`; the frame that ends the third digit puts it out of use at once. With it
(`effects_model.countdown`), every sprite of a race frame's effect group is accounted for in the 59
races, none raining: the smoke's, in the pool's order, then the player's lamps and flames, the other
cars' lamps in their order, and the digit, from the group's first entry, nothing in use after
them. The probe checks the whole group on 72,147 frames, 1,556 of them with a digit.

The digit's time is found from the times read at the frames' ends, as nothing else records it:

| Reading | Time before the frame |
|---|---|
| one step on from the last | the last time |
| the same time and digit as the last (one game frame read twice) | the last frame's |
| more than a step on: the reading came a game frame late | the time less this frame's step (418 frames) |
| a new digit, time 0 | the last time, or the last time and a step when that step did not end the digit |
| two digits on | none: the frame read came after the last digit |

gFrameRate read at the end of a frame may already be the next frame's: a step is matched against
both. 2 readings fell inside `Countdown_Run`, the sprite spawned and the time not yet
written (`digits_inside`). On an emulator.

Nothing else can draw into a race's group. `gEffectGroup`'s address is held only by the scenes'
openers and closers, `Game_RunFrame`, `Countdown_Run`, `Glow_Draw`, `Glow_DrawAtOrigin`,
`World_DrawProjectedPicture`, the two rain routines and `Title_DrawPictures`. Of the glows'
callers, `Glow_Run` is the routine of entity type 7, and none of the 876 race placements
(`export_world_objects.read_placements`) is of that type; the thrown objects need `Thrower_Run` and
the lamps of `Entity_RunWithLamps` need that routine, and nothing reaches either.

`traffic_model.Camera` is a camera in metres, which only says which
vehicles the camera shows.

**The traffic to the unit.** `scripts/vehicle_model.py` runs the vehicles in the game's whole
numbers, in the order of the frame: `Traffic_SpawnByPlayer` before the player's car moves, the spawn
points after the finish line, then each vehicle by its entity's number
(`asm/traffic_run_vehicle.s`), with `Entity_BumpCars` and `Car_PushBody` on the cars. With
`opponent_model.py` it follows the twelve races above to their last frame, every car and every
vehicle to the unit. What the game does:

- **The contact is never cleared.** In `Entity_BumpCars`, once a vehicle has touched one car,
  every car near it after that one is pushed as well. For the long vehicles (the bus and the fire
  engine) the second test replaces the first instead of adding to it.
- **The player's point is never moved in a race.** The player's entity keeps its path point and
  segment (`+0x92`, `+0x72`) at 0: every vehicle it brings walks from the path's first point.
- **A vehicle inherits what the last one left.** `Traffic_Spawn` clears neither the turning
  (`+0x38`) nor the time thrown (`+0x56`) of the entity it takes. A vehicle made where a thrown one
  went spins from the start; a negative turning halved each frame never ends (`-1 >> 1` is -1), so
  it turns by one unit a frame for good.
- **The distance to the player is unsigned.** `gTrafficDistance` (120,000) is compared as 32 bits
  without sign.
- **What was drawn is told by the ground record.** A thrown vehicle goes after 500 when the
  renderer did not draw it (bit 2 of `+0x0A`). The emulator's state is read at the last video frame
  of a game frame, often while the screen is drawn: the mark may be half set. `Traffic_RunVehicles`
  gives each vehicle that was drawn a ground record (`+0x88`) and clears the mark. So the record
  tells once the vehicles have one, and the mark itself before; a vehicle that has just gone is
  left out of `Traffic_RunVehicles`, and the mark of the frame before is taken. The marks themselves are worked out by
  `drawn_sectors_model.py` ("What a race frame draws, worked out").

What the joined models show:

- an opponent changes lane when the player is in its own, from 60 cm behind to 9.6 m ahead. For
  this the lanes are counted 3.2 m wide, twice what the opponents' own aims make them;
- an opponent more than 20 cm above the ground flies: no tyre holds, and it falls at 57.6 metres
  a second squared. On the ramps of the city hall this makes the jumps;
- a slip of more than 72 m/s goes over 31 bits once squared: the game then takes the tyre to
  hold fully, and does not ease the throttle;
- two districts have ramps, set by the way round (`track_platforms.c`): 3.2 m high in the
  financial one, from 1.6 to 6.4 m at the city hall.

**The traffic.** `scripts/traffic_model.py` follows `traffic.c`, `asm/traffic_run_vehicle.s` and
`car_wall_hit.c` in the game's whole numbers. What it showed:

- **It moves by the frame, not by the time.** A vehicle makes one metre a frame, half that from a
  point of type 45: at the usual 23 frames a game second that is 23 m/s, and less when the game
  slows down. The cars are moved by the time gone (`gFrameRate`).
- **It never speeds up.** The speed is set back to 5 at the start of each frame, so the step to 6
  lasts one frame. The level's top speed, 120,000, is never reached.
- **The player's vehicles** are put on the path 64 m or more from it, ahead or behind by the way
  it faces, 3.2 m aside of their own way, one lane each way. A vehicle 290 m off is taken out.
- **The room is looked for at the wrong place.** The cars are compared with the place the entity
  had before, not with the new one. A new entity stands at 0, 0, and past 580 m the square of the
  distance goes over 31 bits and reads as near: on some tracks the first vehicle is so refused.
- **A shock along z is weaker.** `Car_PushBody` scales the car's speed by the frame's length along
  x, and puts the product for z in the height's place, where nothing reads it. At 23 frames a
  second a car that comes along z is taken to go 28 % slower, and a third at most. The eight
  shocks between an opponent and a vehicle in the first nine races come out within 0.5 m/s once this is
  kept, and those of the player's car to the last unit.
- **Thrown**, a vehicle slides, loses a 32nd of its speed a frame, and is taken out after some 33
  frames when it was not drawn the frame before, 130 when it was, or 101 m away.
- **What the camera shows decides it.** A vehicle is drawn when its sector is reached from the
  camera's through the open sides left in view, and when it is ahead, up to 125 m; off the screen
  to the left or right still counts. The camera (`camera_place_view.s`) is 4.3 m behind its car as
  seen from where it was: it makes up 210/256 of the gap a frame, so in a bend it looks elsewhere
  than the car. A model that looks along the car keeps or drops the wrong vehicles.
- **The level** changes only the number of vehicles at once (4, 6 or 8) and the wait at a point:
  80, 50 or 30 frames. The rules above hold for the three.
- **A shortcut** is taken when a number from 0 to 255 passes 255, 192 or 100, by the career's
  level: never, one time in four, three in five. The numbers are a table of 256 read in turn.

`traffic_model.py` keeps these rules in real units; `vehicle_model.py`, below the opponents, is the
one to the unit.

### The link session (multiplayer)

**The lobby** (C, `link_lobby.c`): opening it clears this console's
record, sets role 1 and the profile's name (from `gProfileName` (`0x03005530`)) in the
record's first eight bytes, and puts the cable in multiplayer mode. The
lobby's runner waits for an open session (or B, which leaves with sound
15 and a fade); leaving sends flag `0x80` until the link answers 0 and
clears the record's flags and role, to the main menu with music 7 or to
screen `0x26`. Small tests read the session's state (open, host, the
last exchange's answer) and count the players with a flag; the first
player's record carries in its byte `+0x03` the player count the host
announced.

**The record's three views** (`include/link.h`): the first twelve
bytes of a record hold the profile's name in the lobby, the race the
host chose in the menus, and each frame's input in a race.

- *The host's choice* (C, `link_play.c`): once A is pressed with a
  session open, the host sets role 1, `LINK_STARTED` and the player count
  (`+0x03`, three bits). Then every console writes role 1, `LINK_READY` and
  its car (`+0x01`, five bits, from `gLinkCarChoice` (`0x03005944`)); the host adds the
  track (`+0x00`, six bits: its mode's menu entry in the track lists at
  `sTrackMenus` (`0x0877C4EC`) plus the direction bit), the mode (`+0x02`, high four
  bits), the traffic and the laps (`+0x03`, two and three bits).
- *Each frame* (C, `link_play.c`): the buttons held at `+0x00`; while no
  flag is set, the car's sector (`+0x02`, fifteen bits above a parity
  bit), its heading without the low eight bits (`+0x08`), and one of two
  coordinates at `+0x04`, the car's `+0x14` on odd frames and its
  `+0x0C` on even ones: each console sends half its position each frame.
  Nothing reads the sector, the heading or the coordinate back: `LinkRace_CopyInputs` takes the other console's
  buttons alone, and no other code reads a player's record as a race frame.
- *Leaving a race* (C, `link_play.c`): two identical functions go back to
  the front end, on its main menu or on screen `0x26`, and send flag
  `0x80` until the link answers 0. The host's own exchange runs until a
  player sends `0x80` or the link fails; its loop tests the address of
  `Link_IsAnyPlayerPausing` instead of calling it, so that test never ends it.

**A link race's start** (C, `main_loop.c`): `Link_WaitForAllPlayers` clears this
console's record, gives it role 2 and runs the exchange until every player's has it.
Each frame afterwards one exchange runs (`LinkRace_ExchangeOnce`).

**A result the consoles never share** (C, `link_play.c`): `LinkRace_ShareResults` would send
this console's race time and best lap (role 3, from `gRaceResults`), wait for every
player's and copy them back, so that each car's times came from its own player's
console. Nothing calls it: each console shows the times it counted itself.

**The flags** (`include/link.h`), fourteen bits of the record's last halfword:

| Flag | Name | Set | Read |
|---|---|---|---|
| `0x02` | `LINK_READY` | a car chosen (`LinkRace_ShareSettings`); withdrawn by B at the players ready | the lobby starts the race once every player has it |
| `0x08` | `LINK_QUITTING` | QUIT in the pause | the other console leaves for the main menu |
| `0x10` | `LINK_PAUSING` | START in a race; withdrawn by CONTINUE | both pause; the first player with it has the menu |
| `0x20` | `LINK_RACE_OVER` | the race over here, once the fade ends; `LINK_LEAVING` is written over it before the next exchange, so it is never sent | `Link_IsAnyRaceOver`, each race frame: always no |
| `0x40` | `LINK_STARTED` | A pressed by the host at MULTIPLAYER; until it is ready | the guest takes the player count and goes on |
| `0x80` | `LINK_LEAVING` | the session being closed | every exchange answers 0; the library stops ten records later |
| `0x01`, `0x04`, `0x100` | `LINK_UNUSED_` | never | by three tests nothing calls |
| `0x200` to `0x2000` | none | never | never |

`LINK_RACE_OVER` is set by `Race_RunFrame`, whose answer makes `main_loop.c` call `Lobby_LeaveSession` at once: the
other console does not end its race by it.

Whether a flag is ever set is read in the cartridge: every address that points at this console's record is in the
routines of `link_lobby.c`, `link_play.c` and `link_session.c`, which write no other flag. No `bl`, ARM branch or
pointer of the cartridge leads to the three tests. What they were for is among [what the cartridge cannot
tell](../STATUS.md#open-questions).

Played (`probe_link_pages.py`'s `flags`, the records read at every video frame): lobby, ready withdrawn, pause from
each side, QUIT, and a race to its line. The five flags sent all passed, with the roles 1 and 2, and the other console
had each in its copy; no other flag, not `LINK_RACE_OVER` either, and no role 3.

**The link, played by two consoles.** `scripts/link_mgba.ps1` opens two linked windows of one mGBA;
`scripts/link_frames.lua`, loaded in each, writes the frames Python asks for (`scripts/link_consoles.py`);
`scripts/probe_link_pages.py` holds the buttons of both and compares what they draw with
`scripts/menu_page_model.py`. What the play shows:

- **Who does what.** Both open MULTIPLAYER: 2 PLAYERS READY on both, ACCEPT on the host alone. The host then chooses
  the type (CIRCUIT or DRAG, nothing else), the track (a closed one answers TRACK IS LOCKED), the direction and the
  laps, then a car of the link's list; the guest goes straight to that list. Each lands on the players ready
  (`MultiplayerScreen_Draw`): a row a player, the name and READY, empty until that player's ready flag. B there
  withdraws the flag and goes back to the cars. The race starts once all are ready.
- **The race is simulated twice, in step.** Each console moves both cars itself from the buttons of both, with the
  frame's length fixed (`gFrameRate` = 15) where a race alone measures it. Compared frame by frame of `gFramePhase`,
  the place and heading of both cars were the same on both consoles.
- **The pause** (START) stops both: the console that asked shows CONTINUE, QUIT and OPTIONS, OPTIONS grey; the other
  shows PAUSED alone. Either can pause; CONTINUE resumes both. QUIT, asked on either, takes both to the main menu.
- **The end.** The first car over the line ends the race on both consoles, each by itself: both run both cars, and
  `RacingCar_RunByState` (`car_transform.c`) sets `gExitCode` to 1 as soon as one of them has finished. From the
  moment `gExitCode` is set the two no longer agree, which no longer matters (9 frames of the drag below are not
  compared for this). `Link_SendRaceOver`, called once the fade is over, reaches nobody. In `main_loop.c` the ending
  car (`gEndingCar`) is the one with no lap left and the smallest result, `linkResults` is set and
  `Lobby_LeaveSession` closes the session; unless the race was left (QUIT) or the car disqualified, the next state is
  the results' (6). Between the race's last frame and the results' first the picture stood still for 32 to 98 video
  frames.
- **The results.** Both consoles show EVENT RESULTS (but for [an engine blown](#a-linked-race-against-the-models)): the
  summary alone, never the finish table, which
  `Results_DrawSummary` skips when `linkResults` is set. The winner reads POSITION 1, its time and YOU HAVE WON; the
  other POSITION and TIME N/A and YOU LOST. A drag shows no fastest lap. `Results_TurnPage` puts the cursor on LEAVE
  at once, so A goes straight back to the main menu. `gRaceMode` keeps the plain mode (a drag is 2), not the link
  modes 8 to 11. `scripts/results_page_model.py` draws this page (`linked_page`).
- **Driving a linked drag.** The car accelerates by itself (`sBitTests`, row 3: test 0); R taps change gear up.
  A alone does not move it, and buttons held from the countdown do nothing.

| Compared on mGBA, two linked windows | Pages, every byte | Apart |
|---|---|---|
| The main menu | 174 | 0 |
| MULTIPLAYER | 157 | 0 |
| The race type | 90 | 0 |
| The track choice, its map | 48 | 0 |
| The race's settings | 78 | 0 |
| The players ready | 107 | 0 |
| The pause, on the console that asked | 105 | 0 |
| The pause, on the other | 106 | 0 |
| All | 865 | 0 |

The race: 429 frames, both cars, 398 places taken, none apart; 4 of the 858 car readings
were taken before one console had moved the car and equal its place of the frame before (`read_early`). The link's
list of cars is tested less: on 405 pages, drawing its texts again (`scripts/garage_text_model.py`) changes nothing.
One page was exact on the other of the two pages, a state having opened in the frame; 1 frame in which
the garage hands over to the players ready is not compared, nor are fades and frames that go by between two taps.

**A drag driven to its line.** 737 frames, both cars, 717 places taken, none apart, 2 car readings taken before one
console had moved the car (`read_early`). In an earlier drive (1,182 frames, none apart) the cars hardly moved: 24 and
12 places. The results, compared by `probe_link_pages.py` on both consoles: 326 pages in English, French and Italian,
2 apart, the results' first frame in French and in Italian, read while the game was drawing it (the shown page held
the background picture alone; the texts came later in the frame). A results frame lasts 2 to 3 video frames: the race
is read with `late2`, the results with `late0` (the script's words). On an emulator; no physical console.

**A circuit driven to its line.** FREEWAY, one lap, forward, twice: once the host's car first, once the guest's. Both
cars are steered by `simulate_race.pilot`, the simple pilot of the race model, from each console's own memory (the
word `PILOT` of `probe_link_pages.py`). 2,294 frames compared (1,146 and 1,148), none apart. The race ends on both
consoles as soon as the first car is over the line, wherever the other is: it was some 280 metres short in the first
race. The results: 240 pages, none apart; here the summary has the line of the fastest lap, which a drag has not.

**The time limit.** A linked race has the ten minutes of any race with a clock (`hud_items.c`): on City Hall, two cars
that did not finish were disqualified on both consoles (`gRacePhase` 10) at 36,001 and 36,005 race frames, and both
went back to the main menu without results, as `main_loop.c` has it for a race left or disqualified. 3,028 frames of
that race compared, none apart. The clock is each console's own, and the drawer of the display is what looks at it: a
player who has switched the race display off (SETTINGS) is never disqualified (the
[augmented build](NFSU2_AUGMENTED_BUILD.md#the-slips-put-right) puts that right). With the clocks moved on and
one display off (`probe_link_race.py --clock --hidden`), the console with the display left at ten minutes, and the
other went to its main menu because the session had closed; when a car crossed the line within the seconds that a
disqualified race still runs, the other console showed its results. The cars had not cleared City Hall's ramp, a jump
that needs some 38 m/s.

**City Hall over the link.** One lap, forward, twice, each console given a start of sixty frames once: both cars jump,
the winner over both gaps, in some 1,200 race frames. 795 frames read on both consoles (386 and 409), none apart; one
of them, read before one console had moved its cars, has them a frame's way behind there and the same at the next
(`rejoined`, 2 car readings). 240 results pages, none apart. The buttons a script holds steer a console's car from the
third frame after the frame read (240 readings of 240, `lastButtons` against the buttons sent), and a reading takes
two or three frames. So `PILOT` runs the car's own model four frames on, with the buttons already sent, and chooses
for the car it finds there.

**Three laps over the link.** NUM LAPS set to 3 by the host: City Hall won by the host, FREEWAY by the guest. 2,648
frames read on both consoles (1,451 and 1,197): each car's position, heading, rank, laps left and stage of the lap,
none apart; 7 car readings differ once, taken within the frame's work, and agree at the next frame both have
(`rejoined`). 240 results pages, none apart. The race ends as in one lap, at the first car's last crossing; the other
had a lap left to finish both times.

**Each console keeps its own time.** `gRaceFrames` is advanced by the console's own screen interrupt (`frame_tick.c`),
and `car_checkpoint.c` writes it at each crossing; nothing of it is sent. On City Hall the five crossings had the same
race frame on both consoles. On FREEWAY three of five did, and the winner's first and last were a frame apart: 4,162
and 11,958 on the host, 4,161 and 11,957 on the guest. The winner's best lap was then 3,895 frames on one and 3,896 on
the other. No player sees it: the winner alone reads times, its own console's; the other reads N/A.

#### A linked race against the models

`scripts/probe_link_race.py` plays a linked race on two mGBA cores in one program (`scripts/linked_cores.py`) and reads
both after every video frame. What each console shows and plays is compared with the models of a race alone, and the two
consoles' cars with each other, byte for byte. The cores have no serial port: the game's two calls to its link library
(`Link_ConnectRound`, `Link_SendRecord`) are answered by the program, with the library's rules; the library itself was
seen at work on the emulated cable, above.

| City Hall, one lap, to the first car over the line | Host | Guest | Apart |
|---|---|---|---|
| The race display's items, frames | 1,102 | 1,102 | 0 |
| The message slots, frames | 1,102 | 1,102 | 0 |
| The camera, frames | 1,103 | 1,103 | 0 |
| The two cars as laid out for the drawing | 2,208 | 2,208 | 0 |
| Both cars moved by the player's routine from the buttons, frames | 1,080 | 1,080 | 0 |
| The four sound channels, after each video frame | 5,026 | 5,030 | 0 |
| The PLAYER STATS and their four sums, frames | 1,072 | 1,072 | 0 |

No message runs in that race. They do, and are the model's, in a drag driven to its line (777 screens a console, the
hot engine's message among them), and in a circuit where the host drives the wrong way, over 419 frames: its message
shows on the host alone. The smoke, the lamps, the flames and the shadows were not compared.

**The two consoles** are compared as each hands the same record over: its frame is then worked out and the next not
begun. Each car's entity and state are the same on both, byte for byte, in the 1,096 frames of that race and the 770 of
the first drag, but for what the drawing leaves in the car, the lap times (each its own clock), the scale of the
opponents' driving, which no linked car reads, and in a drag the engine's heat.

**Four laps**, the most that NUM LAPS gives: 4,212 frames, no car apart. With the first car the race ends for both.

**The four drag roads** (batch 709; the first alone had been tried): 770, 684, 869 and 778 frames, no car apart and
every row of the table without a difference. The other three jump, and showed three things that the comparison had
wrong, not the game:

- `Car_SteerToLane` steers nothing while `gFramesInAir` is not 0, and that count is shared: the second car finds it as
  the first has just left it. So a car whose wheels hold may lose a frame of steering because the other is in the air.
- A contact ends no linked drag, so no crash message starts.
- The camera's shake is one random draw, and the smoke of both cars draws after it. A piece refused because the 32 spare
  entities are taken draws nothing; two cars that burn rubber come to that.

Ten landings in those three drags, all of them silent.

**One count of the jumps for two cars.** `gFramesInAir` was made for the player's car alone. Over the link both cars go
through the player's routine (`Car_RunPhysics`), and the car on the ground sets the count back to 0 each frame. So a
landing is silent, and its BEST JUMP not kept, unless the other car was in the air too, and then two are counted a
frame. On City Hall each car jumps three times; two landings made no sound on the host, one on the guest.
`race_sound_model.LinkedFollower` has the shared count, and its channels are the game's.

**One set of statistics for two cars.** Neither `PlayerCar_Drive`, `Nitrous_Burn` nor `Car_RunPhysics` asks whose car it
drives, and over the link they drive both. So on each console FASTEST SPEED, RUBBER BURNT, NITROUS USED and BEST JUMP
take the other player's car in as well; the distance alone is left out of a linked race. Both consoles end with the
same four numbers (`compare_stats`, 1,018 frames more with both players burning nitrous).

**The engine's heat is each console's own.** Over the link the cars move by a fixed step (`gFrameRate` = 15), but
`Car_HeatEngine` divides by `gFrameStep`, the length that the console measures with its timer 3, stopped while the
records are exchanged. Two consoles do not draw equally fast, so they do not give a car the same heat: 389,226 on one and
416,664 on the other at one frame of a drag, 7 % apart. Worked out with the step of each console, every heat of both
cars on the four roads is the game's (`compare_heats`, 6,018 a console). Below the limit nothing comes of it but the bar and the
warning. Above it the drag ends on the console that counts first:

- The engine blows on one console 12 to 40 race frames before the other, or on one alone if the driver changes gear in
  between.
- The console whose race fails first shows its results and closes the session. The other finds the session closed and
  goes to its main menu, without results. Seen both ways: the engine blown on both, and on one while the other's race
  was still running.
- The results name the right loser: the player whose engine blew reads N/A and YOU LOST, the other POSITION 1 and YOU
  HAVE WON. The winner's TIME is not this race's: a race that failed gathers no results, so `gResultsCopy` still holds
  those of the last race that finished, or 00:00 if there was none since the console was switched on. In a second drag
  the winner read 58.55 seconds, their time in the first.
- When both engines blow, `gEndingCar` keeps the last one that the console saw.

The amounts are the emulator's: over the four roads a frame lasts 985 to 1,111 ticks on average, by console, 1,060 in
all. The wait between a failure and its exit goes by the same step, so even two engines blown on one frame leave the
consoles some frames apart at the exit; four were enough for one to lose its results. The
[augmented build](NFSU2_AUGMENTED_BUILD.md#the-slips-put-right) gives both consoles one step for the two, and each car
its own jumps and statistics. That the two consoles measure apart is the cartridge's: timer 3 is stopped before the
exchange and started after it, so the wait for the other is not in it, and what is left is each console's own drawing.

**The rest of `gFrameStep`** does not move a car: the pieces of smoke, the signs that turn, the traffic, which a linked
race has not, and the wait between a race's failure and its exit.

**With SURVIVAL and STREET PROPS** (the augmented image, one lap): both consoles with the two switches on, then the host
alone facing the cartridge. No prop, nothing thrown, the health whole, every row of the table above without a
difference, and no car apart in 1,096 frames ([augmented build](NFSU2_AUGMENTED_BUILD.md)). Four laps with both switched
on: 4,196 frames, no car apart.

#### The link lost

**The link lost.** One console switched off and on (`R1` or `R2` in the script, mGBA's reset) while the other plays;
in one race the second window was closed instead, with the same screen on the first.

- **How it is found out.** `Link_ExchangeRecords` waits for the other's record inside the frame. Its timer allows 60
  video frames; then `Link_CheckTimeout` notes the error and `Link_ClearError`, which clears the whole library's
  state, makes the exchange answer -1. The game does nothing meanwhile: in a race the picture stood still for 61 video
  frames, and the error screen was up 82 video frames after the last frame played; from the pause, 62 and 83.
- **Where it leads.** To screen 38 (`LinkError_Run`), whichever console is left, from every step tried: the race type,
  the track choice, the list of cars, the players ready, the race, the pause on either side, and the QUIT question
  open. There are three ways out, one a caller: `Lobby_Exit` in the menus and the message boxes, `LinkRace_Leave` in
  the garage, `LinkRace_LeaveAgain` in the race and its pause. The context's `linkFailed` keeps -1.
- **The screen** (`LinkError_Draw`): MULTIPLAYER, the advice to check the cable and the batteries, centred, cut in
  rows of 28 letters at most (`Text_DrawLegalLine`: three rows in English, four in German), and CONTINUE. B does
  nothing; A goes to the main menu. The advice is written on both pages (`Text_DrawLine`), the title and the hint on
  one.
- **Before the host presses A** nothing is lost: the first screen looks for players each frame (`Link_ConnectRound`),
  so the console left goes back to CONNECTING.... and WAITING FOR PLAYERS.
- **A player who leaves is no error.** B in the list of cars sends `LINK_LEAVING` first; the exchange then answers 0
  and the other console goes to its main menu without a word.

| Compared on mGBA: 9 losses, the four languages | Pages, every byte | Apart |
|---|---|---|
| The link lost | 507 | 1 |
| All the screens crossed | 4274 | 1 |

The page apart is the error screen's first, in German: neither of the two pages, read as the frame ended, is the
model's (the shown one has the advice without the title or the hint). The same moment, in German too, came out
exact in two other runs. Perhaps read while the next frame was drawing; not explained.

The game's multiplayer runs over the link cable (`serial` layer, `Serial_OpenMulti` puts `SIOCNT` in multiplayer
mode). The layer is built without optimisation (`-O0`) and writes its status through sixteen-bit bit fields
(`link_serial.c`: the state cleared with `CpuSet`, the port back to general use, a session opened, an error noted once
the timer at `+0x14` runs out). Its connection step (`Link_ConnectRound`) sends this console's record with a kind of 2
and a tag of 25, waits for the serial interrupt (bit 7 of `0x03007FF8`), counts the players answering with the same
tag (`Link_CountPlayers` of the answer mask), and keeps a session after more than 30 steady frames, the console with
id 0 becoming the host. The rest of the layer is `link_exchange.c`, its memory in `include/link_serial.h`. Each frame
the game hands a record to `Link_SendRecord`, which numbers it, keeps the last three sent and runs one exchange
(`Link_ExchangeRecords`): wait for the serial interrupt, take the packets that came (`Link_TakePackets`), compare each
player's newest record number with this console's (`Link_GetPlayerStanding`), and send an idle frame or a record again
until every player holds them or 60 frames pass. A record travels in a 24-byte packet whose ten halfwords sum to -13;
the serial interrupt (`Serial_HandleInterrupt`) sends one halfword and stores the two received per transfer, and the
parent (id 0) starts each transfer from timer 2. A second handler (`Link_HandleTimerInterrupt`, installed by
`Link_HandOverTransfers`) starts a packet only once every player sends `0xFEFE` and pads with `0xABAB`. Only two
players' records exist (`gLinkPlayers`, `0x03006530`, 32 bytes): the status follows at once. This console's 16-byte
record is `gLinkSelf`, the players' records follow from `gLinkPlayers`, with the status and the player count in
`gLinkStatus`. The game's side of it is `link_session.c`: copying out the players in role 2, one exchange
(`LinkRace_ExchangeOnce`: 0 when a player leaves, 1 when the exchange went through, -1 when the link is lost), leaving
the session with a fade, setting and clearing this console's flags, the tests "does any player have this flag" and the
status's bit 0. The link's records carry the race mode's nibble that can give the high race modes (save spec §5al).

### Screens and pictures

Section 2, "A screen and its pictures", says how a screen is opened and drawn (`background.c`, `draw_pages.c`,
`picture_draw.c`, `engine_palette.c`). The OAM routines of the engine layer set a sprite's shape,
position, mode, mosaic, colours, tile and palette (`Oam_*`, the `engine_oam*.c` files). MOSAIC
itself would be set through a shadow of four four-bit fields at `gMosaicShadow` (`0x030066E8`)
(`include/mosaic.h`): `Layers_SetMosaicSize` for the backgrounds, `Oam_SetMosaicSize`
for the sprites, each copying the whole halfword to the register; nothing calls them.
Atlases are pasted and staged by `Atlas_*` (`engine_texels.c`; model spec §8dm).

### Rendering

Bitmap mode 4 on two pages, a world of sectors and portals, five texel
loops in IWRAM, entities and sprites: [overview section 3](NFSU2_OVERVIEW.md)
and the model spec. `Render_CallIwram` and `Render_CallBlitter` call the
IWRAM code from Thumb. The renderer is C compiled as ARM code by
`agbcc_arm` (`src/game/render_*.c`), eight of its routines kept in
assembly (`src/game/asm/render_*.s`).

### Sound

A module player with effects (arpeggio, vibrato, slides, portamento),
two mixers run from RAM, double-buffered DMA output
([audio spec](../specs/NFSU2_AUDIO.md)). `Music_Request` and
`Sound_PlayEvent` are the game's entry points; the race's start countdown (`Countdown_Run`) beeps through
`Sound_PlayEvent`.

**The game's side** (`sound_control.c`, `0x080FCD2C..0x080FD24C`):

- `Sound_RestartDriver` gives the driver's block back (`Memory_Free`), takes a
  new one of `0x26AC` bytes (`Memory_AllocateBlock`, into `gDriverBlock` (`0x0300605C`))
  and starts the driver as `Sound_Start` does.
- `Sound_PlayEvent(event, unused)` is the game's one way to make a sound
  (`Effects_Play` has no other caller). It refuses events outside 1 to 63 (answer `0x7F`),
  takes a gain from the effects setting `e` -- `2e` for event 5,
  `9 (e + e/4)` for events 20, 21, 27 and 28, `9e` otherwise -- remaps
  eight events (1-4, 16, 20, 21, 10 to 22-29) when the context's byte
  `+0x751` is set (the camera is under a roof), and calls `Effects_Play(id, 0, sEffectChannels[id],
  gain)`. The effects are heard in the menus, the mini-games and the races, when the
  setting is not 0 (audio spec, section 102).
- `Music_Request(module)` returns 0 when the module is playing.
  Otherwise, going to module 7 it mutes the driver and restarts it at
  21,024 Hz; leaving module 7 it mutes it and restarts it at 10,512 Hz.
  It then starts the module from `sMusicModules` -- module 9 uses module
  7's data -- and records the index in `gMusicPlaying`. Its answer is
  what `Player_Start` leaves (the source has no final `return`).
- `Sound_Start` fills `gSoundConfig` and calls the driver's initialiser
  `Driver_InitRate(config, 0, 4, 2)`: rate index 0 (10,512 Hz), four
  effect channels, direct sound mode 2. It then sets `[engine + 0x1BA8]`
  to 64 (`Sound_SetMasterGain`), the music volume to `min(8 * gMusicVolume, 63)`,
  the effects volume to `8 * gEffectsVolume`, calls `Music_SetLoop(1)`,
  marks no music playing and enables the master sound.
- `Sound_StartFast` does the same at rate index 4 (21,024 Hz) with a
  `0x6AC`-byte buffer; nothing calls it (audio spec section 42).
- `Music_RefreshVolume` sets the music volume to `min(9 * s, 63)`, the
  path the front end's fade uses (audio spec section 43);
  `Effects_RefreshVolume` sets `8 * e`.
- `Sound_Mute` mutes the three volumes, waits four frames and stops
  the sound DMA; `Sound_StopAll` silences the four effect channels and
  stops the music; `Music_Stop`, which stops the music, and `Sound_SilenceEffects`, which
  silences the channels, are called by nothing.
- `Sound_StopEffect` and `Sound_SetEffectRate` act on one effect id (1 to 63)
  through its channel in `sEffectChannels`: the first stops it, the
  second sets the rate it plays at, in 8 Hz, and the effects volume: the engine's goes
  from 3,200 to 8,800 Hz with its speed.
- Five empty functions sit between them.

**The driver's own code** (the `sound_*.c` files, `asm/mixer_mix_music.s` and `asm/effect_apply_row.s`; the engine
object, its two players and their channels in `include/sound_driver.h`):

- `Driver_ComputeStep` turns a pitch index (64ths of a semitone below
  7,680) into a rate: one octave of 768 rates at `sOctaveRates` (`0x08756EAC`), shifted
  by the octave. `Driver_RecomputeStep` adds a channel's slide and
  vibrato and divides by the mixing rate.
- `Driver_SetUpDma` feeds FIFO A (mode 1) or A and B (mode 2, the game's)
  by DMA from the mixing buffer, timer 0 reloaded from the rate's table.
  The two waits it calls read DISPCNT instead of VCOUNT, so they do not
  wait: a bug of the original.
- The engine has two players (`+0x5C`, `+0xBFC`); a module asked for
  (`Player_Start`, or the second player's request) is opened by the
  tick, which reserves its channels; the second player takes the first
  one's effect channels, and a flag gives them back.
- `Driver_Stop`, `Driver_EnableMaster`, the master gain and the two
  volumes, the rate request and `Driver_HandOverFrame` (the frame's
  buffer to both DMAs) are small setters; `Driver_PlayTestTone` is a
  440 Hz tone nothing enables.
- The frame (`sound_tick.c`): `Driver_Tick` applies the rate, opens
  modules, clears the next half and mixes the music into it;
  `Driver_FlipBuffers` mixes the effects and swaps the halves. The
  initialiser `Driver_InitRate` clears the engine object, sizes the
  buffers from the rate, reads the instruments (256 records, then their
  samples) and the effects' directory, sets up a bump allocator in the
  work buffer, unpacks the mixer's ARM code into it and starts the DMA.
- A module (magic `GBAMOD30`) gets its music channels first, at most
  twelve, and the effects take the rest up to a cap of four. The second
  player's module starts only on a row that is a multiple of four.
- A row (`sound_row.c`): each music channel's three run-length streams
  give a six-byte cell (note, instrument, volume, effect, value), applied
  by `Effect_ApplyRow`; at the pattern's end the order list advances, and
  at its end the music loops or stops.
- Effects (`sound_play.c`): `Effects_Play` starts an effect from its
  directory record on an effect channel; an echo with two delay lines
  (704 and 940 samples) can be mixed over each half (`sound_effects.c`),
  but this game never sets its level. The effect channels are mixed
  into each half after the music's, their gain scaled for the call by
  the effects volume and the master gain (`sound_mix_effects.c`).

### Memory and runtime

`Memory_Allocate`, `Memory_AllocateBlock` and `Memory_Copy` are the engine's (`engine_memory.c`);
`memset`, `memcpy` and `strcpy` are newlib's, the division routines and the
`_call_via_rN` thunks libgcc's. Calls through a pointer go
through `_call_via_rN` (`Pages_FillGrey` calls the fill routine at
`gIwramFill` (`0x030066FC`) so).

### What writing beside the game taught

What the [augmented build](NFSU2_AUGMENTED_BUILD.md) had to know, read in the sources or seen on mGBA.

- **Opponents take the other ways round by the last career race's level.** `Car_FollowPath` asks
  `Career_GetCircuitLevel`, which reads `gCareerMode`, in every race: never at LEVEL 1, one fork in four at LEVEL 2,
  three in five at LEVEL 3. A custom race after switching on has none. The same event gave its three opponents 0, 0
  and 0 other ways, then 3, 4 and 3 with a LEVEL 3 left in memory.
- **Cars that have finished are ranked by where they stop,** not by their time (`Race_KeepCarPlace`): one that rolls
  further can pass one that arrived before it.
- **The place is wrong near some forks** for two or three seconds: the distance along the path jumps ahead (Airport,
  lines 20 to 22).
- **The traffic that the player brings starts from the path's first point,** wherever the car is: the player's own
  `point` and `step` stay 0 all race.
- **A race opens in the phase `RACE_HELD`,** and its count-down runs in it. `RACE_COUNTDOWN` comes only from
  `Race_RestartPhase`.
- **A time trial's limit is worked out by the display,** never put in `gTimeLimit`, which only drifts use; with the
  display off, neither ends: the career's first time trial, its clock moved on, is won in 8:47 for a limit of 5:00
  and pays (`probe_augmented_clock.py --finish`). The others are ended at ten minutes, by the display too. The
  [augmented build](NFSU2_AUGMENTED_BUILD.md#the-slips-put-right) gives the limits back.
- **A drift's points are banked after video frames** (`gRaceFrames`), not race frames: a slower race banks them a race
  frame sooner.
- **`gDriveScale` and `gForcedPartLevel` act on the opponents only.** An opponent's place on the line is read again
  from the track's list, by its number (`Car_SetUpEntity`).
- **The driver's own echo would repeat the music and click:** it runs before the effects are mixed, and its second
  place in the line of 940 samples starts again every 704. The mixer has no limit: a sum too loud wraps round. A race
  mixes at 10,512 Hz, the menus and the results at 21,024.
- **Path under a roof,** in metres: Main Street's drag 1,398, Old City 1,231, Fairground 533, Archway reversed 528,
  City Hall 504, Airport 342, City's Edge 337, Freeway 275, Docks' drift 76, Docks and Freeway's drag none.
- **A race's path** has 39 points at most, a sector 16 corners.
- **A race ended early gives a time to the cars that are still running,** when it is left and not before: a result
  written during the race is written over.
- **The results page saves the career** after every race, the underground mode's too, with the points and records of
  the moment.
- **The underground mode draws a way and a traffic for each night and never uses them** (`Event_SetUpRace`); its races
  take what the last race left. It is one of the mode's own faults; the others are in the augmented build's page.
- **The save's library asks a 4 Kbit chip with 6 address bits and a 64 Kbit one with 14** (`Eeprom_Configure`). The
  game asks for the first only; the second's description is in the cartridge, never chosen.

### Code that never runs

`scripts/unused_code.py` walks from the header, the tables of routines and every address held in the data through each
use: 536 of the 1,520 functions are never reached, 46,758 of their 308,020 bytes (15.2 %). 36 of them do
have a caller, itself never reached. 19 more are separate copies of code the compiler wrote inside its callers.

| Never reached | Functions | Bytes |
|---|---|---|
| the libraries': the compiler's, the engine, its renderer, the sound driver, the cable | 232 | 26,226 |
| the game's | 209 | 20,132 |
| empty routines and constant answers (`…_Unused…`) | 95 | 400 |

What the game's hold, beside older versions of routines it does use:

- **Objects thrown at the player.** `Thrower_Run` is the frame of an entity that, now and then, throws an object
  (`ThrownObject_Throw`) at the world's first entity, the player's car alone. It is in no table of types. The object's
  own frame (`ThrownObject_Run`, type 51) is in one, but only `ThrownObject_Spawn` makes that type.
- **Health.** An object that hits, or a partner entity pushed, notes damage (`Entity_NoteDamage`);
  `Entity_TakeDamage`, which would count it into `health` and end the race below 0, is never called.
- **The rain** (`rain.c`), light or heavy, with its drops' memory still reserved at each start.
- **An outline of the track.** `Map_DrawNode` draws a sector's walls as lines round a point, and its children's, on
  the scene's page.
- **Everything opened at once.** `UnlockAll_Run`: the parts, the cars, the mini-games, the events, the flags.
- **A car's grade**, 0 to 3, from its packages and its parts (`Career_GradeCar`; its 4 wants ten full slots and only
  nine are counted); **the odds of a rival's challenge** (`Rivals_SetChallengeOdds`: always one in three otherwise);
  **bits recorded** one at a time and read back (`RecordedBits_Write`, `RecordedBits_Read`): what they were to record
  is not known.
- **Results shared over the link** (`LinkRace_ShareResults`).
- **Cars as turned boxes.** `Car_TouchesEntity`, `Car_CollideEntities` and the engine's `Box_HitsBox`,
  `Box_HitsSegment` and `Circle_HitsBox`.
- **A fixed time**, 0:20.84, put on the race display (`Hud_SetFixedTime`).

In the libraries, two facts about the whole game:

- **It computes nothing in floating point.** `Quad_GetNormal` (`track_ground.c`), a slope's normal in doubles, is the
  only function that names a double; nothing calls it. The compiler's 39 floating-point routines (5,932 bytes) are
  never reached.
- **It plays one music at a time, without echo.** The driver's requests for a second player
  (`Player2_RequestModule`) and its echo's set-up and level (`Echo_SetUp`, `Echo_SetLevel`) are never called.

The scan's limits: a routine of a table counts as reached even when its case never comes, and so does one whose
address a data word happens to equal. So the figures are lower bounds. An address worked out while running would be
missed, but the sources, which give the cartridge's bytes, name none. Why these were left is not in the cartridge.

### Contents never asked for

What each would take to be switched on, and the second image where it rains, are in
[the augmented build](NFSU2_AUGMENTED_BUILD.md).

`scripts/unused_content.py` goes on from the functions that can run to what they name, through the macros and the
tables.

**Screens and states nothing opens.** Their routines stand in a table, so the scan above counts them as reached. 111
functions run only behind them.

| Never opened | Why |
|---|---|
| the makers' event editor (`EventEditor_Run`, eighteen fields) | its row of the main menu, TUNING MENU, waits for `moreRows`, always FALSE in `MainMenu_Run` |
| the underground mode (`STATE_DIALOGS_OPEN`, `STATE_DIALOGS`, `STATE_UNDERGROUND_TITLE`) | only its own races and dialogs come back to it |
| the license to change, and the age (`EditLicense_Run`, `AgeScreen_Run`) | nothing sets `SCREEN_EDIT_LICENSE`, which alone opens `SCREEN_AGE` |
| a choice after an event: restart, the next event, quit (`ChallengeChoice_Run`) | `SCREEN_AFTER_EVENT` is asked for as a race starts, and replaced at each way out of it |
| the credits from the pause (`CreditsMenu_Run`) | the pause's options stop at LANGUAGE, the row before; the main menu's CREDITS opens `STATE_CREDITS`, other code |
| `STATE_EMPTY`, `STATE_NAME_ENTRY` | only the underground mode sets them; the name entry met is `SCREEN_NAME_ENTRY` |
| `STATE_UNUSED_5`, `SCREEN_RACE_PAUSE` | nothing sets them |

`SCREEN_CAR_MENU` is not set either, but the garage calls its routine directly.

**Texts.** Of the 861, 671 are named by code that can run, 20 by such code in a case that never comes, 39 only behind
those screens, and 131 by nothing that can run. The last ones keep the trace of: the weather (`TEXT_WEATHER_SUNNY`,
`_RAIN`, `_SWOW`), a choice of song (`TEXT_JUKEBOX`, `TEXT_RANDOM`, `TEXT_SONG1` to `7`) and a sound test
(`TEXT_SFX_TEST`), a difficulty, a handicap and the opponents' skill, a view that turns round the car
(`TEXT_ORBITCAR`), an engine timing, three performance kits, three window tints, and several saved games to load and
delete. The cases that never come: `TEXT_TUNINGMENU`, `TEXT_HOMETOWN`, and the parts past the highest level the garage
gives, `TEXT_UGRIMS19` and `20`, `TEXT_UGVINYLS43` to `55`, `TEXT_UGROOF_SCOOP7` to `9` (`sGarageFieldMaxLevels`).
Eighteen names of opponents' cars (`TEXT_AICARNAME1` to `20`, less `8` and `9`) are asked for but never drawn: the
linked garage measures them to place its arrows. A text of the first group may still never be shown: only the cases
listed in the script (`UNMET`) are known. Texts whose number is worked out are listed there as well (`FAMILIES`). Ten
walks of the menus (1,869 pages, `scripts/probe_menu_pages.py`) drew 98 texts, all of the first group.

**The song.** The save still holds the choice (`0x150`, `raceMusic`): 0 draws one of seven, n asks for the n-th.
Nothing in the menus writes it. Written in a save, it works: `scripts/probe_race_song.py`, eight races on mGBA, one a
value, each of the seven songs heard when asked for.

**Sounds.** Of the bank's 26 effects that hold a sound, four are never asked for: 9, 12, 21 and 28. 28 is what 21
becomes under a roof. 23 and 25 are what 2 and 4 become there, but only the mini-games ask for 2 and 4: they need a
race left under a roof, and were not heard. The count-down and a purchase ask for event 0, which `Sound_PlayEvent`
refuses: they are silent. The nine pieces of music are all used.

**Pictures and models.** 37 menu pictures are named by no code and were never seen (model spec, section 8el; four of
its 41 are the publisher's lines that `Logos_Run` draws in French, Italian and German), and nothing names race
pictures 2, 3, 4 and 115 (section 8ef). Eleven of the 78 models are named by no placement and no code read, and were
not drawn in EXP-0012 and EXP-0013 (sections 8cr, 8dc and 8dd): 28 (a large vehicle), 36 (an SUV), 37 to 39 (street
lamps), 40 (a telephone kiosk), 41 (a skip), 42 (a yellow works vehicle), 63 (a skyscraper), 66 (a fountain) and 76 (a
flat plate). Only a save edited by hand, with 21 or 24 as its spoiler, makes the garage ask for 63 or 66 (section
8dl).

## 6. How the code was compiled

The common options are **agbcc**'s with `-O2 -mthumb-interwork -fhex-asm -fprologue-bugfix`. The `game` layer, the
sound driver and the engine layer were compiled so. The other files have a row in `src/cflags.csv`, with the
evidence:

| Files | Options |
|---|---|
| `util.c`; `career_strings.c`, its copy | the common ones and `-finline-functions` (`-fno-builtin` too for the first) |
| the link's library (`link_serial.c`, `link_exchange.c`) | `-O0` after the common ones |
| the EEPROM's library (`eeprom.c`) | `-O1 -fno-prologue-bugfix` after the common ones |
| the renderer (`render_*.c`) and the sky's interrupt (`sky_interrupt.c`) | ARM code: `agbcc_arm -marm -O2 -fomit-frame-pointer`, and `-mthumb-interwork` for the renderer |
| the runtime, libgcc and newlib | `old_agbcc -O2`, no interwork, after `cpp -undef`, as agbcc's Makefiles build them (`-fno-builtin` too for newlib) |

What the original programmers wrote, as far as the cartridge's bytes show it
(each with its case in the agbcc card
and the [decompilation log](NFSU2_DECOMPILATION.md)):

- **inline functions** used freely: the same body is found written out
  in one place and inlined in another (`Profile_Reset`,
  `UnlockAll_Run`, `Body_UpdateVelocities`, `Results_DrawSprintPage`, the link tests);
- **macros or copied blocks** for families of near-identical handlers
  (the screen handlers of `race_phase.c`);
- **bit fields** for packed records, with mixed declared types
  (`struct ProfileHeader`), and unions over them (`struct LinkRecord`);
- **unused locals** left in functions (they reserve stack the cartridge
  shows);
- **small slips** kept by the compiler (`Event_GiveFlagRewards`);
- **`inline` functions defined early** and emitted at the end of their
  file as well as inlined (`Credits_GetLine`, `Text_Reverse`, the
  message box's four steps);
- **an `if` whose two arms are the same** (`Drift_BankPoints`): the
  cartridge keeps the load of the test's constant, 1500, which agbcc
  leaves when it merges the arms after register allocation;
- **the same steps written twice**, once on their own and once inside a
  caller, with small differences (`Sound_StartFast` and the copy in
  `Music_Request`);
- **a function that falls off its end** after an early `return 0`
  (`Music_Request`);
- **a switch's case grouped with its default** (`case 0: default:`, the
  credits' language switch), which leaves a "below" test in the code;
- **the short branch of an `if` written last**, which keeps a value in
  a register through the long branch (`Credits_Run`'s timer);
- **statements that do nothing**: the compiler removed three and left only their trace, so what they were is lost
  (`Cars_PushApart`, `Driver_StopDma`, `Driver_SetModeAPitch`).

## 7. The C sources

All the code is in 305 files. The table lists 285: `src/game/`, the toolchain's library (`src/libgcc/`, `src/libc/`),
the BIOS calls (`src/syscall/`) and the start-up code (`src/crt0.s`). The eighteen of `src/game/asm/`, the two of
`src/packed/` and the 63 files of tables (`src/data/`) have their own tables below. The code of each file is one
contiguous range of the image, and the table is sorted by subject, not by address; the [function
index](NFSU2_FUNCTION_INDEX.md) follows the addresses. The cut into files is a reading of subjects: where the authors'
own files began is not in the cartridge. The names and the comments are readings of the code too, unless they cite a
spec.

| File | Range | Bytes | Functions | Subject |
|---|---|---:|---:|---|
| `text_draw.c` | `0x0810793C..0x08107EB0` | 1,396 | 25 | a steering step, fourteen hidden callbacks, the text resolver and drawers |
| `hud_modes.c` | `0x08108D6C..0x08108FB8` | 588 | 10 | one-item switches, two race kinds' sets, the message picker |
| `link_play.c` | `0x08108FB8..0x08109508` | 1,360 | 8 | the host's choice, the race's settings, each frame's record, a race's start, the way out |
| `race_messages.c` | `0x081088A4..0x08108AEC` | 584 | 4 | the message slots: reset, each frame, stop, start |
| `hud_gauges.c` | `0x08108AEC..0x08108D6C` | 640 | 18 | gear, gauges, lap, units, message relays |
| `race_hud.c` | `0x08107EB0..0x08108300` | 1,104 | 5 | the race display's items by race mode |
| `hud_items.c` | `0x08108300..0x081088A4` | 1,444 | 7 | speed, place, score, timers, record, tachometer |
| `car_effects.c` | `0x08107074..0x08107298` | 548 | 8 | a car's state, neons, paint, a turned vector |
| `car_curves.c` | `0x08107298..0x08107480` | 488 | 5 | a turned vector, the car's curve, a ratio, the cars' places made distinct |
| `curve.c` | `0x08107480..0x081074EC` | 108 | 1 | a curve read by interpolation |
| `car_parts.c` | `0x081074EC..0x08107694` | 424 | 3 | a picture made of placements and a part choice pasted into the atlas, a car's state |
| `track_path.c` | `0x08107694..0x0810793C` | 680 | 7 | a car against the track's path, two nearest-value searches |
| `car_neons.c` | `0x08102E60..0x08102EC4` | 100 | 1 | the player's neons |
| `race_cars.c` | `0x08102EC4..0x0810310C` | 584 | 4 | the cars' steps and places, a turned picture, the opponents' marks, a plane's normal |
| `track_platforms.c` | `0x0810310C..0x0810355C` | 1,104 | 10 | sector floors, platforms, animated pictures |
| `track_tables.c` | `0x08100800..0x08100BDC` | 988 | 4 | the edges and floors counted, the edges' flags and floors' values copied, the world loaded and given back |
| `car_setup.c` | `0x0810355C..0x08103BFC` | 1,696 | 1 | `Car_SetUp`: a car's atlas decoded and dressed |
| `car_dress.c` | `0x08103EC4..0x081043A8` | 1,252 | 4 | the player's car dressed again, the rims drawn and set up, the whole staged anew |
| `gearbox.c` | `0x081043A8..0x081045D0` | 552 | 1 | a car's automatic gearbox |
| `ai_driver.c` | `0x081045D0..0x081047F4` | 548 | 1 | an opponent's drive force held back when the car followed or a car ahead stands near (`Opponent_CheckCarsAhead`) |
| `catch_up.c` | `0x081047F4..0x08104B80` | 908 | 2 | the opponents' catch-up, the drive force table |
| `ai_lanes.c` | `0x0810559C..0x08105770` | 468 | 1 | the lanes of the player's car in a drag, worked out once |
| `ai_steer.c` | `0x08105770..0x08105BAC` | 1,084 | 1 | the player's car steered between a drag race's lanes |
| `shift_hint.c` | `0x08105BAC..0x08105C68` | 188 | 1 | the gear change hint |
| `state_screens.c` | `0x080FECF8..0x080FEEB8` | 448 | 9 | states 0 and 5's routines |
| `entities.c` | `0x080FEEB8..0x080FF170` | 696 | 9 | the world's entities and sectors |
| `collisions.c` | `0x080FF170..0x080FF384` | 532 | 2 | the camera's move bounced off a wall, and the walls of its sector walked (`Sector_BounceOffWalls`) |
| `race_restart.c` | `0x080FF384..0x080FF56C` | 488 | 1 | the view set up again when a race's phase starts: on the car, or behind it from the racing line |
| `view_follow.c` | `0x080FF56C..0x080FF754` | 488 | 1 | the view set up on the entity followed: the heading towards the player's car, the camera on the entity, the window, the box's sector |
| `race_scene.c` | `0x08101B08..0x08101E24` | 796 | 17 | small steps of a race's set-up |
| `race_view.c` | `0x08101E24..0x08102138` | 788 | 5 | the sky band, the line interrupt, a car's place |
| `race_frame.c` | `0x08102138..0x08102700` | 1,480 | 1 | the race's frame: the entities, the view, the renderer, the cars' steps and places, the nitrous sound, the end and the wrong-way watch |
| `race_camera.c` | `0x08100440..0x081005A0` | 352 | 3 | the race camera behind the followed car, or fixed on an entity |
| `finish_line.c` | `0x081005A0..0x0810077C` | 476 | 1 | the finish line's place in the lap: its distance along the path, and the last path point not at the first one |
| `view_switch.c` | `0x081001D0..0x08100290` | 192 | 1 | the view switched between none and behind the car |
| `car_tint.c` | `0x08100290..0x08100414` | 388 | 1 | the car's window tint lit by its heading, into palette entries 0xC0 and 0xD0 |
| `view_routine.c` | `0x08100414..0x08100440` | 44 | 1 | the current view's routine run with the frame's three arguments |
| `race_screen.c` | `0x0810077C..0x08100800` | 132 | 1 | the race screen's palettes and drawing set-up |
| `race_open.c` | `0x08100BDC..0x08101B08` | 3,884 | 7 | a career race's, the garage's, a race's and a plain race's scene opened, the world closed |
| `car_repaint.c` | `0x08102700..0x08102A1C` | 796 | 2 | the player's car repainted: the garage preview's car, paint and tint, then the title script's (`Car_Redress`), by a palette fade |
| `scene_frame.c` | `0x08102A1C..0x08102CF8` | 732 | 2 | the garage's and the title's frames: palette fade, view, renderer, fills, window tint |
| `countdown.c` | `0x08102CF8..0x08102E60` | 360 | 2 | the race's start countdown: the digits 3, 2, 1, their beeps, the race phase 2 |
| `background.c` | `0x080FD24C..0x080FD5CC` | 896 | 4 | a screen opened on its background |
| `language.c` | `0x080FD5CC..0x080FDC60` | 1,684 | 1 | state 2's runner, the language choice |
| `logos.c` | `0x080FDC60..0x080FDF24` | 708 | 1 | state 0's runner, the logos |
| `state.c` | `0x080FDF24..0x080FE03C` | 280 | 7 | the state machine, state 2's opener |
| `draw_pages.c` | `0x080FE03C..0x080FE508` | 1,228 | 14 | rectangles and buffers onto the pages |
| `picture_draw.c` | `0x080FE508..0x080FECF8` | 2,032 | 16 | menu pictures drawn from the store |
| `scene_setup.c` | `0x080FBE74..0x080FC00C` | 408 | 1 | the game's defaults at start-up: scenes, volumes, race settings, records |
| `main_start.c` | `0x080FC00C..0x080FC2D8` | 716 | 1 | the game's start: the memory taken, the context and the display set up, the sprites cleared, the save read, the main loop run, the memory given back |
| `frame_tick.c` | `0x080FC2D8..0x080FC460` | 392 | 1 | the frame's interrupt routine: counters, the sound driver, the sky gradient, the reset keys |
| `mode_setup.c` | `0x080FC460..0x080FC568` | 264 | 1 | a race's opponents and laps set by its mode |
| `main_loop.c` | `0x080FC568..0x080FC950` | 1,000 | 1 | the main loop by phase: the front end's states, a race opened and ended, the next state chosen |
| `game_frame.c` | `0x080FC950..0x080FCB0C` | 444 | 1 | the game's frame: its steps, the lost link, Main_Loop, the fades and the shake |
| `system_setup.c` | `0x080FCB0C..0x080FCD2C` | 544 | 10 | sprites, palettes, pages, input, handlers, blocks |
| `sound_control.c` | `0x080FCD2C..0x080FD24C` | 1,312 | 19 | the game's side of the sound driver |
| `sound_step.c` | `0x08135C84..0x08135D28` | 164 | 2 | the driver: a pitch index to a rate, mode A's pitch index from a note |
| `sound_dma.c` | `0x08135D28..0x08135F60` | 568 | 5 | the driver: a channel's step, direct sound's DMA and timer set up and stopped |
| `sound_player.c` | `0x08135F60..0x08136090` | 304 | 4 | the driver: modules opened on the two players, effect channels carried over |
| `sound_output.c` | `0x08136090..0x08136234` | 420 | 8 | the driver: sound off and on, gains, volumes, rate request, the frame's buffer, the rate applied at the tick and the fade's climb |
| `sound_tone.c` | `0x08136234..0x0813629C` | 104 | 1 | the driver's 440 Hz test tone |
| `sound_tick.c` | `0x0813629C..0x08136C2C` | 2,448 | 26 | the driver's frame, heap, mixer install, module reservation, initialiser, module start and requests, and a music channel's cell decoded |
| `sound_row.c` | `0x08136C2C..0x08136D3C` | 272 | 2 | the driver: a module's row decoded and applied, the loop flag |
| `sound_effects.c` | `0x0813711C..0x08137260` | 324 | 3 | the driver's echo: two delay lines set up, its level, the echo mixed over a half (`Echo_Mix`) |
| `sound_mix_effects.c` | `0x08137260..0x081372F4` | 148 | 1 | the driver's effects mixer: the effect channels mixed into a half |
| `sound_play.c` | `0x081372F4..0x0813773C` | 1,096 | 7 | the driver's effect player: an effect started on a channel chosen by priority (nothing calls it) or on the one given, its gain and rate, silenced, tested; the volume slide |
| `sound_gain.c` | `0x0813773C..0x08137C8C` | 1,360 | 6 | the driver: the tone portamento (`Effect_TonePortamento`), the vibrato (`Effect_Vibrato`), the pitch slides down and up (`Effect_SlidePitchDown`, `Effect_SlidePitchUp`), a channel's gain restored, and the effects tick that runs them for each music channel and rebuilds its step (`Player_TickEffects`) |
| `sound_tempo.c` | `0x08137C8C..0x08137CE0` | 84 | 2 | the driver: the tempo read and set |
| `sound_tempo_loop.c` | `0x081381E8..0x08138220` | 56 | 1 | the driver: the row timing worked out from the tempo in an endless loop, called from nowhere |
| `sound_arm.s` | `0x08141320..0x08141584` | 612 | 9 | the driver's hand-written ARM behind Thumb veneers: the DMA restarts, a mixer's second build, the VCOUNT waits, a run filler (kept in assembly) |
| `engine_layers.c` | `0x081418DC..0x081419DC` | 256 | 2 | the engine: a background layer shown or hidden, an affine layer's matrix and offset |
| `engine_layer_setup.c` | `0x081419DC..0x08141E68` | 1,164 | 17 | the engine: layers' sizes, a background palette fade, a map filled or cleared, BGxCNT's fields, the backgrounds' mosaic |
| `engine_layer_maps.c` | `0x08141E68..0x081424E4` | 1,660 | 18 | the engine: scrolls, rotations, map entries found, copied and filled, a tile found, tiles copied (`Layer_CopyTiles`) |
| `engine_palette.c` | `0x081424E4..0x081429AC` | 1,224 | 15 | the engine: the background palette loaded, brightened, scaled, darkened, faded |
| `engine_fade.c` | `0x081429AC..0x08142A90` | 228 | 2 | the engine: a buffer of colours darkened, and one faded toward targets |
| `engine_calls.c` | `0x08142A90..0x08142D64` | 724 | 14 | the engine: its IWRAM code installed and called, the video mode, the keys |
| `engine_wide.c` | `0x08142D64..0x08143258` | 1,268 | 3 | the engine: an arctangent, a push between two bodies and the crossing of two segments, in 64 bits |
| `engine_box_segment.c` | `0x08143258..0x081435CC` | 884 | 1 | the engine: a segment along a heading against the edges of a turned box that face the motion; the cars' contacts call it |
| `engine_box_box.c` | `0x081435CC..0x08143828` | 604 | 1 | the engine: a box against a box, each edge of one turned box against each edge of the other; nothing calls it |
| `engine_circle_box.c` | `0x08143828..0x08143B18` | 752 | 1 | the engine: a circle against a turned box, the motion along the touched edge's normal taken off; nothing calls it |
| `engine_trig.c` | `0x08143B18..0x08143C24` | 268 | 3 | the engine: a sine and a cosine from the sine table, an arctangent |
| `engine_root.c` | `0x08143C24..0x08143C5C` | 56 | 1 | the engine: an integer square root |
| `engine_vector.c` | `0x08143C5C..0x08143E08` | 428 | 8 | the engine: a division through the table of reciprocals, another by the BIOS whose answer is lost, an absolute value, projection, cross and dot products |
| `engine_shortest_turn.c` | `0x08143E08..0x08143EB8` | 176 | 2 | the engine: the shortest turn between two angles, two scales |
| `engine_random.c` | `0x08143EB8..0x08143EFC` | 68 | 3 | the engine: the random generator |
| `engine_turn.c` | `0x08143EFC..0x0814402C` | 304 | 2 | the engine: a 2D vector turned by an angle, a 3D vector made unit length |
| `engine_segment.c` | `0x0814402C..0x08144348` | 796 | 6 | the engine: the nearest point of a line, a point in a box, a pull, a segment's normal, a distance, a reach test |
| `engine_facing.c` | `0x08144348..0x081443E8` | 160 | 2 | the engine: the negated dot product of two halfword vectors, where two lines meet (`Line_Intersect`) |
| `engine_matrix.c` | `0x081443E8..0x08144CC8` | 2,272 | 20 | the engine: 3 x 4 transforms built, multiplied and applied |
| `engine_memory.c` | `0x08144CC8..0x0814508C` | 964 | 17 | the engine: a block and a cleared block from the heap, the heap reset, copies, fills, the heap set up, searched, freed and measured |
| `engine_oam.c` | `0x0814508C..0x08145314` | 648 | 13 | the engine: the OAM shadow, shapes, affine index and mode, hiding, the sprites' layer, the sprites' mosaic |
| `engine_oam_words.c` | `0x08145314..0x081453D4` | 192 | 5 | the engine: an OAM entry's four halfwords, its position |
| `engine_oam_modes.c` | `0x081453D4..0x08145434` | 96 | 2 | the engine: a sprite's mode and mosaic |
| `engine_oam_attrs.c` | `0x08145434..0x081455F0` | 444 | 8 | the engine: a sprite's colour depth, shape, flips, tile, priority and palette |
| `engine_oam_matrix.c` | `0x081455F0..0x081456EC` | 252 | 4 | the engine: the 32 affine matrices |
| `engine_obj_palette.c` | `0x081456EC..0x08145C04` | 1,304 | 15 | the engine: the sprite palette loaded, brightened, scaled, darkened, faded |
| `engine_obj_tiles.c` | `0x08145C04..0x08145D24` | 288 | 5 | the engine: a sprite tile's address, tiles copied, tiles filled with one colour |
| `engine_obj_sprite_tiles.c` | `0x08145D24..0x08145DF4` | 208 | 2 | the engine: a sprite's tiles copied, filled with one colour by its depth |
| `engine_animator.c` | `0x08145DF4..0x0814625C` | 1,128 | 9 | the engine: the sprite animator's frame drawn, the animator stopped and started, a list of sprites |
| `engine_system.c` | `0x0814625C..0x081463C0` | 356 | 9 | the engine: the console started, callbacks, the sound interrupts, hooks |
| `engine_timer.c` | `0x081463C0..0x08146424` | 100 | 3 | the engine: a timer started, stopped and read |
| `engine_text.c` | `0x08146424..0x081468CC` | 1,192 | 3 | the engine: text drawn into an 8-bit page, placed, wrapped at spaces |
| `engine_text_vram.c` | `0x081468CC..0x08146CF4` | 1,064 | 3 | the engine: `Text_DrawGlyph`, `Text_Draw` and `Text_WrapIntoVram`, into VRAM |
| `engine_text_remap.c` | `0x08146CF4..0x08146FD0` | 732 | 2 | the engine: the same through a colour table |
| `engine_text_format.c` | `0x08146FD0..0x081470F4` | 292 | 3 | the engine: a race time as text, a string's length and width |
| `engine_text_calls.c` | `0x081470F4..0x08147320` | 556 | 5 | the engine: text drawers kept out of line, the wrapping drawers placed |
| `engine_text_numbers.c` | `0x08147320..0x0814752C` | 524 | 5 | the engine: a time as `MM:SS`, a number in decimal, strings appended and copied, the animated layers stepped (`Layers_Animate`) |
| `engine_lzss.c` | `0x0814752C..0x08147848` | 796 | 3 | the engine: an LZSS stream decoded to bytes (`Asset_Decode`) and to VRAM a halfword at a time (`Asset_DecodeToVram`), 5-bit texels unpacked to one byte each (`Texels_Unpack5`) |
| `engine_asset_draw.c` | `0x08147848..0x08147DD0` | 1,416 | 6 | the engine: an asset's picture unpacked, drawn and pasted into a page; a run-length stream unpacked |
| `engine_texels.c` | `0x08147DD0..0x08147EB0` | 224 | 6 | the engine: texels unpacked, offset, staged and put on their ramps |
| `engine_tiles4.c` | `0x08147EB0..0x08147FE8` | 312 | 2 | the engine: an 8-bit picture converted to 4-bit tiles, a hook |
| `engine_blit_quads.c` | `0x081482F0..0x08148700` | 1,040 | 2 | the engine: a picture stretched over a four-sided shape of a halfword page, by column pairs and by rows |
| `engine_line.c` | `0x08148884..0x08148B24` | 672 | 2 | the engine: a line of one colour clipped to a rectangle and drawn Bresenham's way, a rectangle of bytes filled |
| `engine_reciprocal.c` | `0x08148B24..0x08148B38` | 20 | 1 | the engine: a product by a reciprocal |
| `engine_picture.c` | `0x08148B38..0x08148D74` | 572 | 3 | the engine: a picture of bytes copied into VRAM by halfwords, drawn with a transparent texel, and drawn at a place clipped to a rectangle |
| `engine_rect.c` | `0x08148D74..0x08148F74` | 512 | 6 | the engine: words and rectangles copied, a fill, a line of bytes, a fill of bytes |
| `engine_stubs.c` | `0x08148F74..0x08148F7C` | 8 | 2 | the engine: two empty hooks before its ARM code |
| `render_fill.c` | `0x0814D9F0..0x0814DA1C` | 44 | 3 | the ARM renderer: two empty routines and its word fill (ARM C) |
| `render_reciprocal.c` | `0x0814DA1C..0x0814DB24` | 264 | 7 | the ARM renderer's divisions by the table of reciprocals (ARM C, `agbcc_arm -O2 -fomit-frame-pointer -mthumb-interwork`) |
| `render_boxes.c` | `0x0814DD0C..0x0814DDC8` | 188 | 2 | the ARM renderer: the screen boxes of a group merged into the first, and an empty routine (ARM C) |
| `render_bounds.c` | `0x0814DE28..0x0814DF5C` | 308 | 2 | the ARM renderer: a run of edges' top and bottom, a polygon's points against a rectangle (ARM C) |
| `render_span16.c` | `0x0814DF5C..0x0814DFB0` | 84 | 1 | the ARM renderer: a textured span written in halfwords (ARM C) |
| `render_span8.c` | `0x0814DFB0..0x0814E0DC` | 300 | 1 | the ARM renderer: `Render_DrawSpan8`, a polygon's textured span of bytes, two a halfword (ARM C, inline assembly) |
| `render_top.c` | `0x0814E0DC..0x0814E140` | 100 | 1 | the ARM renderer: `Render_TopPoint` (ARM C) |
| `render_search.c` | `0x081495B0..0x08149728` | 376 | 1 | the ARM renderer: `Render_FindSector`, the sector holding the search place (ARM C) |
| `render_floor.c` | `0x0814BB00..0x0814C038` | 1,336 | 2 | the ARM renderer: `Render_DrawFloorRow`, a floor's or a ceiling's row in spans of sixteen texels, and `Render_DrawFlat`, a sector's floor or ceiling (ARM C) |
| `render_clip.c` | `0x081498F4..0x0814A88C` | 3,992 | 3 | the ARM renderer: `Render_BuildFlat`, a sector's floor polygon cut to the box's left and right; `Render_ClipSegment`, one end of a wall segment moved by a fraction; `Render_ClipSectorWalls`, a sector's walls cut at the near depth and projected, the floor's points built from their ends (ARM C) |
| `render_entities.c` | `0x0814A88C..0x0814AA98` | 524 | 1 | the ARM renderer: `Render_AddEntities`, a node's entities each once a frame, handed to their handler, and those drawn in front of the eye put into the list to draw, sorted from the farthest (ARM C) |
| `render_walls.c` | `0x0814AFA8..0x0814B150` | 424 | 1 | the ARM renderer: `Render_DrawSectorWalls`, a sector's walls handed to the emitter in two passes (ARM C) |
| `render_box.c` | `0x0814B150..0x0814B500` | 944 | 1 | the ARM renderer: `Render_DrawBox`, a screen box's sector, its walls, flats, neighbours and entities, the portal walk (ARM C) |
| `render_rows.c` | `0x0814C038..0x0814C1A4` | 364 | 1 | the ARM renderer: `Render_CopyRows`, rows of 32-byte blocks, the sky's (ARM C) |
| `render_edges.c` | `0x0814C1A4..0x0814CAB0` | 2,316 | 4 | the ARM renderer: a textured polygon's next edge on the right and on the left, `Render_DrawTexturedPolygon`, and `Render_ClipEdge`, one edge cut to a band of the screen (ARM C) |
| `render_model.c` | `0x0814CED0..0x0814D034` | 356 | 1 | the ARM renderer: `Render_ModelEnd`, a model's polygons that face the eye drawn (ARM C) |
| `render_blit.c` | `0x0814D8CC..0x0814D9F0` | 292 | 2 | the ARM renderer: a stub, `Render_BlitTurned`, the rims (ARM C) |
| `render_flat.c` | `0x0814DDC8..0x0814DE28` | 96 | 1 | the ARM renderer: `Render_DrawFlatSpan`, a floor's or a ceiling's span (ARM C) |
| `render_trig.c` | `0x0814D034..0x0814D36C` | 824 | 7 | the ARM renderer: `Render_ArcTangent`, `Render_Sine`, `Render_Cosine`, the rotations about x, y and z, `Matrix_Multiply` (ARM C) |
| `render_inside.c` | `0x0814D36C..0x0814D3EC` | 128 | 1 | the ARM renderer: `Render_PointInPolygon` (ARM C) |
| `render_boxlist.c` | `0x0814D3EC..0x0814D4D4` | 232 | 1 | the ARM renderer: the list of a frame's screen boxes (ARM C) |
| `render_frame.c` | `0x0814D4D4..0x0814D67C` | 424 | 3 | the ARM renderer: the screen boxes drawn in two passes, `Render_CopyRect`, an empty routine (ARM C) |
| `render_column.c` | `0x0814DB24..0x0814DB88` | 100 | 1 | the ARM renderer: `Render_DrawColumn`, a wall's textured column (ARM C) |
| `render_stubs.c` | `0x0814DB88..0x0814DB98` | 16 | 2 | the ARM renderer: a routine answering 0xFFFF and an empty one (ARM C) |
| `render_sectors.c` | `0x0814DB98..0x0814DD0C` | 372 | 2 | the ARM renderer: a sector's entities handed on, a screen box for the node inside it (ARM C) |
| `engine_iwram.s` | `0x08148F7C..0x08149060` | 228 | 3 | the engine's ARM library copied to IWRAM: the division `DIVIDE` calls, a 32-byte copy and fill (kept in assembly) |
| `link_lobby.c` | `0x08109508..0x08109AE4` | 1,500 | 25 | the link lobby |
| `link_session.c` | `0x08109AE4..0x08109D80` | 668 | 14 | the link session's records |
| `credits.c` | `0x08109D80..0x0810A050` | 720 | 4 | the credits, state 8 |
| `race_results.c` | `0x0810A050..0x0810A3FC` | 940 | 4 | the results kept, points by place, the records, the results filled from the cars |
| `results_screen.c` | `0x0810A3FC..0x0810A8F8` | 1,276 | 5 | state 6's opener, the results swapped and sorted, a time as text, the menu |
| `title_effects.c` | `0x0810BE80..0x0810CCAC` | 3,628 | 10 | a row of the title film, three of the menus' pictures spawned as effects, the title opened, run and left, the title script's interpreter and its four inline helpers |
| `name_entry.c` | `0x0810CCAC..0x0810D220` | 1,396 | 7 | state 3: the profile's name typed on a keyboard, and its three inline helpers |
| `legal_screen.c` | `0x0810D220..0x0810D5E4` | 964 | 5 | state 18's frame and opener, the garage's set-up and the decoration of its frames |
| `garage.c` | `0x0810D5E4..0x0810E844` | 4,704 | 5 | the garage's car panel, the arrows beside the car's name, state 13 (the garage) opened, a frame of its cars' list, the garage's frame |
| `car_entity.c` | `0x0812D084..0x0812D438` | 948 | 10 | a racing car's entity set up, spawn points, routines answering 1 |
| `car_checkpoint.c` | `0x0812D438..0x0812D954` | 1,308 | 3 | the finish line, the checkpoint, an entity of type 22 spawned |
| `track_nodes.c` | `0x0812D954..0x0812DBA4` | 592 | 3 | a value spread over the track's nodes by distance, two entities that spread a rising value |
| `track_routines.c` | `0x0812DBA4..0x0812DD9C` | 504 | 20 | fifteen routines answering 1, entities on the ground, turned (one with the view) or outlined |
| `entity_routines.c` | `0x0812DD9C..0x0812DEA4` | 264 | 5 | more entity routines: set up, run, turned |
| `car_contacts.c` | `0x0812DEA4..0x0812E3C4` | 1,312 | 3 | a car against the others, a racing car's frame |
| `car_handling.c` | `0x0812E3C4..0x0812EAC8` | 1,796 | 1 | a car set up from its handling record and five scales: the parts' levels, the gears, the curve, the body, the centre and the four wheels |
| `player_car.c` | `0x0812EAC8..0x0812F0B8` | 1,520 | 2 | the player's car's three ratings for the HUD's gauges and its entity set up for a race |
| `car_transform.c` | `0x0812F0B8..0x0812F7C4` | 1,804 | 19 | the path follower, transforms, a car's lap distance, helpers |
| `thrown_object.c` | `0x0812F7C4..0x0812FAC8` | 772 | 3 | an object thrown at a target and its routine, a piece thrown off an entity |
| `pieces.c` | `0x0812FAC8..0x0812FBC0` | 248 | 2 | a thrown piece's routine, a level that comes round |
| `track_map.c` | `0x0812FBC0..0x0812FE80` | 704 | 2 | a clipped line, a node's outline |
| `track_ground.c` | `0x0812FE80..0x08130434` | 1,460 | 4 | a quad's normal in doubles, the ground's height, a place pushed off a wall |
| `track_walls.c` | `0x08130434..0x08130B90` | 1,884 | 3 | a sector's walls, the path stepper, a driven car led along the path |
| `traffic_car.c` | `0x08130B90..0x08130E38` | 680 | 2 | a traffic car driven ahead, and an entity stepped along its path |
| `track_sectors.c` | `0x08130E38..0x08130F98` | 352 | 2 | an entity copied, the sector that holds a place |
| `entity_ground.c` | `0x08130F98..0x0813187C` | 2,276 | 5 | an entity's transform, the sector search below, a car's wheels and suspension, a car's transform from its ground heights |
| `projected_effects.c` | `0x0813187C..0x08131DC4` | 1,352 | 4 | a glow, a car's lamps, a picture at a point of the world, a car's exhaust flames |
| `entity_grounds.c` | `0x08131DC4..0x08131EC0` | 252 | 2 | an entity drawn this frame given a ground record and its transform; an entity given one with its transform straight from the view |
| `rain.c` | `0x08131EC0..0x081321C8` | 776 | 3 | a glow at a ground record, the rain's drops |
| `cars_push.c` | `0x081321C8..0x081323D8` | 528 | 1 | the cars near one another pushed apart, their velocities along the way between them exchanged (nothing calls it) |
| `path_lines.c` | `0x081323D8..0x08132ABC` | 1,764 | 3 | the first line of the path an entity is past (its place in the lap), whether a move crosses a line, a car's lines, laps, stage and distance in the lap |
| `race_time.c` | `0x08132ABC..0x08132C90` | 468 | 2 | a car's race time forecast |
| `nitrous.c` | `0x08132C90..0x08133044` | 948 | 4 | a car's nitrous, its engine's heat, the race ended by a car |
| `closing_speed.c` | `0x08133044..0x081330EC` | 168 | 1 | how fast two cars close on each other: a scale from their distance plus their relative velocity along the way between them |
| `entity_movers.c` | `0x081330EC..0x0813316C` | 128 | 3 | a routine answering 1, entities moved and turned by their velocity |
| `track_queries.c` | `0x0813316C..0x081333D8` | 620 | 12 | a sector's walls with a push, its ground's node and normal, an entity out of and into its sector, directions in eighths and sixteenths |
| `world_helpers.c` | `0x081333D8..0x08133AA8` | 1,744 | 25 | entity copies, neighbours and damage, sector tests, transforms from the view, turn tests, gates, a counter |
| `challenge_list.c` | `0x081262F0..0x081267F0` | 1,280 | 2 | the challenge's list of events: its frame (A starts the event under the cursor, B goes back, Up and Down scroll) and its drawing, with the locked rows and spent mini-games |
| `front_end_navigation.c` | `0x081267F0..0x08126BF4` | 1,028 | 6 | one button kept, the stack of screens, the way back, the points |
| `front_end_hints.c` | `0x08126BF4..0x08126E14` | 544 | 1 | the button hints at the bottom right |
| `front_end_lobby.c` | `0x08126E14..0x081271F8` | 996 | 3 | the link lobby's MULTIPLAYER screen and its frame, then the lobby's frame that sets the race up from the players' records |
| `career_screens.c` | `0x08117B14..0x08117F18` | 1,028 | 14 | states 25 and 16, and the dialogs of state 17's sub-screens |
| `career_strings.c` | `0x08117F18..0x08118014` | 252 | 6 | two hooks and copies of `util.c`'s string helpers (built with `-finline-functions`) |
| `career_dialogs.c` | `0x08118014..0x08118160` | 332 | 7 | the dialogs' arrows, state 25 opened, a window of four rows |
| `message_box.c` | `0x08118160..0x08118D60` | 3,072 | 9 | the message box: a button, the window, its input, the confirmation and the message, and the four steps they inline (written again at the end) |
| `drift_score.c` | `0x08118D60..0x08119228` | 1,224 | 2 | a points race's time limit and counters set, and the frame that counts its drift points and banks them (`Drift_ScoreFrame`) |
| `drift_bank.c` | `0x08119228..0x08119284` | 92 | 3 | the points banked, the multiplier reset, a routine answering 1 |
| `traffic.c` | `0x08119284..0x08119BA8` | 2,340 | 5 | the traffic's level set, the vehicles the player brings, the two spawn points, and the spawner (`Traffic_Spawn`: a vehicle put on the path past the player's sight or at a spawn point, unless a car or another vehicle is near) |
| `traffic_sector.c` | `0x0811A3C8..0x0811A4FC` | 308 | 2 | the sector holding the search place, a path's point index wrapped |
| `traffic_tests.c` | `0x0811A4FC..0x0811A628` | 300 | 11 | near a racing car, vehicles to their routine, the row of bit tests, five empty hooks and one answering 0 |
| `engine_tuning_draw.c` | `0x0811A628..0x0811AB28` | 1,280 | 2 | Engine Tuning opened and drawn |
| `engine_tuning.c` | `0x0811AB28..0x0811B568` | 2,624 | 4 | Engine Tuning's palette, a mini-game's results screen, the part a record wins, Engine Tuning's frame |
| `nitrous_tuning.c` | `0x0811B568..0x0811BD74` | 2,060 | 6 | the number drawer, a shadow palette entry, Nitrous Tuning drawn, opened and run, a text in lines |
| `pressure_tuning_draw.c` | `0x0811BD74..0x0811C40C` | 1,688 | 3 | Pressure Tuning opened, its results screen, drawn |
| `race_random.c` | `0x0811E754..0x0811F168` | 2,580 | 5 | the random race, screens 1, 2 and 0x29 and the drawn race's summary |
| `circuit_map.c` | `0x0811F168..0x0811F244` | 220 | 1 | the menus' circuit map, turning |
| `track_choice.c` | `0x0811F244..0x081200AC` | 3,688 | 4 | screen 3 (the custom race's track), its drawing, the race set up from the context, screen 4 (the custom race's settings) |
| `menu_rows.c` | `0x081200AC..0x081201D4` | 296 | 1 | the generic menu's rows drawn |
| `garage_preview.c` | `0x081201D4..0x08120284` | 176 | 1 | the garage car drawn with a borrowed profile |
| `garage_menu.c` | `0x08120284..0x0812111C` | 3,736 | 2 | the garage's car menu: rows, menus and back, looks tried, bought and drawn |
| `performance.c` | `0x0812111C..0x08121C9C` | 2,944 | 6 | the PERFORMANCE screen: the ten package groups' points, its frame, gauges and draw; a package group's frame |
| `stat_gauges.c` | `0x08121C9C..0x08121D24` | 136 | 1 | a value from 0 to 119 shown by three gauges of four steps |
| `package_screen.c` | `0x08121D24..0x08122498` | 1,908 | 1 | a package group drawn: its packages and prize, levels, pictures, a level's cost |
| `options_screen.c` | `0x08122498..0x08122894` | 1,020 | 2 | the OPTIONS screen: frame (from the menu or the race's pause, DELETE PROFILE) and draw |
| `audio_screen.c` | `0x08122894..0x08122C98` | 1,028 | 2 | the AUDIO screen: its frame (the two volumes kept, stepped and saved) and its drawing, two volume rows, each its label, bar and knob |
| `profile_screens.c` | `0x08122C98..0x08123CB0` | 4,120 | 9 | SETTINGS' frame and draw, the SELECT LANGUAGE, CREDITS, MINI GAMES, PROFILE, VIEW PROFILE and EDIT LICENSE screens: frames and draws |
| `setting_screens.c` | `0x08123CB0..0x08124350` | 1,696 | 4 | the age screen's frame, the age screen drawn, the race-event editor's frame (eighteen fields, nine on screen) and its fields drawn |
| `challenge_menu.c` | `0x08124350..0x08124870` | 1,312 | 3 | the UNDERGROUND CHALLENGE screen's frame (CIRCUIT, DRAG, DRIFT, BONUS, GARAGE), its progress gauges and its drawing (each row's label, gauge and percentage, the row under the cursor blinking) |
| `circuit_menu.c` | `0x08124870..0x08124AD4` | 612 | 2 | the CIRCUIT screen: LEVEL 1 to 3 (modes 2 to 4), their gauges and percentages |
| `events_list.c` | `0x08124AD4..0x0812553C` | 2,664 | 5 | the events list (screen 17), EVENT INFO (screen 18) and the menu after a career event |
| `race_pause.c` | `0x0812553C..0x0812591C` | 992 | 3 | the race's pause menu (CONTINUE, QUIT with its confirmation, OPTIONS), its draw, another pause screen's frame |
| `player_stats.c` | `0x0812591C..0x08125CDC` | 960 | 2 | PLAYER STATS: the frame (a window over nine statistics) and the draw (miles or kilometres, the ride style) |
| `high_scores.c` | `0x08125CDC..0x081262F0` | 1,556 | 2 | HIGH SCORES: the frame (a window over the page of records) and the draw (`HighScores_Draw`: eight sections of headings and rows, the mini-games, the tracks and the career's events, then the two arrows) |
| `pressure_tuning.c` | `0x0811C40C..0x0811CA00` | 1,524 | 1 | Pressure Tuning's frame: the gears, the needle, the score |
| `dyno_run.c` | `0x0811CA00..0x0811D7A0` | 3,488 | 5 | Dyno Run opened, its results screen, drawn, a lamp sent, its frame |
| `minigame_rules.c` | `0x0811D7A0..0x0811DB7C` | 988 | 1 | a mini-game's explanation screen: title, rules, record or best score, A to start, B to go back |
| `front_end_states.c` | `0x0811DB7C..0x0811E754` | 3,032 | 10 | the frame of a mini-game's pause, a screen's palette, the record tables' row, that pause's two rows, states 4, 19 and 20 opened, the front end's frame, the main menu's frame and drawing |
| `front_end_menus.c` | `0x081271F8..0x08127AB4` | 2,236 | 27 | the players ready, the list screens and titles, the race settings kept, the link error screen, an event slot still open |
| `sky_interrupt.c` | `0x08133AA8..0x08133AF0` | 72 | 1 | the sky's line interrupt, ARM code copied to IWRAM (built with `agbcc_arm -O2 -fomit-frame-pointer`) |
| `link_serial.c` | `0x08133AF0..0x08133FF8` | 1,288 | 6 | the frame limiter, the link library's state cleared, the port stopped, a session opened, the connection step (built with `-O0`) |
| `link_exchange.c` | `0x08133FF8..0x081358DC` | 6,372 | 26 | the link library's exchange: records numbered and sent again, packets and their checksum, the serial and timer interrupts (built with `-O0`) |
| `fixunsdfsi.c` | `0x0814E648..0x0814E68C` | 68 | 1 | libgcc: a double to an unsigned int (agbcc's `libgcc2.c`, built by `old_agbcc`) |
| `muldi3.c` | `0x0814E75C..0x0814E7CC` | 112 | 1 | libgcc: the 64-bit product (agbcc's `libgcc2.c`, built by `old_agbcc`) |
| `negdi2.c` | `0x0814E7CC..0x0814E7E4` | 24 | 1 | libgcc: the 64-bit negation (agbcc's `libgcc2.c`, built by `old_agbcc`) |
| `dp_bit.c` | `0x0814E91C..0x0814F6B8` | 3,484 | 20 | libgcc: the software doubles (agbcc's `fp-bit-base.c` as `dp-bit`, built by `old_agbcc`; its NaN at `0x03000010`); the function index lists 19, without the static `_fpadd_parts` at `0x0814EB3C` |
| `fp_bit.c` | `0x0814F6B8..0x08150004` | 2,380 | 20 | libgcc: the software floats (agbcc's `fp-bit-base.c` with `FLOAT`, built by `old_agbcc`; its NaN at `0x03000028`); the function index lists 19, without the static `_fpadd_parts` at `0x0814F7EC` |
| `lshrdi3.c` | `0x08150004..0x08150038` | 52 | 1 | libgcc: the 64-bit logical shift right (agbcc's `libgcc2.c`, built by `old_agbcc`) |
| `memcpy.c` | `0x08150038..0x08150098` | 96 | 1 | newlib's `memcpy` (agbcc's libc, built by `old_agbcc -fno-builtin`) |
| `memset.c` | `0x08150098..0x081500EC` | 84 | 1 | newlib's `memset` (agbcc's libc, built by `old_agbcc -fno-builtin`) |
| `strcpy.c` | `0x081500EC..0x08150138` | 76 | 1 | newlib's `strcpy` (agbcc's libc, built by `old_agbcc -fno-builtin`) |
| `call_via.s` | `0x0814E140..0x0814E17C` | 60 | 15 | libgcc: the `_call_via_rN` thunks (agbcc's `lib1thumb.asm`, kept in assembly) |
| `divdi3.c` | `0x0814E17C..0x0814E5B0` | 1,076 | 1 | libgcc: the 64-bit division (agbcc's `libgcc2.c`, built by `old_agbcc`; its `__clz_tab` at `0x0877B734`) |
| `divsi3.s` | `0x0814E5B0..0x0814E644` | 148 | 1 | libgcc: the signed division (agbcc's `lib1thumb.asm`, kept in assembly) |
| `dvmd_tls.s` | `0x0814E644..0x0814E648` | 4 | 1 | libgcc: `__div0`, called for a divisor of 0 (agbcc's `lib1thumb.asm`) |
| `modsi3.s` | `0x0814E68C..0x0814E75C` | 208 | 1 | libgcc: the signed remainder (agbcc's `lib1thumb.asm`, kept in assembly) |
| `udivsi3.s` | `0x0814E7E4..0x0814E85C` | 120 | 1 | libgcc: the unsigned division (agbcc's `lib1thumb.asm`, kept in assembly) |
| `umodsi3.s` | `0x0814E85C..0x0814E91C` | 192 | 1 | libgcc: the unsigned remainder (agbcc's `lib1thumb.asm`, kept in assembly) |
| `crt0.s` | `0x080000C0..0x08000210` | 336 | 2 | the ARM start-up code and the interrupt handler, with their literal words (kept in assembly) |
| `syscall_cpuset.s` | `0x08135C60..0x08135C84` | 36 | 3 | the SDK's BIOS calls: `CpuSet`, `SoftReset`, `VBlankIntrWait` (kept in assembly) |
| `syscall_div.s` | `0x08141300..0x08141320` | 32 | 4 | the SDK's BIOS divisions and their remainder forms (kept in assembly) |
| `syscall_lz77.s` | `0x08141584..0x0814158C` | 8 | 2 | the SDK's BIOS LZ77 decompression to work and video RAM (kept in assembly) |
| `eeprom.c` | `0x081358DC..0x08135C60` | 900 | 7 | Nintendo's `EEPROM_V124` library: the chip configured, a block read, written and compared by DMA 3 (built with `-O1`, no prologue fix) |
| `entity_triggers.c` | `0x0812CED4..0x0812D084` | 432 | 3 | three entity routines: a proximity trigger, a set-up, a car |
| `race_progress.c` | `0x08106E58..0x08107074` | 540 | 2 | a car settled in place, each car's distance run and the leader's lead |
| `race_hooks.c` | `0x0810E844..0x0810E900` | 188 | 6 | a title picture's call, a test, a car's music, a car's row in the cars' list and back, bit 1 set in five HUD pieces |
| `race_state_hooks.c` | `0x0810E900..0x0810ED64` | 1,124 | 30 | a title picture's call, a car's three gauges in the garage, twenty-five hooks, the pause opened, its frame |
| `race_modes.c` | `0x0810ED64..0x0810EE70` | 268 | 12 | the race mode's tests |
| `save_parse.c` | `0x0810EE70..0x0810F808` | 2,456 | 2 | the profile packed into the save image and the image unpacked into the profile: header, name, eighteen cars' packed bytes, settings, best scores, sum |
| `save_io.c` | `0x0810F808..0x0810FB14` | 780 | 2 | the save read from and written to the EEPROM, its sum checked |
| `save_records.c` | `0x0810FB14..0x08111FEC` | 9,432 | 2 | the records (scores and times) packed into the save image's 148-byte block, and put back |
| `new_game.c` | `0x08111FEC..0x08113144` | 4,440 | 12 | the save's flag and checksum, a second twister, a new game's set-up and draws, a race set up from its event and its rivals, the race's result recorded, the events prepared after a race with a rival's challenge |
| `underground_hooks.c` | `0x08113C60..0x08114514` | 2,228 | 50 | the drift's score to beat, the second twister seeded, the race counts summed, the underground mode's small routines and stubs, a recorder of 256 bits, state 17 opened and run |
| `underground_tracks.c` | `0x081175D8..0x08117B14` | 1,340 | 4 | SELECT TRACK's frame and drawing; state 17: the track list drawn, the drift's challenge and its score to beat |
| `underground_options.c` | `0x0811708C..0x081175D8` | 1,356 | 4 | state 17: a drift's laps, the race's options (race and drag controls) and their drawing |
| `underground_events.c` | `0x081160F8..0x0811708C` | 3,988 | 9 | state 17: a reward, the cars to trade or upgrade, the fee or purse and the level's rise, a rival's challenge, the race's opponents and laps, and those settings drawn |
| `underground_lists.c` | `0x0811545C..0x081160F8` | 3,228 | 9 | state 17: a row of draws, a text wrapped into lines, a rival's message, the event slots' board, the sub-screen that leaves the front end |
| `underground_screens.c` | `0x08114514..0x0811545C` | 3,912 | 5 | state 17: the opening choice, a scrolled text, the underground menu, the choice of a rival |
| `draw_pair.c` | `0x08113144..0x081134BC` | 888 | 2 | the event slots set up from the rows of draws; two neighbouring places of a row of draws picked at random, both marked taken |
| `event_prizes.c` | `0x081134BC..0x08113C60` | 1,956 | 8 | the draws packed into the kept state and unpacked; the underground mode's state kept and restored; a car of the underground list bought; an event's fee and prize; the garage car's grade |
| `results_table.c` | `0x0810A8F8..0x0810B39C` | 2,724 | 4 | the results screen's summary, finish table and table of times, the drift's score |
| `race_phase.c` | `0x0810B39C..0x0810BE80` | 2,788 | 27 | the results screen's page, steps, exit and frame, the racing cars' places, the player's win and row in the sorted results, a sprite shown, race phases, screen handlers |
| `car_bump.c` | `0x08127AB4..0x081281F8` | 1,860 | 2 | two cars bumping: the impulse at the contact, velocities and spins, hit count, sound; the cars after one tested against it over a step |
| `car_wall_push.c` | `0x081281F8..0x08128780` | 1,416 | 3 | a car pushed off the walls' corners near its wheels, a car bounced off a wall (rigid body), the walls of a car's node tested at a place |
| `car_wall_hit.c` | `0x08128780..0x081291C4` | 2,628 | 3 | a car against the track and against another body: impulses, hit count, sound; an entity against every car |
| `body_walls.c` | `0x081291C4..0x0812938C` | 456 | 1 | a body (a thrown traffic vehicle) bounced off the walls of its node |
| `points_range.c` | `0x0812938C..0x08129454` | 200 | 1 | whether two moving points come within a range of each other (the nearest approach along the relative move) |
| `body_math.c` | `0x08129454..0x08129D9C` | 2,376 | 7 | a bounce off a wall, quaternions and matrices, a vector made one long, a rigid body's step and set-up |
| `car_frame.c` | `0x08129D9C..0x0812A424` | 1,672 | 1 | a car's frame of physics: each wheel's depth under the track, its push along the ground's normal, its grip against the slip and its spin; a landing's sound and the best jump |
| `wall_ahead.c` | `0x0812A424..0x0812A568` | 324 | 1 | the first wall ahead of a car, among the nodes under its wheels |
| `car_physics.c` | `0x0812A568..0x0812A9E0` | 1,144 | 2 | the rigid body: two wheels' grip applied to it, its velocities from its momenta |
| `vector_math.c` | `0x0812A9E0..0x0812AC68` | 648 | 10 | fixed-point vectors |
| `career_progress.c` | `0x0812AC68..0x0812B118` | 1,200 | 5 | rewards, progress, new and full progress |
| `progress_gates.c` | `0x0812B118..0x0812B238` | 288 | 8 | the gates |
| `shop.c` | `0x0812B238..0x0812B66C` | 1,076 | 11 | buying, the setters |
| `part_grade.c` | `0x0812B66C..0x0812B6EC` | 128 | 1 | the part grades |
| `profile_flags.c` | `0x0812B6EC..0x0812BF64` | 2,168 | 18 | owned cars, nibbles, results, new profile |
| `career_results.c` | `0x0812BF64..0x0812C290` | 812 | 11 | mini-games, wins, events done |
| `save_header.c` | `0x0812C290..0x0812C974` | 1,764 | 2 | the profile header |
| `profile_nibbles.c` | `0x0812C974..0x0812CA6C` | 248 | 2 | the 38 settings packed |
| `random.c` | `0x0812CA6C..0x0812CB10` | 164 | 1 | `Random_Below` |
| `legal_text.c` | `0x0812CB10..0x0812CD00` | 496 | 2 | the credits' legal lines |
| `util.c` | `0x0812CD00..0x0812CED4` | 468 | 9 | strings, numbers, the generator's seed |

### The headers

A declaration or a constant that two files share stands once, in the header
of its subject. Start with `global.h`, then the header of what you read.

| Header | What it declares |
|---|---|
| `global.h` | the types, the game's context, the race modes, the languages, the program's states |
| `game_state.h` | the states' routines, the front end's 42 screens, the ways out of a screen |
| `world.h` | the world: the block that holds a race, the garage or the title |
| `entity.h` | an entity of the world, and its state |
| `car_state.h` | what a car keeps beside its entity: controls, gearbox, body, wheels |
| `cars.h` | the cars' routines: dressed, driven, bumped, lit |
| `car_data.h` | the cartridge's tables about the cars and the opponents |
| `race.h` | a race: opened, run, its phases and views, its results |
| `race_data.h`, `track_data.h` | the tracks' list, the lines across the path, the results' tables; what the tracks' and the scenes' tables point at |
| `race_messages.h` | the messages shown in a race |
| `hud.h` | the display over a race |
| `track.h` | sectors, grounds, walls and paths |
| `scene.h` | a scene's description, as the cartridge holds it |
| `render.h`, `model_numbers.h` | what the renderer's routines hand each other; the models' numbers, by what they look like |
| `iwram_routines.h` | the renderer's routines, called in IWRAM by their index |
| `geometry.h` | the two plain shapes: a point and a rectangle |
| `fixed_math.h`, `curve.h` | fixed-point numbers, vectors, angles, the random generators; a curve read between its samples |
| `animator.h`, `effects.h`, `title_script.h` | the sprites' animations, the lists of sprites set one by one, the title film's commands |
| `pictures.h`, `palette.h`, `pages.h` | pictures, palettes and the two pages drawn on |
| `text.h`, `text_ids.h`, `number_text.h` | drawing a text, the 861 names of the texts, numbers as text |
| `front_end.h`, `screens.h`, `menu_common.h`, `routine_tables.h` | the menus' shared look, the screens' calls, the menus' sounds and fades, the routines that only a table reaches |
| `message_box.h` | the window that asks or tells |
| `career.h` | the career: its events, its dialogs |
| `save.h` | the saved game and its checksum |
| `link.h`, `link_exchange.h`, `link_serial.h` | a link race's records, their exchange, the serial library |
| `sound.h`, `sound_driver.h` | the game's side of the sound, and the driver's state |
| `memory.h` | the heap, copies and fills |
| `engine_calls.h`, `engine_oam.h`, `engine_layers.h`, `engine_text.h` | the engine layer: IWRAM calls and timers, sprites, backgrounds, text |
| `engine_fill.h`, `engine_root.h`, `mosaic.h` | its byte fill and its square root as inline functions, and the mosaic register |
| `gba_registers.h`, `gba_buttons.h` | the console's registers and buttons, by their usual names |

`_ansi.h`, `limits.h`, `stddef.h` and `string.h` come with the compiler's C
library.

### The functions kept in assembly

Eighteen functions have no C that gives the cartridge's bytes. Each is a
source of its own in `src/game/asm/`, linked like the others, made to be
read: an opening comment says what the routine does, its arguments, who calls
it and its steps in order; a list says where its values live, registers and
stack; then every run of instructions carries the C statement it does, the
calls, the globals and the stack slots by name. The C itself is in
`docs/attempts/`, outside the build: the same routine, whole, but not byte
for byte. The number before a statement is its line there.

| File | What | Bytes |
|---|---|---:|
| `camera_place_view.s` | the camera of a race and of the garage | 2,684 |
| `race_set_up_cars.s` | a race's four cars | 712 |
| `car_drive_to_aim.s` | a driven car's frame | 2,588 |
| `player_car_drive.s` | the player's car, from the buttons to the wheels | 4,592 |
| `traffic_run_vehicle.s` | a traffic vehicle's frame | 2,080 |
| `mixer_mix_music.s` | the music mixed into the buffer | 992 |
| `effect_apply_row.s` | a music row's note and effect | 1,288 |
| `blit_stretch.s`, `blit_stretch_to_byte_page.s`, `blit_transform.s` | three scaled blits that nothing calls | 1,164 |
| `render_emit_wall.s` | a wall, column by column (ARM, like those below) | 1,360 |
| `render_view_sector_points.s` | a sector's points turned into the view | 460 |
| `render_draw_entities.s` | the entities, the farthest first | 1,296 |
| `render_add_boxes.s`, `render_next_flat_edge.s` | the openings of a sector; a floor's edges | 1,536 |
| `render_clip_polygon.s`, `render_model_begin.s` | a polygon cut to the window; a model's points | 1,056 |
| `render_draw_scaled_picture.s` | a texture stretched over a box | 592 |

`scripts/annotate_assembly.py` writes them from the cartridge, the names and
the attempt, and checks their bytes; it keeps the opening comment, which is
written by hand. Run it with `--write` after renaming something they use.

The assembly the authors or the toolchain wrote has its own comments:
`src/crt0.s` (start-up and interrupts), `src/game/engine_iwram.s` (the
division, the copy and the fill run in IWRAM), `src/game/sound_arm.s` (the
sound's DMA and a spare mixer), `src/syscall/` (the BIOS calls) and
`src/libgcc/` (the divisions and the calls through a pointer).

### The two packed routines

The cartridge holds the sound's two mixers as LZ77 streams, unpacked to IWRAM
when the sound starts. Their sources are in `src/packed/`:

| File | Stream | Bytes, packed | What |
|---|---|---:|---|
| `mixer_one_channel.s` | `sMixer0Code` | 160, 168 | mixer 0, the one the game uses: one channel added to the buffer |
| `mixer_all_channels.s` | `sMixer1Code` | 1,004, 680 | mixer 1, never asked for: all the channels in one pass, sixteen samples a turn, rewriting its own code for the end |

`src/packed.csv` names the stream of each. The build assembles the source,
packs it (`scripts/pack_lz77.py`) and links the stream, which is the
cartridge's: the authors' tool took the longest copy, the nearest of the
longest, and never one from less than 8 bytes back (5 to 8 fit both streams
as well).

### The tables in source

A file of `src/data/` holds tables only, in the order of the cartridge. The build
compiles it as the code is and links it in place of its run of the image. Two
builds use these files:

| Command | What it makes |
|---|---|
| `scripts/map_code.py` | the cartridge, byte for byte. It checks the sources: a table that was changed is left out, named in the report, and the listing's bytes stay |
| `scripts/build_modified.py` | `build/nfsu2_modified.gba`, the cartridge with the tables as they are now, the texts of `assets/text/` and the pictures of `assets/pictures/`. Run `map_code.py` once before, with the tables unchanged |

In a modified cartridge nothing may move: a table keeps its size, and the texts of a
file must fit, together, where the cartridge's were.

| File | Range | Bytes | What |
|---|---|---:|---|
| `cartridge_header.s` | `0x08000000..0x080000C0` | 192 | the header: the branch to the start, Nintendo's logo, the title and the codes |
| `sound_steps.c` | `0x08138220..0x08141300` | 37,088 | mode B's periods (`sPeriodTable`) and, worked out from them, the steps at each of the nine mixing rates (`sNoteSteps10512` to `sNoteSteps44100`); the periods are listed once, in `include/sound_periods.inc` |
| `garage_strings.c`, `game_constants.c` | `0x08756B74..0x08756B84`, `0x08756CE0..0x08756D64` | 148 | the short strings and the small records that routines keep beside them |
| `sound_rates.c` | `0x08756E8C..0x08757528` | 1,692 | the vibrato's half sine, an octave of rates, the driver's banner, then for each mixing rate the timer's reload, the buffer's length and the rate in Hz |
| `math_tables.s` | `0x08757528..0x0877B734` | 147,980 | 256 random numbers, half a turn of sines, the reciprocals: worked out as it is assembled |
| `sound_choices.c` | `0x0877B834..0x0877B878` | 68 | the nine modules of music (`sMusicModules`) and the channel of each of the thirty effects (`sEffectChannels`) |
| `sound_note_tables.c` | `0x0878E7AC..0x0878E7D0` | 36 | which table of steps goes with each mixing rate |
| `car_colours.c` | `0x081F2138..0x081F2B38` | 2,560 | the palettes of a race's sprites, the 48 paints and the six neons |
| `menu_pictures.s` | `0x08150138..0x081E1FE0` | 597,672 | the 226 pictures of the menus, their sixteen palettes and their directory |
| `menu_sprites.c` | `0x081E1FE0..0x081E25F8` | 1,560 | the sprites over the menus: ten animations, 74 parts |
| `race_pictures.s` | `0x081E25F8..0x081F2138` | 64,320 | the 155 pictures of the race's display |
| `race_picture_directory.s` | `0x081F2B38..0x081F4104` | 5,580 | their directory |
| `race_sprites.c` | `0x081F4104..0x081F51A4` | 4,256 | the race's display: seven layouts, 210 parts |
| `world_pictures.s` | `0x081F51A4..0x08367858` | 1,517,236 | the 1,009 pictures of the cars, their parts, the opponents, the traffic and the road, and their directory |
| `sounds.s` | `0x08000210..0x080FBE74` | 1,031,268 | the 30 sound effects, the nine pieces of music, the 90 instruments |
| `models.c` | `0x08367858..0x0837A93C` | 78,052 | the 78 models: cars, traffic, spoilers, landmarks |
| `garage_pictures.s` | `0x0837A93C..0x0838BDF8` | 70,844 | the garage's ground and sky, its palette, the table of light |
| `city_pictures.s` | `0x0838BDF8..0x0865D0CC` | 2,953,940 | the four cities: 194 walls, floors and skies, five palettes, their directory, the table of light |
| `city_plans.c` | `0x0865D0CC..0x086DEDE4` | 531,736 | the plans of the four cities: 1,572 sectors, 6,710 walls |
| `track_lists.c` | `0x086DEDE4..0x0873C7E8` | 383,492 | the garage's room, then for the 32 tracks what stands on them, the opponents' path and the gates |
| `title_film.s` | `0x0873C7E8..0x08745D28` | 38,208 | the title screen's nine frames, and an unused veneer behind them |
| `language_order.c` | `0x08745D28..0x08745D44` | 28 | the flags' order on the first screen, where the camera looks its sector up |
| `race_limits.c` | `0x0877B878..0x0877BC04` | 908 | the time limits by track and by event, the drift events' scores to beat, a new profile's records |
| `text_styles.c` | `0x0877BC04..0x0877BFB4` | 944 | the two fonts: each glyph's width and height on the line, and their styles |
| `unused_menus.c` | `0x0877BFB4..0x0877C278` | 708 | the menus the game had first: 42 screens and the 41 variables they set; nothing reads it |
| `message_buttons.c` | `0x0877C278..0x0877C2E4` | 108 | the buttons of the windows over a screen |
| `event_lists.c` | `0x0877C2E4..0x0877C72C` | 1,096 | the career's events by mode, with their names and tracks; the tracks of each race menu, the gate that opens each and the slot of its record |
| `opponents.c` | `0x0877C72C..0x0877C828` | 252 | the opponents' cars and paints, each car's paint in a new profile |
| `race_views.c` | `0x08786E4C..0x08786EB4` | 104 | where each of the six views stands from the car |
| `tracks.c` | `0x08786618..0x08786C78` | 1,632 | the circuits' city and map (`sTracks`), the lists each is made of (`sGroupRecordLists`), the five worlds (`sTrackScenes`, `sScreenTemplate`), the logos |
| `state_tables.c` | `0x08786C78..0x08786D48` | 208 | the routine that opens each state of the program and the one that runs it |
| `entity_types.c` | `0x08786D48..0x08786E4C` | 260 | the routine of each type of entity, and of each view |
| `track_motion.c` | `0x08786EB4..0x08786F44` | 144 | the routine of the two circuits with moving parts (`sTrackGroupRoutines`), the animated textures |
| `texts.c` | `0x0878714C..0x0878B4D8`, strings `0x08745D44..0x08755000` | 79,432 | the 861 texts in the four languages and the names the authors gave them, the opponents' names |
| `race_message_tables.c` | `0x0878B4D8..0x0878B618` | 320 | the race's messages, by kind of race: where and by which item each is shown |
| `credit_lines.c` | `0x0878B618..0x0878BE48`, strings `0x08755000..0x08756B74` | 9,124 | the credits: each language's lines, and how many each page has |
| `title_script.c` | `0x0878BE48..0x0878BEDC` | 148 | the title film's forty-nine commands, and its track |
| `garage_list.c` | `0x0878BEDC..0x0878BF00` | 36 | the car of each row of the garage's list |
| `dialog_table.c` | `0x0878C0D8..0x0878C12C` | 84 | the frame of each of the career's dialogs |
| `screen_table.c` | `0x0878D014..0x0878D164` | 336 | the background of each of the front end's screens, and how many rows its list shows |
| `event_editor.c` | `0x0878D164..0x0878D35C` | 504 | the fields of the developers' race-event editor (`sEventFields`) |
| `garage_menus.c` | `0x0878D35C..0x0878D454` | 248 | the garage's menu of looks: its three menus and their thirteen rows |
| `menu_texts.c` | `0x0878D454..0x0878D8A4` | 1,104 | the texts of the menus' rows, and of the values each setting goes through |
| `screen_routines.c` | `0x0878D8A4..0x0878D94C` | 168 | the frame of each of the front end's screens |
| `profile_rows.c` | `0x0878D94C..0x0878D9CC` | 128 | EDIT LICENSE's rows and the sections of HIGH SCORES |
| `events.c` | `0x0878D9CC..0x0878DE34` | 1,128 | the career's eighty events (`sEventRecords`), a car's two ends |
| `part_places.c` | `0x0877C828..0x087848A0` | 32,888 | where each painted part goes on each car's atlas (`sPartPlacements`), and the 104 choices of a car (`sPartChoices`) |
| `car_models.c` | `0x087848A0..0x08784DF8` | 1,368 | how each of the eighteen cars looks and sounds: its atlas, its mesh, its lights, its exhaust (`sCarModels`) |
| `car_tuning.c` | `0x08784DF8..0x08786618` | 6,176 | how each car handles (`sCarHandling`) and what each part adds (`sPartPercents`) |
| `car_driving.c` | `0x08786F44..0x0878714C` | 520 | the opponents' catch-up, the lanes, the player's car's yaw damping and rear grip |
| `rival_names.c` | `0x0878BF00..0x0878BFA0`, strings `0x08756B84..0x08756CE0` | 508 | the names of the career's forty rivals |
| `career_cars.c` | `0x0878BFA0..0x0878C08C` | 236 | the career's unfinished shop of cars |
| `career_money.c` | `0x0878C08C..0x0878C0D8` | 76 | the underground events' fees and prizes, the scores its drifts are drawn between |
| `drift_traffic.c` | `0x0878C12C..0x0878C384` | 600 | the drift's speeds and multipliers, the traffic's levels, vehicles and lanes, Engine Tuning's scores to reach |
| `engine_tuning_curves.c` | `0x0878C384..0x0878C97C` | 1,528 | Engine Tuning's two curves and its ten palettes |
| `minigame_tuning.c` | `0x0878C97C..0x0878CA88` | 268 | the mini-games' slopes, gauges, targets and records |
| `dyno_routes.c` | `0x0878CA88..0x0878CF2C` | 1,188 | the routes of Dyno Run's lamps, step by step |
| `minigame_screens.c` | `0x0878CF2C..0x0878D014` | 232 | Dyno Run's buttons, the rules screen's titles and texts |
| `cars_and_looks.c` | `0x0878DE34..0x0878E0D4` | 672 | the cars' names, prices and steps (`sCarMenuNames`), the looks by level and step (`sLooksForSale`) |
| `part_groups.c` | `0x0878E0D4..0x0878E5EC` | 1,304 | how far each of a car's fields goes, by level, the ten groups of packages and their parts (`sPartsForSale`) |
| `glyph_index.c` | `0x0878E7D0..0x0878E8F0` | 288 | the fonts' picture of each character |
| `car_lookups.c` | `0x0878E5EC..0x0878E7AC` | 448 | the packages' highest levels, the points of a won event, the cars' box, the turned directions |

A step is `((7093789 / (2 * period)) << 12) / rate`, with whole divisions: the
4,392 entries of the nine tables come from that line and the 488 periods.

The texts are the game's, so the sources have the tables and not the words:
`scripts/game_text.py` reads those from the cartridge into `build/text/`, as lists
the tables include. In the cartridge the strings are apart from their tables, and
`src/sections.csv` says where. Their order is the compiler's own, and it stores once
a string that is the same twice.

The pictures are kept out the same way. `city_pictures.s`, `garage_pictures.s`, `world_pictures.s`, `menu_pictures.s`
and `include/race_picture_list.inc` list them, a row each with what is seen, and include their bytes; the rows' macros
are in `include/picture_rows.inc`. `scripts/game_pictures.py` takes them from the cartridge as PNG files and stores
them again as the authors' tools did: packed (`scripts/pack_lzss.py`), in tiles, or a wall by columns. So the build
starts from the PNG files. The palettes are text files next to their pictures.

The cities' plans and the tracks' lists are kept out too. `scripts/game_tracks.py` writes
them as CSV files, and makes from those the rows that `city_plans.c` and `track_lists.c`
include. A cell that can be worked out is empty: a wall's normal and the sector across it,
a path's directions and distances, the sector under a point, a gate's point and normal.
Where the cartridge does not follow the rule the value is written.

**A gate** is worked out from the path. The first list has a gate a point of the lap; the
second follows the way that takes every shortcut, and the two name each other's gate where
they part and meet. The line goes through the point, square to the path: its vector is made
of the game's own sines, brought to a length of 4,096. Each end is half as far again as the
first solid wall on its side (flag `0x1000`); a drag's is 16,384 units away. Nothing of the
1,683 gates is written in the files: their normals, links and 3,366 ends all come back.

They come back once the cuts of the authors' tool are followed (`Plan.line_across`): one
crossing a wall, in whole numbers. The distance is in 1/256ths of the vector, which is why
each one is a multiple of sixteen units; the tool did not advance by steps. The test of
whether the line meets the wall is, expression for expression, the one that the game makes
of a car's move across a gate, `Path_IsLineCrossed` (`path_lines.c`), so the two probably
shared that code. A wall is met at its first corner and not at its second: a line may pass
beside a wall whose second corner it goes through, and a gate may reach far out of the road.

**The distances of a shortcut** are its own, each cut to a whole number, then stretched to
the part of the lap that it replaces.

**The models** are OBJ files, which `scripts/game_models.py` takes from the cartridge and
makes the tables of `models.c` from. `include/model_numbers.h` names them by what they look
like, and an entity's `mesh` is one of these numbers; only an entity's `spoiler` counts the
models from 0. A polygon is drawn when its corners turn the right way on the screen, in the
order of the file.

**The sounds** are text and WAV files, which `scripts/game_sounds.py` takes from the
cartridge and makes what `sounds.s` includes from. A piece is written as a tracker shows it:
its settings, then a line a row with a note, a volume and an effect for each channel. The
notes are FastTracker's, 49 for C-4, and the effects are its first ones.
The WAV files are what the game mixes: `scripts/probe_sample_mix.py` works the mix out with them and finds the game's
buffer, byte for byte, for every sample of the 118, for each effect that the game starts and in ten races
([audio spec, section 107](../specs/NFSU2_AUDIO.md)).

**The pictures** of the PNG files are what the game shows: `scripts/probe_picture_files.py` has the cartridge's own
routines draw every screen picture, vinyl, rim and frame of the film, and finds the file in the console's screen, no
pixel apart; the menus and the races played show no sprite that is not a file's ([model spec, section
8fe](../specs/NFSU2_MODEL_FORMAT.md)). `scripts/probe_texture_files.py` does the same of the cities' and the garage's
pages, drawn flat by `Render_EmitWall` and `Render_DrawFlat`, and of the 1,009 pictures of the cars and the scenery
([texture spec, section 7](../specs/NFSU2_TEXTURE_FORMAT.md)).

**The models** of the OBJ and GLB files are what the game draws: `scripts/probe_model_files.py` has `Render_ModelEnd`
draw each polygon alone and each model whole, finds the GLB files' pictures in the car's sheet as `Car_SetUp` makes it
and in the game's unpacked pages, and plays races and the garage with the files' models. What triangles cannot hold of
the game's quads is listed in the [model spec, section 8ff](../specs/NFSU2_MODEL_FORMAT.md).

**The maps** of the cities are what a race shows: `scripts/probe_map_files.py` turns the world's pointers to pictures
that name the place they are read from, puts the eye before each wall, then races on the thirty tracks and holds whole
pictures and the scenery against the GLB files. Which side of a floor or of a wall is seen, the sectors painted over
others, the arrows and the scenery that belong to one track, and what a viewer that sorts by depth cannot show are in
the [model spec, section 8fg](../specs/NFSU2_MODEL_FORMAT.md).

**The title's film** is nine PNG files (`scripts/title_film.py`): the pixels that change on
the sheet of car 2 from one look to the next.

**The libraries' constants.** A file of code may have constants in the cartridge's data:
`src/sections.csv` places them, and they are built from the same source. Nintendo's two
libraries leave there their names and 57 addresses that nothing reads: agbcc writes one
for each variable it is asked the address of, without optimisation, and then does not use it.

**The first menus.** `unused_menus.c` is what remains of the menus of an earlier version of
the game. There was a menu to load a game and one to delete it, a screen of options for each
mode of race, nine lists of tracks, and the settings went through variables that the game
still has, three of which nothing else touches (`gUnusedSettingA` to `gUnusedSettingC`).

**A wall** is a list of which column stands at each place, then each different column once,
in the order met. The list is worked out from the PNG, and gives all 159 walls back.

**The table of light** (`sSceneShading`, `sMenuShading`) has for each colour the number to
draw at sixteen levels: the colour times 0.25 + level x 1.55 / 16, then the nearest one of
the palette. `shading` in `game_pictures.py` works it out, and both tables are given back.

To change a setting, look for its table there:

- **A text.** `scripts/game_text.py` writes `assets/text/`: a file a language, a line
  a text (`TEXT_GARAGE = ...`), the credits with an empty line between two pages, and
  the names of the opponents and the rivals. Change them and run
  `scripts/build_modified.py`. It refuses a character the fonts do not have, and says
  by how many bytes the texts are too long. A text too wide for its place on the screen
  is not detected.
- **A picture.** `scripts/game_pictures.py` writes `assets/pictures/`, a PNG a picture,
  by the numbers of the sources: `world/0014` is car 6's atlas, `menus/0019` the title,
  `race/0026` the dial, `city/0010` a road. Edit one at the
  same size, with the colours it has, and run `scripts/build_modified.py`. The cars' colours
  are a race's, with one paint: the game puts the player's in place of the first sixteen.
  The pictures of a folder share one room; when an edited one packs less well than the old, the
  others are packed tighter to make place, and the script refuses when that is not enough.
- **A track.** `scripts/game_tracks.py` writes `assets/tracks/`: a folder a city with its
  `sectors.csv` and `walls.csv`, and one a track and way with `placements.csv`, `path.csv`
  and `gates.csv`. They open in any spreadsheet; an empty cell is worked out again, so
  after a corner is moved its neighbours' normals follow. Move the same corner in each
  sector that has it. The numbers of rows may not change, but for the gates, which follow
  the path and the walls by themselves. A gate with no solid wall on a side is refused: the
  game could not see it crossed there. Write that end, or give the wall its flag `0x1000`.
  Heights grow downward: a wall of -896 is four times as high as one of -224.
- **A model.** `scripts/game_models.py` writes `assets/models/`: an OBJ file a model, for any
  3D editor, with the picture it wears (`models.mtl`, which wants `assets/pictures/`). Points
  are rounded to whole numbers, 128 at most, and a polygon has three or four corners. The
  models share their tables: one may grow when others shrink. The game has no depth buffer:
  a polygon covers those before it in the file, so keep their order.
- **A piece of music, an instrument.** `scripts/game_sounds.py` writes `assets/sounds/`:
  `music_0.txt` to `music_8.txt`, where 0 to 6 are the races' and 7 the menus', a WAV file an
  instrument and an effect, and two tables with their loops and volumes (`loop_end`, in `effects.csv`, is counted from
  `loop_start`: it is the loop's length, 0 for none). A note is `C-4:24`,
  instrument 24 as its WAV plays; the script's first lines explain the rest. A piece
  keeps to its place, and the instruments share theirs. The effects are changed the same way; the game never asks for
  9, 12, 21 and 28.
- **The title's film.** `scripts/title_film.py` writes `assets/film/frame_0.png` to
  `frame_8.png`. Pink, number 0, leaves the car as it was. The frames share their room, which
  is full: to paint more in one, paint less in another.
- **The menus' colours.** `assets/pictures/menus/palette_NN.pal` are the sixteen palettes of
  256 colours, for any editor that opens Paint Shop Pro's: `01` is most menus'. A screen
  names its palette, so a change is seen on every screen that has it.
- **A city.** `assets/pictures/city/` has its walls as they are seen, its road and its far
  view; `city_pictures.s` says what each one is. A wall may have 256 different columns at
  most. The sky is `0002.pal` to `0005.pal`, a colour a line of the screen, and the colours
  of a city are the palette after its number. `palette_00.pal` is the one the light is
  worked out from: keep its numbers close to the cities'.
- **The race's display.** `race_sprites.c` places the dial, the panels and the figures: a
  part is its place on the screen, its picture and its tiles.
- **Time.** `SECONDS` and `MINUTES` in `race_limits.c` are the hundredths the HUD
  counts in. A drift's limit is another number, multiplied by 60 on the way: 150 is
  1:30 a lap. The career's sixteenth to thirtieth events are drifts and read theirs;
  the drag races' minute is read by nothing.
- **Difficulty.** An opponent's speed is scaled by `sCatchUpScales`: 0.51, 1 and 1.2
  of its own on the circuits, 0.17, 1 and 0.55 in a drag race, where HARD is so easier than
  DEFAULT: write 16384 and 19660 there to put it right. The catch-up that follows
  holds back an opponent in front (a 16th every 51 m) and hardly helps one behind
  ("Car physics").
- **Cars.** `car_tuning.c` gives each car its mass in kilograms, its wheelbase in
  metres, its engine's curve, its axles and the three gauges the player sees. The
  axles' numbers are in real units (`AXLE`): a spring, a damper, a brake and a grip, where
  4096 holds as much as the tyre carries. The
  front axle's `driveShare` says how it is driven: 4096 of 8192 is all four wheels,
  1024 nearly the rear ones alone, 6144 mostly the front ones. All have one gearbox
  (`GEARBOX`).
- **A state, a screen, a dialog, a type of entity.** Each is a name in an enumeration
  (`STATE_`, `SCREEN_`, `DIALOG_`, `TYPE_`) and a line in its table: the routine on
  that line is what runs. The routines only a table reaches are declared together in
  `routine_tables.h`. Of the 57 types of entity, sixteen are used.
- **A menu's row.** `menu_texts.c` has the texts of each menu in the order shown, by
  the names of `text_ids.h`. Two rows swapped there show the other's name but still do
  what they did: what a row does is in its screen's code (`MAIN_ROW_`, `OPTIONS_ROW_`).
  The garage's rows are the exception: in `garage_menus.c` a row holds its text, the
  look it changes, its choices and the turn the car is shown at.
- **A paint or a neon.** In `car_colours.c` a paint is sixteen colours and a neon five,
  in the hardware's fifteen bits (`0xBGR` in fives). The windows' tint is a colour of the
  paint with its number, so a paint changed there changes a tint too.
- **The title film.** `title_script.c` is a list of commands (`include/title_script.h`):
  the camera's moves, the paints shown and the film's frames. The film itself is a
  picture: there are nine frames, and a command more would read past them.
- **A mini-game's course.** Engine Tuning's is `engine_tuning_curves.c`: the heights of
  the red curve and of the blue one, one value every 32 pixels; what is left between the
  two is the way through. Dyno Run's lamps follow `dyno_routes.c`, an x and a y a step.
- **A career event.** `events.c` has a line an event: what it is (`DRAG`, `DRIFT`,
  `CIRCUIT`, `TIME_TRIAL`, `KNOCKOUT`), the way, the laps, the opponents, what
  winning it opens, the drive scale and the level of the opponents' parts. Its name
  and its track are on the same row of `event_lists.c`. Every event opens the next
  one of its list: after moving one, its `OPENS` and the one before it must follow.
- **A circuit.** `tracks.c` gives its city and its map. The lists that make it (what
  stands on it, its path, its gates) are in `track_lists.c`, made from the files of "A track", above.
- **What the garage sells.** In `cars_and_looks.c`, each car has its price and the
  step of the cars' ladder that opens it, and each `LOOKS` line the steps that open
  the eleven looks of a level; `NEVER` is 99. The performance parts open by thirty
  steps a level, in `part_groups.c`. A part's price is not in a table: it is
  `PART_PRICE` in `shop.c`, and a look is free.
- **Where a part is painted.** `part_places.c` has a line a car for each kind: the
  place of the face and of the side for a bumper, the two wheels for the rims, six
  places for the scoops. The pictures follow from the first one's number.
- **Parts.** `sPartPercents` is what a level of each part adds: the engine, the turbo
  and the drivetrain to the force, the tires and the suspension to the grip; the
  chassis takes mass away. The nitrous and the controls add nothing there.
- **Traffic.** `sTrafficLevels` gives none, 4, 6 or 8 vehicles at once, a new one
  every 80, 50 or 30 frames. The speeds of the table are not reached ("The traffic", in section 5's
  car physics).
- **Drift.** `Drift_ScoreFrame` uses the last of four kinds only: a slide counts from
  55 on the speed gauge, and x2 to x5 need 200, 400, 800 and 1,600 points.

Twelve numbers of each car's handling record are read by nothing. Their values say
what most were for: rims of 16, 17 or 18 inches in metres, tyres of profile 40 to
45, the revs of the best power and torque.

Some rows reach no code: twelve words after `sCatchUpGains`' three, five after
`sDriftReferenceSpeeds`' four, seven of `sNitrousTuningValues`' eight, and a flat
curve (`sUnusedCurve`) no word of the cartridge points at.

## 8. What is not known

The open questions are in one place, [the status page](../STATUS.md#open-questions), each with what would settle it.
The paragraph under them, "What the cartridge cannot tell", names the fields that no code reads and what is lost with
the authors' sources: nothing in the image can answer those. The figures of this page come from the sources or from
mGBA; a real console was not measured (question Q2 there).

## 9. How this page is kept

This page says how the game works today: a sentence that stops being true is replaced, not completed by another. When
to change it, and what else changes with it, is in the project's working instructions, `AGENTS.md`.
