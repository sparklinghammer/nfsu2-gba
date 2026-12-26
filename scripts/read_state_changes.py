r"""What moves the program from one state to another, and one screen to another.

Section 8dw found 26 program states above the 42 screens; section 8dx
walked seven of them and could not say how the others are entered. This
reads it from the code. (Model spec section 8dy.)

``the state byte``
    ``0x03006080``. It is written by one routine, ``0x080FDF24(state)`` --
    which also starts a fade-out and marks the state as not yet opened --
    and by a few direct stores. Every writer passes a constant, so each is
    an edge: from the states whose routines reach the writer, to the state
    written. A state no writer names is not entered by anything found.

``the front end's exit code``
    The 42 screens do not write the state. A screen's handler leaves a
    code in ``0x03005950`` and the front end's runner turns it into a
    state: 13 into state 8, 8 and 9 into state 13, 5 into state 14, and 7
    into a race. So a screen that writes 13 is the door to state 8.

``the screens' own graph``
    A screen opens another by ``0x08126944(screen)``, which pushes the
    screen left on a stack of twenty and asks for the change. Its callers
    pass a constant: which screen can open which.

``the logos``
    State 0 shows its pictures from a table: the picture at
    ``rom:0x786C60`` and its bank at ``rom:0x786C6C``, one pair a stage,
    -1 ending both.

Everything is a static reading of one ROM. A function reached only through
a pointer this does not follow gives its writer no source; reachability is
not execution.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/read_state_changes.py --rom $gbaRom `
        --output output/state_changes.json
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# python -I implies -P: neither directory is on the path by itself.
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import read_picture_sites as sites  # noqa: E402

ROM_SHA256 = sites.ROM_SHA256
STATE_AT = 0x03006080
SET_STATE = 0x0FDF24                   # strb r0 to the state; -16 to the fade; 0 to 0x030059D0
EXIT_CODE_AT = 0x03005950
GO_TO_SCREEN = 0x126944
FRONT_END_RUNNER = 0x11E020
# What the front end's runner does with a screen's exit code: the compare,
# and the state it then passes to SET_STATE (None: it starts a race by
# writing 4 to 0x030059D0). Pinned to the instructions read.
EXIT_CODES = (
    {"code": 13, "compare": 0x11E1AE, "state": 8, "call": 0x11E216},
    {"code": 8, "compare": 0x11E21E, "state": 13, "call": 0x11E2B2},
    {"code": 9, "compare": 0x11E2A0, "state": 13, "call": 0x11E2B2},
    {"code": 5, "compare": 0x11E2C0, "state": 14, "call": 0x11E2C6},
    {"code": 7, "compare": 0x11E2CC, "state": None, "call": None},
)
EXIT_READING = (0x11E192, 0x11E2E6,
                "3176cbde8a5c0cd229c1a56858a37fc2a288438b03236e1a3acfea93a486c9e4")
# State 0's two tables, each with the instruction that loads its address.
LOGO_PICTURES = (0x786C60, 0x0FDCB0)
LOGO_BANKS = (0x786C6C, 0x0FDECA)
LOGO_MOST = 8
# State 17 is set in two places, each behind compares of one signed byte:
# after the results when it is 8 or 15, at a race's end when it is 19 (the
# race loop then makes it 8), 8 or 15. (address, halfword there.)
GATE_BYTE = 0x030062F8
GATE_COMPARES = ((0x10B642, 0x2808), (0x10B646, 0x280F),
                 (0x0FC7B2, 0x2813), (0x0FC7F8, 0x2808), (0x0FC7FC, 0x280F))
GATE_VALUES = (8, 15, 19)
GATED_STATE = 17
# How the two states no writer names are still entered or left alone.
BY_ANOTHER_WAY = {
    0: "state 2's runner returns 0 and the main loop (0x080FC5BC) sets the pending "
       "state, +1 of the block, which is 0 at the boot",
}
STORE = {1: 0x7000, 2: 0x8000, 4: 0x6000}     # strb, strh, str with an immediate offset
SCAN_AHEAD = 0x200                     # bytes a literal's register is followed for


def stores_to(rom: bytes, address: int, width: int, starts: list[int],
              offsets: tuple[int, ...] = (0,), bounds: tuple[int, int] = sites.CODE) -> list:
    """Every store through a register that holds a literal address.

    From each ``ldr rN, =address`` the register is followed to the end of
    its function, or until it is overwritten -- a call overwrites r0 to
    r3. A ``strb``/``strh``/``str`` through it at one of ``offsets`` is a
    store: (site, offset, source register, function).
    """
    if width not in STORE:
        raise ValueError(f"a store of {width} bytes")
    lo, hi = bounds
    out = []
    seen = set()
    for at in range(lo, hi, 2):
        if sites.literal(rom, at) != address:
            continue
        function = sites.owner(starts, at)
        after = bisect.bisect_right(starts, at)
        end = min(starts[after] if after < len(starts) else hi, at + SCAN_AHEAD, hi - 2)
        holds = {sites.half(rom, at) >> 8 & 7}
        here = at + 2
        while here < end and holds:
            word = sites.half(rom, here)
            if sites.bl_target(rom, here) is not None:
                holds = {register for register in holds if register >= 4}
                here += 4
                continue
            if (word & 0xF800 == STORE[width] and word >> 3 & 7 in holds
                    and (word >> 6 & 0x1F) * (width if width > 1 else 1) in offsets
                    and here not in seen):
                seen.add(here)
                out.append((here, (word >> 6 & 0x1F) * (width if width > 1 else 1),
                            word & 7, function))
            for register in list(holds):
                if sites._writes(word, register) or (
                        word & 0xF800 in (0x2000, 0x4800) and word >> 8 & 7 == register):
                    holds.discard(register)
            if word & 0xFF00 == 0xBD00 or word == 0x4770 or word & 0xFF87 == 0x4700:
                break                                    # pop {pc}, bx lr, bx rN
            here += 2
    return out


class Reading:
    """The call graph and who reaches what, built once for an image."""

    def __init__(self, rom: bytes):
        self.rom = rom
        self.edges = sites.call_edges(rom)
        self.states = sites.program_states(rom)
        self.starts = sorted(set(sites.function_starts(rom, self.edges))
                             | {row[name] for row in self.states
                                for name in ("open", "run") if row[name] is not None})
        graph = sites.call_graph(rom, self.edges, self.starts)
        self.of_state = {row["state"]: (
            (sites.reach(graph, row["open"]) if row["open"] is not None else set())
            | (sites.reach(graph, row["run"]) if row["run"] is not None else set()))
            for row in self.states}
        self.of_screen = [sites.reach(graph, handler)
                          for handler in sites.screen_handlers(rom)]

    def who(self, function: int) -> dict:
        return {"function": function,
                "states": [k for k, reached in self.of_state.items() if function in reached],
                "screens": [k for k, reached in enumerate(self.of_screen)
                            if function in reached]}


def state_writers(reading: Reading) -> list[dict]:
    """Every place the state byte is written, with the state written and who reaches it."""
    rom = reading.rom
    out = []
    for site, target in reading.edges:
        if target == SET_STATE:
            passed = sites.argument(rom, site, 0)
            out.append({"site": site, "by": "the set-state routine",
                        "state": passed.get("value") if passed["kind"] == "constant" else None,
                        **reading.who(sites.owner(reading.starts, site))})
    for site, _offset, source, function in stores_to(rom, STATE_AT, 1, reading.starts):
        if function == sites.owner(reading.starts, SET_STATE):
            continue                                     # the routine's own store
        passed = sites.argument(rom, site, source)
        out.append({"site": site, "by": "a direct store",
                    "state": passed.get("value") if passed["kind"] == "constant" else None,
                    **reading.who(function)})
    return sorted(out, key=lambda row: row["site"])


def exit_codes(reading: Reading) -> dict:
    """The front end's exit codes: what the runner makes of each, and which screens write it."""
    rom = reading.rom
    start, end, digest = EXIT_READING
    if hashlib.sha256(rom[start:end]).hexdigest() != digest:
        raise ValueError("the front end's runner is not the one the exit codes were read from")
    for row in EXIT_CODES:
        if sites.half(rom, row["compare"]) != 0x2800 | row["code"]:
            raise ValueError(f"0x{row['compare']:X} does not compare with {row['code']}")
        if row["call"] is not None:
            passed = sites.argument(rom, row["call"], 0)
            if (sites.bl_target(rom, row["call"]) != SET_STATE
                    or passed.get("value") != row["state"]):
                raise ValueError(f"0x{row['call']:X} does not set state {row['state']}")
    written: dict[int, set[int]] = {}
    for site, _offset, source, function in stores_to(rom, EXIT_CODE_AT, 4, reading.starts):
        passed = sites.argument(rom, site, source)
        if passed["kind"] != "constant":
            continue
        for screen in reading.who(function)["screens"]:
            written.setdefault(passed["value"], set()).add(screen)
    return {"codes": [{"code": row["code"], "state": row["state"],
                       "starts_a_race": row["state"] is None,
                       "screens_that_write_it": sorted(written.get(row["code"], ()))}
                      for row in EXIT_CODES],
            "other_codes_written_by_screens": {
                str(code): sorted(screens) for code, screens in sorted(written.items())
                if code not in {row["code"] for row in EXIT_CODES}}}


