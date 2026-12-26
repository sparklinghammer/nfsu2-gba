# The hidden contents, and an augmented build beside the identical one

The project's goal stays the identical cartridge (`scripts/map_code.py`). This page describes a second image, built
from the same sources and never in their place: the game with the contents it hides switched on. It gives what exists
today, what every other hidden content would take, and an order of work.

Where the contents were found: [the engine page](NFSU2_ENGINE.md), "Code that never runs" and "Contents never asked
for".

**How far to trust this page.** One cartridge (BNFE), mGBA only: no console ([question Q2]).
The inventory at the end was read first, in batch 691. Seven readers studied one family each, most of them with a
small prototype run in the emulator; two others then tried to refute them, and their corrections are in the text.
*Seen* means that a picture or the game's memory showed it on mGBA with a patched copy; *read* means the sources
alone. What is marked **done** is finished and has checks of its own (batches 691 to 711), told in its section. The
prototypes are not reviewed code: they are kept in `build/prototypes/` on the machine that made them (Git-ignored).

## The builder

`scripts/build_augmented.py` starts from the cartridge, or from `build_modified.py`'s image (`--base`), and writes
`build/nfsu2_augmented.gba` (Git-ignored, holds the game, never to be published). What can be shared is `augmented/`
and the script.

- The C files of `augmented/` are compiled as the game's and linked in the free end of the cartridge, `0x0878E8F0` to
  `0x08800000` (464,656 zeros; what is written so far takes about 35,200 bytes).
- `augmented/features.json` lists, for each feature, its sources, its options, the features it needs, its **hooks** (a
  `bl` of a function of the game sent to a new one), its **tables** (a word of one of the game's tables: a routine, a
  text), its **patches** (bytes changed once the old ones are checked) and the functions that it **replaces** (a relay
  written over the first 16 bytes, for whoever calls them). A feature's source can call what its earlier ones define,
  and what the features that it needs and that stand before it define.
- A Thumb `bl` reaches 4 MB and the free end is over 6 MB away. Each new function named by a hook gets a 16-byte relay
  in the compiler's arithmetic on doubles, which the game never runs: `0x0814E91C` to `0x0814ED8C`, 71 relays (the
  whole dead run, to `0x08150004`, would hold 366). It keeps the four argument registers. This rules out reviving
  `Quad_GetNormal`, their only user, which is a maker's tool.
- A hook takes one call; `times` asks for that many in the same function, `offset` for the one at that place.
- Two features may take the same call: the later one's code is then given the earlier one's function under the game's
  name, so that each calls the one before it (`called_by` in the answer).
- `--sources` builds another folder than `augmented/`, `--work` compiles elsewhere: two builds at once need one each.
- Refused: a call not found as many times as said, a function to replace that is too short or not on a word, bytes
  other than those expected, two features writing in one place or sharing a source, two hooks of a feature on one
  call, a variable (new code has no memory of its own), an unknown option or name, an output that is one of the images
  read.

```powershell
& $gbaPython -I scripts/build_augmented.py --rom $gbaRom                      # everything, each switch off at first
& $gbaPython -I scripts/build_augmented.py --rom $gbaRom --set rain=random    # the value without a saved switch
& $gbaPython -I scripts/build_augmented.py --rom $gbaRom --list
```

## The EXTRAS menu

The main menu can show a seventh row and scroll to it; its flag is always 0. `features.json` sets it (two halfwords of
`MainMenu_Run`), names the row EXTRAS and gives it `Extras_Run` (`augmented/extras.c`): fourteen rows, six on the
screen: a switch for each content that this build brings back, a juke box, a sound test, everything opened, the
underground mode, and the makers' event editor (TUNING MENU), whose own row this was. A or RIGHT takes a row's next
value, LEFT the one before; B goes back and saves when something changed. The words are the makers' own, from the
cartridge's four languages, but for EXTRAS, the same in all four, NEW SOUNDS, STREET MAP, TUNNEL ECHO, SURVIVAL, CAR
GRADE, STREET PROPS and UNLOCK ALL, written here in each.

A switch is four bits of `struct Extras` (`augmented/extras.h`), eight bytes that the game takes after its context and
never uses. A new content adds its `EXTRA_` number, a line of `sRows` and a test of `EXTRA(...)`; there is room for
ten. A value that a row does not have reads as 0. The save keeps them in six bytes that `Save_Pack` leaves at 0
(`0x152`: a mark, `0xA7`, then the switches). The cartridge takes such a save and clears the six bytes at its next
writing, which is at its start; nothing else is lost. DELETE ALL GAME DATA keeps the switches, as it keeps the
language.

What the editor sets is for the race that it starts itself. In the cartridge's code, once Tuning is changed,
`Settings_Apply` rules every solo race until the console is switched off: the difficulty left at 0 makes the career's
rivals easier to catch, and a drift's multiplier no longer falls, while the points won are saved. So any other race is
run with the editor out of use (`Races_ApplySettings`). Tuning reads ON and OFF: its words had moved, and off was
shown as YOU HAVE WON.

Checked on mGBA with buttons alone (`scripts/probe_augmented_extras.py`): the row, every value, the editor and the way
back; a save that differs from the one before by the switches and the sum only; nothing written without a change; the
switches back after a restart; a chip never written; the save read by the cartridge.

**Everything off, a race is the cartridge's**, a few faults put right apart: FASTEST SPEED, and over the link the
glass, the car saved, the jumps, the statistics and a drag's engines ("Over the link", "The slips put right"). From
one state of the console, a race of 1,500 video frames was played on both images with the game's clock held: the same
picture was seen in each of 360 race frames (docks) and 378 (freeway_drag), but for the last digit of the race's time
in 7 of them: that clock is the console's, and a relay's few cycles can move a frame across one of its ticks. On six
more tracks, 5,304 race frames were compared by the game's state: the same phase, random numbers, places and speeds in
every one. The clock has to be held because a race measures its own frames: a few cycles more for a relay, and the
step goes from 1,085 to 1,084, then the two races part. So the augmented image plays the same game, not the same
recording.

## The quick wins

Seven contents behind rows of the menu, in `augmented/races.c` and `augmented/sounds.c`. Each was studied as a
prototype (batch 691), written again, then handed to five checkers on mGBA whose task was to find it wrong. What they
found is corrected here; what they taught is told below.

| Row of EXTRAS | What it does | Where it does nothing |
|---|---|---|
| RAIN | see below | a race over the link |
| TRAFFIC: NORMAL, HEAVY | up to eight vehicles, and an eighth kind, the sport utility that the cartridge holds and never shows | the career, a race whose traffic is NONE, drifts, the link |
| DIFFICULTY: DEFAULT, EASY, HARD | the opponents' speed | the career, a lap knock-out, races without opponents |
| NEW SOUNDS | three beeps and a higher one at the start; a sound for a car, a look or a part bought; the second engine for a tuned car, in the career too | the second engine over the link |
| JUKE BOX | the song of every race, heard while it is chosen; the save already had its place | |
| SFX TEST | plays the 26 effects that hold something | |
| UNLOCK ALL | YES, then A: cars, parts, events, mini-games | |
| STREET MAP, TUNNEL ECHO | see the next section | a race over the link |
| SURVIVAL | see "The survival race" | every race but a custom circuit |
| CAR GRADE | see "The dressing" | a car not owned, the garage of a link game |
| STREET PROPS | see "The dressing of the streets and of the glass" | a race over the link |
| TUNING MENU | the makers' editor, and the race that it describes | |

