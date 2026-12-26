r"""Stage 2 of the matching decompilation: which bytes are code, data or unknown.

Stage 1 (``rebuild_rom.py``) proved that Luvdis's disassembly rebuilds the
cartridge. Unseeded, Luvdis recognised few functions and wrote the rest as
bytes. This stage feeds it every function start the research has found,
checks that the rebuild is still identical, and classifies every byte of
the image. (Decompilation log, stage 2.)

Where function starts come from, each counted apart as the workflow asks:

``call target``
    the target of a Thumb ``bl`` that opens with ``push {.., lr}``;
``pointer``
    a word of the image that points, with the Thumb bit, at code that opens
    with ``push {.., lr}`` (``read_picture_sites.pointed_starts``);
``handler table``
    the 42 screen handlers, the 26 states' opening and running routines and
    the 21 sub-screen handlers of states 16 and 17 (model spec §8dw, §8ej);
``symbol``
    every Thumb function named in ``ghidra/symbols.csv`` (``symbols.py``);
``prologue island``
    in a run Luvdis left unknown, a ``push {.., lr}`` at its start or at
    most ``LITERAL_POOL_MOST`` bytes after a return;
``switch case``
    the targets of a ``switch`` jump table, bounded by its ``cmp`` guard;
``leaf call target``
    the target of a decoded ``bl`` that opens without a push and lies in
    another function than its sites (``pushless_call_targets``, which
    also names the long branches and the ARM veneers it must not seed);
``c source``
    a function of a C file under ``src/`` that compiles to its whole range
    of the image (``match_functions.source_ranges``). A leaf function that
    nothing calls directly has no other way in: no call, no pointer, no
    prologue. Its bytes are code because the compiler produced them.

The three before the last run in rounds until a round finds nothing new. Luvdis then
follows the calls of every function it is given, so leaf routines reached
by a call are added by it.

Names: a function named in ``symbols.csv`` is written with its name; a
switch case, given to Luvdis as a function only so that it is
disassembled, is written ``case_08XXXXXX``; the rest keep Luvdis's
``sub_08XXXXXX``.

How a byte is classified, first rule that applies:

1. **Thumb code**: Luvdis marked it as an instruction;
2. **literal or table words**: Luvdis marked it as a word inside code;
3. **ARM code**: inside a declared ARM range — the start-up stub and the
   renderer's block (``map_cartridge.store_code``); declared, not traced;
4. **data**: inside an extent of one of the cartridge map's data stores,
   its named tables included (``map_cartridge.named_tables``);
5. **padding**: a run of one repeated byte the map counts as padding, or
   an alignment halfword: two bytes at an address 2 mod 4, ``0x0000`` or
   the ``nop`` ``0x46C0``, right after Thumb code and right before a byte
   already classified (a literal pool or a function aligned to a word,
   as agbcc's ``.align 2, 0`` and the assembler's code alignment put
   them; ``ALIGNMENT_HALFWORDS``); or one to three zero bytes between two
   data extents, ending at a word address (the zeros that fill a string
   out to the word the next one starts at);
6. **unknown**: anything else, reported apart inside and outside the
   declared Thumb ranges.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/map_code.py --rom $gbaRom --output output/code_map.json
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
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import map_cartridge as cartridge  # noqa: E402
import read_picture_sites as sites  # noqa: E402
import match_functions as match  # noqa: E402
import rebuild_rom as rebuild  # noqa: E402
import symbols as names_file  # noqa: E402

ROM_SHA256 = rebuild.ROM_SHA256
ROM_BASE = rebuild.ROM_BASE
STATE_TABLE_ENTRIES = 26
SUB_SCREEN_TABLE = 0x78C0D8            # states 16 and 17's handlers (§8ej)
SUB_SCREEN_ENTRIES = 21
PUSH_LR = 0xB500                       # push {.., lr}, top byte


# --- The declared ranges -------------------------------------------------------

def carve(spans: list[tuple[int, int]], lo: int, hi: int) -> list[tuple[int, int]]:
    """The spans with ``lo..hi`` taken out of them."""
    out = []
    for a, b in spans:
        if hi <= a or b <= lo:
            out.append((a, b))
            continue
        if a < lo:
            out.append((a, lo))
        if hi < b:
            out.append((hi, b))
    return out


def code_ranges(rom: bytes, thumb_names: dict[int, str] | None = None,
                declared=()) -> dict[str, list[tuple[int, int]]]:
    """The cartridge map's code extents, split into Thumb, ARM and declared data.

    ``declared`` are the rows of ``ghidra/ranges.csv``: ARM routines and data
    that lie inside the map's Thumb extents. Each is taken out of the Thumb
    ranges, so that no Thumb function is looked for there.

    The map's ARM extent is the block the game copies to IWRAM, 0x5000
    bytes; the copy runs past the ARM code into libgcc's ``_call_via_rN``
    thunks, which are Thumb. So a declared ARM range ends at the first
    named Thumb function inside it, and the rest is Thumb.
    """
    thumb, arm = [], []
    for extent in cartridge.store_code(rom):
        lo, hi = extent["start"], extent["end"]
        # "Thumb code …", "Thumb helpers …" are Thumb; the stub and the renderer are ARM
        if extent["what"].startswith("Thumb"):
            thumb.append((lo, hi))
            continue
        cut = min((at for at in (thumb_names or {}) if lo < at < hi), default=hi)
        arm.append((lo, cut))
        if cut < hi:
            thumb.append((cut, hi))
    data = []
    for row in declared:
        lo, hi = row.start - ROM_BASE, row.end - ROM_BASE
        thumb = carve(thumb, lo, hi)
        (arm if row.kind == "arm" else data).append((lo, hi))
    return {"thumb": sorted(thumb), "arm": sorted(arm), "data": data}


def inside(ranges: list[tuple[int, int]], at: int) -> bool:
    return any(lo <= at < hi for lo, hi in ranges)


# --- Function starts -----------------------------------------------------------

def opens_with_push_lr(rom: bytes, at: int) -> bool:
    return sites.half(rom, at) & 0xFF00 == PUSH_LR


def call_targets(rom: bytes, thumb: list[tuple[int, int]]) -> set[int]:
    """Targets of a ``bl`` in Thumb code that save their return address."""
    out = set()
    for lo, hi in thumb:
        for at in range(lo, hi, 2):
            target = sites.bl_target(rom, at)
            if target is not None and inside(thumb, target) and opens_with_push_lr(rom, target):
                out.add(target)
    return out


def pointed_targets(rom: bytes, thumb: list[tuple[int, int]]) -> set[int]:
    """Words of the image pointing, Thumb bit set, at code that saves its return."""
    out = set()
    for lo, hi in thumb:
        out |= sites.pointed_starts(rom, (lo, hi))
    return out


def table_entries(rom: bytes, table: int, count: int) -> list[int]:
    """The Thumb targets of a table of ``count`` words; refused when one is not Thumb."""
    out = []
    for k in range(count):
        word = struct.unpack_from("<I", rom, table + 4 * k)[0]
        if word == 0:
            continue                    # a state with no routine
        if not word & 1:
            raise ValueError(f"entry {k} of rom:0x{table:X} is not a Thumb address")
        out.append((word & ~1) - ROM_BASE)
    return out


def handler_entries(rom: bytes) -> set[int]:
    """Screen handlers, the states' two routine tables, the sub-screen handlers."""
    out = set(sites.screen_handlers(rom))
    out |= set(table_entries(rom, sites.STATE_OPENERS, STATE_TABLE_ENTRIES))
    out |= set(table_entries(rom, sites.STATE_RUNNERS, STATE_TABLE_ENTRIES))
    out |= set(table_entries(rom, SUB_SCREEN_TABLE, SUB_SCREEN_ENTRIES))
    return out


