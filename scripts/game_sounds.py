r"""Take the game's music and sounds out as text and WAV files, and make from them what the
sources include.

They are the game's and are not published, so ``src/data/sounds.s`` has only what holds
them. This script reads the cartridge and writes three kinds of files; the cartridge's own
give its bytes back (``prepare``), and ``scripts/build_modified.py`` builds with those of
``assets/sounds/`` instead.

**``music_0.txt`` to ``music_8.txt``**, the nine pieces, as a tracker shows them. First the
settings: ``tempo`` and ``speed`` (a row lasts speed x 2.5 / tempo seconds), ``mode`` (how
the notes are pitched: 0 for all), ``instruments`` (those the piece loads), ``order`` (the
patterns in the order they are played). Then each pattern, a line a row and three cells a
channel:

- the note: ``C-4:24`` is a C played by instrument 24, ``===`` ends the note before it.
  They go from C#0 to B-7, the cartridge's from A#2 to E-5, and are numbered as FastTracker's
  (XM files): 49 is C-4. A note and its instrument go together;
- the volume: ``v01`` is silence and ``v65`` the loudest; ``v00`` changes nothing;
- the effect and its number, three digits as in a tracker: ``10F``. 1 and 2 slide the pitch
  up and down, 3 slides to the note, 4 is a vibrato, A slides the volume; ``000`` is none.

``.`` is a cell where nothing happens. The first row has all three, as the cartridge's do:
what is kept is how many rows each lasts.

**``instrument_01.wav``** and so on, with ``instruments.csv``: the volume a note starts at
(0 to 64), the pitch (semitones, and 128ths of a semitone), and the loop. The WAV's rate is
that of its C-4 and is not read back. **``effect_01.wav``** and so on, with ``effects.csv``:
the loop's start, and ``loop_end``, which the driver counts from that start and not from the
sound's: it is the loop's length, 0 for none (``specs/NFSU2_AUDIO.md``, section 85). Here
the WAV's rate is the sound's. Both are mono; 16 bits are cut to 8. An instrument or an
effect without a file is empty. ``probe_sample_mix.py`` compares the WAV files with what the
game mixes.

A piece keeps to its place, which its patterns fill; the instruments share theirs, and so
do the effects.

Usage, from the project root (``$gbaPython``):

    $gbaPython -I scripts/game_sounds.py --rom $gbaRom [--output assets/sounds] [--force]

A file already there is kept, with its changes, unless ``--force`` is given.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import re
import shutil
import struct
import sys
import wave
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LISTS = PROJECT_ROOT / "build" / "sounds"
EDITED = PROJECT_ROOT / "assets" / "sounds"
STAMP = "made_from.txt"
ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"

EFFECTS = 0x210                                   # the count, the records, the sounds
EFFECT_RECORD = struct.Struct("<IIHHHHIBxxx")
MUSIC = (0x3A2C8, 0x3B524, 0x3BE94, 0x3C614, 0x3D79C, 0x3EAF0, 0x401BC, 0x40D18, 0x42AE4)
INSTRUMENTS = 0x431FC                             # 256 records, then the sounds
INSTRUMENT_RECORD = struct.Struct("<6H")
INSTRUMENT_ROOM = 3072
INSTRUMENT_COUNT = 90
END = 0xFBE74
FULL_VOLUME = 64

# A piece: its fixed words, two lists and the patterns' places, then the patterns.
MAGIC = b"GBAMOD30"
AT_CHANNELS, AT_ORDERS, AT_INSTRUMENTS, AT_PATTERNS, AT_ORDER = 0x28, 0x34, 0x38, 0x138, 0x14C
AT_PLACES, HEADER = 0x250, 0x650
ROWS = 64
LIST_END = 0xFF
CHANNELS_MOST = 8

REST = (0xFF, 0x80)
HIGH_BIT = 0x80                                   # of a note's instrument: one semitone up
KEYS = ("C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-")
RATE = 10512                                      # the mixer's
STEP_C4 = 4318                                    # instrument 24's at C-4, whose pitch is 39 eighths
LAST_NOTE = 96
WIDTHS = (3, 2, 3)                                # the bytes of a note, a volume and an effect


class Piece(NamedTuple):
    channels: int
    mode: int
    tempo: int
    speed: int
    instruments: list[int]
    order: list[int]
    patterns: list[list[tuple]]                   # a channel's three tracks: (rows, values...) each


class Sound(NamedTuple):
    samples: bytes                                # as the cartridge's: signed
    rate: int


# --- Pieces: the cartridge's bytes ---------------------------------------------------

def read_track(content: bytes, width: int, where: str) -> list[tuple]:
    """Entries of so many bytes, a zero after the last; the first byte is the rows one lasts."""
    entries = [tuple(content[k:k + width]) for k in range(0, len(content) - 1, width)]
    if content[-1:] != b"\0" or (len(content) - 1) % width or sum(e[0] for e in entries) != ROWS \
            or any(e[0] == 0 for e in entries):
        raise ValueError(f"{where}: a track does not fill the {ROWS} rows")
    return entries


def read_piece(rom: bytes, start: int, end: int, where: str) -> Piece:
    if rom[start:start + 8] != MAGIC:
        raise ValueError(f"{where}: this is not a piece of music")
    channels, = struct.unpack_from("<I", rom, start + AT_CHANNELS)
    orders, = struct.unpack_from("<I", rom, start + AT_ORDERS)
    count, rows, mode, tempo, speed = struct.unpack_from("<5I", rom, start + AT_PATTERNS)
    if rows != ROWS or not 1 <= channels <= CHANNELS_MOST or not 1 <= count <= 256 or orders >= AT_PLACES - AT_ORDER:
        raise ValueError(f"{where}: its header has {channels} channels, {count} patterns of {rows} rows")
    instruments: list[int] = []
    for value in rom[start + AT_INSTRUMENTS + 1:start + AT_PATTERNS]:
        if value == 0 or instruments and value < instruments[-1]:
            break
        instruments.append(value)
    at, patterns = start + HEADER, []
    for number in range(count):
        tracks: list[tuple] = []
        for _ in range(channels):
            if at + 20 > end:
                raise ValueError(f"{where}: pattern {number} is cut short")
            ends = struct.unpack_from("<5I", rom, at)
            at += 20
            notes, second, volumes, effects, filled = (rom[at + a:at + b] for a, b in zip((0, *ends), ends))
            if second or list(ends) != sorted(ends) or at + ends[4] > end:
                raise ValueError(f"{where}: pattern {number} has tracks in no known form")
            tracks.append(tuple(read_track(part, width, f"{where}, pattern {number}")
                                for part, width in zip((notes, volumes, effects), WIDTHS)))
            at += ends[4]
        patterns.append(tracks)
    return Piece(channels, mode, tempo, speed, instruments,
                 list(rom[start + AT_ORDER:start + AT_ORDER + orders]), patterns)


def write_piece(piece: Piece, lists: bytearray) -> bytes:
    """A piece's bytes. ``lists``: the two lists' memory, which the authors' tool did not
    clear from a piece to the next; what the piece before left after its own comes back."""
    instruments = bytes([0, *piece.instruments])
    order = bytes([*piece.order, LIST_END])
    lists[:len(instruments)] = instruments
    at = AT_PATTERNS - AT_INSTRUMENTS
    lists[at:at + len(order)] = order
    body, places = bytearray(), []
    for tracks in piece.patterns:
        places.append(len(body))
        for notes, volumes, effects in tracks:
            parts = [b"".join(map(bytes, track)) + b"\0" for track in (notes, volumes, effects)]
            ends = [len(parts[0]), len(parts[0]), len(parts[0]) + len(parts[1]), sum(map(len, parts))]
            fill = b"PAD"[:-ends[3] % 4]
            body += struct.pack("<5I", *ends, ends[3] + len(fill)) + b"".join(parts) + fill
    head = bytearray(HEADER)
    head[:8] = MAGIC
    struct.pack_into("<I", head, AT_CHANNELS, piece.channels)
    struct.pack_into("<I", head, AT_ORDERS, len(piece.order))
    head[AT_INSTRUMENTS:AT_PATTERNS] = lists[:at]
    struct.pack_into("<5I", head, AT_PATTERNS, len(piece.patterns), ROWS, piece.mode, piece.tempo, piece.speed)
    head[AT_ORDER:AT_PLACES] = lists[at:]
    struct.pack_into(f"<{len(places) - 1}I", head, AT_PLACES, *places[1:])
    return bytes(head + body)


def empty_lists() -> bytearray:
    return bytearray(AT_PATTERNS - AT_INSTRUMENTS + AT_PLACES - AT_ORDER)


# --- Pieces: the text files ----------------------------------------------------------

def note_text(tag: int, value: int) -> str:
    if (tag, value) == REST:
        return "==="
    octave, key = divmod(2 * tag + (value >> 7) - 1, 12)
    return f"{KEYS[key]}{octave}:{value & ~HIGH_BIT:02}"


def cells_of(text: str, k: int) -> tuple[int, ...]:
    """The bytes a cell stands for: k is 0 for a note, 1 for a volume, 2 for an effect."""
    if k == 0:
        if text == "===":
            return REST
        found = re.fullmatch(r"([A-G][-#])(\d+):(\d+)", text)
        if found and found.group(1) in KEYS:
            number = 1 + KEYS.index(found.group(1)) + 12 * int(found.group(2))
            tag, instrument = number >> 1, int(found.group(3))
            if 1 < number <= LAST_NOTE and 0 < instrument <= INSTRUMENT_COUNT:
                return tag, instrument | (number & 1) * HIGH_BIT
    elif k == 1:
        if re.fullmatch(r"v\d+", text) and int(text[1:]) <= FULL_VOLUME + 1:
            return (int(text[1:]),)
    elif re.fullmatch(r"[0-9A-F]{3}", text):
        return int(text[0], 16), int(text[1:], 16)
    raise ValueError(f"'{text}' is not {('a note', 'a volume', 'an effect')[k]}")


def write_text(piece: Piece, number: int) -> str:
    shown: tuple[Callable[..., str], ...] = (note_text, lambda value: f"v{value:02}",
                                             lambda tag, value: f"{tag:X}{value:02X}")
    lines = [f"# Piece {number}. scripts/game_sounds.py says how to read and change it.",
             f"channels {piece.channels}", f"tempo {piece.tempo}", f"speed {piece.speed}", f"mode {piece.mode}",
             "instruments " + " ".join(map(str, piece.instruments)), "order " + " ".join(map(str, piece.order))]
    for pattern, tracks in enumerate(piece.patterns):
        lines += ["", f"pattern {pattern}"]
        rows = [[["."] * 3 for _ in range(piece.channels)] for _ in range(ROWS)]
        for channel, three in enumerate(tracks):
            for k, track in enumerate(three):
                row = 0
                for length, *values in track:
                    rows[row][channel][k] = shown[k](*values)
                    row += length
        lines += [f"{row:2} | " + " | ".join(f"{note:7}{volume:4}{effect:3}" for note, volume, effect in cells).rstrip()
                  for row, cells in enumerate(rows)]
    return "\n".join(lines) + "\n"


def read_text(text: str, where: str) -> Piece:
    settings: dict[str, list[int]] = {}
    patterns: list[list[list[list[str]]]] = []
    for number, line in enumerate(text.splitlines(), 1):
        here = f"{where}, line {number}"
        if not line.strip() or line.startswith("#"):
            continue
        word, *cells = ["row"] if re.match(r"\s*\d+ \|", line) else line.split()
        try:
            if word == "row":
                row, *channels = line.split("|")
                if not patterns or int(row) != len(patterns[-1]):
                    raise ValueError(f"row {int(row)} is not in its place")
                patterns[-1].append([channel.split() for channel in channels])
                if len(channels) != settings["channels"][0] or any(len(cell) != 3 for cell in patterns[-1][-1]):
                    raise ValueError(f"a row has three cells for each of the {settings['channels'][0]} channels")
            elif word == "pattern":
                if cells != [str(len(patterns))]:
                    raise ValueError(f"this should be pattern {len(patterns)}")
                patterns.append([])
            elif word in ("channels", "tempo", "speed", "mode", "instruments", "order") and cells:
                settings[word] = [int(cell) for cell in cells]
            else:
                raise ValueError(f"'{line.strip()}' is not known")
        except KeyError:
            raise ValueError(f"{here}: the channels must come before the patterns") from None
        except ValueError as fault:
            raise ValueError(f"{here}: {fault}") from None
    return piece_of(settings, patterns, where)


def piece_of(settings: dict[str, list[int]], patterns: list[list[list[list[str]]]], where: str) -> Piece:
    missing = [name for name in ("channels", "tempo", "speed", "mode", "instruments", "order") if name not in settings]
    if missing or not patterns:
        raise ValueError(f"{where}: there is no {missing[0] if missing else 'pattern'}")
    channels, tempo, speed, mode = (settings[name][0] for name in ("channels", "tempo", "speed", "mode"))
    if not (1 <= channels <= CHANNELS_MOST and 32 <= tempo <= 255 and 1 <= speed <= 31 and mode in (0, 1)):
        raise ValueError(f"{where}: 1 to {CHANNELS_MOST} channels, a tempo of 32 to 255, a speed of 1 to 31, mode 0 or 1")
    if not all(0 < value <= INSTRUMENT_COUNT for value in settings["instruments"]) \
            or settings["instruments"] != sorted(settings["instruments"]):
        raise ValueError(f"{where}: the instruments are 1 to {INSTRUMENT_COUNT}, in order")
    if not all(0 <= value < len(patterns) for value in settings["order"]) or len(settings["order"]) > 255:
        raise ValueError(f"{where}: the order names a pattern that is not there")
    made = []
    for number, rows in enumerate(patterns):
        if len(rows) != ROWS:
            raise ValueError(f"{where}, pattern {number}: {len(rows)} rows, not {ROWS}")
        tracks = []
        for channel in range(channels):
            three = []
            for k in range(3):
                starts = [row for row in range(ROWS) if rows[row][channel][k] != "."]
                if starts[:1] != [0]:
                    raise ValueError(f"{where}, pattern {number}: row 0 has an empty cell in channel {channel}")
                try:
                    three.append([(after - row, *cells_of(rows[row][channel][k], k))
                                  for row, after in zip(starts, [*starts[1:], ROWS])])
                except ValueError as fault:
                    raise ValueError(f"{where}, pattern {number}, channel {channel}: {fault}") from None
            tracks.append(tuple(three))
        made.append(tracks)
    used = {value & ~HIGH_BIT for tracks in made for notes, _v, _e in tracks for _rows, _tag, value in notes} - {0}
    if used - set(settings["instruments"]):
        raise ValueError(f"{where}: instrument {min(used - set(settings['instruments']))} is played and not loaded")
    return Piece(channels, mode, tempo, speed, settings["instruments"], settings["order"], made)


# --- The sounds ----------------------------------------------------------------------

def turned(samples: bytes) -> bytes:
    """Between the cartridge's signed samples and a WAV file's, which are not."""
    return samples.translate(bytes(value ^ 0x80 for value in range(256)))


def write_wav(sound: Sound) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(1)
        out.setframerate(sound.rate)
        out.writeframes(turned(sound.samples))
    return stream.getvalue()


def read_wav(content: bytes, where: str) -> Sound:
    try:
        with wave.open(io.BytesIO(content), "rb") as source:
            channels, width, rate = source.getnchannels(), source.getsampwidth(), source.getframerate()
            frames = source.readframes(source.getnframes())
    except (wave.Error, EOFError) as fault:
        raise ValueError(f"{where}: this WAV file cannot be read ({fault})") from None
    if channels != 1 or width not in (1, 2):
        raise ValueError(f"{where}: a sound is mono, of 8 or 16 bits, not {channels} channels of {8 * width}")
    return Sound(turned(frames) if width == 1 else frames[1::2], rate)


def rate_of(semitones: int, fine: int) -> int:
    """The rate an instrument's C-4 plays its samples at."""
    return round(RATE * STEP_C4 / 4096 * 2 ** ((8 * semitones + fine / 16 - 39) / 96))


