# Status — Need for Speed - Underground 2

Where the project stands, and nothing else: what was tried, refuted or said before is in the
[log](docs/NFSU2_DECOMPILATION.md) and in the [specs](specs/).

## Identity

| Field | Value |
|---|---|
| Internal title | `NFSUG2` |
| Game code | `BNFE` |
| Revision | 0 |
| Size (bytes) | 8388608 |
| SHA-256 | `cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded` |

## Coverage

The states go from "not started" to `validated`: compared with the game itself. "The game" below is the game running
on mGBA; no console was used. The scripts `probe_…` run it, and stay in the working folder: the published repository
does not have them.

| Category | State | Count or scope | Evidence |
|---|---|---|---|
| models | `validated` | 78 objects, 4,594 triangles, as OBJ files that give the cartridge's bytes back and as GLB files, 75 of them textured. The game's own renderer drew each of the 2,501 polygons from its two sides and each model from eight, no pixel apart from the page made with the OBJ files; the 130 pictures of the GLB files are the game's, and a race in each city and two walks to the garage, 65 pages, are drawn with the files. Triangles hold a quad nearly: 21 quads that cross themselves, four polygons without an inside and the order of drawing (0.9 % of the pixels) are said apart. 28, 63 and 66 have no picture; seven models that the game never draws wear one chosen by looking. | [model spec §8ff](specs/NFSU2_MODEL_FORMAT.md), `scripts/probe_model_files.py` |
| textures | `validated` | 1,009 pictures of the asset directory, 194 of the cities, 5 of the garage, as PNG files that give the cartridge's bytes back, and the 18 car atlases in colour. Each was drawn by the game's own routines and is the file, no pixel apart, in numbers and in the colours of a city that shows it, or of the garage; the five bands of colours are compared as bytes. A race in each city shows the files' palette and, on 12 pages each, their pictures stored in rows. Counted apart: the pixels that the game does not draw, 9,993 that the cartridge does not hold, at the ends of packed pictures, and the two entries that the window tint writes. | [texture spec §7](specs/NFSU2_TEXTURE_FORMAT.md), `scripts/probe_texture_files.py` |
| sprites-2d | `validated` | 381 screen pictures, 72 vinyl images, 19 rims and the title film's nine frames, as PNG files. Each was drawn by the game's own routines and is the file, no pixel apart, but for three 2 × 2 placeholders that nothing draws. In walks of the menus and in eight races, 6,373 pages and 372,162 sprites are the files' too. 333 of the screen pictures wear the palette the game gives them; the other 48 wear one the export chose, 41 because nothing names them and 7 by design: their numbers are compared, not their colours. | [model spec §8fe](specs/NFSU2_MODEL_FORMAT.md), `scripts/probe_picture_files.py` |
| audio-samples | `validated` | 88 instrument samples and 30 effects (26 hold a sound) as WAV files that give the cartridge's bytes back. What the game mixes, worked out with the files' samples and tables, is its buffer byte for byte: every sample of the 118 files at its full eight bits (990,811), each of the 26 effects as the game starts it, and ten races whole with their music (20,153,936 bytes, 5,890,520 of them not zero). What a console makes of that buffer is question Q2. | [audio spec §107](specs/NFSU2_AUDIO.md), `scripts/probe_sample_mix.py` |
| music | `validated` | Nine modules as text that gives the cartridge's bytes back, and as nine WAV files whose samples are the bytes of the game's mix buffer at the menus' volume: each module played through and 100 video frames more, 6,980,160 bytes, none apart; the title's own music too. What a console makes of that buffer is question Q2. | [audio spec §106](specs/NFSU2_AUDIO.md), `scripts/probe_music_mix.py` |
| engine-code | `validated` | The sources rebuild the whole cartridge, SHA-256 identical, so every routine is compared byte for byte with the native one: 1,517 functions, 1,499 of them in C or in the assembly their authors wrote, 18 kept in commented assembly; every table and every picture from source too. | [engine page](docs/NFSU2_ENGINE.md), [function index](docs/NFSU2_FUNCTION_INDEX.md), `scripts/map_code.py` in the [README](README.md) |
| saves | `validated` | The 512 bytes of the 4 Kbit EEPROM, as `.sav` files written from a readable JSON file and read back into one. Compared with what the game saves over them: 200 profiles, no byte apart, each of the 3,765 bits that the game's own values set seen at 0 and at 1; the new profile's file in the four languages too. 163 files saved on six walks of the menus come back the same through the readable form; 48 made saves open the garage, 48 a race. | [the save](docs/NFSU2_ENGINE.md#the-save), [save spec §9](specs/NFSU2_SAVE_FORMAT.md), `scripts/save_file.py`, `scripts/probe_save_file.py` |
| world-geometry | `validated` | Five scenes and 32 tracks, as CSV files that give the cartridge's bytes back and as two GLB maps a scene. The format is proved on 1,558 race pages over 30 tracks, no byte apart. Each of the maps' 4,685 faces is the cartridge's, and was drawn by the game from its two sides: 0.05 % of 25.2 million pixels differ, outlines apart. In a race on each of 30 tracks, whole pages are the map's but for 0.11 % of the pixels, and the scenery stands where the files have it. Counted apart: floors that slope, which the game bends from the eye's place, and what it leaves out because no opening shows it. Rides, animated pictures and the sky are not in the maps. | [the pixels of the track](docs/NFSU2_ENGINE.md), [model spec §8cb, §8cv, §8fd, §8fg](specs/NFSU2_MODEL_FORMAT.md), `scripts/probe_map_files.py` |

## Verified

Each line names the page that has the figures and their limits.

- **The image.** The sources alone give the cartridge back, byte for byte, also from a clean copy of the committed
  files ([engine page](docs/NFSU2_ENGINE.md)).
- **The pictures.** Models of the renderer, written apart from the game, draw the same race, garage and menu pages as
  the game, no byte apart ([engine page, rendering](docs/NFSU2_ENGINE.md#rendering)).
- **The 2D files.** The exported pictures, vinyls, rims and film frames, drawn by the game's own routines and met
  where it uses them ([model spec §8fe](specs/NFSU2_MODEL_FORMAT.md)).
- **The models.** The OBJ and GLB files, polygon by polygon and whole, drawn by the game's own renderer and played in
  races and in the garage ([model spec §8ff](specs/NFSU2_MODEL_FORMAT.md)).
- **The maps.** The GLB files of the cities, face by face against the game's own drawing, then beside a race on each of
  thirty tracks ([model spec §8fg](specs/NFSU2_MODEL_FORMAT.md)).
- **The driving.** Whole races of the 80 career events and of the other modes are worked out from the buttons alone,
  to the finish ([engine page, car physics](docs/NFSU2_ENGINE.md#car-physics-reading)).
- **The sound.** The music as the driver mixes it, byte for byte in the nine modules; the effects' channels; the
  exported WAV files against the mix, alone and in whole races ([audio spec](specs/NFSU2_AUDIO.md)).
- **The save.** Files written here are the game's own, read back and refused as the game does; what the game never
  gives is refused too ([save spec](specs/NFSU2_SAVE_FORMAT.md)).
- **The link.** Two linked emulators: the lobby, races to their end, the pause, the results, the loss of the cable; a
  race's display, messages, view, sounds and statistics are the models'
  ([engine page, the link session](docs/NFSU2_ENGINE.md#the-link-session-multiplayer)).
- **The augmented build.** Each hidden content that it switches on was played by a probe; with everything off, a race
  alone is the cartridge's, but for a record of speed that cannot fall and time limits that hold with the display
  off; four slips of a linked race are put right too ([augmented build](docs/NFSU2_AUGMENTED_BUILD.md)).

## Open questions

This is the only list; other pages write "question Q2" and link here. An answered question leaves the table, and its
number is not used again: the last number given is Q11.

| N | Question | What would settle it |
|---|---|---|
| Q2 | Does a real console run the three images as mGBA does: speed, sound, the link's cable, the 64 Kbit save of the underground mode? | A console, a flash cartridge and a cable: the owner's. |
| Q3 | Are the survival race and the underground mode well balanced, and does the tunnel echo sound right? | A player and an ear, on an emulator: the owner's. |

**What the cartridge cannot tell.** No code reads these, so nothing here can settle them: the pair at `+0x68` of a
placement, the `+0x06` of an opponent, the link record's flags `0x01`, `0x04` and `0x100`, what told entity type 12 from
type 4 and spawn point 90 from 91, what the gaps called `unknown_` in the headers held, the lost pictures of objects 28,
63 and 66, and how the authors wrote the 18 functions kept in assembly.

**Standing choices.** `out/` keeps its name, which one of the checks warns of, because callers hold that path. The
older sections of the specs write ROM offsets without `rom:`. The 18 functions stay in assembly.

## Next experiment

The published repository follows the commits of this one: after each batch, `build_release.py`,
`build_github_wiki.py`, then a commit there. What is left is settled only with the owner, when they choose: Q2 (a real
console) and Q3 (whether the new races are pleasant and fair).

## Last verified

2026-12-26, batch 719. Run on that date:

- `scripts/close_batch.py check`: image identical, every test, the wiki's links, the documents, the catalogue, the
  doctor.
- `python build.py media` in a copy of the published repository: the 434 pictures of the cartridge that the wiki shows
  come back, and its 53 screenshots, published in `wiki/screenshots/`, stay the same bytes.
- The exhibition, served on this machine: its 123 sounds decode and play, a city and a car turn in the viewer, the
  garage opens in both languages, no request fails. The rules of `.htaccess` were not tried on a host.
