# NFSU2 engine wiki

A browsable HTML wiki of the *Need for Speed: Underground 2* (GBA) engine
and assets, for the matching decompilation of this project, in English
([`index.html`](index.html)) and French ([`fr/index.html`](fr/index.html)).
Both languages have the same file names and the same anchors; the switch
fixed at the top right of every page opens the same page, at the same
anchor, in the other language. It works from `file:` with no server and
no network.

## How it is built

The pages are hand-written HTML that share [`style.css`](style.css) and carry
**generated blocks** between comment markers:

```html
<!-- wiki:nav -->            ... the menu, from wiki.json ...      <!-- /wiki:nav -->
<!-- wiki:auto NAME -->      ... block NAME, from project data ... <!-- /wiki:auto NAME -->
```

`scripts/build_wiki.py build` rewrites only what lies between the markers;
the prose around them is never touched. Never write between them by hand: the
next `build` puts its own text back. It reads:

| Input | Gives |
|---|---|
| `wiki/wiki.json` | the languages (the first one lives in `wiki/`, each other in `wiki/<lang>/`), the pages, their section, status (`redige`, `partiel`, `a-completer`, `genere`), title and summary in every language, the C files each page covers; the music labels per language (HTML allowed) |
| `output/code_map.json` | the `scripts/map_code.py` report: modules, byte classes, C sources and their ranges, rebuilt SHA-256 |
| `docs/NFSU2_DECOMPILATION.md` | the `## Stages` table and the last batch's result |
| `docs/NFSU2_ENGINE.md` | the section 7 C file table (function counts, subjects) |
| `STATUS.md` | the `## Coverage` table |
| `src/game/*.c`, `docs/attempts/*.c` | file names and header comments |
| `src/data/*.c`, `include/*.h` | the game's own tables, through `scripts/wiki_tables.py` (the role of each named thing is written there, in every language) |
| `assets/`, `out/`, `output/` manifests | galleries, model table, audio players (optional; untracked) |

Blocks: `nav`, `progress-summary`, `stages`, `bytes`, `modules`, `c-files`,
`cfiles` (the page's own C files), `unassigned`, `attempts`, `coverage`,
`pages-index`, `footer`, `audio-music`, `audio-effects`, `audio-samples`,
`models-table`, `pictures-backgrounds`, `pictures-all`, `car-atlases`, and from the sources
`table-states`, `table-screens`, `table-dialogs`, `table-entities`, `table-cars`,
`table-parts`, `table-tracks`, `table-events`, `table-messages`, `table-traffic`,
`table-data-files`. The garage in 3D of `assets-models.html` is not a block: its
code is [`garage3d.js`](garage3d.js) and [`garage3d.css`](garage3d.css), and its
data are written by `scripts/export_garage_viewer.py` from the cartridge.

## When to change a page

**A page is corrected when its subject changes, in both languages and in the
same batch**: `wiki/<page>.html` in English and `wiki/fr/<page>.html` in French. The rules are those of
`../AGENTS.md`, "One place for each fact" (that page, and the
scripts that check the documents, stay in the project's working folder):

- Replace the old sentence; do not add a second one beside it.
- Keep the two files line for line alike, with the same element ids: a missing
  translation then shows at once.
- An open question has its place in [`../STATUS.md`](../STATUS.md#open-questions)
  alone. The page says what is not known in a few words and gives the number, as a
  link: "question Q2".
- The engine page and the specs decide where they and the wiki differ.
- `../docs/documents.json` holds the batch of the pages'
  last whole reading, and the files whose change asks for a page.
  `scripts/check_docs.py` refuses a page changed in one language only.

## After a batch

`scripts/close_batch.py check` rebuilds the image, runs `build`, then the check of
the wiki with all the project's other checks. For the wiki alone, from the
project's folder, once `scripts/map_code.py` has refreshed `output/code_map.json`
(`$gbaPython` is the path of Python 3.11 or later: see "Getting started" in
[the published README](../README.md)):

```powershell
& $gbaPython -I scripts/build_wiki.py build
& $gbaPython -I scripts/build_wiki.py check --strict
```

- `build` prints the pages it rewrote and warns about C files that no page
  lists. Add each new file's name to the `c_files` of the page of its
  subject in `wiki.json` and run `build` again.
- A page that becomes complete, or stops being so, changes its `status` in
  `wiki.json`.
- A new page: copy an existing one in each language (keep the `nav` and
  `footer` blocks, the `cfiles` block if it covers code, and the same
  element ids in both), register it in `wiki.json` with a title and a
  summary in every language. `build` refuses a page missing in one
  language or whose `<html lang>` does not match its folder.
- The generated text of the blocks is in the `TEXT` table of
  `scripts/build_wiki.py`, one entry per language; a new language needs an
  entry there, a folder `wiki/<lang>/` and its texts in `wiki.json`.
- `check` resolves every local `href`/`src`, every `#fragment` against the
  target's ids, checks that each page is reachable from `index.html`, and
  reads the header of each referenced PNG, WAV and GLB. Without `--strict`
  a missing media file is a warning; `--report PATH` writes the result as
  JSON (put it under `output/`).

Tests: `tests/test_build_wiki.py` (synthetic inputs only) and `tests/test_wiki_tables.py`.

## Media and what is committed

The wiki shows two kinds of files, and links to both where the project's tools
write them, in folders that Git ignores:

- **What comes out of the cartridge** (pictures, sounds, models, sheets made of them:
  `assets/`, `out/`, `output/`) is the game's own content, never published. Its place
  stays in the pages: `scripts/export_media.py` writes all of it from a private copy
  of the cartridge, and the pages then show it with nothing else to do. A page never
  shows such a file that this command does not write. Until then,
  [`media.js`](media.js) shows a quiet frame and one line that gives the command;
  `build` puts it in every page, with the menu.
- **The screenshots** (the running game in `experiments/` and `output/augmented/`,
  renders in `docs/Pictures/`, the drawings of the `draw_…` scripts in
  `output/pictures/`) are published: `scripts/build_release.py` copies those that the
  pages show into `wiki/screenshots/`, by the list `release/pictures.json`. After a
  new one, or a change of one, look at it, then run it with `--list-pictures`.

The published `wiki/` can be copied alone: its links to the sources lead to GitHub.
`scripts/build_site.py` makes the public web site from it, with a word in place of the
media of the game. `scripts/build_exhibition.py` makes the owner's own site, with all
the media: they are looked at and listened to in the page, no link gives a file, and
the host asks for a password. A new kind of medium in a page needs its rule there.

`scripts/build_github_wiki.py` makes the Markdown pages of the wiki on GitHub from the
published pages: they have the screenshots, and one sentence in place of the files of
the first kind.

Committed: the HTML pages, `style.css`, `media.js`, `garage3d.css`, `garage3d.js`,
`wiki.json`, this file and `.gitignore`. The generated blocks are committed too, so the wiki reads
correctly from a fresh checkout; rerun `build` before committing.

## Evidence words

The pages keep the project's distinctions: *apparié* (matched C, identical
bytes), *lu* (read from a listing, data or capture), *lecture* (an
interpretation from the shape of the code), *observé (émulateur)* (mGBA, not
a console), *reconstruction* (exports, renders, presentation palettes) and
*à compléter* (what is known and what is missing, nothing invented).
