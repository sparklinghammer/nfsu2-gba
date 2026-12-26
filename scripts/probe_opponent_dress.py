r"""What an opponent wears: its page as stored, and a paint drawn at random.

The player's car is modelled from its save to the race (model spec sections
8dg to 8dm). The other cars of a race are not the player's kind of thing at
all, and this reads them (section 8do).

``the table`` -- ROM ``0x77C750``, 18 records of 12 bytes
    ``+0`` the asset, 752 to 769: a 128 x 100 page, raw. ``+2`` the mesh
    number. ``+4`` the car, copied to the record's ``+0x89``. ``+6`` a value
    of 0, 1 or 2 that none of the table's four readers reads. ``+8`` a word,
    20 in every record, read only by the race that lends the player a car.

``the set-up`` -- the slot loop at ``0x08103C8C``
    An ordinary race gives slots 1 to 3 consecutive records, first + slot.
    Each gets the table's mesh number, asset and car, flag 2, and a zero
    where the player's record holds its staged atlas: an opponent has no
    copy in RAM to paste a part into. It is drawn from its page as the
    cartridge stores it, and its second object is zero: no spoiler.

``the colours`` -- ``0x08100F84``
    A page paints its body from one palette row: ``0xA0``, ``0xB0`` or
    ``0xD0``, by record modulo 3. Rows A and B are each filled with one
    whole paint record -- 16 halfwords, the leading one included -- drawn at
    random from a list of 17 paints at ROM ``0x77C72C``. Row D is the
    player's own paint: every third opponent wears the player's colour. And
    every page's windows are texels ``0xC0`` and ``0xD0``, the two entries
    the player's tint routine rewrites each frame (section 8dj).

EXP-0022, with ``--race``: three races, one or three opponents, two seeds.
Each opponent's record is held against the table, and palette rows A, B and
D against the paint records.

EXP-0023, with ``--link-flag`` (section 8dp): the race that lends the
player a car is the LINK. ``[0x030057D4]`` is set to 1 in two places, each
right after a call to the serial driver's routine that puts SIOCNT in
multiplayer mode. A linked race needs two consoles; what the set-up does
with the flag is seen on one by setting it by hand on the event's screen --
a poke, and the only one. The race is then built with the player's slot
filled from this table, record = the car the player came with, no staged
atlas, rows A, B and D holding paints 0, 1 and 2; about a second later the
game finds no cable and says so.

``--export DIR`` writes the eighteen opponents as textured GLB: the table's
mesh wearing the table's page. The colours are a choice and the manifest
says so: one bank of the track palette, the body row filled with one paint
of the seventeen, untinted glass.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/probe_opponent_dress.py --rom $gbaRom --static
    $gbaPython -I scripts/probe_opponent_dress.py --rom $gbaRom `
        --export assets/native/models/opponents
    $gbaPython -I scripts/probe_opponent_dress.py --rom $gbaRom --race `
        --work-dir $env:TEMP\nfsu2_exp0022 --output experiments/EXP-0022
"""

from __future__ import annotations

import argparse
import hashlib
import json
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
import read_mesh_namers as namers  # noqa: E402

ROM_SHA256 = assets.ROM_SHA256
ROM_BASE = 0x08000000

