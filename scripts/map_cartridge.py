r"""A map of the cartridge: which bytes the stores this project reads cover.

Sections 8dq and 8dr closed the asset directory and the model bank. "All
the assets" was still a claim about two stores. This lays every store the
project's tools read end to end over the 8 MiB and looks at what is left.
(Model spec section 8ds.)

``the extents``
    Each store gives its own byte ranges. A range is ``computed`` when a
    tool derives it from the cartridge's own tables -- a directory's
    offsets, a header's counts, a pointer array -- and ``declared`` when it
    is an address and a length a tool or a spec holds as a constant. The
    map keeps the two apart: a declared range is a statement of this
    project, not of the cartridge.

``the gaps``
    What no range covers. A gap of one repeated byte is padding. Any other
    gap of ``LEAST_GAP`` bytes or more is listed with its size, its
    entropy and what its bytes look like -- pointers, text, Thumb code --
    which is a description to start from, not an identification.

``the named tables``
    Last, what is still open is cut at the cartridge addresses that
    ``ghidra/symbols.csv`` names as data: tables the decompiled code reads
    under that name. Each runs from its name to the next name or to the
    open run's end. It is ``declared``: the length is where the next name
    starts, not a count read from the cartridge. Bytes before the first
    name of a run stay open.

``the overlaps``
    Two stores claiming the same byte. Reported, never resolved here: an
    overlap is either one store read under two names or a wrong length.

Everything is a static reading of one ROM.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/map_cartridge.py --rom $gbaRom `
        --output output/cartridge_map.json --markdown output/cartridge_map.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_car_texture as bct  # noqa: E402
import extract_assets as assets  # noqa: E402
import extract_models as models  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
ROM_BASE = 0x08000000
LEAST_GAP = 256                    # a gap shorter than this is not listed alone
SCENE_TABLE = 0x786A58
# The mesh drawer's divide (``ldr r2, [ip, r3, lsl #2]`` at 0x0814CE7C): word k
# is 2^24 / (k + 1). The table is as long as that law holds, and 256 bytes
# of bit lengths follow it.
RECIPROCALS = 0x75B738
RECIPROCAL_ONE = 1 << 24
# Two byte tables the routine at 0x0811A78C reads with one index that wraps
# at 400 (``cmp r1, #0x18F`` at 0x0811A852): section 8dw.
PROFILES = 0x78C389
PROFILE_ENTRIES = 400

# What is known of a gap that stays open, by its first byte. A note says
# what was seen, not what the bytes are for.
NOTES = {
    # 0x754F93, "text the keyed table does not reach", was read in section 8eg:
    # what stays open is what follows its last string
    0x756CDE: "the code's constants after the unkeyed text: numbers, IWRAM addresses, "
              "two Nintendo library ids, the EEPROM library's device records, a half "
              "sine (section 8eg); not read further",
    0x784DF8: "words after the car table; not read",
    # 0x78B490 was "'need translation', then pointers to driver names and small
    # records": section 8eg counts the drivers' pointers
    0x78B4D8: "small records after the drivers' pointers, up to the credits' lines; "
              "not read",
    0x78BFA0: "small tables after the nicknames' pointers (section 8eg); not read",
    0x78C22C: "small tables after the traffic pairs, up to screen 22's profiles; not read",
    0x786D48: "Thumb entry points -- tables of the race's object routines -- and "
              "constants before the string table; not read",
    0x78C6A9: "small tables between screen 22's profiles and its picture tables; not read",
    0x78CA74: "words after the three of the site at 0x11C314, up to the event "
              "schema; not read",
    0x78D94C: "the menus' own tables, after the screen table; not read",
    0x7574AC: "the audio engine's banner and rate tables (audio spec)",
    0x77B834: "the music's pointer table and the sound ids' two tables (audio spec), "
              "then tables up to the track lists; not sized",
}
# A texture record of kind 1 holds colours, not indices: two bytes a
# texel. Each scene's sky gradient is one (the scene description's +0x5E
# names it, and Screen_OpenFromScene in background.c copies 512 bytes
# of it into gSkyGradient): 1 x 128 in scenes 0 to 3, 1 x 256 in scene 4,
# each running exactly to the next record's offset.
COLOUR_STRIP = 1

# The image's only "bx pc; nop" (model spec sections 8ey and 8fa): a
# linker's Thumb-to-ARM veneer, between the title film's last frame and
# sLanguageOrder. Its b holds the distance to 0x030066F4 (gIwramDivide,
# the word that holds the IWRAM division's address) modulo 2**26, which no
# b can reach from the cartridge. One BL was built for it, at
# DIVIDE_VENEER_CALLER in engine_wide.c, its distance modulo 2**23, so it
# lands at 0x07F45D20; no literal of the image points at it.
DIVIDE_VENEER = 0x745D20
DIVIDE_VENEER_CALLER = 0x142FD0
VENEER_BX_PC = 0x4778
VENEER_NOP = 0x46C0

# What each store is exported as, for a reader who wants files. Declared:
# the asset index (scripts/build_asset_index.py) is what counts the files.
EXPORTS = {
    "world textures": "PNG pages (asset index: world textures); the sky gradients "
                      "in colour (export_sky_gradients.py)",
    "asset directory": "1,009 index images; colour images and GLB by kind (the ledger)",
    "audio": "WAV: samples, effects, rendered music",
    "screens": "PNG, one a picture, in colour and as indices (asset index: "
               "screen pictures); section 8ds found them not exported one by one",
    "tracks": "GLB maps and plans",
    "scene": "GLB maps and plans",
    "model bank": "GLB, plain and textured",
    "strings": "reports/strings_keyed.json",
    "strings unkeyed": "reports/strings_unkeyed.json (scripts/export_unkeyed_text.py)",
    "title demo": "PNG frames and looks, and the car at each look as GLB",
    "code": "not an asset",
    "tables": "not assets: read by the tools",
    "named tables": "not assets: tables the decompiled code reads (ghidra/symbols.csv)",
    "header": "not an asset",
}


def exported_as(store: str) -> str:
    """The export note of a store, by the longest name it starts with."""
    found = [name for name in EXPORTS if store.startswith(name)]
    if not found:
        raise ValueError(f"no export note for the store {store!r}")
    return EXPORTS[max(found, key=len)]


GATE_LEFTOVERS = ("records past a track's gate list, numbered out of order: "
                  "what an older, longer list left in the slot, by their look; not read")
SCENE_RECORD = 0x68
SOUND_BANNER = 0x7574AC                 # "GBAModPlay (C) Logik State 2003 ...", no reader
SCENES = 5


def extent(start: int, end: int, store: str, what: str, basis: str) -> dict:
    """One range of one store; refused when it is empty or backwards."""
    if basis not in ("computed", "declared"):
        raise ValueError(f"basis {basis!r} is neither computed nor declared")
    if not 0 <= start < end:
        raise ValueError(f"{store}: {what} runs from 0x{start:X} to 0x{end:X}")
    return {"start": start, "end": end, "store": store, "what": what, "basis": basis}


def entropy(data: bytes) -> float:
    """Shannon entropy of the bytes, in bits a byte."""
    if not data:
        raise ValueError("no bytes to measure")
    total = len(data)
    return -sum(n / total * math.log2(n / total) for n in Counter(data).values())


def looks_like(data: bytes) -> str:
    """What a run of bytes resembles, from four cheap counts. A hint only."""
    if not data:
        raise ValueError("no bytes to describe")
    words = len(data) // 4
    pointers = sum(1 for k in range(words)
                   if ROM_BASE <= struct.unpack_from("<I", data, 4 * k)[0] < ROM_BASE + 0x800000)
    text = sum(1 for b in data if 32 <= b < 127 or b in (0, 10, 13))
    pushes = sum(1 for k in range(1, len(data), 2) if data[k] == 0xB5)
    if words and pointers / words > 0.5:
        return "pointers into the cartridge"
    if text / len(data) > 0.95 and entropy(data) > 2.0:
        return "text"
    if len(data) >= 512 and pushes / (len(data) / 2) > 0.004:
        return "Thumb code"
    if entropy(data) < 1.0:
        return "nearly one value"
    return "data"


def merge(extents: list[dict], size: int) -> dict:
    """Lay the extents over ``size`` bytes: covered runs, gaps and overlaps."""
    if size < 1:
        raise ValueError(f"an image of {size} bytes")
    ordered = sorted(extents, key=lambda e: (e["start"], e["end"]))
    for e in ordered:
        if e["end"] > size:
            raise ValueError(f"{e['store']}: {e['what']} ends at 0x{e['end']:X}, "
                             f"past the image's 0x{size:X}")
    gaps, overlaps = [], []
    reach, owner = 0, None
    for e in ordered:
        if e["start"] > reach:
            gaps.append([reach, e["start"]])
        elif e["start"] < reach and owner is not None:
            overlaps.append({"start": e["start"], "end": min(reach, e["end"]),
                             "first": f"{owner['store']}: {owner['what']}",
                             "second": f"{e['store']}: {e['what']}"})
        if e["end"] > reach:
            reach, owner = e["end"], e
    if reach < size:
        gaps.append([reach, size])
    return {"gaps": gaps, "overlaps": overlaps,
            "covered": size - sum(b - a for a, b in gaps)}


def split_at_padding(data: bytes, least: int = LEAST_GAP) -> list[tuple[int, int, bool]]:
    """Cut a run of bytes where one value repeats ``least`` times or more.

    Returns (start, end, padding) pieces that tile the run. A store's last
    table is often followed by filler: without the cut, a few hundred bytes
    of data would hide in front of half a megabyte of zeros.
    """
    if least < 2:
        raise ValueError(f"a run of {least} is not a run")
    pieces, at, open_from = [], 0, 0
    size = len(data)
    while at < size:
        run = at + 1
        while run < size and data[run] == data[at]:
            run += 1
        if run - at >= least:
            if at > open_from:
                pieces.append((open_from, at, False))
            pieces.append((at, run, True))
            open_from = run
        at = run
    if open_from < size:
        pieces.append((open_from, size, False))
    return pieces


def describe_gap(rom: bytes, start: int, end: int) -> dict:
    """One gap: padding, or a description of what is there."""
    data = rom[start:end]
    if len(data) != end - start or not data:
        raise ValueError(f"no bytes from 0x{start:X} to 0x{end:X}")
    values = set(data)
    row = {"start": start, "end": end, "bytes": end - start,
           "padding": len(values) == 1}
    if row["padding"]:
        row["value"] = data[0]
    else:
        row["entropy"] = round(entropy(data), 2)
        row["looks_like"] = looks_like(data)
        row["first_words"] = data[:16].hex()
    return row


# --- The stores ---------------------------------------------------------------

def _scene_word(rom: bytes, scene: int, at: int) -> int:
    return struct.unpack_from("<I", rom, SCENE_TABLE + scene * SCENE_RECORD + at)[0] - ROM_BASE


def _descriptor_marks(rom: bytes) -> list[int]:
    """Every address a scene descriptor points at, in order."""
    marks = set()
    for scene in range(SCENES):
        for at in range(0, SCENE_RECORD, 4):
            word = struct.unpack_from("<I", rom, SCENE_TABLE + scene * SCENE_RECORD + at)[0]
            if ROM_BASE <= word < ROM_BASE + len(rom):
                marks.add(word - ROM_BASE)
    return sorted(marks)


def store_header(rom: bytes) -> list[dict]:
    return [extent(0, 0xC0, "header", "the cartridge header", "declared")]


def store_audio(rom: bytes) -> list[dict]:
    """The nine modules, the instrument table and the samples it measures out."""
    import decode_modules as modules
    import render_audio as audio

    out = []
    starts = modules.module_starts(rom) + [modules.BANK_AT]
    for k, (start, end) in enumerate(zip(starts, starts[1:])):
        out.append(extent(start, end, "audio", f"module {k}", "computed"))
    out.append(extent(audio.TABLE_AT, audio.TABLE_AT + audio.TABLE_BYTES, "audio",
                      "the instrument table", "declared"))
    for slot, record in sorted(audio.instruments(rom).items()):
        if record["length"]:
            out.append(extent(record["start"], record["start"] + record["length"],
                              "audio", f"sample {slot}", "computed"))
    out.append(extent(audio.PITCH_TABLE_AT, audio.PITCH_TABLE_AT + 2 * audio.PITCH_ENTRIES,
                      "audio", "the pitch table", "declared"))
    import find_sound_effects as effects

    book = effects.directory(rom)
    out.append(extent(effects.COUNT_AT, book["data"], "audio",
                      "the sound effects' directory", "computed"))
    for record in book["records"]:
        if record["length"]:
            at = book["data"] + record["offset"]
            out.append(extent(at, at + record["length"], "audio",
                              f"sound effect {record['id']}", "computed"))
    return out


def end_of_the_samples(rom: bytes) -> int:
    """Where the last sample of the instrument bank ends: the code follows."""
    import render_audio as audio

    return max(record["start"] + record["length"]
               for record in audio.instruments(rom).values())


# A screen picture's +0x22 is 40 over its bits per pixel: 10 (four bits)
# and 5 (eight bits) are the classes the pixels are counted by. Three
# records of the menus' directory (27 to 29, 2 x 2) carry 11 instead; no
# drawing site names them (read_picture_sites.py), and each heads a
# 64-byte slot that runs to the next record. Such a slot is declared by
# the directory and left undecoded.
PIXEL_CLASSES = (5, 10)
MOST_SLOT = 0x100


def store_screens(rom: bytes) -> list[dict]:
    """Each scene's screen pictures: palette, directory, groups, items, tiles."""
    import extract_screen_layout as screens

    out, seen = [], set()
    for scene in range(SCENES):
        desc = screens.descriptor(rom, scene)
        key = (desc["blob"], desc["directory"])
        if key in seen:
            continue
        seen.add(key)
        name = f"screens of scene {scene}"
        pics = screens.pictures(rom, desc)
        after = [mark for mark in _descriptor_marks(rom) if mark > desc["palette"]]
        if after:
            out.append(extent(desc["palette"], after[0], name,
                              "the palette block", "computed"))
        out.append(extent(desc["directory"], desc["groups"], name,
                          "the picture directory", "computed"))
        groups = screens.groups(rom, desc)
        if groups:
            out.append(extent(desc["groups"], desc["groups"] + 8 * len(groups), name,
                              "the group headers", "computed"))
            count = groups[-1]["first"] + groups[-1]["count"]
            if count:
                out.append(extent(desc["items"], desc["items"] + 20 * count, name,
                                  "the placed items", "computed"))
        for k, pic in enumerate(pics):
            bits = pic["bits_per_pixel"]
            size = pic["width"] * pic["height"] * bits // 8 if bits else 0
            record = desc["directory"] + k * screens.DIR_RECORD
            flag = rom[record + 2]
            if flag & assets.FLAG_LZSS:
                import nfs_lzss

                _payload, size = nfs_lzss.decode(rom, pic["data_at"])
            elif rom[record + 0x22] not in PIXEL_CLASSES and k + 1 < len(pics):
                # a class the pixel rule does not know: its slot, to the next record
                slot = pics[k + 1]["data_at"] - pic["data_at"]
                if 0 < slot <= MOST_SLOT:
                    out.append(extent(pic["data_at"], pic["data_at"] + slot, name,
                                      f"picture {pic['index']}'s slot (class "
                                      f"{rom[record + 0x22]}, not decoded)", "declared"))
                    continue
            if size:
                out.append(extent(pic["data_at"], pic["data_at"] + size, name,
                                  f"picture {pic['index']}", "computed"))
    return out


