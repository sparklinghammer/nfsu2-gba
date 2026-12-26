r"""The game's texts as files one can read and edit, and as the lists the C sources include.

``src/data/texts.c``, ``src/data/credit_lines.c`` and ``src/data/rival_names.c``
hold the tables of texts, but not the texts: those are the game's and are not
published. Each table includes a list this script writes under ``build/text/``.

Two uses:

``prepare``
    Called by the identical build (``match_functions.py``): reads the texts
    from the cartridge and writes the lists, each time, so that nothing edited
    reaches that build. The texts go through the files' own format on the way
    and must come back the same.

``extract``
    Writes the same texts to ``assets/text/`` (Git-ignored) to be edited.
    ``build_modified.py`` builds a cartridge from them. A file already there
    is kept unless ``--force`` is given.

The files are UTF-8; the cartridge has one byte a character, Windows' code
page 1252. ``english.txt``, ``french.txt``, ``german.txt``, ``italian.txt``:
a line a text, ``TEXT_NAME = text``, the names and their order being
``include/text_ids.h``'s. ``credits_*.txt``: a line a line of the credits, an
empty line between two pages; the first character is its style (``0`` a name,
``1`` a heading, ``x`` then ``0`` or ``1`` a legal line). ``names.txt``: the
opponents and the career's two lists of rivals. ``\n`` is a new line; a text
that begins or ends with a space or a quote is written between quotes.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/game_text.py --rom $gbaRom [--output assets/text] [--force]
"""

from __future__ import annotations

import argparse
import hashlib
import re
import struct
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEXT_IDS = PROJECT_ROOT / "include" / "text_ids.h"
INCLUDES = PROJECT_ROOT / "build" / "text"
EDITED = PROJECT_ROOT / "assets" / "text"
ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
ROM_BASE = 0x08000000
CODE_PAGE = "cp1252"

KEYS = 0x78714C                        # sStringsOther: the texts' own names
LANGUAGES = {"english": 0x787EC0, "french": 0x788C34, "german": 0x7899A8, "italian": 0x78A71C}
# Each language's credits: the lines' table and the pages' (German is given the English).
CREDITS = {"english": (0x78B618, 0x78BD88), "french": (0x78B880, 0x78BDC8),
           "italian": (0x78BB20, 0x78BE08)}
NAMES = {"opponents": (0x78B4A4, 12), "rivals_0": (0x78BF00, 20), "rivals_1": (0x78BF50, 20)}
PAGES_MOST = 63                        # a pages' table has 64 bytes, the last a zero


# --- The names ---------------------------------------------------------------

def text_names(header: str) -> list[str]:
    """The names of ``text_ids.h``, in the order of their numbers."""
    body = re.search(r"enum\s*\{(.*?)\}", re.sub(r"/\*.*?\*/", "", header, flags=re.S), re.S)
    if not body:
        raise ValueError("text_ids.h: no enumeration")
    names = [name.strip() for name in body.group(1).split(",") if name.strip()]
    bad = [name for name in names if not re.fullmatch(r"TEXT_\w+", name)]
    if bad or len(set(names)) != len(names):
        raise ValueError(f"text_ids.h: not a plain list of different names: {bad[:3]}")
    if names[-1:] != ["TEXT_COUNT"]:
        raise ValueError("text_ids.h: TEXT_COUNT must come last")
    return names[:-1]


# --- The cartridge -----------------------------------------------------------

def read_string(rom: bytes, pointer: int) -> str:
    at = pointer - ROM_BASE
    if not 0 <= at < len(rom):
        raise ValueError(f"a text's address is outside the cartridge: 0x{pointer:08X}")
    end = rom.find(b"\0", at)
    if end < 0:
        raise ValueError(f"the text at 0x{pointer:08X} has no end")
    return rom[at:end].decode(CODE_PAGE)


def read_table(rom: bytes, at: int, count: int) -> list[str]:
    if at + 4 * count > len(rom):
        raise ValueError(f"the table at 0x{at:X} goes past the cartridge's end")
    return [read_string(rom, pointer) for pointer in struct.unpack_from(f"<{count}I", rom, at)]


