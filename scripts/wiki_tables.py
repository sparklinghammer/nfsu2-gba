"""The wiki's tables of the game's data, read from the C sources: cars, tracks, events, states, screens...

``build_wiki.py`` puts them in the pages, so a table there follows its source. The sources are the ones the build
links (``src/data/*.c``) and the enumerations they use (``include/*.h``); nothing is read from a cartridge. The
roles are written here, in each language, by name: a name the sources gain and that has no role here stops the
build, rather than leaving a hole in a page.

Each function takes the project's folder and the language, and answers the rows of a table, as HTML cells.
"""

from __future__ import annotations

import html
import re
from pathlib import Path


class TableError(ValueError):
    """A source is not written as expected."""


def source(project: Path, name: str) -> str:
    return (project / name).read_text(encoding="utf-8")


def body(text: str, table: str) -> str:
    """What stands between the braces of a C table."""
    found = re.search(rf"\b{table}(?:\[[^\]]*\])+ *=\s*\{{", text)
    if not found:
        raise TableError(f"no table {table}")
    depth, start = 1, found.end()
    for at in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        if not depth:
            return text[start:at]
    raise TableError(f"{table} is not closed")


def enumeration(text: str, prefix: str) -> dict[str, int]:
    """The numbers of an enumeration's names, in order, from its first name with ``prefix``."""
    for block in re.findall(r"\benum\b\s*\w*\s*\{(.*?)\}", re.sub(r"/\*.*?\*/", "", text, flags=re.S), re.S):
        numbers: dict[str, int] = {}
        following = 0
        for name, value in re.findall(r"(\w+)(?:\s*=\s*(-?\w+))?\s*(?:,|$)", block.strip()):
            following = int(value, 0) if value else following
            numbers[name] = following
            following += 1
        if any(name.startswith(prefix) for name in numbers):
            return numbers
    raise TableError(f"no enumeration of {prefix}")


def named_rows(text: str, table: str) -> dict[str, str]:
    """``[NAME] = Routine`` lines, without the casts."""
    rows = dict(re.findall(r"\[(\w+)\] = (?:\(\w+\))?(\w+)", body(text, table)))
    if not rows:
        raise TableError(f"{table} has no row")
    return rows


def role(roles: dict[str, tuple[str, str]], name: str, lang: str) -> str:
    if name not in roles:
        raise TableError(f"{name} has no role in wiki_tables.py")
    return html.escape(roles[name][lang != "fr"], quote=False)


def code(text: object) -> str:
    return f"<code>{html.escape(str(text))}</code>"


def words(name: str) -> str:
    """OLD_CITY as it is read: Old City."""
    return name.replace("_", " ").title().replace("Citys", "City's")


# ---- the program: states, screens, dialogs, entities

STATES = {
    "STATE_LOGOS": ("les deux logos du départ", "the two logos at the start"),
    "STATE_TITLE": ("l'écran-titre et son film", "the title screen and its film"),
    "STATE_LANGUAGE": ("le choix de la langue", "the choice of the language"),
    "STATE_NAME_ENTRY": ("la saisie du nom", "the player's name"),
    "STATE_FRONT_END_FIRST": ("les menus au démarrage, ou après les dialogues du mode underground",
                              "the menus at the start, or after the underground mode's dialogs"),
    "STATE_UNUSED_5": ("rien ne le demande", "nothing asks for it"),
    "STATE_RESULTS": ("les résultats d'une course", "a race's results"),
    "STATE_CREDITS": ("le générique", "the credits"),
    "STATE_GARAGE": ("le garage", "the garage"),
    "STATE_EMPTY": ("ses deux routines ne font rien", "its two routines do nothing"),
    "STATE_PAUSE": ("la pause d'une course et ses options", "a race's pause and its options"),
    "STATE_DIALOGS_OPEN": ("ouvre le suivant sur son premier dialogue", "opens the next one on its first dialog"),
    "STATE_DIALOGS": ("les dialogues du mode underground", "the underground mode's dialogs"),
    "STATE_LEGAL": ("les mentions légales", "the legal notices"),
    "STATE_FRONT_END": ("les menus, sur l'écran demandé", "the menus, on the screen asked for"),
    "STATE_FRONT_END_BACK": ("les menus, le curseur gardé", "the menus, with the cursor kept"),
    "STATE_UNDERGROUND_TITLE": ("le titre du mode underground", "the underground mode's title"),
}

