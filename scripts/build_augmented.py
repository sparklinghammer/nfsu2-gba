r"""Build the augmented cartridge: the game, with content it hides switched on.

The identical build (``map_code.py``) is the reference and is not touched. This one starts from the cartridge's image,
or from ``build_modified.py``'s (``--base``), and adds the features of ``augmented/features.json``:

- the C files of ``augmented/`` are compiled as the game's (agbcc, the same options) and linked at the free end of the
  cartridge (``ROOM``), where they call the game's functions by name;
- a **hook** turns one ``bl`` of a function of the game towards a new one (``times``: that many; ``offset``: the one
  at that place of the function, when it makes the same call elsewhere). The end of the cartridge is out of a ``bl``'s
  reach, so each new function that a hook names gets a short relay (``RELAY``) in the compiler's floating-point
  routines, which the game never runs (``unused_code.py``);
- two features may hook the same call: in the later one's code, in the order of the file, the game's function stands
  for the earlier one's, so that each calls the next and the last calls the game's (``called_by`` in the answer);
- a feature's code may call the functions of those that it ``needs`` and that come before it in the file;
- a function of the game is **replaced** by a new one: a relay is written over its first bytes, whoever calls it;
- a **table** entry (a word) of the game is given a new function or text, or another of the game's, once the old one has
  been checked;
- a **patch** changes bytes at an offset of a function or a table, once the bytes there have been checked.

Usage (PowerShell), from this project's root::

    $gbaPython -I scripts/build_augmented.py --rom $gbaRom                        # every feature
    $gbaPython -I scripts/build_augmented.py --rom $gbaRom --set rain=heavy
    $gbaPython -I scripts/build_augmented.py --rom $gbaRom --list

The result is ``build/nfsu2_augmented.gba`` (Git-ignored); it holds the game and must not be published. Refused: a base
of another size, or whose code is not the cartridge's; a hook whose calls are not found as many times
as said; a function to replace that is too short for a relay, or not on a word; a table's entry or a
patch over something else; two features that write in the same place; code too long for its room; an option, a value,
a name or a source not known; an output that is one of the images read.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import match_functions as match  # noqa: E402
import reached_by  # noqa: E402
import rebuild_rom as rebuild  # noqa: E402
import symbols as names_file  # noqa: E402

SOURCES = PROJECT_ROOT / "augmented"
BUILD = rebuild.BUILD / "augmented"
ROOM = (0x0878E8F0, 0x08800000)                     # zeros up to the cartridge's end
RELAYS = ("__pack_d", "__muldf3")                   # the relays go from the first of these up to the second
RELAY = struct.Struct("<HHIII")
ENTRY_KEYS = {"hooks": {"in", "call", "to"}, "tables": {"at", "entry", "old", "new"},
              "replaces": {"at", "to"}, "patches": {"at", "offset", "old", "new", "why"}}
OPTIONAL_KEYS = {"hooks": {"times", "offset"}}
FEATURE_KEYS = {"summary", "needs", "sources", "options", *ENTRY_KEYS}


def relay(target: int) -> bytes:
    """``bx pc``, then in ARM ``ldr ip, [pc]``, ``bx ip`` and the address: every register but ip is left alone."""
    return RELAY.pack(0x4778, 0x46C0, 0xE59FC000, 0xE12FFF1C, target | 1)


def thumb_bl(at: int, target: int) -> bytes:
    """A Thumb ``bl`` from an address to another."""
    distance = target - (at + 4)
    if distance % 2 or not -0x400000 <= distance < 0x400000:
        raise ValueError(f"0x{target:08X} is out of a bl's reach from 0x{at:08X}")
    return struct.pack("<HH", 0xF000 | distance >> 12 & 0x7FF, 0xF800 | distance >> 1 & 0x7FF)


def calls_in(image: bytes, start: int, end: int, target: int) -> list[int]:
    """The addresses of the ``bl`` of a range that go to a function."""
    return [at for at in range(start, end - 3, 2)
            if reached_by.thumb_call(image, at - rebuild.ROM_BASE) == target]


def read_features(text: str) -> dict[str, dict]:
    """``features.json``, each entry's keys checked."""
    features = json.loads(text)
    for name, feature in features.items():
        if strange := feature.keys() - FEATURE_KEYS:
            raise ValueError(f"{name}: {', '.join(sorted(strange))} not known")
        if strange := set(feature.get("needs", [])) - features.keys():
            raise ValueError(f"{name} needs {', '.join(sorted(strange))}, not in the list")
        for kind, keys in ENTRY_KEYS.items():
            for entry in feature.get(kind, []):
                if entry.keys() - OPTIONAL_KEYS.get(kind, set()) != keys:
                    raise ValueError(f"{name}: an entry of its {kind} has {sorted(entry)}, not {sorted(keys)}")
                if kind == "patches" and not entry["old"]:
                    raise ValueError(f"{name}: a patch at {entry['at']} gives no old bytes")
        for option, about in feature.get("options", {}).items():
            if about["default"] not in about["values"]:
                raise ValueError(f"{name}: {option} has no value {about['default']}")
    return features


