r"""Stage 4 of the matching decompilation: does the C compile to the cartridge's bytes?

Every C file under ``src/`` is compiled the way the game was, by this
project's finding (``docs/NFSU2_DECOMPILATION.md``, stage 4):

    arm-none-eabi-cpp -nostdinc -Iinclude          (devkitARM, preprocessing only)
    agbcc -O2 -mthumb-interwork -fhex-asm -fprologue-bugfix
    arm-none-eabi-as -mcpu=arm7tdmi -mthumb-interwork

A file may need options of its own: ``src/cflags.csv`` lists them, one
row a file (``source,flags,evidence``), and they are added after the
common ones. Only ``-f`` options and an optimisation level (``-O0`` to
``-O3``, which overrides the common ``-O2`` since agbcc takes the last
one) are accepted there; a row for a file that does not exist, or a file
listed twice, is refused. The link library is built without optimisation
(``-O0``, docs/NFSU2_DECOMPILATION.md, seventy-first batch).

A row may also give ``-marm``: the file is ARM code, compiled by agbcc's
ARM compiler (``agbcc_arm``, built unmodified by
``scripts/build_agbcc_arm.sh``) with the row's other options only, none of
the common Thumb ones (docs/NFSU2_DECOMPILATION.md, seventy-fourth batch).
Such a row may add ``-mthumb-interwork`` (the renderer's routines end in
``pop`` then ``bx lr``, hundred-and-eighty-third batch); a Thumb row may
not, having it already.

A row may instead give ``old_agbcc``: the file is the toolchain's library
(libgcc, newlib), built the way agbcc's own ``libgcc/Makefile`` and
``libc/Makefile`` build it: preprocessed with ``-undef``, compiled by
``old_agbcc`` (agbcc's ``make old``, the same sources with
``-DOLD_COMPILER``) with the row's other options only
(docs/NFSU2_DECOMPILATION.md, hundred-and-fifty-fourth batch).

An object that reserves memory (a library's ``static`` variable) gets its
``.bss`` where the cartridge has it from ``src/sections.csv``
(``source,section,address,evidence``); an object with ``.data`` or
``.bss`` that no row places is refused. A ``static const`` table can be
placed the same way, its ``.rodata`` in the cartridge among the data: it is linked
without bytes, and its bytes are assembled again as an object of their own
(``constants_of``), which takes their place in the image.

A source may also be kept in assembly (``src/**/*.s``), as libgcc's
``lib1thumb.asm`` is: preprocessed with ``-undef`` as
``assembler-with-cpp``, then assembled, as agbcc's ``libgcc/Makefile`` does. A ``static`` function needs no
name in ``symbols.csv``: it lands where the object's other functions put
the object.

agbcc is the GCC 2.95 fork of the GBA decompilation community, built from
its unmodified sources by ``scripts/build_agbcc.sh`` and found by ``tool_paths.py``;
``-fprologue-bugfix`` is one of its own options.

Then each function of the object that ``ghidra/symbols.csv`` names is
linked **at its own address** — the object's ``.text`` placed so that the
function lands where the cartridge has it — with every symbol it uses
defined from ``symbols.csv`` (data as absolute addresses, functions as
Thumb labels at theirs) and generated names (``sub_08XXXXXX``) at the
address they carry. The function's bytes, from its label to the end of
its ``.size`` (literal pool included), are compared with the cartridge's.

The tables of the cartridge written in C (``src/data/``) are compiled the
same way; their ``const`` arrays are then put in ``.text``, so that each is
placed and compared as a function is, and the file replaces its run of the
image. A file whose tables point at strings of its own is cut in two, the
tables and the strings, each with its place (``src/sections.csv`` has the
strings'); the texts themselves come from the cartridge (``game_text.py``),
and so do the pictures an assembly file of ``src/data/`` includes
(``game_pictures.py``), the sounds (``game_sounds.py``) and the tracks' lists (``game_tracks.py``) and
the models (``game_models.py``).

Generated files go to ``build/match/`` (Git-ignored). Usage, from the
project root:

    $gbaPython -I scripts/match_functions.py --rom $gbaRom [--output output/matches.json]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import game_models  # noqa: E402
import game_pictures  # noqa: E402
import game_sounds  # noqa: E402
import fixed_tables  # noqa: E402
import game_text  # noqa: E402
import game_tracks  # noqa: E402
import title_film  # noqa: E402
import pack_lz77  # noqa: E402
import rebuild_rom as rebuild  # noqa: E402
import symbols as names_file  # noqa: E402
import tool_paths  # noqa: E402

SOURCES = PROJECT_ROOT / "src"
SOURCES_AT_ONCE = 6
INCLUDE = PROJECT_ROOT / "include"
BUILD = rebuild.BUILD / "match"
COMPILERS = tool_paths.place_of("agbcc")
AGBCC = tool_paths.program(COMPILERS, "agbcc")
AGBCC_ARM = tool_paths.program(COMPILERS, "agbcc_arm")
# agbcc's own build of its library compiler: `make old` in agbcc/gcc, the same
# sources with -DOLD_COMPILER; agbcc's libgcc/Makefile compiles libgcc with it.
OLD_AGBCC = tool_paths.program(COMPILERS, "old_agbcc")
CFLAGS = ["-O2", "-mthumb-interwork", "-fhex-asm", "-fprologue-bugfix"]
ARM = "-marm"
OLD = "old_agbcc"
FLAGS_FILE = SOURCES / "cflags.csv"
FLAGS_HEADER = "source,flags,evidence"
_FLAG = re.compile(r"-f[a-z][a-z-]*|-O[0-3]|-marm|-mthumb-interwork|old_agbcc")
INTERWORK = "-mthumb-interwork"         # an ARM row's own; a Thumb row has it from the common options
SECTIONS_FILE = SOURCES / "sections.csv"
SECTIONS_HEADER = "source,section,address,evidence"
# Where each section an object may place goes: ``.bss`` (no contents) in work
# RAM, EWRAM or IWRAM; ``.rodata`` in the cartridge, among the data, whose
# bytes the listing writes and the object's must equal.
PLACEABLE = {".bss": ((0x02000000, 0x02040000), (0x03000000, 0x03008000)),
             ".rodata": ((0x08000000, 0x0A000000),)}
PLACES = {".bss": "EWRAM or IWRAM", ".rodata": "the cartridge"}
ASSEMBLY = ".s"                        # a source kept in assembly, preprocessed as agbcc's lib1 is
# The functions with no C that gives their bytes, written by scripts/annotate_assembly.py:
# linked like the others, counted apart from the C.
KEPT = SOURCES / "game" / "asm"
# The routines the cartridge holds packed: each assembled, packed (scripts/pack_lz77.py) and
# linked as the stream ``symbols.csv`` names.
PACKED_FILE = SOURCES / "packed.csv"
PACKED_HEADER = "source,stream,evidence"
# The tables of the cartridge written in C (``const`` arrays and no function): each file is one
# run of the image, its ``.rodata`` linked in place as a function's ``.text`` is.
DATA = SOURCES / "data"
# Added to a data file's name for the object of the strings its tables point at.
STRINGS = "_strings"
ROM_BASE = rebuild.ROM_BASE
_GENERATED = re.compile(r"(?:sub|gUnknown)_([0-9A-F]{8})")


# --- Options of one file -----------------------------------------------------

def parse_flags(text: str) -> dict[str, list[str]]:
    """``cflags.csv``: for each source (a path under the project), its own options."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines or lines[0] != FLAGS_HEADER:
        raise ValueError(f"the first line must be {FLAGS_HEADER!r}")
    found: dict[str, list[str]] = {}
    for number, line in enumerate(lines[1:], start=2):
        parts = line.split(",", 2)
        if len(parts) != 3 or not parts[2].strip():
            raise ValueError(f"line {number}: source, flags and evidence are required")
        source, flags = parts[0], parts[1].split()
        if source in found:
            raise ValueError(f"line {number}: {source} is listed twice")
        bad = [flag for flag in flags if not _FLAG.fullmatch(flag)]
        if not flags or bad:
            raise ValueError(f"line {number}: only -f options, -O0 to -O3, -marm and old_agbcc "
                             f"are accepted, not {bad or 'nothing'}")
        if ARM in flags and OLD in flags:
            raise ValueError(f"line {number}: -marm and old_agbcc are two compilers")
        if INTERWORK in flags and ARM not in flags:
            raise ValueError(f"line {number}: {INTERWORK} is given in an ARM row only; "
                             "a Thumb row has it from the common options")
        for compiler in (ARM, OLD):
            if compiler in flags and not any(re.fullmatch(r"-O[0-3]", f) for f in flags):
                raise ValueError(f"line {number}: {compiler} needs an optimisation level of its own")
        found[source] = flags
    return found


