r"""EXP-0015: name every range of the part table, in the garage.

Section 8df read the table that places the rims: 18 cars, 104 pairs each,
of which only the 19 rim pairs were identified. This probe names the rest.

What the code says (model spec section 8dg). The car set-up at
``0x0810355C`` reads one byte of the profile per kind of part and draws
the placements of one pair into the atlas as decoded, before the ramps:

    byte  1 -> pairs  0..11   paste        (0x0814793C)
    byte  2 -> pairs 12..23   paste
    byte  3 -> pairs 24..29   paste
    byte  9 -> pairs 30..35   spare 0x0F..0x1F and 0   (0x08147B44)
    byte  6 -> pairs 62..103  spare 0x10..0x1F and 0
    byte 10 -> pairs 55..60   paste
    (the ramps)
    byte 11 -> pair  61       only where 0xC1, + 0x90  (0x08147C54)

and for cars 0 and 7 none of this: a fixed pair, their livery.

What the garage says: each of its menus is walked to a choice, and the
atlas the game has staged is compared, whole, with
``build_car_texture.dress_atlas`` given the kind and the choice the walk
should have reached. The menu's own name -- FRONT BUMPER, VINYLS, NEONS --
is thereby the range's. The rim block is read too, so the RIMS menu names
the rim of each step.

The garage previews a choice without writing it to the profile, through a
second routine (it calls the same three pastes, at ``0x0810753A`` to
``0x08107612``; not read).
The profile bytes are therefore read from the set-up's code, and the
ranges and rules from the garage; one race checks the set-up path itself,
on the livery of car 0.

EXP-0016, with ``--colours`` (model spec section 8dh): where the vinyls and
the neons get their colours. Palette RAM is read at each press of RIGHT on
the VINYLS, NEON and TINTS screens. A vinyl turns out to have no ramp of
its own -- entries ``0xE0`` to ``0xFF`` never move, and they are thirty
colours every scene palette of the cartridge holds -- and the neons have
six colours of five shades, stored after the paints at ``0x1F2938`` and
chosen by profile byte 11. The tints write two palette entries with a
colour that is stored nowhere as such; that is recorded, not explained.

EXP-0018, with ``--tints`` (section 8dj): the explanation. The routine at
``0x08100290`` takes halfword 12 of the paint record the tint numbers and
writes it to palette entries ``0xC0`` and ``0xD0`` times a factor out of
32 -- the sine of an angle for one, its cosine for the other, held between
16 and 28. The garage's TINTS list is walked from end to end and both
entries are held against ``build_car_texture.tint_colours`` at each of its
48 tints; then a race is watched, where the angle moves.

EXP-0021, with ``--race-looks`` (section 8dm): the parts, driven. The save
keeps what a car looks like in eleven fields of its first six bytes
(``decode_save.CAR_LOOK_FIELDS``); three saves are planted with a look, the
garage's list is stepped to a car and the career's drag race started with
it. In the garage and at twelve points of the race the player's car is
read whole: the 51-byte record against the save, the staged atlas against
``dress_atlas``, the second object against the spoiler, palette entries
209 to 223 against the paint, the neon strip and the two glass entries
against their rules. One of the three is car 0, which has a livery.

Nothing is written to RAM and the cartridge image is not patched; a planted
save is a save, with its checksum.

Limits: two cars of 18 in the garage, an emulator, the choices listed in
WALKS. A walk is a fixed sequence of presses; a walk that lands elsewhere
shows as a mismatch, not as a wrong name.

Usage, from the project's root (the work directory must be outside it):

    $gbaPython -I scripts/probe_part_table.py --rom $gbaRom --static
    $gbaPython -I scripts/probe_part_table.py --rom $gbaRom `
        --work-dir $env:TEMP\nfsu2_parts --output experiments/EXP-0015
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_car_texture as bct  # noqa: E402
import nfs_lzss  # noqa: E402
import probe_rim_blit as rims  # noqa: E402

ROM_SHA256 = bct.ROM_SHA256

# The routines read, each pinned whole (first byte, end, SHA-256).
ROUTINES = {
    "set_up": (0x10355C, 0x103BFC,
               "a793657d5e6aff83df347a2d347745a1a929115825b72956a4ff2acbab3858cc"),
    "paste": (0x14793C, 0x147A36,
              "422f6cbf3598cb91ad036ff674f3098a6e0b52ced89e4776af114fe7502fe856"),
    "spare": (0x147B44, 0x147C54,
              "4f267abe3741d2a0a7fd36598db1ca4e4f6454bf3219e80043c57a3e70778a69"),
    "only": (0x147C54, 0x147D60,
             "a03fdba177542b087bc7f8a12ff7d7a97a7e750cca56c4fc553fdc40495c62f8"),
}

# Where the set-up loads each range's base, and the profile byte it has just
# read: literal address -> (value, kind). A base is the pair BEFORE the
# range's first, because the byte is 1-based -- except the livery's.
BASES = {
    0x103690: (0x08782B28, "livery of car 0: pair 0"),
    0x10371C: (0x08782B88, "livery of car 7: pair 24"),
    0x10379C: (0x08782B8C, "livery of car 7: pair 25"),
    0x103838: (0x08782B24, "front_bumper"),
    0x1038C8: (0x08782B54, "rear_bumper"),
    0x103958: (0x08782B84, "side_skirt"),
    0x1039E8: (0x08782B9C, "hood_scoop"),
    0x103A80: (0x08782C1C, "vinyl"),
    0x103B18: (0x08782C00, "roof_scoop"),
    0x103BC0: (0x08782C1C, "neons"),
}

# The byte each loop reads: a ``movs r0, #n`` followed by ``ldrsb r0, [r2, r0]``.
BYTE_READS = {
    0x1037C4: 1, 0x10385E: 2, 0x1038EE: 3, 0x10397E: 9, 0x103A16: 6,
    0x103AAE: 10,
}
NEON_READ = 0x103B56          # movs r0, #0xb ; ldrsb r0, [r2, r0]
LIVERY_WORD = 0x030058F8      # 0 or 7 selects a livery for cars 0 and 7
PLAYER_INDEX = rims.PLAYER_INDEX
SLOT_CARS = 0x03006168        # one signed byte a slot: the car's index
STAGED_ATLAS = 0x03006174

# Garage walks. VISUAL offers AERODYNAMICS, ACCESSORIES, PAINTS, VINYLS;
# AERODYNAMICS lists six parts in AERO order, ACCESSORIES lists a colour,
# RIMS and NEONS. Each entry: (label, garage steps, menu, entry, presses,
# what dress_atlas should be given).
AERO = ["front_bumper", "rear_bumper", "side_skirt", "spoiler", "hood_scoop",
        "roof_scoop"]
ACCESSORY_RIMS, ACCESSORY_NEONS = 1, 2


def default_walks() -> list[dict]:
    walks = []

    def add(garage_steps, menu, entry, presses, parts, rim=0):
        walks.append({"garage_steps": garage_steps, "menu": menu, "entry": entry,
                      "presses": presses, "parts": parts, "rim": rim})

    add(1, "aero", 0, 0, {})
    for kind, choices in (("front_bumper", (1, 2, 5, 12)), ("rear_bumper", (1, 7, 12)),
                          ("side_skirt", (1, 6)), ("spoiler", (1,)),
                          ("hood_scoop", (1, 6)), ("roof_scoop", (1, 6))):
        for choice in choices:
            add(1, "aero", AERO.index(kind), choice,
                {} if kind == "spoiler" else {kind: choice})
    for choice in (1, 2, 4, 20, 42):
        add(1, "vinyls", 0, choice, {"vinyl": choice})
    add(1, "accessories", ACCESSORY_NEONS, 1, {"neons": 1})
    add(1, "accessories", ACCESSORY_NEONS, 4, {"neons": 4})
    for rim in (0, 1, 2, 7, 18):
        add(1, "accessories", ACCESSORY_RIMS, rim, {}, rim)
    # another car, so that a position read from the wrong row would show
    add(0, "aero", 0, 1, {"front_bumper": 1})
    add(0, "vinyls", 0, 1, {"vinyl": 1})
    return walks


def routines(rom: bytes) -> dict:
    """Refuse a cartridge whose part routines are not the ones read."""
    found = {}
    for name, (start, end, digest) in ROUTINES.items():
        got = hashlib.sha256(rom[start:end]).hexdigest()
        if got != digest:
            raise ValueError(f"the {name} routine at 0x{start:06X} is not the one read")
        found[name] = {"start_hex": f"0x{0x08000000 + start:08X}", "bytes": end - start}
    table = bct.PART_TABLE["start"] + 0x08000000
    for at, (value, kind) in BASES.items():
        got = struct.unpack_from("<I", rom, at)[0]
        if got != value:
            raise ValueError(f"the base at 0x{at:06X} is 0x{got:08X}, not 0x{value:08X}")
        if kind in bct.PARTS:
            part = bct.PARTS[kind]
            first = part["first_pair"] - (0 if part.get("one_pair") else 1)
            if value != table + 4 * first:
                raise ValueError(f"{kind}: base 0x{value:08X} is not pair {first}")
    for at, byte in BYTE_READS.items():
        if struct.unpack_from("<2H", rom, at) != (0x2000 | byte, 0x5610):
            raise ValueError(f"no read of profile byte {byte} at 0x{at:06X}")
    if struct.unpack_from("<2H", rom, NEON_READ) != (0x200B, 0x5610):
        raise ValueError(f"no read of profile byte 11 at 0x{NEON_READ:06X}")
    read = {byte for byte in BYTE_READS.values()} | {11}
    told = {part["profile_byte"] for part in bct.PARTS.values()}
    if read != told:
        raise ValueError(f"the code reads bytes {sorted(read)}, PARTS says {sorted(told)}")
    return found


def table_census(rom: bytes) -> dict:
    """What the table holds, counted over every car."""
    import extract_assets

    directory = extract_assets.read_directory(rom)
    kinds = {}
    for kind, part in bct.PARTS.items():
        placed = Counter()
        assets = set()
        for car in range(bct.PART_TABLE["cars"]):
            if car in bct.LIVERY:
                continue
            for choice in range(1, part["choices"] + 1):
                for place in bct.part_choice(rom, car, kind, choice):
                    placed[place["x"] >= 0] += 1
                    if place["x"] >= 0:
                        assets.add(place["asset_id"])
        kinds[kind] = {"choices": part["choices"],
                       "placements_in_an_atlas": placed[True],
                       "placements_nowhere": placed[False],
                       "distinct_assets": len(assets),
                       "asset_classes": sorted({directory[a]["class_byte"] for a in assets})}
    liveries = {}
    for car, pairs in bct.LIVERY.items():
        liveries[str(car)] = {
            "pairs": list(pairs),
            "assets": sorted({p["asset_id"] for pair in pairs
                              for p in bct.part_placements(rom, car, pair)}),
            "placements_elsewhere_in_its_row": sum(
                1 for pair in range(bct.PART_TABLE["pairs"])
                if pair not in pairs and not (
                    bct.PART_TABLE["first_rim_pair"] <= pair
                    < bct.PART_TABLE["first_rim_pair"] + bct.PART_TABLE["rim_choices"])
                for p in bct.part_placements(rom, car, pair) if p["x"] >= 0)}
    named = bct.vinyl_names(rom)
    vinyl_class = [r for r in directory[1:] if r["class_byte"] in bct.VINYL_KEYS]
    first = {entry["id"] for entry in bct.decal_assets(rom)}
    raw = {entry["id"] for entry in bct.raw_vinyl_assets(rom)}
    return {
        "kinds": kinds,
        "liveries": liveries,
        "vinyl_class_records": len(vinyl_class),
        "vinyls_of_the_first_census": len(first),
        "vinyls_stored_raw": sorted(raw),
        "vinyls_named_by_a_choice": sum(
            1 for names in named.values() if any(n.startswith("vinyl") for n in names)),
        "vinyls_named_by_a_livery": sorted(
            a for a, names in named.items() if any("livery" in n for n in names)),
        "vinyl_class_records_that_are_no_vinyl": sorted(
            r["id"] for r in vinyl_class if r["id"] not in first | raw),
        "vinyls_named_by_nothing": sorted((first | raw) - set(named)),
    }


def static_report(rom: bytes) -> dict:
    return {"routines": routines(rom), "table": table_census(rom),
            "colour_routines": colour_routines(rom), "colours": colour_census(rom),
            "tint_routine": tint_routine(rom)}


def press(runtime, core, keys: list[str], idle: int = 150, hold: int = 10) -> None:
    for key in keys:
        runtime.tap(core, key, hold=hold)
        runtime.run_frames(core, idle)


def walk(runtime, garage, core, step: dict) -> None:
    """From power-on to one choice of one garage menu."""
    garage.walk_script(core, None, "parts")
    garage.walk_to_garage(core, step["garage_steps"])
    if step["menu"] == "vinyls":
        garage.walk_to_vinyls(core, step["presses"])
        return
    for key, idle, hold in garage.VINYL_WALK[:9]:       # ... UPGRADE, VISUAL
        runtime.tap(core, key, hold=hold)
        runtime.run_frames(core, idle)
    if step["menu"] == "aero":
        press(runtime, core, ["A"] + ["DOWN"] * step["entry"] + ["A"]
              + ["RIGHT"] * step["presses"])
    elif step["menu"] == "accessories":
        press(runtime, core, ["DOWN", "A"] + ["DOWN"] * step["entry"] + ["A"]
              + ["RIGHT"] * step["presses"])
    else:
        raise ValueError(f"unknown menu {step['menu']!r}")


def staged(core) -> dict | None:
    """The car the garage or a race has staged for the player's slot."""
    def word(address):
        return struct.unpack("<I", core.read(address, 4))[0]
    try:
        slot = word(PLAYER_INDEX)
        car = struct.unpack("b", core.read(SLOT_CARS + slot, 1))[0]
        atlas = word(STAGED_ATLAS)
        if not (0 <= car < len(bct.CAR_STREAMS)
                and 0x02000000 <= atlas <= 0x02040000 - bct.ATLAS_BYTES):
            return None
        found = {"car": car, "atlas": core.read(atlas, bct.ATLAS_BYTES),
                 "livery_word": word(LIVERY_WORD)}
        live = rims.Reader(core, b"").state()
        found["angle"] = live["angle"] if live else None
        found["rim_block"] = live["rim"] if live else None
        return found
    except ValueError:
        return None