OPPONENT_TABLE = namers.OPPONENT_TABLE         # 0x77C750
OPPONENT_RECORD = namers.OPPONENT_RECORD       # 12 bytes
OPPONENTS = namers.OPPONENT_COUNT              # 18
FIRST_PAGE = 752
PAGE_SIZE = (128, 100)
TABLE_READERS = (0x1010E8, 0x1027A0, 0x103D28, 0x10404C)   # the literal's four pools
PAINT_LIST = 0x77C72C                          # 17 paints an opponent's row can take
PAINT_LIST_COUNT = 17
PAINT_LIST_LITERAL = 0x10106C
DEFAULT_PAINTS = 0x77C73D                      # 18: a new save's paint for each car
BODY_ROWS = (0xA, 0xB, 0xD)
PLAYER_ROW = 0xD                               # the row the player's paint fills
GLASS = (0xC0, 0xD0)
TRACK_PALETTE = bct.VINYL_PALETTE["track_palette"]          # 0x659B84, five banks
TRACK_BANKS = bct.VINYL_PALETTE["track_banks"]
SLOTS = 4
# The two routines read, pinned whole.
ROUTINES = {
    "race_colours": (0x100F12, 0x101012,
                     "9a630819fc82171957289971a97407467b5ebf165e18e65724d7cf89bca0d1c9"),
    "slot_loop": (0x103C8C, 0x103EAC,
                  "b8b40653228c263b94bcb6156469cd56ca5238593f626f4fafb8eac48882a1d1"),
}
# In RAM.
CONTEXT, ENTITIES_AT, ENTITY = 0x030000C0, 0x3C, 0xA4
PLAYER_INDEX = 0x03000068
SLOT_CARS = 0x03006168
SLOT_PAINTS = 0x03006130
LENT_CAR_FLAG = 0x030057D4                     # set: the race lends the player a car
PALETTE_RAM = 0x05000000
FLAG_ALWAYS_NEAR = 0x02
# EXP-0022: (label, points planted, car progress, garage steps or None).
RACES = (
    ("one opponent", 1023, 8, None),
    ("three opponents", 1023, 127, 2),
    ("three opponents, another seed", 700, 127, 2),
)
RACE_SETTLE = 200
RACE_SAMPLES = 3
RACE_EVERY = 60


def routines(rom: bytes) -> dict:
    """Refuse a cartridge whose two routines are not the ones read."""
    found = {}
    for name, (start, end, digest) in ROUTINES.items():
        if len(rom) < end or hashlib.sha256(rom[start:end]).hexdigest() != digest:
            raise ValueError(f"the {name} routine at 0x{start:06X} is not the one read")
        found[name] = {"start_hex": f"0x{ROM_BASE + start:08X}", "bytes": end - start}
    for at in TABLE_READERS:
        if struct.unpack_from("<I", rom, at)[0] != ROM_BASE + OPPONENT_TABLE:
            raise ValueError(f"no pointer to the opponent table at 0x{at:06X}")
    if struct.unpack_from("<I", rom, PAINT_LIST_LITERAL)[0] != ROM_BASE + PAINT_LIST:
        raise ValueError("the race does not load the paint list where it was read")
    return found


def opponent_records(rom: bytes) -> list[dict]:
    """The table's eighteen records, every field."""
    if len(rom) < OPPONENT_TABLE + OPPONENTS * OPPONENT_RECORD:
        raise ValueError("the opponent table is outside the image")
    mesh_owner = {}
    for car in models.read_cars(rom):
        mesh_owner[car["mesh_number"]] = car["index"]
    out = []
    for index in range(OPPONENTS):
        asset, mesh, car, unread = struct.unpack_from(
            "<4H", rom, OPPONENT_TABLE + index * OPPONENT_RECORD)
        word = struct.unpack_from("<I", rom, OPPONENT_TABLE + index * OPPONENT_RECORD + 8)[0]
        if asset != FIRST_PAGE + index:
            raise ValueError(f"record {index} names asset {asset}, not {FIRST_PAGE + index}")
        if mesh not in mesh_owner:
            raise ValueError(f"record {index}: mesh number {mesh} is no car's")
        if car >= len(mesh_owner):
            raise ValueError(f"record {index}: car {car} outside the car table")
        out.append({"record": index, "asset": asset, "mesh_number": mesh,
                    "object": mesh - 1, "car": car, "car_of_the_mesh": mesh_owner[mesh],
                    "field_6": unread, "word_8": word})
    return out


def byte_list(rom: bytes, at: int, count: int, what: str) -> list[int]:
    """A list of paint numbers; refuses one that names no paint."""
    if not 0 <= at <= len(rom) - count:
        raise ValueError(f"{what} is outside the image")
    values = list(rom[at:at + count])
    if any(value >= bct.PAINT_TABLE["count"] for value in values):
        raise ValueError(f"{what} names a paint past {bct.PAINT_TABLE['count'] - 1}")
    return values


def paint_list(rom: bytes) -> list[int]:
    """The seventeen paints the race draws an opponent's row from."""
    return byte_list(rom, PAINT_LIST, PAINT_LIST_COUNT, "the opponents' paint list")


def default_paints(rom: bytes) -> list[int]:
    """The paint a new save gives each of the eighteen cars."""
    return byte_list(rom, DEFAULT_PAINTS, OPPONENTS, "the default paints")