def parse_sections(text: str) -> dict[str, dict[str, int]]:
    """``sections.csv``: for each source, the addresses of its data sections.

    A C file whose object reserves memory (a ``static`` variable of the
    library, say) gets it where the cartridge has it: ``.bss`` in EWRAM or
    IWRAM; ``.rodata`` (a ``static const`` table) in the cartridge, where
    its bytes must already be. Each section once a file.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines or lines[0] != SECTIONS_HEADER:
        raise ValueError(f"the first line must be {SECTIONS_HEADER!r}")
    found: dict[str, dict[str, int]] = {}
    for number, line in enumerate(lines[1:], start=2):
        parts = line.split(",", 3)
        if len(parts) != 4 or not parts[3].strip():
            raise ValueError(f"line {number}: source, section, address and evidence are required")
        source, section, address = parts[0], parts[1], parts[2]
        if section not in PLACEABLE:
            raise ValueError(f"line {number}: only {', '.join(PLACEABLE)} is placed, not {section!r}")
        if not re.fullmatch(r"0x[0-9A-F]{8}", address):
            raise ValueError(f"line {number}: the address is written 0xXXXXXXXX, not {address!r}")
        at = int(address, 16)
        if not any(lo <= at < hi for lo, hi in PLACEABLE[section]):
            raise ValueError(f"line {number}: {section} at {address} is not in {PLACES[section]}")
        if section in found.get(source, {}):
            raise ValueError(f"line {number}: {source} {section} is listed twice")
        found.setdefault(source, {})[section] = at
    return found


def read_sections(path: Path = SECTIONS_FILE, root: Path = PROJECT_ROOT) -> dict[str, dict[str, int]]:
    """The sections file, every source of which must exist; nothing when there is no file."""
    if not path.exists():
        return {}
    found = parse_sections(path.read_text(encoding="utf-8"))
    for source in found:
        if not (root / source).is_file():
            raise ValueError(f"{path.name}: {source} does not exist")
    return found


def sections_for(c_path: Path) -> dict[str, int]:
    """Where a file's sections without contents go."""
    return read_sections().get(c_path.relative_to(PROJECT_ROOT).as_posix(), {})