SCREENS = {
    "SCREEN_MAIN_MENU": ("le menu principal", "the main menu"),
    "SCREEN_RACE_NOW": ("course au hasard ou à la carte", "a random race, or one's own"),
    "SCREEN_RACE_TYPE": ("le genre de la course", "the kind of race"),
    "SCREEN_TRACK_CHOICE": ("le choix du circuit", "the choice of the track"),
    "SCREEN_CUSTOM_RACE": ("les réglages de la course à la carte", "the settings of one's own race"),
    "SCREEN_EVENT_EDITOR": ("l'éditeur d'épreuves des auteurs", "the makers' event editor"),
    "SCREEN_OPTIONS": ("les options", "the options"),
    "SCREEN_AUDIO": ("le volume", "the volumes"),
    "SCREEN_SETTINGS": ("les réglages d'une course", "a race's settings"),
    "SCREEN_LANGUAGE": ("la langue", "the language"),
    "SCREEN_CREDITS": ("le passage au générique", "the way to the credits"),
    "SCREEN_MINI_GAMES": ("les quatre mini-jeux", "the four mini-games"),
    "SCREEN_CAR_MENU": ("le menu du garage", "the garage's menu"),
    "SCREEN_PERFORMANCE": ("les pièces de performance", "the performance parts"),
    "SCREEN_PACKAGE_GROUP": ("un groupe de pièces", "a group of parts"),
    "SCREEN_CHALLENGE": ("UNDERGROUND CHALLENGE, le menu de la carrière",
                         "UNDERGROUND CHALLENGE, the career's menu"),
    "SCREEN_CIRCUIT": ("les trois niveaux de circuits", "the three levels of circuits"),
    "SCREEN_EVENTS": ("les épreuves d'un mode", "a mode's events"),
    "SCREEN_EVENT_INFO": ("la fiche d'une épreuve", "an event's sheet"),
    "SCREEN_AFTER_EVENT": ("recommencer, continuer ou quitter", "restart, go on or quit"),
    "SCREEN_NAME_ENTRY": ("la saisie du nom", "the player's name"),
    "SCREEN_RACE_PAUSE": ("quatre lignes où rien n'est dessiné", "four rows with nothing drawn"),
    "SCREEN_ENGINE_TUNING": ("mini-jeu Engine Tuning", "the Engine Tuning mini-game"),
    "SCREEN_NITROUS_TUNING": ("mini-jeu Nitrous Tuning", "the Nitrous Tuning mini-game"),
    "SCREEN_PROFILE": ("le profil", "the profile"),
    "SCREEN_VIEW_PROFILE": ("la licence", "the license"),
    "SCREEN_EDIT_LICENSE": ("la licence à modifier", "the license to change"),
    "SCREEN_AGE": ("l'âge", "the age"),
    "SCREEN_PRESSURE_TUNING": ("mini-jeu Pressure Tuning", "the Pressure Tuning mini-game"),
    "SCREEN_DYNO_RUN": ("mini-jeu Dyno Run", "the Dyno Run mini-game"),
    "SCREEN_PLAYER_STATS": ("les statistiques du joueur", "the player's statistics"),
    "SCREEN_ENGINE_TUNING_RESULTS": ("le record d'un mini-jeu, puis la pièce gagnée",
                                     "a mini-game's record, then the part it wins"),
    "SCREEN_MINI_GAME_RULES": ("les règles d'un mini-jeu", "a mini-game's rules"),
    "SCREEN_LINK_SETUP": ("créer ou rejoindre une partie à deux", "make or join a two-player game"),
    "SCREEN_LOBBY": ("les joueurs reliés, avant la course", "the linked players, before the race"),
    "SCREEN_HIGH_SCORES": ("les records", "the records"),
    "SCREEN_PRESSURE_TUNING_RESULTS": ("le résultat de Pressure Tuning", "Pressure Tuning's result"),
    "SCREEN_DYNO_RUN_RESULTS": ("le résultat de Dyno Run", "Dyno Run's result"),
    "SCREEN_LINK_ERROR": ("la liaison perdue", "the link lost"),
    "SCREEN_CHALLENGE_LIST": ("les épreuves de la carrière, par genre", "the career's events, by kind"),
    "SCREEN_MINI_GAME_PAUSE": ("la pause d'un mini-jeu", "a mini-game's pause"),
    "SCREEN_RANDOM_RACE": ("la course tirée au hasard", "the race drawn at random"),
}