def function_seeds(rom: bytes, thumb: list[tuple[int, int]]) -> dict[str, set[int]]:
    """Every known start, by the method that found it."""
    return {"call target": call_targets(rom, thumb),
            "pointer": pointed_targets(rom, thumb),
            "handler table": handler_entries(rom)}


RETURNS = ((0xFF87, 0x4700), (0xFF00, 0xBD00), (0xFF87, 0x4687), (0xF800, 0xE000))


def is_return(word: int) -> bool:
    """``bx rN``, ``pop {.., pc}``, ``mov pc, rN`` or an unconditional ``b``."""
    return any(word & mask == value for mask, value in RETURNS)


def unknown_runs(flags: bytes, thumb: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Runs of bytes inside the Thumb ranges that Luvdis marked neither code nor word."""
    out = []
    for lo, hi in thumb:
        at = lo
        while at < hi:
            if flags[at] & 3:
                at += 1
                continue
            end = at
            while end < hi and not flags[end] & 3:
                end += 1
            out.append((at, end))
            at = end
    return out


LITERAL_POOL_MOST = 24                 # bytes of literals allowed between a return and a prologue


def prologue_islands(rom: bytes, flags: bytes, thumb: list[tuple[int, int]]) -> set[int]:
    """A ``push {.., lr}`` that opens an unknown run, or follows a return inside one.

    The prologue-island method of the kit's knowledge card: a run of code
    nothing calls by ``bl`` still opens with the routine's prologue. Between
    the return and the prologue the compiler may put the previous function's
    literal pool and an alignment halfword: up to ``LITERAL_POOL_MOST`` bytes.
    """
    out = set()
    for lo, hi in unknown_runs(flags, thumb):
        at = lo + (lo & 1)
        since_return = 0               # the run's start counts as after a boundary
        while at + 2 <= hi:
            word = sites.half(rom, at)
            if word & 0xFF00 == PUSH_LR and since_return <= LITERAL_POOL_MOST:
                out.add(prologue_start(rom, at, lo))
            since_return = 0 if is_return(word) else since_return + 2
            at += 2
    return out


SUB_SP = (0xFF80, 0xB080)              # sub sp, #n


def prologue_start(rom: bytes, push: int, floor: int) -> int:
    """Where the prologue that holds this ``push {.., lr}`` begins.

    A function whose arguments spill onto the stack opens with
    ``sub sp, #n`` *before* the push (0x0814F64C does); the function starts
    there, not at the push.
    """
    before = push - 2
    if before >= floor and sites.half(rom, before) & SUB_SP[0] == SUB_SP[1]:
        return before
    return push


# --- Calls to code that does not open with a push -------------------------------

BX_PC = 0x4778                         # bx pc: a Thumb veneer into the ARM code after it


def owner_of(starts: list[int], at: int) -> int | None:
    """The function start at or before an address (``starts`` sorted)."""
    k = bisect.bisect_right(starts, at) - 1
    return starts[k] if k >= 0 else None


def pushless_call_targets(rom: bytes, flags: bytes, starts: list[int],
                          thumb: list[tuple[int, int]]) -> dict[str, dict[int, list[int]]]:
    """Decoded ``bl`` whose target is not a function start, sorted by what the target is.

    The other seed methods ask for a ``push {.., lr}`` at a call's target,
    so these are left over. Target -> sites, under three headings:

    ``long branch``
        the target lies in the same function as every site: agbcc writes a
        jump of more than about 2 KB inside a function as a ``bl``. Not a
        function start, and never to be seeded as one (it would cut the
        function in two and nothing could match it);
    ``arm veneer``
        the target is ``bx pc``: two Thumb halfwords that enter the ARM
        routine after them. A function, but one Luvdis cannot read;
    ``leaf``
        anything else: a real function that saves nothing, such as a
        ``switch`` that returns from every case, or a libgcc routine.
    """
    known = set(starts)
    found = {"long branch": {}, "arm veneer": {}, "leaf": {}}
    calls: dict[int, list[int]] = {}
    for lo, hi in thumb:
        for at in range(lo, hi - 2, 2):
            if not flags[at] & 1:
                continue
            target = sites.bl_target(rom, at)
            if target is not None and inside(thumb, target) and target not in known:
                calls.setdefault(target, []).append(at)
    for target, callers in sorted(calls.items()):
        if sites.half(rom, target) == BX_PC:
            kind = "arm veneer"
        elif all(owner_of(starts, at) == owner_of(starts, target) for at in callers):
            kind = "long branch"
        else:
            kind = "leaf"
        found[kind][target] = callers
    return found


def switch_cases(rom: bytes, tables: list[tuple[int, int]]) -> set[int]:
    """The code addresses a switch's jump table sends to."""
    return {struct.unpack_from("<I", rom, at)[0] - ROM_BASE
            for lo, hi in tables for at in range(lo, hi, 4)}


def switch_tables(rom: bytes, flags: bytes, thumb: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Jump tables of ``switch`` statements: (start, end) of each.

    The compiled form loads the table's address from a literal, adds the
    case times four, loads a word and jumps with ``mov pc, rN``. The table's
    words are code addresses without the Thumb bit; it ends at the first
    word that is not one.
    """
    out = []
    for lo, hi in thumb:
        for at in range(lo, hi, 2):
            if not flags[at] & 1 or sites.half(rom, at) & 0xFF87 != 0x4687:
                continue
            for back in range(2, 14, 2):
                table = sites.literal(rom, at - back)
                if table is None:
                    continue
                start = table - ROM_BASE
                if start % 4 == 0 and inside(thumb, start):
                    end = table_end(rom, thumb, start, case_count(rom, at))
                    if end > start:
                        out.append((start, end))
                break
    return sorted(set(out))


def case_count(rom: bytes, jump: int) -> int | None:
    """The ``cmp rN, #n`` guarding a switch, a little before its jump: n + 1 cases."""
    for back in range(4, 24, 2):
        word = sites.half(rom, jump - back)
        if word & 0xF800 == 0x2800:
            return (word & 0xFF) + 1
    return None


def table_end(rom: bytes, thumb: list[tuple[int, int]], start: int, count: int | None) -> int:
    """Where a jump table ends: after ``count`` entries, never past its first non-address."""
    end = start
    while end + 4 <= len(rom) and (count is None or end < start + 4 * count):
        word = struct.unpack_from("<I", rom, end)[0]
        if word & 1 or not inside(thumb, word - ROM_BASE):
            break
        end += 4
    return end


def labels_for(seeds: dict[str, set[int]], names: dict[int, str]) -> dict[int, str]:
    """The name each start is written with: its symbol, or ``case_`` for a switch case.

    Starts with neither keep Luvdis's own ``sub_08XXXXXX``. A switch case is
    given to Luvdis as a function only so that it is disassembled; its
    generated name says it is a label inside the function owning the table.
    """
    labels = {at: f"case_{ROM_BASE + at:08X}" for at in seeds.get("switch case", ())}
    labels.update(names)
    return labels


def write_luvdis_config(seeds: dict[str, set[int]], path: Path,
                        labels: dict[int, str] | None = None) -> int:
    """A Luvdis function list: one ``thumb_func`` line a start, with its name if it has one."""
    labels = labels or {}
    starts = sorted(set().union(*seeds.values()))
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Function starts from the NFSU2 research (map_code.py); Thumb only"]
    for at in starts:
        name = labels.get(at)
        lines.append(f"thumb_func 0x{ROM_BASE + at:08X}" + (f" {name}" if name else ""))
    path.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    return len(starts)


# --- Classification ------------------------------------------------------------

CLASSES = ("thumb code", "literal or table words", "arm code", "data", "padding",
           "unknown in thumb ranges", "unknown elsewhere")


def data_extents(rom: bytes) -> list[tuple[int, int, str]]:
    """Every extent of the cartridge map's stores but the code, and its named tables."""
    every = [e for store in cartridge.STORES for e in store(rom)]
    every += cartridge.named_tables(rom, every, cartridge.rom_data_names())
    return [(e["start"], e["end"], e["store"]) for e in every if e["store"] != "code"]


ALIGNMENT_HALFWORDS = (b"\x00\x00", b"\xc0\x46")   # .align 2, 0 in C; the nop mov r8, r8 in assembly


def _label_alignment(rom: bytes, label: bytearray) -> None:
    """The halfwords that only align what follows them to a word: padding."""
    thumb, padding = CLASSES.index("thumb code"), CLASSES.index("padding")
    for at in range(2, len(rom) - 2, 4):
        if (label[at] == 255 and label[at + 1] == 255 and label[at - 1] == thumb
                and label[at + 2] != 255 and rom[at:at + 2] in ALIGNMENT_HALFWORDS):
            label[at:at + 2] = bytes([padding, padding])


def _label_word_alignment(rom: bytes, label: bytearray) -> None:
    """One to three zeros after a data extent, ending at a word where data or
    ARM code starts: padding. ARM code must start on a word, as the veneer
    after the title film does (model spec section 8ey)."""
    data, padding = CLASSES.index("data"), CLASSES.index("padding")
    word_aligned = (data, CLASSES.index("arm code"))
    for end in range(4, len(rom), 4):
        if label[end] not in word_aligned or label[end - 1] != 255:
            continue
        start = end - 1
        while start > end - 3 and label[start - 1] == 255:
            start -= 1
        if label[start - 1] == data and not any(rom[start:end]):
            label[start:end] = bytes([padding]) * (end - start)


def classify(rom: bytes, exec_flags: bytes, word_flags: bytes,
             ranges: dict[str, list[tuple[int, int]]],
             data: list[tuple[int, int, str]]) -> bytearray:
    """One class index a byte, by the rules of this module's docstring."""
    size = len(rom)
    label = bytearray([255]) * size
    for lo, hi, _store in data:
        label[lo:hi] = bytes([CLASSES.index("data")]) * (hi - lo)
    for lo, hi in ranges["arm"]:
        label[lo:hi] = bytes([CLASSES.index("arm code")]) * (hi - lo)
    for at in range(size):
        if exec_flags[at]:
            label[at] = CLASSES.index("thumb code")
        elif word_flags[at]:
            label[at] = CLASSES.index("literal or table words")
    _label_alignment(rom, label)
    _label_word_alignment(rom, label)
    _label_the_rest(rom, label, ranges["thumb"])
    return label


def _label_the_rest(rom: bytes, label: bytearray, thumb: list[tuple[int, int]]) -> None:
    """Unlabelled runs: padding by the map's rule, unknown otherwise."""
    at, size = 0, len(rom)
    while at < size:
        if label[at] != 255:
            at += 1
            continue
        end = at
        while end < size and label[end] == 255:
            end += 1
        for lo, hi, padding in cartridge.split_at_padding(rom[at:end]):
            if padding:
                name = "padding"
            elif inside(thumb, at + lo):
                name = "unknown in thumb ranges"
            else:
                name = "unknown elsewhere"
            label[at + lo:at + hi] = bytes([CLASSES.index(name)]) * (hi - lo)
        at = end


def totals(label: bytearray) -> dict[str, int]:
    return {name: label.count(bytes([k])) for k, name in enumerate(CLASSES)}


# --- Function boundaries -------------------------------------------------------

def ends_cleanly(rom: bytes, end: int) -> bool:
    """Whether the instruction before ``end`` returns or branches away for good.

    A return is ``bx rN``, ``pop {.., pc}`` or ``mov pc, rN``; an
    unconditional ``b`` leaves too. Anything else falls through.
    """
    if end < 2:
        return False
    last = sites.half(rom, end - 2)
    return (last & 0xFF87 == 0x4700            # bx rN
            or last & 0xFF00 == 0xBD00         # pop {.., pc}
            or last & 0xFF87 == 0x4687         # mov pc, rN
            or last & 0xF800 == 0xE000         # b
            or sites.bl_target(rom, end - 4) is not None)   # a call that never returns


def suspect_boundaries(rom: bytes, functions: dict[int, tuple]) -> list[int]:
    """Functions whose last instruction is neither a return nor a branch away."""
    out = []
    for addr, (_name, end) in sorted(functions.items()):
        if end is not None and not ends_cleanly(rom, end - ROM_BASE):
            out.append(addr - ROM_BASE)
    return out


# --- The run -------------------------------------------------------------------

MOST_ROUNDS = 12


def seed_until_stable(rom_path: Path, rom: bytes, thumb: list[tuple[int, int]],
                      seeds: dict[str, set[int]], names: dict[int, str] | None = None,
                      modules: dict[int, str] | None = None):
    """Run Luvdis, add the prologue islands it left, and again until none is new.

    Returns Luvdis's last state, one record a round, and whether the last
    round found nothing new (False when ``MOST_ROUNDS`` stopped it).
    """
    config = rebuild.ASM_DIR / "functions.cfg"
    seeds["prologue island"], seeds["switch case"] = set(), set()
    seeds["leaf call target"] = set()
    rounds = []
    for _round in range(MOST_ROUNDS):
        write_luvdis_config(seeds, config, labels_for(seeds, names or {}))
        state, seconds = rebuild.disassemble_state(rom_path, rebuild.ASM_DIR / "rom.s", config,
                                                   modules)
        flags = bytearray(state.flags.flags)
        tables = switch_tables(rom, flags, thumb)
        for lo, hi in tables:          # a jump table is words, never an island
            flags[lo:hi] = b"\x02" * (hi - lo)
        known = set().union(*seeds.values()) | {a - ROM_BASE for a in state.functions}
        islands = prologue_islands(rom, flags, thumb) - known
        cases = switch_cases(rom, tables) - known - islands
        starts = sorted(a - ROM_BASE for a in state.functions)
        leaves = set(pushless_call_targets(rom, flags, starts, thumb)["leaf"]) - known
        rounds.append({"functions": len(state.functions), "new_islands": len(islands),
                       "new_cases": len(cases), "new_leaves": len(leaves), "seconds": seconds})
        if not islands and not cases and not leaves:
            return state, rounds, True
        seeds["prologue island"] |= islands - leaves
        seeds["switch case"] |= cases - leaves
        seeds["leaf call target"] |= leaves
    return state, rounds, False


def label_state(rom: bytes, flags: bytes, ranges: dict[str, list[tuple[int, int]]]):
    """Classify every byte from Luvdis's flags, the switch tables counting as words."""
    tables = switch_tables(rom, flags, ranges["thumb"])
    exec_flags = bytes(1 if f & 1 else 0 for f in flags)
    word_flags = bytearray(1 if f & 2 else 0 for f in flags)
    for lo, hi in tables:
        word_flags[lo:hi] = b"\x01" * (hi - lo)
    data = data_extents(rom) + [(lo, hi, "declared") for lo, hi in ranges.get("data", [])]
    return classify(rom, exec_flags, bytes(word_flags), ranges, data), tables


def label_source_code(rom: bytes, label: bytearray,
                      sources: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Untraced Thumb bytes that a linked source emits: code, not unknown.

    Call it only when the rebuild is identical. Then every byte inside a
    source's range is that source's output. A run the tracer never
    reached there is code no path takes: a dead branch after a literal
    pool, an assembly routine's Thumb entry (docs/NFSU2_DECOMPILATION.md,
    batches 535 and 551). An alignment halfword that ends such a run
    before other code or data is padding, by ``_label_alignment``'s rule.
    Returns the runs relabelled."""
    thumb, padding = CLASSES.index("thumb code"), CLASSES.index("padding")
    runs = []
    for lo, hi in sorted(class_runs(label, "unknown in thumb ranges")):
        if not any(start <= lo and hi <= end for start, end in sources):
            continue
        if (hi - lo >= 4 and hi % 4 == 0 and rom[hi - 2:hi] in ALIGNMENT_HALFWORDS
                and hi < len(label) and label[hi] != thumb):
            label[hi - 2:hi] = bytes([padding, padding])
            hi -= 2
        label[lo:hi] = bytes([thumb]) * (hi - lo)
        runs.append((lo, hi))
    return runs


def class_runs(label: bytearray, name: str) -> list[tuple[int, int]]:
    """The runs of one class, longest first."""
    k = CLASSES.index(name)
    out, at = [], 0
    while (at := label.find(bytes([k]), at)) != -1:
        end = at
        while end < len(label) and label[end] == k:
            end += 1
        out.append((at, end))
        at = end
    return sorted(out, key=lambda run: (run[0] - run[1], run[0]))


def rebuild_and_compare(rom: bytes, units: list[tuple], data_symbols: dict[str, int],
                        placed: list[tuple[str, str, int]] = (),
                        arm_functions: dict[str, int] | None = None) -> dict:
    """Assemble and link the units of the last round and compare with the cartridge.

    ``arm_functions``, the named ARM routines, give their addresses to the
    ones an object calls and nothing links in (rebuild_rom.arm_targets)."""
    image = rebuild.BUILD / "nfsu2.gba"
    outside = rebuild.assemble_units(rebuild.ASM_DIR, units, image, data_symbols, placed, arm_functions)
    check = rebuild.compare(rom, image.read_bytes())
    check["calls_outside_the_cartridge"] = [f"0x{a:08X}" for a in outside]
    check["units"] = [what if kind == "asm" else Path(what).name for kind, what in units]
    return check


def matched_sources(rom: bytes, symbols) -> tuple[list[dict], list[dict]]:
    """The C files that compile to their range of the image, and those that do not.

    Only a file identical over its whole range replaces the listing; the
    others are reported and the listing keeps their bytes.
    """
    known = {s.name: s for s in symbols}
    files = match.source_ranges(rom, known) if match.SOURCES.exists() else []
    good = [{"start": int(f["address"], 16), "end": int(f["end"], 16),
             "stem": Path(f["source"]).stem, "object": f["object"], "source": f["source"],
             "functions": [int(at, 16) for at in f.get("starts", [])],
             "arm": f.get("arm", False), "kept": f.get("kept", False),
             "packed": f.get("packed", False), "data": f.get("data", False),
             "sections": {name: int(at, 16) for name, at in f.get("sections", {}).items()}}
            for f in files if f["identical"]]
    good += [{"start": int(f["strings"]["address"], 16), "end": int(f["strings"]["end"], 16),
              "stem": f["strings"]["function"], "object": f["strings"]["object"], "source": f["source"],
              "functions": [], "data": True, "sections": {}}
             for f in files if f["identical"] and "strings" in f]
    good.sort(key=lambda source: source["start"])
    return good, [f for f in files if not f["identical"]]


def left_to_listings(rom: bytes, sources: list[dict]) -> list[list[int]]:
    """The ranges that no source gives and that are not zeros: offsets in the cartridge."""
    left, at = [], 0
    for lo, hi in [*sorted((s["start"] - ROM_BASE, s["end"] - ROM_BASE) for s in sources), (len(rom), len(rom))]:
        if lo > at and any(rom[at:lo]):
            left.append([at, lo])
        at = max(at, hi)
    return left


def counts_as_written(source: dict) -> bool:
    """Whether a source counts in the C's figures: neither kept in assembly, nor packed, nor a table."""
    return not (source.get("kept") or source.get("packed") or source.get("data"))


def c_function_seeds(sources: list[dict]) -> set[int]:
    """The starts of the functions written in C, as offsets into the image.

    A start outside its own file's range is refused: the file would not be
    the piece of the image it says it is. An ARM file's functions are not
    Thumb seeds: their bytes are declared ARM in ``ghidra/ranges.csv``. Nor
    is a packed stream or a table, which are data to the cartridge.
    """
    seeds = set()
    for source in sources:
        if source.get("arm") or source.get("packed") or source.get("data"):
            continue
        for at in source.get("functions", []):
            if not source["start"] <= at < source["end"]:
                raise ValueError(f"{source['source']}: function at 0x{at:08X} is outside "
                                 f"0x{source['start']:08X}..0x{source['end']:08X}")
            seeds.add(at - ROM_BASE)
    return seeds


def naming_report(symbols, names: dict[int, str], seeds: dict[str, set[int]],
                  functions: dict[int, tuple]) -> dict:
    """How the names of ``symbols.csv`` landed in the listing."""
    starts = {a - ROM_BASE for a in functions}
    cases = seeds.get("switch case", set())
    return {
        "named_functions": len(names),
        "modules": names_file.modules(symbols),
        "names_not_at_a_start": [f"0x{ROM_BASE + a:08X}" for a in sorted(set(names) - starts)],
        "names_on_switch_cases": [f"0x{ROM_BASE + a:08X}" for a in sorted(set(names) & cases)],
    }


def module_report(found_modules, label: bytearray, functions: dict[int, tuple],
                  names: dict[int, str]) -> list[dict]:
    """Each module's range, its functions, its named functions and its bytes by class."""
    starts = sorted(a - ROM_BASE for a in functions)
    out = []
    for name, lo, hi in names_file.module_ranges(found_modules, ROM_BASE + len(label)):
        lo, hi = lo - ROM_BASE, hi - ROM_BASE
        inside_starts = [a for a in starts if lo <= a < hi]
        out.append({"module": name, "start": f"0x{ROM_BASE + lo:08X}",
                    "end": f"0x{ROM_BASE + hi:08X}", "functions": len(inside_starts),
                    "named": sum(1 for a in inside_starts if a in names),
                    "bytes": totals(label[lo:hi])})
    return out


def run(rom_path: Path, symbols_path: Path = names_file.SYMBOLS,
        modules_path: Path = names_file.MODULES) -> dict:
    """Seed Luvdis until stable, rebuild from the module files, compare, classify."""
    rom = rom_path.read_bytes()
    symbols = names_file.read_symbols(symbols_path)
    names = names_file.function_names(symbols)
    ranges = code_ranges(rom, names, names_file.read_ranges())
    found_modules = names_file.read_modules(modules_path)
    sources, left_out = matched_sources(rom, symbols)
    modules, units = rebuild.plan_units(
        names_file.module_ranges(found_modules, ROM_BASE + len(rom)), sources)
    seeds = function_seeds(rom, ranges["thumb"])
    seeds["symbol"] = set(names)
    seeds["c source"] = c_function_seeds(sources)
    state, rounds, stable = seed_until_stable(rom_path, rom, ranges["thumb"], seeds, names,
                                              modules)
    check = rebuild_and_compare(rom, units,
                                {s.name: s.address for s in symbols if s.type == "data"},
                                [(s["object"], name, at) for s in sources
                                 for name, at in s.get("sections", {}).items()],
                                {s.name: s.address for s in symbols if s.type == "arm_func"})
    label, tables = label_state(rom, state.flags.flags, ranges)
    untraced = (label_source_code(rom, label, [(s["start"] - ROM_BASE, s["end"] - ROM_BASE)
                                               for s in sources])
                if check.get("identical") else [])
    found = sorted(a - ROM_BASE for a in state.functions)
    seeded_set = set().union(*seeds.values())
    suspects = suspect_boundaries(rom, state.functions)
    unknown = class_runs(label, "unknown in thumb ranges")
    pushless = pushless_call_targets(rom, state.flags.flags, found, ranges["thumb"])
    return {
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "rebuild": check,
        "rounds": rounds,
        "stable": stable,
        "largest_unknown_thumb_runs": [[lo, hi - lo] for lo, hi in unknown[:20]],
        "unknown_thumb_runs": len(unknown),
        "untraced_source_code": [[f"0x{ROM_BASE + lo:08X}", hi - lo] for lo, hi in untraced],
        "declared_ranges": {k: [[lo, hi] for lo, hi in v] for k, v in ranges.items()},
        "seeds": {method: len(found_by) for method, found_by in seeds.items()},
        "seeded": len(seeded_set),
        "functions": len(found),
        "functions_added_by_luvdis": len(set(found) - seeded_set),
        "switch_tables": len(tables),
        "switch_table_bytes": sum(hi - lo for lo, hi in tables),
        "long_branches": [{"target": f"0x{ROM_BASE + target:08X}",
                           "function": f"0x{ROM_BASE + owner_of(found, target):08X}",
                           "sites": [f"0x{ROM_BASE + at:08X}" for at in callers]}
                          for target, callers in pushless["long branch"].items()],
        "arm_veneers": [f"0x{ROM_BASE + target:08X}" for target in pushless["arm veneer"]],
        "pushless_targets_left": [f"0x{ROM_BASE + target:08X}" for target in pushless["leaf"]],
        "suspect_boundaries": len(suspects),
        "suspects": suspects[:200],
        "bytes": totals(label),
        "naming": naming_report(symbols, names, seeds, state.functions),
        "modules": module_report(found_modules, label, state.functions, names),
        "c_sources": [{"source": s["source"], "start": f"0x{s['start']:08X}",
                       "end": f"0x{s['end']:08X}", "bytes": s["end"] - s["start"],
                       "arm": s.get("arm", False), "kept": s.get("kept", False),
                       "packed": s.get("packed", False), "data": s.get("data", False)}
                      for s in sources],
        "c_bytes": sum(s["end"] - s["start"] for s in sources if counts_as_written(s)),
        "c_functions": sum(len(s["functions"]) for s in sources if counts_as_written(s)),
        "c_arm_functions": sum(len(s["functions"]) for s in sources
                               if s.get("arm") and counts_as_written(s)),
        # the game's functions kept in assembly (src/game/asm/), counted apart from the C
        "kept_bytes": sum(s["end"] - s["start"] for s in sources if s.get("kept")),
        "kept_functions": sum(len(s["functions"]) for s in sources if s.get("kept")),
        # the streams packed from a source (src/packed.csv)
        "packed_bytes": sum(s["end"] - s["start"] for s in sources if s.get("packed")),
        # the tables written in C (src/data/)
        "data_bytes": sum(s["end"] - s["start"] for s in sources if s.get("data")),
        "data_tables": sum(len(s["functions"]) for s in sources if s.get("data")),
        "kept_arm_functions": sum(len(s["functions"]) for s in sources
                                  if s.get("arm") and s.get("kept")),
        # what only the listings give: nothing since batch 606, but for zeros
        "left_to_listings": left_to_listings(rom, sources),
        "c_sources_left_out": [f["source"] for f in left_out],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    digest = hashlib.sha256(args.rom.read_bytes()).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    report = run(args.rom)
    print(json.dumps({k: v for k, v in report.items() if k != "suspects"}, indent=1))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8",
                               newline="\n")
    return 0 if report["rebuild"]["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