def with_needs(features: dict[str, dict], names: list[str]) -> dict[str, dict]:
    """The features asked for and those they need, in the file's order."""
    if strange := set(names) - features.keys():
        raise ValueError(f"no feature {', '.join(sorted(strange))}")
    wanted, left = set(), list(names)
    while left:
        name = left.pop()
        if name not in wanted:
            wanted.add(name)
            left += features[name].get("needs", [])
    return {name: feature for name, feature in features.items() if name in wanted}


def chosen_values(features: dict[str, dict], wanted: dict[str, str]) -> dict[str, str]:
    """The value of every option of the features: the one asked for, or its default."""
    values, left = {}, dict(wanted)
    for feature in features.values():
        for option, about in feature.get("options", {}).items():
            values[option] = left.pop(option, about["default"])
            if values[option] not in about["values"]:
                raise ValueError(f"{option}: {values[option]} is none of {', '.join(about['values'])}")
    if left:
        raise ValueError(f"no option {', '.join(sorted(left))} in the features chosen")
    return values


def options_header(features: dict[str, dict], wanted: dict[str, str]) -> str:
    """``options.h``: each option's value, and the names of all its values."""
    lines, values = ["/* Written by scripts/build_augmented.py. */"], chosen_values(features, wanted)
    for feature in features.values():
        for option, about in feature.get("options", {}).items():
            value = values[option]
            define = about["define"]
            lines += [f"#define {define}_{name.upper()} {number}" for name, number in about["values"].items()]
            lines.append(f"#define {define} {define}_{value.upper()}")
    return "\n".join(lines) + "\n"


def check_names(features: dict[str, dict], known: dict) -> None:
    """The functions and tables that the features name exist, and so do their sources."""
    code = {name for name, symbol in known.items() if symbol.type != "data"}
    for name, feature in features.items():
        hooks = feature.get("hooks", [])
        strange = {h[key] for h in hooks for key in ("in", "call")} - code
        strange |= {p["at"] for p in feature.get("patches", []) + feature.get("tables", [])} - known.keys()
        strange |= {r["at"] for r in feature.get("replaces", [])} - code
        strange |= {t["old"] for t in feature.get("tables", []) if isinstance(t["old"], str)} - known.keys()
        strange |= {s for s in feature.get("sources", []) if not (SOURCES / s).is_file()}
        if strange:
            raise ValueError(f"{name}: {', '.join(sorted(strange))} not found")


def table_word(what: int | str, new: dict[str, int], known: dict) -> int:
    """What a table's entry holds: a number, or a name's address, with bit 0 set for a Thumb function."""
    if isinstance(what, int):
        return what
    if what in new:
        return new[what]
    if what not in known:
        raise ValueError(f"{what} not found")
    return known[what].address | (known[what].type == "thumb_func")


class Image:
    """The image being changed: each byte is written once, by one feature."""

    def __init__(self, data: bytes) -> None:
        self.data, self.written = bytearray(data), {}

    def write(self, at: int, content: bytes, who: str) -> None:
        for lo, (hi, other) in self.written.items():
            if at < hi and lo < at + len(content):
                raise ValueError(f"{who} and {other} both write at 0x{max(at, lo):08X}")
        self.written[at] = at + len(content), who
        self.data[at - rebuild.ROM_BASE:at - rebuild.ROM_BASE + len(content)] = content


def compiled(source: Path, known: dict, at: int) -> tuple[bytes, dict[str, int]]:
    """A new C file's code linked at an address, and its names' addresses, with bit 0 set for a function."""
    BUILD.mkdir(parents=True, exist_ok=True)
    stem = BUILD / source.stem
    preprocessed, assembly, obj = (stem.with_suffix(s) for s in (".i", ".s", ".o"))
    match._run([rebuild._tool("cpp"), "-nostdinc", "-I", match.INCLUDE, "-I", BUILD, source, "-o", preprocessed], BUILD)
    match._run([match.AGBCC, *match.flags_for(PROJECT_ROOT / "augmented" / source.name), "-o", assembly,
                preprocessed], BUILD)
    listing = assembly.read_text(encoding="ascii")
    if re.search(r"^\s*\.(?:l?comm|data|bss)\b", listing, re.M):
        raise ValueError(f"{source.name}: a variable of its own has no memory; use the game's")
    assembly.write_text(listing.replace(".section .rodata", ".text") + "\t.align\t2, 0\n",
                        encoding="ascii", newline="\n")
    match._run([rebuild._tool("as"), f"-mcpu={rebuild.CPU}", "-mthumb-interwork", "-o", obj, assembly], BUILD)
    defined, undefined = match.object_symbols(obj)
    linked = match.placed_bytes(obj, undefined, known, at)
    functions = set(re.findall(r"^\s*\.type\s+(\w+),\s*%?function", listing, re.M))
    return linked, {name: at + offset + (name in functions) for name, (offset, _size) in defined.items()}