DIALOGS = {
    "DIALOG_START": ("une nouvelle partie, ou celle gardée", "a new game, or the one kept"),
    "DIALOG_INTRO": ("un texte qui défile, puis une nouvelle partie", "a text that scrolls, then a new game"),
    "DIALOG_EXIT": ("retour direct au garage", "straight back to the garage"),
    "DIALOG_MENU": ("le menu du mode", "the mode's menu"),
    "DIALOG_RIVALS": ("les rivaux d'un mode", "a mode's rivals"),
    "DIALOG_STUB_LIST": ("seize lignes que rien ne dessine", "sixteen rows that nothing draws"),
    "DIALOG_RIVAL_MESSAGE": ("le message d'un rival", "a rival's message"),
    "DIALOG_CHALLENGE_NOTICE": ("l'annonce d'un défi", "a challenge announced"),
    "DIALOG_EVENTS": ("les pilotes de l'épreuve, puis son résultat", "the event's drivers, then its result"),
    "DIALOG_MESSAGE": ("un texte, puis un autre dialogue", "one text, then another dialog"),
    "DIALOG_CUSTOMIZE": ("échanger ou améliorer la voiture", "trade the car, or improve it"),
    "DIALOG_REWARD": ("la récompense", "the reward"),
    "DIALOG_CAR_TRADE": ("les voitures à échanger", "the cars to trade"),
    "DIALOG_CAR_TRADED": ("l'échange fait", "the trade done"),
    "DIALOG_FEE": ("le droit d'entrée avant, la bourse après", "the fee before, the purse after"),
    "DIALOG_CHALLENGE": ("la course gratuite contre un rival", "the race without a fee against one rival"),
    "DIALOG_RACE_SETTINGS": ("les adversaires et les tours", "the opponents and the laps"),
    "DIALOG_TRACKS": ("la liste des circuits", "the list of tracks"),
    "DIALOG_RACE_OPTIONS": ("les commandes de la course", "the race's controls"),
    "DIALOG_DRIFT_CHALLENGE": ("le score de dérive à battre", "the drift's score to beat"),
    "DIALOG_DRIFT_LAPS": ("les tours de la dérive", "the drift's laps"),
}

ENTITIES = {
    "TYPE_PLAYER": ("la voiture du joueur, et celles des autres en liaison",
                    "the player's car, and the others' over a link"),
    "TYPE_TRACK_PART": ("un secteur du circuit dessiné comme un objet",
                        "one of the track's sectors drawn as an object"),
    "TYPE_TRACK_PART_B": ("le même ; ce qui les distingue n'est pas connu",
                          "the same; what tells them apart is not known"),
    "TYPE_EMPTY_CAR": ("une place de voiture restée vide", "a car's place that nobody takes"),
    "TYPE_TRIGGER": ("tourne la vue vers lui au passage du joueur",
                     "turns the view to itself as the player comes by"),
    "TYPE_BURST": ("l'éclat où finit un objet lancé", "the flash where a thrown object ends"),
    "TYPE_FINISH_LINE": ("la ligne d'arrivée, qui compte les tours", "the finish line, which counts the laps"),
    "TYPE_CHECKPOINT": ("le point de passage du tour", "the lap's checkpoint"),
    "TYPE_SCENERY": ("bâtiments repères, lampadaires, arbres", "landmarks, lamps, trees"),
    "TYPE_CAR_ON_PATH": ("un adversaire, la voiture montrée au garage ou celle du film-titre",
                         "an opponent, the car shown in the garage or the title film's car"),
    "TYPE_SPAWN_AHEAD": ("fait venir du trafic devant les voitures", "brings traffic ahead of the cars"),
    "TYPE_GARAGE_PLACE": ("les trois autres voitures du garage, jamais montrées",
                          "the garage's other three cars, never shown"),
    "TYPE_SPAWN": ("fait venir du trafic", "brings traffic"),
    "TYPE_THROWN": ("un objet lancé", "a thrown object"),
    "TYPE_PIECE": ("une bouffée de fumée des pneus", "a puff of the tyres' smoke"),
    "TYPE_TRAFFIC": ("un véhicule du trafic", "a traffic vehicle"),
}