def read_flags(path: Path = FLAGS_FILE, root: Path = PROJECT_ROOT) -> dict[str, list[str]]:
    """The options file, every source of which must exist; nothing when there is no file."""
    if not path.exists():
        return {}
    found = parse_flags(path.read_text(encoding="utf-8"))
    for source in found:
        if not (root / source).is_file():
            raise ValueError(f"{path.name}: {source} does not exist")
    return found


def flags_for(c_path: Path) -> list[str]:
    """The common options, then the file's own; an ARM file's own only, ``-marm`` first,
    and a file of agbcc's library compiler its own only, ``old_agbcc`` first."""
    own = read_flags().get(c_path.relative_to(PROJECT_ROOT).as_posix(), [])
    for compiler in (ARM, OLD):
        if compiler in own:
            return [compiler, *(flag for flag in own if flag != compiler)]
    return [*CFLAGS, *own]


def is_kept(path: Path) -> bool:
    """Whether a source is one of the game's functions kept in assembly (``src/game/asm/``)."""
    return KEPT in path.parents


def is_data(path: Path) -> bool:
    """Whether a source holds tables only (``src/data/``)."""
    return DATA in path.parents


def data_assembly(text: str, name: str) -> str:
    """A data file's assembly with its constants in ``.text``, where the image takes them.

    Refuses a file that also holds a function, or a variable: only ``const``
    arrays have their bytes in the cartridge's data."""
    if ".thumb_func" in text:
        raise ValueError(f"{name}: src/data/ holds tables only, not functions")
    if re.search(r"^\s*(\.data|\.lcomm|\.comm)\b", text, re.MULTILINE):
        raise ValueError(f"{name}: a table of src/data/ must be const")
    return re.sub(r"^\s*\.section\s+\.rodata\s*$", "\t.text", text, flags=re.MULTILINE)


def holds_texts(text: str) -> bool:
    """Whether a data file's assembly has strings of its own (``.LC`` labels)."""
    return re.search(r"^\.LC\d+:", text, re.MULTILINE) is not None


def split_texts(text: str, stem: str) -> tuple[str, str]:
    """A data file's assembly cut in two: its tables, and the strings they point at.

    The cartridge keeps them apart, the strings among its constants and the
    tables, which its authors did not write ``const``, among its data. agbcc
    does the same, so each part becomes a ``.text`` of its own; the strings'
    labels, local to a file, become global names (``_text_<stem>_<n>``)."""
    if ".thumb_func" in text:
        raise ValueError(f"{stem}: src/data/ holds tables only, not functions")
    parts: dict[str, list[str]] = {".data": [], ".rodata": []}
    current = ".data"
    for line in text.splitlines():
        section = re.fullmatch(r"\s*(?:\.section\s+)?(\.data|\.rodata|\.text)\s*", line)
        if section:
            if section.group(1) == ".text":
                raise ValueError(f"{stem}: src/data/ holds tables only")
            current = section.group(1)
            continue
        if re.match(r"\s*\.(lcomm|comm|section)\b", line):
            raise ValueError(f"{stem}: every table must have its contents")
        # agbcc writes a table's .globl before its section, and the .size of one whose
        # length the source leaves out after its strings.
        if re.match(r"\s*\.(globl|size)\b", line):
            parts[".data"].append(line)
            continue
        if current == ".rodata" and re.match(r"\s*\.type\b", line):
            raise ValueError(f"{stem}: a table that points at its own strings must not be const")
        line = re.sub(r"\.LC(\d+)\b", rf"_text_{stem}_\1", line)
        label = re.fullmatch(rf"(_text_{stem}_\d+):", line)
        if label:
            parts[current].append(f"\t.globl\t{label.group(1)}")
        parts[current].append(line)
    return tuple("\t.text\n" + "\n".join(lines) + "\n\t.align\t2, 0\n" for lines in parts.values())