CATCH UP has no row: the custom race had one already, and nothing read it. It is obeyed now, so a custom race with
CATCH UP on OFF is the one race that is not the cartridge's while every switch is off.

- **The difficulty.** Three opponents on the docks, the player's car left on the line, finish after 5,377 to 5,501
  video frames on EASY, 4,548 to 4,616 on DEFAULT, 4,371 to 4,476 on HARD. In one race alone the traffic's chance can
  hide the difference between DEFAULT and HARD. In a drag the cartridge's HARD is slower than its DEFAULT; EXTRAS's is
  faster by a fifth, as in the circuits. The makers' editor gives its own to its race.
- **The second engine.** The cartridge means to choose it: its race opening tests the engine's level of the player's
  car. But the car's parts are not filled in yet, the test reads through a null pointer and never passes, and both
  values of the table are 20 besides. The garage's parts are added up instead.
- **A sound for a purchase.** Where the game asks for the event 0, it fits a look or a part; a car is sold elsewhere,
  and the save that follows starts the sound driver again. So the sound is played after that save. It is not the box's
  own chime either: that one plays at the same moment, on the same channel.
- **Eleven rows for eight vehicles.** The game takes the kind from the race's frame number, and heavy traffic comes
  every 30 frames: with eight rows, only the even kinds came, or only the odd ones. 11 has no divisor in common with
  30.