def read_sounds(rom: bytes) -> tuple[dict[str, Sound], dict[str, list[dict[str, int]]]]:
    """The sounds by file name, and the rows of the two tables."""
    sounds: dict[str, Sound] = {}
    count, = struct.unpack_from("<I", rom, EFFECTS)
    data, at, effects = EFFECTS + 4 + EFFECT_RECORD.size * count, 0, []
    for number in range(count):
        offset, length, zero, volume, start, end, rate, packed = EFFECT_RECORD.unpack_from(
            rom, EFFECTS + 4 + EFFECT_RECORD.size * number)
        if (offset, zero, volume, packed) != (at, 0, FULL_VOLUME, 0):
            raise ValueError(f"effect {number}: its record does not follow the one before it")
        sounds[f"effect_{number:02}.wav"] = Sound(rom[data + at:data + at + length], rate)
        effects.append({"number": number, "loop_start": start, "loop_end": end})
        at += length
    if (data + at + 3) // 4 * 4 != MUSIC[0]:
        raise ValueError("the effects do not end where the music starts")
    at, instruments = INSTRUMENTS + INSTRUMENT_ROOM, []
    for number in range(1, INSTRUMENT_COUNT + 1):
        length, fine, volume, start, loop, semitones = INSTRUMENT_RECORD.unpack_from(
            rom, INSTRUMENTS + INSTRUMENT_RECORD.size * (number - 1))
        if length:
            sounds[f"instrument_{number:02}.wav"] = Sound(rom[at:at + length], rate_of(semitones, fine))
        instruments.append({"number": number, "volume": volume, "semitones": semitones, "fine": fine,
                            "loop_start": start, "loop_length": loop})
        at += length
    if at != END:
        raise ValueError("the instruments do not end where the code starts")
    return sounds, {"effects.csv": effects, "instruments.csv": instruments}