def screen_graph(reading: Reading) -> dict[int, list[int]]:
    """Which screen can open which: the constant callers of the go-to-screen routine."""
    out: dict[int, set[int]] = {}
    for site, target in reading.edges:
        if target != GO_TO_SCREEN:
            continue
        passed = sites.argument(reading.rom, site, 0)
        if passed["kind"] != "constant" or not 0 <= passed["value"] < sites.SCREENS:
            continue
        for screen in reading.who(sites.owner(reading.starts, site))["screens"]:
            out.setdefault(screen, set()).add(passed["value"])
    return {screen: sorted(opened) for screen, opened in sorted(out.items())}


def path_to(graph: dict[int, list[int]], start: int, goal: int) -> list[int] | None:
    """The shortest way from one screen to another over the graph; None when there is none."""
    seen, queue = {start: None}, [start]
    while queue:
        here = queue.pop(0)
        if here == goal:
            out = []
            while here is not None:
                out.append(here)
                here = seen[here]
            return out[::-1]
        for opened in graph.get(here, ()):
            if opened not in seen:
                seen[opened] = here
                queue.append(opened)
    return None


def logo_table(rom: bytes, pictures: tuple = LOGO_PICTURES, banks: tuple = LOGO_BANKS) -> list:
    """State 0's stages: (picture, bank), each table read to its -1."""
    out = []
    for (table, loader), name in ((pictures, "pictures"), (banks, "banks")):
        if sites.literal(rom, loader) != sites.ROM_BASE + table:
            raise ValueError(f"0x{loader:X} does not load the table of {name} at 0x{table:X}")
        values = []
        for k in range(LOGO_MOST + 1):
            if table + 4 * k + 4 > len(rom):
                raise ValueError(f"the table of {name} runs past the image")
            value = struct.unpack_from("<i", rom, table + 4 * k)[0]
            if value == -1:
                break
            values.append(value)
        else:
            raise ValueError(f"the table of {name} has no end within {LOGO_MOST} entries")
        out.append(values)
    if len(out[0]) != len(out[1]):
        raise ValueError(f"{len(out[0])} pictures and {len(out[1])} banks")
    if any(not 0 <= bank < sites.BANK_COUNT for bank in out[1]):
        raise ValueError(f"a bank of {out[1]}")
    return [list(pair) for pair in zip(*out)]


