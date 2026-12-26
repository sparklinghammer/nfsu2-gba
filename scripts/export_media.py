"""Write every picture, sound and model that the wiki shows, from the cartridge alone.

The wiki links to files that hold parts of the game: they are never committed, so a fresh copy of the project shows
empty frames until they are written. This runs the project's exporters, each with the folder that the pages expect:

    $gbaPython scripts/export_media.py --rom $gbaRom              # everything, a few minutes
    $gbaPython scripts/export_media.py --rom $gbaRom --only music --only maps
    $gbaPython scripts/export_media.py --rom $gbaRom --list

No emulator runs. The cars and the title film are written in the colours of a race: ``race_palette`` puts them
together from the cartridge, the palette of the third city with a car's paint and its glass. The screenshots of the
running game (``experiments/``, ``output/augmented/``, ``docs/Pictures/``) are no export: they are published with the
wiki.

``--into`` writes the same folders under another root than the project's. A step that fails is named at the end, and
the others are run all the same. The standard library alone.
"""
from __future__ import annotations

import argparse
import hashlib
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
AT_ONCE = 6
CITY, PAINT = 2, 2                      # the race whose colours the cars wear: the third city, the third paint
HEADING = 2280                          # and the car's heading there, of 16384 a turn, which lights its glass
PALETTE = "output/race_palette.bin"
NATIVE = "assets/native"
# step -> its commands, run one after the other: the script and its arguments, folders from the root
CAR = ["build_car_texture.py", "--palette", PALETTE, "--output", f"{NATIVE}/car_texture"]
STEPS: dict[str, list[list[str]]] = {
    "samples": [["extract_audio_samples.py", "--output", "out/audio"]],
    **{f"music {n}": [["render_audio.py", "--module", str(n), "--output", f"out/audio/renders/module{n}.wav"]]
       for n in range(9)},
    "effects": [["find_sound_effects.py", "--output", "output"]],
    "screens": [["extract_screen_layout.py", "--scene", scene, "--render", "out/screens"] for scene in "04"],
    "screen pictures": [["export_screen_pictures.py", "--export", f"{NATIVE}/screen_pictures"]],
    "asset directory": [["extract_assets.py", "--output", f"{NATIVE}/asset_directory"]],
    "world textures": [
        ["extract_world_textures.py", "--all-pages", "--output", f"{NATIVE}/world_textures"],
        ["extract_world_textures.py", "--scene", "4", "--all-pages", "--output", f"{NATIVE}/world_textures_scene4"]],
    "tracks": [["extract_track.py", "--output", f"{NATIVE}/track"],
               ["export_scene_scenery.py", "--output", f"{NATIVE}/track"]],
    "maps": [["export_maps.py", "--output", f"{NATIVE}/maps", "--preview", f"{NATIVE}/maps/previews"]],
    "models": [
        ["extract_models.py", "--output", f"{NATIVE}/models"],
        ["extract_models.py", "--output", f"{NATIVE}/models", "--native-texture", "--texture-palette", PALETTE,
         "--rims"],
        ["export_world_objects.py", "--output", f"{NATIVE}/models"],
        ["probe_opponent_dress.py", "--export", f"{NATIVE}/models/opponents"],
        ["export_spoilers.py", "--export", f"{NATIVE}/models", "--palette", PALETTE]],
    "car textures": [[*CAR, "--all-cars"], [*CAR, "--rims", "--paints", "--decals", "--far", "--parts"]],
    "title film": [["export_title_demo.py", "--export", f"{NATIVE}/title_demo", "--palette", PALETTE]],
    "garage": [["export_garage_viewer.py", "--output", f"{NATIVE}/garage_viewer"]],
}
FOLDERS = ("assets/", "out/", "output")


def race_palette(rom: bytes, city: int = CITY, paint: int = PAINT) -> bytes:
    """The 256 colours of a race in a city, the player's car in one of the 48 paints and its glass untinted."""
    import build_car_texture as cars
    import extract_world_textures as world

    block = next(block for block in world.scene_blocks(rom) if block["scene"] == city)
    at = block["palette_at"] + world.PALETTE_BANK * world.race_bank(city)
    colours = bytearray(rom[at:at + world.PALETTE_BANK])
    shades = cars.paint_ramps(rom)[paint]["shades"]
    struct.pack_into(f"<{len(shades)}H", colours, 2 * cars.PAINT_TABLE["first_shade_entry"], *shades)
    glass = cars.tint_colours(rom, 0, HEADING, cars.sine_table(rom))
    for entry, colour in zip(cars.TINT["entries"], glass):
        struct.pack_into("<H", colours, 2 * entry, colour)
    return bytes(colours)


def command_of(line: list[str], rom: Path, root: Path) -> list[str]:
    """A command of ``STEPS`` as it is run: the cartridge added, each folder taken from the root."""
    script, *arguments = line
    return [sys.executable, str(PROJECT_ROOT / "scripts" / script), "--rom", str(rom),
            *(str(root / argument) if argument.startswith(FOLDERS) else argument for argument in arguments)]


def run_step(commands: list[list[str]]) -> str:
    """What went wrong, or nothing."""
    for command in commands:
        done = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, text=True, encoding="utf-8",
                              errors="replace")
        if done.returncode:
            said = (done.stderr or done.stdout)[-900:].strip()
            return f"{Path(command[1]).name} ended with {done.returncode}: {said}"
    return ""


def chosen(names: list[str]) -> dict[str, list[list[str]]]:
    """The steps asked for, all of them by default; ``music`` stands for its nine."""
    if not names:
        return STEPS
    steps = {step: lines for step, lines in STEPS.items() if step in names or step.split()[0] in names}
    unknown = [name for name in names if not any(name in (step, step.split()[0]) for step in STEPS)]
    if unknown:
        raise ValueError(f"no step is called {', '.join(unknown)}; see --list")
    return steps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--only", action="append", default=[], metavar="STEP", help="this step alone; may be repeated")
    parser.add_argument("--into", type=Path, default=PROJECT_ROOT, help="another root for the folders written")
    parser.add_argument("--list", action="store_true", help="name the steps, and write nothing")
    args = parser.parse_args(argv)
    if args.list:
        print("\n".join(STEPS))
        return 0
    if args.rom is None:
        parser.error("--rom is needed")
    try:
        steps = chosen(args.only)
        rom = args.rom.read_bytes()
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    if hashlib.sha256(rom).hexdigest() != ROM_SHA256:
        print("this is not the cartridge that these tools read (BNFE, revision 0)", file=sys.stderr)
        return 2
    root = args.into.resolve()
    (root / PALETTE).parent.mkdir(parents=True, exist_ok=True)
    (root / PALETTE).write_bytes(race_palette(rom))
    failed, started = [], time.time()

    def one(name: str) -> None:
        begun = time.time()
        fault = run_step([command_of(line, args.rom.resolve(), root) for line in steps[name]])
        print(f"{name}: {fault or 'written'} ({time.time() - begun:.0f} s)", flush=True)
        if fault:
            failed.append(name)

    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(one, steps))
    if root == PROJECT_ROOT:
        fault = run_step([[sys.executable, str(PROJECT_ROOT / "scripts" / "build_asset_index.py")]])
        if fault:
            print(fault)
            failed.append("asset index")
    print(f"{len(steps) - len(failed)} of {len(steps)} steps written in {time.time() - started:.0f} s"
          + (f"; failed: {', '.join(sorted(failed))}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
