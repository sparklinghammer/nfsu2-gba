r"""Read the variable each run of menu pictures adds to its base.

Section 8dv took a picture into a *run* when a call site passes ``base +
variable`` and every record from the base to it has the base's size. What
the variable can be was not read, so 38 menu pictures were settled only by
that reading of the directory (grade RUN). This reads the variables from
the code. (Model spec section 8eh.)

Each site's variable is traced to the instructions that write it; the
instructions are pinned by hash, and the values they allow are written
here as ranges, with the reading that gives them:

``4 + n`` (screens 15 and 16, ``0x08124566``)
    ``n`` counts the ``k`` in 0..9 for which ``0x0812B1D0(k)`` is not
    zero: 0 to 10.
``127 + n`` (screen 23, ``0x0811B6DA``)
    ``n`` is ``[context + 0x718]``: set to 0 when the screen opens, one
    more before each draw, and back to 8 past 19: 1 to 19.
``154 + n`` (screen 28, ``0x0811C17E``)
    ``n`` is ``[context + 0x6A8]``: set to 1, one less while above 0, one
    more while below 3; it also indexes a table of four: 0 to 3.
``172 + n`` (screen 28, ``0x0811C38E``)
    ``n`` is the word at ``0x03006418``: set to 0, or to 2 (q + 1) with q a
    quotient by 100, and made odd by one more; its half indexes a table of
    four strings: 0 to 7.
``96 + digit`` (screens 22, 23, 28, 29)
    the characters of a number written in decimal by ``0x0812CDB8`` plus
    0x30, or a field plus 0x60: the ten digits.

``--watch`` (EXP-0033) checks the readings in the emulator: each screen is
entered by the poke of EXP-0028's forced tour, and the variables read in
RAM are noted at every frame while it is shown. The numbers whose digits
are drawn are read the same way.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/read_run_variables.py --rom $gbaRom --output output/run_variables.json
    $gbaPython -I scripts/read_run_variables.py --rom $gbaRom --watch `
        --work-dir $env:TEMP\nfsu2_exp0033 --output experiments/EXP-0033/run_variables.json
"""

from __future__ import annotations

import argparse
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

ROM_SHA256 = sites.ROM_SHA256
CONTEXT_POINTER = 0x030058AC
SCREEN_AT = 0x412
ITOA = 0x12CDB8
DIGIT_BASE = 2 * sites.ASCII_ZERO       # a digit's character plus 0x30

# (site, base, screens, the variable, its values, the reading, what to watch)
# A watched entry is (name, address or context offset, shift right, kind).
RUNS = (
    {"site": 0x124566, "base": 4, "screens": (15, 16),
     "variable": "how many of ten flags 0x0812B1D0(k), k = 0..9, are set",
     "values": range(0, 11),
     "reading": "0x0812453A..0x08124566: r5 starts at 0, the loop runs k from 0 to "
                "r7 = 10 and adds one when the call returns not zero",
     "watch": ()},
    {"site": 0x11B6DA, "base": 127, "screens": (23,),
     "variable": "[context + 0x718], a frame counter",
     "values": range(1, 20), "holds": range(0, 20),
     "reading": "set to 0 at 0x0811B7EC (0x710 + 8, when the screen opens); one more at "
                "0x0811B6C0 before each draw; 8 when past 19 (0x0811B6C4)",
     "watch": (("+0x718", 0x718, 0, "context"),)},
    {"site": 0x11C17E, "base": 154, "screens": (28,),
     "variable": "[context + 0x6A8]",
     "values": range(0, 4),
     "reading": "set to 1 at 0x0811BDBA; one less while above 0 at 0x0811C8CA; one more "
                "while not above 2 at 0x0811C8EC; it indexes the four words at "
                "rom:0x78CA48",
     "watch": (("+0x6A8", 0x6A8, 0, "context"),)},
    {"site": 0x11C38E, "base": 172, "screens": (28,),
     "variable": "the word at 0x03006418",
     "values": range(0, 8),
     "reading": "0 at 0x0811C7EC; 2 * (q + 1) at 0x0811C778, q a quotient by 100; one "
                "more when even at 0x0811C3A6; its half indexes the four string ids at "
                "rom:0x78CA58",
     "watch": (("0x03006418", 0x03006418, 0, "global"),)},
)
DIGIT_SITES = (
    {"site": 0x11AAB6, "screens": (22,), "number": "[context + 0x6B8] >> 8",
     "watch": (("+0x6B8 >> 8", 0x6B8, 8, "context"),)},
    {"site": 0x11B5BC, "screens": (23, 28),
     "number": "the number 0x0811B568 is given; on screen 23, [context + 0x700] >> 4",
     "watch": (("+0x700 >> 4", 0x700, 4, "context"),)},
    {"site": 0x11B6B2, "screens": (23,), "number": "[context + 0x70C], a digit plus 0x60",
     "watch": (("+0x70C", 0x70C, 0, "context"),)},
    {"site": 0x11C2BA, "screens": (28,), "number": "a number written at 0x0811C250",
     "watch": ()},
    {"site": 0x11CFCE, "screens": (29,), "number": "[context + 0x594]",
     "watch": (("+0x594", 0x594, 0, "context"),)},
)
PIN_RANGES = ((0x12453A, 0x12456A), (0x11B6A2, 0x11B6DE), (0x11B7B8, 0x11B7FA),
              (0x11BDA6, 0x11BDBC), (0x11C8B2, 0x11C8F0), (0x11C368, 0x11C3A8),
              (0x11C76A, 0x11C77A), (0x11C7E8, 0x11C7EE), (0x11AA5A, 0x11AABA),
              (0x11B568, 0x11B5C0), (0x11C2B0, 0x11C2BE), (0x11CF7A, 0x11CFD2))