def gate(reading: Reading) -> dict:
    """The byte state 17 waits on: who writes it, and whether anyone outside does."""
    rom = reading.rom
    for at, word in GATE_COMPARES:
        if sites.half(rom, at) != word:
            raise ValueError(f"0x{at:X} is not the compare state {GATED_STATE}'s gate was read from")
    writers = []
    for site, _offset, source, function in stores_to(rom, GATE_BYTE, 1, reading.starts):
        passed = sites.argument(rom, site, source)
        writers.append({"site": site,
                        "value": passed.get("value") if passed["kind"] == "constant" else None,
                        **reading.who(function)})
    opening = [row for row in writers if row["value"] in GATE_VALUES]
    return {"byte": GATE_BYTE, "values_that_open_it": list(GATE_VALUES),
            "writers": writers,
            "states_that_write_an_opening_value": sorted(
                {state for row in opening for state in row["states"]}),
            "opening_writers_no_state_reaches": [row["site"] for row in opening
                                                 if not row["states"]]}


def transitions(states: list[dict], writers: list[dict]) -> dict:
    """The states' graph: who is set from where, and who is never set."""
    edges: dict[int, set] = {}
    for row in writers:
        if row["state"] is None:
            continue
        sources = row["states"] or ["no state's routines"]
        edges.setdefault(row["state"], set()).update(sources)
    have = [row["state"] for row in states if row["open"] is not None or row["run"] is not None]
    order = lambda source: (isinstance(source, str), source if isinstance(source, int) else 0)
    return {"set_from": {str(state): sorted(sources, key=order)
                         for state, sources in sorted(edges.items())},
            "states_with_routines": have,
            "never_set_by_a_writer_found": [state for state in have if state not in edges]}