def prepare_lists(rom: bytes, path: Path) -> None:
    """The cartridge's texts, pictures, tracks, models or sounds, which the files of ``src/data/`` include."""
    if path.suffix == ASSEMBLY:
        game_pictures.prepare(rom)
        game_sounds.prepare(rom)
        title_film.prepare(rom)
        fixed_tables.prepare(rom)
    else:
        game_text.prepare(rom)
        game_tracks.prepare(rom)
        game_models.prepare(rom)


def constants_of(listing: str) -> str:
    """The constants of a code file's assembly (its ``.rodata``), as a ``.text`` of their own.

    The code's object keeps its own, which takes no room in the image; these are the bytes.
    Their names stay local, since the code's object has them too."""
    lines, kept = ["\t.text"], False
    for line in listing.splitlines():
        section = re.fullmatch(r"\s*(?:\.section\s+)?(\.\w+)\s*", line)
        if section and section.group(1) in (".text", ".data", ".bss", ".rodata"):
            kept = section.group(1) == ".rodata"
        elif kept and not re.match(r"\s*\.(globl|type|size|thumb_func|code)\b", line):
            lines.append(line)
    return "\n".join(lines) + "\n\t.align\t2, 0\n"


def constants_range(c_path: Path, obj: Path, at: int, rom: bytes, known: dict[str, names_file.Symbol]) -> dict:
    """A code file's constants as the piece of the image they are."""
    stem = c_path.stem + STRINGS
    source, constants = obj.with_name(stem + ".s"), obj.with_name(stem + ".o")
    listing = obj.with_suffix(".s").read_text(encoding="ascii")
    source.write_text(constants_of(listing), encoding="ascii", newline="\n")
    _run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", "-o", constants, source], obj.parent)
    _defined, undefined = object_symbols(constants)
    report = compare_function(stem, at, placed_bytes(constants, undefined, known, at), rom)
    return {**report, "end": f"0x{at + report['bytes']:08X}", "object": str(constants)}


def data_objects(c_path: Path) -> list[Path]:
    """A data file compiled: its tables' object, then its strings' when it has some."""
    obj = compile_source(c_path)
    strings = obj.with_name(obj.stem + STRINGS + ".o")
    return [obj, strings] if strings.exists() else [obj]


def data_addresses(c_path: Path, objects: list[Path], known: dict[str, names_file.Symbol]) -> list[int]:
    """Where each object of a data file goes: the tables by their names, the strings by ``sections.csv``."""
    defined, _undefined = object_symbols(objects[0])
    starts = [object_base(defined, known, object_locals(objects[0]))]
    if len(objects) > 1:
        placed = sections_for(c_path)
        if ".rodata" not in placed:
            raise ValueError(f"{c_path.name}: src/sections.csv must place its strings (.rodata)")
        starts.append(placed[".rodata"])
    return starts


def text_labels(objects: list[Path], starts: list[int]) -> dict[str, names_file.Symbol]:
    """The strings' names and addresses, as the tables' object refers to them."""
    if len(objects) < 2:
        return {}
    listing = _run([rebuild._tool("nm"), "--defined-only", objects[1]], objects[1].parent)
    return {parts[2]: names_file.Symbol(starts[1] + int(parts[0], 16), parts[2], "data", "candidate", "a string")
            for parts in (line.split() for line in listing.splitlines())
            if len(parts) == 3 and parts[2].startswith("_text_")}


def parse_packed(text: str) -> dict[str, str]:
    """``packed.csv``: each packed source and its stream's name. Refuses a malformed row."""
    lines = text.splitlines()
    if not lines or lines[0] != PACKED_HEADER:
        raise ValueError(f"packed.csv: the first line must be {PACKED_HEADER!r}")
    packed = {}
    for row in csv.reader(lines[1:]):
        if len(row) != 3 or not row[0].endswith(ASSEMBLY) or not re.fullmatch(r"\w+", row[1]) or not row[2]:
            raise ValueError(f"packed.csv: malformed row {row!r}")
        if row[0] in packed:
            raise ValueError(f"packed.csv: {row[0]} twice")
        packed[row[0]] = row[1]
    return packed


def stream_of(path: Path) -> str | None:
    """The name of the stream a source is packed into, None when it is linked as it is."""
    if not PACKED_FILE.is_file() or PROJECT_ROOT not in path.parents:
        return None
    return parse_packed(PACKED_FILE.read_text(encoding="utf-8")).get(path.relative_to(PROJECT_ROOT).as_posix())