def store_assets(rom: bytes) -> list[dict]:
    """The asset directory and each image's own bytes."""
    records = assets.read_directory(rom)
    ends = assets.slot_ends(records)
    out = [extent(assets.DIRECTORY, assets.DIRECTORY + assets.RECORD_COUNT * assets.RECORD_SIZE,
                  "asset directory", "the 1,009 records", "computed")]
    for record in records:
        end = ends.get(record["id"])
        if end is None:                      # the last image: its declared size
            end = record["offset"] + record["width"] * record["height"]
        out.append(extent(record["offset"], end, "asset directory",
                          f"asset {record['id']}", "computed"))
    return out


def store_models(rom: bytes) -> list[dict]:
    """The model bank's arrays, each as long as the object table's counts make it."""
    objects = models.read_objects(rom)
    bank = models.BANK
    vertices = max(o["vertex_start"] + o["vertex_count"] for o in objects)
    faces = max(o["face_start"] + o["face_count"] for o in objects)
    uvs = max(o["uv_start"] + o["uv_count"] for o in objects)
    name = "model bank"
    return [
        extent(bank["object_table_header"], bank["object_table_end"], name,
               "the object table", "computed"),
        extent(bank["vertices"], bank["vertices"] + vertices * models.VERTEX_STRIDE, name,
               "vertices", "computed"),
        extent(bank["position_indices"],
               bank["position_indices"] + faces * models.FACE_STRIDE, name,
               "position indices", "computed"),
        extent(bank["uv_indices"], bank["uv_indices"] + faces * models.FACE_STRIDE, name,
               "UV indices", "computed"),
        extent(bank["uv_data"], bank["uv_data"] + uvs * models.UV_STRIDE, name,
               "UV data", "computed"),
        extent(bank["face_vertex_counts"], bank["face_vertex_counts"] + faces, name,
               "face vertex counts", "computed"),
    ]