def paint_row(rom: bytes, paint: int) -> list[int]:
    """One paint record as the race loads it: sixteen halfwords, a whole row."""
    table = bct.PAINT_TABLE
    if not 0 <= paint < table["count"]:
        raise ValueError(f"paint {paint} outside 0..{table['count'] - 1}")
    return list(struct.unpack_from("<16H", rom, table["start"] + paint * table["record_size"]))


def page_census(pixels: bytes) -> dict:
    """What a page's texels ask of the palette: its body row and its glass."""
    if not pixels:
        raise ValueError("a page with no texel")
    rows = Counter(value >> 4 for value in pixels)
    exact = Counter(pixels)
    body = max(BODY_ROWS, key=lambda row: rows[row] - (exact[row << 4]))
    return {"texels_by_row": {f"{row:X}": rows[row] for row in sorted(rows)},
            "body_row": body,
            "glass_texels": {f"0x{entry:02X}": exact[entry] for entry in GLASS},
            "texels_on_entry_0_of_rows_a_and_b": exact[0xA0] + exact[0xB0]}


def static_report(rom: bytes) -> dict:
    """The table, the lists and the pages, with what follows from them."""
    directory = assets.read_directory(rom)
    records = opponent_records(rom)
    pages = []
    for row in records:
        record = directory[row["asset"]]
        if (record["width"], record["height"]) != PAGE_SIZE or record["storage"] != "raw":
            raise ValueError(f"asset {row['asset']} is not a raw 128 x 100 page")
        census = page_census(assets.read_pixels(rom, record))
        pages.append({"record": row["record"], "asset": row["asset"],
                      "class_byte": record["class_byte"], **census})
    by_row = Counter(page["body_row"] for page in pages)
    return {
        "routines": routines(rom),
        "link_flag": link_flag_setters(rom),
        "records": records,
        "paint_list": paint_list(rom),
        "default_paints": default_paints(rom),
        "pages": pages,
        "summary": {
            "records": len(records),
            "records_whose_car_is_not_the_mesh_s": [
                r["record"] for r in records if r["car"] != r["car_of_the_mesh"]],
            "values_of_field_6": sorted({r["field_6"] for r in records}),
            "values_of_word_8": sorted({r["word_8"] for r in records}),
            "body_row_is_the_record_modulo_3": all(
                page["body_row"] == BODY_ROWS[page["record"] % 3] for page in pages),
            "pages_by_body_row": {f"{row:X}": by_row[row] for row in BODY_ROWS},
            "pages_wearing_the_player_s_row": [
                page["record"] for page in pages if page["body_row"] == PLAYER_ROW],
            "pages_with_both_glass_entries": sum(
                1 for page in pages if all(page["glass_texels"].values())),
            "texels_on_entry_0_of_rows_a_and_b": sum(
                page["texels_on_entry_0_of_rows_a_and_b"] for page in pages),
        },
    }


# --- EXP-0022: a race, read --------------------------------------------------

def which_paint(rom: bytes, row: list[int]) -> int | None:
    """The paint record a palette row is, whole; None when it is none."""
    hits = [paint for paint in range(bct.PAINT_TABLE["count"])
            if paint_row(rom, paint) == list(row)]
    return hits[0] if hits else None


def judge_opponent(table: list[dict], slot: dict) -> dict:
    """One opponent's live record against the table: six answers."""
    index = slot["slot_car_byte"]
    if not 0 <= index < len(table):
        return {"a_record_of_the_table": False}
    row = table[index]
    return {
        "a_record_of_the_table": True,
        "asset_is_the_table_s": slot["asset"] == row["asset"],
        "mesh_is_the_table_s": slot["mesh_number"] == row["mesh_number"],
        "car_is_the_table_s": slot["car"] == row["car"],
        "no_staged_atlas": slot["staged_atlas"] == 0,
        "no_second_object": slot["second_object"] == 0,
        "always_near": bool(slot["flags"] & FLAG_ALWAYS_NEAR),
    }


