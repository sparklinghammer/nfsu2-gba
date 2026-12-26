r"""Drive the front end by reading the screen, instead of pressing a fixed list.

EXP-0004 section 12 tried to map the save's unlock entries with four planted
runs and one key sequence. It could not: **a blind sequence of keys is only a
walk while the menus stay where they were**, and with some profiles the third
key opened the race-options screen rather than the race-type menu, so two runs
ended in a race with byte-identical frames.

This driver asks the machine where it is before every key. Two readings are
enough for the whole front end:

* **the depth of the menu stack**, one byte in the screen context -- 1 is
  RANDOM / CUSTOM RACE, 2 the race types, 3 a track list. It is a count, not a
  screen id: pressing B lowers it and entering a screen raises it;
* **the frame**, decoded from mGBA's own PNG. A track list is a column of
  text, and each row is grey when its track is locked and orange when it is
  not, so "unlocked" becomes a number rather than a squint. The row under the
  cursor is drawn white, which hides its own colour, so every entry is read
  from a frame where the cursor is somewhere else.

With those, `to_list()` reaches a chosen race type's track list from wherever
the boot walk left off, whatever the planted profile has unlocked. 96 boots
that each set ONE bit of the unlock bytes, plus a bisection over the rest of
the profile header, gave the table in
[`decode_save.py`](decode_save.py)'s `TRACK_UNLOCKS`, and three plants
predicted from it lit exactly the rows predicted.

Everything this prints is an **emulator** observation, not a console one.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/drive_front_end.py --mode 0 `
        --rom "baserom.gba"

    $gbaPython -I scripts/drive_front_end.py --mode 0 --groups w1,w7,h3,bonus `
        --shots out/drive --json out/drive/lit.json `
        --rom "baserom.gba"

`--bits` takes bare bit numbers counted from byte 36 bit 0 instead, which is
how the table was found in the first place; `--check` runs the offline part
alone, with no emulator.
"""

from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import decode_save as sv  # noqa: E402

ROM_SHA256 = sv.ROM_SHA256
SAVE_RAM = 0
CONTEXT_POINTER = 0x030058AC
# The byte that counts how deep the menu stack is.
DEPTH_AT = 0x412
LIST_DEPTH = 3
TYPES_DEPTH = 2
ROOT_DEPTH = 1
# Picking an unlocked track pushes the stack once more, onto the race-options
# screen -- and starting the race from there does NOT push it again, so depth
# 4 is both. The frame tells them apart: a race draws a HUD box of its own.
OPTIONS_DEPTH = 4
RACE_DEPTH = 4
# The options screen's four rows: where a label begins, how far apart they
# are, and the span a row's value is drawn in.
OPTIONS_ROWS = 4
OPTIONS_TOP = 50
OPTIONS_STEP = 17
VALUE_LEFT = 120
VALUE_RIGHT = 232
# The race HUD's top-right box, which no menu draws: 185 red pixels in every
# race frame and 0 in every menu frame. The top-LEFT corner will not do --
# a circuit race puts a box there too, but a drag race puts a rev counter.
RACE_HUD = (178, 240, 0, 26)
RACE_HUD_RED = 100
# A race fades to black between events, and a faded frame fails the red test
# while the race is still on, so a race counts as over only when two samples
# in a row say so.
RACE_SAMPLES = 2
# How long the accelerator is held between samples, and how long the frame is
# left to settle before one is taken.
RACE_HOLD = 400
RACE_SETTLE = 100
# EXP-0004 section 15. The controls, named by experiment rather than guessed.
# A accelerates (and is the only key that starts the race: holding B leaves
# the options screen, since B is BACK), and R shifts up.
THROTTLE = "A"
SHIFT = "R"
# The rev gauge is the eight columns left of the static scale -- the only
# pixels in that corner that change from frame to frame. Its reading is how
# many of its rows are lit, and shifting at this many keeps the car near
# 130 MPH where a blind pulse leaves it at 12 to 28.
GAUGE = (0, 8, 16, 158)
GAUGE_LIT = 200
SHIFT_AT = 112
# How often the gauge is read while driving.
SHIFT_SAMPLE = 12
# How long the results screen takes to appear and the save to be written.
RESULTS_SETTLE = 240
# How long a key is held, and how long the screen is left to settle.
HOLD = 10
IDLE = 90
# The track list's nine rows, in screen pixels.
ROWS = 9
TOP = 30
BOTTOM = 136
LEFT = 24
RIGHT = 150
# A row with more orange than this is unlocked; the scroll arrow carries
# about ten of its own, and a drawn row carries hundreds.
ORANGE = sv.ORANGE_THRESHOLD
# Enough ink in the row bands to be a list of text rather than a road.
LIST_INK = 1500
# The race types on screen do not take the ROM's seven lists in order: the
# first row draws list 0, the second draws list 2.
MODE_LIST = {0: 0, 1: 2}


