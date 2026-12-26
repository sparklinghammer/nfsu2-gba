#!/usr/bin/env python3
"""Cut NFSU2's sample bank, using the table the player builds in RAM.

The cartridge holds **no sample directory**. Every static sweep for one
fails, and that is not a gap in the search: the player builds the table at
run time, in EWRAM, and the ROM carries only the samples themselves end to
end. So the table is read from a running game.

Finding it did not need a guess either. With the music playing, sweeping all
of EWRAM and IWRAM for words that point into the cartridge's audio region
turns up a run of 53 increasing pointers at EWRAM ``0x02010BE8``, bounded by
zero words at both ends, together with a single pointer elsewhere --
``0x0200F4FC`` -- that moves from one entry of the run to another between two
frames. That one is the voice being mixed; the run is the table.

What this writes
================

``audio/samples/``   53 slices as mono eight-bit WAV
``audio/samples.json``  every start, length and SHA-256, and the table's own
                     address and bounds

What is assumed, and what is not
================================

**The bank's extent is read, not measured.** A previous section of this
project bounded eight-bit audio to "from about ``0x045AE4``" with an entropy
and zero-crossing measure. The table says the bank actually starts at
``0x0431FC``: the measure was a bound and the first samples are quiet enough
to fall under its threshold. The measure was not wrong, it was coarse, and
the live table supersedes it.

**The sample rate was not known**, and the WAVs used to be written at
**8363 Hz** -- ProTracker's convention for a MOD sample at C-2, a convention
this tool imposed rather than a fact from the cartridge.

**It is now measured, per sample.** There is no authored-rate field to read:
the instrument record carries a rung offset instead, which transposes the
sample. But the pitch chain gives the rate the engine actually plays each
slot at, and the music turns out to be in tune at **A = 440** -- every note
written for a pitched sample lands on a named semitone, with each sample's
offset constant across all its notes to within half a cent. So each WAV now
carries the rate that slot is heard at, between 6,588 and 20,919 Hz with a
median of 10,458, and the manifest says per sample which note it came from.
``--rate`` still forces one rate for everything. See ``engine_rates`` below,
``scripts/find_sample_pitch.py`` and section 28 of
``specs/NFSU2_AUDIO.md``.

**Loop points are not written here**, though they are now known: see below.

**Sample 0 is not audio.** Its first bytes are ``d6 09 00 00 40 00 00 00``,
which is structure, not waveform; it is written out with the rest and
flagged in the manifest rather than quietly dropped.

**Since this tool was written, slot 0 was read.** It is the table of
instruments -- ninety twelve-byte records carrying each sample's length,
volume, loop and pitch offset, record *i* for slot *i + 1*. The bank's every
start follows from it, 88 of 88 against the table this tool reads out of
EWRAM, so the cartridge describes its own bank and this tool's output is now
a confirmation rather than the only source. Sections 15 and 18 of
``specs/NFSU2_AUDIO.md`` have it, ``scripts/render_audio.py`` reads it, and
three of the four things the manifest used to list as unknown -- the loop
points, which module uses which sample, and the last sample's length -- are
answered there. The manifest records that under ``since_resolved``.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/extract_audio_samples.py `
        --rom "baserom.gba" `
        --work-dir "C:\\some\\scratch\\outside\\the\\project" `
        --output out/audio

``--check`` re-proves the table's shape in the memory of the running game and
exits non-zero if it has moved; ``--live`` writes the files from that table.
Without them the table is worked out from the cartridge, and no emulator runs.
The source ROM is opened read-only; nothing is patched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import wave
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

ROM_SHA256 = "cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded"
BASE = 0x08000000
EWRAM_BASE, EWRAM_SIZE = 0x02000000, 0x40000

# what a run has to look like to be the table
LEAST_ENTRIES = 16
# where it was when this tool was written, for --check only
EXPECTED = {"table": 0x02010BE8, "slots": 91, "filled": 89,
            "empty_at": [53, 54],
            "first": 0x0431FC, "last": 0x0F922D}
# ProTracker's convention for a sample at C-2, which this tool used to
# impose. It is kept only as the fallback for --rate.
ASSUMED_RATE = 8363
REFERENCE_TAG = 0x18            # the tag the engine's own table is anchored on


def engine_rates(rom: bytes) -> dict[int, dict]:
    """The rate the engine plays each slot at, and why that rate.

    There is no authored-rate field in the cartridge: the instrument record
    carries a rung offset instead, which transposes the sample rather than
    naming a rate. But the rate is recoverable, because the pitch chain is
    known -- the tag, bit 7 of the note value and the slot's own offset give
    a step, and the step gives a rate. Taking the note each module most
    often writes for a slot gives the rate at which that sample is heard.

    And the music is in tune at A = 440: every note written for a pitched
    sample lands on a named semitone of that grid, with each sample's offset
    constant across all of its notes to within half a cent -- five notes for
    slot 79, six for slot 49, nine for slot 87. See section 28 of
    specs/NFSU2_AUDIO.md.
    """
    from collections import Counter

    import decode_modules as dm
    import render_audio as ra

    table = ra.instruments(rom)
    written: dict[int, Counter] = {}
    for module in ra.read_modules(rom):
        for blocks in module["patterns"]:
            for block in blocks:
                for _rows, tag, value in block["notes"]:
                    slot = value & 0x7F
                    if tag == dm.REST_TAG or not slot:
                        continue
                    written.setdefault(slot, Counter())[
                        (tag, bool(value & 0x80))] += 1
    out = {}
    for slot, record in table.items():
        if record["empty"]:
            continue
        if slot in written:
            (tag, sharp), times = written[slot].most_common(1)[0]
            why = f"the commonest note written for it, {times} time(s)"
        else:
            tag, sharp, times = REFERENCE_TAG, True, 0
            why = "the reference tag, since no module writes a note for it"
        step = ra.step_for(tag, record, sharp)
        if step is None:
            continue
        out[slot] = {"rate": round(step * ra.MIXER_RATE / ra.STEP_UNIT),
                     "tag": tag, "sharp": sharp, "times_written": times,
                     "why": why, "rungs": record["rungs"]}
    return out
RACE_FRAMES = 240


def ewram_while_playing(rom_path: str, core_path: str | None,
                        frames: int) -> bytes:
    import probe_car_atlas_map as probe
    core, _ = probe.nfs_runtime.open_core(rom_path, ROM_SHA256, core_path)
    probe.walk_script(core, None, "samples")
    probe.nfs_runtime.run_frames(core, frames)
    data = probe.nfs_runtime.try_read(core, EWRAM_BASE, EWRAM_SIZE)
    core.lib.retro_unload_game()
    core.lib.retro_deinit()
    if not data:
        raise SystemExit("the core does not expose EWRAM")
    return data


def cartridge_slots(rom: bytes) -> list[int | None]:
    """The same table, worked out from the cartridge as the player does it:
    slot 0 is the table of instruments, and each sample follows the one
    before it. An instrument of no length leaves its slot empty.
    """
    import game_sounds as bank

    slots: list[int | None] = [bank.INSTRUMENTS]
    at = bank.INSTRUMENTS + bank.INSTRUMENT_ROOM
    for number in range(bank.INSTRUMENT_COUNT):
        length = bank.INSTRUMENT_RECORD.unpack_from(
            rom, bank.INSTRUMENTS + bank.INSTRUMENT_RECORD.size * number)[0]
        slots.append(at if length else None)
        at += length
    if at != bank.END:
        raise SystemExit("the samples do not end where the code starts")
    return slots


def find_table(mem: bytes, rom_len: int,
               gap: int = 4) -> tuple[int, list[int | None]]:
    """The longest run of rising cartridge pointers in EWRAM.

    Returns its EWRAM address and the slots it holds, ``None`` for an empty
    one. Searching for the longest run rather than reading a remembered
    address means the tool finds the table rather than assuming it.

    **Empty slots are skipped, up to `gap` in a row.** An earlier version of
    this stopped at the first zero word and reported 53 entries ending at
    0x09DE79. The table has two empty slots in the middle, at indices 53 and
    54, and really holds 91 slots reaching 0x0F922D -- so the run had been
    cut in half by a hole, and the bank was reported less than half its
    size. A run-finder that cannot cross a gap will find whichever piece
    happens to be longer, and say nothing about the rest.
    """
    best: tuple[int, list[int | None]] = (0, [])
    at = 0
    while at + 4 <= len(mem):
        run: list[int | None] = []
        last, zeros, k = None, 0, at
        while k + 4 <= len(mem):
            v = struct.unpack_from("<I", mem, k)[0]
            if v == 0:
                zeros += 1
                if zeros > gap:
                    break
                run.append(None)
                k += 4
                continue
            if not BASE <= v < BASE + rom_len:
                break
            if last is not None and v <= last:
                break
            zeros = 0
            run.append(v - BASE)
            last = v
            k += 4
        while run and run[-1] is None:
            run.pop()
        lead = 0
        while lead < len(run) and run[lead] is None:
            lead += 1          # a table starts at its first filled slot
        run = run[lead:]
        if len(run) > len(best[1]):
            best = (EWRAM_BASE + at + lead * 4, run)
        at = max(k, at + 4)
    return best


def samples(rom: bytes, slots: list[int | None]) -> list[dict]:
    """One row per slot, empty ones included so the indices stay the slots'."""
    out = []
    for i, off in enumerate(slots):
        if off is None:
            out.append({"index": i, "start": None, "length": None,
                        "sha256": None, "first_bytes": None,
                        "looks_like_audio": False, "empty": True})
            continue
        end = next((v for v in slots[i + 1:] if v is not None), None)
        data = rom[off:end] if end else b""
        out.append({
            "index": i,
            "start": f"{off:#08x}",
            "length": len(data) if end else None,
            "sha256": hashlib.sha256(data).hexdigest() if data else None,
            "first_bytes": rom[off:off + 8].hex(" "),
            # structure, not waveform: flagged rather than dropped
            "looks_like_audio": bool(data and len(set(data[:256])) > 32),
            "empty": False,
        })
    return out


