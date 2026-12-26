# NFS Underground 2 (GBA) — the LZSS codec

Cartridge: `NFSUG2` / `BNFE`, SHA-256
`cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded`.

The decoder lives at **ROM `0x14752C`** (Thumb). It was located by executing
candidate routines in isolation under Unicorn and then read with capstone.
Implementation: `../../scripts/nfs_lzss.py`.

## Format

| Field | Value | Native source |
|---|---|---|
| Header | 4 bytes: `type` then a 24-bit little-endian size | read byte-by-byte at `0x14754E`; `size = word >> 8` at `0x14755C` |
| Type byte | `0x10` on the known stream | — |
| Flag bits | **MSB first**, `1` = match, `0` = literal | `0x80 &` test at `0x14761A` |
| Flag reload | a fresh byte every 8 bits | counter at `[sp+4]`, reload at `0x147610` |
| Literal | one byte, copied out and into the window | `0x147624`, `0x14762C` |
| Match | two bytes `b0 b1` | `0x1475A4`, `0x1475A8` |
| Match length | `(b0 >> 4) + 3` | `lsrs r0, r3, #4` / `adds r3, r0, #2`, plus an inclusive loop bound |
| Match offset | `((b0 & 0x0F) << 8) \| b1` | `0x1475AE`–`0x1475BA` |
| Copy source | `(pos - offset - 1) & 0xFFF` | `0x1475C8`, `0x1475EC` |

So the **token layout is identical to GBA BIOS LZ77**. The difference is
everything around it.

## The ring window

Decoding does not read back from the output buffer. It runs through a
4096-byte ring:

| Constant | Value | Literal pool |
|---|---|---|
| Ring allocation | `0x1011` (4096 + 17) | `0x147580` |
| Fill loop bound, inclusive | `0xFED` | `0x147584` |
| Fill byte | `0xFF` | `movs r1, #0xff` at `0x147564` |
| Initial position | `0xFEE` = 4078 | `0x147588` |
| Mask | `0xFFF` | `0x1475A0`, `0x14764C` |

`4078 = 4096 − 18`, i.e. **`N − F` with `N = 4096` and `F = 18`** — the classic
LZSS arrangement, with the usual space fill replaced by `0xFF`. The maximum
match, `(0x0F >> 0) + 3 = 18`, matches `F` exactly.

The ring is what lets a back-reference reach "before" the start of the output:
it returns the fill byte instead of faulting.

## Validation

Decoding the car texture stream at `0x1FB3B4`:

- consumes **exactly `0x1FB3B4`–`0x1FE196`, 11,746 bytes** — byte for byte the
  range Unicorn recorded the native routine reading;
- produces **51,200 bytes**, matching the declared size;
- whose alphabet is **0–31 only**, exactly the 4-bit shade plus 1-bit ramp
  select that the staging buffer's `0xC0`-based indices decompose into.

Three independent facts agreeing — consumed extent, declared size, and value
alphabet — is what makes this a transcription rather than a guess.

## A stream stops before the decoder does

The 11,746 bytes above are two more than the asset owns. The directory
puts the next asset at `0x1FE194`, 11,744 bytes after this one, and the
decoder — which stops on the declared size and on nothing else — reads
the next asset's first two bytes to finish. The native routine does the
same: the range Unicorn recorded is the 11,746.

It is general. Measured over the whole asset directory by
`extract_assets.py` (`stream_extent`), **all 824 LZSS records** decode
past their own bytes, by 1 to 19, and their last 1 to 37 pixels are made
from whatever follows. On a 256 × 200 atlas that is the end of the last
row; on the 16 × 16 far picture it is 30 pixels of 256 (model spec
§8de). Why: the tool packed every pixel but the last and kept a multiple
of four bytes of the result (decompilation log, batch 600). That rule gives
all 824 streams back.

## The packer

Okumura's LZSS.C of 1989, its window filled with `0xFF`: the longest copy
always, and of two equally long the one met first in its search tree.
[`pack_lzss.py`](../scripts/pack_lzss.py) does it, the lost end included.
The last 1 to 37 pixels of a picture are not in the cartridge; those the
script finds give the same stream, and are otherwise a guess (the row
above, for 799 of the 824).