def read_race(core, rom: bytes, table: list[dict]) -> dict:
    """The four slots and the three rows, as the race holds them now."""
    def word(address):
        return struct.unpack("<I", core.read(address, 4))[0]

    player = word(PLAYER_INDEX)
    base = word(CONTEXT + ENTITIES_AT)
    slots = []
    for slot in range(SLOTS):
        record = core.read(base + slot * ENTITY, ENTITY)
        mesh, asset, second = (struct.unpack_from("<h", record, at)[0]
                               for at in (0x36, 0x48, 0x64))
        seen = {"slot": slot, "player": slot == player,
                "flags": struct.unpack_from("<H", record, 0x0A)[0],
                "mesh_number": mesh, "asset": asset, "second_object": second,
                "staged_atlas": struct.unpack_from("<I", record, 0x84)[0],
                "texture_slot": record[0x88], "car": record[0x89],
                "slot_car_byte": core.read(SLOT_CARS + slot, 1)[0]}
        seen["drawn_from_the_table"] = bool(
            slot != player and seen["flags"] and FIRST_PAGE <= asset < FIRST_PAGE + OPPONENTS)
        if seen["drawn_from_the_table"]:
            seen.update(judge_opponent(table, seen))
        slots.append(seen)
    ram = struct.unpack("<256H", core.read(PALETTE_RAM, 512))
    rows = {f"{row:X}": list(ram[row * 16:row * 16 + 16]) for row in BODY_ROWS}
    player_paint = core.read(SLOT_PAINTS + player, 1)[0]
    listed = paint_list(rom)
    paints = {name: which_paint(rom, rows[name]) for name in ("A", "B")}
    return {
        "lent_car_flag": word(LENT_CAR_FLAG),
        "slots": slots,
        "rows": {name: [f"{value:04X}" for value in row] for name, row in rows.items()},
        "row_a_is_paint": paints["A"], "row_b_is_paint": paints["B"],
        "rows_a_and_b_are_whole_paints_of_the_list":
            all(paint in listed for paint in paints.values()),
        "player_paint": player_paint,
        "row_d_shades_are_the_player_s_paint":
            rows["D"][1:] == paint_row(rom, player_paint)[1:],
        "row_d_entry_0_is_the_paint_s_leading_halfword":
            rows["D"][0] == paint_row(rom, player_paint)[0],
    }


def race(rom: bytes, work: Path, label: str, points: int, cars: int,
         steps: int | None) -> dict:
    """EXP-0022, one race: started, left standing, read a few times."""
    import nfs_runtime as rt
    import probe_far_rule as far

    table = opponent_records(rom)
    image = work / "bnfe_opponents.gba"
    image.write_bytes(rom)
    readings = []
    try:
        core = far.standing_race(image, points, cars=cars, garage_steps=steps)
        rt.run_frames(core, RACE_SETTLE)
        for _ in range(RACE_SAMPLES):
            rt.run_frames(core, RACE_EVERY)
            readings.append(read_race(core, rom, table))
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_opponents.*"):
            left.unlink(missing_ok=True)
    return {"label": label, "points": points, "car_progress": cars,
            "garage_steps": steps, "readings": readings}


OPPONENT_ANSWERS = ("a_record_of_the_table", "asset_is_the_table_s", "mesh_is_the_table_s",
                    "car_is_the_table_s", "no_staged_atlas", "no_second_object",
                    "always_near")


def summarise_races(runs: list[dict]) -> dict:
    """The totals of the races read."""
    readings = [reading for run in runs for reading in run["readings"]]
    opponents = [slot for reading in readings for slot in reading["slots"]
                 if slot["drawn_from_the_table"]]
    out = {"races": len(runs), "readings": len(readings),
           "opponents_read": len(opponents)}
    for answer in OPPONENT_ANSWERS:
        out[answer] = sum(1 for slot in opponents if slot.get(answer))
    out["readings_whose_opponents_are_consecutive_records"] = sum(
        1 for reading in readings
        if (lambda found: found == list(range(found[0], found[0] + len(found))) if found
            else False)([slot["slot_car_byte"] for slot in reading["slots"]
                         if slot["drawn_from_the_table"]]))
    out["readings_whose_rows_a_and_b_are_listed_paints"] = sum(
        1 for reading in readings if reading["rows_a_and_b_are_whole_paints_of_the_list"])
    out["readings_whose_row_d_is_the_player_s_paint"] = sum(
        1 for reading in readings if reading["row_d_shades_are_the_player_s_paint"])
    out["readings_where_row_d_keeps_the_leading_halfword"] = sum(
        1 for reading in readings
        if reading["row_d_entry_0_is_the_paint_s_leading_halfword"])
    out["pairs_of_paints_seen"] = sorted(
        {(reading["row_a_is_paint"], reading["row_b_is_paint"]) for reading in readings},
        key=str)
    out["first_records_seen"] = sorted(
        {min(slot["slot_car_byte"] for slot in reading["slots"]
             if slot["drawn_from_the_table"])
         for reading in readings
         if any(slot["drawn_from_the_table"] for slot in reading["slots"])})
    return out