- **The random race** draws CATCH UP and shows it nowhere: it is put back to ON there.
- **Everything opened** keeps what the player has. `UnlockAll_Run` puts the distance driven at 500 miles, whatever it
  was, and marks the 80 events as won, after which no event pays: cars at 10 points would be open and out of reach.
  The distance is kept, and the events not yet won pay their 8 points at once (1,023 at most, the save's limit). The
  career stays marked as finished; only DELETE PROFILE undoes it.

**All at once.** Seventeen whole races were played with rain, heavy traffic, HARD, the new sounds and a song, on seven
circuits, three drags, two drifts, three lap knock-outs, a time trial and a free run in the four cities, with pauses,
results, menus and garage between them: no crash, no broken picture, no memory lost. They drew 14.86 race frames a
second against 15.32 on the cartridge, 3 % fewer (the drags lose most, 5 to 8 %); no two drives are the same, so this
is an order of size. The pool of 32 entities is full at times: `Traffic_Spawn` and the pieces thrown accept a refusal,
but a content that needs an entity of its own will have to count on none.

Checks: `scripts/probe_augmented_extras.py` (the menu, the save, keys mashed), `scripts/probe_augmented_races.py`,
`scripts/probe_augmented_sounds.py`. Limits: a race's own menu still says LIGHT while EXTRAS's traffic is heavy; a
song chosen stays in the save when the cartridge reads it, and no menu there changes it. An event run again after
UNLOCK ALL says won or lost and gives nothing, as any event already won (read in `Career_RecordResults`, not played on
this image). Over the link: see the next section and "The dressing of the streets and of the glass".

## The new races, the map and the echo

Four contents made as the quick wins were: a prototype (batch 691), a new writing, then four checkers whose task was
to find them wrong on the merged image. The faults that they found are corrected; the last list tells them.

**SPRINT** (`augmented/sprint.c`) is the seventh row of RACE TYPE: from one place to another, once, against three
opponents. Twelve tracks, both ways: the four drag roads from end to end, and eight circuits whose grid is moved to
about half a lap before the line (the table `sStarts`; `--check starts` searches for the places again). Each track
opens with its own gate. The settings are the way, the traffic and CATCH UP. The display has no lap and no best time,
and no record is kept: the save has no bytes left for one. The cartridge's mode lacked more than a row: its opponents
stayed at half throttle, `CustomRace_Run` never set its number of settings, and there was no display.

**The editor's own race** (`augmented/editor.c`). START in TUNING MENU runs the race that the eighteen fields
describe: any of the 80 events as the career runs it, or changed (type, track, way, opponents, traffic, place on the
line, time limit, drift multiplier). L and R go ten events further. It is a race outside the career: nothing is won,
paid or opened. The game's own race opening does the work, with `careerRace` at 0; the race is known by the screen
that it was started from, so the fields rule no other. An event made into another type has four laps at most, as a
custom race.

**STREET MAP** (`augmented/map.c`): a box of 48 by 48 pixels in the corner, heading up: the streets, the race's path,
the finish, the opponents and the player. The makers' own routine draws every sector of the city and takes a race to a
quarter of its speed; this one starts from the sectors under the path that show, and goes through their open sides.
What draws is copied on the stack, to run in the console's fast memory.

**TUNNEL ECHO** (`augmented/echo.c`): under a roof, the effects come back once, 84 ms later, at three eighths. The
driver has an echo that nothing switches on, but it would repeat the music too, and it clicks every 704 samples; this
one is new, and keeps its line in free bytes of the driver's block. The sum is limited, which the driver never does.

| Checked on mGBA | Result |
|---|---|
| Sprint | the 12 tracks both ways, driven to the results, then again with the player's car left on the line: 48 races, every car home |
| Sprint, turned round at the start | on the 8 circuits, both ways: the line met from behind ends nothing (on City Hall reversed a wall closes the way back) |
| Editor | the 80 events start as the career's tables say; each type made into each other |
| Map | the cars, the random numbers and the picture outside the box unchanged; 4 to 5 % of the frames, the clock held (four tracks); 1,012 bytes of stack left at the lowest |
| Echo | about 4 % of the frames under a roof, next to none in the open; loudest sum 85 of 127 |
| Everything on | 12 whole races and the same 12 with everything off: no fault, the memory given back each time, about 8 % fewer frames |
| Two linked consoles | a circuit and a drag, one console with everything on, the other with nothing: 838 race frames, no car apart (before the corrections below; those that act over the link are told in "The slips put right"); again with SURVIVAL and STREET PROPS, on both or on one, over a lap and over four |

What the checkers found, and what is done now:

- **A sprint could be won backwards.** The game ends one at the first arrival, whatever was driven, and a grid half a
  lap from the line leaves the way back open: 9 of 16 tries won, in 25 to 42 seconds. On a circuit, the line now asks
  for a lap's last stage, as in a circuit's race (`KeepStage`).
- **The editor's rivals never took the other ways round** unless a career race had been run before. The game takes
  that chance from the *last* career race's level (`Car_FollowPath`), in its own custom races too. The editor's race
  now has its event's.
- **A drift of eight laps made into a circuit** ran past the ten minutes at which the game disqualifies.
- **A drift with its points multiplied** wrote no record but counted as a win.
- **The map came at GO,** not with the count-down: a race opens in the phase `RACE_HELD`, not `RACE_COUNTDOWN`.
- **Streets were missing** where their junction with the path was out of the box, about a tenth of them, and appeared
  at once. The map now starts from the race's other ways round too, and costs about 1 % more for it.
- **The probes let three faults by** (a record written, a map without streets, a wrong chain of hooks). They were
  tried on images broken on purpose, and now see them.

Limits. FREEWAY stands twice in the sprint's list, as a drag road and as a circuit. HEAVY traffic is rougher in a
sprint than in a circuit: it comes round the player all along the race, and on City Hall a car can be pushed against a
wall's end, where only backing away gets it out. The place shown can be wrong for two or three seconds near a fork, as
on the cartridge. An event's name too wide for its row is left out. The map shows streets that a wall may close, and
can cover a car that spins. The probes do not see a missing dot, a missing finish or a map turned wrongly: those were
looked at. Nobody has listened to the echo ([question Q3]).

## The underground mode, played

The row UNDERGROUND MODE of EXTRAS opens the game that the makers gave up: ten rivals, one above the other, then four
lists of twenty, one for each kind of race (circuit, sprint, drag, drift). A night is one race against the rival just
above, or the one above him: a fee, a purse if it is won, and the two change places. A rival can challenge the player
the next night. The game is won at the head of the four lists, and lost at the sixth defeat in the last place. It is
raced in the career's car, which its CUSTOMIZE CAR takes to the garage.

**What the cartridge had, and what is new.** The rules, the draws, the fees and the pages' routines are the game's own
(`underground_screens.c` and its neighbours, `new_game.c`, `event_prizes.c`). New: the way in and out, the background
and the arrows, five pages that drew nothing (the night's board, the race results, MY INFORMATION, the notice of a
challenge, the race without a fee), the texts that the cartridge has lost, and the save. The texts are written in the
four languages (`underground_texts.c`); nothing says what the makers' were.

**The career is put away.** The mode writes the points, the difficulty, the player's statistics and the records. Those
231 halfwords (`Career_Go`) are copied when it opens, put back when it is left, and exchanged at the garage, where
parts are paid with the career's points, and around every save. So the career's 504 bytes on the chip are the same
before and after a game. The private memory is behind the EXTRAS switches: `Main_Start` now asks for `0x980` bytes for
the context, not `0x790`.

**Its own save.** The mode's state is the 200 bytes that the cartridge already packs at `+0x110` of the context. They
are written after the career's 64 blocks, in two places in turn, with a mark, a number and a sum in a block written
last: a console switched off during a save keeps the game before. This asks for a 64 Kbit chip, where the cartridge's
has 4. The chip is found out at the start: the career's sum is right with the right number of address bits only, and a
chip without a save is tried by writing its last block. On a 4 Kbit chip nothing changes for the career; the mode is
kept while the console is on, and SAVE GAME says so.

**Faults of the cartridge's mode, corrected here**, all read in the sources:

- The track is drawn past the end of the lists, in two copies of the code (six patches).
- `EventSlots_SetUp` clears a bit of the player's name, not the second slot's flag.
- The way and the traffic that a night draws are never given to the race (`Event_SetUpRace`), which takes those of the
  race before.
- A rival's challenge takes its fee even from a player who cannot pay it: the points, unsigned, pass under nothing.
- A race without a fee left before its end is judged on the race before.
- After a victory or a defeat, the state is kept as a game to go on with.
- The first list won leads back to the first page, not to the menu.
- The race is not told how strong its opponents are, nor how the race before ended: both are left over.
- A rival's sprint lasts three laps, with no row to change it.
- The tracks and the settings of a challenge do not show the row under the cursor.
- The results page offers RESTART, NEW EVENT and QUIT, which all lead to the night's board: it has one page now.
- Nine pages show BACK where B does nothing.

| Checked on mGBA (`scripts/probe_augmented_underground.py`) | Result |
|---|---|
| Two whole games | a victory in 161 nights, 40 % of the races lost (62 circuits, 44 sprints, 29 drags, 26 drifts, 40 challenges); a defeat in 6 |
| Each night | the track, way, traffic, opponents and car raced are those drawn; the points move by the fee and the purse; the career's bytes on the chip do not move |
| After the mode | points, statistics, records, difficulty and cars are the career's again |
| A race driven to its end | one of each kind |
| Switched off | at each of the 17 video frames of a save: the new game or the one before; one place damaged, then both |
| The small chip | nothing is written past it; the career kept, the mode until the console is off |
| The garage | the career's points there, the mode's after |
| What was raced before | strength, parts, CATCH UP, the editor and the last race's end written wrong before each night: none is taken |
| Buttons at random | 1,800 a run, three runs: no page to be stuck on, the career as it was |
| Deleted | after a restart, the mode not opened: no game comes back |
| No points | free races won and lost, never under nothing |
| Pages | all looked at, in the four languages |

The other races of these games are cut short: the script writes their results after a second.

**What four checkers found, each followed by a second one that tried to prove it wrong.** All that was confirmed is
corrected:

- After DELETE ALL GAME DATA, done before the mode was opened, the deleted game came back: the erased one was written
  with a lower number than the last kept.
- A race of the mode took the opponents' strength, their parts and CATCH UP from whatever was raced before. After a
  drift of the career, they covered an eighth of their way. It now has the custom race's own values.
- The makers' editor left with Tuning ON stayed in use, and DRAG CONTROLS chosen in the mode stayed for the career.
- The results page showed the way that an earlier race of the career had ended, such as TIMED OUT.
- The night's board named the wrong winner in some of the rivals' own races.

Two more faults came while these were checked. mGBA took the chip for a small one when the mode was never opened, and
would have kept the career alone in its file: a block past the 512 bytes is now read at the start. A wrecked car's
race was lost as it should be, and the probe called it won.

Limits. The balance was not judged by a player ([question Q3]): only four races were driven to their end. No page is
the makers': their layout is lost. The game's end gives nothing but its text. The car shop (13 cars with prices, no
payment, by choice) stays closed, and so does the title page. A game can only be gone on with on the console that has
it. Real chips were not tried ([question Q2]): a flash cartridge that offers 64 Kbit should take the mode's save, the
game's own does not.

## The survival race

SURVIVAL, a row of EXTRAS, makes a survival race of every custom circuit. The nearest opponent within thirty metres
throws fire at the player, every five seconds or so. Four hits are borne, the fifth wrecks the car (FAILED); a lap
done gives the whole health back; otherwise the place counts. No record is kept. The cartridge holds the parts and no
mode, and no text names one: the rules are this build's (`augmented/survival.c`).

| Part | From the cartridge | New |
|---|---|---|
| The throw | `ThrownObject_Spawn`: the object, its 64 of damage, its 32 race frames of life | who throws and when; an aim at the place where the player will be. The cartridge's, `ThrownObject_Throw`, is for the place where it is, which a moving car has left |
| The look | the flame of an exhaust, loaded in every race | drawn larger, in place of a pale light that nobody saw in the rain |
| The impact | the sound, the pieces of smoke | `Survival_RunBurst` in place of `Burst_Run`, which writes outside its memory; an eighth of the speed is lost |
| The health | 256 in every car, `Entity_NoteDamage`, `Entity_TakeDamage` | a bar, a fifth for each hit, on the page above the map's box |
| The end | `Race_EndFor`, whose results say FAILED | the player's state put back first: a car finished has a place; the car stops in its smoke, and can no longer end its lap |

**The go or no-go came first**, with everything of EXTRAS on:

| Threshold, chosen before | Measured |
|---|---|
| a free entity for 90 % of the throws | 71 of 72 in the trial, 97 of 97 in the last races |
| half of the aimed shots hit | 48 of 71 in the trial. The flight was then made four frames longer, so that the player sees the fire come: 43 of 97, by choice |
| at most 3 % fewer race frames | about 1 % (0.9, 0.9, 1.2, 1.3 and none on five tracks), the same race with and without, the clock held |
| the stack's lowest point no lower | 992 bytes left at the least, with SURVIVAL on or off: another path goes deeper |

**What four checkers found**, each on one side of it; all of it is corrected:

- **A wrecked car could win.** For the three seconds before the results it went on at full speed, and the line made of
  it a car that had finished, first at times. It now stops, and ends no lap.
- **A linked circuit's record was not kept** with SURVIVAL on: the link is already left when the results open.
- The view from the car was not given back after a wreck left by QUIT.
- An object thrown on the first frame after a pause flew ten times too fast: that frame has a menu's length.
- The probe let three faults by: it looked at the records after a wreck only, took a hit of twice the damage, and
  wrecked the car far from the line only.

A first setting, a throw every 43 frames, wrecked the pilot in eleven races of twelve. The cartridge's own wait
(`Thrower_Run`'s, 68 frames) is kept.

| Checked on mGBA (`scripts/probe_augmented_survival.py`) | Result |
|---|---|
| Twelve races of two laps, everything on, a pilot that avoids nothing | ten driven to the line, two cars wrecked; 97 objects thrown, 43 hits, 71 seen ahead during three race frames or more; at every race frame the health, the lap's refill, the opponents' health and the bar are as the rules say |
| The fifth hit | FAILED, one loss more; RESTART with the same settings and the whole health; the same 60, 45 and 35 metres before the last line, on four tracks |
| Driven to the line | no record written, though all were made easy to beat |
| Wrecked in the view from the car | the player's choice of the view given back, from the results and from the pause's QUIT |
| The other races with SURVIVAL on: drag, drift, lap knock-out, time trial, free run, sprint, career | 150 race frames each, the clock held: the same pictures, cars and random numbers as with it off, nothing thrown |
| EXTRAS | its row, the seventh of the fourteen; its value kept in the save, the cartridge reading that save |

Limits. How hard the race is for a player who steers away was not tried ([question Q3]).
Opponents take no damage, and nobody throws once the player is far ahead or far behind. A link race has no SURVIVAL:
with it on, on both consoles or on one facing the cartridge, nothing is thrown and the two stay together
(`probe_link_race.py --switches`).

## The dressing: kits, license, credits, grade

Batch 698: four contents of the menus. None runs in a race; one, the car's grade, is a row of EXTRAS. Each was studied
as a prototype, written again, then given to checkers whose task was to find it wrong.

**Performance kits** (`augmented/kits.c`). The texts name three, STREET, PRO and EXTREME, and nothing sells them. They
are the rows 11 to 13 of the garage's PERFORMANCE. A kit fits the 28 packages of its level in one purchase, at the
shop's price, 4 points each. The rules are this build's:

- a package already at that level or above is left as it is and not charged: a kit never makes a car slower;
- the ten prizes of the mini-games are not sold, and their rows do not change;
- a kit is locked while one of the packages it lacks is locked; owned packages are fitted again for nothing;
- the save is written at once: B does not write it on that screen.

**The driver's license** (`augmented/license.c`). A on VIEW PROFILE opens EDIT LICENSE, whose screens the cartridge
holds whole and never opens. There the age is in no save and the town is typed over the player's name. Now:

- the town has the bytes that seem to have been its own, `gUnusedProfileBytes` (`0x03005510`), cleared by
  `Profile_Reset` beside the name and used by nothing;
- the save keeps town and age in six bits that the game writes as 0 and never reads, at the top of the fifteenth byte
  of each car (image `0x40 + 15 * car + 14`): the first eight cars hold a letter each, the next two the age. They are
  under the save's own sum, so a damaged save is refused as before. The save's free block 63 stays free;
- a license that nobody filled in is written as zeros. The cartridge reads such a save and keeps the name; its next
  save loses the town and the age;
- LEFT or RIGHT held runs through the 120 ages: an addition.

**The credits from a race's pause** (`augmented/pause_credits.c`). OPTIONS in the pause showed the row CREDITS and led
to a placeholder. It now shows the main menu's 63 pages, and B or the end gives the options and the race back. Two
patches light the row (`OptionsMenu_Run`, `OptionsMenu_Draw`); DELETE PROFILE stays closed there.

**The car's grade** (`augmented/grade.c`, CAR GRADE in EXTRAS, off at first). Up to four stars in the garage for a car
that the player owns. The rule is that of `Career_GradeCar`, which nothing calls: the level of the best thing fitted,
0 to 3, and 4 once everything is at its highest. Its own fourth star can never come out, and it reads the underground
mode's car alone; the head of the source lists what was corrected. Paint and tint do not count.

**What the checkers found**, corrected:

- The age moved once more after A or B when LEFT was still held: the save and the screen then told two ages.
- After a kit was bought, the list stood for over a second with the old points and no gauge, while the save was
  written. The list is drawn again before the save.
- Three checks of the probes could not fail or were too wide: the stars' "every car" counted turns, a star of the
  wrong number passed with the switch off, and a chip was compared with itself.

| Checked on mGBA | Result |
|---|---|
| A kit against its packages bought one by one on their own screens, three kits, two of them on a car part tuned (`scripts/probe_augmented_kits.py`) | the same profile, save and points; the context differs in the screens' scratch alone |
| A race with the kit, with the packages, with neither | the same parts in the car with the first two |
| Locked, a point short, answered NO, fitted already | nothing changes, nothing is written |
| The license (`scripts/probe_augmented_license.py`): typed, left, saved, read after a restart, by the cartridge, after DELETE PROFILE; saves with codes that mean nothing | as written above; a code out of range is read as an empty town or the age 21 |
| Stars against the rule worked out on the host, the 18 cars, four draws (`scripts/probe_augmented_dressing.py`) | 72 of 72, grades 0 to 4 all met; none with the switch off |
| The credits from the pause of a circuit, a career race, a drag, a drift and a survival race | 63 pages each, the main menu's pictures but for the last line, and the race goes on with its state unchanged |
| Buttons at random on the three screens | no way out of them, no save refused |

Limits. The list of PERFORMANCE is slower with the kits in sight, 11 frames a second for 14, and a very short press is
lost more often there. The stars take a tenth of the garage's frames. A message box covers them in part. One part of
level 3 is enough for three stars: that is the makers' rule. The link's garage was opened in batch 700, without
looking at the grade, which the code keeps off there.

## The dressing of the streets and of the glass

Batch 699: things by the roads of the four cities, a row of EXTRAS, and the three window tints that the texts name.

**Street props** (`augmented/props.c`, STREET PROPS in EXTRAS, off at first). The cartridge holds three street lamps,
a telephone kiosk, a skip and a works vehicle as whole textured models (37 to 42), and a pylon and two telegraph poles
as flat pictures that face the view (999, 1003, 1004). No track places any of them. 94 now stand by the 16 tracks, 3
to 8 a track; a track and its way back share them.

- They are sceneries as the makers' own (`TYPE_SCENERY`): nothing runs them, the renderer calls them when it comes to
  their sector, and they draw no random number.
- Each stands in a sector that no car can reach: a yard open to the road, or past a wall that one can see over. So
  nothing has to stop a car there. The places were found from the cities' plans, then looked at in laps of every
  track, both ways.
- **What the renderer allows.** It has no depth buffer. It paints the sectors from the farthest to the nearest, but
  keeps the things of a near sector for the end, over the whole picture, unless a side forbids it (the flag 0x800,
  which stands before most of the makers' own sceneries). `scripts/prop_rules.py` turns this into three rules on the
  plan: a prop is not lower than the road beside it, no wall that should hide it is under it in that order, and it
  does not hang.
- **Not in the spare records.** The world keeps 32 for the dust of the tyres and the traffic. They look free, and the
  first version put its props in the last ones: a race fills them all, a piece of dust was refused, its random number
  was not drawn, and 305 race frames of 400 were no longer the same. The props now have records of their own after
  those: the entities' block is taken again, larger, as a race opens (`Props_LoadWorld`).
- Off over the link, as the other console may not have them: played, with the switch on for both or for one alone
  (`probe_link_race.py --switches`).

**The window tints** (`augmented/tints.c`). TINTS, in the garage, gives the glass one of the paints' 48 colours.
WINDOW TINT 1 to 3 now follow them, in the four languages: grey glass, each darker than the one before. The paints
have no dark grey of their own. The rules are the shop's for every look: free, once the parts' catalogue has come to
their gate, which is that of the three levels of tints (0, 7 and 36). Not a switch of EXTRAS: a player who fits none
has the cartridge's garage and three more names.

- **The limit.** Paint and tint share the 47 where the list stops (`IS_PAINT`). One byte of `CarMenu_Run` leaves the
  paint alone in that branch; the tint then takes the other fields' branch, which reads its own highest value in
  `sGarageFieldMaxLevels`, a number that nothing read until then.
- **The glass.** `Car_TintWindows` lights two entries of the palette, for the player's car and for the opponents'
  alike: black glass shows on every car of the race, as a colour does on the cartridge.
- **The save.** The six bits of a tint could hold 48 to 50, but the cartridge would then read past its tables: bright
  green glass named HOOD SCOOP 1. So a plain dark colour is written there, and the number of the tint apart, in six
  bits of the fifteenth byte of the cars 10 to 15, next to the license's. A number counts only when it goes with the
  car's colour. With no such tint the save is the cartridge's. The cartridge shows the plain colour, and clears the
  numbers when it saves.

**What the checkers found.** The first table, 120 props, had been looked at in pictures of a car put in place. A
reader who drove past them saw poles planted in the asphalt of a road that is higher than their yard, and a works
vehicle that jumped in front of its parapet as the car came near. The three rules condemn 56 of the 120. A new table
was made with them, 99 props; a second reader ran 80 laps and drags with and without it, and found four more that
looked wrong from an unusual angle or on their kerb. They were taken out, and with them a lamp that was hardly seen.
The checkers also found checks that could not fail: a count of points read at a wrong place, a list of props compared
with the source it came from, a run of random buttons that never saved. All are corrected, and eleven images with a
fault put in on purpose are now all refused.

| Checked on mGBA | Result |
|---|---|
| The places against the cities' plans, without an emulator (`scripts/probe_augmented_props.py --check places`) | 94, each out of the cars' reach, away from the others, on ground that suits it; none against the three rules |
| The same race without the props, then with them, the clock held: every car, every other entity, the random numbers | the same at every race frame, on circuits, drags and drifts, with the survival and the heavy traffic too |
| What they cost | at most 1.7 % of the race frames; 164 bytes of heap each; the stack as before |
| A race, RESTART, QUIT, with the switch on, then off | the props, each in its sector's list with its model, or none; the heap as it was in the menu |
| The tints' list both ways and against its ends; the 18 cars with each (`scripts/probe_augmented_tints.py`) | 0 to 50 in order; grey glass for the three alone, 72 cars and tints of 72. The paints still stop at 47 |
| TINTS and PAINTS on both images, colour by colour | the same pictures, but for the arrow after the 48th colour, 80 points |
| Each tint one step under its gate, then at it; NO and B | refused, then fitted, and no point taken; nothing changes otherwise |
| The save: written, read after a restart and by the cartridge, with numbers that mean nothing, beside a license | as worked out on the host, to the byte |
| A circuit and a drag with each tint, RESTART, QUIT | the colour worked out from the car's heading and the game's sines all along; black while the screen is; the tint kept |
| Two linked consoles on this image, tints 49 and 48 on their current car 3, a race to its end and back to the menus (`scripts/probe_augmented_tint_link.py`) | each lights both cars with its current car's tint; 434 race frames compared, no car apart; the tints, the points and the car 3 kept, in memory and in the save files |
| This image linked to the original cartridge, as the first console (tint 50 against colour 24), then as the second (49) | 492 and 457 race frames, no car apart; this image shows and saves its car 3, the cartridge its car 6 |

**Over the link** (batches 700 and 701). No tint is sent: a player's setup record has a field for the paint alone,
always sent as 0. Each console lights both cars with one tint of its own profile, so two players do not see the same
glass on the same car, and the other player's cartridge needs to know nothing of the three. The link's garage has the
first colour, as on the cartridge.

Which tint was a surprise of the makers' code. A linked race needs none of the player's cars, so the link's garage
makes car 6 the current one (`Garage_Open`, `FIRST_CAR`), and that stays until the main menu gives the player's back.
In between, on the cartridge, the race lights the glass with car 6's tint (`race_open.c`), and the results write the
save with car 6 as the current car (`Save_PackHeader` takes `gCurrentCar`): the next start of the game is on that car.
Batch 700 saw both, on the two images.

`augmented/link_car.c` puts both right (batch 701). The context keeps the player's car (`savedCurrentCar`, which only
the garage out of a link, a loaded save and a new profile write). The race's tint is read from it once the race is
open, and `gCurrentCar` is given it back just before the results save. During the race `gCurrentCar` stays 6, as on
the cartridge, and nothing that the race works out reads either value: two palette entries and five bits of the save
change. There is no switch, as it is a fault put right. A save in which a cartridge has already put car 6 stays so.

The probe puts the tint on the car awaited alone. Its first version gave every car the same tint, and so could not see
whose it was; its readers found it, with checks that could not fail. It refuses six images: light that does not turn,
a tint left in the link's garage, the build before the correction, the tint alone put right, the save alone put right,
and results that write no save.

Limits. In the rain a race with the props is not the same frame by frame as one without: the drops draw random numbers
by the video frames, so whatever makes a picture longer to draw changes the race. Some props are seen on one way only.
A lamp's mast is less than a pixel wide from afar and goes missing in some frames, as the makers' own do; a flat pole
that leaves by the right border leaves two columns of pixels on the left one for a frame, a fault of the cartridge's
drawing that its own flat sceneries show too. The branches off a track's main path were not driven. Grades 2 and 3 are
plain to tell apart on an emulator; nobody saw them on a console's screen ([question Q2]).

## The slips put right

Batches 709 to 711. Batch 708 had found four slips of the game's in linked races, and one in every race. All are put
right here, always, without a switch: they are faults, and no player would choose them.

| On the cartridge | Here |
|---|---|
| FASTEST SPEED can fall: kept in miles an hour, read back as kilometres an hour, so a race past 62 % of it writes its own | one word of `PlayerCar_SetUp`: it is read back as it was kept, and only a faster car raises it |
| Over the link, one count of the frames in the air for two cars: landings are silent, jumps are not kept | each car has its own count (`LinkRace_RunPhysics`) |
| Over the link, the other player's car feeds FASTEST SPEED, NITROUS USED, RUBBER BURNT and BEST JUMP | the player's car alone (`LinkRace_RunCar`). The collisions stay as they were |
| In a linked drag, each console heats the engines by the length of its own frames, and waits by it before the results: an engine blows on one alone, and one player loses their results | one step for both consoles, 1,060 ticks, the mean of the cartridge's own on the four roads (`LinkRace_HeatEngine`, `LinkRace_DrawDisplay`) |
| The time limits are looked at by the routines that draw the clock: with the race display off, a time trial and a drift are never timed out, and no race is ended at ten minutes, alone or over the link | the race's own clock routine runs all the same, on figures that nobody draws (`RaceClock_SetUpMode`): the same phase, wait and message |

**What must not change.** The other console may be the cartridge, and works both cars out for itself. A drag's
steering reads the shared count of the air (`Car_SteerToLane`): with a count of its own there, a car would turn on one
console and not on the other. So the game's variable goes on holding what the cartridge's holds, and a car's own count
is in a halfword of its state that nothing reads (`unusedZero`, `+0xDA`).

**Two augmented consoles or one.** The jumps, the statistics and the speed are right on each augmented console,
whatever faces it. The engines need both: facing a cartridge, each still heats by its own step, and one can blow
alone.

**The limits are the game's own routines, not a copy.** They are called where the display's set-up would call them:
before the messages' step, and inside the sprint's set-up, which passes for a circuit. The time trial of the makers'
editor has its own clock (`Editor_SetTimeLeft`), which is called for it. What a player gained by hiding the display was
real: on the cartridge, the career's first time trial, five minutes long, its clock moved on past them and the car
driven to its line, is won in 8:47 and pays its 8 points.

The heat alone was not enough. With it, both engines blew on the same frame, and one console still went to the main
menu: the wait for the results goes by the same clock, four frames shorter on one, and the first to leave closes the
session.

| Checked on mGBA | Result |
|---|---|
| Two linked consoles, a circuit and the four drag roads, then a circuit with nitrous held (`scripts/probe_link_race.py`) | no car apart; every landing of the player's car heard and kept (on the cartridge none of ten in the drags); the statistics the player's own at every frame; the engines' heat the same on both and the one worked out with 1,060 |
| The same against the cartridge, a circuit and a drag | no car apart, and the shared count of the air the same on both |
| Engines blown on purpose: one player's, the other's, both (`--drag --spare never:never`) | the same frame on both, and the results on both. With the wait left as it was, one console goes to the main menu: the check refuses that image |
| The clocks moved on to 9:43 (`--clock 35000`), the display off on one console, on both, on none; a circuit and a drag | each player disqualified within 6 video frames of ten minutes, the message launched and shown in that race frame and the wait begun in it, as the clock's routine does with the display on; both consoles at their main menu. Two cartridges with both displays off race on, 859 frames past the limit, to the line |
| The limits of a race alone, the clock moved on to a second before them (`scripts/probe_augmented_clock.py`): the six types of the custom race, the sprint, a circuit, a drag and a time trial of the career, a time trial and a drift of the editor | lost within a race frame of the limit, with its message and its wait, and then the same screen, wins and losses with the display on and off. The cartridge does so with the display on, and runs on with it off |
| The career's first time trial driven to its line past its limit, the display off (`--finish`) | timed out, a loss, nothing paid; on the cartridge a win and 8 points |
| The linked race against the cartridge, the display off | the augmented console holds its player to the limit; the cartridge's player, display off, runs on until the session closes |
| A race run three times from a FASTEST SPEED of 1, above what the car reaches, below it (`scripts/probe_augmented_races.py --check fastest`), a circuit and a drag | never lower; the cartridge takes 148 down to 128 |

Limits. A speed that a cartridge has already lowered stays so. What two consoles measure on a real cable is not known
([question Q2]): the constant is the emulator's. The ten minutes are each console's own clock, as on the cartridge: a
few video frames apart. With the display off nothing warns that the time runs out: only the message of the end is
shown. The clocks were moved on; no race of ten minutes was played whole.

## The rain, switched on

The game keeps `Rain_Scatter` and `Rain_Move`, and the memory of 32 drops. Three things stop it: nothing calls them
nor sets `gRaining`; the drops are the effects 12 to 43 of a list that now has 32; and their picture's tile holds
something else (the smoke is loaded over it). `augmented/rain.c` makes a race's list 64 long, draws a new drop (the
original picture is not known) in tile 326, which no race display uses, and calls the two routines from the race's
opening and its frame. How the drops start, fall and hide under a roof is the game's own.

Checked by `scripts/probe_augmented_rain.py`, six races on mGBA (four circuits, one of them reversed, a drag, a
drift): up to 32 drops on the screen, about 28 in the open; none on the pause page or after the race; back once the
race goes on. One race went under a roof: no drop in 31 readings there. Over 1,500 video frames each, the six races
drew 2.5 % fewer frames than the same six on the cartridge, but no two drives are the same: an order of size.

Hidden drops stay in use, above the screen. The first version set their entries free in the pause: with more than 12
other effects (the wheels spinning at the start), the smoke and the lamps took them, and red dots fell with the rain
until the end. The probe now makes a pause at that moment, and reads each drop's entry.

Limits: the rain draws from the game's random numbers, so opponents and traffic do not do what they would in the dry.
It does not wet the road: the cars hold as before. The switch is OFF, LIGHT, HEAVY or RANDOM (dry, light or heavy,
drawn for each race); off, no random number is drawn. A race over the link is kept dry; the two linked races run with
everything on that this build then had did not part. On `archway_reversed` and `citys_edge` the grid stands just
outside a tunnel that already fills the view: drops cross its roof for the first second. The game asks only whether
the car's own sector has a ceiling.

## The inventory

*State*: whole (only an entry is missing), nearly whole, partial, remains (a name or a trace). *Work*: small, medium
or large, for a finished feature. *Worth*: what a player gains.

### The makers' event editor and the race's settings

| Content | State | What switches it on | Still to write, and traps | Work | Worth |
|---|---|---|---|---|---|
| The editor in the main menu (TUNING MENU) | nearly whole, seen; **reached from EXTRAS** | `0x0811E39C` `1C3B` to `2301`, `0x0811E5AE` `D009` to `46C0`. Not `0x0811E332`: that register is also the 0 of two other variables | in the cartridge, three of the 18 fields act (Tuning, Traffic, Difficulty); here all but two, the event's gate and its reward, which are told only | small | high |
| A race started from the editor, any of the 80 events | **done**, in TUNING MENU | a new screen in `sScreenRunners`: START sets the event up as the career does, with `careerRace` at 0 | the editor counts for its own races only: otherwise it overrules the career's | small | high |
| HEAVY traffic, eight vehicles | **done**, in EXTRAS | the fourth row of `sTrafficLevels`; `Settings_Apply`'s literal at `0x08127588` to `gTrafficLevel`; the editor's field, its maximum at `0x0878D2C9` from 2 to 3 and its first word at `0x0878D2CC` from 449 to 448 | the editor's Traffic then rules every solo race, and starts at none; its cost in time; drifts and link races stay without traffic | small | medium |
| Place on the starting line | **done**, in the editor's race | hooks that exchange the player's place with an opponent's | `Car_SetUpEntity` reads an opponent's place again from the track's list, by its number | small | low |
| DIFFICULTY | **done**, in EXTRAS | a wrapper of `CustomRace_Run` adds the row, which the original already understands (`KIND_DIFFICULTY`) | in a drag HARD is slower than DEFAULT: `sDragCatchUpScales` to correct; no effect in a lap knock-out | small | high |
| CATCH UP, a row that is shown and does nothing | **done**, in the custom race | a wrapper of `CatchUp_ScaleSpeed` (one call, `0x081050E8`) | the quick race draws the option at random: ignore it there | small | high |
| WEATHER | **done** for the rain, in EXTRAS | `EXTRA_RAIN`; the two routines above | a row in the custom race as well, if wanted; the snow has a word and no code | small | high |

### Race modes and closed screens

| Content | State | What switches it on | Still to write, and traps | Work | Worth |
|---|---|---|---|---|---|
| Sprint, a seventh race mode | **done**, in RACE TYPE | a row in RACE TYPE; the display's and the results' tables for mode 1; the finish test at `0x0812D494`; tracks in `sTrackMenus[1]` | no record of its own: the save is full; the underground mode draws its sprints from the same list | medium | high |
| EDIT LICENSE: name, age, home town | **done**, from VIEW PROFILE | VIEW PROFILE's A sent to screen 26 | see "The dressing"; the save's free block 63 is still free | small, medium with the town | medium |
| The choice after an event | nearly whole, seen | `0x0810B6D0`, 0x11 to 0x13 | it repeats the results' menu; RESTART after a detour by the menus can start another event | small | low |
| The credits from the pause | **done** | two patches of the options' last row, one routine for the page | see "The dressing" | small | low |
| `SCREEN_RACE_PAUSE`, `STATE_UNUSED_5`, the garage's panel 2 | remains, seen | writing their number | a cursor over nothing, a car that turns without a way out, the garage without its texts: the last could be a photo view | small to medium | low |
| `STATE_EMPTY`, the link modes 8 to 12, the first menus' tables | nothing left | | `STATE_EMPTY` is a free place in the table of states | | none |

### The underground mode

A whole abandoned game: ten rivals, then four lists of twenty, fees, purses, nights. **Done** in batch 695 but for the
last two lines, and played to both of its ends (see "The underground mode, played" above). What the prototype of batch
691 had found:

| Part | State | What it takes | Work |
|---|---|---|---|
| The way in | nearly whole, seen | a menu row that closes the screen, resets the stack and sets state 17; a new game without the name entry, which resets the console | small |
| Its pages | nearly whole, seen | the background is noise and one copy gives the picture back; the menu asks for the wrong texts (seven right ones exist); the arrows are brown squares | small |
| The night: rival, fee, race, purse | nearly whole, seen on a circuit | the draw of the track goes past the lists, in **two** copies of the code: `0x0811513A`, `3E`, `42` and `0x081152C6`, `CA`, `CE`; `EventSlots_SetUp` clears a bit of the player's name (`0x08113300`) | small |
| Empty pages: the board of challenges, the results, my information, a notice, the free race | partial, three seen | new drawers: the data is there, the layout is not | medium |
| Texts of the story, of the rivals and of the ends | remains | to be written in four languages | medium |
| The career kept apart | nothing | points, difficulty, car 14, but also the player's **statistics and records**, which a race of the mode writes into the career | medium |
| Saving it | partial, seen | a 64 Kbit save chip in place of 4 Kbit, blocks 64 to 89. An emulator reads both ways; a console's cartridge does not | medium |
| Its car shop | remains, dialogs seen | prices for 13 cars, names, the payment; conflicts with racing in the career's car | large |
| The rivals' challenge odds, the recorded bits, the title page | whole or remains | an option; a store that is never saved; to leave out | small |

### What happens in a race

| Content | State | What switches it on | Still to write, and traps | Work | Worth |
|---|---|---|---|---|---|
| A map in a corner | **done**, in EXTRAS | a new drawer, hooked at the race's `Hud_SetUpMode` (`0x081022B6`) | `Map_DrawNode` as it is draws all 396 nodes and takes a race from 14 frames a second to 4 | small | high |
| Objects thrown at a car | **done**, in EXTRAS | `ThrownObject_Spawn` with a new aim; sprite kind 3 to 2 at `0x0812F8B4` | `Burst_Run` **writes outside its memory**: replace it. A hit pushes nothing until it is added to the car's body. Few free entities: limit the shots | medium | high |
| Health | **done**, in EXTRAS | `Entity_TakeDamage` each frame, for a survival race | below 0 the player is a *winner*: put the state back, then `Race_EndFor`, which gives FAILED. A gauge, and what a wrecked opponent does | medium | high |
| Everything opened at once | **done**, in EXTRAS | `UnlockAll_Run` on L+R+SELECT in the main menu | it marks the career as finished and the next save keeps it: ask first | small | high |
| The car's grade | **done**, in EXTRAS | `Career_GradeCar` for the current car, shown as stars | it reads the underground mode's car, and its best mark, 4, can never come out: nine slots are counted and ten wanted | small | medium |
| Results shared over the link | partial, read | a protocol: as it is, the first to finish ends the other's race | two linked consoles | medium to large | low |
| Turned boxes, older traffic, the fixed time, `Quad_GetNormal` | remains, run | | the game has better | | none |
| The displays of a time trial and of a free run; the older displays (sprite groups 5 and 6) | duplicates and remains, read | | the same as those in use, or less | | none |
| Sprint, drift and lap knock-out over the link | partial, read | rows in MULTIPLAYER's race types | the results' exchange and what the two consoles agree on; two linked consoles | large | medium |
| Named only by a text: a handicap, the opponents' skill, a view that turns round the car, an engine timing, several saved games, a body kit | nothing left but the text | | to be written whole | large | |

### Sounds

| Content | State | What switches it on | Still to write, and traps | Work | Worth |
|---|---|---|---|---|---|
| JUKE BOX: the race's song | **done**, in EXTRAS | a row in the AUDIO screen, `raceMusic`, already saved | in the pause, B must give `exitMusic` back as well; draw the skipped random number in a link race | small | high |
| SFX TEST | **done**, in EXTRAS | a second row there: 26 effects, 9, 12, 21 and 28 with them | silence the looping ones on the way out | small | medium |
| A second engine, effects 21 and 28 | **done**, in EXTRAS | `engineSound` at the end of the race's opening | the game's own test of a tuned engine reads the car before it is filled in and never passes: changing `otherEngineSound` alone does nothing | small | high |
| The count-down's beeps | **done**, in EXTRAS | its three calls to a new function: effect 14 on channel 3, higher at the start | not channel 0: the tyres silence it at every frame | small | high |
| A sound for a purchase | **done**, in EXTRAS | the calls at `0x0812050A` and `0x0812190A`, and `Garage_Run`'s two saves for a car | event 14 there cannot be told from the message box's own chime | small | medium |
| An echo in tunnels | **done**, in EXTRAS | a new mix after the effects, when the game says there is a roof and a race runs | the roof's flag stays set in the pause and in the menus; `Echo_Mix` itself clicks | small | high |
| The second player of music | whole, driver seen | a jingle, or a pause that gives the song back where it was | a timer to end it; no short jingle exists | medium | medium |
| A push's sound, effect 17 | an empty sound in its place | | a sound to choose | small | low |
| Effects 9 and 12, instruments 29, 30, 80 and 84 | whole | a use to choose: what they were for is not known | | small | low |

### Models, pictures and parts

| Content | State | What switches it on | Still to write, and traps | Work | Worth |
|---|---|---|---|---|---|
| An SUV in the traffic (model 36) | **done**, in EXTRAS | an eighth row, `{751, 37}` as two halfwords, in `sTrafficVehicleModels` moved to the free end (literal `0x08119B60`, count at `0x08119320`) | nothing to draw | small | high |
| A low vehicle (model 28) | partial, seen | the same, in another vehicle's picture (748) | its own picture is lost | small | medium |
| Three street lamps, a kiosk, a skip, a works vehicle (37 to 42) | **done**, in EXTRAS | records of type 40 after the spare ones, mesh = model + 1, picture 932 | cars would go through them: they stand where no car can come | medium | high |
| Three flat pictures: a pylon, two telegraph poles (999, 1003, 1004) | **done**, with them | the same, mesh 0 | see "The dressing of the streets and of the glass" | small | low |
| A skyscraper, a fountain (63, 66); the menus' flat square (76) in a street | partial, seen | the same, in the clock tower's picture (936) | their own pictures | medium | medium |
| Three window tints | **done**, in TINTS | values 48 to 50 of the tint | the limit of 47 is shared with the paint; the save cannot hold them as such | medium | medium |
| The player's car after a linked race | **done**, always | two calls: the race's tint, the results' save | a fault of the cartridge, found while the tints were tried | small | medium |
| The slips of the records, the jumps, the linked drags and the time limits | **done**, always | one word and six calls | the shared count of the air must stay the cartridge's: a drag's steering reads it | small | medium |
| Performance kits: street, pro, extreme | **done**, in PERFORMANCE | a row that fits a whole level at once | 28 of the 38 fields only: the last of each group is a mini-game's prize, saved on one bit | medium | high |
| Rims 19 and 20, vinyls 43 to 55, roof scoops 7 to 9 | remains, seen wrong | | the names exist, the pictures do not: with the limits raised, a rim is missing and other parts show in their place. New art for 18 cars | large | medium |
| A third font (picture 66), other drawings of the mini-games | partial, read | a drawer of its own | its table of letters, its colours | medium | low |
| Eight small menu pictures (0, 15, 16, 21, 33, 69, 71, 106) | whole, read | | no use worth the work | | none |
| Race pictures 2, 3, 4 and 115 | nothing left | | | | none |

## Architecture of the augmented build

1. **One menu: EXTRAS** (made, see above). Three contents wanted the main menu's seventh row: the underground mode is
   a row of EXTRAS too. Six rows fit on the screen; the list scrolls.
2. **Switches in the save** (made): five bytes, ten switches of four bits, of which nine are taken.
3. **One owner for each shared place.** One wrapper of the custom race's screen for DIFFICULTY, WEATHER and the
   sprint; one function at `0x081022B6` for the map, the objects and the health; one structure for the private memory,
   after the context (`struct Extras`, `0x788` to `0x78F`, full, then `struct Underground` and `struct Survival`, ten
   bytes, up to `0x980`, which `Main_Start` now asks for).
4. **What a feature may change**: a call, a word of a table, bytes, a whole function (a relay in its place).
5. **Over the link,** each console works both cars out and takes only the other's keys. Drawing and sound may differ;
   whatever moves a car or draws a random number must be off, or the two races part without a word.
6. **Room.** Heap: 88,092 bytes free at the worst of 30 tracks. IWRAM: 2 KB from `0x03006B90`, of which the stack
   leaves about 1 KB with the map on. Sprites in a race: the rain takes 115 to 84, and 49 to 63 are free. Tiles: 327
   to 413 and 418 to 429.
7. **Time.** A race waits for nothing: it draws as fast as it can, 12 to 20 frames a second on mGBA. Every addition is
   paid for. Measure them all on at once, not one by one.

## Order of work

| Step | Contents | Why there | Done when |
|---|---|---|---|
| 0. **Done** | the builder, the rain | | six races checked |
| 1. The frame. **Done** | EXTRAS, the switches in the save, the rain behind its switch, the editor; tables in the builder | everything else hangs on it | switches kept after a restart; all off, a race draws the cartridge's own frames |
| 2. Quick wins. **Done** | second engine, count-down, purchase, juke box and sound test, DIFFICULTY and CATCH UP, SUV and heavy traffic, everything opened | small, seen working | each with its probe, and all at once for the time |
| 3. Races. **Done** | sprint, the editor's own race, the corner map, the echo in tunnels | high worth, new code in the race | a sprint raced to its results on every track offered |
| 4. The underground mode. **Done** | its way in and pages, the career kept apart, then its save, then its texts | the largest content; needs 1 | a game to the victory and one to the defeat, the career's save unchanged |
| 5. Survival, in a small form. **Done** | a measured go or no-go, then the objects thrown, health, a bar | the last content of high worth in a race | the fifth hit gives FAILED, every other race unchanged; see "The survival race" |
| 6. Dressing. **Done** | what the cartridge holds: performance kits, the license, credits from the pause, the car's grade; then street props and tints | little cost in a race | each seen in the game; props in each city |
| Possible, not planned | the second player of music; a weather row in the custom race | a use to choose; EXTRAS has it already | |
| Left out | parts without pictures, turned boxes, empty screens, older displays; sprint, drift and lap knock-out over the link | no art, or the game has better; for the link, a large work that asks for this build on both consoles | |

Every step is done. Two things need a player: a few nights of the underground mode and a few survival races, to judge
their balance ([question Q3]).

The two choices that were not technical are made: the mode's save takes a 64 Kbit chip when there is one and leaves a
small one as it was; the lost texts are written anew.

[question Q2]: ../STATUS.md#open-questions
[question Q3]: ../STATUS.md#open-questions
