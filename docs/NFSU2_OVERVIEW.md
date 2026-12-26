# NFSU2 (GBA): what is known, in one place

What the project has established about *Need for Speed: Underground 2* on the Game Boy Advance, subject by subject, as
it stands today. The evidence is elsewhere: in the sources, in the [engine page](NFSU2_ENGINE.md) for the program, and
in the specs under `specs/`, which are journals. "Model spec §8dq" is a section of one of them. Where this page and
the sources disagree, the sources are right.

What is still open, and how sure each subject is, stands in [STATUS.md](../STATUS.md) alone.

## 1. The cartridge

| Field | Value |
|---|---|
| File | `Need for Speed - Underground 2 (UE) (M4).gba` |
| SHA-256 | `cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded` |
| Size | 8 MiB |
| Code | `BNFE` |
| Languages | English, French, Italian, German |
| Save | 4 Kbit EEPROM, 512 bytes (Nintendo's library `EEPROM_V124`) |
| Developer | Pocketeers, for EA Canada; music by Allister Brimble (from the credits) |

**Every byte comes from the project's sources**, up to the zeros that fill the end; the image they give is the
cartridge's. In order: the start-up code, the sound, the program, the renderer, the pictures, the models, the cities
and the tracks, the title film, the texts, the tables. The [ROM map](NFSU2_ROM_MAP.md) says what lies at an address.

## 2. The program

### Code and memory

- The game is Thumb code, most of it C. The renderer is ARM code, copied from `rom:0x149060` to fast memory and run
  there, with the engine's division, copy and fill ([IWRAM code](NFSU2_IWRAM_CODE.md)).
- The sound's mixer is ARM code too, packed in the cartridge and unpacked to fast memory (audio spec §37 and §47).
- Eighteen functions stay in assembly, each documented beside its C
  ([engine page](NFSU2_ENGINE.md#the-functions-kept-in-assembly)).
- The game's context is a block that `gContext` (`0x030058AC`) points to. Its `+0x412` is the front end's screen; its
  `+0x4C` is a discipline while the player browses, and the race's mode once a race is built.

### Program states

The state byte is `gState` (`0x03006080`), set by `State_Set` (`0x080FDF24`). Two tables give the routine that opens a
state and the one that runs it, `rom:0x786C78` and `rom:0x786CE0` ([state_tables.c](../src/data/state_tables.c)). They
have 26 rows, of which seventeen are filled. The names are in [global.h](../include/global.h).

| State | What it is |
|---|---|
| 0 | the logos |
| 1 | the title |
| 2 | the choice of the language, the first state |
| 3 | the entry of a name, for the underground mode |
| 4 | the front end, from its first screen |
| 5 | nothing sets it |
| 6 | the results of a race |
| 8 | the credits |
| 13 | the garage |
| 14 | empty routines |
| 15 | the race's pause and its options |
| 16, 17 | the dialogs of the underground mode |
| 18 | the legal screen, one copyright line by language |
| 19 | the front end, on a screen asked for |
| 20 | the same, the cursor kept |
| 25 | the title of the underground mode |

- **At the start** the states are 2, 0, 1, 18, then 4.
- **A race is not a state.** It is two phases of the main loop, `MAIN_OPEN_RACE` and `MAIN_RUN_RACE` of `gMainPhase`
  (`0x030059D0`).
- **The underground mode** is a career that its authors left unfinished. Only its own races and dialogs lead to 3, 14,
  16, 17 and 25, so nobody reaches them on the cartridge. State 17 runs one of 21 dialogs (`rom:0x78C0D8`), the one
  that `gDialogToOpen` (`0x030062F8`) asks for. The [augmented build](NFSU2_AUGMENTED_BUILD.md) opens the mode.

### The front end

- **42 screens**, each with its background and its rows in the table at `rom:0x78D014`, and its routine in the one at
  `rom:0x78D8A4`. A screen opens another through `FrontEnd_GoToScreen` (`0x08126944`).
- The front end leaves by an exit code in `gExitCode` (`0x03005950`): 7 for a race, 8 and 9 for the garage, 13 for the
  credits, 5 for state 14. The full list is in [game_state.h](../include/game_state.h).
- The language is `gLanguage` (`0x030057B0`): 0 English, 1 French, 2 Italian, 3 German. The save keeps it in byte
  `0x14F`, bits 3 to 5. `Text_ResolveString` (`0x081079E8`) picks a text by it.

### The title film

A script of 49 commands (`rom:0x78BE48`, 116 bytes) plays the film: where the camera stands, waits, the car's paint
and its windows' tint, the film's frames, the end. `TitleScript_Run` (`0x0810C358`) reads it once a frame. The car
shows paints 8, 16, 33 and 2, then changes in nine steps, each a set of changes to car 2's atlas. The film is shown on
track 21, the stadium's ([title_script.c](../src/data/title_script.c), model spec §8du, §8er, §8es).

### Race modes

The race's mode is `gRaceMode` (`0x030058A0`):

| Mode | Race | Where it is offered |
|---|---|---|
| 0 | circuit | custom and random races, career |
| 1 | sprint | nowhere |
| 2 | drag | custom and random races, career |
| 3 | drift | custom and random races, career |
| 4 | lap knock-out | custom and random races, career |
| 5 | time trial | custom and random races, career |
| 6 | free run | custom and random races |
| 8 | circuit over the link | the link's menu |
| 9 | sprint over the link | nowhere |
| 10 | drag over the link | the link's menu |
| 11 | lap knock-out over the link | nowhere |
| 13 | the menus' world: the garage | the front end |

A random race draws a mode below 7, and draws again when it is a sprint. How a race is set up, driven and ended is in
the engine page: [the driving](NFSU2_ENGINE.md#car-physics-reading), [the
link](NFSU2_ENGINE.md#the-link-session-multiplayer).

## 3. Rendering

- **Bitmap mode 4**, two pages of 240 × 160 with 256 colours: one page is drawn while the other shows, and the frame
  ends by changing them (`Bitmap_ShowPage`).
- **The world is sectors and portals.** A sector is a piece of ground, convex but for 27 of the 1,572. The road is
  its floor. An edge is a wall, or an opening on the next sector. There is no model of the track.
- **From the eye's sector**, `Render_ListBoxes` lists the boxes of the screen through which each sector is seen, and
  `Render_DrawBoxes` draws them, the last one first.
- **A wall** is drawn column by column (`Render_EmitWall`). Across, its picture repeats every 256 units of length, in
  perspective: from one column to the next, the depth's inverse and the place in the picture over the depth go by a
  fixed step. Up, the picture's lines are spread evenly over the wall's height; a wall counts them in 128ths (model
  spec §8cb). A wall's page is a table of lines, then the lines. A side that names a picture is not always a wall: a
  flag makes 681 of them openings, where nothing is drawn (model spec §8fd).
- **A floor and a ceiling** are drawn by the same routine, `Render_DrawFlat`, and both have a picture. A ceiling takes
  its floor's points and their places in the picture; only its height and its picture are its own. The page is plain:
  a texel is at `(v << widthShift) + u`. The perspective is exact every sixteen texels, and straight between them.
- **The sky** is two things. `Sky_DrawBand` draws a band, the city's view of the distance, 240 × 64, which turns with
  the camera. Behind it `Sky_LineInterrupt` changes one colour every two lines, down to line 79, for the gradient.
  Each city has its band and its gradient (texture spec, model spec §8ck to §8cq).
- **The entities** are drawn sector by sector, the farthest first (`Render_DrawEntities`): cars, traffic, landmarks,
  flat pictures. An entity's `+0x36` is its model's number, from 1; `+0x64` is a second model, a car's spoiler;
  `+0x88` the transform it takes from the ground.
- **At a distance.** The code gives a car its simpler model, the one after its own, beyond 512 units, and a flat
  picture beyond 4,096. The flag `0x02` keeps the near model at any distance; the flag `0x40`, which the players' cars
  have in a linked race, keeps the simpler model instead of the picture. The simpler model was seen when a probe took
  the flag away from an opponent (EXP-0010, model spec), not yet in the game left alone.
- **A flat picture** is a card that faces the camera: `field × width >> 9` raw units on each side, and
  `2 × (field × height >> 9)` high (model spec §8cx, §8cy).
- **Scale**: one unit of a model is one raw unit of the world.
- **The texels** are written by five loops: wall, floor and ceiling, model, flat picture, and one for 16-bit pages
  that nothing calls.

Models of this renderer, written apart from the game, give the same pages as the game. Their figures and their limits
are in the [engine page](NFSU2_ENGINE.md#rendering) and in [STATUS.md](../STATUS.md#verified).

## 4. Assets

What is exported of each kind, and how far it was compared with the game, is in the
[coverage table](../STATUS.md#coverage).

### Models

- **78 models**, 4,594 triangles: 36 for the 18 cars (one near, one simpler), 19 spoilers, 8 traffic vehicles, 6
  things of the roadside, 6 landmarks, 3 others. [model_numbers.h](../include/model_numbers.h) names them.
- A model wears one picture; there is no choice by polygon. Four of them, 28, 63, 66 and 76, have no picture in the
  directory of the cars and the scenery; 76, a flat square, is what the menus turn a track's map on (§8ff).
- Ten are never drawn by the game as shipped: 28, 36 to 42, 63 and 66 (model spec §8cr to §8dd). Only a save
  edited by hand, with 21 or 24 as its spoiler, makes the garage ask for 63 or 66 (§8dl). The augmented build puts
  seven of them back in the streets.
- **A polygon is drawn when its first three corners turn counter-clockwise on the screen**, in the order stored, with
  no sort by depth. The GLB files keep that order (§8ff, which refutes §4c).
- Tools: `extract_models.py`, `export_world_objects.py`, `export_spoilers.py`; `game_models.py` writes them as OBJ
  files that can be edited and built again. `probe_model_files.py` holds them all against the game's own drawing.

### The world's pictures

`sWorldAssetDirectory` has **1,009 records**, each an 8-bit picture of the size that it declares, 824 of them packed
([LZSS spec](../specs/NFSU2_LZSS_CODEC.md)). All have an owner but 22, which are empty squares of 2 × 2. The cities
have their own directory: 194 pages of walls, floors, ceilings and skies ([texture
spec](../specs/NFSU2_TEXTURE_FORMAT.md) §3d to §3g). Tools: `extract_assets.py`, `extract_world_textures.py`;
`game_pictures.py` to edit them.

- **A race wears its city's palette**, whole: bank *city* + 1 of the five at `rom:0x659B84`. It writes over the sky's
  entry, the cars' paints, the glass and the player's neon, no other. No race loads bank 0.
- **A wall's page is stored by columns, a floor's by rows.**
- **The PNG files are what the game draws**: `probe_texture_files.py` has its own routines draw each of them, and
  follows a race in each city with them (texture spec §7).

### Cars

- **18 atlases** of 256 × 200, one a car; the cars have thirteen names between them. An atlas shows the car from
  above, and the parts are painted on it (model spec §8dg).
- **Paints**: 48 at `rom:0x1F2338`, 16 colours each. A race copies whole paints: the player's to entries 208 to 223, whose
  first then takes the window tint, and two drawn at random to entries 160 and 176, for the opponents and the traffic.
  The traffic's window panes, and the bus's end wall and roof edge, show the first colour of those two.
- **Neons**: six, at `rom:0x1F2938`. **Window tint**: one colour of paint *n*, darkened by the car's heading and
  written to entries `0xC0` and `0xD0` (`Car_TintWindows`, `0x08100290`).
- **Parts**: `rom:0x77C828` places 3,168 pictures on the atlases: bumpers, skirts, scoops, vinyls. There are 72 images
  of vinyls and liveries, and 19 rims. Cars 0 and 7 wear a livery and take no part; cars 4, 9 and 13 have no body kit
  (customisation spec, model spec §8dz).
- **Opponents**: 18, each with a whole page of its own; its colour is one of the paints, drawn at random among
  seventeen ([opponents.c](../src/data/opponents.c)).
- **From far**, most cars share one picture of 16 × 16.

### Screen pictures

- **381 pictures**: 226 of the menus (`rom:0x150138`) and 155 of the race's display (`rom:0x1E25F8`). A picture is
  stored as sprite tiles, as rows, or as packed rows.
- A menu picture takes the palette of the screen that draws it, one of the sixteen at `rom:0x1DE018`. Most colours are
  sure. The others belong to pictures that nothing names, or that several palettes suit (model spec §8ds to §8eo).
- The PNG files are what the game shows: `probe_picture_files.py` has its own routines draw each of them, and looks
  for every sprite of walks and races among them (model spec §8fe).
- Tools: `export_screen_pictures.py`, `read_picture_sites.py`, `read_run_variables.py`.

### Text

- **861 texts** in five banks at `rom:0x78714C`: their names, then English, French, German and Italian in this order.
  `game_text.py` writes them as a table that can be edited
  ([text and events spec](../specs/NFSU2_TEXT_AND_EVENTS.md) §1).
- **Texts without a name**: twelve opponents, forty nicknames, and the credits in English, French and Italian; German
  is given the English. A line of the credits begins with its style (model spec §8eg, §8em, §8eq).

### Sound

- The driver is **GBAModPlay**, by its own banner: a player of modules in the manner of a tracker, mixed in software.
- **Nine modules**: seven for the races, one for the menus, one for the records. **90 instruments**, 88 with a sample.
  **30 effects**, of which 26 hold a sound.
- `game_sounds.py` writes the modules as text and the samples as WAV files, to edit and build again.
- The [audio spec](../specs/NFSU2_AUDIO.md) reads the mixer, the rates, the rows and the effects. The nine modules
  worked out apart (`music_model.py`, `render_audio.py`) are the game's mix byte for byte.
- The WAV files of the 88 instruments and the 30 effects are too: `probe_sample_mix.py` works out with them what the
  game mixes, each sound by itself and ten races whole (audio spec §107).

### The title film's pictures

Nine sets of changes to car 2's atlas at `rom:0x73C7E8`, exported as pictures and as nine models of the car
(`export_title_demo.py`, model spec §8du).

## 5. The world

- **Four cities**, in a table at `rom:0x786A58`, and the menus' world. Each has its sectors, wall points, pages,
  colours and light table. The [ROM map](NFSU2_ROM_MAP.md#the-world) gives their places.
- **32 tracks**: sixteen circuits, each driven both ways. The table at `rom:0x786618` has two more records: the menus'
  world, and a track without gates.
- **A track** adds to its city what stands on it, the path that opponents follow, and its gates
  ([track_lists.c](../src/data/track_lists.c)). `game_tracks.py` writes all this as tables to edit;
  `extract_track.py` and `export_maps.py` make 3D maps, which `probe_map_files.py` holds against the running game.
- **A floor is seen from above, a ceiling from below, a wall from inside its sector**, but for the walls flagged as
  reversed or two-sided. The arrows of the bends and the scenery belong to a track, not to the city (model spec §8fg).
- **Placements**: type 40 is scenery, 42 and 45 are the places where traffic appears (model spec §8cs, §8db).
- **Traffic**: its levels are at `rom:0x78C190`; seven vehicles with their pictures at `rom:0x78C210`.
- **Events**: the career has 80, 14 bytes each at `rom:0x78D9D4` ([events.c](../src/data/events.c)), in five
  disciplines.

## 6. The save

The game uses 504 of the chip's 512 bytes, in 63 blocks of eight. Every field is named in
[save_parse.c](../src/game/save_parse.c):

| Bytes | Holds |
|---|---|
| `0x000`–`0x040` | the profile: name, points, the 18 cars owned, progress, the player's statistics |
| `0x040`–`0x14E` | the 18 cars, 15 bytes each: their looks and their parts |
| `0x14E`–`0x152` | the settings: volumes, view, language, music, gearbox |
| `0x158`–`0x1EC` | the records of the races |
| `0x1EC`–`0x1F4` | the best scores of the mini-games |
| `0x1F4`–`0x1F8` | the checksum: the sum of the first 500 bytes, plus `0xBADDC0DE` |

Nothing checks the values read back: a save edited to hold a car past the eighteenth never opens the garage (§5l), and
a vinyl past the last can stop it (§9). When the game saves, and what it loses by not saving, is in the [engine
page](NFSU2_ENGINE.md#the-save). Tools: `save_file.py` writes a `.sav` from a readable file and reads one back, equal
to the game's own; `decode_save.py` reads a save, `save_model.py` works one out ([save
spec](../specs/NFSU2_SAVE_FORMAT.md), §9).

## 7. What is exported

The exports are under `assets/`. They are not committed: the commands of the [README](../README.md) make them again
from a cartridge. `assets/README.md` and `assets/index.json` list the sets, `assets/REGISTRE.md` and
`assets/ledger.json` give every asset its state, and `scripts/asset_balance.py` counts what is closed and what is not.
The [wiki](../wiki/index.html) shows them.

Apart from these exports, the `game_*.py` tools write the game's contents as files to edit, and `build_modified.py`
makes an image from them.

## 8. Tools and evidence

- The tools are in `scripts/`; each one's help says what it does.
- The tests are in `tests/`, a file a subject, for `python -m unittest`.
- What is published, the sources with the tools and tests of the build and the exports, is made by
  `scripts/build_release.py`.
- The reports of the emulator runs are in `experiments/`, not committed; a test reads one when it is present. The runs
  use mGBA as a library. No console was used.

## 9. What is left

- The questions still open are in [STATUS.md](../STATUS.md#open-questions). Its last paragraphs say what the cartridge
  cannot tell and which choices stand.
- What the cartridge holds and never shows, from closed screens to sounds, is in
  [contents never asked for](NFSU2_ENGINE.md#contents-never-asked-for). The
  [augmented build](NFSU2_AUGMENTED_BUILD.md) switches on what it can.
- What each step of the work did, and its commands, is in the [log](NFSU2_DECOMPILATION.md).