# --- the race that lends a car: the link (section 8dp) -----------------------
#
# The set-up has a second branch, taken when [0x030057D4] is set: the
# player's slot is filled from this table too. Two routines store 1 there,
# each right after calling the serial driver: the flag is "a link session is
# open". A linked race needs two consoles; what the branch does can be seen
# on one by setting the flag by hand before the race loads -- a POKE, and
# labelled as one. The game then builds the race, finds no cable and says so.
LINK_FLAG = LENT_CAR_FLAG
LINK_RECORD = 0x03005944           # the record the player's slot takes, in a link
SERIAL_OPEN = 0x133C18             # writes 0x2000 to SIOCNT: multiplayer mode
SIOCNT = 0x04000128
PROFILE_NAME = 0x03005530
LINK_SETTERS = (0x10957E, 0x1098EA)        # bl serial_open ; ldr ; movs #1 ; str
LINK_PAINTS = (0, 1, 2)            # what rows A, B and D take in a link
PAINT_WORD = 0x030000B4
GAME_CONTEXT = 0x030058AC
CONTEXT_WORD_8 = 0x373             # where the table's word at +8 goes
SHADOW_PALETTE = 0x0300594C        # a pointer: the palette before the fade
SCREEN_BYTE = 0x03006080
FORCED = (("car 0", None), ("car 6", 2), ("car 14", 3))    # (label, garage steps)
FORCED_FRAMES = 60                 # run on after the walk's own, all watched


def bl_target(rom: bytes, at: int) -> int | None:
    """Where a Thumb ``bl`` at this offset goes, or None when it is not one."""
    if not 0 <= at <= len(rom) - 4:
        raise ValueError(f"0x{at:X} is outside the image")
    high, low = struct.unpack_from("<2H", rom, at)
    if high & 0xF800 != 0xF000 or low & 0xF800 != 0xF800:
        return None
    offset = (high & 0x7FF) << 12 | (low & 0x7FF) << 1
    if offset & 0x400000:
        offset -= 0x800000
    return at + 4 + offset


def literal_of(rom: bytes, at: int) -> int | None:
    """The word a Thumb ``ldr rd, [pc, #n]`` at this offset loads, or None."""
    word = struct.unpack_from("<H", rom, at)[0]
    if word & 0xF800 != 0x4800:
        return None
    return struct.unpack_from("<I", rom, ((at + 4) & ~3) + (word & 0xFF) * 4)[0]


def link_flag_setters(rom: bytes) -> dict:
    """The two places that set the flag, each just after opening the serial port.

    Refuses a cartridge where either is not ``bl serial_open ; ldr r1, =flag ;
    movs r0, #1 ; str r0, [r1]``, or where the routine called does not load
    SIOCNT.
    """
    if literal_of(rom, SERIAL_OPEN + 4) != SIOCNT:
        raise ValueError("the routine at 0x%06X does not load SIOCNT" % SERIAL_OPEN)
    found = []
    for at in LINK_SETTERS:
        loads, one, store = struct.unpack_from("<3H", rom, at + 4)
        if (bl_target(rom, at) != SERIAL_OPEN or literal_of(rom, at + 4) != LINK_FLAG
                or loads >> 8 != 0x49 or one != 0x2001 or store != 0x6008):
            raise ValueError(f"no setter of the link flag at 0x{at:06X}")
        found.append(f"0x{ROM_BASE + at + 8:08X}")
    return {"stores_of_one": found,
            "each_follows_a_call_to": f"0x{ROM_BASE + SERIAL_OPEN:08X}",
            "which_writes": f"0x2000 to SIOCNT (0x{SIOCNT:08X})"}