def write_table(rows: list[dict[str, int]]) -> str:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def read_table(text: str, where: str, columns: list[str], numbers: range) -> list[dict[str, int]]:
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or list(rows[0]) != columns:
        raise ValueError(f"{where}: its columns are {', '.join(columns)}")
    try:
        made = [{name: int(row[name]) for name in columns} for row in rows]
    except (TypeError, ValueError):
        raise ValueError(f"{where}: every cell must be a whole number") from None
    if [row["number"] for row in made] != list(numbers):
        raise ValueError(f"{where}: its rows must be {numbers.start} to {numbers.stop - 1}, in order")
    if any(not 0 <= value < 65536 for row in made for value in row.values()):
        raise ValueError(f"{where}: a number goes from 0 to 65,535")
    return made


# --- What the source includes --------------------------------------------------------

def effect_line(row: dict[str, int], at: int, sound: Sound) -> str:
    """An effect's record; its loop's end is counted from the loop's start."""
    if row["loop_start"] + row["loop_end"] > len(sound.samples):
        raise ValueError(f"effects.csv: effect {row['number']}'s loop is out of its {len(sound.samples)} samples")
    return f"\teffect\t{at}, {len(sound.samples)}, {sound.rate}, {row['loop_start']}, {row['loop_end']}\n"