def store_world_textures(rom: bytes) -> list[dict]:
    """Each scene's palette banks, texture directory, shading table and pages."""
    import extract_world_textures as world

    out, seen = [], set()
    for block in world.scene_blocks(rom):
        key = block["directory_at"]
        if key in seen:
            continue
        seen.add(key)
        name = f"world textures of scene {block['scene']}"
        out.append(extent(block["palette_at"],
                          block["palette_at"] + block["palette_banks"] * world.PALETTE_BANK,
                          name, "the palette banks", "computed"))
        out.append(extent(block["directory_at"],
                          block["directory_at"]
                          + block["directory_count"] * world.DIRECTORY_STRIDE,
                          name, "the texture directory", "computed"))
        shading = _scene_word(rom, block["scene"], 0x28)
        out.append(extent(shading, shading + 0x1000, name, "the shading table", "declared"))
        for entry in world.read_directory(rom, block):
            base = block["blob_base"]
            if world.is_wall_page(entry):
                table = world.wall_table(rom, entry, base)
                if table is None:
                    continue
                at = base + entry["offset_again"]
                out.append(extent(at, at + len(table), name,
                                  f"page {entry['index']}'s line table", "computed"))
                size = (max(table) + 1) << entry["log2_width"]
            elif entry["kind"] == COLOUR_STRIP:
                size = 2 * entry["width"] * entry["height"]
            else:
                size = entry["width"] * entry["height"]
            at = world.page_address(entry, base)
            if size and at + size <= len(rom):
                what = f"page {entry['index']}"
                if entry["kind"] == COLOUR_STRIP:
                    what += " (a strip of colours, two bytes each)"
                out.append(extent(at, at + size, name, what, "computed"))
    return out