def judge_lent(table: list[dict], seen: dict) -> dict:
    """The player's record in a forced link race, against the table.

    The record it is held against is the one the slot's byte numbers: in a
    link that byte is the car the player came with. Two more things the
    code would do later -- copy that byte to ``LINK_RECORD`` (``0x08103EF4``)
    and set the paint word to the car modulo 3 (``0x0810274A``) -- are read
    and reported, not judged: the forced race ends before they are seen.
    """
    index = seen["slot_car_byte"]
    if not 0 <= index < len(table):
        return {"a_record_of_the_table": False}
    row = table[index]
    return {
        "a_record_of_the_table": True,
        "asset_is_the_table_s": seen["asset"] == row["asset"],
        "mesh_is_the_table_s": seen["mesh_number"] == row["mesh_number"],
        "car_is_the_table_s": seen["car"] == row["car"],
        "no_staged_atlas": seen["staged_atlas"] == 0,
        "no_second_object": seen["second_object"] == 0,
        "rows_are_paints_0_1_2": tuple(seen["rows_are_paints"]) == LINK_PAINTS,
        "word_8_reached_the_context": seen["context_word_8"] == row["word_8"] & 0xFF,
    }


def every_frame(runtime, see):
    """While open, ``runtime.run_frames`` steps one frame at a time and calls ``see``."""
    import contextlib

    @contextlib.contextmanager
    def patched():
        real = runtime.run_frames

        def one_at_a_time(core, count, keys=0):
            for _ in range(count):
                real(core, 1, keys)
                see(core)

        runtime.run_frames = one_at_a_time
        try:
            yield
        finally:
            runtime.run_frames = real

    return patched()


def forced_link_race(rom: bytes, work: Path, label: str, steps: int | None,
                     frames: int = FORCED_FRAMES) -> dict:
    """EXP-0023, one run: the link flag set by hand before a career race loads."""
    import nfs_runtime as rt
    import probe_far_rule as far

    table = opponent_records(rom)
    image = work / "bnfe_link_flag.gba"
    image.write_bytes(rom)

    def word(core, address):
        return struct.unpack("<I", core.read(address, 4))[0]

    world, screens, armed = [], [], []

    def set_the_flag(core):
        far._write(core, LINK_FLAG, struct.pack("<I", 1))
        armed.append(True)

    def see(core):
        if not armed:
            return
        frame = len(armed) - 1
        armed.append(True)
        screen = core.read(SCREEN_BYTE, 1)[0]
        if not screens or screens[-1][1] != screen:
            screens.append((frame, screen))
        base = word(core, CONTEXT + ENTITIES_AT)
        if not 0x02000000 <= base < 0x02040000:
            return
        player = word(core, PLAYER_INDEX)
        record = core.read(base + player * ENTITY, ENTITY)
        asset = struct.unpack_from("<h", record, 0x48)[0]
        if not FIRST_PAGE <= asset < FIRST_PAGE + OPPONENTS:
            return
        shadow = word(core, SHADOW_PALETTE)
        rows = struct.unpack("<256H", core.read(shadow, 512)) \
            if 0x02000000 <= shadow < 0x03008000 else (0,) * 256
        others = []
        for slot in range(SLOTS):
            if slot != player:
                other = core.read(base + slot * ENTITY, ENTITY)
                others.append(struct.unpack_from("<h", other, 0x48)[0])
        seen = {
            "frame": frame, "flag": word(core, LINK_FLAG),
            "slot_car_byte": core.read(SLOT_CARS + player, 1)[0],
            "asset": asset,
            "mesh_number": struct.unpack_from("<h", record, 0x36)[0],
            "second_object": struct.unpack_from("<h", record, 0x64)[0],
            "staged_atlas": struct.unpack_from("<I", record, 0x84)[0],
            "car": record[0x89],
            "link_record": word(core, LINK_RECORD),
            "paint_word": word(core, PAINT_WORD),
            "profile_car": word(core, 0x03005880),
            "rows_are_paints": [which_paint(rom, list(rows[row * 16:row * 16 + 16]))
                                for row in BODY_ROWS],
            "context_word_8": core.read(word(core, GAME_CONTEXT) + CONTEXT_WORD_8, 1)[0],
            "other_slots_assets": others,
        }
        seen.update(judge_lent(table, seen))
        world.append(seen)

    try:
        with every_frame(rt, see):
            core = far.standing_race(image, cars=127, garage_steps=steps,
                                     before_the_start=set_the_flag)
            rt.run_frames(core, frames)
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        for left in work.glob("bnfe_link_flag.*"):
            left.unlink(missing_ok=True)
    return {"label": label, "garage_steps": steps,
            "frames_watched_from_the_poke": len(armed) - 1,
            "frames_with_the_player_from_the_table": len(world),
            "first": world[0] if world else None,
            "last": world[-1] if world else None,
            "frames_where_the_record_answers_hold": sum(
                1 for frame in world if all(frame.get(a) for a in RECORD_ANSWERS)),
            "frames_where_all_ten_hold": sum(
                1 for frame in world if all(frame.get(a) for a in LENT_ANSWERS)),
            "screens": [list(pair) for pair in screens]}