def states(project: Path, lang: str) -> list[list[str]]:
    numbers = enumeration(source(project, "include/global.h"), "STATE_LOGOS")
    tables = source(project, "src/data/state_tables.c")
    openers, runners = named_rows(tables, "sStateOpeners"), named_rows(tables, "sStateRunners")
    return [[str(numbers[name]), code(name), role(STATES, name, lang), code(openers[name]), code(runners[name])]
            for name in openers]


def screens(project: Path, lang: str) -> list[list[str]]:
    numbers = enumeration(source(project, "include/game_state.h"), "SCREEN_MAIN_MENU")
    runners = named_rows(source(project, "src/data/screen_routines.c"), "sScreenRunners")
    return [[str(numbers[name]), code(name), role(SCREENS, name, lang), code(routine)]
            for name, routine in runners.items()]


def dialogs(project: Path, lang: str) -> list[list[str]]:
    numbers = enumeration(source(project, "include/screens.h"), "DIALOG_NONE")
    runners = named_rows(source(project, "src/data/dialog_table.c"), "sDialogRunners")
    return [[str(numbers[name]), code(name), role(DIALOGS, name, lang), code(routine)]
            for name, routine in runners.items()]


def entities(project: Path, lang: str) -> list[list[str]]:
    """The types the game gives. The others' routines do nothing, or nothing asks for them."""
    numbers = enumeration(source(project, "include/entity.h"), "TYPE_PLAYER")
    runners = named_rows(source(project, "src/data/entity_types.c"), "sEntityRoutines")
    return [[str(numbers[name]), code(name), role(ENTITIES, name, lang), code(routine)]
            for name, routine in runners.items() if name.startswith("TYPE_")]


# ---- the cars

def cars(project: Path, lang: str) -> list[list[str]]:
    """Each car's mass, its drive, its torque, its grip and what it takes to own it."""
    handling = body(source(project, "src/data/car_tuning.c"), "sCarHandling")
    shop = re.findall(r"CAR_PRICE, (\w+), (TRUE|FALSE) \},\s*/\* (\d+), (.*?) \*/",
                      source(project, "src/data/cars_and_looks.c"))
    blocks = re.split(r"\n    \{ +/\* \d+, .*? \*/", handling)[1:]
    if len(blocks) != len(shop) or not blocks:
        raise TableError(f"{len(blocks)} cars handled, {len(shop)} sold")
    rows = []
    for block, (step, nfs, number, name) in zip(blocks, shop):
        mass = re.search(r"BODY\((\d+)", block)
        curve = re.search(r"\.curve = \{([^}]*)\}", block)
        axles = re.findall(r"AXLE\((\d+), (\d+), -?\d+, -?\d+, (\d+), (\d+), (\d+)\)", block)
        if not mass or not curve or len(axles) != 2:
            raise TableError(f"car {number} is not read")
        front = int(axles[0][2]) / 8192
        drive = {"fr": ("les quatre roues", "surtout l'avant", "surtout l'arrière"),
                 "en": ("all four wheels", "mostly the front", "mostly the rear")}[lang][
                     0 if front == 0.5 else 1 if front > 0.5 else 2]
        opens = {"0": ("dès le début", "from the start"), "NEVER": ("jamais par la carrière", "never by the career")}
        rows.append([number, html.escape(name) + (" (NFS)" if nfs == "TRUE" else ""), mass.group(1),
                     f"{drive} ({front:.0%})".replace("%", " %" if lang == "fr" else "%"),
                     str(max(int(value) for value in curve.group(1).split(","))),
                     f"{int(axles[0][4]) / 4096:.2f} / {int(axles[1][4]) / 4096:.2f}".replace(
                         ".", "," if lang == "fr" else "."),
                     opens[step][lang != "fr"] if step in opens else step])
    return rows


