r"""Write the map of the named RAM: every global of ``ghidra/symbols.csv``
in IWRAM or EWRAM, with the C that declares it.

``docs/NFSU2_ENGINE.md`` section 3 listed nineteen IWRAM globals by hand
and called a score of others unnamed after they had been named. This
regenerates the full list from the two places that hold it:

- ``ghidra/symbols.csv``: the address, the name, the confidence and the
  evidence of each data symbol between ``0x02000000`` and ``0x04000000``;
- the C: every ``extern`` declaration of the name in ``src/`` and
  ``include/``, its type (one name can be declared with several types,
  one per view of the structure) and its comment, and how many files
  declare it.

The room a name has is the distance to the next named address, which is
an upper bound, not a size: a name with nothing after it may be shorter.
The renderer's ARM code is copied to ``0x03000304`` (``0x5200`` bytes,
docs/NFSU2_IWRAM_CODE.md); that range is shown as code, not as a gap.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/ram_map.py                 # print the summary
    $gbaPython -I scripts/ram_map.py --write         # also write docs/NFSU2_RAM_MAP.md
    $gbaPython -I scripts/ram_map.py --check         # fail when the page is stale

Below the names, the page lists the fields of the structures the game keeps
behind pointers (``STRUCTURES``), read from the headers: each field's comment
opens with its offset (``+0x04A: ...``). A structure that is absent, or whose
offsets go backwards, is refused.

The ROM is not read.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = Path("docs/NFSU2_RAM_MAP.md")
EWRAM = (0x02000000, 0x02040000)
IWRAM = (0x03000000, 0x03008000)
RENDERER = (0x03000304, 0x03005504)
EXTERN = re.compile(r"^extern\s+(?:const\s+)?(?:volatile\s+)?([^;()]*?)\s*\b([A-Za-z_]\w*)\s*((?:\[[^\]]*\])*)\s*;"
                    r"[ \t]*(?:/\*\s*((?s:.*?))\s*\*/)?", re.M)


# the structures the page lists: (header, name, what points to it)
STRUCTURES = (
    ("global.h", "Context", "`gContext`: the profile, the career, the settings and the race being built"),
    ("world.h", "World", "`gShownScreen`: the scene shown and the track's tables"),
    ("entity.h", "Entity", "`World.entities`: the cars, the traffic and the objects"),
    ("car_state.h", "CarState", "`Entity.car`: a car's engine, wheels, laps and parts"),
)
FIELD = re.compile(r"^ {4,8}(?! )([^\n/;{}]*?)(\w+)((?:\[[^\]]*\])*)(:\d+)?;[ \t]*"
                   r"(?:/\*\s*((?s:.*?))\s*\*/)?", re.M)
OFFSET = re.compile(r"\+0x([0-9A-Fa-f]+)(?:, (bits? [0-9-]+))?[^:]*?(?::\s*(.*))?$", re.S)


def layout(text: str, name: str) -> list[dict]:
    """The fields of a structure that say their offset; refuses an absent structure or
    offsets that go backwards. Fields of a union's other views share an offset."""
    found = re.search(rf"^struct {name}\n\{{\n(.*?)^\}}", text, re.M | re.S)
    if not found:
        raise ValueError(f"struct {name} is not declared")
    rows: list[dict] = []
    for m in FIELD.finditer(found.group(1)):
        comment = re.sub(r"\s+", " ", m.group(5) or "").strip()
        at = OFFSET.match(comment)
        if not at or m.group(2).startswith("unknown"):
            continue
        offset = int(at.group(1), 16)
        if rows and offset < rows[-1]["offset"]:
            raise ValueError(f"struct {name}: {m.group(2)} at {offset:#x} comes after {rows[-1]['offset']:#x}")
        rows.append({"offset": offset, "bits": at.group(2) or "", "name": m.group(2),
                     "type": (re.sub(r"\s+", " ", m.group(1)).strip() + m.group(3)),
                     "comment": (at.group(3) or "").strip()})
    if not rows:
        raise ValueError(f"struct {name}: no field says its offset")
    return rows


def layouts(root: Path) -> list[dict]:
    """The fields of each structure of ``STRUCTURES``."""
    out = []
    for header, name, role in STRUCTURES:
        text = (root / "include" / header).read_text(encoding="utf-8")
        out.append({"name": name, "header": header, "role": role, "rows": layout(text, name)})
    return out


