"""Rebuild Need for Speed: Underground 2 (GBA) and compare it with your cartridge.

    python build.py                 rebuild the cartridge: build/nfsu2.gba, compared byte for byte
    python build.py tools           say which tools are found, and where the others are looked for
    python build.py test            run the tests
    python build.py media           write the pictures, sounds and models that the wiki shows
    python build.py site            make site/, the wiki to put online by itself, without the media
    python build.py contents        take the game's texts, pictures, tracks, models, sounds and film out, to edit them
    python build.py modified        build your own version, with what you changed in assets/ and src/data/
    python build.py augmented       build the game with its hidden contents switched on; to have them in your own
                                    version too: --base build/nfsu2_modified.gba

The cartridge is read from baserom.gba, beside this file, or from --rom. README.md says what else is needed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import tool_paths  # noqa: E402

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
MAP = ROOT / "output" / "code_map.json"
TESTS_AT_ONCE = 6
CONTENTS = ("game_text.py", "game_pictures.py", "game_tracks.py", "game_models.py", "game_sounds.py", "title_film.py")


def tools() -> bool:
    """Name each tool of the build with its place; true when none is missing."""
    compilers, binutils = tool_paths.place_of("agbcc"), tool_paths.place_of("binutils")
    needed = [("the game's compilers",
               [tool_paths.program(compilers, name) for name in ("agbcc", "old_agbcc", "agbcc_arm")]),
              ("the assembler and the linker",
               [tool_paths.program(binutils, f"arm-none-eabi-{name}")
                for name in ("as", "ld", "cpp", "nm", "objcopy")]),
              ("the disassembler, Luvdis", [tool_paths.place_of("luvdis") / "luvdis" / "analyze.py"])]
    complete = True
    for what, files in needed:
        missing = [str(file) for file in files if not file.is_file()]
        complete = complete and not missing
        print(f"{what}: {'NOT FOUND: ' + ', '.join(missing) if missing else files[0].parent}")
    return complete


def cartridge(path: Path) -> bool:
    if not path.is_file():
        print(f"no cartridge at {path}: put your own dump there, or give its path with --rom")
        return False
    if hashlib.sha256(path.read_bytes()).hexdigest() != ROM_SHA256:
        print(f"{path} is not the cartridge of this project: its SHA-256 must be {ROM_SHA256}")
        return False
    return True


def run(script: str, *arguments: str) -> int:
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *arguments], cwd=ROOT).returncode


def rebuild(rom: Path) -> int:
    print("rebuilding the cartridge; this takes a few minutes", flush=True)
    MAP.parent.mkdir(exist_ok=True)
    MAP.unlink(missing_ok=True)
    line = [sys.executable, str(ROOT / "scripts" / "map_code.py"), "--rom", str(rom), "--output", str(MAP)]
    done = subprocess.run(line, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode or not MAP.is_file():
        print(done.stderr[-3000:] or done.stdout[-3000:])
        return 1
    found = json.loads(MAP.read_text(encoding="utf-8"))
    left = found["c_sources_left_out"] + found["left_to_listings"]
    print(f"build/nfsu2.gba: SHA-256 {found['rebuild']['rebuilt_sha256']}")
    print(f"{found['c_functions']} functions from C or their authors' assembly, "
          f"{found['kept_functions']} from commented assembly")
    if left:                    # the image would be right without them: the cartridge's own bytes take their place
        print(f"NOT THE SAME: these sources do not give the cartridge's bytes: {left}")
        return 1
    print("identical to the cartridge" if found["rebuild"]["identical"] else "NOT THE SAME as the cartridge")
    return 0 if found["rebuild"]["identical"] else 1


def media(rom: Path) -> int:
    """Write what the wiki shows, then look for each file that its pages name."""
    code, report = run("export_media.py", "--rom", str(rom)), ROOT / "output" / "wiki_check.json"
    if run("build_wiki.py", "check", "--report", str(report)):
        return 1
    missing = [name for name in json.loads(report.read_text(encoding="utf-8"))["media_missing"]
               if not name.endswith("output/code_map.json")]               # a rebuild writes that one
    print(f"missing from the wiki: {', '.join(missing)}" if missing else "every picture, sound and model of the "
          "wiki is there: open wiki/index.html")
    return code or bool(missing)


def test() -> int:
    """Each test module in a process of its own."""
    def one(path: Path) -> tuple[str, int, str]:
        done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", path.name], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return path.name, done.returncode, done.stderr

    failed = 0
    with ThreadPoolExecutor(TESTS_AT_ONCE) as pool:
        for name, code, said in pool.map(one, sorted((ROOT / "tests").glob("test_*.py"))):
            failed += bool(code)
            print(f"{name}: {'FAILED' if code else 'passed'}", flush=True)
            if code:
                print(said[-2000:])
    print(f"{failed} module(s) failed" if failed else "every test passed")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="?", default="rom",
                        choices=("rom", "tools", "test", "media", "site", "contents", "modified", "augmented"))
    parser.add_argument("--rom", type=Path, default=ROOT / "baserom.gba")
    parser.add_argument("--base", type=Path, help="augmented: the image to start from, the cartridge if none is given")
    args = parser.parse_args()
    if args.base and args.what != "augmented":
        parser.error("--base goes with augmented")
    if args.what == "site":
        return run("build_site.py")
    if args.what == "tools":
        return 0 if tools() else 1
    if args.what == "test":
        return test()
    rom = args.rom.resolve()
    if not cartridge(rom):
        return 1
    if args.what == "media":
        return media(rom)
    if args.what == "contents":                         # a file already there is kept
        return max(run(script, "--rom", str(rom)) for script in CONTENTS)
    if not tools():
        print("README.md says how to install them")
        return 1
    if args.what == "rom" or not MAP.is_file():         # the two others start from the map of a rebuild
        code = rebuild(rom)
        if code or args.what == "rom":
            return code
    base = ("--base", str(args.base.resolve())) if args.base else ()
    return run(f"build_{args.what}.py", "--rom", str(rom), *base)


if __name__ == "__main__":
    sys.exit(main())