def compare(rom: bytes, now: dict, parts: dict, rim: int) -> dict:
    """A staged atlas against the model for the choices a walk aimed at."""
    car = now["car"]
    expected, info = bct.dress_atlas(rom, car, parts, rim=rim)
    plain, _ = bct.dress_atlas(rom, car, {}, rim=None)
    inside = rims.squares(bct.rim_placement(rom, car, rim)["wheels"])
    away = rims.differing(now["atlas"], expected)
    rim_asset = None
    if now["rim_block"] is not None:
        for asset_id in bct.RIM_ASSET_IDS:
            payload, _ = nfs_lzss.decode(rom, bct.asset_entry(rom, asset_id)["offset"])
            if bct.stage_rim(payload[:len(now["rim_block"])]) == now["rim_block"]:
                rim_asset = asset_id
    return {
        "car": car,
        "bytes_unlike_the_stored_atlas_outside_the_wheels": sum(
            1 for i in rims.differing(now["atlas"], plain) if i not in inside),
        "bytes_unlike_the_model": len(away),
        "of_them_outside_the_wheels": sum(1 for i in away if i not in inside),
        "rim_asset_staged": rim_asset,
        "wheel_angle": now["angle"],
        "texels_the_model_left_past_the_atlas": info["texels_past_the_atlas"],
    }