# What the slot loop settles at once, and what the colours add a few frames on.
RECORD_ANSWERS = ("a_record_of_the_table", "asset_is_the_table_s", "mesh_is_the_table_s",
                  "car_is_the_table_s", "no_staged_atlas", "no_second_object")
LENT_ANSWERS = RECORD_ANSWERS + ("rows_are_paints_0_1_2", "word_8_reached_the_context")


def summarise_forced(runs: list[dict]) -> dict:
    """The totals of the forced runs, by their last world frame."""
    seen = [run["last"] for run in runs if run["last"]]
    out = {"runs": len(runs), "runs_that_built_a_race": len(seen),
           "world_frames": [run["frames_with_the_player_from_the_table"] for run in runs],
           "player_assets": [frame["asset"] for frame in seen],
           "player_records": [frame["slot_car_byte"] for frame in seen]}
    for answer in LENT_ANSWERS:
        out[answer] = sum(1 for frame in seen if frame.get(answer))
    out["world_frames_where_the_record_answers_hold"] = [
        run["frames_where_the_record_answers_hold"] for run in runs]
    out["world_frames_where_all_ten_hold"] = [
        run["frames_where_all_ten_hold"] for run in runs]
    out["last_screens"] = [run["screens"][-1][1] if run["screens"] else None
                           for run in runs]
    return out


# --- the export --------------------------------------------------------------

def opponent_palette(rom: bytes, paint: int, bank: int = 1) -> list[tuple]:
    """A palette an opponent's page can be shown through: 256 RGBA entries.

    One bank of the track palette, the three body rows each filled with the
    paint -- whichever row the page uses, it finds it -- and the glass as the
    tint routine leaves untinted glass at the garage's angle.
    """
    if not 0 <= bank < TRACK_BANKS:
        raise ValueError(f"the track palette has {TRACK_BANKS} banks, not a bank {bank}")
    start = TRACK_PALETTE + bank * bct.VINYL_PALETTE["bank_bytes"]
    entries = list(struct.unpack_from("<256H", rom, start))
    row = paint_row(rom, paint)
    for body in BODY_ROWS:
        entries[body * 16:body * 16 + 16] = row
    glass = bct.tint_colours(rom, 0, bct.GARAGE_TINT_ANGLE, bct.sine_table(rom))
    for entry, value in zip(GLASS, glass):
        entries[entry] = value
    return [bct.bgr555_rgba(value) for value in entries]