def build(rom: bytes) -> dict:
    reading = Reading(rom)
    writers = state_writers(reading)
    graph = screen_graph(reading)
    codes = exit_codes(reading)
    doors = {str(row["code"]): {
        "state": row["state"],
        "screens": row["screens_that_write_it"],
        "ways_from_the_main_menu": [path_to(graph, 0, screen)
                                    for screen in row["screens_that_write_it"]]}
        for row in codes["codes"] if row["state"] is not None}
    return {"rom_sha256": hashlib.sha256(rom).hexdigest(),
            "state_writers": writers,
            **transitions(reading.states, writers),
            "entered_another_way": {str(k): v for k, v in BY_ANOTHER_WAY.items()},
            "gate_of_state_17": gate(reading),
            "exit_codes": codes,
            "doors_from_the_front_end": doors,
            "screen_graph": {str(screen): opened for screen, opened in graph.items()},
            "logos": logo_table(rom)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    report = build(rom)
    writers = report["state_writers"]
    print(f"{len(writers)} writers of the state byte: "
          f"{sum(1 for w in writers if w['by'] == 'the set-state routine')} calls of the "
          f"set-state routine, {sum(1 for w in writers if w['by'] == 'a direct store')} "
          f"direct stores; {sum(1 for w in writers if w['state'] is None)} not a constant")
    for state, sources in report["set_from"].items():
        print(f"  state {state} is set from {sources}")
    print(f"never set by a writer found: {report['never_set_by_a_writer_found']}")
    for row in report["exit_codes"]["codes"]:
        what = "a race" if row["starts_a_race"] else f"state {row['state']}"
        print(f"  exit code {row['code']} -> {what}; written by screens "
              f"{row['screens_that_write_it']}")
    for code, door in report["doors_from_the_front_end"].items():
        print(f"  exit code {code}, to state {door['state']}: screens from the main menu "
              f"{door['ways_from_the_main_menu']}")
    told = report["gate_of_state_17"]
    print(f"state {GATED_STATE} waits on the byte at 0x{told['byte']:08X} being one of "
          f"{told['values_that_open_it']}; states whose routines write one: "
          f"{told['states_that_write_an_opening_value']}; such writers no state reaches: "
          f"{[hex(site) for site in told['opening_writers_no_state_reaches']]}")
    print(f"logos (picture, bank): {report['logos']}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8",
                               newline="\n")
        print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