def garage_census(rom: bytes, work: Path, rom_path: Path, walks: list[dict]) -> list[dict]:
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    image = work / "nfsu2_parts.gba"
    found = []
    try:
        for step in walks:
            shutil.copyfile(rom_path, image)
            core, _ = rt.open_core(image, "")
            walk(rt, garage, core, step)
            now = staged(core)
            core.lib.retro_unload_game()
            core.lib.retro_deinit()
            entry = {k: step[k] for k in ("garage_steps", "menu", "entry", "presses")}
            entry["aimed_at"] = {"parts": step["parts"], "rim": step["rim"]}
            if now is None:
                entry["staged"] = None
            else:
                entry.update(compare(rom, now, step["parts"], step["rim"]))
            found.append(entry)
            print(f"{step['menu']} {step['entry']} x{step['presses']} "
                  f"(garage {step['garage_steps']}): "
                  f"{entry.get('bytes_unlike_the_model', 'no car')} bytes unlike the model")
    finally:
        for leftover in work.glob("nfsu2_parts.*"):
            leftover.unlink()
    return found


def race_livery(rom: bytes, work: Path, rom_path: Path, frames: int = 120) -> dict:
    """The career's drag event: the set-up path itself, on car 0's livery."""
    import nfs_runtime as rt
    import probe_far_rule as far

    image = work / "nfsu2_parts.gba"
    shutil.copyfile(rom_path, image)
    try:
        core = far.standing_race(image)
        rt.run_frames(core, frames)
        now = staged(core)
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for leftover in work.glob("nfsu2_parts.*"):
            leftover.unlink()
    if now is None:
        return {"staged": None}
    car = now["car"]
    inside = rims.squares(bct.rim_placement(rom, car)["wheels"])
    report = {"car": car, "livery_word": now["livery_word"]}
    for label, livery in (("with_its_livery", True), ("without", False)):
        model, _ = bct.dress_atlas(rom, car, {}, rim=None, livery=livery)
        report[f"bytes_unlike_the_model_{label}_outside_the_wheels"] = sum(
            1 for i in rims.differing(now["atlas"], model) if i not in inside)
    return report