def hooked_calls(rom: bytes, feature: str, hook: dict, known: dict, functions: list[int]) -> list[int]:
    """The addresses of the calls that a hook takes: as many as it says, or a refusal."""
    inside = known[hook["in"]].address
    following = next(at for at in functions if at > inside)
    found = calls_in(rom, inside, following, known[hook["call"]].address)
    if "offset" in hook:
        found = [at for at in found if at == inside + hook["offset"]]
    if len(found) != hook.get("times", 1):
        raise ValueError(f"{feature}: {hook['in']} calls {hook['call']} {len(found)} times, "
                         f"not {hook.get('times', 1)}")
    return found


def has_room(place: int, functions: list[int]) -> bool:
    """Whether a function may take a relay's bytes: on a word, and as long as one. ``functions``: every start."""
    return place % 4 == 0 and all(not place < other < place + RELAY.size for other in functions)


def with_chain(feature: str, calls: list[tuple[dict, list[int]]], owners: dict[int, str], new: dict[str, int],
               known: dict) -> dict:
    """The names as a feature's own code sees them: a call that an earlier feature hooks too stands for that
    feature's function, so that the later one calls the earlier one, and that one the game's."""
    below = {}
    for hook, places in calls:
        for earlier in {owners.get(at) for at in places}:
            if below.setdefault(hook["call"], earlier) != earlier:
                raise ValueError(f"{feature}: {hook['call']} is hooked by {earlier or 'nobody'} at one place and by "
                                 f"{below[hook['call']] or 'nobody'} at another")
    return {**known, **{call: dataclasses.replace(known[call], address=new[earlier] & ~1)
                        for call, earlier in below.items() if earlier}}