def read_credits(rom: bytes, lines_at: int, pages_at: int) -> list[list[str]]:
    """One language's credits, a list of lines a page."""
    lengths = rom[pages_at:pages_at + PAGES_MOST + 1]
    if 0 not in lengths:
        raise ValueError(f"the pages at 0x{pages_at:X} have no end")
    lengths = lengths[:lengths.index(0)]
    lines = read_table(rom, lines_at, sum(lengths))
    pages = []
    for length in lengths:
        pages.append(lines[:length])
        lines = lines[length:]
    return pages


def read_texts(rom: bytes, names: list[str]) -> dict:
    """Every text of the game, by file; the cartridge's names must be the header's."""
    if read_table(rom, KEYS, len(names)) != names:
        raise ValueError("the cartridge's names of its texts are not text_ids.h's")
    return {"languages": {language: dict(zip(names, read_table(rom, at, len(names))))
                          for language, at in LANGUAGES.items()},
            "credits": {language: read_credits(rom, *at) for language, at in CREDITS.items()},
            "names": {group: read_table(rom, *at) for group, at in NAMES.items()}}


# --- The files ---------------------------------------------------------------

def written(text: str) -> str:
    """A text as a file has it."""
    text = text.replace("\\", "\\\\").replace("\n", "\\n")
    return f'"{text}"' if not text or text[0] in ' "' or text[-1] in ' "' else text


def read_back(text: str, where: str) -> str:
    """A file's text as the game has it; refuses what the game could not hold."""
    text = text.strip(" ")
    if len(text) >= 2 and text[0] == text[-1] == '"':
        text = text[1:-1]
    if re.search(r"\\(?![\\n])", re.sub(r"\\\\", "", text)):
        raise ValueError(f"{where}: after a backslash only n or another backslash")
    text = re.sub(r"\\(.)", lambda m: "\n" if m.group(1) == "n" else m.group(1), text)
    try:
        raw = text.encode(CODE_PAGE)
    except UnicodeEncodeError as fault:
        raise ValueError(f"{where}: the game has no character {text[fault.start]!r}") from None
    if any(byte < 32 and byte != 10 for byte in raw):
        raise ValueError(f"{where}: a control character")
    return text


def language_file(texts: dict[str, str]) -> str:
    return "".join(f"{name} = {written(text)}\n" for name, text in texts.items())


def parse_language(content: str, names: list[str], source: str) -> dict[str, str]:
    """One language's file: every name once, in any order."""
    found = {}
    for number, line in enumerate(content.splitlines(), start=1):
        if not line.strip() or line.startswith("#"):
            continue
        name, sign, text = line.partition("=")
        name = name.strip()
        if not sign or name not in names:
            raise ValueError(f"{source}, line {number}: not 'TEXT_NAME = text' with a known name")
        if name in found:
            raise ValueError(f"{source}, line {number}: {name} twice")
        found[name] = read_back(text, f"{source}, line {number}")
    missing = [name for name in names if name not in found]
    if missing:
        raise ValueError(f"{source}: {len(missing)} texts missing, the first {missing[0]}")
    return {name: found[name] for name in names}


def credits_file(pages: list[list[str]]) -> str:
    return "\n".join("".join(written(line) + "\n" for line in page) for page in pages)


def parse_credits(content: str, source: str) -> list[list[str]]:
    """One language's credits: pages of lines, an empty line between two."""
    pages = [[]]
    for number, line in enumerate(content.splitlines(), start=1):
        if line.strip():
            text = read_back(line, f"{source}, line {number}")
            if not re.match(r"x?[01]|x", text):
                raise ValueError(f"{source}, line {number}: a line begins with its style, 0, 1 or x")
            pages[-1].append(text)
        elif pages[-1]:
            pages.append([])
    pages = [page for page in pages if page]
    if not pages or len(pages) > PAGES_MOST:
        raise ValueError(f"{source}: {len(pages)} pages, not 1 to {PAGES_MOST}")
    return pages


def names_file(groups: dict[str, list[str]]) -> str:
    return "\n".join(f"[{group}]\n" + "".join(written(name) + "\n" for name in names)
                     for group, names in groups.items())