# --- EXP-0016: the colours (model spec section 8dh) -------------------------
#
# The routine that loads a car's own palette entries, and the one that tells
# it the neon colour, pinned like the others.
COLOUR_ROUTINES = {
    "car_colours": (0x1042E0, 0x1043A8, "c4be28a8ec0a2b9a0c589f76e4aa2f946460d24d667782cc2a7d869d1dfbd3eb"),
    "neon_byte": (0x102E60, 0x102EB2, "585af0201d9f66d559fdc31ed34ff3f41ff48a99060b09559d3beea841d259c6"),
}
NEON_LITERAL = 0x1043A4       # the neon table's record 0, halfword 11
SLOT_NEONS = 0x03006134       # one signed byte a slot: the neon colour, 0 = none
PALETTE_RAM = 0x05000000
TINT_ENTRIES = (0xC0, 0xD0)

# Three walks, each to a screen and then RIGHT a number of times, palette RAM
# read at every step: (label, menu, entry, steps).
COLOUR_WALKS = [
    ("vinyls", "vinyls", 0, 6),
    ("neons", "accessories", ACCESSORY_NEONS, 7),
    ("tints", "accessories", 0, 6),
]


def colour_routines(rom: bytes) -> dict:
    """Refuse a cartridge whose colour routines are not the ones read."""
    found = {}
    for name, (start, end, digest) in COLOUR_ROUTINES.items():
        got = hashlib.sha256(rom[start:end]).hexdigest()
        if got != digest:
            raise ValueError(f"the {name} routine at 0x{start:06X} is not the one read")
        found[name] = {"start_hex": f"0x{0x08000000 + start:08X}", "bytes": end - start}
    table = bct.NEON_TABLE
    want = 0x08000000 + table["start"] + 2 * table["first_halfword"]
    got = struct.unpack_from("<I", rom, NEON_LITERAL)[0]
    if got != want:
        raise ValueError(f"the neon literal is 0x{got:08X}, not 0x{want:08X}")
    return found


def colour_census(rom: bytes) -> dict:
    """What the cartridge holds for the vinyls and the neons."""
    table = bct.VINYL_PALETTE
    vinyl = bct.vinyl_palette(rom)
    first = 2 * table["first_entry"]
    differing = set()
    for bank in range(table["track_banks"]):
        at = table["track_palette"] + bank * table["bank_bytes"] + first
        other = struct.unpack_from(f"<{table['entries']}H", rom, at)
        differing.update(table["first_entry"] + k for k in range(table["entries"])
                         if other[k] != vinyl[k])
    neons = bct.neon_ramps(rom)
    after = bct.NEON_TABLE["start"] + bct.NEON_TABLE["count"] * bct.NEON_TABLE["record_size"]
    return {
        "vinyl_colours_bgr555": [f"0x{v:04X}" for v in vinyl],
        "palettes_holding_them": 1 + table["track_banks"],
        "entries_that_differ_between_palettes": [f"0x{e:02X}" for e in sorted(differing)],
        "distinct_vinyl_colours": len({v for k, v in enumerate(vinyl)
                                       if table["first_entry"] + k not in table["keys"]}),
        "neon_colours": [{"colour": n["colour"], "record_hex": f"0x{n['record_offset']:07X}",
                          "shades_bgr555": [f"0x{v:04X}" for v in n["shades"]]}
                         for n in neons],
        "record_after_the_neons_is_filler": all(
            v == bct.NEON_TABLE["filler"]
            for v in struct.unpack_from("<16H", rom, after)),
    }


def palette_entries(core) -> tuple[int, ...]:
    return struct.unpack("<256H", core.read(PALETTE_RAM, 512))


def colour_walk(rom: bytes, work: Path, rom_path: Path, label: str, menu: str,
                entry: int, steps: int) -> list[dict]:
    """One screen of the garage, palette RAM read at each press of RIGHT."""
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    image = work / "nfsu2_parts.gba"
    shutil.copyfile(rom_path, image)
    vinyl = bct.vinyl_palette(rom)
    table = bct.VINYL_PALETTE
    neons = bct.neon_ramps(rom)
    first = bct.NEON_TABLE["first_entry"]
    found = []
    try:
        core, _ = rt.open_core(image, "")
        walk(rt, garage, core, {"garage_steps": 1, "menu": menu, "entry": entry,
                                "presses": 0})
        for step in range(steps + 1):
            if step:
                press(rt, core, ["RIGHT"])
            ram = palette_entries(core)
            slot = struct.unpack("<I", core.read(PLAYER_INDEX, 4))[0]
            neon_byte = struct.unpack("b", core.read(SLOT_NEONS + slot, 1))[0]
            shown = tuple(ram[first:first + bct.NEON_TABLE["shades"]])
            found.append({
                "screen": label,
                "step": step,
                "vinyl_entries_unlike_the_cartridge": [
                    f"0x{table['first_entry'] + k:02X}" for k in range(table["entries"])
                    if ram[table["first_entry"] + k] != vinyl[k]],
                "neon_byte": neon_byte,
                "neon_entries_bgr555": [f"0x{v:04X}" for v in shown],
                "neon_record_shown": next(
                    (n["colour"] for n in neons if tuple(n["shades"]) == shown), None),
                "neon_entries_are_zero": not any(shown),
                "tint_entries_bgr555": [f"0x{ram[e]:04X}" for e in TINT_ENTRIES],
            })
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for leftover in work.glob("nfsu2_parts.*"):
            leftover.unlink()
    return found