def includes_of(read: Callable[[str], bytes | None]) -> dict[str, bytes]:
    """The files ``src/data/sounds.s`` includes, from the ones ``read`` gives by name."""
    def text(name: str) -> str:
        return (read(name) or b"").decode("utf-8-sig")

    files: dict[str, bytes] = {}
    lists = empty_lists()
    ends = (*MUSIC[1:], INSTRUMENTS)
    for number, (start, end) in enumerate(zip(MUSIC, ends)):
        name = f"music_{number}"
        content = write_piece(read_text(text(f"{name}.txt"), f"{name}.txt"), lists)
        if len(content) > end - start:
            raise ValueError(f"{name}.txt: {len(content)} bytes, and there is room for {end - start}")
        files[f"{name}.bin"] = content.ljust(end - start, b"\0")

    count = 30
    rows = read_table(text("effects.csv"), "effects.csv", ["number", "loop_start", "loop_end"], range(count))
    at, records, data = 0, [], bytearray()
    for row in rows:
        name = f"effect_{row['number']:02}.wav"
        sound = read_wav(read(name) or write_wav(Sound(b"\0", RATE)), name)
        records.append(effect_line(row, at, sound))
        data += sound.samples
        at += len(sound.samples)
    files["effects.inc"] = "".join(records).encode()
    files["effects.bin"] = fitted(data, MUSIC[0] - EFFECTS - 4 - EFFECT_RECORD.size * count, "effects")

    columns = ["number", "volume", "semitones", "fine", "loop_start", "loop_length"]
    rows = read_table(text("instruments.csv"), "instruments.csv", columns, range(1, INSTRUMENT_COUNT + 1))
    records, data = [], bytearray()
    for row in rows:
        name = f"instrument_{row['number']:02}.wav"
        content = read(name)
        samples = read_wav(content, name).samples if content else b""
        here = f"instruments.csv: instrument {row['number']}"
        if row["loop_start"] + row["loop_length"] > len(samples) or len(samples) > 65535:
            raise ValueError(f"{here}'s loop is out of its {len(samples)} samples, or these pass 65,535")
        if row["volume"] > FULL_VOLUME:
            raise ValueError(f"{here}'s volume passes {FULL_VOLUME}")
        records.append(f"\tinstrument\t{len(samples)}, {row['volume']}, {row['semitones']}, {row['fine']}, "
                       f"{row['loop_start']}, {row['loop_length']}\n")
        data += samples
    files["instruments.inc"] = "".join(records).encode()
    files["instruments.bin"] = fitted(data, END - INSTRUMENTS - INSTRUMENT_ROOM, "instruments")
    return {f"sounds/{name}": content for name, content in files.items()}