def stream_object(obj: Path, stream: str) -> Path:
    """An object holding another's ``.text`` packed, under the stream's name."""
    packed = pack_lz77.pack(object_section(obj, ".text"))
    listing, out = obj.with_name(obj.stem + "_packed.s"), obj.with_name(obj.stem + "_packed.o")
    rows = "".join("\t.byte\t" + ", ".join(f"0x{b:02X}" for b in packed[k:k + 16]) + "\n"
                   for k in range(0, len(packed), 16))
    listing.write_text(f"\t.text\n\t.align\t2, 0\n\t.global\t{stream}\n{stream}:\n{rows}"
                       f"\t.size\t{stream}, .-{stream}\n", encoding="ascii", newline="\n")
    _run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", "-o", out, listing], obj.parent)
    return out


def is_arm_assembly(path: Path, defined: dict, known: dict[str, names_file.Symbol]) -> bool:
    """Whether an assembly file holds ARM routines only, as ``symbols.csv`` types them."""
    return (path.suffix == ASSEMBLY and bool(defined)
            and all(name in known and known[name].type == "arm_func" for name in defined))


def is_arm(c_path: Path) -> bool:
    """Whether a file is ARM code (``-marm`` in its row of ``cflags.csv``)."""
    return ARM in flags_for(c_path)


# --- Compiling ---------------------------------------------------------------

def _run(command: list, cwd: Path) -> str:
    done = subprocess.run([str(c) for c in command], cwd=cwd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"{Path(str(command[0])).name} failed:\n{done.stderr[-4000:]}")
    return done.stdout


def source_files(root: Path = SOURCES) -> list[Path]:
    """Every source under ``src/``: the C files and the files kept in assembly."""
    return sorted([*root.rglob("*.c"), *root.rglob("*" + ASSEMBLY)])


def assemble_source(s_path: Path, out_dir: Path = BUILD) -> Path:
    """One file kept in assembly, built as agbcc's libgcc/Makefile builds its
    ``lib1thumb.asm``: the C preprocessor with ``-undef`` and
    ``-x assembler-with-cpp``, a final ``.align 2, 0``, then ``as``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    preprocessed, obj = out_dir / f"{s_path.stem}_pp.s", out_dir / f"{s_path.stem}.o"
    _run([rebuild._tool("cpp"), "-undef", "-nostdinc", "-I", INCLUDE, "-x", "assembler-with-cpp",
          s_path, "-o", preprocessed], out_dir)
    with preprocessed.open("a", encoding="ascii", newline="\n") as handle:
        handle.write(".text\n\t.align\t2, 0\n")
    lists = [part for store in (game_pictures, game_sounds, title_film, fixed_tables)
             for part in ("-I", store.LISTS.parent if store in (title_film, fixed_tables) else store.LISTS)
             ] if is_data(s_path) else []
    _run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", *lists, "-o", obj, preprocessed], out_dir)
    stream = stream_of(s_path)
    return stream_object(obj, stream) if stream else obj


def compile_source(c_path: Path, out_dir: Path = BUILD) -> Path:
    """Preprocess, compile and assemble one C file (or assemble one assembly
    file); the object's path."""
    if c_path.suffix == ASSEMBLY:
        return assemble_source(c_path, out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = out_dir / c_path.stem
    preprocessed, assembly, obj = (stem.with_suffix(s) for s in (".i", ".s", ".o"))
    flags = flags_for(c_path)
    # agbcc's libgcc/Makefile preprocesses its library with -undef: without it,
    # devkitARM's __arm__ selects longlong.h's ARM-mode assembly.
    undef = ["-undef"] if OLD in flags else []
    lists = ["-I", game_text.INCLUDES, "-I", game_tracks.LISTS,
                 "-I", game_models.LISTS] if is_data(c_path) else []
    _run([rebuild._tool("cpp"), *undef, "-nostdinc", "-I", INCLUDE, *lists, c_path, "-o", preprocessed],
         out_dir)
    if ARM in flags:
        _run([AGBCC_ARM, "-quiet", *(f for f in flags if f != ARM), "-o", assembly, preprocessed],
             out_dir)
    elif OLD in flags:
        _run([OLD_AGBCC, *(f for f in flags if f != OLD), "-o", assembly, preprocessed], out_dir)
    else:
        _run([AGBCC, *flags, "-o", assembly, preprocessed], out_dir)
    if is_data(c_path):
        strings = stem.with_name(stem.name + STRINGS + ".o")
        strings.unlink(missing_ok=True)
        listing = assembly.read_text(encoding="ascii")
        if holds_texts(listing):
            listing, texts = split_texts(listing, c_path.stem)
            strings.with_suffix(".s").write_text(texts, encoding="ascii", newline="\n")
            _run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", "-o", strings, strings.with_suffix(".s")],
                 out_dir)
        else:
            listing = data_assembly(listing, c_path.name)
        assembly.write_text(listing, encoding="ascii", newline="\n")
    # The cartridge pads a file's last function with zeros to a word, as the next
    # function's own ``.align 2, 0`` does inside a file; without this the linker
    # would pad the object with a Thumb nop instead.
    with assembly.open("a", encoding="ascii", newline="\n") as handle:
        handle.write("\t.align\t2, 0\n")
    _run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", "-mthumb-interwork", "-o", obj, assembly],
         out_dir)
    return obj