def read_png(data: bytes) -> tuple:
    """A minimal reader for the 8-bit RGBA, non-interlaced files mGBA writes."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    at = 8
    width = height = 0
    raw = b""
    while at < len(data):
        length, kind = struct.unpack_from(">I4s", data, at)
        body = data[at + 8:at + 8 + length]
        if kind == b"IHDR":
            width, height, depth, colour = struct.unpack_from(">IIBB", body, 0)
            if (depth, colour) != (8, 6):
                raise ValueError(f"expected 8-bit RGBA, got {depth}/{colour}")
        elif kind == b"IDAT":
            raw += body
        at += 12 + length
    stream = zlib.decompress(raw)
    stride = width * 4
    out = bytearray()
    previous = bytearray(stride)
    pos = 0
    for _ in range(height):
        kind = stream[pos]
        line = bytearray(stream[pos + 1:pos + 1 + stride])
        pos += 1 + stride
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b = previous[i]
            c = previous[i - 4] if i >= 4 else 0
            if kind == 1:
                line[i] = (line[i] + a) & 0xFF
            elif kind == 2:
                line[i] = (line[i] + b) & 0xFF
            elif kind == 3:
                line[i] = (line[i] + (a + b) // 2) & 0xFF
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pick = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pick) & 0xFF
        out += line
        previous = line
    return bytes(out), width, height


def band(row: int) -> tuple:
    """The first and last pixel row of one list entry."""
    step = (BOTTOM - TOP) / ROWS
    return int(TOP + row * step), int(TOP + (row + 1) * step)


def classify(pixels: bytes, width: int, y0: int, y1: int) -> dict:
    """How many orange, grey and white pixels a band of rows holds."""
    counts = {"orange": 0, "red": 0, "grey": 0, "white": 0}
    for y in range(y0, y1):
        for x in range(LEFT, RIGHT):
            at = (y * width + x) * 4
            r, g, b = pixels[at], pixels[at + 1], pixels[at + 2]
            if r > 150 and b < 90 and 40 < g < 80:
                counts["red"] += 1
            elif r > 150 and b < 90 and 80 <= g < 170:
                counts["orange"] += 1
            elif r > 200 and g > 200 and b > 200:
                counts["white"] += 1
            elif abs(r - g) < 40 and abs(g - b) < 40 and 90 < r < 200:
                counts["grey"] += 1
    return counts


class Driver:
    """A core that is asked where it is before it is told what to press."""

    def __init__(self, core, runtime, shots: Path | None = None):
        self.core = core
        self.runtime = runtime
        self.shots = shots
        if shots:
            shots.mkdir(parents=True, exist_ok=True)
        self.taken = 0
        self.context = struct.unpack("<I", core.read(CONTEXT_POINTER, 4))[0]

    def depth(self) -> int:
        return self.core.read(self.context + DEPTH_AT, 1)[0]

    def frame(self, tag: str) -> tuple:
        """Screenshot, decoded. Kept on disk only when --shots asked for it."""
        self.taken += 1
        name = f"{self.taken:02d}_{tag}.png"
        where = (self.shots or Path(".")) / name
        self.core.screenshot(str(where))
        data = where.read_bytes()
        if self.shots is None:
            where.unlink()
        pixels, width, _ = read_png(data)
        return pixels, width, name

    def tap(self, key: str, tag: str = "") -> tuple:
        self.runtime.tap(self.core, key, hold=HOLD)
        self.runtime.run_frames(self.core, IDLE)
        return self.frame(tag or key.lower())

    def rows(self, pixels: bytes, width: int) -> list:
        return [classify(pixels, width, *band(row)) for row in range(ROWS)]

    def cursor(self, rows: list) -> int | None:
        """Which row is drawn white, if any: its own colour is hidden."""
        row = max(range(ROWS), key=lambda r: rows[r]["white"])
        return row if rows[row]["white"] > ORANGE else None

    def is_list(self, pixels: bytes, width: int) -> bool:
        if self.depth() != LIST_DEPTH:
            return False
        inked = sum(c["grey"] + c["white"] + c["orange"]
                    for c in self.rows(pixels, width))
        return inked > LIST_INK

    def is_race(self, pixels: bytes, width: int) -> bool:
        """A race draws a HUD box in the corner; no menu does.

        Ink will not do it: a street scene has as much of it as a list of
        text, and the depth is the same as the options screen's.
        """
        x0, x1, y0, y1 = RACE_HUD
        red = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                at = (y * width + x) * 4
                r, g, b = pixels[at], pixels[at + 1], pixels[at + 2]
                if r > 150 and b < 90 and g < 80:
                    red += 1
        return red > RACE_HUD_RED

    def is_options(self, pixels: bytes, width: int) -> bool:
        return (self.depth() == OPTIONS_DEPTH
                and not self.is_race(pixels, width))

    def gauge_fill(self, pixels: bytes, width: int) -> int:
        """How many rows of the rev gauge are lit, which is the revs."""
        x0, x1, y0, y1 = GAUGE
        rows = 0
        for y in range(y0, y1):
            for x in range(x0, x1):
                at = (y * width + x) * 4
                if pixels[at] + pixels[at + 1] + pixels[at + 2] > GAUGE_LIT:
                    rows += 1
                    break
        return rows

    def option_value(self, pixels: bytes, width: int, row: int) -> str:
        """A hash of one option row's value, which is all a press changes."""
        y0 = OPTIONS_TOP + row * OPTIONS_STEP
        out = bytearray()
        for y in range(y0, y0 + OPTIONS_STEP):
            for x in range(VALUE_LEFT, VALUE_RIGHT):
                at = (y * width + x) * 4
                out += bytes(pixels[at:at + 3])
        return hashlib.sha256(bytes(out)).hexdigest()[:12]

    def to_options(self, mode_row: int, entry: int = 0) -> bool:
        """Reach the race-options screen by picking one unlocked entry."""
        if not self.to_list(mode_row):
            return False
        for _ in range(entry):
            self.tap("DOWN", "to_entry")
        pixels, width, _ = self.tap("A", "open_options")
        return self.is_options(pixels, width)

    def cycle_option(self, row: int, presses: int) -> list:
        """Press RIGHT on one row and read the value each press leaves."""
        pixels, width, _ = self.frame(f"row{row}_start")
        order = [self.option_value(pixels, width, row)]
        for press in range(presses):
            pixels, width, _ = self.tap("RIGHT", f"row{row}_right{press + 1}")
            order.append(self.option_value(pixels, width, row))
        return order

    def to_depth(self, want: int, limit: int = 8) -> bool:
        """Press B until the stack is as shallow as asked."""
        for _ in range(limit):
            if self.depth() <= want:
                break
            self.tap("B", f"up_to_{want}")
        return self.depth() == want

    def to_list(self, mode_row: int) -> bool:
        """Reach one race type's track list, checking the screen after each key."""
        if not self.to_depth(ROOT_DEPTH):
            return False
        self.tap("A", "random_race")
        if self.depth() != TYPES_DEPTH:
            return False
        for _ in range(mode_row):
            self.tap("DOWN", "mode")
        pixels, width, _ = self.tap("A", "open_list")
        return self.is_list(pixels, width)

    def read_list(self, entries: int) -> dict:
        """Which entries of the open list are unlocked, over four windows.

        The list shows nine rows at a time and draws the cursor's own row
        white, so it is read at the top and at the end, once with the cursor
        on the first visible row and once with it moved off.
        """
        windows = []

        def record(tag: str, offset: int) -> None:
            pixels, width, name = self.frame(tag)
            rows = self.rows(pixels, width)
            windows.append({"tag": tag, "shot": name, "offset": offset,
                            "cursor": self.cursor(rows),
                            "is_list": self.is_list(pixels, width),
                            "rows": rows})

        record("list_top", 0)
        self.tap("DOWN", "one_down")
        record("list_down", 0)
        for _ in range(ROWS + 4):
            self.tap("DOWN", "scroll")
        end = max(0, entries - ROWS)
        record("list_end", end)
        self.tap("UP", "one_up")
        record("list_endup", end)

        lit = {}
        for window in windows:
            if not window["is_list"]:
                continue
            for row, counts in enumerate(window["rows"]):
                entry = window["offset"] + row
                if entry >= entries or row == window["cursor"]:
                    continue
                lit[entry] = lit.get(entry, False) or counts["orange"] > ORANGE
        return {"windows": windows,
                "lit": [entry for entry in range(entries) if lit.get(entry)],
                "unread": [entry for entry in range(entries)
                           if entry not in lit]}


