# NFS Underground 2 (GBA): the map of the cartridge

What lies at an address of the cartridge, and which source file gives it. Cartridge `NFSUG2` / `BNFE`, 8 MiB, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.

- Addresses are offsets in the ROM file. A range ends before its last address. In the game's memory, add `0x08000000`.
- The sources give every byte from `0x000000` to `0x78E8F0`, with no hole; zeros fill the rest.
- The ranges are those of `output/code_map.json`, which `scripts/map_code.py` writes. Three pages go further down: the
  [function index](NFSU2_FUNCTION_INDEX.md) for a routine,
  [the tables in source](NFSU2_ENGINE.md#the-tables-in-source) for the fields of a table, and `ghidra/symbols.csv` for
  the name at an address.
- What is not known is in the [open questions of STATUS.md](../STATUS.md#open-questions).

## The whole in one table

| Range | Holds | Below |
|---|---|---|
| `0x000000`–`0x000210` | the header and the start-up code | [start](#start-and-sound-data) |
| `0x000210`–`0x0FBE74` | the sound effects, the music and the instruments | [start](#start-and-sound-data) |
| `0x0FBE74`–`0x150138` | the program | [the program](#the-program) |
| `0x150138`–`0x367858` | the pictures of the menus, the race and the world, the cars' colours | [pictures](#pictures-and-models) |
| `0x367858`–`0x38BDF8` | the models and the garage's pictures | [pictures](#pictures-and-models) |
| `0x38BDF8`–`0x73C7E8` | the cities: their pages, their plans, the 32 tracks | [the world](#the-world) |
| `0x73C7E8`–`0x745D28` | the title film | [the world](#the-world) |
| `0x745D28`–`0x757528` | the texts, and the constants of the libraries | [texts](#texts-and-library-constants) |
| `0x757528`–`0x78E8F0` | the tables of the game | [tables](#the-tables-of-the-game) |
| `0x78E8F0`–`0x800000` | zeros | |

## Start and sound data

| Range | Holds | Source |
|---|---|---|
| `0x000000`–`0x0000C0` | the cartridge header | [cartridge_header.s](../src/data/cartridge_header.s) |
| `0x0000C0`–`0x000210` | the start-up code and the interrupt handler, in ARM (`Crt0_Start`, `Crt0_IrqHandler`) | [crt0.s](../src/crt0.s) |
| `0x000210`–`0x0FBE74` | all the sound data, in the four parts below | [sounds.s](../src/data/sounds.s) |

| From | Part of the sound data |
|---|---|
| `0x000210` | `sSoundEffects`: the directory of the effects, then their samples |
| `0x03A2C8` | `sMusicModule0`; the others start at `0x03B524`, `0x03BE94`, `0x03C614`, `0x03D79C`, `0x03EAF0`, `0x0401BC` (module 6), `0x040D18` (module 7, the menus) and `0x042AE4` (module 8, the records) |
| `0x0431FC` | `sInstruments`: 256 records of 12 bytes, 90 of them used |
| after them | the instruments' samples, up to `0x0FBE74` |

The formats are in the [audio spec](../specs/NFSU2_AUDIO.md).

## The program

Thumb code unless the row says ARM. The C and assembly files are under `src/game/` unless a link says otherwise.

| Range | Holds | Source |
|---|---|---|
| `0x0FBE74`–`0x0FCB0C` | the main loop and the start of the program | `src/game/`, file by file in the [engine page](NFSU2_ENGINE.md#7-the-c-sources) |
| `0x0FCB0C`–`0x133AF0` | the game: states, menus, races, cars, camera, career, save. Its last 72 bytes, from `0x133AA8`, are the sky's line interrupt, in ARM | the same; [sky_interrupt.c](../src/game/sky_interrupt.c) |
| `0x133AF0`–`0x1358DC` | the link cable: the serial port, then the exchange of records | [link_serial.c](../src/game/link_serial.c), [link_exchange.c](../src/game/link_exchange.c) |
| `0x1358DC`–`0x135C60` | the EEPROM library: set-up `0x1358DC`, DMA transfer `0x135924`, read `0x1359A4`, check `0x135BC8`, write `0x135C20` | [eeprom.c](../src/game/eeprom.c) |
| `0x135C60`–`0x135C84` | BIOS calls: `CpuSet`, `SoftReset`, `VBlankIntrWait` | [syscall_cpuset.s](../src/syscall/syscall_cpuset.s) |
| `0x135C84`–`0x138220` | the sound driver's code | `sound_*.c`, and two files in assembly below |
| `0x138220`–`0x141300` | the sound driver's tables: the periods, then the steps of a note for each mixing rate | [sound_steps.c](../src/data/sound_steps.c) |
| `0x141300`–`0x14158C` | BIOS calls (`Div`, LZ77) around the driver's ARM helpers | [syscall_div.s](../src/syscall/syscall_div.s), [sound_arm.s](../src/game/sound_arm.s), [syscall_lz77.s](../src/syscall/syscall_lz77.s) |
| `0x14158C`–`0x1418DC` | two mixers in ARM, packed as LZ77 streams; the second starts at `0x141634` and the game never asks for it | [mixer_one_channel.s](../src/packed/mixer_one_channel.s), [mixer_all_channels.s](../src/packed/mixer_all_channels.s) |
| `0x1418DC`–`0x148F7C` | the engine's library: layers, palettes, fades, vectors, sprites, texts, pictures | `engine_*.c`, and three files in assembly below |
| `0x148F7C`–`0x149060` | division, copy and fill, in ARM, copied to fast memory | [engine_iwram.s](../src/game/engine_iwram.s) |
| `0x149060`–`0x14E140` | the renderer, in ARM, copied to fast memory | routine by routine in the [IWRAM page](NFSU2_IWRAM_CODE.md) |
| `0x14E140`–`0x150138` | the compiler's library (`libgcc`) and three routines of the C library | [src/libgcc](../src/libgcc), [src/libc](../src/libc) |

Routines that other pages name by their offset:

| Range | Routine | Source |
|---|---|---|
| `0x0FF754`–`0x1001D0` | the camera's place (`Camera_PlaceView`), in assembly | [camera_place_view.s](../src/game/asm/camera_place_view.s) |
| `0x103BFC`–`0x103EC4` | the cars of a race set up, in assembly | [race_set_up_cars.s](../src/game/asm/race_set_up_cars.s) |
| `0x104B80`–`0x10559C` | an opponent's driving, in assembly | [car_drive_to_aim.s](../src/game/asm/car_drive_to_aim.s) |
| `0x105C68`–`0x106E58` | the player's driving, in assembly | [player_car_drive.s](../src/game/asm/player_car_drive.s) |
| `0x119BA8`–`0x11A3C8` | the traffic's driving, in assembly | [traffic_run_vehicle.s](../src/game/asm/traffic_run_vehicle.s) |
| `0x136D3C`–`0x13711C` | the music mixed, in assembly | [mixer_mix_music.s](../src/game/asm/mixer_mix_music.s) |
| `0x137CE0`–`0x1381E8` | the effect of a music row applied, in assembly | [effect_apply_row.s](../src/game/asm/effect_apply_row.s) |
| `0x14752C`–`0x147848` | the LZSS decoder (`Asset_Decode`, then the same towards video memory); [its spec](../specs/NFSU2_LZSS_CODEC.md) | [engine_lzss.c](../src/game/engine_lzss.c) |
| `0x147E54`–`0x147E80` | a car atlas put on its two colour ramps (`Atlas_ApplyColourBases`) | [engine_texels.c](../src/game/engine_texels.c) |
| `0x147FE8`–`0x1482F0` | a picture stretched, two routines in assembly | [blit_stretch.s](../src/game/asm/blit_stretch.s), [blit_stretch_to_byte_page.s](../src/game/asm/blit_stretch_to_byte_page.s) |
| `0x148700`–`0x148884` | a picture turned, in assembly | [blit_transform.s](../src/game/asm/blit_transform.s) |

## Pictures and models

A directory is a table of 36-byte records, one a picture: its number, its storage, its place in the store, its size.
The [texture spec](../specs/NFSU2_TEXTURE_FORMAT.md) reads it.

| Range | Holds | Source |
|---|---|---|
| `0x150138`–`0x1E1FE0` | the menus' 226 pictures from `0x150138`, their sixteen palettes of 256 colours at `0x1DE018` (`sPaletteBanks`), their directory at `0x1E0018` | [menu_pictures.s](../src/data/menu_pictures.s) |
| `0x1E1FE0`–`0x1E25F8` | the menus' hardware sprites | [menu_sprites.c](../src/data/menu_sprites.c) |
| `0x1E25F8`–`0x1F2138` | the race display's 155 pictures | [race_pictures.s](../src/data/race_pictures.s) |
| `0x1F2138`–`0x1F2B38` | the race sprites' palettes, the 48 paints at `0x1F2338` (16 colours each), the six neons at `0x1F2938` | [car_colours.c](../src/data/car_colours.c) |
| `0x1F2B38`–`0x1F4104` | the directory of the race display's pictures | [race_picture_directory.s](../src/data/race_picture_directory.s) |
| `0x1F4104`–`0x1F51A4` | the race's hardware sprites | [race_sprites.c](../src/data/race_sprites.c) |
| `0x1F51A4`–`0x367858` | the world's pictures (`sWorldAssetStore`), in the parts below, and their directory of 1,009 records at `0x35EA74` | [world_pictures.s](../src/data/world_pictures.s) |
| `0x367858`–`0x37A93C` | the 78 models, in the parts below | [models.c](../src/data/models.c) |
| `0x37A93C`–`0x38BDF8` | the garage: its floor, its 256 colours at `0x38AB44`, a directory of five pictures at `0x38AD44`, its shading table at `0x38ADF8` | [garage_pictures.s](../src/data/garage_pictures.s) |

Inside the world's pictures. The numbers are those of the directory:

| Range | Pictures | Holds |
|---|---|---|
| `0x1F51A4`–`0x211B38` | 0–21 | the atlases of cars 0 to 9 (256 × 200, packed), each followed by the car's far picture |
| `0x211B38`–`0x213884` | 22–33 | the scoops of the hood and of the roof |
| `0x213884`–`0x229F34` | 34–153 | the parts of cars 0 to 3: livery, bumpers, skirts |
| `0x229F34`–`0x22C624` | 154–172 | the 19 rims |
| `0x22C624`–`0x233C24` | 173–201 | vinyls |
| `0x233C24`–`0x23E744` | 202–209 | the atlases of cars 10 to 13, with their far pictures |
| `0x23E744`–`0x2A9258` | 210–743 | the parts of cars 8, 5, 14, 10, 6, 7, 12, 15, 16 and 11, in this order |
| `0x2A9258`–`0x2C9258` | 744–751 | the seven traffic vehicles, then the page of model 36 |
| `0x2C9258`–`0x301658` | 752–769 | the opponents' 18 pages |
| `0x301658`–`0x3168DC` | 770–891 | more parts of cars 0, 1, 3, 8 and 2 |
| `0x3168DC`–`0x3301D8` | 892–939 | vinyls, then from 932 the page of the small things (models 37 to 42), the neon's glow, four landmarks |
| `0x3301D8`–`0x33A480` | 940–943 | the atlases of cars 14 to 17 |
| `0x33A480`–`0x35EA74` | 944–1008 | the parts of car 17, then from 998 the flat sprites of the road, and the question mark (1008) |

Inside the models ([model spec](../specs/NFSU2_MODEL_FORMAT.md)):

| From | Holds |
|---|---|
| `0x367858` | `sModels`: a record of 40 bytes a model |
| `0x368488` | `sModelPoints`: the points, three `s16` each |
| `0x36C8B8` | `sModelIndices`: four point numbers a polygon |
| `0x3716E0` | `sModelTexIndices`: four numbers of texture points a polygon |
| `0x376508` | `sModelTexPoints`: the texture points, two Q8.8 numbers each |
| `0x379F74` | `sModelSizes`: a polygon's number of corners, 3 or 4, one byte each |

## The world

| Range | Holds | Source |
|---|---|---|
| `0x38BDF8`–`0x65D0CC` | the pages of the four cities, in the parts below | [city_pictures.s](../src/data/city_pictures.s) |
| `0x65D0CC`–`0x6DEDE4` | the plans of the four cities: sectors, then wall points, city by city | [city_plans.c](../src/data/city_plans.c) |
| `0x6DEDE4`–`0x6DF258` | the menus' world: its counts, sectors, wall points and placements | [track_lists.c](../src/data/track_lists.c) |
| `0x6DF258`–`0x70C7E8` | the 32 tracks, each with its counts (16 bytes), its placements (164 bytes each), its segments (8) and its path (24 a point) | [track_lists.c](../src/data/track_lists.c) |
| `0x70C7E8`–`0x73C7E8` | the tracks' gates: 24 bytes each, room for 256 a track, the list ended by `0x7FFFFFFF` | [track_lists.c](../src/data/track_lists.c) |
| `0x73C7E8`–`0x745D28` | the title film: nine sets of changes to car 2's atlas | [title_film.s](../src/data/title_film.s) |

Inside the cities' pages:

| From | Holds |
|---|---|
| `0x38BDF8` | `sSceneAssetStore`: the one base of all the pages, walls, floors, ceilings and skies |
| `0x659B84` | `sRaceColours`: five palettes of 256 colours |
| `0x65A584` | `sScenePictures`: the directory, 194 records |
| `0x65C0CC` | `sSceneShading`: the light table, 256 colours by 16 levels |

A sector takes 48 bytes (`struct TrackNode`) and a wall point 68 (`struct TrackPoint`):

| City | Sectors | Wall points | What stands there |
|---|---|---|---|
| 0 | `0x65D0CC`, 578 | `0x663D2C`, 2,503 | the main street and the old city |
| 1 | `0x68D608`, 396 | `0x692048`, 1,686 | the industrial tour and the docks |
| 2 | `0x6AE020`, 357 | `0x6B2310`, 1,519 | the fairground, the stadium, the archway |
| 3 | `0x6CB68C`, 241 | `0x6CE3BC`, 1,002 | the airport and the freeway |

## Texts and library constants

| Range | Holds | Source |
|---|---|---|
| `0x745D28`–`0x745D44` | the order of the languages, and a constant of the camera | [language_order.c](../src/data/language_order.c) |
| `0x745D44`–`0x755000` | the letters of the 861 texts: their names, then four languages | [texts.c](../src/data/texts.c) |
| `0x755000`–`0x756B74` | the letters of the credits | [credit_lines.c](../src/data/credit_lines.c) |
| `0x756B74`–`0x756CE0` | strings of the results and the garage, then the rivals' nicknames | [garage_strings.c](../src/data/garage_strings.c), [rival_names.c](../src/data/rival_names.c) |
| `0x756CE0`–`0x756D64` | strings and small records of the game's routines | [game_constants.c](../src/data/game_constants.c) |
| `0x756D64`–`0x756E4C` | the link's constants; Nintendo's library tag at `0x756DE0` | [link_serial.c](../src/game/link_serial.c), [link_exchange.c](../src/game/link_exchange.c) |
| `0x756E4C`–`0x756E8C` | the tag `EEPROM_V124`, then the two chips it knows: 4 Kbit at `0x756E58`, the one used, and 64 Kbit at `0x756E64` | [eeprom.c](../src/game/eeprom.c) |
| `0x756E8C`–`0x757528` | the sound driver's rates; its banner at `0x7574AC` | [sound_rates.c](../src/data/sound_rates.c) |

## The tables of the game

| Range | Holds | Source |
|---|---|---|
| `0x757528`–`0x77B734` | random numbers at `0x757538`, sines at `0x757738`, 32,767 reciprocals at `0x75B738` | [math_tables.s](../src/data/math_tables.s) |
| `0x77B734`–`0x77B834` | a table of the compiler's 64-bit division | [divdi3.c](../src/libgcc/divdi3.c) |
| `0x77B834`–`0x77B878` | the modules by number, the channel of each sound effect | [sound_choices.c](../src/data/sound_choices.c) |
| `0x77B878`–`0x77BC04` | the time limits of the races, and the records a new profile starts from | [race_limits.c](../src/data/race_limits.c) |
| `0x77BC04`–`0x77BFB4` | the two fonts: the width of each glyph, and the styles that use them | [text_styles.c](../src/data/text_styles.c) |
| `0x77BFB4`–`0x77C278` | menus that nothing opens | [unused_menus.c](../src/data/unused_menus.c) |
| `0x77C278`–`0x77C2E4` | the buttons of the messages | [message_buttons.c](../src/data/message_buttons.c) |
| `0x77C2E4`–`0x77C72C` | the career's lists of events, what opens each track, and at `0x77C4EC` the seven lists of tracks, one a race mode | [event_lists.c](../src/data/event_lists.c) |
| `0x77C72C`–`0x77C828` | each car's first paint at `0x77C73D`, the 18 opponents at `0x77C750` | [opponents.c](../src/data/opponents.c) |
| `0x77C828`–`0x7848A0` | the parts of the cars: 3,168 placements, then at `0x782B28` the choices, 104 a car | [part_places.c](../src/data/part_places.c) |
| `0x7848A0`–`0x784DF8` | how each of the 18 cars looks and sounds | [car_models.c](../src/data/car_models.c) |
| `0x784DF8`–`0x786618` | the parts' percentages, the cars' handling at `0x784EC0` | [car_tuning.c](../src/data/car_tuning.c) |
| `0x786618`–`0x786C78` | the 34 track records, the five lists of each at `0x7867B0`, the four cities at `0x786A58`, the menus' world at `0x786BF8`, the logos | [tracks.c](../src/data/tracks.c) |
| `0x786C78`–`0x786D48` | the 26 program states: what opens each, then from `0x786CE0` what runs it | [state_tables.c](../src/data/state_tables.c) |
| `0x786D48`–`0x786E4C` | the routine of each of the 57 types of entity, and at `0x786E2C` of each view | [entity_types.c](../src/data/entity_types.c) |
| `0x786E4C`–`0x786EB4` | where each view of the race stands from the car | [race_views.c](../src/data/race_views.c) |
| `0x786EB4`–`0x786F44` | the moving parts of two circuits, and the cities' four animated pictures | [track_motion.c](../src/data/track_motion.c) |
| `0x786F44`–`0x78714C` | how the cars are driven: what holds an opponent to the player, the lanes of a drag, the curves of the player's car | [car_driving.c](../src/data/car_driving.c) |
| `0x78714C`–`0x78B4D8` | the addresses of the texts, five banks of 861: names `0x78714C`, English `0x787EC0`, French `0x788C34`, German `0x7899A8`, Italian `0x78A71C`; then the fallback text at `0x78B490` and the opponents' names at `0x78B4A4` | [texts.c](../src/data/texts.c) |
| `0x78B4D8`–`0x78B618` | the messages of each kind of race | [race_message_tables.c](../src/data/race_message_tables.c) |
| `0x78B618`–`0x78BE48` | the credits' lines in three languages, and their pages at `0x78BD88` | [credit_lines.c](../src/data/credit_lines.c) |
| `0x78BE48`–`0x78BEDC` | the script of the title film; the tracks it is shown on, at `0x78BEBC` | [title_script.c](../src/data/title_script.c) |
| `0x78BEDC`–`0x78BF00` | the garage's list of cars | [garage_list.c](../src/data/garage_list.c) |
| `0x78BF00`–`0x78BFA0` | the addresses of 40 nicknames | [rival_names.c](../src/data/rival_names.c) |
| `0x78BFA0`–`0x78C08C` | the cars of a career's shop left unfinished | [career_cars.c](../src/data/career_cars.c) |
| `0x78C08C`–`0x78C0D8` | what the underground mode's events cost and pay | [career_money.c](../src/data/career_money.c) |
| `0x78C0D8`–`0x78C12C` | the 21 dialogs of the underground mode | [dialog_table.c](../src/data/dialog_table.c) |
| `0x78C12C`–`0x78C384` | the drift's points, the traffic's levels at `0x78C190`, its seven vehicles at `0x78C210` | [drift_traffic.c](../src/data/drift_traffic.c) |
| `0x78C384`–`0x78C97C` | Engine Tuning: two curves of 400 heights at `0x78C389` and `0x78C519`, colours at `0x78C6A9` | [engine_tuning_curves.c](../src/data/engine_tuning_curves.c) |
| `0x78C97C`–`0x78CA88` | the settings of the mini-games | [minigame_tuning.c](../src/data/minigame_tuning.c) |
| `0x78CA88`–`0x78CF2C` | Dyno Run: the routes of its lamps | [dyno_routes.c](../src/data/dyno_routes.c) |
| `0x78CF2C`–`0x78D014` | Dyno Run's buttons, and the texts of the rules screen | [minigame_screens.c](../src/data/minigame_screens.c) |
| `0x78D014`–`0x78D164` | the background and the rows of each of the 42 menu screens | [screen_table.c](../src/data/screen_table.c) |
| `0x78D164`–`0x78D35C` | the makers' event editor: 18 fields of 28 bytes | [event_editor.c](../src/data/event_editor.c) |
| `0x78D35C`–`0x78D454` | the garage's menu of looks | [garage_menus.c](../src/data/garage_menus.c) |
| `0x78D454`–`0x78D8A4` | the menus' texts, by number | [menu_texts.c](../src/data/menu_texts.c) |
| `0x78D8A4`–`0x78D94C` | the routine of each menu screen | [screen_routines.c](../src/data/screen_routines.c) |
| `0x78D94C`–`0x78D9CC` | the rows of two screens of the profile | [profile_rows.c](../src/data/profile_rows.c) |
| `0x78D9CC`–`0x78DE34` | the 80 events of the career, 14 bytes each from `0x78D9D4` | [events.c](../src/data/events.c) |
| `0x78DE34`–`0x78E0D4` | the names of the cars and the looks for sale, and what opens each | [cars_and_looks.c](../src/data/cars_and_looks.c) |
| `0x78E0D4`–`0x78E5EC` | the levels of the parts and the looks, the packages, the parts for sale | [part_groups.c](../src/data/part_groups.c) |
| `0x78E5EC`–`0x78E7AC` | small tables read by an index: the packages' highest levels, the points of a win, the cars' box | [car_lookups.c](../src/data/car_lookups.c) |
| `0x78E7AC`–`0x78E7D0` | the table of note steps of each mixing rate | [sound_note_tables.c](../src/data/sound_note_tables.c) |
| `0x78E7D0`–`0x78E8F0` | the fonts' glyph of each character | [glyph_index.c](../src/data/glyph_index.c) |

## Authorship and audio

The credits (`0x755000`–`0x756B74`) name **Pocketeers** as the external development team, with **Mat Hopwood** as lead
programmer, for **EA Canada**. The music is by **Allister Brimble**. They list ten pieces, `NFS_TITLE`, `NFS_HISCORE`
and `NFS_INGAME1` to `NFS_INGAME8`; the cartridge holds nine modules: 0 to 6 for the races, 7 for the menus, 8 for the
records.

The sound driver is **GBAModPlay**, by its own banner at `0x7574AC`, not Nintendo's MP2K, of which the cartridge has
no trace. It mixes in software and feeds both direct sound channels by DMA. The addresses of `SOUNDCNT_H`,
`SOUNDCNT_X` and `DMA1SAD` stand only among its literals, from `0x135DD8` to `0x1360D4`.