# --- Reading the object --------------------------------------------------------

def parse_nm(listing: str) -> tuple[dict[str, tuple[int, int]], list[str]]:
    """``nm --print-size`` output: defined functions (offset, size), undefined names."""
    defined, undefined = {}, []
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == "U":
            undefined.append(parts[1])
        elif len(parts) == 4 and parts[2] in "Tt":
            defined[parts[3]] = (int(parts[0], 16), int(parts[1], 16))
    return defined, undefined


def parse_locals(listing: str) -> set[str]:
    """``nm --print-size`` output: the functions local to the object (``static``)."""
    return {parts[3] for parts in (line.split() for line in listing.splitlines())
            if len(parts) == 4 and parts[2] == "t"}


def object_symbols(obj: Path):
    return parse_nm(_run([rebuild._tool("nm"), "--print-size", obj], obj.parent))


def object_locals(obj: Path) -> set[str]:
    return parse_locals(_run([rebuild._tool("nm"), "--print-size", obj], obj.parent))


def parse_section_sizes(listing: str) -> dict[str, int]:
    """``objdump -h`` output: each section's size."""
    sizes = {}
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].isdigit() and re.fullmatch(r"[0-9a-f]+", parts[2]):
            sizes[parts[1]] = int(parts[2], 16)
    return sizes


def unplaced_data(sizes: dict[str, int], placed: dict[str, int]) -> list[str]:
    """The object's non-empty writable data sections that no row of ``sections.csv`` places.

    Such a section would land wherever the linker puts an orphan, and the
    code's references to it with it; the file is refused instead. A
    ``.rodata`` is not counted: what it holds is compared where it is placed.
    """
    return sorted(name for name, size in sizes.items()
                  if size and name in (".data", ".bss") and name not in placed)


def object_section_sizes(obj: Path) -> dict[str, int]:
    return parse_section_sizes(_run([rebuild._tool("objdump"), "-h", obj], obj.parent))


def object_section(obj: Path, section: str) -> bytes:
    """One section's contents, as the object holds them."""
    out = obj.with_name(obj.stem + section.replace(".", "_") + ".bin")
    _run([rebuild._tool("objcopy"), "-O", "binary", "-j", section, obj, out], obj.parent)
    return out.read_bytes()


# --- Linking at the cartridge's address ----------------------------------------

def address_of(name: str, known: dict[str, names_file.Symbol]) -> tuple[int, str]:
    """Where a symbol the object uses lives, and its type; refused when unknown."""
    if name in known:
        return known[name].address, known[name].type
    generated = _GENERATED.fullmatch(name)
    if generated:
        return int(generated.group(1), 16), "thumb_func" if name.startswith("sub_") else "data"
    raise ValueError(f"{name} is used but named nowhere: add it to ghidra/symbols.csv")


def link_files(undefined: list[str], known: dict[str, names_file.Symbol],
               text_at: int, placed: dict[str, int] | None = None) -> tuple[str, str]:
    """The linker script and the assembly of the callees' labels for one placement;
    ``placed`` puts the object's ``.bss`` (and its common symbols) at its address.

    A callee typed ``arm_func`` in symbols.csv gets an ARM label, the others a
    Thumb one: an ARM object's ``bl`` to a Thumb label makes ld add an
    interworking veneer and point the call at it (src/game/render_frame.c,
    the first ARM C file to call another file's ARM routine, 2026-11-25)."""
    data, functions = [], []
    for name in sorted(undefined):
        address, kind = address_of(name, known)
        (functions if kind != "data" else data).append((name, address, kind))
    script = "".join(f"{name} = 0x{address:08X};\n" for name, address, _kind in data)
    script += f"SECTIONS\n{{\n    .text 0x{text_at:08X} : {{ *(.text) }}\n"
    if placed and ".bss" in placed:
        script += f"    .bss 0x{placed['.bss']:08X} (NOLOAD) : {{ *(.bss) *(COMMON) }}\n"
    if placed and ".rodata" in placed:
        script += f"    .rodata 0x{placed['.rodata']:08X} (NOLOAD) : {{ *(.rodata) }}\n"
    script += "".join(f"    .callee_{name} 0x{address:08X} (NOLOAD) : {{ *(.callee_{name}) }}\n"
                      for name, address, _kind in functions)
    script += "}\n"
    labels = "".join(callee_label(name, kind == "arm_func") for name, _address, kind in functions)
    return script, labels