def summarise_colours(found: list[dict]) -> dict:
    vinyl_steps = [e for e in found if e["screen"] == "vinyls"]
    neon_steps = [e for e in found if e["screen"] == "neons"]
    tint_steps = [e for e in found if e["screen"] == "tints"]
    return {
        "readings": len(found),
        "readings_with_the_cartridge_s_vinyl_colours": sum(
            1 for e in found if not e["vinyl_entries_unlike_the_cartridge"]),
        "vinyl_steps_read": len(vinyl_steps),
        "neon_steps_where_the_record_is_the_byte_s": sum(
            1 for e in neon_steps
            if e["neon_byte"] > 0 and e["neon_record_shown"] == e["neon_byte"]),
        "readings_without_neons": sum(1 for e in found if e["neon_byte"] <= 0),
        "of_them_with_five_zeros": sum(
            1 for e in found if e["neon_byte"] <= 0 and e["neon_entries_are_zero"]),
        "of_them_before_any_press": sum(
            1 for e in found if e["neon_byte"] <= 0 and not e["neon_entries_are_zero"]
            and e["step"] == 0),
        "neon_bytes_seen": sorted({e["neon_byte"] for e in neon_steps}),
        "tint_colours_seen": sorted({e["tint_entries_bgr555"][1] for e in tint_steps}),
        "tint_steps_where_both_entries_agree": sum(
            1 for e in tint_steps
            if e["tint_entries_bgr555"][0] == e["tint_entries_bgr555"][1]),
        "tint_steps_read": len(tint_steps),
    }


def capture_colours(rom: bytes, palette_file: Path) -> dict:
    """A captured palette against the cartridge's vinyl and neon colours."""
    raw = Path(palette_file).read_bytes()
    if len(raw) < 512:
        raise SystemExit(f"palette shorter than 512 bytes: {palette_file}")
    ram = struct.unpack("<256H", raw[:512])
    table = bct.VINYL_PALETTE
    vinyl = bct.vinyl_palette(rom)
    first = bct.NEON_TABLE["first_entry"]
    shown = tuple(ram[first:first + bct.NEON_TABLE["shades"]])
    return {
        "palette": str(palette_file),
        "vinyl_entries_unlike_the_cartridge": [
            f"0x{table['first_entry'] + k:02X}" for k in range(table["entries"])
            if ram[table["first_entry"] + k] != vinyl[k]],
        "neon_record_it_holds": next(
            (n["colour"] for n in bct.neon_ramps(rom) if tuple(n["shades"]) == shown), None),
    }


# --- EXP-0018: the window tint (model spec section 8dj) ---------------------
TINT_ROUTINE = (0x100290, 0x10040E, "7802a9098bab3b21933a88f405e79fabdc0803eae6fc55e6649707637ebc69d4")
TINT_TABLE_LITERAL = 0x100300          # the colour array's base, 0x081F2138
TINT_ARRAY_BASE = 0x081F2138
TINT_OFFSET = 0x218                    # movs r3, #0x86 ; lsls r3, r3, #2
TINT_OFFSET_AT = 0x1002C4
TINT_PROFILE_READ = 0x10D46A           # ldrb r0, [r0, #8]: the profile's tint
TINT_WORD = 0x03005590                 # the tint the routine reads
SLOT_TINTS = 0x03006154                # one byte a slot
VIEW_ANGLE = 0x030060A8                # the angle of the routine's second mode
ENTITY_HEADING = 0x2C                  # ... and of its first: the car's, >> 8
TINT_LIST_PRESSES = 51                 # past the end of a 48-entry list
TINT_RACE_FRAMES = 900
TINT_LAG_FRAMES = 8                    # the palette follows the angle a few frames late


def tint_routine(rom: bytes) -> dict:
    """Refuse a cartridge whose tint routine is not the one read."""
    start, end, digest = TINT_ROUTINE
    if hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError(f"the tint routine at 0x{start:06X} is not the one read")
    if struct.unpack_from("<I", rom, TINT_TABLE_LITERAL)[0] != TINT_ARRAY_BASE:
        raise ValueError("the tint routine does not load the colour array")
    if struct.unpack_from("<2H", rom, TINT_OFFSET_AT) != (0x2386, 0x009B):
        raise ValueError("the tint routine's offset into a record is not 0x218")
    record = TINT_ARRAY_BASE - 0x08000000 + TINT_OFFSET - bct.PAINT_TABLE["start"]
    if record != 2 * bct.TINT["halfword"]:
        raise ValueError(f"offset 0x218 is byte {record} of a paint record, "
                         f"not halfword {bct.TINT['halfword']}")
    if struct.unpack_from("<H", rom, TINT_PROFILE_READ)[0] != 0x7A00:
        raise ValueError("the profile's tint is not read at byte 8")
    return {"start_hex": f"0x{0x08000000 + start:08X}", "bytes": end - start,
            "tints": bct.PAINT_TABLE["count"],
            "source_halfword": bct.TINT["halfword"],
            "factor_bounds": [bct.TINT["factor_min"], bct.TINT["factor_max"]],
            "profile_byte": bct.TINT["profile_byte"]}