def write_wav(path: Path, data: bytes, rate: int) -> None:
    """Signed eight-bit samples, promoted to WAV's unsigned eight-bit."""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(rate)
        w.writeframes(bytes((b + 128) & 0xFF for b in data))


def check(rom: bytes, mem: bytes) -> int:
    where, slots = find_table(mem, len(rom))
    filled = [v for v in slots if v is not None]
    empty = [i for i, v in enumerate(slots) if v is None]
    bad = 0
    print(f"  the longest run of cartridge pointers in EWRAM: "
          f"{len(slots)} slots at {where:#010x}, {len(filled)} of them filled")
    for name, got, want in (
            ("address", where, EXPECTED["table"]),
            ("slots", len(slots), EXPECTED["slots"]),
            ("filled", len(filled), EXPECTED["filled"]),
            ("empty at", empty, EXPECTED["empty_at"]),
            ("first", filled[0] if filled else 0, EXPECTED["first"]),
            ("last", filled[-1] if filled else 0, EXPECTED["last"])):
        ok = got == want
        bad += not ok
        shown = f"{got:#08x}" if isinstance(got, int) and name not in (
            "slots", "filled") else str(got)
        print(f"    {name:9s} {shown} "
              f"{'as expected' if ok else f'-- expected {want}'}")

    rising = all(a < b for a, b in zip(filled, filled[1:]))
    print(f"    the starts increase across the gap: {rising}")
    bad += not rising
    inside = all(0 <= v < len(rom) for v in filled)
    print(f"    every start is inside the cartridge: {inside}")
    bad += not inside

    rows = samples(rom, slots)
    audio = sum(1 for r in rows if r["looks_like_audio"])
    print(f"    slices that carry bytes and vary like waveform: "
          f"{audio}/{len(filled)} -- the one that does not is the last, "
          f"whose length no later slot bounds")
    bad += audio != len(filled) - 1
    head = rows[0]["first_bytes"]
    print(f"    slot 0 begins {head}, which is structure and not waveform")
    bad += not head.startswith("d6 09 00 00")
    print("  the table is where and what it was"
          if not bad else f"  {bad} disagreements")
    return 1 if bad else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rom", required=True)
    ap.add_argument("--work-dir", help="unused; the ROM is never patched")
    ap.add_argument("--output", help="where to write the WAVs and manifest")
    ap.add_argument("--core")
    ap.add_argument("--frames", type=int, default=RACE_FRAMES,
                    help="frames into the attract race before reading EWRAM")
    ap.add_argument("--rate", type=int, default=None,
                    help="force one rate for every WAV; the default is the "
                         "engine's own rate per sample, which is measured")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--live", action="store_true",
                    help="read the table in the memory of the running game, on "
                         "mGBA, as --check does, and not in the cartridge")
    args = ap.parse_args(argv)

    rom = Path(args.rom).read_bytes()
    digest = hashlib.sha256(rom).hexdigest()
    if digest != ROM_SHA256:
        print(f"this is not the ROM this tool was written against\n"
              f"  wanted {ROM_SHA256}\n  got    {digest}", file=sys.stderr)
        return 2

    if args.check or args.live:
        mem = ewram_while_playing(args.rom, args.core, args.frames)
        if args.check:
            return check(rom, mem)
        where, slots = find_table(mem, len(rom))
    else:
        where, slots = EXPECTED["table"], cartridge_slots(rom)
    filled = [v for v in slots if v is not None]
    if len(filled) < LEAST_ENTRIES:
        print(f"no table found: the longest run held {len(filled)} slots",
              file=sys.stderr)
        return 1
    rows = samples(rom, slots)
    print(f"the player's sample table: {len(slots)} slots at "
          f"{where:#010x}, {len(filled)} filled, "
          f"{filled[0]:#08x} to {filled[-1]:#08x}")

    if args.output:
        out = Path(args.output)
        (out / "samples").mkdir(parents=True, exist_ok=True)
        rates = engine_rates(rom)
        written = 0
        for row in rows:
            if row["length"] is None:
                continue
            off = int(row["start"], 16)
            own = rates.get(row["index"])
            rate = args.rate or (own["rate"] if own else ASSUMED_RATE)
            row["wav_rate"] = rate
            if own:
                row["engine_rate"] = own["rate"]
                row["engine_rate_is"] = own["why"]
            write_wav(out / "samples" / f"sample_{row['index']:02d}.wav",
                      rom[off:off + row["length"]], rate)
            written += 1
        (out / "samples.json").write_text(json.dumps({
            "rom_sha256": digest,
            "table": {"ewram": f"{where:#010x}", "slots": len(slots),
                      "filled": len(filled),
                      "empty_at": [i for i, v in enumerate(slots)
                                   if v is None]},
            "frames_into_the_race": args.frames if args.live else None,
            "wav_rate": args.rate or "the engine's own, per sample",
            "wav_rate_is": (
                "ProTracker's C-2 convention, imposed"
                if args.rate else
                "the rate the engine plays that sample at for the note the "
                "music most often writes for it, which is measured; the "
                "music is in tune at A = 440"),
            "concert_pitch": 440,
            "not_known": [],
            "since_resolved": {
                "loop points": "slot 0's instrument table, spec section 15",
                "which module uses which sample":
                    "the nine modules partition the bank, spec section 18",
                "the last sample's length":
                    "slot 90 is 11,335 bytes, from slot 0's table",
                "slot 0 is not waveform":
                    "it is the table of instruments, spec section 15",
            },
            "samples": rows,
        }, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {written} WAVs and a manifest to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