def pin_digest(rom: bytes) -> str:
    """One digest over every range of code a reading here relies on."""
    h = hashlib.sha256()
    for start, end in PIN_RANGES:
        h.update(rom[start:end])
    return h.hexdigest()


READ_DIGEST = "2f400c507fac6d28b967d7e682c233a3a7054b886d3b29ce13fd9a58e4e44f04"


def check_code(rom: bytes, digest: str | None = None) -> None:
    """Refuse an image whose code is not the code read here."""
    wanted = digest or READ_DIGEST
    if pin_digest(rom) != wanted:
        raise ValueError("the code the run variables were read from has changed")


def menu_sizes(rom: bytes) -> list[tuple[int, int]]:
    return [(r["width"], r["height"]) for r in pictures.read_records(rom, pictures.MENUS)]


def reached(base: int, values, sizes: list[tuple[int, int]]) -> list[int]:
    """The pictures base + value names, kept only inside the base's run."""
    if not 0 <= base < len(sizes):
        raise ValueError(f"base {base} is not a picture")
    out = []
    for value in values:
        if value < 0:
            raise ValueError(f"a negative value {value} for base {base}")
        picture = base + value
        if picture == base or sites.run_from(sizes, base, picture):
            out.append(picture)
    return out


def digits_of(numbers) -> list[int]:
    """The decimal digits the numbers are written with."""
    return sorted({int(c) for n in numbers for c in str(abs(int(n)))})


def variable_of(rom: bytes) -> dict[int, str]:
    """For each picture a run's variable names: the site and the variable, in words.

    Light: it reads the directory's sizes, not every call site; ``build``
    checks the sites themselves.
    """
    check_code(rom)
    sizes = menu_sizes(rom)
    out: dict[int, str] = {}
    for run in RUNS:
        for picture in reached(run["base"], run["values"], sizes):
            out.setdefault(picture, f"0x{0x08000000 + run['site']:08X} adds {run['variable']} "
                                    f"({min(run['values'])} to {max(run['values'])}) to "
                                    f"{run['base']}")
    for picture in reached(DIGIT_BASE, range(10), sizes):
        out.setdefault(picture, "a digit of a number written in decimal, plus 0x30, at five "
                                "sites")
    return out


def build(rom: bytes, digest: str | None = None) -> dict:
    """Each run's variable, its values, and the pictures they name."""
    check_code(rom, digest)
    sizes = menu_sizes(rom)
    found = sites.read_sites(rom)
    bases = {(s["site"], s["value"]) for s in found["sites"] if s["kind"] == "base"}
    runs = []
    for run in RUNS:
        if (run["site"], run["base"]) not in bases:
            raise ValueError(f"0x{run['site']:X} is not a base site of {run['base']}")
        runs.append({**{k: v for k, v in run.items() if k not in ("values", "holds", "watch")},
                     "values": [min(run["values"]), max(run["values"])],
                     "pictures": reached(run["base"], run["values"], sizes)})
    digit_sites = [s for s in found["sites"] if s["kind"] == "base"
                   and s.get("value") == DIGIT_BASE]
    if sorted(s["site"] for s in digit_sites) != sorted(d["site"] for d in DIGIT_SITES):
        raise ValueError("the digit sites are not the five read")
    digits = reached(DIGIT_BASE, range(10), sizes)
    named = {p for r in runs for p in r["pictures"]} | set(digits)
    every_run = set()
    for site in found["sites"]:
        if site["kind"] == "base":
            base = site["value"]
            k = base + 1
            while sites.run_from(sizes, base, k):
                every_run.add(k)
                k += 1
    return {"rom_sha256": hashlib.sha256(rom).hexdigest(),
            "runs": runs,
            "digits": {"base": DIGIT_BASE, "pictures": digits,
                       "sites": [{k: v for k, v in d.items() if k != "watch"}
                                 for d in DIGIT_SITES],
                       "reading": "a character of a number written in decimal by "
                                  "0x0812CDB8, plus 0x30: '0'..'9' are 96..105"},
            "run_pictures": sorted(every_run),
            "named_by_a_variable": sorted(named & every_run),
            "not_named": sorted(every_run - named)}


