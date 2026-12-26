r"""The project's names: read and check ``ghidra/symbols.csv``.

The project contract (section 5) makes ``ghidra/symbols.csv`` the one source
of names: the generated assembly takes its labels from it, never the other
way round. This module reads the file and refuses it when a row breaks the
contract's rules, so a typing mistake stops the build instead of reaching
the listing:

- the header is ``address,name,type,confidence,evidence``;
- an address is ``0x`` and eight upper-case hex digits; a function's has
  no Thumb bit and lies in the cartridge;
- a function is ``Module_VerbNoun``, or a library routine under its
  community name (``CpuSet``, ``__divsi3``, ``memset``); a global is
  ``gCamelCase`` and a constant table ``sCamelCase``;
- generated names (``sub_``, ``gUnknown_``, ``case_``) are never typed;
- ``confidence`` is a word of the evidence contract, and a
  ``confirmed-within-scope`` row says what confirmed it;
- no address and no name appears twice.

A function's **module** is the part of its name before the underscore;
library routines form the module ``Library``.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SYMBOLS = PROJECT_ROOT / "ghidra" / "symbols.csv"
HEADER = ["address", "name", "type", "confidence", "evidence"]
TYPES = ("thumb_func", "arm_func", "data")
CONFIDENCE = ("unknown", "candidate", "corroborated", "confirmed-within-scope", "refuted")
ROM_START, ROM_END = 0x08000000, 0x0A000000

# Routines that keep the name their library gives them (contract, section 5).
LIBRARY = frozenset({
    "SoftReset", "RegisterRamReset", "CpuSet", "CpuFastSet", "VBlankIntrWait", "IntrWait", "Div", "DivArm", "DivRem", "DivArmRem",
    "Sqrt",
    "LZ77UnCompWram", "LZ77UnCompVram", "RLUnCompWram", "RLUnCompVram",
    "__divsi3", "__modsi3", "__udivsi3", "__umodsi3", "__muldi3", "__divdi3", "__negdi2",
    # libgcc's software floating point (dp-bit and fp-bit) and libgcc2 pieces
    "__pack_d", "__unpack_d", "__adddf3", "__subdf3", "__muldf3", "__divdf3", "__fpcmp_parts_d", "__cmpdf2",
    "__eqdf2", "__nedf2", "__gtdf2", "__gedf2", "__ltdf2", "__ledf2", "__floatsidf", "__fixdfsi", "__negdf2",
    "__make_dp", "__truncdfsf2", "__pack_f", "__unpack_f", "__addsf3", "__subsf3", "__mulsf3", "__divsf3",
    "__fpcmp_parts_f", "__cmpsf2", "__eqsf2", "__nesf2", "__gtsf2", "__gesf2", "__ltsf2", "__lesf2",
    "__floatsisf", "__fixsfsi", "__negsf2", "__make_fp", "__extendsfdf2", "__lshrdi3", "__fixunsdfsi",
    "__div0",
    "memset", "memcpy", "strlen", "strcpy", "strcmp", "strcat", "atoi",
    # libgcc's indirect-call thunks, ``bx rN; nop``, which agbcc calls by name
    *(f"_call_via_{r}" for r in ("r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9",
                                 "sl", "fp", "ip", "sp", "lr")),
})
LIBRARY_MODULE = "Library"

_ADDRESS = re.compile(r"0x[0-9A-F]{8}")
_FUNCTION = re.compile(r"[A-Z][A-Za-z0-9]*_[A-Z][A-Za-z0-9]*")
_GLOBAL = re.compile(r"[gs][A-Z][A-Za-z0-9]*")
_GENERATED = ("sub_", "gUnknown_", "case_")


@dataclass(frozen=True)
class Symbol:
    address: int
    name: str
    type: str
    confidence: str
    evidence: str

    @property
    def module(self) -> str:
        return module_of(self.name)


def module_of(name: str) -> str:
    """The module a name belongs to: its prefix, or ``Library``."""
    return LIBRARY_MODULE if name in LIBRARY else name.split("_", 1)[0]


def _check_address(text: str, kind: str) -> int:
    if not _ADDRESS.fullmatch(text):
        raise ValueError(f"address {text!r} is not 0x and eight upper-case hex digits")
    address = int(text, 16)
    if kind != "data":
        if address & 1:
            raise ValueError(f"function {text} is written with its Thumb bit")
        if not ROM_START <= address < ROM_END:
            raise ValueError(f"function {text} is outside the cartridge")
    return address


def _check_name(name: str, kind: str) -> None:
    if name.startswith(_GENERATED):
        raise ValueError(f"{name!r} is a generated name; it is never typed in the file")
    if kind == "data":
        if not _GLOBAL.fullmatch(name):
            raise ValueError(f"global {name!r} is neither gCamelCase nor sCamelCase")
    elif name not in LIBRARY and not _FUNCTION.fullmatch(name):
        raise ValueError(f"function {name!r} is not Module_VerbNoun nor a library name")


def check_row(row: dict) -> Symbol:
    """One row as a symbol, or ValueError naming the rule it breaks."""
    kind = row["type"]
    if kind not in TYPES:
        raise ValueError(f"type {kind!r} is not one of {TYPES}")
    if row["confidence"] not in CONFIDENCE:
        raise ValueError(f"confidence {row['confidence']!r} is not a contract word")
    if row["confidence"] == "confirmed-within-scope" and not row["evidence"].strip():
        raise ValueError(f"{row['name']} is confirmed without evidence")
    address = _check_address(row["address"], kind)
    _check_name(row["name"], kind)
    return Symbol(address, row["name"], kind, row["confidence"], row["evidence"])


def parse_symbols(text: str) -> list[Symbol]:
    """Every row of a symbols file, checked; refused whole on the first fault."""
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames != HEADER:
        raise ValueError(f"header {reader.fieldnames} is not {HEADER}")
    symbols, addresses, names = [], set(), set()
    for line, row in enumerate(reader, start=2):
        try:
            symbol = check_row(row)
        except ValueError as fault:
            raise ValueError(f"line {line}: {fault}") from None
        if symbol.address in addresses:
            raise ValueError(f"line {line}: 0x{symbol.address:08X} is named twice")
        if symbol.name in names:
            raise ValueError(f"line {line}: {symbol.name} names two addresses")
        addresses.add(symbol.address)
        names.add(symbol.name)
        symbols.append(symbol)
    return symbols


def read_symbols(path: Path = SYMBOLS) -> list[Symbol]:
    return parse_symbols(path.read_text(encoding="utf-8"))


def function_names(symbols: list[Symbol]) -> dict[int, str]:
    """ROM offset -> name, for the Thumb functions (what Luvdis's list can carry)."""
    return {s.address - ROM_START: s.name for s in symbols if s.type == "thumb_func"}


# --- The modules: ghidra/modules.csv -----------------------------------------
#
# A module is a source file, and a source file is a compilation unit: a
# contiguous range of the image. ``modules.csv`` gives the address each
# module starts at; it runs to the next module's start, the last to the end
# of the image. ``header`` must start at the cartridge's first byte.

MODULES = PROJECT_ROOT / "ghidra" / "modules.csv"
MODULE_HEADER = ["start", "module", "confidence", "evidence"]
_MODULE_NAME = re.compile(r"[a-z][a-z0-9_]*")
RESERVED_MODULES = ("rom", "macros")         # the top-level file and the macros


@dataclass(frozen=True)
class Module:
    start: int
    name: str
    confidence: str
    evidence: str


def _check_module(row: dict) -> Module:
    if not _ADDRESS.fullmatch(row["start"]):
        raise ValueError(f"start {row['start']!r} is not 0x and eight upper-case hex digits")
    name = row["module"]
    if not _MODULE_NAME.fullmatch(name) or name in RESERVED_MODULES:
        raise ValueError(f"module {name!r} is not a lower-case file name, or is reserved")
    if row["confidence"] not in CONFIDENCE:
        raise ValueError(f"confidence {row['confidence']!r} is not a contract word")
    if not row["evidence"].strip():
        raise ValueError(f"module {name} gives no evidence for its start")
    return Module(int(row["start"], 16), name, row["confidence"], row["evidence"])


def parse_modules(text: str) -> list[Module]:
    """The modules in address order; refused whole on the first fault."""
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames != MODULE_HEADER:
        raise ValueError(f"header {reader.fieldnames} is not {MODULE_HEADER}")
    found: list[Module] = []
    for line, row in enumerate(reader, start=2):
        try:
            module = _check_module(row)
        except ValueError as fault:
            raise ValueError(f"line {line}: {fault}") from None
        if found and module.start <= found[-1].start:
            raise ValueError(f"line {line}: {module.name} does not start after {found[-1].name}")
        if any(m.name == module.name for m in found):
            raise ValueError(f"line {line}: module {module.name} appears twice")
        found.append(module)
    if not found or found[0].start != ROM_START:
        raise ValueError(f"the first module must start at 0x{ROM_START:08X}")
    return found


def read_modules(path: Path = MODULES) -> list[Module]:
    return parse_modules(path.read_text(encoding="utf-8"))


def module_ranges(found: list[Module], end: int) -> list[tuple[str, int, int]]:
    """(name, start, end) of each module, the last one running to ``end``."""
    bounds = [m.start for m in found[1:]] + [end]
    return [(m.name, m.start, stop) for m, stop in zip(found, bounds)]


# --- Declared ranges: ghidra/ranges.csv --------------------------------------
#
# The cartridge map gives the program's code as a few large extents. Inside
# the Thumb ones lie pieces that are not Thumb: ARM routines entered through
# a veneer, and data the code carries with it (a literal, a routine stored
# compressed). ``ranges.csv`` declares each, half-open, so that the code map
# classifies them and does not look for Thumb functions there.

RANGES = PROJECT_ROOT / "ghidra" / "ranges.csv"
RANGE_HEADER = ["start", "end", "kind", "confidence", "evidence"]
RANGE_KINDS = ("arm", "data")


@dataclass(frozen=True)
class DeclaredRange:
    start: int
    end: int
    kind: str
    confidence: str
    evidence: str


def _check_range(row: dict) -> DeclaredRange:
    for key in ("start", "end"):
        if not _ADDRESS.fullmatch(row[key]):
            raise ValueError(f"{key} {row[key]!r} is not 0x and eight upper-case hex digits")
    start, end = int(row["start"], 16), int(row["end"], 16)
    if not ROM_START <= start < end <= ROM_END:
        raise ValueError(f"{row['start']}..{row['end']} is empty or outside the cartridge")
    if row["kind"] not in RANGE_KINDS:
        raise ValueError(f"kind {row['kind']!r} is not one of {RANGE_KINDS}")
    if row["kind"] == "arm" and (start | end) & 3:
        raise ValueError(f"ARM range {row['start']}..{row['end']} is not word-aligned")
    if row["confidence"] not in CONFIDENCE:
        raise ValueError(f"confidence {row['confidence']!r} is not a contract word")
    if not row["evidence"].strip():
        raise ValueError(f"{row['start']}..{row['end']} gives no evidence")
    return DeclaredRange(start, end, row["kind"], row["confidence"], row["evidence"])


def parse_ranges(text: str) -> list[DeclaredRange]:
    """The declared ranges in address order, none overlapping; refused on the first fault."""
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames != RANGE_HEADER:
        raise ValueError(f"header {reader.fieldnames} is not {RANGE_HEADER}")
    found: list[DeclaredRange] = []
    for line, row in enumerate(reader, start=2):
        try:
            declared = _check_range(row)
        except ValueError as fault:
            raise ValueError(f"line {line}: {fault}") from None
        if found and declared.start < found[-1].end:
            raise ValueError(f"line {line}: 0x{declared.start:08X} starts inside the range before")
        found.append(declared)
    return found


def read_ranges(path: Path = RANGES) -> list[DeclaredRange]:
    return parse_ranges(path.read_text(encoding="utf-8")) if path.exists() else []


def modules(symbols: list[Symbol]) -> dict[str, int]:
    """How many functions each module names."""
    counts: dict[str, int] = {}
    for s in symbols:
        if s.type != "data":
            counts[s.module] = counts.get(s.module, 0) + 1
    return dict(sorted(counts.items()))