## An honest qualification about the ring

On this stream the ring is **never exercised**: no back-reference reaches past
the start, so the ring decoder and a plain BIOS LZ77 decoder produce
byte-identical output. The ring is established from the **code**, not from this
data.

It does matter elsewhere. The stream at `0x164AE8` back-references past the
start almost immediately: plain BIOS LZ77 dies after 459 bytes there, while the
ring decoder runs to completion. Both behaviours are asserted in
`../tests/test_nfs_lzss.py`.

## Correcting two earlier conclusions

**1. "BIOS LZ77 is not used" was wrong.** EXP-0001 swept every `0x10` marker in
the cartridge and concluded the BIOS codecs were ruled out. The sweep missed
this stream for a mundane reason: it skipped any candidate whose first 24
output bytes held fewer than 6 distinct values, and this stream begins with a
long run of zeros. The filter that was there to suppress false positives
suppressed the real hit.

**2. The car texture source is not at `0x164AE0`.** EXP-0002 bisected the
cartridge while watching the staged page and concluded the source was a stream
at `0x164AE0`. Tracing the native routine's reads shows it never touches that
region; blanking it leaves the decoded output unchanged, while blanking
`0x1FB3B4`–`0x1FE196` destroys it completely.

That bisection hit exactly the failure mode its own protocol warned about:
marking `0x160000`–`0x1A0000` prevented the race from loading, so the staged
page stayed zeroed — "the asset never loaded" is indistinguishable from "the
window held its data" when the only signal is an empty buffer. The lesson is
recorded in the knowledge card.

## The second stage, resolved

Tracing where each routine writes settled it. The decoder's output does not
start at the atlas: it writes **51,200 bytes to EWRAM `0x0201ADF0`**, while the
atlas the renderer samples begins at `0x0201B000`. The difference is `0x210`,
and skipping that many bytes is the whole "alignment" problem.

The routine at ROM `0x147E54` then runs **in place** over the same block:

```
r4 = buffer;  r3 = base_hi - 0x10
loop r1 times:
    v = [r4]
    if v <= 0x0F:   v += r2          ; base_lo
    elif v <= 0x1F: v += r3          ; base_hi - 0x10
    else:           leave unchanged
    [r4] = v;  r4 += 1
```

So each decoded value is a 4-bit shade plus a 1-bit ramp select, and the two
bases place it in one of two palette ramps. In the captured race
`base_lo = 0xD0` (the red body ramp) and `base_hi = 0xC0` (grey/chrome).
**`base_lo` is the car's paint colour** — recolouring a car is a change of this
one argument.

Reconstructing the atlas from the cartridge this way reproduces the captured
staging buffer **exactly across rows 0-163**. See
[`../scripts/build_car_texture.py`](../scripts/build_car_texture.py).

## Why rows 164-191 differ, and why that is not an error

All 1,274 differing bytes sit in rows 164-191, and there a single source value
maps to many different outputs — the signature of a region written by something
else. Rendering both versions side by side shows what: the cartridge stores the
car's lower body with **empty wheel arches**, and the engine composites the
selected rims into the atlas at run time.

That is exactly what this game is about, so it is a finding rather than a gap.
It also means the two texture sources answer different questions: the cartridge
atlas is the complete stored asset, and a runtime capture is the only way to
see a particular set of rims.

## What is still open

- Which stream belongs to which car. A census found **18** streams of exactly
  51,200 bytes (all car atlases) and **9** of 1,600 bytes (the alloy wheel
  catalogue); see the [customisation spec](NFSU2_CUSTOMISATION.md). No pointer
  table to any of them was found, so the indexing is unresolved.
- Where `base_lo` comes from per car, and the set of available paint colours.
- The rim compositing routine, and where rim art is stored.

## Reproducing

```powershell
$gbaPython -I scripts/decode_streams.py `
    --rom "baserom.gba" `
    --output assets/native/streams
```

`--scan` sweeps for other streams, but a pre-filled LZSS ring never faults on
plausible input, so a scan hit is **syntax, not an identified asset**. Only the
`0x1FB3B4` stream is tied to a consumer.