def parse_names(content: str, source: str) -> dict[str, list[str]]:
    """The opponents and the rivals: each group has as many names as its table."""
    groups: dict[str, list[str]] = {}
    current = None
    for number, line in enumerate(content.splitlines(), start=1):
        if not line.strip():
            continue
        title = re.fullmatch(r"\[(\w+)\]\s*", line)
        if title:
            current = title.group(1)
            if current not in NAMES or current in groups:
                raise ValueError(f"{source}, line {number}: no group {current}, or twice")
            groups[current] = []
        elif current is None:
            raise ValueError(f"{source}, line {number}: a name before its group")
        else:
            groups[current].append(read_back(line, f"{source}, line {number}"))
    for group, (_at, count) in NAMES.items():
        if len(groups.get(group, [])) != count:
            raise ValueError(f"{source}: {group} has {len(groups.get(group, []))} names, not {count}")
    return groups


def files_of(texts: dict) -> dict[str, str]:
    """Every file's name and content."""
    files = {f"{language}.txt": language_file(t) for language, t in texts["languages"].items()}
    files.update({f"credits_{language}.txt": credits_file(p) for language, p in texts["credits"].items()})
    files["names.txt"] = names_file(texts["names"])
    return files


def texts_of(files: dict[str, str], names: list[str]) -> dict:
    """The texts the files hold."""
    def content(name: str) -> str:
        if name not in files:
            raise ValueError(f"{name} is missing")
        return files[name]
    return {"languages": {language: parse_language(content(f"{language}.txt"), names, f"{language}.txt")
                          for language in LANGUAGES},
            "credits": {language: parse_credits(content(f"credits_{language}.txt"),
                                                f"credits_{language}.txt") for language in CREDITS},
            "names": parse_names(content("names.txt"), "names.txt")}


# --- The lists the C sources include -----------------------------------------

def literal(text: str) -> str:
    """A C string of a text's bytes."""
    out = []
    for byte in text.encode(CODE_PAGE):
        if byte == 10:
            out.append("\\n")
        elif byte in b'"\\':
            out.append("\\" + chr(byte))
        elif 32 <= byte < 127 and byte != ord("?"):
            out.append(chr(byte))
        else:                          # three digits, so that the next character cannot join; '?'
            out.append(f"\\{byte:03o}")  # too, which the preprocessor may take for a trigraph
    return '"' + "".join(out) + '"'


def includes_of(texts: dict) -> dict[str, str]:
    """The lists, by file name."""
    names = next(iter(texts["languages"].values()))
    lists = {"text_names.inc": "".join(f'[{name}] = "{name}",\n' for name in names)}
    for language, found in texts["languages"].items():
        lists[f"{language}.inc"] = "".join(f"[{name}] = {literal(text)},\n"
                                           for name, text in found.items())
    for language, pages in texts["credits"].items():
        lists[f"credits_{language}.inc"] = "".join(f"{literal(line)},\n" for page in pages for line in page)
        lists[f"credits_{language}_pages.inc"] = "".join(f"{len(page)},\n" for page in pages)
    for group, found in texts["names"].items():
        lists[f"{group}.inc"] = "".join(f"{literal(name)},\n" for name in found)
    return lists


def write_includes(texts: dict, folder: Path = INCLUDES) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in includes_of(texts).items():
        path = folder / name
        if not path.exists() or path.read_text(encoding="ascii") != content:
            path.write_text(content, encoding="ascii", newline="\n")


def prepare(rom: bytes, folder: Path = INCLUDES) -> None:
    """The cartridge's own texts written as lists, through the files' format."""
    names = text_names(TEXT_IDS.read_text(encoding="utf-8"))
    texts = read_texts(rom, names)
    if texts_of(files_of(texts), names) != texts:
        raise ValueError("the texts do not come back the same from their files")
    write_includes(texts, folder)


# --- The edited files --------------------------------------------------------

def read_files(folder: Path) -> dict[str, str]:
    return {path.name: path.read_text(encoding="utf-8-sig") for path in sorted(folder.glob("*.txt"))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=EDITED)
    parser.add_argument("--force", action="store_true", help="overwrite files already there")
    args = parser.parse_args(argv)
    rom = args.rom.read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        raise SystemExit(f"unexpected ROM: sha256 {digest}")
    texts = read_texts(rom, text_names(TEXT_IDS.read_text(encoding="utf-8")))
    args.output.mkdir(parents=True, exist_ok=True)
    for name, content in files_of(texts).items():
        path = args.output / name
        if path.exists() and not args.force:
            print(f"kept: {path}")
            continue
        path.write_text(content, encoding="utf-8", newline="\n")
        print(f"written: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