def plant(groups=(), bits=()) -> bytes:
    """A save image with some unlock entries set and a valid checksum."""
    image = bytearray(sv.build(name="DRIVE", language=0))
    image[0] = 0x01
    for bit in bits:
        image[sv.UNLOCK_WORD_AT + bit // 8] |= 1 << (bit % 8)
    image = bytearray(sv.set_unlock(bytes(image), groups))
    image[sv.SETTINGS_AT] = 0x45
    struct.pack_into("<I", image, sv.CHECKSUM_AT, sv.checksum(bytes(image)))
    return bytes(image)


def cycle_options(driver: "Driver", mode_row: int, entry: int,
                  presses: int) -> list:
    """Open the race-options screen and count what each row offers.

    The row records give every row a maximum and a floor, and nothing had
    ever read either off the screen. Pressing RIGHT and hashing the value's
    band does, and the counts are what `values_on_screen` predicts.
    """
    import decode_front_end as fe

    if not driver.to_options(mode_row, entry):
        return []
    out = []
    for row in range(OPTIONS_ROWS):
        if row:
            driver.tap("DOWN", f"to_row{row}")
        order = driver.cycle_option(row, presses)
        distinct = list(dict.fromkeys(order))
        record = fe.OPTIONS_ROWS[row]
        out.append({"row": row, "order": order, "distinct": len(distinct),
                    "predicted": fe.values_on_screen(record),
                    "wrapped": order[0] in order[1:]})
    return out


def hold_a_race(driver: "Driver", core, read_save, image: bytes,
                chunks: int, shift: bool = False) -> dict:
    """Start the race and hold the accelerator, watching the save.

    A drag race finishes this way; a circuit race does not, because nothing
    steers. What the save does at the finish is the point. With `shift`, the
    gauge is read before every chunk and R is pressed when the revs are up,
    which is the difference between 12 MPH and 130.
    """
    driver.tap(THROTTLE, "go")
    throttle = 1 << driver.runtime.KEYS[THROTTLE]
    gear = 1 << driver.runtime.KEYS[SHIFT]
    hold = SHIFT_SAMPLE if shift else RACE_HOLD
    log = []
    raced = shifted = False
    shifts = 0
    for step in range(chunks):
        keys = throttle
        if shift:
            pixels, width, name = driver.frame(f"s{step:04d}")
            racing = driver.is_race(pixels, width)
            if racing and driver.gauge_fill(pixels, width) >= SHIFT_AT:
                keys |= gear
                shifts += 1
            driver.runtime.run_frames(core, hold, keys)
        else:
            driver.runtime.tap(core, THROTTLE, hold=hold)
            driver.runtime.run_frames(core, RACE_SETTLE)
            pixels, width, name = driver.frame(f"t{(step + 1) * hold:06d}")
            racing = driver.is_race(pixels, width)
        raced = raced or racing
        shifted = shifted or shifts > 0
        now = read_save()
        log.append({"step": step, "racing": racing, "shot": name,
                    "depth": driver.depth(),
                    "written": [i for i in range(sv.IMAGE_BYTES)
                                if now[i] != image[i]],
                    "races": now[sv.RACES_FINISHED_AT]})
        over = (len(log) >= RACE_SAMPLES
                and not any(entry["racing"] for entry in log[-RACE_SAMPLES:]))
        if raced and over:
            break
    return {"raced": raced, "log": log, "shifts": shifts}


def run(rom: Path, mode_row: int, groups, bits, shots: Path | None,
        options: bool = False, entry: int = 0, presses: int = 8,
        race: int = 0, shift: bool = False) -> dict:
    """Boot with a planted profile and read one race type's track list."""
    import nfs_runtime
    import probe_car_atlas_map as garage

    image = plant(groups, bits)
    core, _ = nfs_runtime.open_core(rom, ROM_SHA256)
    lib = core.lib
    lib.retro_get_memory_data.restype = ctypes.c_void_p
    lib.retro_get_memory_data.argtypes = [ctypes.c_uint]
    lib.retro_get_memory_size.restype = ctypes.c_size_t
    lib.retro_get_memory_size.argtypes = [ctypes.c_uint]
    nfs_runtime.run_frames(core, 1)
    size = lib.retro_get_memory_size(SAVE_RAM)
    buffer = bytearray(b"\xff" * size)
    buffer[:sv.IMAGE_BYTES] = sv.file_order(image)
    ctypes.memmove(lib.retro_get_memory_data(SAVE_RAM), bytes(buffer), size)

    garage.walk_script(core, None, "drive")
    for key, idle, hold in garage.GARAGE_WALK:
        if key:
            nfs_runtime.tap(core, key, hold=hold)
        nfs_runtime.run_frames(core, idle)

    driver = Driver(core, nfs_runtime, shots)
    report = {"mode_row": mode_row, "groups": list(groups),
              "bits": list(bits), "planted": sv.unlocked_tracks(image),
              "reached": False}
    def read_save() -> bytes:
        live = bytes((ctypes.c_ubyte * size).from_address(
            lib.retro_get_memory_data(SAVE_RAM)))
        return sv.file_order(live[:sv.IMAGE_BYTES])

    if race:
        if driver.to_options(mode_row, entry):
            report["reached"] = True
            report.update(hold_a_race(driver, core, read_save, image, race,
                                      shift))
            # The game writes the save a little after the race leaves the
            # screen, so the results screen has to be waited out.
            nfs_runtime.run_frames(core, RESULTS_SETTLE)
            after = read_save()
            report["after"] = {
                "written": [i for i in range(sv.IMAGE_BYTES)
                            if after[i] != image[i]],
                "races": after[sv.RACES_FINISHED_AT],
                "valid": sv.verify(after),
                "unlocks": list(sv.unlocked_tracks(after))}
    elif options:
        report["options"] = cycle_options(driver, mode_row, entry, presses)
        report["reached"] = bool(report["options"])
    elif driver.to_list(mode_row):
        entries = len(sv.CIRCUIT_LIST) if MODE_LIST[mode_row] == 0 else 4
        report["reached"] = True
        report["entries"] = entries
        report.update(driver.read_list(entries))
    report["depth"] = driver.depth()
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    return report


def check() -> int:
    """The offline half: the row bands, and the table they were read into."""
    bad = 0

    def want(condition: bool, said: str) -> None:
        nonlocal bad
        print(f"    {'ok  ' if condition else 'FAIL'} {said}")
        if not condition:
            bad += 1

    print("\n  the frame the driver reads")
    bands = [band(row) for row in range(ROWS)]
    want(bands[0][0] == TOP and bands[-1][1] <= BOTTOM
         and all(b[1] > b[0] for b in bands),
         f"{ROWS} row bands between y {TOP} and {BOTTOM}, none empty")
    want(ORANGE > 10,
         f"a row counts as unlocked above {ORANGE} orange pixels, clear of "
         f"the scroll arrow's own ten")

    print("\n  the table those readings were composed into")
    want(set(MODE_LIST) == {0, 1} and MODE_LIST[1] == 2,
         f"the first two race types draw ROM lists {MODE_LIST[0]} and "
         f"{MODE_LIST[1]}, which is where the four-track list came from")
    want(len(sv.TRACK_UNLOCKS) == 16
         and sorted(index for tracks in sv.TRACK_UNLOCKS.values()
                    for index in tracks) == list(range(1, 32, 2)),
         "sixteen groups cover the sixteen odd track records")
    empty = sv.build(name="DRIVE", language=0)
    for groups, expected in sv.PREDICTED_PLANTS:
        got = sv.unlocked_tracks(sv.set_unlock(empty, groups))
        want(got == tuple(sorted(expected)),
             f"{','.join(groups) or 'nothing'} -> {list(got)}")
    print("\n  all checks pass" if not bad else f"\n  {bad} checks FAILED")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--mode", type=int, default=0,
                        help="which race type to open, by row (0 or 1)")
    parser.add_argument("--groups", default="",
                        help="unlock entries to plant, e.g. w1,w7,h3,bonus")
    parser.add_argument("--bits", default="",
                        help="bare bits to plant, counted from byte 36 bit 0")
    parser.add_argument("--shots", type=Path,
                        help="keep every frame here instead of discarding it")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--options", action="store_true",
                        help="open the race-options screen and cycle its rows")
    parser.add_argument("--entry", type=int, default=0,
                        help="which list entry to pick, for --options")
    parser.add_argument("--presses", type=int, default=8,
                        help="how many times to press RIGHT on each row")
    parser.add_argument("--race", type=int, default=0, metavar="CHUNKS",
                        help="start the race and hold the accelerator for "
                             "this many chunks, watching the save")
    parser.add_argument("--shift", action="store_true",
                        help="read the rev gauge and shift with --race")
    parser.add_argument("--check", action="store_true",
                        help="run the offline checks alone")
    args = parser.parse_args(argv)

    if args.check:
        return check()
    if args.rom is None:
        parser.error("--rom is needed unless --check")
    groups = [g for g in args.groups.split(",") if g]
    bits = [int(b, 0) for b in args.bits.split(",") if b]
    report = run(args.rom, args.mode, groups, bits, args.shots,
                 args.options, args.entry, args.presses, args.race,
                 args.shift)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"  mode row {args.mode}, planted {list(report['planted'])}")
    if args.race:
        if not report["reached"]:
            print(f"    the options screen was not reached; "
                  f"depth {report['depth']}")
            return 1
        chunks = len(report["log"])
        print(f"    {'raced' if report['raced'] else 'never raced'} for "
              f"{chunks} chunks"
              + (f", {report['shifts']} shifts" if args.shift else ""))
        after = report["after"]
        print(f"    the game wrote bytes {after['written']}; checksum "
              f"{'valid' if after['valid'] else 'INVALID'}")
        print(f"    races finished (byte {sv.RACES_FINISHED_AT}): "
              f"{after['races']}; unlocks {after['unlocks']}")
        return 0 if report["raced"] else 1
    if args.options:
        if not report["reached"]:
            print(f"    the options screen was not reached; "
                  f"depth {report['depth']}")
            return 1
        bad = 0
        for row in report["options"]:
            agrees = row["distinct"] == row["predicted"]
            bad += not agrees
            print(f"    row {row['row']}: {row['distinct']} values over "
                  f"{args.presses} presses, predicted {row['predicted']}"
                  f"  {'ok' if agrees else 'MISMATCH'}"
                  f"{', wraps' if row['wrapped'] else ''}")
        return 1 if bad else 0
    if not report["reached"]:
        print(f"    the driver did not reach a list; depth {report['depth']}")
        return 1
    lit = [sv.CIRCUIT_LIST[e] for e in report["lit"]] \
        if MODE_LIST[args.mode] == 0 else report["lit"]
    print(f"    rows lit {report['lit']}"
          + (f", track records {lit}" if MODE_LIST[args.mode] == 0 else ""))
    if report["unread"]:
        print(f"    entries no window could read: {report['unread']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