def glass(core, rom: bytes) -> dict:
    """What the tint routine reads and what it left in the palette."""
    def word(address):
        return struct.unpack("<I", core.read(address, 4))[0]
    slot = word(PLAYER_INDEX)
    entity = word(rims.CONTEXT + rims.ENTITIES_AT) + rims.ENTITY * slot
    heading = None
    if 0x02000000 <= entity < 0x02040000 - rims.ENTITY:
        heading = struct.unpack("<i", core.read(entity + ENTITY_HEADING, 4))[0] >> 8
    ram = palette_entries(core)
    return {"tint": word(TINT_WORD), "slot_tint": core.read(SLOT_TINTS + slot, 1)[0],
            "view_angle": word(VIEW_ANGLE), "heading": heading,
            "entries": tuple(ram[e] for e in bct.TINT["entries"])}


def tint_walk(rom: bytes, work: Path, rom_path: Path) -> list[dict]:
    """The garage's TINTS list from its first entry past its last."""
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    image = work / "nfsu2_parts.gba"
    shutil.copyfile(rom_path, image)
    sine = bct.sine_table(rom)
    found = []
    try:
        core, _ = rt.open_core(image, "")
        walk(rt, garage, core, {"garage_steps": 1, "menu": "accessories", "entry": 0,
                                "presses": 0})
        for step in range(TINT_LIST_PRESSES + 1):
            if step:
                press(rt, core, ["RIGHT"])
            now = glass(core, rom)
            valid = 0 <= now["tint"] < bct.PAINT_TABLE["count"]
            want = (bct.tint_colours(rom, now["tint"], now["view_angle"], sine)
                    if valid else None)
            found.append({
                "step": step, "tint": now["tint"], "slot_tint": now["slot_tint"],
                "view_angle": now["view_angle"],
                "entries_bgr555": [f"0x{v:04X}" for v in now["entries"]],
                "source_bgr555": f"0x{bct.tint_source(rom, now['tint']):04X}" if valid else None,
                "as_the_rule_says": want == now["entries"],
            })
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for leftover in work.glob("nfsu2_parts.*"):
            leftover.unlink()
    return found


def summarise_tints(found: list[dict]) -> dict:
    tints = [e["tint"] for e in found]
    return {
        "readings": len(found),
        "readings_as_the_rule_says": sum(1 for e in found if e["as_the_rule_says"]),
        "tints_seen": len(set(tints)),
        "first_and_last_tint": [min(tints), max(tints)] if tints else None,
        "the_list_steps_by_one_and_stops": tints == [min(k, max(tints))
                                                     for k in range(len(tints))],
        "view_angles": sorted({e["view_angle"] for e in found}),
        "readings_where_both_entries_agree": sum(
            1 for e in found if e["entries_bgr555"][0] == e["entries_bgr555"][1]),
        "slot_byte_follows": all(e["slot_tint"] == e["tint"] for e in found),
    }


def tint_race(rom: bytes, work: Path, rom_path: Path,
              frames: int = TINT_RACE_FRAMES) -> dict:
    """The race the title screen leads to: the two entries, frame by frame.

    The routine has two modes -- the car's heading, the view's angle -- and
    the palette is written when a frame is drawn, a few frames after the
    angle moved. A frame is "explained" when either angle, as read on that
    frame or one of the few before, gives exactly the pair in the palette.
    """
    import nfs_runtime as rt
    import probe_car_atlas_map as garage

    image = work / "nfsu2_parts.gba"
    shutil.copyfile(rom_path, image)
    sine = bct.sine_table(rom)
    lags = Counter()
    pairs = Counter()
    tints = Counter()
    recent: list[dict] = []
    read = producible = 0
    table = {}
    for angle in range(bct.TURN):
        table.setdefault(bct.tint_colours(rom, 0, angle, sine), angle)
    try:
        core, _ = rt.open_core(image, "")
        for _label, key, idle in garage.SCRIPT[:-1]:
            if key:
                rt.tap(core, key)
            rt.run_frames(core, idle)
        for _ in range(frames):
            rt.run_frames(core, 1)
            now = glass(core, rom)
            if now["heading"] is None:
                continue
            read += 1
            tints[now["tint"]] += 1
            pairs[now["entries"]] += 1
            recent = (recent + [now])[-TINT_LAG_FRAMES:]
            lag = next((n for n, then in enumerate(reversed(recent))
                        if now["entries"] in (
                            bct.tint_colours(rom, now["tint"], then["view_angle"], sine),
                            bct.tint_colours(rom, now["tint"], then["heading"], sine))),
                       None)
            lags[lag] += 1
            if now["tint"] == 0:
                producible += now["entries"] in table
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for leftover in work.glob("nfsu2_parts.*"):
            leftover.unlink()
    return {
        "frames_read": read,
        "tints": {str(k): v for k, v in sorted(tints.items())},
        "frames_explained_on_the_same_frame": lags[0],
        "frames_explained_within_the_lag": sum(v for k, v in lags.items() if k is not None),
        "frames_not_explained": lags[None],
        "lag_frames_allowed": TINT_LAG_FRAMES,
        "frames_whose_pair_some_angle_gives": producible,
        "distinct_pairs": len(pairs),
        "pairs_seen": [[f"0x{a:04X}", f"0x{b:04X}", n] for (a, b), n in pairs.most_common()],
    }


# --- EXP-0021: a save that carries parts, raced (model spec section 8dm) ----
#
# Every walk above previews a choice in the garage; none drives it. A save
# is planted with a look -- decode_save.with_car_look -- and the career's
# drag race is started with the car the garage showed. In the garage and
# then in the race the player's car is read whole and held against the
# model: the atlas, the second object, the paint, the neons, the glass.
A_CHOICE_OF_EACH = {"front_bumper": 3, "rear_bumper": 5, "side_skirt": 2, "spoiler": 4,
                    "rim": 7, "vinyl": 9, "paint": 20, "tint": 5, "hood_scoop": 2,
                    "roof_scoop": 3, "neons": 4}
THE_LAST_OF_EACH = {"front_bumper": 12, "rear_bumper": 12, "side_skirt": 6,
                    "spoiler": 19, "rim": 18, "vinyl": 42, "paint": 47, "tint": 47,
                    "hood_scoop": 6, "roof_scoop": 6, "neons": 6}