def fitted(data: bytes | bytearray, room: int, what: str) -> bytes:
    if len(data) > room:
        raise ValueError(f"the {what} have {len(data)} samples together, and there is room for {room}")
    return bytes(data).ljust(room, b"\0")


def files_of(rom: bytes) -> dict[str, bytes]:
    """The cartridge's own files, by name."""
    files = {f"music_{number}.txt": write_text(read_piece(rom, start, end, f"piece {number}"), number).encode()
             for number, (start, end) in enumerate(zip(MUSIC, (*MUSIC[1:], INSTRUMENTS)))}
    sounds, tables = read_sounds(rom)
    files.update({name: write_wav(sound) for name, sound in sounds.items()})
    files.update({name: write_table(rows).encode() for name, rows in tables.items()})
    return files


def write_files(files: dict[str, bytes], folder: Path) -> None:
    for name, content in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def stamp(rom: bytes) -> str:
    """What the files come from: the cartridge and this script."""
    return hashlib.sha256(hashlib.sha256(rom).digest() + Path(__file__).read_bytes()).hexdigest() + "\n"


def prepare(rom: bytes, folder: Path = LISTS) -> None:
    """The cartridge's own files and what is made from them; once for a cartridge and a script."""
    made_from = stamp(rom)
    if (folder / STAMP).is_file() and (folder / STAMP).read_text(encoding="ascii") == made_from:
        return
    shutil.rmtree(folder, ignore_errors=True)
    files = files_of(rom)
    write_files(files, folder)
    write_files(includes_of(files.get), folder)
    (folder / STAMP).write_text(made_from, encoding="ascii", newline="\n")