# --- In the emulator (EXP-0033) ---------------------------------------------

def read_word(core, address: int) -> int:
    return struct.unpack("<i", bytes(core.read(address, 4)))[0]


class Watcher:
    """Notes the watched variables at each frame while the screen is shown."""

    def __init__(self, screen: int, watched: list[tuple]):
        self.screen, self.watched = screen, watched
        self.frame, self.on, self.shown = 0, True, 0
        self.seen: dict[str, set[int]] = {name: set() for name, *_ in watched}

    def look(self, core) -> None:
        context = read_word(core, CONTEXT_POINTER) & 0xFFFFFFFF
        if not 0x02000000 <= context < 0x03008000:
            return
        if core.read(context + SCREEN_AT, 1)[0] != self.screen:
            return
        self.shown += 1
        for name, where, shift, kind in self.watched:
            address = context + where if kind == "context" else where
            self.seen[name].add(read_word(core, address) >> shift)


def watch(rom: bytes, work: Path, screens: tuple[int, ...] = (22, 23, 28, 29)) -> dict:
    """EXP-0033: each screen entered by the forced tour's poke, its variables noted."""
    import find_pictures_on_screen as on_screen
    import nfs_runtime as rt

    out = {}
    work.mkdir(parents=True, exist_ok=True)
    here = Path.cwd()
    os.chdir(work)
    try:
        for screen in screens:
            watched = [w for run in RUNS + DIGIT_SITES if screen in run["screens"]
                       for w in run["watch"]]
            watcher = Watcher(screen, watched)
            image = work / f"bnfe_run_{screen}.gba"
            image.write_bytes(rom)
            try:
                core, _digest = rt.open_core(image, ROM_SHA256)
                with on_screen.Sliced(rt, watcher, every=1):
                    told = on_screen.route_forced(rom, rt, core, screen)
                    for _ in range(4):
                        rt.tap(core, "A", hold=8)
                        rt.run_frames(core, 400)
                core.lib.retro_unload_game()
                core.lib.retro_deinit()
            finally:
                for left in work.glob(f"bnfe_run_{screen}.*"):
                    left.unlink(missing_ok=True)
            out[str(screen)] = {"what_was_written": told + "; then A four times",
                                "frames": watcher.frame, "frames_shown": watcher.shown,
                                "seen": {k: sorted(v) for k, v in watcher.seen.items()}}
            print(f"  screen {screen}: {watcher.shown} of {watcher.frame} frames shown; "
                  + "; ".join(f"{k}: {len(v)} values" for k, v in watcher.seen.items()))
    finally:
        os.chdir(here)
        for left in work.glob("*.png"):
            left.unlink(missing_ok=True)
    return {"rom_sha256": hashlib.sha256(rom).hexdigest(), "screens": out}


def judge(static: dict, watched: dict) -> dict:
    """What the emulator showed against what the code allows."""
    rows = []
    for run in RUNS + DIGIT_SITES:
        for name, *_rest in run["watch"]:
            seen = set()
            for screen in run["screens"]:
                seen |= set(watched["screens"].get(str(screen), {}).get("seen", {}).get(name, ()))
            row = {"site": run["site"], "variable": name, "seen": sorted(seen)}
            if "values" in run:
                row["outside_the_reading"] = sorted(seen - set(run.get("holds", run["values"])))
                row["pictures_seen_named"] = sorted(
                    run["base"] + v for v in seen if v in run["values"] and v)
            else:
                row["digits"] = digits_of(seen)
            rows.append(row)
    return {"rows": rows,
            "outside_any_reading": [r for r in rows if r.get("outside_the_reading")]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    found = build(rom)
    for run in found["runs"]:
        print(f"0x{0x08000000 + run['site']:08X} base {run['base']}: {run['variable']} in "
              f"{run['values']} -> pictures {run['pictures'][0]}..{run['pictures'][-1]}")
    print(f"digits: {found['digits']['pictures']}")
    print(f"run pictures: {len(found['run_pictures'])}; named by a variable read: "
          f"{len(found['named_by_a_variable'])}; not: {found['not_named']}")
    if args.watch:
        if not args.work_dir:
            raise SystemExit("--watch needs --work-dir")
        watched = watch(rom, args.work_dir)
        found = {"static": found, "watched": watched, "judged": judge(found, watched)}
        for row in found["judged"]["rows"]:
            print(f"  0x{row['site']:X} {row['variable']}: {row['seen'][:24]}"
                  + (f" outside: {row['outside_the_reading']}" if row.get("outside_the_reading")
                     else "") + (f" digits {row['digits']}" if "digits" in row else ""))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8",
                               newline="\n")
        print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