def callee_label(name: str, arm: bool) -> str:
    """One callee's label in its own empty section: ARM, or Thumb (the default)."""
    if arm:
        return (f'\t.section .callee_{name}, "ax", %progbits\n\t.arm\n\t.global {name}\n'
                f"\t.type {name}, %function\n{name}:\n")
    return (f'\t.section .callee_{name}, "ax", %progbits\n\t.thumb\n\t.global {name}\n'
            f"\t.thumb_func\n{name}:\n")


def placed_bytes(obj: Path, undefined: list[str], known: dict[str, names_file.Symbol],
                 text_at: int, placed: dict[str, int] | None = None) -> bytes:
    """The object's ``.text`` linked with its first byte at ``text_at``. The files it takes
    bear the object's name, so that several objects can be placed at once."""
    folder = obj.parent
    listing, callees, linker, linked, image = (folder / f"{obj.stem}_match{end}" for end in
                                               ("_callees.s", "_callees.o", ".ld", ".elf", ".bin"))
    script, labels = link_files(undefined, known, text_at, placed)
    linker.write_text(script, encoding="ascii", newline="\n")
    objects = [obj]
    if labels:
        listing.write_text(labels, encoding="ascii", newline="\n")
        _run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", "-o", callees, listing], folder)
        objects.append(callees)
    _run([rebuild._tool("ld"), "-T", linker, "-o", linked, *objects], folder)
    _run([rebuild._tool("objcopy"), "-O", "binary", "-j", ".text", linked, image], folder)
    return image.read_bytes()


# --- Comparing -----------------------------------------------------------------

def compare_function(name: str, address: int, compiled: bytes, rom: bytes) -> dict:
    """One function's compiled bytes against the cartridge's."""
    original = rom[address - ROM_BASE:address - ROM_BASE + len(compiled)]
    report = {"function": name, "address": f"0x{address:08X}", "bytes": len(compiled),
              "identical": compiled == original,
              "sha256": hashlib.sha256(compiled).hexdigest()}
    if not report["identical"]:
        report["first_difference"] = f"0x{address + rebuild.first_difference(original, compiled):08X}"
    return report


def match_source(c_path: Path, rom: bytes, known: dict[str, names_file.Symbol]) -> list[dict]:
    """Every named function of one C file, compiled, placed and compared."""
    if is_data(c_path):
        prepare_lists(rom, c_path)
        objects = data_objects(c_path)
        obj = objects[0]
        if len(objects) > 1:
            known = {**known, **text_labels(objects, data_addresses(c_path, objects, known))}
    else:
        obj = compile_source(c_path)
    defined, undefined = object_symbols(obj)
    local = object_locals(obj)
    placed = {} if is_data(c_path) else sections_for(c_path)
    reports = []
    for name, (offset, size) in sorted(defined.items(), key=lambda item: item[1][0]):
        try:
            if name in local:          # a static function lands where its object puts it
                address = object_base(defined, known, local) + offset
            else:
                address, _kind = address_of(name, known)
        except ValueError as fault:
            reports.append({"function": name, "error": str(fault)})
            continue
        image = placed_bytes(obj, undefined, known, address - offset, placed)
        reports.append(compare_function(name, address, image[offset:offset + size], rom))
    for report in reports:
        report["source"] = c_path.relative_to(PROJECT_ROOT).as_posix()
    return reports


# --- A whole file as a range of the image ---------------------------------------

def object_base(defined: dict[str, tuple[int, int]], known: dict[str, names_file.Symbol],
                local: set[str] | frozenset = frozenset()) -> int:
    """The address the object's ``.text`` must start at for its functions to land.

    Every function gives the same answer when the file's functions are the
    cartridge's, in its order, with nothing between them; anything else is
    refused, since the file could not replace a piece of the image. The
    ``local`` (``static``) functions take no part: two objects of the
    library both have a ``static _fpadd_parts``, which one name of
    ``symbols.csv`` cannot place twice; they land where the others put
    the object.
    """
    bases = {address_of(name, known)[0] - offset: name for name, (offset, _) in defined.items()
             if name not in local}
    if len(bases) != 1:
        raise ValueError("the file's functions are not one contiguous run of the image: "
                         + ", ".join(f"{name} wants 0x{base:08X}" for base, name in bases.items()))
    return next(iter(bases))


def function_starts(defined: dict[str, tuple[int, int]], base: int) -> list[int]:
    """Where each function of an object lands once its ``.text`` is at ``base``."""
    return sorted(base + offset for offset, _ in defined.values())


def arm_names(path: Path, defined: dict, known: dict[str, names_file.Symbol]) -> set[str]:
    """The ARM routines of an assembly file that also holds Thumb ones: not Thumb functions."""
    if path.suffix != ASSEMBLY or is_arm_assembly(path, defined, known):
        return set()
    return {name for name in defined if name in known and known[name].type == "arm_func"}


