r"""Look for the menus' pictures in the running game, by their palette indices.

Section 8dw left 54 small pictures of the menus unsettled: 47 that nothing
found in the code reaches, five shown in a program state's bank, and two
named where no screen is. A static reading cannot tell an unused picture
from one drawn by a path not found. The running game can. (Model spec
section 8dx, EXP-0028.)

``how a picture is looked for``
    The menus draw into a mode-4 bitmap, which holds palette indices -- the
    same bytes a picture stores. So a picture is looked for with no palette
    at all: at the place where most of its texels are equal. It is **seen**
    when every texel but the key is equal. A picture of 64 texels or more
    with six in ten equal is noted as seen *in part* -- text is drawn over
    many -- and settles nothing: one digit is most of another. The palette
    RAM is read *beside* a hit, and says which bank the picture was under.

``what is looked for``
    Every small 8-bit picture with texels enough to mean something. A
    picture taller than the screen is a strip of glyphs: it is cut at the
    period its blank rows keep, and its cells are looked for one by one.

``where``
    Several routes, each a boot and a list of presses; ``wander`` routes
    press keys drawn from a fixed generator. At every look the program's
    state (the byte at ``0x03006080``, section 8dw) and, in the front end,
    the screen (``+0x412`` of the context) are read, so a hit names the
    state or screen it was seen in -- and the walk as a whole says which
    bank each state and screen was seen under.

The routes write nothing to the game's memory. Four boot with a save
image placed in the cartridge's save memory before the first frame -- a
profile, as a player's cartridge would hold one -- and say so.

``--forced`` (the second half of EXP-0028)
    The walk reaches a third of the 42 screens. The forced tour reaches
    each of them with **a poke**: from the main menu it writes the request
    for a change of screen that the game's own routines write (the one at
    ``0x08126A34`` is read for it) -- the screen left to ``+0x415`` of the
    context, the screen asked for to ``+0x412``, the pending cursor and
    scroll to ``+0x3F9``, ``+0x3FC`` and ``+0x3FD``, a fade-out of -16 to
    ``0x030057DC`` and the pending flag 1 to ``+0x416``. The front end then
    loads the screen's background and bank and runs its handler, as it
    does for any change. A screen entered this way did not get there by
    its own menu: what it draws is what its handler draws on entry, and
    nothing is claimed about how a player reaches it.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/find_pictures_on_screen.py --rom $gbaRom --static
    $gbaPython -I scripts/find_pictures_on_screen.py --rom $gbaRom `
        --work-dir $env:TEMP\nfsu2_exp0028 --output experiments/EXP-0028
    $gbaPython -I scripts/find_pictures_on_screen.py --rom $gbaRom --forced `
        --work-dir $env:TEMP\nfsu2_exp0028 --output experiments/EXP-0028
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import export_screen_pictures as pictures  # noqa: E402
import read_picture_sites as sites  # noqa: E402

ROM_SHA256 = pictures.ROM_SHA256
SCREEN = pictures.SCREEN
STATE_AT = 0x03006080                  # the program's state (section 8dw)
CONTEXT_POINTER = 0x030058AC
SCREEN_AT = 0x412                      # the front end's screen, a signed byte
DISPCNT = 0x04000000
PALETTE_RAM = 0x05000000
PAGES = (0x06000000, 0x0600A000)       # mode 4's two frames
BITMAP_MODE = 4

FADE_AT = 0x030057DC                   # the front end's fade: -16 fades out
PENDING_AT = 0x416                     # a change of screen is asked for
LEFT_AT = 0x415                        # the screen being left
PENDING_CURSOR = (0x3F9, 0x3FC, 0x3FD)  # copied to +0x3F8, +0x3FA, +0x3FB on entry
FADE_OUT = -16
SCREEN_REQUEST = (0x126A34, 0x126ACC,
                  "152d644f6ae9018c2e069fa0cccf813075e80df3550f1423ed87272efd40e969")                # the game's own "back": the request it writes

LOOK_EVERY = 4                         # frames between two looks
MATCH_LEAST_SHARE = 0.6                # of a picture's texels, to be noted "in part"
PART_LEAST_TEXELS = 64                 # a smaller picture is noted only when whole
# A match in part is beyond doubt when this much of the picture is there: a
# digit is most of another digit, a panel of a hundred colours is not most
# of anything else.
PART_SURE_TEXELS = 512
PART_SURE_INDICES = 16
# One look can be the frame a change of screen leaves behind: the bitmap is
# still the screen left, the context already names the next. A sighting
# counts from two.
LEAST_LOOKS = 2
ANCHORS = 3                            # runs a search starts from
CANDIDATES = 400                       # places scored for one picture in one look
# A whole picture is looked for when it has this much to recognise it by.
LEAST_TEXELS = 12
LEAST_INDICES = 2
LEAST_RUN = 3
# A strip's cell, likewise; a full stop is not evidence of a font.
CELL_LEAST_TEXELS = 14
PERIODS = range(6, 33)                 # glyph heights tried for a strip
PERIOD_LEAST_SHARE = 0.75              # of the cells blank on one row
STRIP_LOOKS = 10                       # looks spent on strips in one context

# The generator the wander routes draw their keys from: fixed, so a route is
# the same presses every run.
WANDER_KEYS = ("A",) * 6 + ("DOWN",) * 5 + ("B",) * 2 + ("RIGHT",) * 3 + (
    "UP", "LEFT", "START", "L", "R")
WANDER_PRESS_EVERY = 48
LCG = (1103515245, 12345, 1 << 31)


# --- What is looked for -------------------------------------------------------

def glyph_period(indices: bytes, width: int, height: int) -> int | None:
    """The height of a strip's cells: the period one of whose rows is mostly blank.

    Glyphs stacked in a strip leave a blank row between them. The cell's
    height is the shortest period dividing the height one of whose rows is
    blank in ``PERIOD_LEAST_SHARE`` of the cells -- the shortest, because
    twice the true period passes the same test. None when no period does.
    """
    if width < 1 or height < 1 or len(indices) != width * height:
        raise ValueError(f"{len(indices)} indices are not a picture of {width} x {height}")
    blank = [not any(indices[y * width:(y + 1) * width]) for y in range(height)]
    for period in PERIODS:
        if height % period or height // period < 2:
            continue
        share = max(sum(blank[y] for y in range(phase, height, period)) / (height // period)
                    for phase in range(period))
        if share >= PERIOD_LEAST_SHARE:
            return period
    return None


def strip_cells(indices: bytes, width: int, height: int, period: int) -> list[tuple]:
    """A strip's cells with texels enough to look for: (cell, indices)."""
    if period < 1 or height % period:
        raise ValueError(f"a strip of {height} rows is not cells of {period}")
    out = []
    for cell in range(height // period):
        data = indices[cell * period * width:(cell + 1) * period * width]
        if sum(1 for value in data if value) >= CELL_LEAST_TEXELS:
            out.append((cell, data))
    return out


def targets(rom: bytes, records: list[dict]) -> dict[int, dict]:
    """What can be looked for: each small picture whole, or a strip by its cells.

    A picture that cannot be looked for is kept, with the reason.
    """
    out = {}
    for record in records:
        if record["storage"] != "rows":
            continue
        width, height = record["width"], record["height"]
        data = pictures.pixels(rom, record)
        inked = [value for value in data if value]
        row = {"size": [width, height], "texels": len(inked), "indices": len(set(inked)),
               "used": sorted(set(inked))}
        if height > SCREEN[1] or width > SCREEN[0]:
            period = glyph_period(data, width, height)
            if period is None:
                row.update(kind="none", why="taller than the screen, and no period")
            else:
                cells = strip_cells(data, width, height, period)
                row.update(kind="strip", period=period, cells=cells, cell_count=len(cells))
        else:
            run = pictures.longest_run(data, width, height)
            if len(inked) < LEAST_TEXELS:
                row.update(kind="none", why=f"{len(inked)} texels")
            elif len(set(inked)) < LEAST_INDICES:
                row.update(kind="none", why="one colour: it would be found anywhere")
            elif run is None or run[2] < LEAST_RUN:
                row.update(kind="none", why="no run of texels to start from")
            else:
                row.update(kind="whole", data=data)
        out[record["index"]] = row
    return out


def anchors(indices: bytes, width: int, height: int) -> list[tuple[int, int, int]]:
    """Up to ``ANCHORS`` runs of texels to start a search from: (row, column, length).

    The longest run of each row, longest first, from rows apart from one
    another -- so that text drawn over one part of a picture leaves another
    anchor whole.
    """
    if width < 1 or height < 1 or len(indices) != width * height:
        raise ValueError(f"{len(indices)} indices are not a picture of {width} x {height}")
    rows = []
    for y in range(height):
        run = pictures.longest_run(indices[y * width:(y + 1) * width], width, 1)
        if run is not None and run[2] >= LEAST_RUN:
            rows.append((run[2], -y, run[1]))
    apart = max(1, height // (ANCHORS + 1))
    out: list[tuple[int, int, int]] = []
    for length, minus_y, column in sorted(rows, reverse=True):
        if all(abs(-minus_y - row) >= apart for row, _column, _length in out):
            out.append((-minus_y, column, length))
        if len(out) == ANCHORS:
            break
    return out


def find_most(bitmap: bytes, screen: tuple[int, int], indices: bytes, width: int,
              height: int, least: float = MATCH_LEAST_SHARE) -> tuple[int, int, float] | None:
    """Where most of a picture lies in a bitmap: (x, y, share of its texels equal).

    Index 0 is the key and is not counted. The best place whose share is at
    least ``least``; None when there is none.
    """
    across, down = screen
    if len(bitmap) != across * down:
        raise ValueError(f"{len(bitmap)} bytes are not a bitmap of {across} x {down}")
    if not 0 < least <= 1:
        raise ValueError(f"a share of {least}")
    inked = sum(1 for value in indices if value)
    if not inked or width > across or height > down:
        return None
    allowed = int(inked * (1 - least))
    best = None
    tried: set[tuple[int, int]] = set()
    for row, column, length in anchors(indices, width, height):
        pattern = indices[row * width + column:row * width + column + length]
        start = bitmap.find(pattern)
        while start >= 0 and len(tried) < CANDIDATES:
            x0, y0 = start % across - column, start // across - row
            if ((x0, y0) not in tried and 0 <= x0 <= across - width
                    and 0 <= y0 <= down - height):
                tried.add((x0, y0))
                wrong = 0
                for yy in range(height):
                    want = indices[yy * width:(yy + 1) * width]
                    got = bitmap[(y0 + yy) * across + x0:(y0 + yy) * across + x0 + width]
                    if want != got:
                        wrong += sum(1 for a, b in zip(want, got) if a and a != b)
                        if wrong > allowed:
                            break
                else:
                    if best is None or wrong < best[0]:
                        best = (wrong, x0, y0)
                    if not wrong:
                        return x0, y0, 1.0
            start = bitmap.find(pattern, start + 1)
    return None if best is None else (best[1], best[2], round((inked - best[0]) / inked, 4))


def equal_texels(bitmap: bytes, screen: tuple[int, int], indices: bytes, width: int,
                 height: int, at: tuple[int, int]) -> tuple[int, int]:
    """What a match in part weighs: how many texels are equal, of how many indices."""
    across, down = screen
    x0, y0 = at
    if not (0 <= x0 <= across - width and 0 <= y0 <= down - height):
        raise ValueError(f"a picture of {width} x {height} at {at} is off the bitmap")
    same = [want for yy in range(height)
            for want, got in zip(indices[yy * width:(yy + 1) * width],
                                 bitmap[(y0 + yy) * across + x0:(y0 + yy) * across + x0 + width])
            if want and want == got]
    return len(same), len(set(same))


def agreeing_banks(ram: bytes, banks: dict[int, bytes], used: list[int]) -> list[int]:
    """The banks that hold, at a picture's own indices, the colours the palette RAM holds."""
    if len(ram) != pictures.BANK_BYTES:
        raise ValueError(f"{len(ram)} bytes are not a palette of 256 colours")
    return [bank for bank, data in sorted(banks.items())
            if all(ram[2 * index:2 * index + 2] == data[2 * index:2 * index + 2]
                   for index in used)]


# --- The look -----------------------------------------------------------------

class Watch:
    """Looks at the screen every few frames and keeps what it finds."""

    def __init__(self, rom: bytes, front_end_states: set[int]):
        records = pictures.read_records(rom, pictures.MENUS)
        self.targets = targets(rom, records)
        self.banks = {b: rom[pictures.BANKS + b * pictures.BANK_BYTES:
                             pictures.BANKS + (b + 1) * pictures.BANK_BYTES]
                      for b in range(pictures.BANK_COUNT)}
        self.front_end = front_end_states
        self.route = ""
        self.frame = 0
        self.last = None
        self.contexts: dict[tuple, dict] = {}
        self.hits: dict[tuple, dict] = {}
        self.modes: dict[tuple, int] = {}
        self.timeline: list[dict] = []
        self.at = None
        self.on = True                  # a route may run frames it does not look at

    def where(self, core) -> tuple:
        state = core.read(STATE_AT, 1)[0]
        screen = None
        if state in self.front_end:
            context = struct.unpack("<I", core.read(CONTEXT_POINTER, 4))[0]
            if 0x02000000 <= context < 0x04000000:
                # as the dispatcher at 0x0811E11C picks its handler: while a
                # change is pending, the screen being left is still the one drawn
                pending = core.read(context + PENDING_AT, 1)[0]
                screen = struct.unpack("<b", core.read(
                    context + (LEFT_AT if pending else SCREEN_AT), 1))[0]
        return state, screen

    def look(self, core) -> None:
        control = struct.unpack("<H", core.read(DISPCNT, 2))[0]
        state, screen = self.where(core)
        mode = control & 7
        self.modes[(state, mode)] = self.modes.get((state, mode), 0) + 1
        if (self.route, state, screen) != self.at:
            self.at = (self.route, state, screen)
            self.timeline.append({"route": self.route, "frame": self.frame,
                                  "state": state, "screen": screen,
                                  # the two variables that gate state 17 (section 8dy)
                                  "word_030057D4": struct.unpack(
                                      "<I", core.read(0x030057D4, 4))[0],
                                  "byte_030062F8": struct.unpack(
                                      "<b", core.read(0x030062F8, 1))[0]})
        if mode != BITMAP_MODE:
            return
        bitmap = bytes(core.read(PAGES[1 if control & 0x10 else 0], SCREEN[0] * SCREEN[1]))
        ram = bytes(core.read(PALETTE_RAM, pictures.BANK_BYTES))
        if (bitmap, ram) == self.last:
            return
        self.last = (bitmap, ram)
        bank = next((b for b, data in self.banks.items() if data == ram), None)
        context = self.contexts.setdefault((state, screen), {
            "bitmaps": 0, "banks": {}, "strip_looks": 0, "routes": set()})
        context["bitmaps"] += 1
        context["banks"][bank] = context["banks"].get(bank, 0) + 1
        context["routes"].add(self.route)
        strips = context["strip_looks"] < STRIP_LOOKS
        context["strip_looks"] += 1
        for picture, target in self.targets.items():
            if target["kind"] == "whole":
                width, height = target["size"]
                at = find_most(bitmap, SCREEN, target["data"], width, height,
                               MATCH_LEAST_SHARE if target["texels"] >= PART_LEAST_TEXELS
                               else 1.0)
                if at is not None:
                    self.hit(picture, state, screen, bank, ram, at[:2], None, at[2],
                             None if at[2] == 1.0 else equal_texels(
                                 bitmap, SCREEN, target["data"], width, height, at[:2]))
            elif target["kind"] == "strip" and strips:
                width, period = target["size"][0], target["period"]
                for cell, data in target["cells"]:
                    at = pictures.find_picture(bitmap, SCREEN, data, width, period)
                    if at is not None:
                        self.hit(picture, state, screen, bank, ram, at, cell, 1.0)

    def hit(self, picture: int, state: int, screen, bank, ram: bytes, at: tuple,
            cell, share: float, equal: tuple | None = None) -> None:
        agree = agreeing_banks(ram, self.banks, self.targets[picture]["used"])
        key = (picture, state, screen, bank, tuple(agree))
        slot = self.hits.setdefault(key, {
            "picture": picture, "state": state, "screen": screen, "bank": bank,
            "banks_agreeing_on_its_indices": agree, "looks": 0, "first_frame": self.frame,
            "route": self.route, "at": list(at), "cells": set(), "best_share": 0.0,
            "palette_digest": hashlib.sha256(ram).hexdigest()[:16]})
        slot["looks"] += 1
        if share > slot["best_share"]:
            slot["best_share"], slot["at"] = share, list(at)
            if equal is not None:
                slot["equal_texels"], slot["equal_indices"] = equal
        if cell is not None:
            slot["cells"].add(cell)


class Sliced:
    """Makes every run of frames stop for a look: patches ``nfs_runtime.run_frames``."""

    def __init__(self, runtime, watch: Watch, every: int = LOOK_EVERY):
        self.runtime, self.watch, self.every = runtime, watch, every

    def __enter__(self):
        self.original = self.runtime.run_frames
        self.runtime.run_frames = self.run
        return self

    def __exit__(self, *_exc):
        self.runtime.run_frames = self.original

    def run(self, core, count: int, keys: int = 0) -> None:
        core.keys = keys
        for _ in range(count):
            core.lib.retro_run()
            self.watch.frame += 1
            if self.watch.on and self.watch.frame % self.every == 0:
                self.watch.look(core)
        core.keys = 0


# --- The routes ---------------------------------------------------------------

def wander_keys(seed: int, presses: int) -> list[str]:
    """The keys of a wander route: the same for a seed, every run."""
    if presses < 0:
        raise ValueError("a route has no negative number of presses")
    a, c, m = LCG
    state = seed % m
    out = []
    for _ in range(presses):
        state = (a * state + c) % m
        out.append(WANDER_KEYS[(state >> 16) % len(WANDER_KEYS)])
    return out


def plant_save(core, image: bytes) -> None:
    """Place a save image in the cartridge's save memory, before the game reads it."""
    import decode_save as sv
    import drive_front_end as dr

    lib = core.lib
    lib.retro_get_memory_data.restype = ctypes.c_void_p
    lib.retro_get_memory_data.argtypes = [ctypes.c_uint]
    lib.retro_get_memory_size.restype = ctypes.c_size_t
    lib.retro_get_memory_size.argtypes = [ctypes.c_uint]
    size = lib.retro_get_memory_size(dr.SAVE_RAM)
    buffer = bytearray(b"\xff" * size)
    buffer[:sv.IMAGE_BYTES] = sv.file_order(image)
    ctypes.memmove(lib.retro_get_memory_data(dr.SAVE_RAM), bytes(buffer), size)


def wander(rt, core, seed: int, frames: int) -> None:
    for key in wander_keys(seed, frames // WANDER_PRESS_EVERY):
        rt.tap(core, key, hold=8, release=WANDER_PRESS_EVERY - 8)


def route_boot(rt, core, frames: int) -> str:
    """A blank cartridge, and EXP-0027's own presses."""
    for n in range(frames // pictures.WALK_PRESS_EVERY):
        rt.run_frames(core, pictures.WALK_PRESS_EVERY - 16)
        rt.tap(core, pictures.WALK_KEYS[n % len(pictures.WALK_KEYS)])
    return "nothing: a blank cartridge and a fixed list of presses"


def route_new_profile(rt, core, frames: int, seed: int) -> str:
    """A blank cartridge: a new profile, a first car bought, then a wander."""
    import probe_car_atlas_map as garage

    garage.walk_script(core, None, "exp0028")
    for key, idle, hold in garage.GARAGE_WALK + garage.VINYL_WALK[:3]:
        if key:
            rt.tap(core, key, hold=hold)
        rt.run_frames(core, idle)
    wander(rt, core, seed, frames)
    return "nothing: a blank cartridge, a scripted new profile, then presses from a generator"


def route_career(rt, core, frames: int, seed: int) -> str:
    """A planted career profile, then a wander from the main menu."""
    import drive_career as career

    to_the_main_menu(rt, core, career.profile(10, 8))
    wander(rt, core, seed, frames)
    return ("a save image placed before the first frame: a career profile "
            "(drive_career.profile(10, 8)); then presses from a generator")


def to_the_main_menu(rt, core, image: bytes):
    """Boot with a save image in place and stand at the top of the main menu."""
    import drive_front_end as dr
    import probe_car_atlas_map as garage

    rt.run_frames(core, 1)
    plant_save(core, image)
    garage.walk_script(core, None, "exp0028")
    for key, idle, hold in garage.GARAGE_WALK:
        if key:
            rt.tap(core, key, hold=hold)
        rt.run_frames(core, idle)
    driver = dr.Driver(core, rt, None)
    for _ in range(8):
        if driver.depth() <= 0:
            break
        driver.tap("B", "out")
    for _ in range(8):
        driver.tap("UP", "top")
    return driver


def to_the_drag_race(rt, core):
    """The career's first drag event, opened and started: the driver and the save image."""
    import drive_career as career

    image = career.profile(10, 8)
    driver = to_the_main_menu(rt, core, image)
    career.walk(driver, rt, core, career.TO_THE_DRAG_LIST[:-1])
    career.to_event(driver, career.Watch(core, rt), 0)
    for tag in ("open_event", "start"):
        driver.tap("A", tag)
        rt.run_frames(core, 170)
    return driver, image


DRAG_PROFILE = ("a save image placed before the first frame: a career profile "
                "(drive_career.profile(10, 8)); ")


def route_pause(rt, core) -> str:
    """The same race, paused after ten seconds, and the pause menu walked."""
    import drive_front_end as dr

    driver, _image = to_the_drag_race(rt, core)
    driver.tap(dr.THROTTLE, "go")
    rt.run_frames(core, 600, 1 << rt.KEYS[dr.THROTTLE])
    for key in ("START", "DOWN", "DOWN", "UP", "START", "START", "DOWN", "A", "A", "A"):
        rt.tap(core, key, hold=8)
        rt.run_frames(core, 150)
    return DRAG_PROFILE + "then the keys of a drag race and of its pause"


def route_drag(rt, core, chunks: int) -> str:
    """The career's first drag event, driven to its end, and what follows it."""
    import drive_front_end as dr

    driver, image = to_the_drag_race(rt, core)
    told = dr.hold_a_race(driver, core, lambda: image, image, chunks, shift=True)
    rt.run_frames(core, dr.RESULTS_SETTLE)
    for key in ("A", "A", "A", "DOWN", "A", "A", "B"):
        rt.tap(core, key, hold=8)
        rt.run_frames(core, 200)
    return (DRAG_PROFILE + "then the keys of a drag race"
            + ("" if told["raced"] else "; THE RACE WAS NOT SEEN TO RUN"))


def write_bytes(core, address: int, data: bytes) -> None:
    """A POKE: bytes written into the core's own memory, through its maps."""
    for start, (pointer, length) in core.maps.items():
        if start <= address and address + len(data) <= start + length:
            ctypes.memmove(pointer + address - start, data, len(data))
            return
    raise ValueError(f"no memory map holds 0x{address:08X}")


def screen_request(rom: bytes, now: int, wanted: int) -> list[tuple]:
    """The writes that ask the front end for a screen: (context offset or address, bytes).

    The shape is the one the game's own "back" writes at ``0x08126A34``:
    refused when that routine is not the one read.
    """
    start, end, digest = SCREEN_REQUEST
    if hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError("the routine that asks for a screen is not the one read")
    if not 0 <= wanted < pictures.SCREEN_COUNT or not -128 <= now < 128:
        raise ValueError(f"screen {wanted} asked for from screen {now}")
    cursor = rom[pictures.SCREEN_TABLE + wanted * pictures.SCREEN_RECORD + 6:
                 pictures.SCREEN_TABLE + wanted * pictures.SCREEN_RECORD + 8]
    return [(LEFT_AT, struct.pack("<b", now)), (SCREEN_AT, bytes([wanted])),
            (PENDING_CURSOR[0], b"\x00"), (PENDING_CURSOR[1], cursor[:1]),
            (PENDING_CURSOR[2], cursor[1:]),
            (FADE_AT, struct.pack("<i", FADE_OUT)), (PENDING_AT, b"\x01")]


def route_forced(rom: bytes, rt, core, wanted: int) -> str:
    """From a career profile's main menu, one screen asked for by a poke."""
    import drive_career as career

    watch = rt.run_frames.__self__.watch if hasattr(rt.run_frames, "__self__") else None
    if watch is not None:
        watch.on = False                # the way to the main menu is the walk's business
    to_the_main_menu(rt, core, career.profile(10, 8))
    if watch is not None:
        watch.on = True
    context = struct.unpack("<I", core.read(CONTEXT_POINTER, 4))[0]
    now = struct.unpack("<b", core.read(context + SCREEN_AT, 1))[0]
    for where, data in screen_request(rom, now, wanted):
        write_bytes(core, where if where >= 0x02000000 else context + where, data)
    rt.run_frames(core, 300)
    for key in FORCED_KEYS:
        rt.tap(core, key, hold=8)
        rt.run_frames(core, 70)
    return ("a save image placed before the first frame (drive_career.profile(10, 8)), "
            f"and A POKE at the main menu: screen {wanted} asked for, from screen {now}, "
            "by the seven writes of screen_request()")


# What is pressed on a screen entered by the poke: every key but the two
# that leave it.
FORCED_KEYS = ("DOWN", "RIGHT", "UP", "LEFT", "R", "L", "DOWN", "DOWN", "RIGHT", "RIGHT")
FORCED = {f"forced-{screen:02d}": screen for screen in range(pictures.SCREEN_COUNT)}

# From the top of the main menu to the credits: PROFILE is its fifth row,
# OPTIONS the fourth of PROFILE, CREDITS the fourth of OPTIONS (section 8dy).
TO_THE_CREDITS = ("DOWN",) * 4 + ("A",) + ("DOWN",) * 3 + ("A",) + ("DOWN",) * 3 + ("A",)
CREDITS_FRAMES = 14000


def route_credits(rt, core) -> str:
    """A career profile, the keys to OPTIONS > CREDITS, and the credits left to run."""
    import drive_career as career

    to_the_main_menu(rt, core, career.profile(10, 8))
    for key in TO_THE_CREDITS:
        rt.tap(core, key, hold=10)
        rt.run_frames(core, 150)
    rt.run_frames(core, CREDITS_FRAMES)
    rt.tap(core, "B", hold=10)
    rt.run_frames(core, 300)
    return ("a save image placed before the first frame: a career profile "
            "(drive_career.profile(10, 8)); then twelve keys and no more")


# --- EXP-0038: one page of the credits, in two languages (section 8em) --------
#
# The credits routine (0x08109D80, state 8) counts its pages in the word at
# 0x03000004, and adds one as soon as a page is drawn (0x08109F42): while
# page k is on the screen the word holds k + 1. Page 57 holds one line in
# every language: the legal line on NISSAN, which the French list stores
# without its style digit (section 8eg); page 50 is the control.
CREDITS_STATE = 8
CREDITS_PAGE_AT = 0x03000004
# Page 2 is a heading over a name (section 8eq). Page 0 is not taken: it is on
# the screen too briefly, and a capture keyed on it showed page 1 being drawn.
CREDITS_PAGES_WANTED = (2, 50, 57)      # pages drawn, not counter values
CREDITS_SETTLE = 40                    # frames a page is left before it is taken


def route_credits_pages(rt, core, language: str, out: Path | None) -> str:
    """A career profile in a language, the credits run, and the wanted pages captured."""
    import drive_career as career
    from gba3dkit.png import write_rgba_png

    to_the_main_menu(rt, core, with_language(career.profile(10, 8),
                                             {"english": 0, **LANGUAGES}[language]))
    for key in TO_THE_CREDITS:
        rt.tap(core, key, hold=10)
        rt.run_frames(core, 150)
    taken: dict[int, dict] = {}
    since: dict[int, int] = {}
    states = set()
    for _ in range(CREDITS_FRAMES // 4):
        rt.run_frames(core, 4)
        state = core.read(STATE_AT, 1)[0]
        states.add(state)
        if state != CREDITS_STATE:
            continue
        page = struct.unpack("<i", core.read(CREDITS_PAGE_AT, 4))[0] - 1
        since[page] = since.get(page, 0) + 4
        if page in CREDITS_PAGES_WANTED and page not in taken and since[page] >= CREDITS_SETTLE:
            control = struct.unpack("<H", core.read(DISPCNT, 2))[0]
            bitmap = bytes(core.read(PAGES[1 if control & 0x10 else 0], SCREEN[0] * SCREEN[1]))
            ram = bytes(core.read(PALETTE_RAM, pictures.BANK_BYTES))
            colours = [struct.unpack_from("<H", ram, 2 * i)[0] for i in range(256)]
            inked = [k for k, v in enumerate(bitmap) if v]
            rows = sorted({k // SCREEN[0] for k in inked})
            taken[page] = {"display_mode": control & 7, "inked_texels": len(inked),
                           "inked_rows": [rows[0], rows[-1]] if rows else None,
                           "indices": sorted(set(bitmap))}
            if out is not None:
                rgba = bytearray()
                for v in bitmap:
                    c = colours[v]
                    rgba += bytes([(c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31,
                                   (c >> 10 & 31) * 255 // 31, 255])
                out.mkdir(parents=True, exist_ok=True)
                name = f"credits_{language}_page{page:02d}.png"
                write_rgba_png(out / name, SCREEN[0], SCREEN[1], bytes(rgba))
                taken[page]["file"] = name
        if len(taken) == len(CREDITS_PAGES_WANTED):
            break
    STATE_NOTES.setdefault("credits_pages", {})[language] = {
        str(k): v for k, v in sorted(taken.items())}
    STATE_NOTES.setdefault("credits_states", {})[language] = sorted(states)
    return ("a save image placed before the first frame: a career profile "
            f"(drive_career.profile(10, 8)) with the language set to {language}; "
            "then the keys to OPTIONS > CREDITS, and the credits left to run")


CREDITS_LANGUAGES = ("english", "french")
CREDITS_OUT: list[Path] = []            # where main() asks the pages to be written


# --- EXP-0034: the five pictures that rest on a program state's bank ----------
#
# State 18 (0x0810D358, its opening routine) draws one line of copyright by
# the language global: 45 for French (1), 47 for Italian (2), 46 for German
# (3), none for English -- which is why EXP-0028, in English, saw its
# background alone. State 6, the results, draws picture 34 when the race
# mode 0x030058A0 is 1, 7 or 9 (or past 11), and a drag race is mode 2 or
# 10. State 17 is set at a race's end when the byte 0x030062F8 is 8, 15 or
# 19 (section 8dy).
LANGUAGES = {"french": 1, "italian": 2, "german": 3}
LANGUAGE_FRAMES = 6000
RACE_MODE_AT = 0x030058A0
RESULTS_STATE = 6
MODE_THAT_DRAWS_34 = 1
GATE_AT = 0x030062F8
GATE_OPEN = 8


def with_language(image: bytes, language: int) -> bytes:
    """A save image whose settings byte holds this language, its checksum made again."""
    import decode_save as sv

    if not 0 <= language <= 3:
        raise ValueError(f"no language {language}")
    byte, shift, width = sv.LANGUAGE
    out = bytearray(image)
    out[byte] = (out[byte] & ~(((1 << width) - 1) << shift)) | (language << shift)
    struct.pack_into("<I", out, sv.CHECKSUM_AT, sv.checksum(bytes(out)))
    if not sv.verify(bytes(out)):
        raise ValueError("the image does not verify after the language was set")
    return bytes(out)


def route_language(rt, core, language: str) -> str:
    """A career profile in another language, and the title's loop left to run."""
    import drive_career as career

    # state 18 follows state 1 on the way in, not in the title's own loop
    to_the_main_menu(rt, core, with_language(career.profile(10, 8), LANGUAGES[language]))
    rt.run_frames(core, LANGUAGE_FRAMES)
    return ("a save image placed before the first frame: a career profile "
            f"(drive_career.profile(10, 8)) with the language set to {language} "
            f"({LANGUAGES[language]}) in its settings byte and its checksum made again; "
            "then the keys to the main menu")


def until_state(rt, core, state: int, most: int) -> int | None:
    """Run four frames at a time until the program's state is ``state``; the frames run."""
    for step in range(most // 4):
        if core.read(STATE_AT, 1)[0] == state:
            return step * 4
        rt.run_frames(core, 4)
    return None


def route_results_poked(rt, core) -> str:
    """A drag race to its end, and A POKE of the race mode on the results."""
    import drive_front_end as dr

    driver, image = to_the_drag_race(rt, core)
    dr.hold_a_race(driver, core, lambda: image, image, 700, shift=True)
    waited = until_state(rt, core, RESULTS_STATE, 2000)
    was = struct.unpack("<i", core.read(RACE_MODE_AT, 4))[0]
    if waited is not None:
        write_bytes(core, RACE_MODE_AT, struct.pack("<i", MODE_THAT_DRAWS_34))
    rt.run_frames(core, 200)
    if core.read(STATE_AT, 1)[0] == RESULTS_STATE:
        STATE_NOTES["results_palette"] = bytes(
            core.read(PALETTE_RAM, pictures.BANK_BYTES)).hex()
    rt.run_frames(core, 400)
    for key in ("A", "A", "A"):
        rt.tap(core, key, hold=8)
        rt.run_frames(core, 300)
    return (DRAG_PROFILE + "then the keys of a drag race; "
            + (f"on the results (state {RESULTS_STATE}), A POKE: the race mode at "
               f"0x{RACE_MODE_AT:08X}, {was}, made {MODE_THAT_DRAWS_34}"
               if waited is not None else "THE RESULTS WERE NOT REACHED: nothing poked"))


def route_gate_poked(rt, core) -> str:
    """A drag race with A POKE of state 17's gate byte, driven to its end."""
    import drive_front_end as dr

    driver, image = to_the_drag_race(rt, core)
    was = struct.unpack("<b", core.read(GATE_AT, 1))[0]
    write_bytes(core, GATE_AT, bytes([GATE_OPEN]))
    dr.hold_a_race(driver, core, lambda: image, image, 700, shift=True)
    rt.run_frames(core, 3000)
    for key in ("DOWN", "UP", "RIGHT", "LEFT", "A", "DOWN", "A", "B", "A"):
        rt.tap(core, key, hold=8)
        rt.run_frames(core, 400)
    return (DRAG_PROFILE + f"then, at the start, A POKE: the byte at 0x{GATE_AT:08X}, "
            f"{was}, made {GATE_OPEN}; then the keys of a drag race")


# Section 8ej (EXP-0035): states 16 and 17 share a runner (0x081143F0) that
# calls one of eight handlers by the byte 0x03006300 (rom:0x78C0D8). Handler
# 0 draws picture 38 when 0x03006304 is 1 and 0x03006318 is 0; handler 1
# draws picture 44 always.
SUB_SCREEN_AT = 0x03006300
STATE_17_FLAGS = (0x03006304, 0x03006318)
STATE_17_PICTURES = (38, 39, 40, 44)
SUB_SCREEN_OF_44 = 1
# section 8ek: the handlers that call the routines naming 39 and 40
SUB_SCREENS_OF_39_AND_40 = (4, 16, 18, 20)
SUB_SCREENS_POKED = (SUB_SCREEN_OF_44,) + SUB_SCREENS_OF_39_AND_40
STATE_17_KEYS = ("A", "B", "DOWN", "A", "B", "UP", "A", "A", "B", "B", "RIGHT", "A",
                 "LEFT", "A", "START", "A")


def held_pictures(rom: bytes, core, wanted: tuple[int, ...]) -> list[tuple]:
    """Each wanted picture found whole in the bitmap now: (picture, x, y, bank or None)."""
    records = pictures.read_records(rom, pictures.MENUS)
    control = struct.unpack("<H", core.read(DISPCNT, 2))[0]
    if control & 7 != BITMAP_MODE:
        return []
    bitmap = bytes(core.read(PAGES[1 if control & 0x10 else 0], SCREEN[0] * SCREEN[1]))
    ram = bytes(core.read(PALETTE_RAM, pictures.BANK_BYTES))
    bank = next((b for b in range(pictures.BANK_COUNT)
                 if rom[pictures.BANKS + b * pictures.BANK_BYTES:
                        pictures.BANKS + (b + 1) * pictures.BANK_BYTES] == ram), None)
    out = []
    for picture in wanted:
        record = records[picture]
        at = find_most(bitmap, SCREEN, bytes(pictures.pixels(rom, record)),
                       record["width"], record["height"], 1.0)
        if at is not None:
            out.append((picture, at[0], at[1], bank))
    return out


def route_state_17(rom: bytes, rt, core, sub_screens: tuple[int, ...] = None,
                   wanted: tuple[int, ...] = STATE_17_PICTURES, every: int = 1) -> str:
    """State 17 opened by the gate poke, then keys one at a time, every fourth frame read.

    ``every`` thins the search for ``wanted``: one read in that many.
    """
    import drive_front_end as dr

    sub_screens = SUB_SCREENS_POKED if sub_screens is None else sub_screens

    driver, image = to_the_drag_race(rt, core)
    write_bytes(core, GATE_AT, bytes([GATE_OPEN]))
    dr.hold_a_race(driver, core, lambda: image, image, 700, shift=True)
    if until_state(rt, core, 17, 3000) is None:
        STATE_NOTES["state_17"] = []
        return DRAG_PROFILE + "then A POKE of the gate; STATE 17 WAS NOT REACHED"
    steps = []
    for key in (None,) + STATE_17_KEYS:
        if key:
            rt.tap(core, key, hold=8)
        seen: dict[tuple, int] = {}
        subs = set()
        for _ in range(60):
            rt.run_frames(core, 4)
            if core.read(STATE_AT, 1)[0] not in (16, 17):
                break
            sub = struct.unpack("<b", core.read(SUB_SCREEN_AT, 1))[0]
            flags = tuple(struct.unpack("<b", core.read(a, 1))[0] for a in STATE_17_FLAGS)
            subs.add((sub,) + flags)
            for hit in held_pictures(rom, core, wanted) if _ % every == 0 else ():
                seen[hit + (sub,)] = seen.get(hit + (sub,), 0) + 1
        steps.append({"key": key, "state": core.read(STATE_AT, 1)[0],
                      "sub_screens_and_flags": sorted(subs),
                      "held": [{"picture": p, "at": [x, y], "bank": b, "sub_screen": s,
                                "looks": n} for (p, x, y, b, s), n in sorted(seen.items())]})
        if core.read(STATE_AT, 1)[0] not in (16, 17):
            break
    pokes = []
    for to in sub_screens:
        if core.read(STATE_AT, 1)[0] not in (16, 17):
            break
        # sub-screen 1, which draws 44, is reached only through 19, 8 and 9
        # and the "next" byte 0x03006314; 4, 16, 18 and 20 call the four
        # routines that name 39 and 40 (section 8ek): A POKE of the byte
        was = struct.unpack("<b", core.read(SUB_SCREEN_AT, 1))[0]
        write_bytes(core, SUB_SCREEN_AT, bytes([to]))
        pokes.append((was, to))
        for key in (None, "DOWN", "UP"):
            if key:
                rt.tap(core, key, hold=8)
            seen = {}
            subs = set()
            for _ in range(60):
                rt.run_frames(core, 4)
                if core.read(STATE_AT, 1)[0] not in (16, 17):
                    break
                sub = struct.unpack("<b", core.read(SUB_SCREEN_AT, 1))[0]
                subs.add((sub,) + tuple(struct.unpack("<b", core.read(a, 1))[0]
                                        for a in STATE_17_FLAGS))
                for hit in held_pictures(rom, core, wanted) if _ % every == 0 else ():
                    seen[hit + (sub,)] = seen.get(hit + (sub,), 0) + 1
            steps.append({"key": key, "after_the_poke": True, "poked_to": to,
                          "state": core.read(STATE_AT, 1)[0],
                          "sub_screens_and_flags": sorted(subs),
                          "held": [{"picture": p, "at": [x, y], "bank": b, "sub_screen": s,
                                    "looks": n} for (p, x, y, b, s), n in sorted(seen.items())]})
    STATE_NOTES["state_17"] = steps
    return (DRAG_PROFILE + f"then, at the start, A POKE: the byte at 0x{GATE_AT:08X} made "
            f"{GATE_OPEN}; the race driven to its end; in state 17, the keys "
            f"{', '.join(k for k in STATE_17_KEYS)} one at a time"
            + "".join(f"; then A POKE: the sub-screen byte 0x{SUB_SCREEN_AT:08X}, {was}, "
                      f"made {to}, and DOWN, UP" for was, to in pokes))


STATE_NOTES: dict = {}
STATE_ROUTES = {
    **{f"lang-{name}": (lambda name: lambda rt, core: route_language(rt, core, name))(name)
       for name in LANGUAGES},
    "results-poked": lambda rt, core: route_results_poked(rt, core),
    "gate-poked": lambda rt, core: route_gate_poked(rt, core),
}
# EXP-0035 (section 8ej): the route needs the image, so it is bound in run()
STATE_17_ROUTES = ("state-17",)
# Section 8el (EXP-0037): every one of the 21 sub-screens, handler 2 last
# since it leaves the state, and every unsettled picture looked for in one
# read of four, with 38, 39, 40 and 44 as the control
ALL_SUB_SCREENS = tuple(k for k in range(21) if k != 2) + (2,)
ALL_EVERY = 4


ROUTES = {
    "boot": lambda rt, core: route_boot(rt, core, 24000),
    "new-profile-1": lambda rt, core: route_new_profile(rt, core, 14000, 1),
    "new-profile-2": lambda rt, core: route_new_profile(rt, core, 14000, 2),
    "career-1": lambda rt, core: route_career(rt, core, 14000, 3),
    "career-2": lambda rt, core: route_career(rt, core, 14000, 4),
    "drag": lambda rt, core: route_drag(rt, core, 700),
    "pause": lambda rt, core: route_pause(rt, core),
    "credits": lambda rt, core: route_credits(rt, core),
}


def run(rom: bytes, work: Path, names: list[str]) -> dict:
    """EXP-0028: every route, one boot each, under one watch."""
    import nfs_runtime as rt

    front_end = {row["state"] for row in sites.program_states(rom)
                 if row["run"] == 0x11E020}
    watch = Watch(rom, front_end)
    written = {}
    here = Path.cwd()
    work.mkdir(parents=True, exist_ok=True)
    os.chdir(work)                      # the drivers leave a screenshot where they stand
    try:
        for name in names:
            image = work / f"bnfe_{name}.gba"
            image.write_bytes(rom)
            watch.route, watch.last = name, None
            start = watch.frame
            try:
                core, _digest = rt.open_core(image, ROM_SHA256)
                with Sliced(rt, watch):
                    told = (route_forced(rom, rt, core, FORCED[name]) if name in FORCED
                            else STATE_ROUTES[name](rt, core) if name in STATE_ROUTES
                            else route_state_17(rom, rt, core) if name in STATE_17_ROUTES
                            else route_state_17(rom, rt, core, ALL_SUB_SCREENS,
                                                tuple(unsettled(rom)) + STATE_17_PICTURES,
                                                ALL_EVERY)
                            if name == "state-17-all"
                            else route_credits_pages(rt, core, name[len("credits-"):],
                                                     CREDITS_OUT[0] if CREDITS_OUT else None)
                            if name in [f"credits-{l}" for l in CREDITS_LANGUAGES]
                            else ROUTES[name](rt, core))
                    written[name] = {"what_was_written": told}
                core.lib.retro_unload_game()
                core.lib.retro_deinit()
            finally:
                for left in work.glob(f"bnfe_{name}.*"):
                    left.unlink(missing_ok=True)
            written[name]["frames"] = watch.frame - start
            print(f"  {name}: {watch.frame - start} frames, "
                  f"{len(watch.contexts)} contexts so far, {len(watch.hits)} kinds of hit")
    finally:
        os.chdir(here)
        for left in work.glob("*.png"):
            left.unlink(missing_ok=True)
    return summarise(rom, watch, written)


# --- What was found -----------------------------------------------------------

def unsettled(rom: bytes) -> list[int]:
    """The small pictures whose colours are not sure and not a run's: section 8dw's 54 and the fonts."""
    records = pictures.read_records(rom, pictures.MENUS)
    plan = pictures.colour_plan(rom, pictures.MENUS, records)
    return [k for k, how in plan.items()
            if records[k]["storage"] == "rows" and not how["sure"]
            and not how["basis"].startswith("RUN")]


def judge_contexts(contexts: list[dict], bank_of_screen: dict[int, int],
                   bank_of_state: dict[int, int]) -> list[dict]:
    """Each state or screen seen, with the bank read for it and the banks seen."""
    out = []
    for row in contexts:
        read = (bank_of_screen.get(row["screen"]) if row["screen"] is not None
                else bank_of_state.get(row["state"]))
        seen = {int(bank): count for bank, count in row["banks"].items() if bank != "none"}
        total = sum(row["banks"].values())
        out.append({**row, "bank_read": read,
                    "share_under_the_bank_read": (
                        None if read is None else round(seen.get(read, 0) / total, 3)),
                    "other_banks_seen": sorted(b for b in seen if b != read)})
    return out


def summarise(rom: bytes, watch: Watch, written: dict) -> dict:
    records = pictures.read_records(rom, pictures.MENUS)
    plan = pictures.colour_plan(rom, pictures.MENUS, records)
    found = pictures._read_sites(rom)
    bank_of_screen = {row["screen"]: row["bank"]
                      for row in pictures.screen_table(rom, len(records))}
    contexts = [{"state": state, "screen": screen, "bitmaps": row["bitmaps"],
                 "banks": {("none" if bank is None else str(bank)): count
                           for bank, count in sorted(row["banks"].items(),
                                                     key=lambda kv: (kv[0] is None, kv[0]))},
                 "routes": sorted(row["routes"])}
                for (state, screen), row in sorted(
                    watch.contexts.items(), key=lambda kv: (kv[0][0], kv[0][1] or -1))]
    hits = []
    for slot in sorted(watch.hits.values(), key=lambda s: (s["picture"], s["first_frame"])):
        how = plan[slot["picture"]]
        hits.append({**slot, "cells": sorted(slot["cells"]),
                     "best_share": slot["best_share"],
                     "texels": watch.targets[slot["picture"]]["texels"],
                     "plan_s_bank": how.get("bank"), "plan_sure": how["sure"],
                     "plan_s_bank_agrees": (how.get("bank") in
                                            slot["banks_agreeing_on_its_indices"])})
    return judge(rom, {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "routes": written,
        "frames": watch.frame, "look_every": LOOK_EVERY,
        "looked_for": {"whole": sorted(k for k, t in watch.targets.items()
                                       if t["kind"] == "whole"),
                       "strips": {str(k): {"period": t["period"], "cells": t["cell_count"]}
                                  for k, t in watch.targets.items() if t["kind"] == "strip"},
                       "not_looked_for": {str(k): t["why"] for k, t in watch.targets.items()
                                          if t["kind"] == "none"}},
        "display_modes_by_state": {f"state {state} mode {mode}": count
                                   for (state, mode), count in sorted(watch.modes.items())},
        "contexts": judge_contexts(contexts, bank_of_screen, found["state_banks"]),
        "timeline": watch.timeline,
        "hits": hits,
    })


def judge(rom: bytes, report: dict) -> dict:
    """What a report's hits say, against the code's reading. A saved report can be judged again.

    A sighting is a hit kept for ``LEAST_LOOKS`` looks or more while the
    palette RAM held, at the picture's own indices, the colours of some
    bank. That leaves out the fades: when a screen opens, the bitmap of the
    screen left stays up for a second under a palette that is no bank's,
    and a picture found then belongs to the screen left. A picture is
    **seen** when a sighting has every texel; *in part* otherwise, and then
    beyond doubt only past ``PART_SURE_TEXELS`` equal texels of
    ``PART_SURE_INDICES`` indices.
    """
    records = pictures.read_records(rom, pictures.MENUS)
    plan = pictures.colour_plan(rom, pictures.MENUS, records)
    drawn = pictures.banks_from_the_code(rom, records)
    bank_of_screen = {row["screen"]: row["bank"]
                      for row in pictures.screen_table(rom, len(records))}
    strips = {int(k) for k in report["looked_for"]["strips"]}
    sightings = [hit for hit in report["hits"]
                 if hit["looks"] >= LEAST_LOOKS and hit["banks_agreeing_on_its_indices"]]
    whole = [hit for hit in sightings if hit["best_share"] == 1.0]
    seen = sorted({hit["picture"] for hit in whole})
    in_part = sorted({hit["picture"] for hit in sightings} - set(seen))
    beyond_doubt = sorted({hit["picture"] for hit in sightings
                           if hit["picture"] in in_part
                           and hit.get("equal_texels", 0) >= PART_SURE_TEXELS
                           and hit.get("equal_indices", 0) >= PART_SURE_INDICES})
    # on a front-end screen: is the picture one the code gives that screen?
    places = sorted({(hit["picture"], hit["screen"]) for hit in whole
                     if hit["screen"] is not None and hit["picture"] not in strips})
    placed = [pair for pair in places
              if pair[0] in drawn and pair[1] in drawn[pair[0]]["screens"]]
    wrong_bank = sorted({(hit["picture"], hit["screen"]) for hit in whole
                         if hit["screen"] is not None and hit["picture"] not in strips
                         and hit["banks_agreeing_on_its_indices"]
                         and bank_of_screen[hit["screen"]]
                         not in hit["banks_agreeing_on_its_indices"]})
    runs = sorted({pair for pair in placed
                   if plan[pair[0]]["basis"].startswith(("RUN", "read from the code and seen"))
                   and bank_of_screen[pair[1]] in drawn[pair[0]]["banks"]})
    open_ones = unsettled(rom)
    return {**report,
            "least_looks": LEAST_LOOKS,
            "pictures_seen": seen,
            "pictures_seen_only_in_part": in_part,
            "of_them_beyond_doubt": beyond_doubt,
            "seen_whole_on_a_screen": [list(pair) for pair in places],
            "of_them_where_the_code_places_them": len(placed),
            "of_them_where_no_site_places_them": [list(pair) for pair in places
                                                  if pair not in placed],
            "seen_whole_under_a_bank_that_is_not_the_screen_s": [list(p) for p in wrong_bank],
            "runs_seen_whole_under_their_bank": [list(pair) for pair in runs],
            "unsettled": open_ones,
            "unsettled_seen": [k for k in open_ones if k in seen],
            "unsettled_seen_only_in_part": [k for k in open_ones if k in in_part],
            "unsettled_not_seen": [k for k in open_ones
                                   if k not in seen and k not in in_part],
            "sure_pictures_seen_under_a_bank_that_disagrees": sorted({
                hit["picture"] for hit in whole
                # a palette that is no bank -- a fade, or the race's -- says nothing
                if hit["plan_sure"] and hit["bank"] is not None
                and not hit["plan_s_bank_agrees"]})}


def static_report(rom: bytes) -> dict:
    records = pictures.read_records(rom, pictures.MENUS)
    found = targets(rom, records)
    open_ones = unsettled(rom)
    return {"whole": sum(1 for t in found.values() if t["kind"] == "whole"),
            "strips": {k: (t["period"], t["cell_count"]) for k, t in found.items()
                       if t["kind"] == "strip"},
            "not_looked_for": {k: t["why"] for k, t in found.items() if t["kind"] == "none"},
            "unsettled": open_ones,
            "unsettled_that_can_be_looked_for": [k for k in open_ones
                                                 if found[k]["kind"] != "none"]}


def tell(report: dict) -> None:
    contexts = report["contexts"]
    judged = [row for row in contexts if row["bank_read"] is not None]
    under = [row for row in judged if row["share_under_the_bank_read"]]
    other = [row for row in judged if row["other_banks_seen"]]
    print(f"{report['frames']} frames; {len(contexts)} states and screens seen; "
          f"{len(report['pictures_seen'])} pictures seen whole")
    print(f"of {len(judged)} states and screens with a bank read, {len(under)} were seen "
          f"under it and {len(other)} under another bank as well")
    print(f"{len(report['seen_whole_on_a_screen'])} sightings of a whole picture on a "
          f"screen: {report['of_them_where_the_code_places_them']} where the code places "
          f"it; where no site does: {report['of_them_where_no_site_places_them']}; under "
          f"a bank not the screen's: "
          f"{report['seen_whole_under_a_bank_that_is_not_the_screen_s']}")
    print(f"runs seen whole under their bank: {report['runs_seen_whole_under_their_bank']}")
    print(f"unsettled and seen: {report['unsettled_seen']}")
    print(f"unsettled and seen only in part: {report['unsettled_seen_only_in_part']} "
          f"(beyond doubt among all in part: {report['of_them_beyond_doubt']})")
    print(f"unsettled and not seen: {report['unsettled_not_seen']}")
    print("sure pictures seen under a bank that disagrees: "
          f"{report['sure_pictures_seen_under_a_bank_that_disagrees']}")


RACE_ROWS = (2, 3, 4, 115)               # the race directory's 8-bit records (section 8ef)


def race_rows(rom: bytes, work: Path) -> dict:
    """EXP-0032: a drag race, looking for the race directory's 8-bit records.

    Their rows are runs of index values (2 and 4 repeat one row of sixteen,
    3 is half of it, 115 is zero); the first row of picture 2 is looked for
    in the bitmap and in the object tiles at every eighth frame.
    """
    import drive_front_end as dr
    import nfs_runtime as rt

    records = pictures.read_records(rom, pictures.RACE)
    row = bytes(pictures.pixels(rom, records[RACE_ROWS[0]])[:16])
    if len(set(row)) < 8:
        raise ValueError("picture 2's first row is no longer a row worth looking for")
    seen = {"frames": 0, "looks": 0, "bitmaps_in_mode_4": 0, "bitmap_hits": 0,
            "object_tile_hits": 0, "states": {}}

    class Look:
        frame, on = 0, True

        def look(self, core):
            control = struct.unpack("<H", core.read(DISPCNT, 2))[0]
            state = core.read(STATE_AT, 1)[0]
            seen["looks"] += 1
            seen["states"][state] = seen["states"].get(state, 0) + 1
            if control & 7 != BITMAP_MODE:
                return
            seen["bitmaps_in_mode_4"] += 1
            bitmap = bytes(core.read(PAGES[1 if control & 0x10 else 0], SCREEN[0] * SCREEN[1]))
            seen["bitmap_hits"] += row in bitmap
            seen["object_tile_hits"] += row in bytes(core.read(0x06010000, 0x8000))

    looker = Look()
    image = work / "bnfe_race_rows.gba"
    work.mkdir(parents=True, exist_ok=True)
    here = Path.cwd()
    os.chdir(work)
    try:
        image.write_bytes(rom)
        core, _digest = rt.open_core(image, ROM_SHA256)
        with Sliced(rt, looker, every=8):
            driver, save = to_the_drag_race(rt, core)
            dr.hold_a_race(driver, core, lambda: save, save, 700, shift=True)
            rt.run_frames(core, 600)
        seen["frames"] = looker.frame
        core.lib.retro_unload_game()
        core.lib.retro_deinit()
    finally:
        os.chdir(here)
        for left in work.glob("bnfe_race_rows.*"):
            left.unlink(missing_ok=True)
        for left in work.glob("*.png"):
            left.unlink(missing_ok=True)
    seen["states"] = {str(k): v for k, v in sorted(seen["states"].items())}
    return {"rom_sha256": hashlib.sha256(rom).hexdigest(), "pictures": list(RACE_ROWS),
            "what_was_written": "nothing: a career profile placed before the first frame, "
                                "then the keys of a drag race",
            "looked_for": list(row), **seen}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--static", action="store_true",
                        help="say what would be looked for, and stop")
    parser.add_argument("--routes", default=",".join(ROUTES),
                        help="comma-separated; default: all of " + ", ".join(ROUTES))
    parser.add_argument("--forced", action="store_true",
                        help="the forced tour instead: each of the 42 screens asked "
                             "for by A POKE (see the module's text)")
    parser.add_argument("--work-dir", type=Path,
                        help="where the ROM copies go: outside the project, emptied after")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--states", action="store_true",
                        help="EXP-0034: the routes to the five pictures of a state's bank "
                             "(three languages, and two drag races with A POKE each)")
    parser.add_argument("--state-17", action="store_true",
                        help="EXP-0035: state 17 opened by the gate poke, and its keys")
    parser.add_argument("--all-sub-screens", action="store_true",
                        help="EXP-0037: every sub-screen of state 17 poked in turn, every "
                             "unsettled picture looked for")
    parser.add_argument("--credits-pages", action="store_true",
                        help="EXP-0038: credits pages 50 and 57 in English and French, "
                             "written as PNG under --output")
    parser.add_argument("--race-rows", action="store_true",
                        help="EXP-0032: the race directory's 8-bit records in a race")
    parser.add_argument("--judge-again", type=Path, metavar="REPORT",
                        help="judge a saved report again, in place: no emulator")
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    if args.static:
        report = static_report(rom)
        print(f"{report['whole']} pictures looked for whole; strips {report['strips']}; "
              f"{len(report['not_looked_for'])} not looked for: {report['not_looked_for']}")
        print(f"{len(report['unsettled'])} unsettled, "
              f"{len(report['unsettled_that_can_be_looked_for'])} of them can be looked for")
        return 0
    if args.race_rows:
        if args.work_dir is None:
            raise SystemExit("--work-dir is needed: the ROM copy must not go in the project")
        report = race_rows(rom, args.work_dir.resolve())
        print(f"{report['frames']} frames, {report['bitmaps_in_mode_4']} bitmaps looked at: "
              f"{report['bitmap_hits']} hold the row, the object tiles {report['object_tile_hits']}")
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            (args.output / "race_rows.json").write_text(
                json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(f"wrote {args.output / 'race_rows.json'}")
        return 0
    if args.judge_again:
        report = judge(rom, json.loads(args.judge_again.read_text(encoding="utf-8")))
        args.judge_again.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8",
                                    newline="\n")
        tell(report)
        return 0
    if args.work_dir is None:
        raise SystemExit("--work-dir is needed: the ROM copy must not go in the project")
    if PROJECT_ROOT in args.work_dir.resolve().parents or args.work_dir.resolve() == PROJECT_ROOT:
        raise SystemExit("--work-dir is inside the project")
    names = (list(FORCED) if args.forced else list(STATE_ROUTES) if args.states
             else ["state-17-all"] if args.all_sub_screens
             else [f"credits-{l}" for l in CREDITS_LANGUAGES] if args.credits_pages
             else list(STATE_17_ROUTES) if args.state_17
             else [name for name in args.routes.split(",") if name])
    unknown = [name for name in names
               if name not in ROUTES and name not in FORCED and name not in STATE_ROUTES
               and name not in STATE_17_ROUTES and name != "state-17-all"
               and name not in [f"credits-{l}" for l in CREDITS_LANGUAGES]]
    if unknown:
        raise SystemExit(f"no such route: {unknown}")
    if args.credits_pages and args.output:
        CREDITS_OUT.append(args.output.resolve())   # run() changes directory
    report = run(rom, args.work_dir.resolve(), names)
    if args.states or args.state_17 or args.all_sub_screens or args.credits_pages:
        report["notes"] = dict(STATE_NOTES)
    tell(report)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        name = ("pictures_on_forced_screens.json" if args.forced
                else "pictures_of_the_states.json" if args.states
                else "pictures_of_state_17.json" if args.state_17
                else "pictures_of_every_sub_screen.json" if args.all_sub_screens
                else "credits_pages.json" if args.credits_pages
                else "pictures_on_screen_by_indices.json")
        (args.output / name).write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {args.output / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