def export(rom: bytes, out_dir: Path, bank: int = 1) -> dict:
    """Eighteen GLB: each record's mesh wearing its page."""
    from gba3dkit.glb import write_glb
    from gba3dkit.glb_validate import validate_glb
    from gba3dkit.ir import Material, Mesh, Node, Primitive, SceneAsset, Texture

    directory = assets.read_directory(rom)
    objects = models.read_objects(rom)
    listed = paint_list(rom)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for row in opponent_records(rom):
        record = directory[row["asset"]]
        pixels = assets.read_pixels(rom, record)
        census = page_census(pixels)
        paint = listed[row["record"] % len(listed)]
        palette = opponent_palette(rom, paint, bank)
        rgba = bytearray()
        for value in pixels:
            rgba += bytes(palette[value])
        built = models.build_object(rom, objects[row["object"]], flip=True)
        name = f"opponent{row['record']:02d}_obj{row['object']:03d}"
        scene = SceneAsset(
            name=name,
            textures=[Texture(
                name=f"nfsu2_asset{row['asset']:04d}", width=record["width"],
                height=record["height"], rgba=bytes(rgba),
                extras={"asset_id": row["asset"],
                        "rom_offset_hex": f"0x{record['offset']:07X}",
                        "storage": record["storage"]})],
            materials=[Material(name="nfsu2_opponent", base_color_texture=0,
                                double_sided=False, unlit=True)],
            meshes=[Mesh(name=name, primitives=[Primitive(
                positions=built["positions"], indices=built["triangles"],
                texcoords0=built["uvs"], material=0)])],
            nodes=[Node(name=name, mesh=0)], roots=[0],
            extras={"source_rom_sha256": hashlib.sha256(rom).hexdigest(),
                    "opponent_record": row["record"],
                    "paired_by": "the opponent table at ROM 0x77C750",
                    "uv_mapping": "UV 0..1 addresses the whole 128 x 100 page"})
        scene.validate()
        path = out_dir / f"{name}.glb"
        write_glb(path, scene)
        blob = path.read_bytes()
        check = validate_glb(blob)
        entries.append({
            **row, "glb": path.name, "sha256": hashlib.sha256(blob).hexdigest(),
            "structural_validation_ok": check.valid, "structural_errors": check.errors,
            "page": {"asset": row["asset"], "size": list(PAGE_SIZE),
                     "body_row": f"0x{census['body_row']:X}0"},
            "paint_shown": paint,
        })
    manifest = {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "what": "the eighteen opponents: the table's mesh wearing the table's page",
        "geometry_and_texels": "read from the cartridge; an opponent has no staged "
                               "copy, so the page is worn as stored",
        "colours": {
            "status": "PRESENTATION -- the game draws the body row's paint at random",
            "track_palette_bank": bank,
            "body_paint": "record modulo 17 into the list at ROM 0x77C72C; in a race "
                          "rows A and B take two paints of that list at random and "
                          "row D is the player's own paint",
            "glass": "untinted, at the garage's angle; in a race it is the player's "
                     "tint and the player's angle",
        },
        "opponents": entries,
    }
    (out_dir / "opponents_manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="read the cartridge only and print the summary")
    parser.add_argument("--export", type=Path,
                        help="write the eighteen opponents as GLB to this directory")
    parser.add_argument("--bank", type=int, default=1,
                        help="the track palette bank an export is shown through: a city's number + 1")
    parser.add_argument("--race", action="store_true",
                        help="EXP-0022: three races, each opponent held against the table")
    parser.add_argument("--link-flag", action="store_true",
                        help="EXP-0023: set the link flag by hand before a career "
                             "race loads, and read the player's slot while the race "
                             "exists")
    parser.add_argument("--work-dir")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"ROM hash mismatch: {digest}")
    report = {"rom_sha256": digest, "cartridge": static_report(rom)}
    print("table:", report["cartridge"]["summary"])
    print("paint list:", report["cartridge"]["paint_list"])
    if args.export:
        manifest = export(rom, args.export, args.bank)
        valid = sum(1 for entry in manifest["opponents"]
                    if entry["structural_validation_ok"])
        print(f"exported {len(manifest['opponents'])} opponents, {valid} valid, "
              f"to {args.export}")
    if args.race:
        if not args.work_dir or not args.output:
            parser.error("--race needs --work-dir and --output")
        import probe_car_atlas_map as garage

        work = garage.resolve_work_dir(args.work_dir)
        runs = [race(rom, work, *spec) for spec in RACES]
        report["races"] = {"summary": summarise_races(runs), "runs": runs}
        print("races:", report["races"]["summary"])
        args.output.mkdir(parents=True, exist_ok=True)
        path = args.output / "opponent_dress.json"
        path.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print("wrote", path)
    if args.link_flag:
        if not args.work_dir or not args.output:
            parser.error("--link-flag needs --work-dir and --output")
        import probe_car_atlas_map as garage

        work = garage.resolve_work_dir(args.work_dir)
        runs = [forced_link_race(rom, work, label, steps) for label, steps in FORCED]
        forced = {"rom_sha256": digest, "link_flag": report["cartridge"]["link_flag"],
                  "poke": f"0x{LINK_FLAG:08X} set to 1 on the event's screen, before "
                          "the press that loads the race; nothing else written",
                  "summary": summarise_forced(runs), "runs": runs}
        print("forced link flag:", forced["summary"])
        args.output.mkdir(parents=True, exist_ok=True)
        path = args.output / "link_flag.json"
        path.write_text(json.dumps(forced, indent=1) + "\n", encoding="utf-8")
        print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
