"""Build and check the NFSU2 engine wiki (``wiki/``), in English and French.

The wiki is a set of hand-written HTML pages that share one navigation menu
and carry *generated blocks*.  The English pages are ``wiki/<page>.html``;
each other language has the same file names under ``wiki/<lang>/``.  This
script fills the blocks from the project's own records, so both languages
follow the decompilation without being rewritten:

* ``<!-- wiki:nav --> ... <!-- /wiki:nav -->`` is replaced by the language
  switch (fixed at the top of the page, linking to the same page in the
  other language) and the menu built from ``wiki/wiki.json``;
* ``<!-- wiki:auto NAME --> ... <!-- /wiki:auto NAME -->`` is replaced by the
  block ``NAME`` (see ``BLOCKS``), written in the page's language.

Inputs, all read, never written:

* ``wiki/wiki.json``: languages, pages, their section, status, titles and
  summaries in each language, and the C files each page covers;
* ``output/code_map.json``: the last ``scripts/map_code.py`` report (modules,
  byte classes, C sources and their ranges, rebuilt SHA-256);
* ``docs/NFSU2_DECOMPILATION.md``: the stage table and the last batch;
* ``docs/NFSU2_ENGINE.md``: the C file table (function counts, subjects);
* ``STATUS.md``: the coverage table;
* ``src/game/*.c``, the other C files the code map lists (``src/libgcc/``,
  ``src/libc/``) and ``docs/attempts/*.c``: file names and header comments;
* ``src/data/*.c``, ``include/*.h`` and ``docs/NFSU2_ENGINE.md``: the
  ``table-...`` blocks, the game's own tables (``wiki_tables.py``);
* asset manifests under ``assets/``, ``out/`` and ``output/`` (optional:
  they are not committed, and a missing one gives a "regenerate" note).

Commands, from the project root::

    python -I scripts/build_wiki.py build
    python -I scripts/build_wiki.py check --strict

``build`` rewrites only the generated blocks and only files that change.
``check`` resolves every local ``href``/``src`` of every wiki page in every
language, checks fragments against element ids, checks that every page is
reachable from ``index.html``, and reads the header of each referenced PNG,
WAV and GLB.  Media that live in untracked output folders are warnings
unless ``--strict`` is given.  Exit status 1 on any error.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import re
import struct
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wiki_tables  # noqa: E402

ROM_BASE = 0x08000000
SCHEMA = "nfsu2-wiki-v2"
STATUSES = ("redige", "partiel", "a-completer", "genere")
LANG_NAMES = {"fr": "Français", "en": "English"}
MARKER = re.compile(
    r"<!-- wiki:(nav|auto ([a-z0-9-]+)) -->(.*?)<!-- /wiki:(nav|auto ([a-z0-9-]+)) -->",
    re.S,
)
OPEN_MARKER = re.compile(r"<!-- wiki:(nav|auto [a-z0-9-]+) -->")
CLOSE_MARKER = re.compile(r"<!-- /wiki:(nav|auto [a-z0-9-]+) -->")
# Folders whose files are regenerated from the cartridge and never committed.
MEDIA_DIRS = ("assets", "out", "output", "experiments", "build", "reports", "docs/Pictures", "wiki/media")


class WikiError(Exception):
    """Malformed input: the wiki is not built from it."""


# --------------------------------------------------------------------------
# The generated text, in each language.  ``{name}`` fields are filled by
# str.format; values are already HTML.

TEXT: dict[str, dict[str, str]] = {
    "fr": {
        "nav_label": "Navigation du wiki",
        "lang_label": "Langue",
        "missing": "<strong>Absent sur cette machine :</strong> {what}. Ces fichiers ne sont pas versionnés ; "
                   "les régénérer avec <code>{command}</code> puis relancer <code>scripts/build_wiki.py build</code>.",
        "st_files": "fichiers de code liés", "st_funcs": "fonctions en C, sur {total}",
        "st_bytes": "octets de code depuis le C", "st_kept": "fonctions en assembleur commenté",
        "st_data": "octets de données depuis des sources",
        "bar_label": "{pct} % du code vient du C",
        "covered": "{pct} % des {code} octets de code viennent du C (et des quelques routines que l'original avait "
                   "lui-même en assembleur). Image reconstruite {ident} (SHA-256 <code>{sha}</code>).",
        "covered_asm": "Le reste du code est de l'assembleur commenté : {kept} fonctions du jeu et les mixeurs compressés.",
        "covered_data": "Les données viennent aussi de sources : {tables} tables, {data} octets.",
        "covered_zeros": "Aucun octet n'est recopié de la cartouche : les {rest} restants sont des zéros de remplissage.",
        "covered_left": "{left} octets ne viennent encore que des listings.",
        "identical": "<strong>identique</strong> à la cartouche",
        "different": '<strong style="color:var(--todo)">différente</strong> de la cartouche',
        "summary_source": 'Source : <a href="{map_url}">output/code_map.json</a> (rapport de '
                          "<code>scripts/map_code.py</code>, fichier du {date}) et "
                          '<a href="{log_url}">journal de décompilation</a>{batch}.',
        "last_batch": ", dernier lot : « {heading} »",
        "stage_head": "Étape|Test de sortie|État",
        "stage_source": 'Source : tableau « Stages » de <a href="{log_url}">docs/NFSU2_DECOMPILATION.md</a>, '
                        "en anglais ; le détail de chaque étape et ses chiffres du moment y sont.",
        "stage_passed": "réussie", "stage_started": "commencée",
        "c_head": "Fichier|Plage (bus)|Octets|Fonctions|Sujet|Page",
        "not_in_map": "pas encore dans la carte", "unassigned_tag": "à rattacher",
        "c_source": "Plages et octets : <code>c_sources</code> de output/code_map.json ; fonctions et sujets : "
                    'tableau de la section 7 de <a href="{engine_url}">docs/NFSU2_ENGINE.md</a> '
                    "(à défaut, le commentaire d'en-tête du fichier ; sujets en anglais).",
        "no_cfiles": "Aucun fichier C n'est rattaché à cette page pour l'instant.",
        "cfiles_sum": "<strong>{n}</strong> fichier(s) C, <strong>{bytes}</strong> octets, <strong>{funcs}</strong> "
                      'fonctions appariées sur ce sujet <span class="ev ev-match">apparié</span>. '
                      "Chaque fichier se compile en octets identiques à la cartouche.",
        "not_found": "Introuvables :",
        "mod_head": "Couche|Début|Fin|Fonctions|Nommées|Thumb|ARM|Données|Inconnu",
        "mod_source": "Source : <code>modules</code> de output/code_map.json, coupes de "
                      '<a href="{modules_url}">ghidra/modules.csv</a> ; « Données » compte aussi les mots de '
                      "littéraux et de tables, « Fonctions » les cas des <code>switch</code>. Carte du {date}.",
        "byte_head": "Classe|Octets|Part",
        "b_thumb code": "code Thumb", "b_literal or table words": "littéraux et tables", "b_arm code": "code ARM",
        "b_data": "données", "b_padding": "remplissage", "b_unknown in thumb ranges": "inconnu (zones Thumb)",
        "b_unknown elsewhere": "inconnu (ailleurs)", "total": "total",
        "no_attempts": "Aucune tentative en attente.",
        "att_head": "Lecture en C|En-tête|Source en assembleur, dans la construction",
        "att_sum": "{n} fichier(s) gardé(s) hors de la construction : écrits, compilés, mais pas encore identiques "
                   "octet pour octet. Ils ne comptent pas dans les chiffres ci-dessus.",
        "cov_head": "Catégorie|État|Portée (première phrase)",
        "cov_source": 'Source : tableau « Coverage » de <a href="{status_url}">STATUS.md</a> (textes barrés retirés, '
                      "portée coupée à la première phrase, en anglais).",
        "s_not-started": "non commencé", "s_absent-bounded": "absent (borné)", "s_located": "localisé",
        "s_decoded": "décodé", "s_exported": "exporté", "s_validated": "validé",
        "all_assigned": "Chaque fichier C est rattaché à une page du wiki.",
        "loose": "<strong>{n} fichier(s) C sans page :</strong> {names}. Ajouter chaque nom à la liste "
                 "<code>c_files</code> de la page qui traite son sujet, dans <code>wiki/wiki.json</code>, "
                 "puis relancer la construction.",
        "n_cfiles": " · {n} fichier(s) C",
        "footer": "<footer><p>Blocs générés par <code>scripts/build_wiki.py build</code> depuis output/code_map.json "
                  "(carte du {date}), le journal de décompilation, STATUS.md et les manifestes d'assets. Le texte hors "
                  'des blocs est rédigé à la main d\'après <a href="{engine_url}">docs/NFSU2_ENGINE.md</a> et les specs ; '
                  "en cas de désaccord, ces documents font foi.</p><p>Les images, sons et modèles sont extraits de la "
                  "cartouche et restent locaux (dossiers non versionnés) ; voir "
                  '<a href="index.html#regenerer">comment les régénérer</a>.</p></footer>',
        "wav_missing": "WAV absent :", "wav_bad": "en-tête WAV illisible", "mono": "mono", "channels": "{n} canaux",
        "unobserved": "usage non observé", "module": "Module {n}",
        "fx_head": "Id|Octets|Hz|Boucle|Hauteur mesurée|Écouter",
        "fx_placeholder": "réservé (1 octet)", "no": "non", "noise": " (bruit)", "effect": "Effet {n}",
        "fx_sum": "{n} entrées dans la banque, {sound} avec un son (les autres font un octet).",
        "smp_head": "Emplacement|Début (ROM)|Octets|Hz|Écouter",
        "smp_empty": "vide", "smp_nowav": "pas de WAV", "sample": "Échantillon {n}",
        "smp_sum": "Les {n} emplacements de la table, {present} WAV présents",
        "mdl_head": "Objet|Classe|Rôle (manifeste)|Sommets|Triangles|GLB",
        "raw": "brut", "textured": "texturé",
        "c_car": "voiture", "c_spoiler": "spoiler", "c_traffic": "trafic", "c_prop": "accessoire",
        "c_landmark": "monument", "c_other": "autre",
        "mdl_sum": "Les {n} objets de la banque ({summary})",
        "mdl_source": "Source : models_manifest.json et world_objects_manifest.json. Un nom de forme (en anglais) "
                      "décrit un rendu du maillage : aucune chaîne de la cartouche ne nomme ces objets.",
        "sure": "couleurs sûres", "presentation": "couleurs de présentation",
        "pic_alt": "Image {n} ({scene}), {w}×{h}", "file_missing": "fichier absent",
        "backgrounds": "{n} fonds plein écran 240 × 160.",
        "dir_menus": "Répertoire des menus", "dir_race": "Répertoire de la course",
        "pic_sum": "{name} : {n} images, {sure} en couleurs sûres",
        "car": "voiture", "car_alt": "Atlas de la voiture {n}",
        "m_pictures": "les images d'écran", "m_models": "les manifestes de modèles",
        "m_atlases": "les atlas des voitures", "m_renders": "les rendus des neuf modules (out/audio/renders/)",
        "m_effects": "la banque d'effets (output/effects.json)", "m_samples": "les échantillons (out/audio/samples.json)",
    },
    "en": {
        "nav_label": "Wiki navigation",
        "lang_label": "Language",
        "missing": "<strong>Not on this machine:</strong> {what}. These files are not committed; regenerate them "
                   "with <code>{command}</code>, then run <code>scripts/build_wiki.py build</code> again.",
        "st_files": "code files linked", "st_funcs": "functions in C, of {total}",
        "st_bytes": "bytes of code from C", "st_kept": "functions in commented assembly",
        "st_data": "bytes of data from sources",
        "bar_label": "{pct} % of the code comes from C",
        "covered": "{pct} % of the {code} bytes of code come from C (and from the few routines the original itself "
                   "had in assembly). Rebuilt image {ident} (SHA-256 <code>{sha}</code>).",
        "covered_asm": "The rest of the code is commented assembly: {kept} functions of the game and the packed mixers.",
        "covered_data": "The data comes from sources too: {tables} tables, {data} bytes.",
        "covered_zeros": "No byte is copied from the cartridge: the {rest} left are padding zeros.",
        "covered_left": "{left} bytes still come from the listings only.",
        "identical": "<strong>identical</strong> to the cartridge",
        "different": '<strong style="color:var(--todo)">different</strong> from the cartridge',
        "summary_source": 'Source: <a href="{map_url}">output/code_map.json</a> (the '
                          "<code>scripts/map_code.py</code> report, file of {date}) and the "
                          '<a href="{log_url}">decompilation log</a>{batch}.',
        "last_batch": ", last batch: “{heading}”",
        "stage_head": "Stage|Exit test|State",
        "stage_source": 'Source: the "Stages" table of <a href="{log_url}">docs/NFSU2_DECOMPILATION.md</a>, '
                        "which gives each stage's details and its figures at the time.",
        "stage_passed": "passed", "stage_started": "started",
        "c_head": "File|Range (bus)|Bytes|Functions|Subject|Page",
        "not_in_map": "not in the map yet", "unassigned_tag": "unassigned",
        "c_source": "Ranges and bytes: <code>c_sources</code> of output/code_map.json; functions and subjects: the "
                    'section 7 table of <a href="{engine_url}">docs/NFSU2_ENGINE.md</a> '
                    "(else the file's header comment).",
        "no_cfiles": "No C file belongs to this page yet.",
        "cfiles_sum": "<strong>{n}</strong> C file(s), <strong>{bytes}</strong> bytes, <strong>{funcs}</strong> "
                      'matched functions on this subject <span class="ev ev-match">matched</span>. '
                      "Each file compiles to bytes identical to the cartridge.",
        "not_found": "Not found:",
        "mod_head": "Layer|Start|End|Functions|Named|Thumb|ARM|Data|Unknown",
        "mod_source": "Source: <code>modules</code> of output/code_map.json, cut by "
                      '<a href="{modules_url}">ghidra/modules.csv</a>; "Data" also counts literal and table '
                      "words, \"Functions\" the cases of the <code>switch</code> statements. Map of {date}.",
        "byte_head": "Class|Bytes|Share",
        "b_thumb code": "Thumb code", "b_literal or table words": "literals and tables", "b_arm code": "ARM code",
        "b_data": "data", "b_padding": "padding", "b_unknown in thumb ranges": "unknown (Thumb ranges)",
        "b_unknown elsewhere": "unknown (elsewhere)", "total": "total",
        "no_attempts": "No attempt waiting.",
        "att_head": "C reading|Header|Assembly source, in the build",
        "att_sum": "{n} file(s) kept out of the build: written and compiled, not yet identical byte for byte. "
                   "They do not count in the figures above.",
        "cov_head": "Category|State|Scope (first sentence)",
        "cov_source": 'Source: the "Coverage" table of <a href="{status_url}">STATUS.md</a> (struck-through text '
                      "removed, scope cut at its first sentence).",
        "s_not-started": "not started", "s_absent-bounded": "absent (bounded)", "s_located": "located",
        "s_decoded": "decoded", "s_exported": "exported", "s_validated": "validated",
        "all_assigned": "Every C file belongs to a page of the wiki.",
        "loose": "<strong>{n} C file(s) without a page:</strong> {names}. Add each name to the "
                 "<code>c_files</code> list of the page about its subject in <code>wiki/wiki.json</code>, "
                 "then build again.",
        "n_cfiles": " · {n} C file(s)",
        "footer": "<footer><p>Blocks generated by <code>scripts/build_wiki.py build</code> from output/code_map.json "
                  "(map of {date}), the decompilation log, STATUS.md and the asset manifests. The text around the "
                  'blocks is written by hand from <a href="{engine_url}">docs/NFSU2_ENGINE.md</a> and the specs; '
                  "where they disagree, those documents decide.</p><p>Images, sounds and models are extracted from "
                  'the cartridge and stay local (untracked folders); see <a href="index.html#regenerer">how to '
                  "regenerate them</a>.</p></footer>",
        "wav_missing": "WAV missing:", "wav_bad": "unreadable WAV header", "mono": "mono", "channels": "{n} channels",
        "unobserved": "use not observed", "module": "Module {n}",
        "fx_head": "Id|Bytes|Hz|Loop|Measured pitch|Listen",
        "fx_placeholder": "reserved (1 byte)", "no": "no", "noise": " (noise)", "effect": "Effect {n}",
        "fx_sum": "{n} entries in the bank, {sound} with a sound (the others are one byte long).",
        "smp_head": "Slot|Start (ROM)|Bytes|Hz|Listen",
        "smp_empty": "empty", "smp_nowav": "no WAV", "sample": "Sample {n}",
        "smp_sum": "The table's {n} slots, {present} WAV present",
        "mdl_head": "Object|Class|Role (manifest)|Vertices|Triangles|GLB",
        "raw": "plain", "textured": "textured",
        "c_car": "car", "c_spoiler": "spoiler", "c_traffic": "traffic", "c_prop": "prop",
        "c_landmark": "landmark", "c_other": "other",
        "mdl_sum": "The bank's {n} objects ({summary})",
        "mdl_source": "Source: models_manifest.json and world_objects_manifest.json. A shape name describes a "
                      "render of the mesh: no string in the cartridge names these objects.",
        "sure": "sure colours", "presentation": "presentation colours",
        "pic_alt": "Picture {n} ({scene}), {w}×{h}", "file_missing": "file missing",
        "backgrounds": "{n} full-screen backgrounds, 240 × 160.",
        "dir_menus": "The menus' directory", "dir_race": "The race's directory",
        "pic_sum": "{name}: {n} pictures, {sure} in sure colours",
        "car": "car", "car_alt": "Atlas of car {n}",
        "m_pictures": "the screen pictures", "m_models": "the model manifests",
        "m_atlases": "the car atlases", "m_renders": "the nine modules' renders (out/audio/renders/)",
        "m_effects": "the effect bank (output/effects.json)", "m_samples": "the samples (out/audio/samples.json)",
    },
}


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def md_inline(text: str) -> str:
    """Escape a Markdown table cell and keep its code spans and bold."""
    text = re.sub(r"~~.*?~~", "", text)
    text = re.sub(r"\(\s+", "(", text)
    out = esc(text.strip())
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", out)
    return re.sub(r"\s{2,}", " ", out).strip()


def fmt_int(value: int, lang: str = "fr") -> str:
    text = f"{value:,}"
    return text.replace(",", " ") if lang == "fr" else text


def fmt_dec(value: float, lang: str = "fr", digits: int = 2) -> str:
    text = f"{value:.{digits}f}"
    return text.replace(".", ",") if lang == "fr" else text


def url(path: str) -> str:
    """Relative URL with forward slashes; spaces and quotes escaped."""
    return path.replace("\\", "/").replace(" ", "%20").replace("'", "%27").replace('"', "%22")


def hex_address(text: str, what: str) -> int:
    try:
        return int(str(text), 16)
    except ValueError as exc:
        raise WikiError(f"{what}: {text!r} is not a hexadecimal address") from exc


def markdown_table(lines: list[str], start: int) -> list[list[str]]:
    """Rows of the Markdown table whose header is at or after ``start``."""
    i = start
    while i < len(lines) and not lines[i].lstrip().startswith("|"):
        i += 1
    rows: list[list[str]] = []
    while i < len(lines) and lines[i].lstrip().startswith("|"):
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            rows.append(cells)
        i += 1
    return rows


def section_lines(text: str, heading: str) -> list[str]:
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == heading:
            end = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
            return lines[i + 1:end]
    raise WikiError(f"heading {heading!r} not found")


# --------------------------------------------------------------------------
# Inputs


@dataclass
class Page:
    file: str
    section: str
    status: str
    title: dict[str, str]
    summary: dict[str, str]
    c_files: list[str]


@dataclass
class Registry:
    languages: list[str]
    title: dict[str, str]
    statuses: dict[str, dict[str, str]]
    sections: list[tuple[str, dict[str, str]]]
    pages: list[Page]
    music_labels: dict[str, dict[str, str]] = field(default_factory=dict)

    def page_path(self, wiki: Path, page: Page, lang: str) -> Path:
        return wiki / page.file if lang == self.languages[0] else wiki / lang / page.file


def _by_language(value: object, languages: list[str], what: str) -> dict[str, str]:
    if not isinstance(value, dict) or any(not isinstance(value.get(lang), str) for lang in languages):
        raise WikiError(f"{what} must give a text for each of {languages}")
    return {lang: value[lang] for lang in languages}


def load_registry(wiki_dir: Path) -> Registry:
    path = wiki_dir / "wiki.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WikiError(f"{path}: missing") from exc
    except json.JSONDecodeError as exc:
        raise WikiError(f"{path}: {exc}") from exc
    if data.get("schema") != SCHEMA:
        raise WikiError(f"{path}: schema must be {SCHEMA!r}")
    languages = data.get("languages")
    if (not isinstance(languages, list) or not languages
            or any(lang not in TEXT for lang in languages) or len(set(languages)) != len(languages)):
        raise WikiError(f"{path}: languages must be a list drawn from {sorted(TEXT)}, the first one at wiki/")
    title = _by_language(data.get("title"), languages, f"{path}: title")
    statuses = {}
    for s in STATUSES:
        statuses[s] = _by_language(data.get("statuses", {}).get(s), languages, f"{path}: status {s!r}")
    sections = [(s["id"], _by_language(s.get("title"), languages, f"{path}: section {s.get('id')!r}"))
                for s in data.get("sections", [])]
    section_ids = {s for s, _ in sections}
    pages: list[Page] = []
    seen_files: set[str] = set()
    seen_c: dict[str, str] = {}
    for raw in data.get("pages", []):
        try:
            page = Page(raw["file"], raw["section"], raw["status"],
                        _by_language(raw.get("title"), languages, f"{path}: page {raw.get('file')!r} title"),
                        _by_language(raw.get("summary"), languages, f"{path}: page {raw.get('file')!r} summary"),
                        list(raw.get("c_files", [])))
        except (KeyError, TypeError) as exc:
            raise WikiError(f"{path}: page entry {raw!r} lacks {exc}") from exc
        if not re.fullmatch(r"[a-z0-9-]+\.html", page.file):
            raise WikiError(f"{path}: page file {page.file!r} must be a plain lower-case .html name")
        if page.file in seen_files:
            raise WikiError(f"{path}: page {page.file} listed twice")
        if page.section not in section_ids:
            raise WikiError(f"{path}: page {page.file} names unknown section {page.section!r}")
        if page.status not in STATUSES:
            raise WikiError(f"{path}: page {page.file} has status {page.status!r}, not one of {STATUSES}")
        for c in page.c_files:
            if c in seen_c:
                raise WikiError(f"{path}: {c} is given to both {seen_c[c]} and {page.file}")
            seen_c[c] = page.file
        seen_files.add(page.file)
        pages.append(page)
    if "index.html" not in seen_files:
        raise WikiError(f"{path}: index.html must be registered")
    labels = {}
    for lang in languages:
        raw_labels = data.get("music_labels", {}).get(lang, {})
        if not isinstance(raw_labels, dict):
            raise WikiError(f"{path}: music_labels.{lang} must be an object")
        labels[lang] = {str(k): str(v) for k, v in raw_labels.items()}
    return Registry(languages, title, statuses, sections, pages, labels)


@dataclass
class CSource:
    name: str
    start: int | None
    end: int | None
    bytes: int | None
    functions: int | None
    subject: str
    in_map: bool
    path: str = ""             # under the project; src/game/<name> when empty


def load_code_map(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise WikiError(f"{path}: missing; run scripts/map_code.py first") from exc
    except json.JSONDecodeError as exc:
        raise WikiError(f"{path}: {exc}") from exc
    needed = {
        "rebuild": dict, "functions": int, "naming": dict, "bytes": dict,
        "modules": list, "c_sources": list, "c_bytes": int, "c_functions": int,
    }
    for key, kind in needed.items():
        if not isinstance(data.get(key), kind):
            raise WikiError(f"{path}: key {key!r} missing or not a {kind.__name__}")
    if "thumb code" not in data["bytes"]:
        raise WikiError(f"{path}: bytes lacks 'thumb code'")
    for entry in data["c_sources"]:
        if not isinstance(entry, dict) or not {"source", "start", "end", "bytes"} <= set(entry):
            raise WikiError(f"{path}: malformed c_sources entry {entry!r}")
        start = hex_address(entry["start"], f"{path} {entry['source']} start")
        end = hex_address(entry["end"], f"{path} {entry['source']} end")
        if not ROM_BASE <= start < end <= ROM_BASE + 0x2000000:
            raise WikiError(f"{path}: {entry['source']} has range {entry['start']}..{entry['end']}")
    for entry in data["modules"]:
        if not isinstance(entry, dict) or not {"module", "start", "end", "bytes"} <= set(entry):
            raise WikiError(f"{path}: malformed modules entry {entry!r}")
    return data


def header_comment(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.match(r"\s*/\*(.*?)\*/", text, re.S)
    if not m:
        return ""
    body = " ".join(line.strip().lstrip("*").strip() for line in m.group(1).splitlines())
    return re.sub(r"\s+", " ", body).strip()


def header_subject(comment: str) -> str:
    m = re.match(r"rom:0x[0-9A-Fa-f]+\.\.0x[0-9A-Fa-f]+\s*--\s*(.*)", comment)
    text = m.group(1) if m else comment
    sentence = re.split(r"(?<=[.;:])\s", text, maxsplit=1)[0]
    return sentence.rstrip(".;:")


def engine_file_table(engine_md: Path) -> dict[str, tuple[int | None, str]]:
    """``docs/NFSU2_ENGINE.md``'s C file table: name -> (functions, subject)."""
    if not engine_md.exists():
        return {}
    result: dict[str, tuple[int | None, str]] = {}
    for line in engine_md.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*`([a-z0-9_]+\.[cs])`\s*\|\s*`[^`]*`\s*\|\s*[\d,]+\s*\|\s*(\d+)\s*\|\s*(.*?)\s*\|\s*$", line)
        if m:
            result[m.group(1)] = (int(m.group(2)), m.group(3))
    return result


def load_c_sources(project: Path, code_map: dict) -> list[CSource]:
    table = engine_file_table(project / "docs" / "NFSU2_ENGINE.md")
    # a function kept in assembly is listed with its attempt (block_attempts), not among the C
    mapped = {Path(e["source"]).name: e for e in code_map["c_sources"]
              if not (e.get("kept") or e.get("packed") or e.get("data"))}
    names = sorted({p.name for p in (project / "src" / "game").glob("*.c")} | set(mapped))
    sources = []
    for name in names:
        entry = mapped.get(name)
        functions, subject = table.get(name, (None, ""))
        rel = entry["source"] if entry else f"src/game/{name}"
        path = project / rel
        if not subject and path.exists():
            subject = esc(header_subject(header_comment(path)))
        else:
            subject = md_inline(subject)
        if entry:
            sources.append(CSource(name, int(entry["start"], 16), int(entry["end"], 16),
                                   int(entry["bytes"]), functions, subject, True, rel))
        else:
            sources.append(CSource(name, None, None, None, functions, subject, False, rel))
    sources.sort(key=lambda s: (s.start is None, s.start or 0, s.name))
    return sources


def load_stages(log: Path) -> list[list[str]]:
    if not log.exists():
        raise WikiError(f"{log}: missing")
    rows = markdown_table(section_lines(log.read_text(encoding="utf-8"), "## Stages"), 0)
    if len(rows) < 2 or len(rows[0]) < 3:
        raise WikiError(f"{log}: the '## Stages' table is empty or has fewer than three columns")
    return rows


def latest_batch(log: Path) -> dict[str, str]:
    """The log's last batch, by its heading; every figure comes from the code map."""
    heads = re.findall(r"^## (Stage 5, [^\n]*batch[^\n]*)$", log.read_text(encoding="utf-8"), re.M)
    return {"heading": heads[-1] if heads else ""}


def load_coverage(status: Path) -> list[tuple[str, str, str]]:
    if not status.exists():
        raise WikiError(f"{status}: missing")
    rows = markdown_table(section_lines(status.read_text(encoding="utf-8"), "## Coverage"), 0)
    if len(rows) < 2:
        raise WikiError(f"{status}: the coverage table is empty")
    out = []
    for row in rows[1:]:
        if len(row) < 3:
            raise WikiError(f"{status}: coverage row {row!r} has fewer than three cells")
        scope = re.sub(r"~~.*?~~", "", row[2])
        scope = re.split(r"(?<=\.)\s", scope.strip(), maxsplit=1)[0]
        if len(scope) > 220:
            scope = scope[:217].rsplit(" ", 1)[0] + "…"
        out.append((row[0].strip("` "), row[1].strip("` "), md_inline(scope)))
    return out


# --------------------------------------------------------------------------
# Media headers (format validation for the check command)


def png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:33]
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise WikiError(f"{path}: not a PNG")
    return struct.unpack(">II", head[16:24])


def wav_info(path: Path) -> tuple[int, int, int, float]:
    """(channels, rate, bits, seconds) of a PCM WAV, from its chunks."""
    data = path.read_bytes()
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise WikiError(f"{path}: not a RIFF/WAVE file")
    pos, fmt, frames_bytes = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        if cid == b"fmt " and size >= 16:
            fmt = struct.unpack("<HHIIHH", data[pos + 8:pos + 24])
        elif cid == b"data":
            if pos + 8 + size > len(data):
                raise WikiError(f"{path}: data chunk runs past the end of the file")
            frames_bytes = size
        pos += 8 + size + (size & 1)
    if fmt is None or frames_bytes is None:
        raise WikiError(f"{path}: fmt or data chunk missing")
    _, channels, rate, _, align, bits = fmt
    if not channels or not rate or not align:
        raise WikiError(f"{path}: empty fmt chunk")
    return channels, rate, bits, frames_bytes / align / rate


def glb_ok(path: Path) -> None:
    head = path.read_bytes()[:12]
    if len(head) < 12 or head[:4] != b"glTF":
        raise WikiError(f"{path}: not a binary glTF")
    version, length = struct.unpack("<II", head[4:12])
    if version != 2 or length != path.stat().st_size:
        raise WikiError(f"{path}: glTF version {version}, declared length {length}")


# --------------------------------------------------------------------------
# Context and blocks


@dataclass
class Context:
    project: Path
    wiki: Path
    registry: Registry
    code_map: dict
    code_map_path: Path
    sources: list[CSource]
    stages: list[list[str]]
    batch: dict[str, str]
    coverage: list[tuple[str, str, str]]
    page: Page | None = None
    lang: str = "en"
    warnings: list[str] = field(default_factory=list)

    @property
    def up(self) -> str:
        """From the page's folder to the project root."""
        return "../" if self.lang == self.registry.languages[0] else "../../"

    def t(self, key: str, **values: object) -> str:
        return TEXT[self.lang][key].format(**values)

    def cols(self, key: str) -> list[str]:
        return TEXT[self.lang][key].split("|")

    def num(self, value: int) -> str:
        return fmt_int(value, self.lang)

    def rel(self, path: Path) -> str:
        """URL of a project file seen from the current page."""
        return url(self.up + path.relative_to(self.project).as_posix())

    def doc(self, relpath: str) -> str:
        return url(self.up + relpath)

    def page_of(self, c_name: str) -> Page | None:
        return next((p for p in self.registry.pages if c_name in p.c_files), None)

    def json(self, relpath: str) -> dict | None:
        path = self.project / relpath
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise WikiError(f"{path}: {exc}") from exc


def missing_note(ctx: Context, what_key: str, command: str) -> str:
    return f'<p class="todo">{ctx.t("missing", what=esc(ctx.t(what_key)), command=esc(command))}</p>'


def head_row(ctx: Context, key: str, numeric: tuple[int, ...] = ()) -> str:
    cells = "".join(f'<th{" class=\"n\"" if i in numeric else ""}>{esc(c)}</th>'
                    for i, c in enumerate(ctx.cols(key)))
    return f"<thead><tr>{cells}</tr></thead>"


def block_nav(ctx: Context) -> str:
    reg = ctx.registry
    page = ctx.page
    switch = []
    for lang in reg.languages:
        name = LANG_NAMES.get(lang, lang)
        if lang == ctx.lang:
            switch.append(f'<strong aria-current="true" lang="{lang}">{esc(name)}</strong>')
            continue
        if ctx.lang == reg.languages[0]:
            target = f"{lang}/{page.file}"
        elif lang == reg.languages[0]:
            target = f"../{page.file}"
        else:
            target = f"../{lang}/{page.file}"
        switch.append(f'<a href="{target}" hreflang="{lang}" lang="{lang}" '
                      "onclick=\"this.href=this.href.split('#')[0]+location.hash\">"
                      f"{esc(name)}</a>")
    up = "" if ctx.lang == reg.languages[0] else "../"          # media.js comes before the first picture of the page
    parts = [f'<script src="{up}media.js"></script>',
             f'<div class="langbar" role="navigation" aria-label="{esc(ctx.t("lang_label"))}">'
             + " · ".join(switch) + "</div>",
             f'<nav class="side" aria-label="{esc(ctx.t("nav_label"))}">',
             f'<a class="brand" href="index.html">{esc(reg.title[ctx.lang])}</a>']
    for sid, stitle in reg.sections:
        pages = [p for p in reg.pages if p.section == sid]
        if not pages:
            continue
        parts.append(f"<h2>{esc(stitle[ctx.lang])}</h2><ul>")
        for p in pages:
            cur = ' aria-current="page"' if page and p.file == page.file else ""
            badge = f'<span class="st st-{p.status}">{esc(reg.statuses[p.status][ctx.lang])}</span>'
            parts.append(f'<li><a href="{p.file}"{cur}><span>{esc(p.title[ctx.lang])}</span>{badge}</a></li>')
        parts.append("</ul>")
    parts.append("</nav>")
    return "\n".join(parts)


def summary_numbers(ctx: Context) -> dict[str, int | str | None]:
    cm = ctx.code_map
    c, kept, packed = int(cm["c_bytes"]), int(cm.get("kept_bytes", 0)), int(cm.get("packed_bytes", 0))
    data = int(cm.get("data_bytes", 0))
    left = cm.get("left_to_listings")
    size = int(cm["rebuild"].get("rebuilt_size", 0))
    return {
        # the map also counts the cases of the switches as functions
        "thumb_functions": int(cm["functions"]) - int(cm.get("seeds", {}).get("switch case", 0)),
        "named": int(cm["naming"].get("named_functions", 0)),
        "c_functions": int(cm["c_functions"]),
        "all_functions": int(cm["c_functions"]) + int(cm.get("kept_functions", 0)),
        "c_bytes": c,
        "c_files": sum(1 for e in cm["c_sources"]
                       if not (e.get("kept") or e.get("packed") or e.get("data"))),
        "kept_functions": int(cm.get("kept_functions", 0)),
        "code": c + kept + packed,
        "data": data,
        "tables": int(cm.get("data_tables", 0)),
        "left": None if left is None else sum(int(length) for _, length in left),
        "rest": size - c - kept - packed - data,
        "identical": bool(cm["rebuild"].get("identical")),
        "sha": str(cm["rebuild"].get("rebuilt_sha256", "")),
    }


def map_date(ctx: Context) -> str:
    stamp = datetime.fromtimestamp(ctx.code_map_path.stat().st_mtime, tz=timezone.utc)
    return stamp.strftime("%Y-%m-%d %H:%M UTC")


def block_progress_summary(ctx: Context) -> str:
    n = summary_numbers(ctx)
    if n["c_bytes"] > n["code"] or n["named"] > n["thumb_functions"] or n["rest"] < 0:
        raise WikiError(f"{ctx.code_map_path}: the counts do not fit together: {n}")
    pct = 100.0 * n["c_bytes"] / n["code"] if n["code"] else 0.0
    pct_txt = fmt_dec(pct, ctx.lang)
    stats = [(n["c_files"], ctx.t("st_files")),
             (n["c_functions"], ctx.t("st_funcs", total=ctx.num(n["all_functions"]))),
             (n["c_bytes"], ctx.t("st_bytes")),
             (n["kept_functions"], ctx.t("st_kept")),
             (n["data"], ctx.t("st_data"))]
    said = [ctx.t("covered", pct=pct_txt, code=ctx.num(n["code"]),
                  ident=ctx.t("identical") if n["identical"] else ctx.t("different"),
                  sha=f"{esc(n['sha'][:8])}…{esc(n['sha'][-4:])}")]
    if n["kept_functions"]:
        said.append(ctx.t("covered_asm", kept=ctx.num(n["kept_functions"])))
    if n["data"]:
        said.append(ctx.t("covered_data", tables=ctx.num(n["tables"]), data=ctx.num(n["data"])))
    if n["left"]:
        said.append(ctx.t("covered_left", left=ctx.num(n["left"])))
    elif n["left"] == 0:
        said.append(ctx.t("covered_zeros", rest=ctx.num(n["rest"])))
    heading = ctx.batch.get("heading")
    return (
        '<div class="stats">'
        + "".join(f"<span><b>{ctx.num(value)}</b>{esc(label)}</span>" for value, label in stats)
        + "</div>"
        f'<div class="bar" role="img" aria-label="{esc(ctx.t("bar_label", pct=pct_txt))}">'
        f'<i style="width:{pct:.2f}%"></i></div>'
        "<p>" + " ".join(said) + "</p>"
        '<p class="source">'
        + ctx.t("summary_source", map_url=ctx.rel(ctx.code_map_path), date=map_date(ctx),
                log_url=ctx.doc("docs/NFSU2_DECOMPILATION.md"),
                batch=ctx.t("last_batch", heading=esc(heading)) if heading else "")
        + "</p>"
    )


def stage_state(ctx: Context, cell: str) -> str:
    """A stage's state and date: the log keeps the figures of the day after a colon."""
    text = re.sub(r"~~.*?~~", "", cell).split(":", 1)[0]
    for word in ("passed", "started"):
        text = text.replace(f"**{word}**", f"**{ctx.t('stage_' + word)}**")
    return md_inline(text)


def block_stages(ctx: Context) -> str:
    _, *rows = ctx.stages
    parts = ['<div class="scroll"><table>', head_row(ctx, "stage_head"), "<tbody>"]
    for row in rows:
        cells = [md_inline(c) for c in row[:2]] + [stage_state(ctx, row[2])]
        parts.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
    parts.append("</tbody></table></div>")
    parts.append('<p class="source">' + ctx.t("stage_source", log_url=ctx.doc("docs/NFSU2_DECOMPILATION.md")) + "</p>")
    return "".join(parts)


def c_rows(ctx: Context, sources: list[CSource], with_page: bool) -> str:
    heads = ctx.cols("c_head")
    if not with_page:
        heads = heads[:-1]
    parts = ['<div class="scroll"><table><thead><tr>'
             + "".join(f'<th{" class=\"n\"" if i in (2, 3) else ""}>{esc(h)}</th>' for i, h in enumerate(heads))
             + "</tr></thead><tbody>"]
    for s in sources:
        rng = (f"<code>0x{s.start:08X}..0x{s.end:08X}</code>" if s.in_map
               else f'<span class="ev ev-todo">{esc(ctx.t("not_in_map"))}</span>')
        funcs = str(s.functions) if s.functions is not None else "—"
        size = ctx.num(s.bytes) if s.bytes is not None else "—"
        link = f'<a href="{ctx.doc(s.path or "src/game/" + s.name)}"><code>{esc(s.name)}</code></a>'
        parts.append(f"<tr><td>{link}</td><td>{rng}</td><td class=\"n\">{size}</td>"
                     f"<td class=\"n\">{funcs}</td><td>{s.subject}</td>")
        if with_page:
            page = ctx.page_of(s.name)
            parts.append(f'<td><a href="{page.file}">{esc(page.title[ctx.lang])}</a></td>' if page
                         else f'<td><span class="ev ev-todo">{esc(ctx.t("unassigned_tag"))}</span></td>')
        parts.append("</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def block_c_files(ctx: Context) -> str:
    return (c_rows(ctx, ctx.sources, with_page=True)
            + '<p class="source">' + ctx.t("c_source", engine_url=ctx.doc("docs/NFSU2_ENGINE.md")) + "</p>")


def block_cfiles(ctx: Context) -> str:
    page = ctx.page
    if page is None or not page.c_files:
        return f"<p>{esc(ctx.t('no_cfiles'))}</p>"
    by_name = {s.name: s for s in ctx.sources}
    present = [by_name[c] for c in page.c_files if c in by_name]
    absent = [c for c in page.c_files if c not in by_name]
    if ctx.lang == ctx.registry.languages[0]:
        for c in absent:
            ctx.warnings.append(f"{page.file}: {c} is registered but is not in src/game nor in the code map")
    out = "<p>" + ctx.t("cfiles_sum", n=len(present), bytes=ctx.num(sum(s.bytes or 0 for s in present)),
                        funcs=sum(s.functions or 0 for s in present)) + "</p>"
    out += c_rows(ctx, present, with_page=False)
    if absent:
        out += (f'<p class="todo"><strong>{esc(ctx.t("not_found"))}</strong> '
                + ", ".join(f"<code>{esc(a)}</code>" for a in absent) + "</p>")
    return out


def block_modules(ctx: Context) -> str:
    parts = ['<div class="scroll"><table>', head_row(ctx, "mod_head", (3, 4, 5, 6, 7, 8)), "<tbody>"]
    for m in ctx.code_map["modules"]:
        b = m["bytes"]
        unknown = int(b.get("unknown in thumb ranges", 0)) + int(b.get("unknown elsewhere", 0))
        data = int(b.get("data", 0)) + int(b.get("literal or table words", 0))
        cells = [int(m.get("functions", 0)), int(m.get("named", 0)), int(b.get("thumb code", 0)),
                 int(b.get("arm code", 0)), data, unknown]
        parts.append(f"<tr><td><code>{esc(m['module'])}</code></td><td><code>{esc(m['start'])}</code></td>"
                     f"<td><code>{esc(m['end'])}</code></td>"
                     + "".join(f'<td class="n">{ctx.num(v)}</td>' for v in cells) + "</tr>")
    parts.append("</tbody></table></div>")
    parts.append('<p class="source">' + ctx.t("mod_source", modules_url=ctx.doc("ghidra/modules.csv"),
                                               date=map_date(ctx)) + "</p>")
    return "".join(parts)


def block_bytes(ctx: Context) -> str:
    total = sum(int(v) for v in ctx.code_map["bytes"].values())
    parts = ["<table>", head_row(ctx, "byte_head", (1, 2)), "<tbody>"]
    for key, value in ctx.code_map["bytes"].items():
        share = 100.0 * int(value) / total if total else 0
        label = TEXT[ctx.lang].get("b_" + key, key)
        parts.append(f"<tr><td>{esc(label)}</td><td class=\"n\">{ctx.num(int(value))}</td>"
                     f"<td class=\"n\">{fmt_dec(share, ctx.lang)} %</td></tr>")
    parts.append(f'<tr><th>{esc(ctx.t("total"))}</th><th class="n">{ctx.num(total)}</th><th></th></tr></tbody></table>')
    return "".join(parts)


def block_attempts(ctx: Context) -> str:
    files = sorted((ctx.project / "docs" / "attempts").glob("*.c"))
    kept = {p: p.read_text(encoding="utf-8") for p in sorted((ctx.project / "src" / "game" / "asm").glob("*.s"))}
    if not files:
        return f"<p>{esc(ctx.t('no_attempts'))}</p>"
    parts = ['<div class="scroll"><table>', head_row(ctx, "att_head"), "<tbody>"]
    for f in files:
        first = re.split(r"(?<=\.)\s", header_comment(f), maxsplit=2)
        text = " ".join(first[:2]) if first else ""
        linked = [f'<a href="{ctx.doc("src/game/asm/" + p.name)}"><code>{esc(p.name)}</code></a>'
                  for p, source in kept.items() if f.name in source]
        parts.append(f'<tr><td><a href="{ctx.doc("docs/attempts/" + f.name)}"><code>{esc(f.name)}</code></a></td>'
                     f"<td>{esc(text)}</td><td>{', '.join(linked)}</td></tr>")
    parts.append("</tbody></table></div>")
    parts.append(f"<p>{ctx.t('att_sum', n=len(files))}</p>")
    return "".join(parts)


def block_coverage(ctx: Context) -> str:
    parts = ['<div class="scroll"><table>', head_row(ctx, "cov_head"), "<tbody>"]
    for cat, state, scope in ctx.coverage:
        label = TEXT[ctx.lang].get("s_" + state, state)
        parts.append(f"<tr><td><code>{esc(cat)}</code></td><td>{esc(label)} "
                     f"<code>{esc(state)}</code></td><td>{scope}</td></tr>")
    parts.append("</tbody></table></div>")
    parts.append('<p class="source">' + ctx.t("cov_source", status_url=ctx.doc("STATUS.md")) + "</p>")
    return "".join(parts)


def block_unassigned(ctx: Context) -> str:
    loose = [s for s in ctx.sources if ctx.page_of(s.name) is None]
    if not loose:
        return f"<p>{esc(ctx.t('all_assigned'))}</p>"
    names = ", ".join(f"<code>{esc(s.name)}</code>" for s in loose)
    return f'<p class="todo">{ctx.t("loose", n=len(loose), names=names)}</p>'


def block_pages_index(ctx: Context) -> str:
    reg = ctx.registry
    parts = []
    for sid, stitle in reg.sections:
        pages = [p for p in reg.pages if p.section == sid and p.file != "index.html"]
        if not pages:
            continue
        parts.append(f"<h3>{esc(stitle[ctx.lang])}</h3><div class=\"cards\">")
        for p in pages:
            nfiles = len([c for c in p.c_files if any(s.name == c for s in ctx.sources)])
            extra = ctx.t("n_cfiles", n=nfiles) if nfiles else ""
            parts.append(
                f'<div class="card"><div class="body"><h3><a href="{p.file}">{esc(p.title[ctx.lang])}</a></h3>'
                f'<p><span class="st st-{p.status} ev">{esc(reg.statuses[p.status][ctx.lang])}</span>{esc(extra)}</p>'
                f"<p>{esc(p.summary[ctx.lang])}</p></div></div>")
        parts.append("</div>")
    return "".join(parts)


def block_footer(ctx: Context) -> str:
    return ctx.t("footer", date=map_date(ctx), engine_url=ctx.doc("docs/NFSU2_ENGINE.md"))


# ---- asset blocks (manifests are optional) --------------------------------


def wav_player(ctx: Context, path: Path, label: str) -> str:
    if not path.exists():
        return (f'<p class="todo"><strong>{esc(ctx.t("wav_missing"))}</strong> '
                f'<code>{esc(path.relative_to(ctx.project).as_posix())}</code></p>')
    try:
        channels, rate, bits, seconds = wav_info(path)
        chans = ctx.t("mono") if channels == 1 else ctx.t("channels", n=channels)
        info = f"{fmt_dec(seconds, ctx.lang, 1)} s · {rate} Hz · {bits} bits · {chans}"
    except WikiError as exc:
        ctx.warnings.append(str(exc))
        info = ctx.t("wav_bad")
    href = ctx.rel(path)
    return (f'<p><small>{esc(info)} · <a href="{href}" download>WAV</a></small></p>'
            f'<audio controls preload="none" src="{href}" aria-label="{esc(label)}"></audio>')


def block_audio_music(ctx: Context) -> str:
    renders = ctx.project / "out" / "audio" / "renders"
    files = sorted(renders.glob("module*.wav"))
    if not files:
        return missing_note(ctx, "m_renders", "python -I scripts/render_audio.py (README)")
    labels = ctx.registry.music_labels.get(ctx.lang, {})
    parts = []
    for f in files:
        idx = f.stem.replace("module", "")
        label = labels.get(idx, esc(ctx.t("unobserved")))
        title = ctx.t("module", n=idx)
        parts.append(f'<section class="track" id="module{esc(idx)}"><h3>{esc(title)}</h3>'
                     f"<p>{label}</p>{wav_player(ctx, f, title)}</section>")
    return "".join(parts)


def block_audio_effects(ctx: Context) -> str:
    data = ctx.json("output/effects.json")
    if not data or not isinstance(data.get("records"), list):
        return missing_note(ctx, "m_effects", "python -I scripts/find_sound_effects.py --rom $gbaRom --check")
    rows = ['<div class="scroll"><table>', head_row(ctx, "fx_head", (0, 1, 2)), "<tbody>"]
    for r in data["records"]:
        rid = int(r["id"])
        wav = ctx.project / "output" / "effects" / f"effect_{rid:02d}.wav"
        if r.get("placeholder"):
            listen = esc(ctx.t("fx_placeholder"))
        elif wav.exists():
            listen = (f'<audio controls preload="none" src="{ctx.rel(wav)}" '
                      f'aria-label="{esc(ctx.t("effect", n=rid))}"></audio>')
        else:
            listen = esc(ctx.t("wav_missing"))
        fund = r.get("fundamental") or {}
        pitch = (f"{fund['hz']:.0f} Hz" + ("" if fund.get("pitched") else ctx.t("noise"))) if fund.get("hz") else "—"
        loop = f"{r['loop_start']}..{r['loop_start'] + r['loop_end']}" if r.get("loops") else ctx.t("no")
        rows.append(f"<tr><td class=\"n\">{rid}</td><td class=\"n\">{ctx.num(int(r['length']))}</td>"
                    f"<td class=\"n\">{ctx.num(int(r['rate']))}</td><td>{esc(loop)}</td><td>{esc(pitch)}</td>"
                    f"<td>{listen}</td></tr>")
    rows.append("</tbody></table></div>")
    sound = sum(1 for r in data["records"] if not r.get("placeholder"))
    return f"<p>{ctx.t('fx_sum', n=len(data['records']), sound=sound)}</p>" + "".join(rows)


def block_audio_samples(ctx: Context) -> str:
    data = ctx.json("out/audio/samples.json")
    if not data or not isinstance(data.get("samples"), list):
        return missing_note(ctx, "m_samples", "python -I scripts/extract_audio_samples.py (README)")
    rows = ['<div class="scroll"><table>', head_row(ctx, "smp_head", (0, 2, 3)), "<tbody>"]
    present = 0
    for s in data["samples"]:
        idx = int(s["index"])
        wav = ctx.project / "out" / "audio" / "samples" / f"sample_{idx:02d}.wav"
        if wav.exists():
            present += 1
            listen = (f'<audio controls preload="none" src="{ctx.rel(wav)}" '
                      f'aria-label="{esc(ctx.t("sample", n=idx))}"></audio>')
        else:
            listen = esc(ctx.t("smp_empty") if s.get("empty") else ctx.t("smp_nowav"))
        start = f"<code>rom:{esc(s['start'])}</code>" if s.get("start") else "—"
        length = ctx.num(int(s["length"])) if s.get("length") is not None else "—"
        rate = esc(s["wav_rate"]) if s.get("wav_rate") is not None else "—"
        rows.append(f"<tr><td class=\"n\">{idx}</td><td>{start}</td>"
                    f"<td class=\"n\">{length}</td><td class=\"n\">{rate}</td><td>{listen}</td></tr>")
    rows.append("</tbody></table></div>")
    return (f"<details><summary>{esc(ctx.t('smp_sum', n=len(data['samples']), present=present))}</summary>"
            + "".join(rows) + "</details>")


def block_models_table(ctx: Context) -> str:
    models = ctx.json("assets/native/models/models_manifest.json")
    world = ctx.json("assets/native/models/world_objects_manifest.json")
    if not models or not world:
        return missing_note(ctx, "m_models", "python -I scripts/extract_models.py --rom $gbaRom --output assets/native/models")
    roles = {o["index"]: o for o in world.get("objects", [])}
    counts: dict[str, int] = {}
    rows = ['<div class="scroll"><table>', head_row(ctx, "mdl_head", (0, 3, 4)), "<tbody>"]
    base = ctx.project / "assets" / "native" / "models"
    for o in models["objects"]:
        idx = int(o["index"])
        role = roles.get(idx, {}).get("role", {})
        cls = role.get("class", "?")
        counts[cls] = counts.get(cls, 0) + 1
        links = []
        for key, label in (("glb", "raw"), ("textured_glb", "textured")):
            entry = o.get(key)
            if entry and entry.get("file") and (base / entry["file"]).exists():
                links.append(f'<a href="{ctx.rel(base / entry["file"])}">{esc(ctx.t(label))}</a>')
        wentry = roles.get(idx, {}).get("glb")
        if wentry and (base / wentry["file"]).exists():
            links.append(f'<a href="{ctx.rel(base / wentry["file"])}">{esc(ctx.t("textured"))}</a>')
        exp = o.get("exported", {})
        rows.append(f"<tr><td class=\"n\">{idx}</td><td>{esc(TEXT[ctx.lang].get('c_' + cls, cls))}</td>"
                    f"<td>{esc(role.get('name', ''))}</td><td class=\"n\">{exp.get('vertex_count', '—')}</td>"
                    f"<td class=\"n\">{exp.get('triangle_count', '—')}</td><td>{' · '.join(links) or '—'}</td></tr>")
    rows.append("</tbody></table></div>")
    summary = ", ".join(f"{n} {TEXT[ctx.lang].get('c_' + c, c)}" for c, n in sorted(counts.items(), key=lambda kv: -kv[1]))
    return (f"<details><summary>{esc(ctx.t('mdl_sum', n=len(models['objects']), summary=summary))}</summary>"
            + "".join(rows) + f'<p class="source">{esc(ctx.t("mdl_source"))}</p></details>')


def picture_figure(ctx: Context, folder: Path, row: dict, scene: str) -> str:
    path = folder / row["file"]
    w, h = row.get("size", ["?", "?"])
    sure = ctx.t("sure") if row.get("colours_sure") else ctx.t("presentation")
    alt = ctx.t("pic_alt", n=row["index"], scene=scene, w=w, h=h)
    if not path.exists():
        return f"<figure><figcaption>{esc(alt)} — {esc(ctx.t('file_missing'))}</figcaption></figure>"
    return (f'<figure><a href="{ctx.rel(path)}"><img loading="lazy" src="{ctx.rel(path)}" alt="{esc(alt)}"></a>'
            f"<figcaption>{row['index']} · {w}×{h} · {esc(row.get('storage', ''))} · {esc(sure)}</figcaption></figure>")


def block_pictures_backgrounds(ctx: Context) -> str:
    data = ctx.json("assets/native/screen_pictures/screen_pictures_manifest.json")
    if not data:
        return missing_note(ctx, "m_pictures", "python -I scripts/export_screen_pictures.py (README)")
    folder = ctx.project / "assets" / "native" / "screen_pictures" / "menus"
    rows = [r for r in data["scenes"]["menus"]["rows"] if list(r.get("size", [])) == [240, 160]]
    figs = "".join(picture_figure(ctx, folder, r, "menus") for r in rows)
    return f'<p>{esc(ctx.t("backgrounds", n=len(rows)))}</p><div class="shots">{figs}</div>'


def block_pictures_all(ctx: Context) -> str:
    data = ctx.json("assets/native/screen_pictures/screen_pictures_manifest.json")
    if not data:
        return missing_note(ctx, "m_pictures", "python -I scripts/export_screen_pictures.py (README)")
    out = []
    for scene, info in data["scenes"].items():
        folder = ctx.project / "assets" / "native" / "screen_pictures" / scene
        rows = info["rows"]
        sure = sum(1 for r in rows if r.get("colours_sure"))
        name = TEXT[ctx.lang].get("dir_" + scene, scene)
        figs = "".join(picture_figure(ctx, folder, r, scene) for r in rows)
        out.append(f"<details><summary>{esc(ctx.t('pic_sum', name=name, n=len(rows), sure=sure))}</summary>"
                   f'<div class="gallery">{figs}</div></details>')
    return "".join(out)


def block_car_atlases(ctx: Context) -> str:
    folder = ctx.project / "assets" / "native" / "car_texture"
    files = sorted(folder.glob("car??_atlas_*.png"))
    if not files:
        return missing_note(ctx, "m_atlases", "python -I scripts/build_car_texture.py ... --all-cars (assets/README.md)")
    figs = []
    for f in files:
        car = f.name[3:5]
        offset = f.stem.split("_")[-1]
        figs.append(f'<figure><a href="{ctx.rel(f)}"><img loading="lazy" src="{ctx.rel(f)}" '
                    f'alt="{esc(ctx.t("car_alt", n=car))}"></a><figcaption>{esc(ctx.t("car"))} {car} · '
                    f"<code>rom:0x{esc(offset)}</code></figcaption></figure>")
    return f'<div class="shots">{"".join(figs)}</div>'


BLOCKS = {
    "progress-summary": block_progress_summary,
    "stages": block_stages,
    "c-files": block_c_files,
    "cfiles": block_cfiles,
    "modules": block_modules,
    "bytes": block_bytes,
    "attempts": block_attempts,
    "coverage": block_coverage,
    "unassigned": block_unassigned,
    "pages-index": block_pages_index,
    "footer": block_footer,
    "audio-music": block_audio_music,
    "audio-effects": block_audio_effects,
    "audio-samples": block_audio_samples,
    "models-table": block_models_table,
    "pictures-backgrounds": block_pictures_backgrounds,
    "pictures-all": block_pictures_all,
    "car-atlases": block_car_atlases,
}
BLOCKS |= {name: lambda ctx, name=name: wiki_tables.render(ctx.project, ctx.lang, name) for name in wiki_tables.BLOCKS}


# --------------------------------------------------------------------------
# Build


def fill_page(ctx: Context, text: str, name: str) -> str:
    opens = OPEN_MARKER.findall(text)
    closes = CLOSE_MARKER.findall(text)
    if opens != closes:
        raise WikiError(f"{name}: generated-block markers do not pair up: opened {opens}, closed {closes}")
    if "nav" not in opens:
        raise WikiError(f"{name}: no <!-- wiki:nav --> block")
    declared = re.search(r'<html[^>]*\blang="([a-z-]+)"', text)
    if not declared or declared.group(1) != ctx.lang:
        raise WikiError(f"{name}: <html lang> must be {ctx.lang!r} for a page in that language")

    def replace(m: re.Match) -> str:
        if m.group(1) != m.group(4):
            raise WikiError(f"{name}: block {m.group(1)!r} closed by {m.group(4)!r}")
        if m.group(1) == "nav":
            body = block_nav(ctx)
        else:
            block = m.group(2)
            if block not in BLOCKS:
                raise WikiError(f"{name}: unknown generated block {block!r}")
            try:
                body = BLOCKS[block](ctx)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
                raise WikiError(f"{name}: block {block!r}: malformed input ({type(exc).__name__}: {exc})") from exc
        return f"<!-- wiki:{m.group(1)} -->\n{body}\n<!-- /wiki:{m.group(1)} -->"

    result = MARKER.sub(replace, text)
    if len(MARKER.findall(result)) != len(opens):
        raise WikiError(f"{name}: nested or overlapping generated blocks")
    return result


def make_context(project: Path, code_map_path: Path | None = None) -> Context:
    wiki = project / "wiki"
    registry = load_registry(wiki)
    cm_path = code_map_path or project / "output" / "code_map.json"
    code_map = load_code_map(cm_path)
    log = project / "docs" / "NFSU2_DECOMPILATION.md"
    return Context(project, wiki, registry, code_map, cm_path,
                   load_c_sources(project, code_map), load_stages(log), latest_batch(log),
                   load_coverage(project / "STATUS.md"))


def build(project: Path, code_map_path: Path | None = None) -> tuple[list[str], list[str]]:
    """Fill every registered page in every language; returns (pages written, warnings)."""
    ctx = make_context(project, code_map_path)
    reg = ctx.registry
    filled: dict[Path, str] = {}
    for lang in reg.languages:
        ctx.lang = lang
        for page in reg.pages:
            path = reg.page_path(ctx.wiki, page, lang)
            name = path.relative_to(ctx.wiki).as_posix()
            if not path.exists():
                raise WikiError(f"{path}: registered in wiki.json but missing")
            ctx.page = page
            filled[path] = fill_page(ctx, path.read_text(encoding="utf-8"), name)
        folder = ctx.wiki if lang == reg.languages[0] else ctx.wiki / lang
        registered = {p.file for p in reg.pages}
        for extra in sorted(folder.glob("*.html")):
            if extra.name not in registered:
                ctx.warnings.append(f"{extra.relative_to(ctx.wiki).as_posix()}: not registered in wiki.json")
    written = []
    for path, text in filled.items():
        if path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8", newline="\n")
            written.append(path.relative_to(ctx.wiki).as_posix())
    loose = [s.name for s in ctx.sources if ctx.page_of(s.name) is None]
    if loose:
        ctx.warnings.append("C files without a wiki page: " + ", ".join(loose))
    return written, ctx.warnings


# --------------------------------------------------------------------------
# Check


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if value is None:
                continue
            if key in ("href", "src", "poster"):
                self.links.append((tag, value))
            elif key in ("id", "name") and (key == "id" or tag == "a"):
                self.ids.add(value)


def parse_html(path: Path) -> _Links:
    parser = _Links()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser


def named_addresses(project: Path) -> dict[str, str]:
    """``sub_08XXXXXX`` of every function ``ghidra/symbols.csv`` names, if the project has one."""
    path = project / "ghidra" / "symbols.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as handle:
        return {f"sub_{row['address'][2:].upper()}": row["name"] for row in csv.DictReader(handle)
                if row["type"] in ("thumb_func", "arm_func")}


def check(project: Path, strict: bool = False) -> dict:
    """Resolve every local link of the wiki in every language; returns a report dict."""
    wiki = project / "wiki"
    reg = load_registry(wiki)
    pages = sorted(p for p in wiki.rglob("*.html") if "media" not in p.relative_to(wiki).parts)
    parsed = {p.resolve(): parse_html(p) for p in pages}
    errors: list[str] = []
    media_missing: list[str] = []
    media_checked = {"png": 0, "wav": 0, "glb": 0}
    seen_media: set[Path] = set()
    graph: dict[Path, set[Path]] = {p: set() for p in parsed}
    links_total = 0
    for lang in reg.languages:
        for page in reg.pages:
            if not reg.page_path(wiki, page, lang).exists():
                errors.append(f"{reg.page_path(wiki, page, lang).relative_to(wiki).as_posix()}: missing")
    for page, info in parsed.items():
        label = page.relative_to(wiki.resolve()).as_posix()
        for tag, raw in info.links:
            parts = urlsplit(raw)
            if parts.scheme or raw.startswith("//"):
                continue
            links_total += 1
            target = page if not parts.path else (page.parent / unquote(parts.path)).resolve()
            name = f"{label}: {raw}"
            if not target.exists():
                try:
                    rel = target.relative_to(project.resolve()).as_posix()
                except ValueError:
                    errors.append(f"{name} points outside the project")
                    continue
                if any(rel == d or rel.startswith(d + "/") for d in MEDIA_DIRS):
                    media_missing.append(name)
                else:
                    errors.append(f"{name} does not exist")
                continue
            if target.suffix == ".html" and target in parsed:
                graph[page].add(target)
                if parts.fragment and unquote(parts.fragment) not in parsed[target].ids:
                    errors.append(f"{name}: no element with id {parts.fragment!r}")
            elif parts.fragment and target.suffix == ".html":
                errors.append(f"{name}: fragment into a page outside the wiki")
            if target in seen_media or not target.is_file():
                continue
            seen_media.add(target)
            try:
                if target.suffix == ".png":
                    png_size(target)
                    media_checked["png"] += 1
                elif target.suffix == ".wav":
                    wav_info(target)
                    media_checked["wav"] += 1
                elif target.suffix == ".glb":
                    glb_ok(target)
                    media_checked["glb"] += 1
            except WikiError as exc:
                errors.append(f"{name}: {exc}")
    names = named_addresses(project)
    for page in parsed:
        cited = set(re.findall(r"\bsub_0[0-9A-Fa-f]{7}\b", page.read_text(encoding="utf-8")))
        errors += [f"{page.relative_to(wiki.resolve()).as_posix()}: {c} is named {names[c.upper().replace('SUB', 'sub')]}"
                   for c in sorted(cited) if c.upper().replace("SUB", "sub") in names]
    index = (wiki / "index.html").resolve()
    reached, todo = {index}, [index]
    while todo:
        for nxt in graph.get(todo.pop(), ()):
            if nxt not in reached:
                reached.add(nxt)
                todo.append(nxt)
    for page in parsed:
        if page not in reached:
            errors.append(f"{page.relative_to(wiki.resolve()).as_posix()}: not reachable from index.html")
    if strict:
        errors += [f"{m} (media missing)" for m in media_missing]
    return {"pages": len(pages), "links": links_total, "errors": errors,
            "media_missing": media_missing, "media_checked": media_checked}


# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    default_project = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="fill the generated blocks of every wiki page")
    b.add_argument("--project", type=Path, default=default_project)
    b.add_argument("--code-map", type=Path, default=None, help="default: output/code_map.json")
    c = sub.add_parser("check", help="resolve every local link and read media headers")
    c.add_argument("--project", type=Path, default=default_project)
    c.add_argument("--strict", action="store_true", help="a missing media file is an error")
    c.add_argument("--report", type=Path, default=None, help="write the report as JSON here")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            written, warnings = build(args.project.resolve(), args.code_map)
            print(f"pages rewritten: {len(written)}" + (f" ({', '.join(written)})" if written else ""))
            for w in warnings:
                print(f"warning: {w}")
            return 0
        report = check(args.project.resolve(), args.strict)
    except WikiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"pages: {report['pages']}, local links: {report['links']}, media read: {report['media_checked']}")
    for m in report["media_missing"]:
        print(f"{'error' if args.strict else 'warning'}: media missing: {m}")
    for e in report["errors"]:
        if not e.endswith("(media missing)"):
            print(f"error: {e}")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