def data_range(c_path: Path, rom: bytes, known: dict[str, names_file.Symbol]) -> dict:
    """One file of tables as the piece of the image it replaces, and its strings as another (``strings``)."""
    source = c_path.relative_to(PROJECT_ROOT).as_posix()
    prepare_lists(rom, c_path)
    objects = data_objects(c_path)
    defined, undefined = object_symbols(objects[0])
    try:
        starts = data_addresses(c_path, objects, known)
    except ValueError as fault:
        return {"source": source, "identical": False, "error": str(fault)}
    compiled = placed_bytes(objects[0], undefined, {**known, **text_labels(objects, starts)}, starts[0])
    report = compare_function(c_path.stem, starts[0], compiled, rom)
    report.update({"source": source, "object": str(objects[0]), "flags": flags_for(c_path), "data": True,
                   "end": f"0x{starts[0] + len(compiled):08X}", "functions": len(defined),
                   "starts": [f"0x{at:08X}" for at in function_starts(defined, starts[0])]})
    if len(objects) > 1:
        texts = compare_function(c_path.stem + STRINGS, starts[1], object_section(objects[1], ".text"), rom)
        texts["end"] = f"0x{starts[1] + texts['bytes']:08X}"
        texts["object"] = str(objects[1])
        report["strings"] = texts
        report["identical"] = report["identical"] and texts["identical"]
    del report["function"]
    return report


def source_range(c_path: Path, rom: bytes, known: dict[str, names_file.Symbol]) -> dict:
    """One C file as the piece of the image it replaces: where, how long, identical or not."""
    if is_data(c_path):
        return data_range(c_path, rom, known)
    obj = compile_source(c_path)
    defined, undefined = object_symbols(obj)
    source = c_path.relative_to(PROJECT_ROOT).as_posix()
    placed = sections_for(c_path)
    unplaced = unplaced_data(object_section_sizes(obj), placed)
    if unplaced:
        return {"source": source, "identical": False,
                "error": f"{', '.join(unplaced)} not placed by src/sections.csv"}
    try:
        start = object_base(defined, known, object_locals(obj))
    except ValueError as fault:        # reported, so that the functions' own results show why
        return {"source": source, "identical": False, "error": str(fault)}
    compiled = placed_bytes(obj, undefined, known, start, placed)
    report = compare_function(c_path.stem, start, compiled, rom)
    thumb = {name: at for name, at in defined.items() if name not in arm_names(c_path, defined, known)}
    if ".rodata" in placed:            # placed without bytes: an object of its own has them
        report["strings"] = constants_range(c_path, obj, placed[".rodata"], rom, known)
        if not report["strings"]["identical"]:
            report.update({"identical": False,
                           "error": f".rodata differs from the cartridge's at 0x{placed['.rodata']:08X}"})
    report.update({"source": source, "object": str(obj),
                   "flags": [] if c_path.suffix == ASSEMBLY else flags_for(c_path),
                   "arm": c_path.suffix != ASSEMBLY and is_arm(c_path)
                   or is_arm_assembly(c_path, defined, known),
                   "kept": is_kept(c_path), "packed": stream_of(c_path) is not None, "data": False,
                   "sections": {name: f"0x{at:08X}" for name, at in placed.items()},
                   "end": f"0x{start + len(compiled):08X}", "functions": len(defined),
                   "starts": [f"0x{at:08X}" for at in function_starts(thumb, start)]})
    del report["function"]
    return report


def source_ranges(rom: bytes, known: dict[str, names_file.Symbol]) -> list[dict]:
    """Every source under ``src/`` as a range, in address order. The files of tables go one after the
    other, since each writes the lists they share; those of code go several at once."""
    sources = source_files()
    ranges = [source_range(path, rom, known) for path in sources if is_data(path)]
    with ThreadPoolExecutor(SOURCES_AT_ONCE) as pool:
        ranges += pool.map(lambda path: source_range(path, rom, known),
                           [path for path in sources if not is_data(path)])
    return sorted(ranges, key=lambda r: r.get("address", ""))


def run(rom: bytes) -> dict:
    known = {s.name: s for s in names_file.read_symbols()}
    reports = []
    for c_path in source_files():
        reports += match_source(c_path, rom, known)
    matched = [r for r in reports if r.get("identical")]
    return {"compiler": [AGBCC.name, *CFLAGS], "functions": reports,
            "files": source_ranges(rom, known),
            "matched": len(matched), "matched_bytes": sum(r["bytes"] for r in matched)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    rom = rebuild._read_rom(args.rom)
    report = run(rom)
    print(json.dumps(report, indent=1))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0 if all(r.get("identical") for r in report["functions"] + report["files"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