def build(rom: bytes, base: bytes, features: dict[str, dict], wanted: dict[str, str]) -> tuple[bytes, dict]:
    """The image with the features, and what was changed where."""
    values = chosen_values(features, wanted)
    if len(base) != len(rom):
        raise ValueError(f"the base has {len(base)} bytes, not the cartridge's {len(rom)}")
    lo, hi = (at - rebuild.ROM_BASE for at in reached_by.CODE)
    if base[lo:hi] != rom[lo:hi]:
        raise ValueError("the base's code is not the cartridge's")
    start, end = (at - rebuild.ROM_BASE for at in ROOM)
    if any(base[start:end]):
        raise ValueError(f"the end of the cartridge, from 0x{ROOM[0]:08X}, is not free")
    known = {s.name: s for s in names_file.read_symbols()}
    check_names(features, known)
    functions = sorted(s.address for s in known.values() if s.type != "data")
    BUILD.mkdir(parents=True, exist_ok=True)
    (BUILD / "options.h").write_text(options_header(features, wanted), encoding="ascii", newline="\n")
    image, at, new, sources, hooks, owners, made = Image(base), ROOM[0], {}, {}, {}, {}, {}
    for name, feature in features.items():
        hooks[name] = [(hook, hooked_calls(rom, name, hook, known, functions)) for hook in feature.get("hooks", [])]
        names = with_chain(name, hooks[name], owners, new, known)
        for needed in feature.get("needs", []):
            names |= made.get(needed, {})
        own, mine, made[name] = set(), set(), {}
        for source in feature.get("sources", []):
            if source in sources:
                raise ValueError(f"{name}: {source} is another feature's")
            code, places = compiled(SOURCES / source, names, at)
            # a feature's later source may name what its earlier ones define
            made[name] |= {one: names_file.Symbol(place & ~1, one, "thumb_func" if place & 1 else "data", "", "")
                           for one, place in places.items() if one not in known}
            names |= made[name]
            if at + len(code) > ROOM[1]:
                raise ValueError(f"{source}: the end of the cartridge is full")
            image.write(at, code, name)
            new |= places
            own |= places.keys()
            sources[source] = {"at": f"0x{at:08X}", "bytes": len(code)}
            at += -(-len(code) // 16) * 16
        for hook, places in hooks[name]:
            if hook["to"] not in own:
                raise ValueError(f"{name}: no source of its defines {hook['to']}")
            if taken := set(places) & mine:
                raise ValueError(f"{name}: two of its hooks take the call at 0x{min(taken):08X}")
            mine.update(places)
            owners.update(dict.fromkeys(places, hook["to"]))
    relay_at, last = (known[name].address for name in RELAYS)
    relays, changes = {}, []
    for name, feature in features.items():
        for hook, places in hooks[name]:
            last_ones = [at_call for at_call in places if owners[at_call] == hook["to"]]
            changes += [{"feature": name, "at": f"0x{at_call:08X}", **hook,
                         **({} if at_call in last_ones else {"called_by": owners[at_call]})} for at_call in places]
            if last_ones and hook["to"] not in relays:
                relay_at = -(-relay_at // 4) * 4
                if relay_at + RELAY.size > last:
                    raise ValueError("no room left for the relays")
                image.write(relay_at, relay(new[hook["to"]]), name)
                relays[hook["to"]] = relay_at
                relay_at += RELAY.size
            for at_call in last_ones:
                image.write(at_call, thumb_bl(at_call, relays[hook["to"]]), name)
        for entry in feature.get("replaces", []):
            if entry["to"] not in new:
                raise ValueError(f"{name}: no source of its defines {entry['to']}")
            place = known[entry["at"]].address
            if not has_room(place, functions):
                raise ValueError(f"{name}: no room for a relay at {entry['at']}, 0x{place:08X}")
            image.write(place, relay(new[entry["to"]]), name)
            changes.append({"feature": name, "address": f"0x{place:08X}", **entry})
        for entry in feature.get("tables", []):
            place = known[entry["at"]].address + 4 * entry["entry"]
            old, there = table_word(entry["old"], {}, known), image.data[place - rebuild.ROM_BASE:][:4]
            if there != old.to_bytes(4, "little"):
                raise ValueError(f"{name}: {there[::-1].hex()} at 0x{place:08X}, not {entry['old']}")
            image.write(place, table_word(entry["new"], new, known).to_bytes(4, "little"), name)
            changes.append({"feature": name, "address": f"0x{place:08X}", **entry})
        for patch in feature.get("patches", []):
            place = known[patch["at"]].address + patch["offset"]
            old, fresh = bytes.fromhex(patch["old"]), bytes.fromhex(patch["new"])
            there = bytes(image.data[place - rebuild.ROM_BASE:][:len(old)])
            if there != old or len(old) != len(fresh):
                raise ValueError(f"{name}: {there.hex()} at 0x{place:08X}, not {patch['old']}")
            image.write(place, fresh, name)
            changes.append({"feature": name, "address": f"0x{place:08X}", **patch})
    return bytes(image.data), {"features": list(features), "options": values, "sources": sources, "changes": changes,
                               "relays": {name: f"0x{place:08X}" for name, place in relays.items()},
                               "room_left": ROOM[1] - at, "sha256": hashlib.sha256(image.data).hexdigest()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rom", required=True, type=Path)
    parser.add_argument("--base", type=Path, help="another image to start from (build_modified.py's)")
    parser.add_argument("--feature", action="append",
                        help="this feature and those it needs (default: all); again for others")
    parser.add_argument("--set", action="append", default=[], metavar="OPTION=VALUE")
    parser.add_argument("--list", action="store_true", help="the features and their options, and nothing built")
    parser.add_argument("--output", type=Path, default=rebuild.BUILD / "nfsu2_augmented.gba")
    parser.add_argument("--sources", type=Path, default=SOURCES, help="another folder than augmented/, for a trial")
    parser.add_argument("--work", type=Path, default=BUILD, help="where to compile; builds at once need one each")
    args = parser.parse_args(argv)
    globals().update(SOURCES=args.sources.resolve(), BUILD=args.work.resolve())
    try:
        features = read_features((SOURCES / "features.json").read_text(encoding="utf-8"))
        if args.list:
            for name, feature in features.items():
                print(f"{name}: {feature['summary']}")
                for option, about in feature.get("options", {}).items():
                    print(f"    {option}={'|'.join(about['values'])} (default {about['default']}): {about['what']}")
            return 0
        chosen = with_needs(features, args.feature or list(features))
        if any("=" not in one for one in args.set):
            raise ValueError("--set takes OPTION=VALUE")
        if args.output.resolve() in {read.resolve() for read in (args.rom, args.base) if read}:
            raise ValueError(f"{args.output} is one of the images read")
        rom = rebuild._read_rom(args.rom)
        data, told = build(rom, args.base.read_bytes() if args.base else rom, chosen,
                           dict(one.split("=", 1) for one in args.set))
    except (OSError, ValueError) as fault:
        raise SystemExit(f"not built: {fault}") from None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(data)
    print(json.dumps({"image": str(args.output), **told}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
