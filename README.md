# Need for Speed: Underground 2 (GBA), decompiled

*[Version française](README.fr.md)*

This decompilation was made with GBA dev in mind, to build docs and wiki, and learn from all of the work done in this game so we can make our own homebrews and games with good systems.
You can come say hello on our [Discord server](https://discord.gg/UAmhDExrK8), where we work on improving always further what can be done on GBA using the modern tools, including the help of AI.

The Game Boy Advance game of 2004, written again as readable sources that **rebuild the cartridge byte for byte**.
This repository lets you do three things:

1. **Discover what the developers left hidden in the final game.** A whole unfinished underground mode, their own
   event editor, rain, a sprint race, a vehicle never seen in the traffic, street props, performance kits, a driver's
   license... All of it is documented, and one command builds a version of the game where you can play it.
2. **Make your own version, "modded".** Texts, pictures, cars, tracks, 3D models, music, sounds, the title film,
   prices, physics, difficulty: take them out as ordinary files, change them or put your own content in their place,
   and build your ROM. The code can be changed too, and new code added.
3. **Understand how a 3D game runs on a 16 MHz handheld.** Every function has a name and a role, every structure and
   variable is described, and a [wiki](https://github.com/sparklinghammer/nfsu2-gba/wiki) explains the engine subject
   by subject.

## The hidden contents

The cartridge that was sold still holds screens, modes, objects and sounds that no player could reach.

![Contents that the developers left in the cartridge, played](wiki/screenshots/hidden-content.png)

| Found in the cartridge | What was left | In the augmented build |
|---|---|---|
| **The underground mode** | a game inside the game, unfinished: its rules, its draws, its pages | played from its menu, with rivals and a save of its own |
| **The event editor** | the developers' own tuning menu, eighteen fields | opened, and the race it describes can be run |
| **Rain** | two routines and the memory of 32 drops, never started | light, heavy or at random |
| **The sprint and the street map** | a type of race with its own list of tracks, a routine that draws the streets | a seventh type of race, a map in the corner |
| **Parts of a combat race** | an object to throw, a health count in every car, a race lost by a wreck: never put together | a survival race, whose rules are this project's: opponents throw fire, a bar shows the health |
| **An SUV, street lamps, a kiosk, a skip, a works vehicle** | 3D models that nothing drew | in the traffic and beside the tracks |
| **Performance kits, window tints, license, car grade** | names alone, or whole screens and routines | in the garage and in the profile |
| **Juke box, sound test, "unlock all"** | texts, a place in the save, a routine that opens everything | rows of a new EXTRAS menu |

`python build.py augmented` makes this version. What was there, what had to be written to finish it, and how it was
checked: [the wiki's page](https://github.com/sparklinghammer/nfsu2-gba/wiki/Hidden-content-and-the-augmented-build)
and [the detailed document](docs/NFSU2_AUGMENTED_BUILD.md).

## Your own version of the game

![The original game beside a modified one](wiki/screenshots/modded-game.png)

```powershell
python build.py contents      # takes the game's contents out of your cartridge, into assets/
# ... change the files, or replace them with your own ...
python build.py modified      # builds build/nfsu2_modified.gba
python build.py augmented --base build/nfsu2_modified.gba    # the same, with the hidden contents too
```

| To change | Edit |
|---|---|
| the texts, in four languages | `assets/text/`, one text a line; their room is full, so a longer one asks for a shorter one elsewhere |
| the menus' pictures, the cars' and the city's textures, the colours | `assets/pictures/`, PNG files and palettes |
| the cities and the tracks | `assets/tracks/`, tables for a spreadsheet |
| the 3D models | `assets/models/`, OBJ files |
| the music, the instruments, the effects | `assets/sounds/`, tracker text and WAV files |
| the title film | `assets/film/`, PNG files |
| the cars' mass, engine and grip, the difficulty, the prices, the career, the paints, the cameras | the tables of `src/data/` |

Nothing moves in a modified cartridge: a file must fit in the room that the original had, and the build says by how
much it does not. New code goes in the 464 KB that the cartridge leaves free, as [`augmented/`](augmented/) shows. All
that can be changed, where, and the limits: [Rebuild and
modify](https://github.com/sparklinghammer/nfsu2-gba/wiki/Rebuild-and-modify).

## Inside the engine

![A race frame taken apart](wiki/screenshots/frame-anatomy.png)

*One frame of a race, taken apart. The city is a set of sectors joined by openings, drawn from back to front,
without a depth buffer.*

![The track from above, and the sectors that one frame draws](wiki/screenshots/sectors-and-camera.png)

*The same frame seen from above: the sectors that the game chose to draw, and the camera.*

![A function in C beside the cartridge's instructions](wiki/screenshots/source-and-cartridge.png)

*A function in C and the instructions that it gives back: the very bytes of the cartridge.*

<details>
<summary><b>More: the video memory, a structure, the cartridge's map, the 3D garage</b></summary>

![The console's video memory during a race](wiki/screenshots/video-memory.png)

![A structure of the game, with the values of a running race](wiki/screenshots/structures.png)

![The map of the cartridge's eight megabytes](wiki/screenshots/cartridge-map.png)

![The wiki's 3D garage](wiki/screenshots/wiki-garage.png)

</details>

| In figures | |
|---|---|
| Functions | 1,517: 1,499 in C or in their authors' own assembly, 18 kept in commented assembly, each with its C beside it |
| Data | all of it laid out by sources: pictures, tracks, models, sounds, texts, tables |
| Rebuilt cartridge | 8,388,608 bytes, all identical |

## What is not here

**The game is not here.** This repository holds no ROM, and no picture, sound, model or text file of the game, but for
a few lines quoted: the build takes them from your own copy of the cartridge. The screenshots are pictures of the
running game and drawings made for these explanations, shown as a guide or a documentary would. What the repository
holds as sources is the program and its tables of settings.

This is an unofficial project, with no link to Electronic Arts, Pocketeers or Nintendo; the game and its names belong
to their owners.

## AI was used

**Artificial intelligence tools were used throughout this project**, to decompile the code and to write the
documentation: reading the assembly, writing the C, naming the functions and the variables, writing the scripts, the
wiki and these pages.

- What a machine can check was checked: the sources rebuild the cartridge byte for byte, and the scripts have tests.
- What it cannot check is a reading: the names, the comments and the explanations are not the developers' own words,
  and some may be wrong. The documents say what was measured and what is an interpretation.

If you find a mistake, please [open an issue](https://github.com/sparklinghammer/nfsu2-gba/issues).

## What you need

**1. Your own dump of the cartridge**, named `baserom.gba` and placed beside this file.

| Field | Value |
|---|---|
| Game code | `BNFE`, revision 0 (Europe and USA; English, French, Italian, German) |
| Size | 8,388,608 bytes |
| SHA-256 | `cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded` |
| SHA-1 | `f772000fbdfb84d8d5de9f69bd9c0de551389929` |

**2. The tools.**

| Tool | Version | What for |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.11 or later (used: 3.12.10); no package to install | every script |
| [Git](https://git-scm.com/) | any | fetching the two sources below |
| [agbcc](https://github.com/pret/agbcc) | commit `da598c1d918402c42c0c0d7128ba14567f3175e9` | the game's compilers |
| [Luvdis](https://github.com/aarant/luvdis) | v0.9.0, commit `ec3a4e3ee3afe3e9b4a9c7ae8fffc65e1ea2096c` | reading the cartridge's code |
| [devkitARM](https://devkitpro.org/wiki/Getting_Started) | the current one (tried: GCC 16.1, binutils 2.46), or r47 (binutils 2.28) | the assembler and the linker |
| [MSYS2](https://www.msys2.org/) | any, with `make` and `mingw-w64-x86_64-gcc` | building agbcc, once, under Windows |

Everything was built and checked under Windows 11. The scripts do not depend on Windows, but no other system was
tried.

## Getting started

The commands are for PowerShell, from this folder.

**1. Fetch agbcc and Luvdis** into `tools/`, which Git ignores:

```powershell
git clone -c core.autocrlf=false https://github.com/pret/agbcc tools/agbcc
git -C tools/agbcc checkout da598c1d918402c42c0c0d7128ba14567f3175e9
git clone https://github.com/aarant/luvdis tools/luvdis
git -C tools/luvdis checkout ec3a4e3ee3afe3e9b4a9c7ae8fffc65e1ea2096c
```

**2. Build the compilers**, once. If MSYS2 has no compiler yet, first run `pacman -S make mingw-w64-x86_64-gcc` in its
terminal.

```powershell
& C:\msys64\usr\bin\env.exe MSYSTEM=MINGW64 C:\msys64\usr\bin\bash.exe -l "$PWD/scripts/build_agbcc.sh"
& C:\msys64\usr\bin\env.exe MSYSTEM=MINGW64 C:\msys64\usr\bin\bash.exe -l "$PWD/scripts/build_agbcc_arm.sh"
```

They put `agbcc`, `old_agbcc` and `agbcc_arm` in `tools/agbcc_build/`. Under another system, run the two scripts with
`bash`, a C compiler and `make`.

**3. Check that every tool is found:**

```powershell
python build.py tools
```

devkitARM is found by itself when its installer has set `DEVKITARM` and used its usual folder, `C:\devkitPro`. For a
tool kept elsewhere, write a `tools.json` beside this file, with only the lines you need:

```json
{
  "agbcc": "D:/tools/agbcc_build",
  "binutils": "D:/devkitPro/devkitARM/bin",
  "luvdis": "D:/tools/luvdis"
}
```

**4. Rebuild the cartridge:**

```powershell
python build.py
```

It takes a few minutes and ends with `identical to the cartridge`. The image is `build/nfsu2.gba`. The command also
fails when a source no longer gives the cartridge's bytes: such a source is replaced by the cartridge's own bytes, so
that the image alone would not show the fault.

## The other commands

| Command | What it does |
|---|---|
| `python build.py test` | the tests of the scripts (`baserom.gba` must be there, and the rebuild done once) |
| `python build.py media` | writes the pictures, sounds and models that the wiki shows |
| `python build.py site` | makes `site/`, the wiki as a web site |
| `python build.py contents` | takes the texts, pictures, tracks, models, sounds and film out into `assets/`, to edit them; a file already there is kept |
| `python build.py modified` | builds `build/nfsu2_modified.gba`, your own version, with what you changed in `assets/` and `src/data/` |
| `python build.py augmented` | builds `build/nfsu2_augmented.gba`, with the hidden contents switched on |

`modified` and `augmented` start from the result of `python build.py`, and run it first if it is not there. It checks
the sources against the cartridge, so run it before you change a table, not after: a changed table no longer gives the
cartridge's bytes, and the check says so.

The documents write their commands with two variables. To run them as they are:

```powershell
$gbaPython = "python"
$gbaRom = "baserom.gba"
```

**Never publish what is built or exported**: `build/`, `assets/`, `out/` and `output/` hold the game. Git ignores
them.

## The wiki

Two forms of the same pages, in English and in French:

- [the wiki of this repository on GitHub](https://github.com/sparklinghammer/nfsu2-gba/wiki), to read online;
- [`wiki/index.html`](wiki/index.html), to open in a browser from a copy of the repository, without a server. It shows
  more: a 3D garage, the players of the music and the sounds, the galleries of pictures and models. These come from
  your cartridge: `python build.py media` writes them.

`python build.py site` makes `site/`, the HTML pages ready to be put on any web host: the links to the sources lead to
this repository, and a word stands in place of the media of the game.

## Where things are

| Folder | What it holds |
|---|---|
| `src/game/` | the game, a file a subject |
| `src/data/` | the tables, in C and in assembly |
| `src/libc/`, `src/libgcc/`, `src/syscall/`, `src/packed/`, `src/crt0.s` | the libraries, the BIOS calls, the packed mixers and the start-up |
| `include/` | the structures, the constants and the variables |
| `augmented/` | the code that the augmented build adds |
| `ghidra/` | the names of the functions and variables with their evidence, as CSV files |
| `scripts/`, `tests/` | the build, the exports, and the tests |
| `docs/`, `specs/` | the documents |
| `wiki/` | the wiki, in English and in French (`wiki/fr/`) |

| To know | Read |
|---|---|
| how the game works, page by page | [the wiki](https://github.com/sparklinghammer/nfsu2-gba/wiki) |
| what is established, subject by subject | [the overview](docs/NFSU2_OVERVIEW.md) |
| the program: memory, structures, files | [the engine page](docs/NFSU2_ENGINE.md) |
| what a function does, and who calls it | [the index of functions](docs/NFSU2_FUNCTION_INDEX.md) |
| what a variable holds | [the RAM map](docs/NFSU2_RAM_MAP.md) |
| what lies at an address | [the ROM map](docs/NFSU2_ROM_MAP.md), [the code in fast memory](docs/NFSU2_IWRAM_CODE.md) |
| a format, and the evidence for it | the specs: [models and tracks](specs/NFSU2_MODEL_FORMAT.md), [textures](specs/NFSU2_TEXTURE_FORMAT.md), [LZSS](specs/NFSU2_LZSS_CODEC.md), [customisation](specs/NFSU2_CUSTOMISATION.md), [texts and events](specs/NFSU2_TEXT_AND_EVENTS.md), [save](specs/NFSU2_SAVE_FORMAT.md), [sound](specs/NFSU2_AUDIO.md) |
| what is still open | [STATUS.md](STATUS.md) |
| how it was done, batch by batch | [the log](docs/NFSU2_DECOMPILATION.md) |

The documents name, as evidence, scripts, tests and captures that are not in this repository: those that run the
game on an emulator, or look into the compiler. It keeps what the build, the exports and their tests need. The specs
and the log are journals of the research, batch after batch.

## Credits

The game was made by Pocketeers for EA Canada, with music by Allister Brimble. This work stands on
[agbcc](https://github.com/pret/agbcc), [Luvdis](https://github.com/aarant/luvdis), devkitARM and mGBA.

## Licence

The tools (`scripts/`, `tests/`, `build.py`) and the text of the wiki are under the [MIT licence](LICENSE). It does
not cover the game's own program and tables, their documents, or the screenshots: no right on them is granted here.
`include/libc/` and `include/libgcc/` are under the licences written there.