def parts(project: Path, lang: str) -> list[list[str]]:
    """What the highest level of each part adds, in percent."""
    names = {"CHASSIS": ("châssis", "chassis"), "DRIVETRAIN": ("transmission", "drivetrain"),
             "NITROUS": ("nitro", "nitrous"), "ENGINE": ("moteur", "engine"), "TURBO": ("turbo", "turbo"),
             "SUSPENSION": ("suspension", "suspension"), "BRAKES": ("freins", "brakes"),
             "EXHAUST": ("échappement",
                         "exhaust"), "TIRES": ("pneus", "tires"), "CONTROLS": ("commandes", "controls")}
    found = re.findall(r"\{([^{}]*)\},\s*/\* PART_(\w+) \*/", source(project, "src/data/car_tuning.c"))
    if not found:
        raise TableError("no part's percents")
    point = "," if lang == "fr" else "."
    return [[names[name][lang != "fr"]] + [f"{int(value) / 10:+g}".replace(".", point) if int(value) else "–"
                                           for value in values.split(",")] for values, name in found]


# ---- the tracks and the events

# A lap along the opponents' path, in metres, forwards and backwards, and the ways off it: the first segment's
# length in the paths, 80 units a metre (`game_tracks.py`; the lists themselves are not in the sources).
LAPS = {
    "MAIN_STREET_DRAG": (1772, 1772), "WAREHOUSE_DRAG": (2006, 2034), "FAIRGROUND_DRAG": (1557, 1556),
    "FREEWAY_DRAG": (1706, 1705), "OLD_CITY": (1846, 1808), "FINANCIAL": (2489, 2470), "CITY_HALL": (2188, 2205),
    "INDUSTRIAL_TOUR": (1993, 1954), "DOCKS": (2121, 2135), "FAIRGROUND": (1794, 1814), "STADIUM": (2268, 2276),
    "ARCHWAY": (1505, 1558), "AIRPORT": (2020, 2024), "FREEWAY": (2112, 2112), "CITYS_EDGE": (1311, 1316),
    "DOCKS_DRIFT": (1166, 1158),
}


def tracks(project: Path, lang: str) -> list[list[str]]:
    records = re.findall(r"BOTH_WAYS\((\d), TRACK_(\w+), \w+, (\d+)\)", source(project, "src/data/tracks.c"))
    numbers = enumeration(source(project, "include/race_data.h"), "TRACK_MENU_WORLD")
    if not records:
        raise TableError("no track")
    rows = []
    for city, name, picture in records:
        number = numbers["TRACK_" + name]
        forward, back = (f"{metres:,}".replace(",", " " if lang == "fr" else ",") for metres in LAPS[name])
        rows.append([f"{number}, {number + 1}", words(name), city, forward, back, picture])
    return rows


KINDS = {"DRAG": ("drag", "drag"), "DRIFT": ("dérive", "drift"), "CIRCUIT": ("circuit", "circuit"),
         "FLAG_CIRCUIT": ("circuit", "circuit"), "TIME_TRIAL": ("contre la montre", "time trial"),
         "KNOCKOUT": ("élimination", "lap knock-out")}
MODES = {"CAREER_DRAG": ("Drag", "Drag"), "CAREER_DRIFT": ("Dérive", "Drift"),
         "CAREER_LEVEL_1": ("Circuits, niveau 1", "Circuits, level 1"),
         "CAREER_LEVEL_2": ("Circuits, niveau 2", "Circuits, level 2"),
         "CAREER_LEVEL_3": ("Circuits, niveau 3", "Circuits, level 3")}


def event_fields(text: str) -> tuple[str, list[str]]:
    """An event's kind and its values: gate, way, laps, opponents, drive scale, parts' level."""
    plain = re.sub(r"OPENS\([^)]*\)|LAST_OF_LIST", "opens", text)
    kind, values = re.match(r"(\w+)\((.*)\)$", plain).groups()
    values = [value.strip() for value in values.split(",")]
    gate, way = values[:2]
    if kind == "DRAG":
        return kind, [gate, way, "1", values[2], values[4], values[5]]
    if kind == "DRIFT":
        return kind, [gate, way, values[2], "0", "0", "0"]
    if kind == "TIME_TRIAL":
        return kind, [gate, way, values[2], "0", values[4], values[5]]
    if kind == "KNOCKOUT":
        return kind, [gate, way, "3", "3", values[4], values[5]]
    return kind, [gate, way, values[2], values[3], values[5], values[6]]