def prepare_edited(rom: bytes, edited: Path = EDITED, folder: Path = LISTS) -> list[str]:
    """What a modified cartridge has instead put in its place; gives the files that were
    changed. The stamp is taken away, so the next ``prepare`` brings the cartridge's back."""
    prepare(rom, folder)
    own = {path.name: path.read_bytes() for path in folder.iterdir() if path.suffix in (".txt", ".csv", ".wav")
           and path.name != STAMP}
    files = dict(own)
    if edited.is_dir():
        files.update({path.name: path.read_bytes() for path in edited.iterdir()
                      if path.name in own or re.fullmatch(r"instrument_\d\d\.wav", path.name)})

    def plain(name: str, content: bytes) -> bytes:    # the end of a line is not a change
        return content if name.endswith(".wav") else content.replace(b"\r\n", b"\n")

    changed = sorted(name for name in files if plain(name, files[name]) != plain(name, own.get(name, b"")))
    if changed:
        lists = includes_of(files.get)
        (folder / STAMP).unlink()
        write_files(lists, folder)
    return changed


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
    prepare(rom)
    args.output.mkdir(parents=True, exist_ok=True)
    kept = wrote = 0
    for source in sorted(LISTS.iterdir()):
        if source.suffix not in (".txt", ".csv", ".wav") or source.name == STAMP:
            continue
        path = args.output / source.name
        if path.exists() and not args.force:
            kept += 1
            continue
        shutil.copyfile(source, path)
        wrote += 1
    print(f"{wrote} files written to {args.output}, {kept} kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
