"""Where this machine keeps the tools of the build: the compilers, the assembler, the disassembler, the emulator.

None of them is in the project. Each is looked for in three places, the first that names it winning:

1. an environment variable (``NFSU2_AGBCC``, ``NFSU2_BINUTILS``, ``NFSU2_LUVDIS``, ``NFSU2_MGBA_CORE``);
2. ``tools.json``, at the project's root, which Git ignores: ``{"agbcc": "D:/tools/agbcc_build"}``;
3. ``tools/``, at the project's root, which Git ignores too: ``tools/agbcc_build``, ``tools/luvdis`` and so on.

The assembler and the linker are also taken from devkitARM (``DEVKITARM``) or from the ``PATH`` when nothing above
names them. The standard library alone.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SETTINGS = PROJECT_ROOT / "tools.json"
INSTALLED = Path("C:/devkitPro")        # where its Windows installer puts it, while DEVKITARM says /opt/devkitpro
# tool -> its environment variable, its place under tools/
TOOLS = {
    "agbcc": ("NFSU2_AGBCC", "agbcc_build"),            # the folder of agbcc, old_agbcc and agbcc_arm
    "binutils": ("NFSU2_BINUTILS", "devkitARM/bin"),    # the folder of arm-none-eabi-as, -ld, -cpp, -objcopy
    "luvdis": ("NFSU2_LUVDIS", "luvdis"),               # the source tree of Luvdis
    "mgba_core": ("NFSU2_MGBA_CORE", "mgba_libretro.dll"),  # the emulator, for the scripts that run the game
}


def settings(path: Path = SETTINGS) -> dict[str, str]:
    """What ``tools.json`` says; nothing when there is none."""
    if not path.is_file():
        return {}
    found = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(found, dict) or any(not isinstance(place, str) for place in found.values()):
        raise ValueError(f"{path}: a JSON object of tools and their paths is expected")
    unknown = sorted(set(found) - set(TOOLS))
    if unknown:
        raise ValueError(f"{path}: no tool is called {', '.join(unknown)}; the names are {', '.join(TOOLS)}")
    return found


def place_of(tool: str, root: Path = PROJECT_ROOT) -> Path:
    """The folder or the file of a tool. It may not be there: the caller says what it needs of it."""
    variable, default = TOOLS[tool]
    named = os.environ.get(variable) or settings(root / "tools.json").get(tool)
    if named:
        return Path(named)
    here = root / "tools" / default
    if tool == "binutils" and not here.is_dir():
        kit = os.environ.get("DEVKITARM")
        for folder in [Path(kit), INSTALLED / "devkitARM"] if kit else []:
            if (folder / "bin").is_dir():
                return folder / "bin"
        on_path = shutil.which("arm-none-eabi-as")
        if on_path:
            return Path(on_path).parent
    return here


def program(folder: Path, name: str) -> Path:
    """A program of a folder, with the ending that this system gives it."""
    return folder / (f"{name}.exe" if os.name == "nt" else name)