def events(project: Path, lang: str) -> list[list[str]]:
    table = body(source(project, "src/data/events.c"), "sEventRecords")
    # the one event written in full, for its second gate
    table = re.sub(r"\{\s*(\w+), (\w+), \d+, \w+, (\d+), EVENT_TYPE_(\w+), \w+,\s*\w+, \d+, \w+, \d+, \d+, (\d+), (\d+),\s*\}",
                   r"\4(\1, \2, \3, LAST_OF_LIST, \5, \6)", table)
    rows, mode, number = [], "", 0
    for name, text in re.findall(r"/\* (CAREER_\w+) \*/|(\b(?:FLAG_)?[A-Z_]+\((?:[^()]|\([^()]*\))*\)),", table):
        if name:
            mode, number = name, 0
            continue
        number += 1
        kind, (gate, way, laps, opponents, scale, level) = event_fields(text)
        ways = {"FORWARD": ("aller", "forwards"), "REVERSE": ("retour", "backwards")}
        drive = f"{(int(scale) + 16) / 256:.2f}".replace(".", "," if lang == "fr" else ".") if opponents != "0" else "–"
        rows.append([role(MODES, mode, lang), str(number), role(KINDS, kind, lang),
                     words(re.sub("^GATE_", "", gate)), role(ways, way, lang), laps, opponents,
                     drive, level if opponents != "0" else "–"])
    if not rows:
        raise TableError("no event")
    return rows


# ---- the race's messages, the traffic, the tables in source

MESSAGES = {
    "RACE_MESSAGE_DISQUALIFIED": ("disqualifié",
                                  "disqualified"), "RACE_MESSAGE_TIMED_OUT": ("temps écoulé", "timed out"),
    "RACE_MESSAGE_WRONG_WAY": ("mauvais sens",
                               "wrong way"), "RACE_MESSAGE_ENGINE_HOT": ("moteur chaud", "engine hot"),
    "RACE_MESSAGE_ENGINE_BLOWN": ("moteur cassé",
                                  "engine blown"), "RACE_MESSAGE_SHIFT_UP": ("monter un rapport", "shift up"),
    "RACE_MESSAGE_SHIFT_DOWN": ("descendre un rapport", "shift down"),
    "RACE_MESSAGE_SHIFT_NOW": ("changer maintenant", "shift now"), "RACE_MESSAGE_CRASHED": ("accident", "crashed"),
}


def messages(project: Path, lang: str) -> list[list[str]]:
    """The item and the frame that show each message, by kind of race."""
    text = source(project, "src/data/race_message_tables.c")
    tables = [dict(re.findall(r"\[(\w+)\] = (NONE|\{[^}]*\})", body(text, name)))
              for name in ("sLapRaceMessages", "sTimeTrialMessages", "sDriftMessages", "sDragMessages", "sFreeRunMessages")]
    rows = []
    for name in tables[0]:
        shown = [table[name] for table in tables]
        if set(shown) == {"NONE"}:
            continue
        label = role(MESSAGES, name, lang) if name in MESSAGES else f"n° {name}" if lang == "fr" else f"no. {name}"
        cells = ["–" if value == "NONE" else "{}, {}".format(*re.findall(r"\d+", value)[1:]) for value in shown]
        rows.append([label] + cells)
    return rows


def traffic(project: Path, lang: str) -> list[list[str]]:
    rows = re.findall(r"\{([^{}]*)\}", body(source(project, "src/data/drift_traffic.c"), "sTrafficLevels"))
    if not rows:
        raise TableError("no traffic level")
    names = {"fr": ("aucun", "léger", "moyen", "dense"), "en": ("none", "light", "medium", "heavy")}[lang]
    return [[name] + [value.strip() for value in row.split(",")[:3]] for name, row in zip(names, rows)]


