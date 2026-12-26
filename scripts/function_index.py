r"""Write the index of the functions: where each one is written, what it does, who uses it.

``docs/NFSU2_FUNCTION_INDEX.md`` lists every function of ``src/``, in C or in
assembly, under the file that holds it, the files in the cartridge's order:

- the address and the name, from ``ghidra/symbols.csv`` (a function still
  called ``sub_08XXXXXX`` carries its address in its name);
- the language: C, or assembly, Thumb or ARM;
- the role: the first sentence of the comment above the function, or the
  evidence of its row when the source says nothing;
- who uses it: the functions that call it or take its address; else the place
  of a table of the cartridge that holds it, or the callers the sources do not
  name (``scripts/reached_by.py`` reads both from the cartridge); else nothing.

Its last section gives those tables, entry by entry: the states, the screens,
the dialogs, the entity types, the view modes and the track groups.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/function_index.py                  # print the summary
    $gbaPython -I scripts/function_index.py --write          # write docs/NFSU2_FUNCTION_INDEX.md
    $gbaPython -I scripts/function_index.py --check          # fail when the page is stale
    $gbaPython -I scripts/function_index.py --show NAME      # one function, with what it calls

The ROM is not read. A source the index cannot place (no address for any of
its functions) and a function defined twice with two addresses are refused.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = Path("docs/NFSU2_FUNCTION_INDEX.md")
KEPT = "src/game/asm/"
SHOWN_CALLERS = 4
ROLE_LENGTH = 200

_GENERATED = re.compile(r"sub_([0-9A-F]{8})")
_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_WORD = re.compile(r"[A-Za-z_]\w*")
# a definition: at the line's start a type, a name, its arguments, then a brace on its own line
_DEFINITION = re.compile(r"^(?!(?:struct|union|enum|typedef|extern|return|else|if|for|while|switch)\b[^()]*[;{=])"
                         r"[A-Za-z_][\w \t*\n]*?\b([A-Za-z_]\w*)\s*\(([^;{}]*?)\)"
                         r"(?:\s*[A-Za-z_][\w \t*,\[\]]*;)*\s*\{", re.M)      # or its old-style arguments
_LABEL = re.compile(r"^([A-Za-z_]\w*):", re.M)
_OPENING = re.compile(r"^(?:rom:)?0x[0-9A-Fa-f]+(?:\.\.0x[0-9A-Fa-f]+)?\s*(?:--|:)\s*")

# The toolchain's library names its functions through macros, so no definition is read in its
# files: which file holds each, when its row does not say so, and what it does.
TABLES_FILE = "ghidra/routine_tables.csv"       # both written by scripts/reached_by.py
REACHED_FILE = "ghidra/reached_by.csv"
NOTHING = "nothing"
HEADER = "header"                               # the first word of the cartridge branches there
# the tables of routines: what they hold, and the enumeration their index follows, if any
TABLE_CASES = {
    "sStateOpeners": ("A state of the program opens (`State_Open`).", "include/global.h", "STATE_"),
    "sStateRunners": ("A state's frame (`State_Run`).", "include/global.h", "STATE_"),
    "sScreenRunners": ("A screen of the front end, its frame (`FrontEnd_Run`).", "include/game_state.h", "SCREEN_"),
    "sDialogRunners": ("A dialog of the underground mode, its frame (`Dialogs_Run`).", "include/screens.h", "DIALOG_"),
    "sEntityRoutines": ("An entity's frame, by its type (`World_RunEntity`).", "include/entity.h", "TYPE_"),
    "sViewRoutines": ("The camera's frame, by the view mode (`View_RunModeRoutine`).", "include/race.h", "VIEW_"),
    "sTrackGroupRoutines": ("What a track group does of its own (`TrackGroup_RunRoutine`).", "include/race_data.h", "TRACK_"),
}
LIBRARY_FILES = {"__div0": "src/libgcc/dvmd_tls.s"}
LIBRARY_ROLES = {
    "__divdi3": "a 64-bit signed division", "__divsi3": "a signed division",
    "__div0": "what a division by zero calls: returns at once",
    "__fixunsdfsi": "a double to an unsigned int", "__modsi3": "a signed division's remainder",
    "__muldi3": "a 64-bit product", "__negdi2": "a 64-bit value negated",
    "__udivsi3": "an unsigned division", "__umodsi3": "an unsigned division's remainder",
    "__lshrdi3": "a 64-bit value shifted right, zeros entering",
    "__floatsi?f": "an int to a {}", "__fix?fsi": "a {} to an int", "__pack_?": "a {} put together from its sign, "
    "exponent and fraction", "__unpack_?": "a {} taken apart into its sign, exponent and fraction",
    "__add?f3": "the sum of two {}s", "__sub?f3": "the difference of two {}s", "__mul?f3": "the product of two {}s",
    "__div?f3": "the quotient of two {}s", "__neg?f2": "a {} negated", "__cmp?f2": "two {}s compared: -1, 0 or 1",
    "__fpcmp_parts_?": "two {}s already taken apart compared", "__eq?f2": "whether two {}s are equal (0 when so)",
    "__ne?f2": "whether two {}s differ", "__gt?f2": "whether a {} is above another",
    "__ge?f2": "whether a {} is at least another", "__lt?f2": "whether a {} is below another",
    "__le?f2": "whether a {} is at most another", "__make_dp": "a double from its parts, as __pack_d takes them",
    "__make_fp": "a float from its parts, as __pack_f takes them", "__truncdfsf2": "a double to a float",
    "__extendsfdf2": "a float to a double", "memcpy": "bytes copied, by words when both ends allow it",
    "memset": "bytes set to one value, by words when the start allows it",
    "strcpy": "a string copied, by words when both ends allow it",
}


@dataclass
class Function:
    name: str
    source: str
    language: str
    address: int | None = None
    role: str = ""
    uses: set[str] = field(default_factory=set)
    used_by: set[str] = field(default_factory=set)
    places: list[str] = field(default_factory=list)     # the tables' entries that hold it
    unused: bool = False                                # nothing reaches it, by scripts/reached_by.py


def read_symbols(root: Path) -> dict[str, dict]:
    """The functions' rows of ``symbols.csv`` by name; refused when an address is malformed."""
    rows = {}
    with open(root / "ghidra" / "symbols.csv", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not re.fullmatch(r"0x[0-9A-Fa-f]{8}", row.get("address") or ""):
                raise ValueError(f"symbols.csv: address {row.get('address')!r} is not 0x and eight digits")
            if row["type"] in ("thumb_func", "arm_func"):
                rows[row["name"]] = {**row, "address": int(row["address"], 16)}
    return rows


def first_sentence(text: str) -> str:
    """A comment's first sentence, on one line, without its opening address."""
    text = re.sub(r"\s+", " ", re.sub(r"^\s*\*(?!/)", "", text, flags=re.M)).strip()
    text = _OPENING.sub("", text)
    if re.fullmatch(r"rom:0x[0-9A-Fa-f]+", text):
        return ""
    end = re.search(r"[.:](?=\s+(?:[A-Z`(]|- )|\s*$)", text)
    sentence = text[:end.start()] if end else text
    if len(sentence) > ROLE_LENGTH:
        sentence = sentence[:ROLE_LENGTH].rsplit(" ", 1)[0].rstrip(",;:") + " ..."
    return sentence.strip()


def blanked(text: str) -> str:
    """The text with its comments, strings and preprocessor lines turned to spaces."""
    def spaces(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    text = _COMMENT.sub(spaces, text)
    text = re.sub(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])+'", spaces, text)
    return re.sub(r"^[ \t]*#(?:[^\n]*\\\n)*[^\n]*", spaces, text, flags=re.M)


def comment_before(text: str, code: str, at: int) -> str:
    """The comment that ends just above a position, nothing but blanks between them."""
    low = at
    while low > 0 and code[low - 1].isspace() and text[low - 1].isspace():
        low -= 1
    if text[:low].endswith("*/"):
        start = text.rindex("/*", 0, low)
        if not text[text.rfind("\n", 0, start) + 1:start].strip():     # not one at the end of a line
            return text[start + 2:low - 2]
    return ""


def plain_role(body: str) -> str:
    """What an uncommented function does when its body says it all: nothing, or one constant."""
    body = body.strip()
    answer = re.fullmatch(r"return (-?\w+);", body)
    return "does nothing" if not body else f"answers {answer.group(1)}" if answer else ""


def body_end(code: str, brace: int) -> int:
    depth = 0
    for at in range(brace, len(code)):
        depth += (code[at] == "{") - (code[at] == "}")
        if depth == 0:
            return at + 1
    raise ValueError("a function's braces never close")


def functions_of_c(text: str, source: str) -> list[Function]:
    """The functions a C file defines, with every word of each body. A ``static inline`` one is
    left out: it has no code of its own, its callers hold it."""
    code, found, at = blanked(text), [], 0
    for m in re.finditer(r"^([A-Z][A-Z_]+)\((\w+)[^)]*\)[ \t]*$", text, re.M):      # one made by a macro
        body = re.search(rf"^#define {m.group(1)}\((?:[^\n]*\\\n)*[^\n]*", text, re.M)
        if body and "{" in body.group(0):
            found.append(Function(m.group(2), source, "C", uses=set(_WORD.findall(body.group(0))),
                                  role=first_sentence(comment_before(text, code, m.start()))))
    while m := _DEFINITION.search(code, at):
        end = body_end(code, m.end() - 1)
        at = end
        if re.search(r"\bstatic\s+inline\b", m.group(0)):
            continue
        role = first_sentence(comment_before(text, code, m.start())) or plain_role(code[m.end():end - 1])
        found.append(Function(m.group(1), source, "C", role=role, uses=set(_WORD.findall(code[m.end():end]))))
    return found


def functions_of_assembly(text: str, source: str, known: dict[str, dict]) -> list[Function]:
    """The functions an assembly file defines: its labels that ``symbols.csv`` names."""
    code = blanked(text)
    labels = [m for m in _LABEL.finditer(code) if m.group(1) in known]
    found = []
    for k, m in enumerate(labels):
        end = labels[k + 1].start() if k + 1 < len(labels) else len(code)
        arm = known[m.group(1)]["type"] == "arm_func"
        head = re.compile(r"(?:^[ \t]*\.(?:thumb|arm|global|globl|type|thumb_func|align|text|syntax)\b[^\n]*\n)+\Z",
                          re.M).search(code[:m.start()])
        comment = comment_before(text, code, head.start() if head else m.start())
        opening = text[text.index("/*") + 2:text.index("*/")] if "/*" in text else ""
        if comment == opening and len(labels) > 1:      # the file's, not this function's
            comment = ""
        if source.startswith(KEPT) or (not comment and len(labels) == 1):
            comment = opening
            comment = re.sub(rf"--\s+(?:\*\s+)?{m.group(1)}[.:]\s", "-- ", comment)
        found.append(Function(m.group(1), source, "assembly, ARM" if arm else "assembly, Thumb",
                              role=first_sentence(comment),
                              uses=words_used(code, m.end(), end)))
    return found


def words_used(code: str, low: int, high: int) -> set[str]:
    """The words of an assembly function: its instructions', and those of the literals it loads,
    which can lie after another function's label."""
    data = r"[ \t]*\.(?:word|4byte)\b"
    lines = [line for line in code[low:high].splitlines()
             if not re.match(r"(?:\.?\w+:)?" + data + r"|[ \t]*\.\w+\b(?!:)", line)]
    used = set(_WORD.findall("\n".join(lines)))
    for local in re.findall(r"\.L\w+", "\n".join(lines)):
        value = re.search(rf"^{re.escape(local)}:\s*{data}\s*(\w+)", code, re.M)
        if value:
            used.add(value.group(1))
    return used


def library_role(name: str) -> str:
    """What a function of libgcc or of the C library does, from ``LIBRARY_ROLES``."""
    if name.startswith("_call_via_"):
        return f"a call through the function pointer in {name.removeprefix('_call_via_')}"
    if name in LIBRARY_ROLES:
        return LIBRARY_ROLES[name]
    for letter, kind in (("d", "double"), ("s", "float"), ("f", "float")):
        for pattern, role in LIBRARY_ROLES.items():
            if "?" in pattern and pattern.replace("?", letter) == name:
                return role.format(kind)
    return ""


def library_functions(root: Path, known: dict[str, dict], written: set[str]) -> list[Function]:
    """The library's functions, which no definition names: each under its file."""
    files = {p.relative_to(root).as_posix(): p for folder in ("libgcc", "libc")
             for p in sorted((root / "src" / folder).rglob("*.[cs]"))}
    found = []
    for name, row in known.items():
        if name in written or not library_role(name):
            continue
        said = re.search(r"src/lib\w+/\w+\.[cs]\b", row["evidence"])
        stem = "call_via" if name.startswith("_call_via_") else name.strip("_")
        source = (said.group(0) if said else LIBRARY_FILES.get(name)
                  or next((s for s, p in files.items() if p.stem == stem), None))
        if source not in files:
            raise ValueError(f"{name}: no file of src/ is known to hold it")
        found.append(Function(name, source, "C" if source.endswith(".c") else "assembly, Thumb",
                              role=library_role(name)))
    return found


def packed_functions(root: Path) -> list[tuple[Function, str]]:
    """The routines the cartridge holds packed (``src/packed.csv``), each with its stream's name.
    The address is the stream's: the opening comment gives it."""
    path = root / "src" / "packed.csv"
    if not path.is_file():
        return []
    found = []
    with open(path, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            text = (root / row["source"]).read_text(encoding="utf-8")
            at, name = re.match(r"/\* rom:0x([0-9A-F]+)\.\.", text), re.search(r"^\s*\.global\s+(\w+)", text, re.M)
            if not at or not name:
                raise ValueError(f"{row['source']}: no rom:0x address in the opening comment, or no .global")
            found.append((Function(name.group(1), row["source"], "assembly, ARM, packed",
                                   0x08000000 + int(at.group(1), 16),
                                   first_sentence(text[2:text.index("*/")])), row["stream"]))
    return found


def arm_files(root: Path) -> set[str]:
    """The C files compiled as ARM code (``-marm`` in ``src/cflags.csv``)."""
    path = root / "src" / "cflags.csv"
    if not path.is_file():
        return set()
    with open(path, encoding="utf-8", newline="") as handle:
        return {row["source"] for row in csv.DictReader(handle) if "-marm" in row["flags"].split()}


def read_scan(root: Path, name: str, header: list[str]) -> list[list[str]]:
    """The rows of a file of ``scripts/reached_by.py``; none when it is absent."""
    path = root / name
    if not path.is_file():
        return []
    with open(path, encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows or rows[0] != header or any(len(row) != len(header) for row in rows):
        raise ValueError(f"{name}: each row must have {', '.join(header)}")
    return rows[1:]


def enum_names(text: str, prefix: str) -> dict[int, str]:
    """The members of a header's enumeration whose names start so, by value."""
    for body in re.findall(r"\benum\b[^{;]*\{(.*?)\}", blanked(text), re.S):
        names, value = {}, 0
        for member in body.split(","):
            m = re.fullmatch(r"\s*(\w+)\s*(?:=\s*(-?\w+)\s*)?", member)
            if not m:
                continue
            value = int(m.group(2), 0) if m.group(2) else value
            names[value] = m.group(1)
            value += 1
        if names and all(name.startswith(prefix) for name in names.values()):
            return names
    raise ValueError(f"no enumeration of {prefix} names")


def table_cases(root: Path, rows: list[list[str]]) -> dict[str, list[tuple[str, str]]]:
    """Each table's entries: the index, named when an enumeration does, and the function."""
    tables: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for table, index, function in rows:
        _what, header, prefix = TABLE_CASES[table]
        names = enum_names((root / header).read_text(encoding="utf-8"), prefix) if header else {}
        tables[table].append((names.get(int(index), index), function))
    return tables


def add_scan(root: Path, by_name: dict[str, Function]) -> None:
    """The uses that only the cartridge shows, from the two files of ``scripts/reached_by.py``."""
    for table, cases in table_cases(root, read_scan(root, TABLES_FILE, ["table", "index", "function"])).items():
        for case, name in cases:
            if name not in by_name:
                raise ValueError(f"{TABLES_FILE}: {name} is no function of src/; rerun scripts/reached_by.py")
            by_name[name].places.append(f"{table}[{case}]")
    for name, users in read_scan(root, REACHED_FILE, ["function", "by"]):
        for known in [name, *(() if users in (NOTHING, HEADER) else users.split())]:
            if known not in by_name:
                raise ValueError(f"{REACHED_FILE}: {known} is no function of src/; rerun scripts/reached_by.py")
        if users == NOTHING:
            by_name[name].unused = not by_name[name].used_by
        elif users == HEADER:
            by_name[name].places.append("the cartridge's header")
        else:
            by_name[name].used_by |= set(users.split())


def build(root: Path, with_scan: bool = True) -> list[Function]:
    """Every function of ``src/`` with its address, its role and the functions that name it."""
    known, arm = read_symbols(root), arm_files(root)
    found: list[Function] = []
    streams = packed_functions(root)
    for path in sorted([*(root / "src").rglob("*.c"), *(root / "src").rglob("*.s")]):
        if path.relative_to(root).as_posix() in {f.source for f, _stream in streams}:
            continue
        source, text = path.relative_to(root).as_posix(), path.read_text(encoding="utf-8")
        here = functions_of_c(text, source) if path.suffix == ".c" else functions_of_assembly(text, source, known)
        if source in arm:
            for f in here:
                f.language = "C, ARM"
        found += [f for f in here if not library_role(f.name)]
    found += library_functions(root, known, {f.name for f in found})
    by_name: dict[str, Function] = {}
    for f in found:
        generated = _GENERATED.fullmatch(f.name)
        row = known.get(f.name)
        f.address = row["address"] if row else int(generated.group(1), 16) if generated else None
        if f.name in by_name and f.address is not None:
            raise ValueError(f"{f.name} is defined in {by_name[f.name].source} and in {f.source}")
        by_name[f.name] = f
        if not f.role and row:
            f.role = first_sentence(re.sub(r"^\S+\.(?:c|s|h|md)\b(?: \([^)]*\))?[^:]*:\s*", "", row["evidence"]))
    for f, stream in streams:
        f.used_by = {user.name for user in found if stream in user.uses}
        by_name[f.name] = f
    for f in found:
        f.uses = {n for n in f.uses if n in by_name and n != f.name}
        for name in f.uses:
            by_name[name].used_by.add(f.name)
    if with_scan:
        add_scan(root, by_name)
    return found + [f for f, _stream in streams]


def by_file(found: list[Function]) -> list[tuple[str, list[Function]]]:
    """The files in the cartridge's order, each with its functions in its own order."""
    files: dict[str, list[Function]] = defaultdict(list)
    for f in found:
        files[f.source].append(f)
    placed = []
    for source, here in files.items():
        addresses = [f.address for f in here if f.address is not None]
        if not addresses:
            raise ValueError(f"{source}: no function has an address in symbols.csv")
        placed.append((min(addresses), source, sorted(here, key=lambda f: f.address or 0)))
    return [(source, here) for _at, source, here in sorted(placed)]


def cell(text: str) -> str:
    return text.replace("|", "\\|")


def counted(found: list[Function]) -> dict[str, int]:
    kept = [f for f in found if f.source.startswith(KEPT)]
    written = [f for f in found if f.language.startswith("assembly") and f not in kept]
    return {"functions": len(found), "c": sum(1 for f in found if f.language.startswith("C")),
            "kept": len(kept), "assembly": len(written), "files": len({f.source for f in found}),
            "unnamed": sum(1 for f in found if _GENERATED.fullmatch(f.name)),
            "unused": sum(1 for f in found if f.unused),
            "silent": sum(1 for f in found if not f.role)}


def render_tables(tables: dict[str, list[tuple[str, str]]]) -> list[str]:
    lines = ["## The tables of routines", "",
             "The program often picks a routine by a number: the state it is in, the screen",
             "shown, an entity's type. These tables of the cartridge hold the choice. An entry",
             "of 0 (no routine) is left out."]
    for table, cases in tables.items():
        lines += ["", f"### `{table}`", "", TABLE_CASES[table][0], "", "| Index | Function |", "|---|---|"]
        lines += [f"| `{case}` | `{name}` |" for case, name in cases]
    return lines + [""]


def render(found: list[Function], tables: dict[str, list[tuple[str, str]]] | None = None) -> str:
    n = counted(found)
    lines = [
        "# NFSU2 (GBA): the functions, by file", "",
        "Generated by `scripts/function_index.py` from `src/` and",
        "`ghidra/symbols.csv`; do not edit by hand. Rerun it with `--write` after",
        "naming a function or changing the comment above one.", "",
        f"{n['functions']:,} functions in {n['files']} files, in the cartridge's order: {n['c']:,} in C,",
        f"{n['assembly']} in assembly as their authors or the toolchain wrote them, and {n['kept']}",
        "[kept in assembly](#the-functions-kept-in-assembly) because no C that gives their",
        "bytes is known. " + (f"{n['unnamed']} still carry a generated name (`sub_` and the address)."
                              if n["unnamed"] else "Each has a name; those called `Unused` are empty or answer"),
        *([] if n["unnamed"] else ["a constant, and nothing calls them."]),
        "Where the language says *packed*, the cartridge holds",
        "the routine compressed, at that address, and the game runs it from RAM.", "",
        "**How to look something up.** By address: the files and the functions are in",
        "address order, so search the first digits (`0x0810C2`). By name: search the",
        "name. By number (a state, a screen, a dialog, an entity type): see",
        "[the tables of routines](#the-tables-of-routines). **Used by** gives the",
        "functions that call this one or take its address, and the entry of a table",
        f"that holds it. *Nothing* marks the {n['unused']} that nothing in the cartridge reaches",
        "as far as a scan can tell (`scripts/reached_by.py`; `scripts/unused_code.py` adds those",
        "that only unused functions call): unused routines, or copies of",
        "ones the compiler wrote inside their callers. `python -I scripts/function_index.py --show NAME` prints one function",
        "with everything it calls. The RAM the functions share is in the",
        "[RAM map](NFSU2_RAM_MAP.md), how they fit together in the",
        "[engine page](NFSU2_ENGINE.md).", "",
        "## The functions kept in assembly", "",
        "Each file opens with the routine's role, its arguments and where its values",
        "live, then gives the cartridge's instructions with the C statement each run of",
        "them does. The C itself, complete and readable but not byte for byte, is the",
        "attempt named there.", "",
        "| Address | Function | Set | Role | Used by |", "|---|---|---|---|---|"]
    for f in sorted((f for f in found if f.source.startswith(KEPT)), key=lambda f: f.address):
        lines.append(f"| `0x{f.address:08X}` | [`{f.name}`](../{f.source}) | {f.language.split(', ')[1]} | "
                     f"{cell(f.role)} | {callers(f)} |")
    lines += [""] + (render_tables(tables) if tables else []) + ["## Every function", ""]
    for source, here in by_file(found):
        lines += [f"### [`{source.removeprefix('src/')}`](../{source})", "",
                  "| Address | Function | Written in | Role | Used by |", "|---|---|---|---|---|"]
        for f in here:
            at = f"`0x{f.address:08X}`" if f.address is not None else "static"
            lines.append(f"| {at} | `{f.name}` | {f.language} | {cell(f.role)} | {callers(f)} |")
        lines.append("")
    return "\n".join(lines)


def callers(f: Function) -> str:
    if f.unused:
        return "*nothing*"
    names = [f"`{n}`" for n in sorted(f.used_by)] + [p if " " in p else f"`{p}`" for p in f.places]
    text = ", ".join(names[:SHOWN_CALLERS])
    return text + (f" and {len(names) - SHOWN_CALLERS} more" if len(names) > SHOWN_CALLERS else "")


def show(found: list[Function], name: str) -> str:
    """One function: its file, its role, all that it uses and all that uses it."""
    for f in found:
        if f.name == name:
            at = f"0x{f.address:08X}" if f.address is not None else "static"
            return "\n".join([f"{f.name}  {at}  {f.source}  ({f.language})", f"  {f.role}",
                              f"  uses:    {', '.join(sorted(f.uses)) or 'no function'}",
                              f"  used by: {', '.join(sorted(f.used_by) + f.places) or 'nothing'}"])
    raise ValueError(f"no function of src/ is called {name}")


def read_tables(root: Path) -> dict[str, list[tuple[str, str]]]:
    return table_cases(root, read_scan(root, TABLES_FILE, ["table", "index", "function"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--write", action="store_true", help=f"write {PAGE.as_posix()}")
    parser.add_argument("--check", action="store_true", help="fail when the page differs")
    parser.add_argument("--show", metavar="NAME", help="print one function and what it calls")
    args = parser.parse_args(argv)
    found = build(args.root)
    if args.show:
        print(show(found, args.show))
        return 0
    n = counted(found)
    print(f"{n['functions']} functions in {n['files']} files: {n['c']} in C, {n['assembly']} in assembly, "
          f"{n['kept']} kept in assembly; {n['silent']} without a role")
    page, target = render(found, read_tables(args.root)), args.root / PAGE
    if args.write:
        target.write_text(page, encoding="utf-8", newline="\n")
        print(f"written: {PAGE.as_posix()}")
    if args.check and (not target.is_file() or target.read_text(encoding="utf-8") != page):
        print(f"stale: {PAGE.as_posix()}; rerun with --write")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
