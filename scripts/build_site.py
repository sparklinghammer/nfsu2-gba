"""Make the HTML wiki a web site: one folder that any host can serve, with nothing beside it.

In the published repository, the pages of ``wiki/`` lead to the sources and the documents beside them, and show media
that each reader writes from their own cartridge. On a host the folder stands alone, so this writes a copy where:

- a link to a file of the repository goes to that file on GitHub;
- the screenshots and the drawings (``screenshots/``) are there, and so is every page in both languages;
- a picture, a sound or a model of the game, which must not be published, leaves a quiet frame or a word in its place,
  and one line at the top of the page says where to read how to have it: no request that fails, no link that is dead.

    python scripts/build_site.py                    # site/, made to be put online

``--source`` is the published repository: this one, or in the project where it is prepared, ``github/``. The output is
written again whole; one that holds a file this script did not write is refused. The standard library alone.
"""
from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/sparklinghammer/nfsu2-gba"
GAME = ("assets/", "out/", "output/", "build/")
LEFT = {"README.md", "wiki.json", ".gitignore"}         # of wiki/, for those who write it
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E"
        "%3Crect width='16' height='16' rx='3' fill='%230c1116'/%3E"
        "%3Cpath d='M3 12 8 4l5 8' fill='none' stroke='%23ffd24c' "
        "stroke-width='2.4'/%3E%3C/svg%3E")
MADE = ".site-files.json"                               # what this script wrote, in the output
WORDS = {
    "en": {"frame": "from the cartridge",
           "line": "Some pictures, sounds or models of this page are data of the game and are not published. "
                   '<a href="{readme}">The repository</a> says how to have them from your own cartridge.',
           "readme": "README.md"},
    "fr": {"frame": "dans la cartouche",
           "line": "Des images, des sons ou des modèles de cette page sont des données du jeu et ne sont pas publiés. "
                   '<a href="{readme}">Le dépôt</a> dit comment les obtenir depuis votre cartouche.',
           "readme": "README.fr.md"}}


class SiteError(Exception):
    """The site cannot be made as asked."""


def online(place: str, source: Path, anchor: str = "") -> str | None:
    """The address on GitHub of a file or a folder of the repository; None when it has neither."""
    kind = "blob" if (source / place).is_file() else "tree" if (source / place).is_dir() else None
    return f"{REPOSITORY}/{kind}/main/{quote(place)}{anchor}" if kind else None


class Page:
    """One page on its way to the site."""

    def __init__(self, name: str, source: Path) -> None:
        self.name, self.source = name, source
        self.folder = posixpath.dirname(name)
        self.words = WORDS["fr" if name.startswith("fr/") else "en"]
        self.absent = 0                                 # the media that the page would show

    def place(self, target: str) -> tuple[str, str]:
        """Where a link leads from the repository's root, and its anchor."""
        path, mark, anchor = html.unescape(target).partition("#")
        there = posixpath.normpath(posixpath.join("wiki", self.folder, unquote(path)))
        return there + "/" * path.endswith("/"), mark + anchor

    def game(self, target: str) -> str | None:
        """The place of a file that comes out of the cartridge, or None for any other link."""
        place = self.place(target)[0]
        return place if not re.match(r"[a-z]+:|#", target) and place.startswith(GAME) else None

    def shown(self, match: re.Match) -> str:
        """A picture or a sound."""
        place = self.game(match["src"])
        if place is None:
            return match[0]
        self.absent += 1
        frame = self.words["frame"]
        if match[0].startswith("<audio"):
            return f"<em>{frame}</em>"
        alt = re.search(r'\balt="([^"]*)"', match[0])
        said = f' role="img" aria-label="{alt[1]} ({frame})"' if alt and alt[1] else ""
        return f'<span class="absent"{said}>{frame}</span>'

    def link(self, match: re.Match) -> str:
        target = match["href"]
        if re.match(r"[a-z]+:|#", target):
            return match[0]
        place, anchor = self.place(target)
        if place.startswith(GAME):
            return self.medium(match, place)
        if place.startswith("wiki/") and place.removeprefix("wiki/") not in LEFT:
            return match[0]                             # wiki/ is the site's root: these stay as they are
        address = online(place.rstrip("/"), self.source, anchor)
        if address is None:
            raise SiteError(f"{self.name}: a link leads nowhere: {target}")
        return match[0].replace(f'href="{target}"', f'href="{html.escape(address)}"')

    def medium(self, match: re.Match, place: str) -> str:
        """A link to a file that comes out of the cartridge: its words alone."""
        return match["words"]

    def garage(self, match: re.Match) -> str:
        """The 3D garage, which is made of the game's data: the picture below it stands for it."""
        self.absent += 1
        return ""

    def made(self, text: str) -> str:
        """The page of the site."""
        text = re.sub(r'<img\b[^>]*?\bsrc="(?P<src>[^"]+)"[^>]*>', self.shown, text)
        text = re.sub(r'<audio\b[^>]*?\bsrc="(?P<src>[^"]+)"[^>]*>.*?</audio>', self.shown, text, flags=re.S)
        text = re.sub(r'<a\b[^>]*?\bhref="(?P<href>[^"]*)"[^>]*>(?P<words>.*?)</a>', self.link, text, flags=re.S)
        text = re.sub(r'<div\b[^>]*?\bdata-files="(?P<files>[^"]+)"[^>]*>.*?</div>\n?(?:<script\b[^>]*></script>\n?)?',
                      self.garage, text, flags=re.S)
        if self.absent:
            line = self.words["line"].format(readme=online(self.words["readme"], self.source))
            text = text.replace("</h1>\n", f'</h1>\n<p class="notice">{line}</p>\n', 1)
        intro = re.search(r'<p class="intro">(.*?)</p>', text, re.S)
        if intro:                                       # what a search engine shows of the page
            words = " ".join(html.unescape(re.sub(r"<[^>]+>", "", intro[1])).split())
            words = words if len(words) <= 155 else words[:155].rsplit(" ", 1)[0] + "…"
            text = text.replace("<title>", f'<meta name="description" content="{html.escape(words)}">\n<title>', 1)
        text = text.replace("</head>", f'<link rel="icon" href="{ICON}"></head>', 1)
        return text