def symbols(root: Path) -> list[dict]:
    """The data symbols in RAM, one per address; refuses a malformed or doubly named row."""
    out: dict[int, dict] = {}
    with open(root / "ghidra" / "symbols.csv", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            text = row.get("address") or ""
            if not re.fullmatch(r"0x[0-9A-Fa-f]{8}", text):
                raise ValueError(f"symbols.csv: address {text!r} is not 0x and eight digits")
            address = int(text, 16)
            if not (EWRAM[0] <= address < EWRAM[1] or IWRAM[0] <= address < IWRAM[1]):
                continue
            if row.get("type") != "data":
                continue
            name = row.get("name") or ""
            if not re.fullmatch(r"[A-Za-z_]\w*", name):
                raise ValueError(f"symbols.csv: 0x{address:08X} has no usable name ({name!r})")
            known = out.get(address)
            if known and known["name"] != name:
                raise ValueError(f"symbols.csv: 0x{address:08X} is both {known['name']} and {name}")
            out.setdefault(address, {"address": address, "name": name,
                                     "confidence": row.get("confidence") or "",
                                     "evidence": row.get("evidence") or ""})
    return [out[a] for a in sorted(out)]


def declarations(root: Path) -> dict[str, dict]:
    """Each name's C types, comments and declaring files."""
    found: dict[str, dict] = defaultdict(lambda: {"types": defaultdict(int), "comments": [], "files": set()})
    for folder, pattern in (("src", "*.c"), ("src", "*.h"), ("include", "*.h")):
        base = root / folder
        if not base.is_dir():
            continue
        for path in sorted(base.rglob(pattern)):
            text = path.read_text(encoding="utf-8", errors="replace")
            for m in EXTERN.finditer(text):
                kind = re.sub(r"\s+", " ", m.group(1)).strip()
                stars = ""
                while kind.endswith("*"):
                    stars += "*"
                    kind = kind[:-1].rstrip()
                entry = found[m.group(2)]
                entry["types"][f"{kind} {stars}".rstrip() + m.group(3)] += 1
                entry["files"].add(path.relative_to(root).as_posix())
                # a comment wrapped onto lines of its own reads as one line
                comment = re.sub(r"\s+", " ", m.group(4) or "").strip()
                if comment and comment not in entry["comments"]:
                    entry["comments"].append(comment)
    return found


def region(address: int) -> str:
    if EWRAM[0] <= address < EWRAM[1]:
        return "EWRAM"
    return "IWRAM"


def build(root: Path) -> dict:
    """Every named RAM global with its room and its C, and the unnamed ranges between them."""
    syms = symbols(root)
    decl = declarations(root)
    rows = []
    for k, sym in enumerate(syms):
        nxt = syms[k + 1]["address"] if k + 1 < len(syms) else None
        if nxt is not None and region(nxt) != region(sym["address"]):
            nxt = None
        if nxt is not None and sym["address"] < RENDERER[0] <= nxt:
            nxt = RENDERER[0]
        d = decl.get(sym["name"])
        rows.append({**sym, "region": region(sym["address"]),
                     "room": None if nxt is None else nxt - sym["address"],
                     "types": sorted(d["types"], key=lambda t: (-d["types"][t], t)) if d else [],
                     "comments": d["comments"] if d else [],
                     "files": len(d["files"]) if d else 0})
    return {"rows": rows,
            "iwram": sum(1 for r in rows if r["region"] == "IWRAM"),
            "ewram": sum(1 for r in rows if r["region"] == "EWRAM"),
            "undeclared": [r["name"] for r in rows if not r["files"]]}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_layouts(found: list[dict]) -> str:
    lines = ["## The structures behind the pointers", "",
             "From the headers of `include/`; a field not understood yet (`unknown_...`) is",
             "left out, and so is a field whose comment gives no offset.", ""]
    for s in found:
        lines += [f"### `struct {s['name']}`", "", f"{s['role']} (`include/{s['header']}`).", "",
                  "| Offset | Field | Type | Meaning |", "|---|---|---|---|"]
        for r in s["rows"]:
            place = f"`+0x{r['offset']:03X}`" + (f", {r['bits']}" if r["bits"] else "")
            lines.append(f"| {place} | `{r['name']}` | `{_cell(r['type'])}` | {_cell(r['comment'])} |")
        lines.append("")
    return "\n".join(lines)


def render(found: dict) -> str:
    lines = [
        "# NFSU2 (GBA): the named RAM",
        "",
        "Generated by `scripts/ram_map.py` from `ghidra/symbols.csv` and the",
        "`extern` declarations of `src/` and `include/`; do not edit by hand.",
        "Rerun it with `--write` after naming a global.",
        "",
        f"{found['iwram']} names in IWRAM, {found['ewram']} in EWRAM. The game keeps",
        "its large blocks in EWRAM behind IWRAM pointers (`gContext`, the",
        "allocator's blocks), so EWRAM is described by the structures those",
        "pointers point to, not by names. **Room** is the distance to the next",
        "name: an upper bound on the size, not a size. The renderer's ARM code",
        "occupies `0x03000304`..`0x03005504` ([IWRAM code](NFSU2_IWRAM_CODE.md)).",
        "",
        "| Address | Name | Room | C type (declarations) | Comment | Confidence |",
        "|---|---|---:|---|---|---|",
    ]
    for r in found["rows"]:
        room = "" if r["room"] is None else f"{r['room']:#x}"
        types = "; ".join(f"`{t}`" for t in r["types"][:3]) + (" …" if len(r["types"]) > 3 else "")
        types += f" ({r['files']})" if r["files"] else "not declared in C"
        comment = r["comments"][0] if r["comments"] else r["evidence"].split(":", 1)[-1].strip()
        lines.append(f"| `0x{r['address']:08X}` | `{r['name']}` | {room} | {_cell(types)} | "
                     f"{_cell(comment)} | {r['confidence']} |")
    lines += ["", f"Names no C file declares: {len(found['undeclared'])}"
              + (" (" + ", ".join(f"`{n}`" for n in found["undeclared"]) + ")." if found["undeclared"] else "."),
              ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--write", action="store_true", help=f"write {PAGE.as_posix()}")
    parser.add_argument("--check", action="store_true", help="fail when the page differs")
    args = parser.parse_args(argv)
    found = build(args.root)
    page = render(found) + "\n" + render_layouts(layouts(args.root))
    print(f"{found['iwram']} IWRAM and {found['ewram']} EWRAM names; "
          f"{len(found['undeclared'])} not declared in C")
    target = args.root / PAGE
    if args.write:
        target.write_text(page, encoding="utf-8", newline="\n")
        print(f"written: {PAGE.as_posix()}")
    if args.check:
        if not target.is_file() or target.read_text(encoding="utf-8") != page:
            print(f"stale: {PAGE.as_posix()}; rerun with --write")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