# (label, entries the garage's list is stepped, the look every car is given)
RACE_LOOKS = (
    ("car 6, a choice of each", 2, A_CHOICE_OF_EACH),
    ("car 14, the last of each", 3, THE_LAST_OF_EACH),
    ("car 0, a livery car", 0, A_CHOICE_OF_EACH),
)
RACE_LOOK_SETTLE = 120                 # frames after the race's start, before reading
RACE_LOOK_EVERY = 20                   # frames between two readings
RACE_LOOK_SAMPLES = 12
RACE_LOOK_PROGRESS = 127               # the save's car progress: every car unlocked
SLOT_PAINTS = 0x03006130               # one byte a slot: the paint
PROFILE_RECORD = 51
SPOILER_BASE = 42                      # second object = the spoiler byte + 42
NEON_ENTRIES = (0x9B, 0xA0)
SCREEN_BYTE = 0x03006080
RACE_MODE = 0x030058A0


def look_parts(car: int, look: dict) -> dict:
    """What ``dress_atlas`` is to be given for a look: a livery car takes none."""
    if car in bct.LIVERY:
        return {}
    return {kind: look[kind] for kind in bct.PARTS if look.get(kind)}


def judge_look(look: dict, seen: dict) -> dict:
    """Hold one reading against the look its save was given: five answers."""
    spoiler = look.get("spoiler", 0)
    return {
        "record_is_the_save_s": all(
            seen["record"].get(name) == value for name, value in look.items()),
        "second_object_is_the_spoiler":
            abs(seen["second_object"]) == (SPOILER_BASE + spoiler if spoiler else 0),
        "paint_is_the_save_s": seen["paint_in_the_palette"] == look.get("paint", 0),
        "neon_is_the_save_s": seen["neon_in_the_palette"] == look.get("neons", 0),
        "atlas_is_the_model_s": seen["bytes_unlike_the_model"] == 0,
    }


def pick(candidates: list[int], wanted: int) -> int | None:
    """The record a palette run is: the wanted one if it is among them.

    Two records may hold the same shades; then the palette cannot tell them
    apart and the one asked for is as good an answer as the other.
    """
    if wanted in candidates:
        return wanted
    return candidates[0] if candidates else None


def read_look(core, rom: bytes, look: dict, sine, runtime) -> dict | None:
    """The player's car as the game holds it now, against a look.

    Steps the core a few frames, one at a time, to collect the angles the
    glass may have been computed from: the palette follows them late.
    """
    import decode_save as sv

    def word(address):
        return struct.unpack("<I", core.read(address, 4))[0]

    angles = set()
    for _ in range(TINT_LAG_FRAMES):
        runtime.run_frames(core, 1)
        now = glass(core, rom)
        angles.update(a for a in (now["heading"], now["view_angle"]) if a is not None)
    now = staged(core)
    if now is None:
        return None
    car = now["car"]
    slot = word(PLAYER_INDEX)
    entity = word(rims.CONTEXT + rims.ENTITIES_AT) + rims.ENTITY * slot
    mesh, second = (struct.unpack("<h", core.read(entity + at, 2))[0]
                    for at in (0x36, 0x64))
    record = core.read(word(rims.PROFILES) + PROFILE_RECORD * word(rims.PROFILE_INDEX)
                       + sv.CAR_LOOK_RECORD_AT, len(sv.CAR_LOOK_FIELDS))
    ram = palette_entries(core)
    first = bct.PAINT_TABLE["first_shade_entry"]
    shades = list(ram[first:first + bct.PAINT_TABLE["shades"]])
    paints = [p["index"] for p in bct.paint_ramps(rom) if list(p["shades"]) == shades]
    strip = list(ram[NEON_ENTRIES[0]:NEON_ENTRIES[1]])
    neons = [n["colour"] for n in bct.neon_ramps(rom) if list(n["shades"]) == strip]
    pair = glass(core, rom)
    against = compare(rom, now, look_parts(car, look), look.get("rim", 0))
    seen = {
        "car": car,
        "screen": core.read(SCREEN_BYTE, 1)[0],
        "race_mode": core.read(RACE_MODE, 1)[0],
        "record": {name: record[k] for k, (name, _) in enumerate(sv.CAR_LOOK_FIELDS)},
        "mesh_number": mesh,
        "second_object": second,
        "bytes_unlike_the_model": against["bytes_unlike_the_model"],
        "of_them_outside_the_wheels": against["of_them_outside_the_wheels"],
        "bytes_unlike_the_stored_atlas_outside_the_wheels":
            against["bytes_unlike_the_stored_atlas_outside_the_wheels"],
        "rim_asset_staged": against["rim_asset_staged"],
        "wheel_angle": against["wheel_angle"],
        "slot_paint": core.read(SLOT_PAINTS + slot, 1)[0],
        "paint_in_the_palette": pick(paints, look.get("paint", 0)),
        "slot_neon": core.read(SLOT_NEONS + slot, 1)[0],
        "neon_in_the_palette": 0 if not any(strip) else pick(neons, look.get("neons", 0)),
        "tint_word": pair["tint"],
        "glass": list(pair["entries"]),
        "glass_as_the_rule_gives": tuple(pair["entries"]) in {
            bct.tint_colours(rom, look.get("tint", 0), angle, sine) for angle in angles},
    }
    seen.update(judge_look(look, seen))
    return seen