def store_scenes(rom: bytes) -> list[dict]:
    """Each scene's sectors and boundary edges."""
    import extract_track as track

    out = []
    for scene in track.scene_pointers(rom):
        count = scene["polygon_count"]
        if not count:
            continue
        name = f"scene {scene['scene']}"
        out.append(extent(scene["polygons_at"],
                          scene["polygons_at"] + count * track.POLYGON_SIZE,
                          name, "the sectors", "computed"))
        edges = max(struct.unpack_from("<2H", rom, scene["polygons_at"] + k * track.POLYGON_SIZE)[0]
                    + struct.unpack_from("<2H", rom,
                                         scene["polygons_at"] + k * track.POLYGON_SIZE)[1]
                    for k in range(count))
        out.append(extent(scene["vertices_at"],
                          scene["vertices_at"] + edges * track.VERTEX_SIZE,
                          name, "the boundary edges", "computed"))
    return out


def store_tracks(rom: bytes) -> list[dict]:
    """The 32 tracks: header, placements, runs, route points and gates."""
    import extract_track as track

    out = [extent(track.GATE_DIRECTORY,
                  track.GATE_DIRECTORY + 4 * track.GATE_DIRECTORY_COUNT,
                  "tracks", "the directory of 164 pointers", "declared")]
    gates = {row["track"]: row for row in track.track_gates(rom)}
    # The directory's last four words are not a 33rd track: see directory_tail.
    for group in range(track.GATE_DIRECTORY_COUNT // track.GATE_GROUP):
        header = track.track_header(rom, group)
        at = [struct.unpack_from("<I", rom, track.GATE_DIRECTORY
                                 + 4 * (group * track.GATE_GROUP + k))[0] - ROM_BASE
              for k in range(track.GATE_GROUP)]
        name = "tracks"
        out.append(extent(at[3], at[3] + 16, name, f"track {group}'s header", "computed"))
        used = len(gates[group]["gates"]) if group in gates else 0
        for start, count, size, what in (
                (at[0], header["placements"], track.PLACEMENT_SIZE, "placements"),
                (at[1], header["runs"], track.RUN_SIZE, "runs"),
                (at[2], header["route_points"], track.ROUTE_SIZE, "route points"),
                (at[4], used, track.GATE_SIZE, "gates")):
            if count:
                out.append(extent(start, start + count * size, name,
                                  f"track {group}'s {what}", "computed"))
        if used:
            # Past the gates (the main line set, as many as the first path
            # segment's points) the slot holds the second line set, which
            # path_lines.c reads from there to the first record whose first
            # word is the end mark; then lines the authoring tool erased (the
            # end mark over their ends, their tails kept), never read since the
            # game stops at the first mark; then records it never wrote.
            after = at[4] + used * track.GATE_SIZE
            second = second_line_set(rom, after, GATE_SLOT - used)
            if second:
                out.append(extent(after, after + second * track.GATE_SIZE, name,
                                  f"track {group}'s second line set", "computed"))
            mark = after + second * track.GATE_SIZE
            erased, spare = unused_gate_records(rom, mark, GATE_SLOT - used - second)
            if erased:
                out.append(extent(mark, mark + erased * track.GATE_SIZE, name,
                                  f"track {group}'s end mark and erased lines", "computed"))
            if spare:
                first = mark + erased * track.GATE_SIZE
                out.append(extent(first, first + spare * track.GATE_SIZE, name,
                                  f"track {group}'s unused gate records", "computed"))
    # The group in front of group 0 (rom:0x7867B0): the world the menus keep
    # loaded, a header and its placements, the other three pointers null.
    menus = track.track_header(rom, MENU_GROUP)
    header = int(menus["at_hex"], 16)
    placements = struct.unpack_from("<I", rom, track.GATE_DIRECTORY
                                    + 4 * MENU_GROUP * track.GATE_GROUP)[0] - ROM_BASE
    out.append(extent(header, header + 16, "tracks", "the menus' world: its header", "computed"))
    out.append(extent(placements, placements + menus["placements"] * track.PLACEMENT_SIZE,
                      "tracks", "the menus' world: its placements", "computed"))
    # Section 8ez: the word after the directory's 164 is the fifth of its
    # last group, the one the track table's last record names; it is null.
    null = track.GATE_DIRECTORY + 4 * track.GATE_DIRECTORY_COUNT
    last = (track.GATE_DIRECTORY_COUNT + 1) // track.GATE_GROUP - 1
    if (track.GATE_DIRECTORY_COUNT + 1) % track.GATE_GROUP or struct.unpack_from("<I", rom, null)[0]:
        raise ValueError("the word after the directory does not close its last group with a null")
    out.append(extent(null, null + 4, "tracks",
                      f"group {last}'s gate pointer, null (the group repeats another's other four)",
                      "computed"))
    return out


MENU_GROUP = -1                                          # the group read in front of group 0


def directory_tail(rom: bytes) -> dict:
    """The words of the track directory past its whole groups of five.

    164 words are 32 groups and four more. The four are compared with each
    group's first four: they repeat one track's, so they add no data.
    """
    import extract_track as track

    def words(first: int, count: int) -> tuple:
        return struct.unpack_from(f"<{count}I", rom, track.GATE_DIRECTORY + 4 * first)

    whole = track.GATE_DIRECTORY_COUNT // track.GATE_GROUP
    spare = track.GATE_DIRECTORY_COUNT % track.GATE_GROUP
    tail = words(whole * track.GATE_GROUP, spare)
    same = [g for g in range(whole) if words(g * track.GATE_GROUP, spare) == tail]
    return {"words": spare, "repeats_the_first_words_of_tracks": same}


GATE_SLOT = 256                                          # records a track's slot holds
GATE_FILLER = bytes.fromhex("ffffff7f" * 4 + "cd" * 8)   # a record the tool never wrote


LINES_END = 0x7FFFFFFF                                   # a line's first word that ends the list


def second_line_set(rom: bytes, at: int, most: int = GATE_SLOT) -> int:
    """The records from ``at`` before the first whose first word is the end mark.

    It is how World_CountGroupRecords (race_scene.c) counts the second line
    set: from the first path segment's point count to the end mark, at most
    to record 255 of the slot (``most`` records here).
    """
    if most < 0:
        raise ValueError(f"a slot of {most} records")
    count = 0
    while count < most and struct.unpack_from("<I", rom, at + count * 24)[0] != LINES_END:
        count += 1
    return count


def unused_gate_records(rom: bytes, at: int, most: int = GATE_SLOT) -> tuple[int, int]:
    """From ``at``: records that are something else, then records of filler.

    Returns the two counts. The walk stops at ``most`` records, or at the
    first record after the filler that is not filler.
    """
    if most < 0:
        raise ValueError(f"a slot of {most} records")

    def filler(k: int) -> bool:
        return rom[at + k * 24:at + k * 24 + 24] == GATE_FILLER

    other = 0
    while other < most and not filler(other):
        other += 1
    spare = 0
    while other + spare < most and filler(other + spare):
        spare += 1
    return other, spare


def store_strings(rom: bytes) -> list[dict]:
    """The keyed string table: its pointers, and every string they reach."""
    import extract_strings as strings

    table = strings.TABLE
    out = [extent(table["start"], table["start"] + 4 * table["count"], "strings",
                  "the pointer table", "declared")]
    for offset in sorted(set(strings.read_pointers(rom))):
        end = rom.find(b"\x00", offset)
        if end < 0:
            raise ValueError(f"the string at 0x{offset:X} never ends")
        out.append(extent(offset, end + 1, "strings", "a string", "computed"))
    return out


def store_unkeyed_text(rom: bytes) -> list[dict]:
    """The text the keyed table does not reach, and its pointers (section 8eg)."""
    import export_unkeyed_text as unkeyed

    return [extent(a, b, "strings unkeyed", what, "computed")
            for a, b, what in unkeyed.extents(rom)]


def store_title_demo(rom: bytes) -> list[dict]:
    """The title screen's film: nine frames of changes to a car's atlas (8du)."""
    import export_title_demo as demo

    return [extent(frame["start"], frame["end"], "title demo", f"frame {k}", "computed")
            for k, frame in enumerate(demo.read_frames(rom))]


def veneer_target(rom: bytes, at: int) -> int:
    """The address a linker's Thumb-to-ARM veneer at ``at`` was built for.

    The veneer is ``bx pc`` and ``nop`` (two Thumb halfwords) and an ARM
    ``b`` that is always taken. ``b`` reaches 32 MB either way, so a
    target out of that reach is kept modulo 2**26 (the 24-bit field
    times four). The result is the address in the same 64 MB window as
    the IWRAM, ``0x03000000``. Refuses anything else."""
    if at % 4 or at + 8 > len(rom):
        raise ValueError(f"0x{at:X}: a veneer is word-aligned and eight bytes long")
    first, second, word = struct.unpack_from("<HHI", rom, at)
    if (first, second) != (VENEER_BX_PC, VENEER_NOP) or word >> 24 != 0xEA:
        raise ValueError(f"0x{at:X} is not bx pc, nop and an unconditional b")
    distance = word & 0xFFFFFF
    if distance & 0x800000:
        distance -= 0x1000000
    return 0x03000000 | ((ROM_BASE + at + 4 + 8 + 4 * distance) & 0x03FFFFFF)


def store_code(rom: bytes) -> list[dict]:
    """The game's code, by the bounds the project's scans use. Declared."""
    import read_mesh_namers as namers

    thumb = end_of_the_samples(rom)
    arm_from, arm_to = namers.ARM_CODE
    tiles = _scene_word(rom, 4, 0x10)          # the menus' pictures follow the code
    if not thumb < arm_from < arm_to < tiles:
        raise ValueError("the code is not between the samples and the menus' pictures")
    target = veneer_target(rom, DIVIDE_VENEER)
    # src/crt0.s: the start-up code and the interrupt handler run to 0x1F8,
    # their literal words to 0x210, where the sound effects' directory starts.
    return [extent(0xC0, 0x210, "code", "the start-up code, the interrupt handler and their literals",
                   "declared"),
            extent(thumb, arm_from, "code", "Thumb code and its literal pools", "declared"),
            extent(arm_from, arm_to, "code",
                   "the renderer's ARM code, copied to IWRAM", "declared"),
            extent(arm_to, tiles, "code", "Thumb helpers after the ARM block", "declared"),
            # sections 8ey and 8fa: the only bx pc of the image, between the
            # title film and the language order; one BL was built for it
            extent(DIVIDE_VENEER, DIVIDE_VENEER + 8, "code",
                   f"a Thumb-to-ARM veneer to 0x{target:08X}, gIwramDivide, for the BL at "
                   f"0x{DIVIDE_VENEER_CALLER:X}; neither reaches", "computed")]


def store_tables(rom: bytes) -> list[dict]:
    """The small tables the specs name, each at the size its reader gives it."""
    import decode_front_end as front
    import extract_track as track
    import probe_opponent_dress as dress
    import read_mesh_namers as namers
    import read_picture_sites as sites

    part, places = bct.PART_TABLE, bct.PLACEMENTS
    paint = bct.PAINT_TABLE
    out = [
        extent(SCENE_TABLE, SCENE_TABLE + SCENES * SCENE_RECORD, "tables",
               "the scene descriptors", "declared"),
        extent(part["start"], part["start"] + part["cars"] * part["record_size"],
               "tables", "the part table", "declared"),
        extent(places["start"], places["start"] + places["count"] * places["record_size"],
               "tables", "the part placements", "declared"),
        extent(paint["start"], paint["start"] + paint["count"] * paint["record_size"],
               "tables", "the paint ramps", "declared"),
        extent(bct.NEON_TABLE["start"],
               bct.NEON_TABLE["start"] + bct.NEON_TABLE["count"] * bct.NEON_TABLE["record_size"],
               "tables", "the neon ramps", "declared"),
        extent(bct.SINE_TABLE["start"], bct.SINE_TABLE["start"] + 2 * bct.SINE_TABLE["entries"],
               "tables", "the sine table", "declared"),
        extent(RECIPROCALS, RECIPROCALS + 4 * reciprocal_entries(rom), "tables",
               "the reciprocal table", "computed"),
        extent(dress.OPPONENT_TABLE, dress.OPPONENT_TABLE + 18 * 12, "tables",
               "the opponent table", "declared"),
        extent(dress.PAINT_LIST, dress.PAINT_LIST + 17, "tables",
               "the opponents' paint list", "declared"),
        extent(dress.DEFAULT_PAINTS, dress.DEFAULT_PAINTS + 18, "tables",
               "the cars' default paints", "declared"),
        extent(0x7848A0, 0x7848A0 + assets.CAR_COUNT * assets.CAR_RECORD, "tables",
               "the car table", "declared"),
        extent(namers.TRAFFIC_TABLE, namers.TRAFFIC_TABLE + 7 * 4, "tables",
               "the traffic pairs", "declared"),
        extent(0x786618, 0x786618 + 34 * 12, "tables", "the track table", "declared"),
        extent(0x77C4EC, 0x77C4EC + 7 * 82, "tables", "the per-mode track lists", "declared"),
        extent(front.SCHEMA, front.SCHEMA + front.SCHEMA_FIELDS * front.SCHEMA_STRIDE,
               "tables", "the race-event schema", "declared"),
        extent(0x78D450, front.SCREEN_TABLE, "tables", "the menus' string ids", "declared"),
        extent(SOUND_BANNER, rom.index(b"\0", SOUND_BANNER) + 1, "tables",
               "the sound library's banner text", "computed"),
        extent(front.SCREEN_TABLE, front.SCREEN_TABLE + 4 * front.SCREEN_COUNT, "tables",
               "the front-end screen table", "declared"),
        # each screen's background picture and palette bank (section 8dt)
        extent(0x78D014, 0x78D014 + 42 * 8, "tables",
               "the screens' backgrounds and banks", "declared"),
        # the program's 26 states: what opens each, what runs it (section 8dw)
        extent(sites.STATE_OPENERS, sites.STATE_OPENERS + 4 * sites.STATES, "tables",
               "the states' opening routines", "declared"),
        extent(sites.STATE_RUNNERS, sites.STATE_RUNNERS + 4 * sites.STATES, "tables",
               "the states' running routines", "declared"),
        # screen 22's drawing routine, 0x0811A78C: two profiles of 400 heights,
        # and the picture each difference of heights is drawn with
        extent(PROFILES, PROFILES + 2 * PROFILE_ENTRIES, "tables",
               "the two height profiles of screen 22", "declared"),
    ] + [
        extent(entry["table"], entry["table"] + entry["count"] * entry["stride"], "tables",
               f"the pictures of the site at 0x{entry['site']:X}", "declared")
        for entry in sites.TABLE_SITES
        if "table" in entry and entry["table"] != sites.TRACK_TABLE
    ]
    del track
    lengths = RECIPROCALS + 4 * reciprocal_entries(rom)
    count = bit_length_entries(rom, lengths)
    if count:
        out.append(extent(lengths, lengths + count, "tables",
                          "the table of bit lengths", "computed"))
    return out


def reciprocal_entries(rom: bytes, at: int = RECIPROCALS) -> int:
    """How many words from ``at`` are 2^24 / (k + 1): the table's own length."""
    count = 0
    while (at + 4 * count + 4 <= len(rom)
           and struct.unpack_from("<I", rom, at + 4 * count)[0] == RECIPROCAL_ONE // (count + 1)):
        count += 1
    if count < 2:
        raise ValueError(f"no reciprocal table at 0x{at:X}")
    return count


def bit_length_entries(rom: bytes, at: int, most: int = 256) -> int:
    """How many bytes from ``at`` are the bit length of their own index."""
    count = 0
    while count < most and at + count < len(rom) and rom[at + count] == count.bit_length():
        count += 1
    return count


def gate_slots(rom: bytes) -> list[tuple[int, int]]:
    """Each track's slot of gate records, as a byte range."""
    import extract_track as track

    out = []
    for group in range(track.GATE_DIRECTORY_COUNT // track.GATE_GROUP):
        at = struct.unpack_from("<I", rom, track.GATE_DIRECTORY
                                + 4 * (group * track.GATE_GROUP + 4))[0] - ROM_BASE
        out.append((at, at + GATE_SLOT * track.GATE_SIZE))
    return out


def note_for(gap: dict, slots: list[tuple[int, int]]) -> str | None:
    """The note a gap carries, if this project has one for it."""
    if gap["start"] in NOTES:
        return NOTES[gap["start"]]
    if any(lo <= gap["start"] and gap["end"] <= hi for lo, hi in slots):
        return GATE_LEFTOVERS
    return None


STORES = (store_header, store_code, store_audio, store_screens, store_assets,
          store_models, store_world_textures, store_scenes, store_tracks,
          store_title_demo, store_strings, store_unkeyed_text, store_tables)


SYMBOLS = PROJECT_ROOT / "ghidra" / "symbols.csv"


def rom_data_names(path: Path = SYMBOLS) -> list[tuple[int, str]]:
    """The cartridge addresses symbols.csv names as data, in order."""
    import csv
    out = []
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            address = int(row["address"], 16)
            if row["type"] == "data" and ROM_BASE <= address < ROM_BASE + 0x2000000:
                out.append((address - ROM_BASE, row["name"]))
    return sorted(out)


def named_pieces(lo: int, hi: int, names: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    """The run lo..hi cut at its names: each from its name to the next or to ``hi``."""
    if not 0 <= lo < hi:
        raise ValueError(f"a run from 0x{lo:X} to 0x{hi:X}")
    inside = [(at, name) for at, name in names if lo <= at < hi]
    ends = [at for at, _name in inside[1:]] + [hi]
    return [(at, end, name) for (at, name), end in zip(inside, ends) if end > at]


def named_tables(rom: bytes, extents: list[dict], names: list[tuple[int, str]]) -> list[dict]:
    """The named tables inside what the stores leave open, padding left apart."""
    out = []
    for a, b in merge(extents, len(rom))["gaps"]:
        for lo, hi, padding in split_at_padding(rom[a:b]):
            if not padding:
                out += [extent(s, e, "named tables", name, "declared")
                        for s, e, name in named_pieces(a + lo, a + hi, names)]
    return out


def build(rom: bytes, stores=STORES) -> dict:
    """Every store's extents, laid over the image."""
    extents = [e for store in stores for e in store(rom)]
    if stores is STORES:
        extents += named_tables(rom, extents, rom_data_names())
    laid = merge(extents, len(rom))
    gaps = [describe_gap(rom, a + lo, a + hi)
            for a, b in laid["gaps"]
            for lo, hi, _padding in split_at_padding(rom[a:b])]
    between = [o for o in laid["overlaps"]
               if o["first"].split(":")[0] != o["second"].split(":")[0]]
    padding = sum(g["bytes"] for g in gaps if g["padding"])
    small = sum(g["bytes"] for g in gaps if not g["padding"] and g["bytes"] < LEAST_GAP)
    listed = [g for g in gaps if not g["padding"] and g["bytes"] >= LEAST_GAP]
    slots = gate_slots(rom) if stores is STORES else []
    for gap in listed:
        gap["note"] = note_for(gap, slots)
    by_store: dict[str, dict] = {}
    for e in extents:
        slot = by_store.setdefault(e["store"], {"ranges": 0, "bytes": 0, "computed": 0,
                                                "declared": 0})
        slot["ranges"] += 1
        slot["bytes"] += e["end"] - e["start"]
        slot[e["basis"]] += e["end"] - e["start"]
    for name, slot in by_store.items():
        slot["exported_as"] = exported_as(name)
    return {
        "rom_sha256": hashlib.sha256(rom).hexdigest(), "size": len(rom),
        "covered": laid["covered"],
        "padding": padding,
        "gaps_shorter_than_listed": small,
        "open": sum(g["bytes"] for g in listed),
        "open_without_a_note": [g["start"] for g in listed if g["note"] is None],
        "computed": sum(slot["computed"] for slot in by_store.values()),
        "declared": sum(slot["declared"] for slot in by_store.values()),
        "stores": by_store,
        "overlaps_within_a_store": len(laid["overlaps"]) - len(between),
        "overlaps": between,
        "padding_runs": [g for g in gaps if g["padding"] and g["bytes"] >= LEAST_GAP],
        "track_directory_tail": directory_tail(rom) if stores is STORES else None,
        "open_gaps": listed}


def render_markdown(found: dict) -> str:
    size = found["size"]

    def share(count: int) -> str:
        return f"{count:,} ({100 * count / size:.1f} %)"

    lines = ["# Cartridge map", "",
             "Generated by `scripts/map_cartridge.py`; do not edit.", "",
             f"- image: {size:,} bytes",
             f"- covered by a store: {share(found['covered'])}",
             f"- padding (one repeated byte): {share(found['padding'])}",
             f"- open, in gaps of {LEAST_GAP} bytes or more: {share(found['open'])}",
             f"- open, in shorter gaps: {share(found['gaps_shorter_than_listed'])}",
             f"- overlaps between stores: {len(found['overlaps'])}",
             f"- overlaps within one store: {found['overlaps_within_a_store']}", "",
             "## Stores", "",
             "| Store | Ranges | Bytes | Computed | Declared | Exported as |",
             "|---|---:|---:|---:|---:|---|"]
    for name, slot in sorted(found["stores"].items(), key=lambda kv: -kv[1]["bytes"]):
        lines.append(f"| {name} | {slot['ranges']} | {slot['bytes']:,} | "
                     f"{slot['computed']:,} | {slot['declared']:,} | {slot['exported_as']} |")
    lines += ["", "## Open gaps", "",
              "| From | To | Bytes | Entropy | Looks like | What is known |",
              "|---|---|---:|---:|---|---|"]
    for gap in sorted(found["open_gaps"], key=lambda g: -g["bytes"]):
        lines.append(f"| `0x{gap['start']:06X}` | `0x{gap['end']:06X}` | {gap['bytes']:,} | "
                     f"{gap['entropy']} | {gap['looks_like']} | "
                     f"{gap['note'] or 'nothing'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path, help="the map, as JSON")
    parser.add_argument("--markdown", type=Path, help="the map, as a page")
    parser.add_argument("--gaps", type=int, default=30, help="how many open gaps to print")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    found = build(rom)
    size = found["size"]
    for key in ("covered", "padding", "open", "gaps_shorter_than_listed"):
        print(f"{key:26s} {found[key]:9,d}  {100 * found[key] / size:5.1f} %")
    print(f"of the ranges: {found['computed']:,} bytes computed from the cartridge's "
          f"tables, {found['declared']:,} declared by a tool")
    print(f"overlaps between stores: {len(found['overlaps'])}; within one store: "
          f"{found['overlaps_within_a_store']}")
    for o in found["overlaps"]:
        print(f"  0x{o['start']:06X}-0x{o['end']:06X}  {o['first']}  |  {o['second']}")
    for name, slot in sorted(found["stores"].items(), key=lambda kv: -kv[1]["bytes"]):
        print(f"  {slot['bytes']:9,d}  {name}  ({slot['ranges']} ranges)")
    for gap in sorted(found["open_gaps"], key=lambda g: -g["bytes"])[:args.gaps]:
        print(f"  open 0x{gap['start']:06X}-0x{gap['end']:06X} {gap['bytes']:8,d}  "
              f"H={gap['entropy']:.2f}  {gap['looks_like']}"
              + ("" if gap["note"] else "   (no note)"))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8",
                               newline="\n")
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(render_markdown(found), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