def data_files(project: Path, lang: str) -> list[list[str]]:
    """The table of `src/data/` in the engine's page, as it stands there."""
    text = source(project, "docs/NFSU2_ENGINE.md")
    part = text.partition("### The tables in source")[2].partition("\n### ")[0]
    rows = re.findall(r"^\| (`[^|]*\.[cs]`) \| ([^|]*) \| ([^|]*) \| (.*) \|$", part, re.M)
    if not rows:
        raise TableError("no table of the sources of data")

    def mark(cell: str) -> str:
        return re.sub(r"`([^`]*)`", r"<code>\1</code>", html.escape(cell.strip(), quote=False))
    return [[mark(cell) for cell in row] for row in rows]


# The blocks of the wiki: their rows, their headings in each language, which columns are numbers.
BLOCKS = {
    "table-states": (states, ("N°|Nom|Ce que c'est|Ouverture|Trame", "No.|Name|What it is|Opened by|Run by"), (0,)),
    "table-screens": (screens, ("N°|Nom|Ce que c'est|Trame", "No.|Name|What it is|Run by"), (0,)),
    "table-dialogs": (dialogs, ("N°|Nom|Ce que c'est|Trame", "No.|Name|What it is|Run by"), (0,)),
    "table-entities": (entities, ("Type|Nom|Ce que c'est|Routine", "Type|Name|What it is|Routine"), (0,)),
    "table-cars": (cars, ("N°|Voiture|Masse (kg)|Roues motrices (part de l'avant)|Couple maximal (N·m, environ)|"
                          "Adhérence avant / arrière|Cran de la carrière",
                          "No.|Car|Mass (kg)|Driven wheels (the front's share)|Most torque (about N·m)|"
                          "Grip, front / rear|Step of the career"), (0, 2, 4)),
    "table-parts": (parts, ("Pièce|Masse|Force du moteur|Rapports|Adhérence|Freins",
                            "Part|Mass|Engine's force|Gears|Grip|Brakes"), (1, 2, 3, 4, 5)),
    "table-tracks": (tracks, ("N° (aller, retour)|Circuit|Ville|Tour, aller (m)|Tour, retour (m)|Image de la carte",
                              "No. (forwards, back)|Track|City|Lap, forwards (m)|Lap, back (m)|Map's picture"),
                     (2, 3, 4, 5)),
    "table-events": (events, ("Mode|N°|Genre|Circuit|Sens|Tours|Adversaires|Poussée des adversaires|Niveau de leurs pièces",
                              "Mode|No.|Kind|Track|Way|Laps|Opponents|The opponents' drive|Their parts' level"),
                     (1, 5, 6, 7, 8)),
    "table-messages": (messages, ("Message|Circuit, élimination|Contre la montre|Dérive|Drag|Course libre",
                                  "Message|Circuit, knock-out|Time trial|Drift|Drag|Free run"), ()),
    "table-traffic": (traffic, ("Trafic|Véhicules à la fois|Portée d'un point d'apparition|Images entre deux véhicules",
                                "Traffic|Vehicles at once|Reach of a spawn point|Frames between two vehicles"), (1, 2, 3)),
    "table-data-files": (data_files, ("Fichier|Plage|Octets|Contenu (en anglais, tel que dans la page moteur)",
                                      "File|Range|Bytes|What"), (2,)),
}


def render(project: Path, lang: str, name: str) -> str:
    """A block's table."""
    rows_of, headings, numbers = BLOCKS[name]
    heads = headings[lang != "fr"].split("|")

    def cells(tag: str, row: list[str]) -> str:
        return "".join(f'<{tag}{" class=\"n\"" if at in numbers else ""}>{cell}</{tag}>' for at, cell in enumerate(row))
    rows = rows_of(project, lang)
    if any(len(row) != len(heads) for row in rows):
        raise TableError(f"{name}: a row has not {len(heads)} cells")
    return ('<div class="scroll"><table><thead><tr>' + cells("th", [html.escape(head, quote=False) for head in heads])
            + "</tr></thead><tbody>" + "".join(f"<tr>{cells('td', row)}</tr>" for row in rows) + "</tbody></table></div>")