def race_with_a_look(rom: bytes, work: Path, rom_path: Path, label: str, steps: int,
                     look: dict, samples: int = RACE_LOOK_SAMPLES) -> dict:
    """EXP-0021, one run: plant the look, show the car in the garage, race it."""
    import decode_save as sv
    import nfs_runtime as rt
    import probe_far_rule as far

    sv.car_look_unpacker(rom)
    image = work / "nfsu2_parts.gba"
    shutil.copyfile(rom_path, image)
    sine = bct.sine_table(rom)
    in_garage, raced = [], []
    try:
        core = far.standing_race(
            image, cars=RACE_LOOK_PROGRESS,
            doctor=lambda save: sv.with_car_look(save, look), garage_steps=steps,
            in_the_garage=lambda core: in_garage.append(
                read_look(core, rom, look, sine, rt)))
        rt.run_frames(core, RACE_LOOK_SETTLE)
        for _ in range(samples):
            rt.run_frames(core, RACE_LOOK_EVERY)
            raced.append(read_look(core, rom, look, sine, rt))
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for leftover in work.glob("nfsu2_parts.*"):
            leftover.unlink()
    return {"label": label, "garage_steps": steps, "look": dict(look),
            "garage": in_garage[0] if in_garage else None, "race": raced}


LOOK_ANSWERS = ("record_is_the_save_s", "atlas_is_the_model_s",
                "second_object_is_the_spoiler", "paint_is_the_save_s",
                "neon_is_the_save_s", "glass_as_the_rule_gives")


def summarise_race_looks(runs: list[dict]) -> dict:
    """The totals of the planted looks, the garage and the race apart."""
    def tally(readings: list) -> dict:
        read = [r for r in readings if r is not None]
        out = {"readings": len(readings), "with_a_car_staged": len(read)}
        for answer in LOOK_ANSWERS:
            out[answer] = sum(1 for r in read if r[answer])
        return out

    raced = [r for run in runs for r in run["race"]]
    return {
        "runs": len(runs),
        "cars_raced": sorted({r["car"] for r in raced if r is not None}),
        "garage": tally([run["garage"] for run in runs]),
        "race": tally(raced),
        "second_objects_in_the_race": sorted({r["second_object"] for r in raced
                                              if r is not None}),
        "livery_cars_with_a_second_object": sorted(
            {r["car"] for r in raced
             if r is not None and r["car"] in bct.LIVERY and r["second_object"]}),
    }


def summarise(found: list[dict]) -> dict:
    staged_ones = [e for e in found if "bytes_unlike_the_model" in e]
    return {
        "walks": len(found),
        "walks_that_staged_a_car": len(staged_ones),
        "walks_the_model_reproduces_to_the_byte": sum(
            1 for e in staged_ones if e["bytes_unlike_the_model"] == 0),
        "walks_that_changed_the_atlas_outside_the_wheels": sum(
            1 for e in staged_ones
            if e["bytes_unlike_the_stored_atlas_outside_the_wheels"]),
        "cars": sorted({e["car"] for e in staged_ones}),
        "rim_assets_staged": sorted({e["rim_asset_staged"] for e in staged_ones
                                     if e["rim_asset_staged"] is not None}),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only; no emulator")
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--colours", action="store_true",
                        help="EXP-0016: read palette RAM on the VINYLS, NEONS and "
                             "TINTS screens instead of walking the parts")
    parser.add_argument("--tints", action="store_true",
                        help="EXP-0018: walk the garage's TINTS list and a race, "
                             "holding the two glass entries against the tint rule")
    parser.add_argument("--capture-palette", type=Path, default=None,
                        help="a 512-byte palette capture to hold against the "
                             "cartridge's vinyl and neon colours")
    parser.add_argument("--no-race", action="store_true",
                        help="skip the race that checks car 0's livery")
    parser.add_argument("--race-looks", action="store_true",
                        help="EXP-0021: plant saves that carry parts and race them, "
                             "holding the car against the model in the garage and "
                             "in the race")
    args = parser.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch.\n  expected {ROM_SHA256}\n  actual   {digest}")
    report = {"rom_sha256": digest, "cartridge": static_report(rom)}
    if args.capture_palette:
        report["captured_palette"] = capture_colours(rom, args.capture_palette)
    if args.static:
        print(json.dumps(report, indent=2))
        return 0
    if not args.work_dir or not args.output:
        parser.error("--work-dir and --output are needed unless --static")

    import probe_car_atlas_map as garage

    work = garage.resolve_work_dir(args.work_dir)
    if args.race_looks:
        import decode_save as sv

        runs = []
        for label, steps, look in RACE_LOOKS:
            runs.append(race_with_a_look(rom, work, args.rom, label, steps, look))
            print(f"{label}: garage and {len(runs[-1]['race'])} race readings")
        report["save_loader"] = sv.car_look_unpacker(rom)
        report["race_looks"] = {"summary": summarise_race_looks(runs), "runs": runs}
        print(report["race_looks"]["summary"])
        out_dir = Path(args.output)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "race_looks.json"
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("wrote", path)
        return 0
    if args.tints:
        listed = tint_walk(rom, work, args.rom)
        raced = tint_race(rom, work, args.rom)
        report["tints"] = {"garage": {"summary": summarise_tints(listed),
                                      "readings": listed},
                           "race": raced}
        print("garage:", report["tints"]["garage"]["summary"])
        print("race:", {k: v for k, v in raced.items() if k != "pairs_seen"})
        out_dir = Path(args.output)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "tints.json"
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("wrote", path)
        return 0
    if args.colours:
        found = []
        for label, menu, entry, steps in COLOUR_WALKS:
            found += colour_walk(rom, work, args.rom, label, menu, entry, steps)
            print(f"{label}: {steps + 1} readings")
        report["garage_colours"] = {"summary": summarise_colours(found),
                                    "readings": found}
        out_dir = Path(args.output)
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / "colours.json"
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("wrote", path)
        return 0
    found = garage_census(rom, work, args.rom, default_walks())
    report["garage"] = {"summary": summarise(found), "walks": found}
    if not args.no_race:
        report["race"] = race_livery(rom, work, args.rom)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "part_table.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
