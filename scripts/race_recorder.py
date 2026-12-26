"""A race run in an emulator and looked at once a frame the game draws: what the ``predict_*`` scripts share.

The state kept for a frame is the last one read before the frame's number changes: the one read as it changes may
be taken in the middle of the physics.

A library: ``Race(rom, state)`` is used in a ``with``; ``state(race)`` gives what a frame keeps. The emulator
writes its save beside the cartridge, so give it a copy.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure_car_forces as forces  # noqa: E402
import measure_car_physics as physics  # noqa: E402

ENTITIES, OPPONENTS, PLAYER = 0x030000FC, 0x03005954, 0x03000068
ENTITY_BYTES, ENTITY_CAR = 0xA4, 0x8C
START_LIMIT = 4000                          # video frames the race may take to start


class Race:
    def __init__(self, rom: Path, state: Callable[[Race], dict]) -> None:
        self.rom, self.state = rom, state
        self.frames: list[dict] = []
        self.kept: dict | None = None
        self.opened = False

    def __enter__(self) -> Race:
        self.core, self.runtime = physics.open_race(self.rom)
        return self

    def __exit__(self, *_unused) -> None:
        physics.close_race(self.core)

    def read(self, at: int, count: int) -> bytes:
        return self.core.read(at, count)

    def word(self, at: int) -> int:
        return struct.unpack("<I", self.read(at, 4))[0]

    def poke(self, at: int, value: float) -> None:
        import drive_career

        drive_career.poke(self.core, at, (int(value) + 2 ** 31) % 2 ** 32 - 2 ** 31)

    def cars(self) -> int:
        return self.word(OPPONENTS) + 1

    def entity_at(self, number: int) -> int:
        return self.word(ENTITIES) + ENTITY_BYTES * number

    def car_at(self, number: int) -> int:
        return self.word(self.entity_at(number) + ENTITY_CAR)

    def entity(self, number: int) -> bytes:
        return self.read(self.entity_at(number), ENTITY_BYTES)

    def car(self, number: int) -> bytes:
        return self.read(self.car_at(number), physics.CAR_BYTES)

    def run(self, stage: str, video_frames: int, keys: str = "",
            until: Callable[[dict], bool] | None = None) -> None:
        """So many video frames with these keys held, or until a drawn frame is the one wanted."""
        held = sum(1 << self.runtime.KEYS[key] for key in keys.split())
        for _ in range(video_frames):
            self.runtime.run_frames(self.core, 1, held)
            phase, race = self.word(physics.FRAME_PHASE), self.word(physics.RACE_PHASE)
            self.opened = self.opened or race != physics.RACE_RUNNING   # the menu's world is RACE_RUNNING too
            if not self.opened or race != physics.RACE_RUNNING:
                self.kept = None
                continue
            done = self.kept if self.kept and self.kept["phase"] != phase else None
            self.kept = {"stage": stage, "phase": phase, "rate": self.word(physics.FRAME_RATE),
                         "air": self.word(forces.FRAMES_IN_AIR), "player": self.word(PLAYER), **self.state(self)}
            if done:
                self.frames.append(done)
                if until and until(done):
                    return

    def start(self) -> None:
        """Up to the race's first frame."""
        for _ in range(START_LIMIT):
            if self.frames:
                return
            self.run("start", 1)
        raise RuntimeError("the race did not start")