def site(source: Path, page_of: type[Page] = Page) -> dict[str, bytes]:
    """Every file of the site."""
    root = source / "wiki"
    if not (root / "index.html").is_file() or not (root / "screenshots").is_dir():
        raise SiteError(f"{source} is not the published repository: scripts/build_release.py makes it")
    files = {}
    for path in sorted(path for path in root.rglob("*") if path.is_file()):
        name = path.relative_to(root).as_posix()
        if name not in LEFT:
            content = path.read_bytes()
            files[name] = (page_of(name, source).made(content.decode("utf-8")).encode("utf-8")
                           if name.endswith(".html") else content)
    return files


def dead_links(files: dict[str, bytes]) -> list[str]:
    """The links and the pictures of the site that lead to no file of it, or to an anchor that is not there."""
    dead = []
    pages = {name: content.decode("utf-8") for name, content in files.items() if name.endswith(".html")}
    marks = {name: set(re.findall(r'\bid="([^"]+)"', text)) for name, text in pages.items()}
    for name, text in pages.items():
        for target in re.findall(r'\b(?:src|href)="([^"]*)"', text):
            if re.match(r"[a-z]+:", target):
                continue
            path, _, anchor = html.unescape(target).partition("#")
            place = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(path))) if path else name
            if place not in files or anchor and place in marks and unquote(anchor) not in marks[place]:
                dead.append(f"{name}: {target}")
    return dead


def write(files: dict[str, bytes], output: Path) -> None:
    """The site in place of the one before it."""
    listed = output / MADE
    before = set(json.loads(listed.read_text(encoding="utf-8"))) if listed.is_file() else set()
    there = {path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file()}
    strange = sorted(there - before - {MADE})
    if strange:
        raise SiteError(f"{output} holds files that this script did not write: {', '.join(strange[:5])}")
    for name in before - set(files):
        (output / name).unlink(missing_ok=True)
    for name, content in files.items():
        (output / name).parent.mkdir(parents=True, exist_ok=True)
        (output / name).write_bytes(content)
    output.mkdir(parents=True, exist_ok=True)
    listed.write_text(json.dumps(sorted(files)), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    here = (PROJECT_ROOT / "wiki" / "screenshots").is_dir()
    parser.add_argument("--source", type=Path, default=PROJECT_ROOT if here else PROJECT_ROOT / "github")
    parser.add_argument("--output", type=Path, help="site/ in the source if not given")
    args = parser.parse_args(argv)
    source = args.source.resolve()
    output = args.output or source / "site"
    try:
        files = site(source)
        dead = dead_links(files)
        if dead:
            raise SiteError("\n".join([f"{len(dead)} dead links:", *dead[:40]]))
        write(files, output)
    except (SiteError, OSError, UnicodeDecodeError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{len(files)} files, {sum(map(len, files.values())) / 1e6:.1f} MB, in {output}: ready to be put online")
    return 0


if __name__ == "__main__":
    sys.exit(main())
