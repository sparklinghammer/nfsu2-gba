r"""Index the extracted assets, and say whether the set is complete.

The exports of this project accumulated one question at a time, each tool
writing where it always had. Nothing is moved here -- callers hold those
paths -- but a folder of 1,700 files needs a front door. This writes one:

``assets/README.md``   what each folder holds, how many files, which command
                       produces it, and where to start for a given need
``assets/index.json``  the same, for a program

and it CHECKS the set against what each exporter is known to write. A folder
that is missing, or short of its count, is reported as such and makes the
command fail -- an index that says "complete" without counting is a label.

The README it writes is in French, like the project's own.

Usage (PowerShell), from this project's root:

    $gbaPython -I scripts/build_asset_index.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ROM_ARG = '--rom $gbaRom'

# (folder, pattern, expected count, French title, French description, command)
# An expected count of None means "present, not counted".
LAYOUT = [
    ("assets/native/maps", "*_circuit.glb", 5,
     "Cartes — circuit seul",
     "Une carte par scène avec **uniquement la géométrie du circuit** : le sol "
     "de chaque secteur, les plafonds, et un mur sur chaque arête qui nomme "
     "une page (les immeubles). Une face se voit du côté où le jeu la montre. "
     "Les flèches des virages sont dans des nœuds `tracks_…_arrows`, un par "
     "groupe de pistes. Comparée au jeu (`probe_map_files.py`).",
     f"scripts/export_maps.py {ROM_ARG} --output assets/native/maps"),
    ("assets/native/maps", "*_complete.glb", 5,
     "Cartes — complètes",
     "La même carte **avec les décors posés** : monuments en maillage et "
     "sprites (lampadaires, pylônes, poteaux, arbres) là où les placements de "
     "course les mettent, dans des nœuds `tracks_…_scenery` : masquer ceux "
     "des autres pistes. Même repère que la carte du circuit.",
     f"scripts/export_maps.py {ROM_ARG} --output assets/native/maps"),
    ("assets/native/maps/previews", "*.png", None,
     "Cartes — aperçus",
     "Rendus de chaque carte complète (vue d'ensemble et détail). Aperçus de "
     "présentation : vue et lumière sont des choix.",
     f"scripts/export_maps.py {ROM_ARG} --output assets/native/maps "
     "--preview assets/native/maps/previews"),
    ("assets/native/models", "vehicle_obj*.glb", 78,
     "Modèles — les 78 objets, sans texture",
     "Toute la banque de modèles, UV conservées : 36 maillages de voitures "
     "(haute et basse définition), 19 spoilers, 8 véhicules de trafic, 6 "
     "accessoires, 6 monuments, 3 autres. Rôles dans "
     "`world_objects_manifest.json`.",
     f"scripts/extract_models.py {ROM_ARG} --output assets/native/models"),
    ("assets/native/models/native_textured", "*.glb", 36,
     "Modèles — voitures texturées",
     "Les 36 maillages de voitures, chacun avec **son** atlas décodé depuis "
     "la cartouche et apparié par la table des voitures ; avec `--rims`, "
     "l'atlas porte la jante d'origine, posée comme le jeu la pose (§8df).",
     f"scripts/extract_models.py {ROM_ARG} --output assets/native/models "
     "--native-texture --texture-palette <palette> --rims"),
    ("assets/native/models/world_textured", "*.glb", 20,
     "Modèles — trafic, accessoires, monuments texturés",
     "Les 19 objets hors voitures appariés à leur page : trafic 29–36, "
     "accessoires 37–42, monuments 62, 64, 65, 67, et le point "
     "d'interrogation 77 (asset 1008, lu dans le code) ; et le carré plat 76, "
     "que les menus font tourner avec la carte d'un circuit (celle du "
     "premier). Couleurs de la première ville qui les montre, ou de la "
     "première ville.",
     f"scripts/export_world_objects.py {ROM_ARG} --output assets/native/models"),
    ("assets/native/models/opponents", "*.glb", 18,
     "Modèles — voitures adverses",
     "Les 18 adversaires de la table `rom:0x77C750` : le maillage de la "
     "table portant sa page 128 × 100, telle que la cartouche la stocke "
     "(un adversaire n'a pas de copie en RAM, §8do). **Couleurs de "
     "présentation** : le jeu tire la peinture au hasard parmi dix-sept ; "
     "voir `opponents_manifest.json`.",
     f"scripts/probe_opponent_dress.py {ROM_ARG} "
     "--export assets/native/models/opponents"),
    ("assets/native/models/spoilers", "*.glb", 19,
     "Modèles — spoilers texturés",
     "Les 19 spoilers (objets 43 à 61), chacun portant **l'atlas d'une "
     "voiture** comme le jeu le dessine : le parcours des entités fixe une "
     "page par enregistrement et en dessine les deux objets (§8dr). Montrés "
     "ici sur l'atlas de la voiture 2 ; voir `spoilers_manifest.json`.",
     f"scripts/export_spoilers.py {ROM_ARG} --export assets/native/models "
     "--palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin"),
    ("assets/native/models/cars_with_spoiler", "*.glb", 18,
     "Modèles — voitures avec spoiler",
     "Chaque voiture avec un spoiler posé à **son ancre**, lue dans la table "
     "des voitures et vérifiée en jeu à l'entier près (§8dr). Le choix du "
     "spoiler montré est celui de l'export (1 + voiture modulo 19) : les "
     "dix-neuf vont sur toutes les voitures, à la même ancre.",
     f"scripts/export_spoilers.py {ROM_ARG} --export assets/native/models "
     "--palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin"),
    ("assets/native/models/sprites", "*.glb", 10,
     "Modèles — sprites du monde en cartes",
     "Les dix sprites (assets 998–1007) en cartes planes, **en unités de "
     "pixels**, indice 0 transparent.",
     f"scripts/export_world_objects.py {ROM_ARG} --output assets/native/models"),
    ("assets/native/track", "nfsu2_scene?.glb", 5,
     "Piste — géométrie brute des scènes",
     "Sol, murs, marches de portail et plafonds **sans texture**, en "
     "primitives séparées. La référence géométrique.",
     f"scripts/extract_track.py {ROM_ARG} --output assets/native/track"),
    ("assets/native/track", "nfsu2_scene?_floors.glb", 5,
     "Piste — scènes texturées",
     "Le même contenu que les cartes « circuit seul », sous son nom "
     "historique (« floors » : il porte aussi les murs).",
     f"scripts/extract_track.py {ROM_ARG} --output assets/native/track"),
    ("assets/native/track", "nfsu2_scene?_scenery.glb", 5,
     "Piste — décors seuls",
     "Les décors de chaque scène, avec une copie non texturée du sol pour "
     "pouvoir ouvrir le fichier seul.",
     f"scripts/export_scene_scenery.py {ROM_ARG} --output assets/native/track"),
    ("assets/native/track", "*.png", None,
     "Piste — plans",
     "Plans de chaque scène (secteurs, sols, matériaux, hauteurs, coupes), "
     "portes et itinéraires des 32 pistes.",
     f"scripts/extract_track.py {ROM_ARG} --output assets/native/track"),
    ("assets/native/asset_directory", "asset*.png", 1009,
     "Textures — tout le répertoire d'assets",
     "Les 1 009 images que déclare le répertoire de la cartouche, en images "
     "d'**indices** (gris) : la couleur est assemblée à l'exécution. Le "
     "manifeste nomme qui s'en sert quand c'est connu, dont les 14 images "
     "16 × 16 d'une voiture vue de l'arrière qui suivent les atlas : son "
     "image lointaine (§8da).",
     f"scripts/extract_assets.py {ROM_ARG} --output assets/native/asset_directory"),
    ("assets/native/world_textures/pages", "*.png", 194,
     "Textures — pages du monde, scènes 0 à 3",
     "Les pages de sol et de mur du répertoire de textures du monde.",
     f"scripts/extract_world_textures.py {ROM_ARG} --all-pages --output "
     "assets/native/world_textures"),
    ("assets/native/world_textures_scene4/pages", "*.png", 5,
     "Textures — pages du monde, scène 4",
     "Les cinq pages de la scène 4, qui a son propre répertoire.",
     f"scripts/extract_world_textures.py {ROM_ARG} --scene 4 --all-pages "
     "--output assets/native/world_textures_scene4"),
    ("assets/native/car_texture", "car*_atlas_*.png", 18,
     "Textures — atlas des voitures",
     "Les 18 atlas 256 × 200 reconstruits depuis la cartouche.",
     f"scripts/build_car_texture.py {ROM_ARG} --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin "
     "--all-cars --output assets/native/car_texture"),
    ("assets/native/car_texture", "rim_*.png", 19,
     "Textures — jantes",
     "Les 19 dessins de jante 40 × 40 que la table des pièces nomme (assets "
     "154 à 172), tels que le jeu les met en mémoire ; le vide et les texels "
     "empruntés à l'asset suivant sont transparents (§8df).",
     f"scripts/build_car_texture.py {ROM_ARG} --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin "
     "--rims --output assets/native/car_texture"),
    ("assets/native/car_texture/with_rims", "car*_atlas_rim*.png", 18,
     "Textures — atlas des voitures, jantes posées",
     "Les 18 atlas avec leur jante d'origine dessinée dans les deux carrés "
     "de roue par la règle du jeu, roue non tournée : une reconstruction, "
     "à côté des atlas stockés. `rim_choices.png` montre un carré de roue "
     "avec chacune des 19 jantes (§8df).",
     f"scripts/build_car_texture.py {ROM_ARG} --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin "
     "--rims --output assets/native/car_texture"),
    ("assets/native/car_texture/with_parts", "car*_*.png", 4,
     "Textures — atlas habillés par la table des pièces",
     "Quatre planches pour une voiture : son atlas avec chaque pare-chocs, "
     "jupe, prise d'air et les néons (43 vignettes), avec chacun des 42 "
     "vinyles, avec les six couleurs de néon et avec les 48 teintes de "
     "vitres (§8dj) — vinyles et néons dans leurs couleurs de la cartouche "
     "(§8dh) —, dessinés par les règles de "
     "la mise en place du jeu. "
     "`part_table.json` donne la table entière, voiture par voiture (§8dg).",
     f"scripts/build_car_texture.py {ROM_ARG} --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin "
     "--parts --output assets/native/car_texture"),
    ("assets/native/car_texture", "far_car*.png", 3,
     "Textures — image lointaine des voitures",
     "L'image 16 × 16 qu'une voiture devient au loin : une seule image pour "
     "quatorze enregistrements du répertoire (le même flux de 112 octets), "
     "en couleur dans la palette de course, agrandie ×8, et dans les 48 "
     "peintures de la cartouche (§8de).",
     f"scripts/build_car_texture.py {ROM_ARG} --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin "
     "--far --output assets/native/car_texture"),
    ("assets/native/car_texture/decals", "*.png", 72,
     "Textures — vinyles",
     "Les 72 images de vinyles du répertoire d'assets : 69 que nomment les "
     "42 choix de vinyle de la table des pièces, et 3 qui sont la livrée fixe "
     "des voitures 0 et 7 (§8dg). Six sont stockées brutes et manquaient au "
     "premier recensement.",
     f"scripts/build_car_texture.py {ROM_ARG} --palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin "
     "--rims --paints --decals --output assets/native/car_texture"),
    ("out/audio/samples", "*.wav", None,
     "Audio — échantillons",
     "Les échantillons du pilote audio, en WAV.",
     "scripts/extract_audio_samples.py (voir le README)"),
    ("out/audio/renders", "*.wav", None,
     "Audio — musiques rendues",
     "Les modules rendus en WAV.",
     "scripts/render_audio.py (voir le README)"),
    ("output/effects", "*.wav", None,
     "Audio — effets",
     "Les effets sonores rendus.",
     "scripts/find_sound_effects.py (voir le README)"),
    ("assets/native/title_demo", "car*.glb", 9,
     "Démo de l'écran-titre — la voiture à chaque étape",
     "La voiture 2 portant chacun des **neuf looks** que le jeu lui donne "
     "tout seul à l'écran-titre : trois vinyles, deux pare-chocs avant, deux "
     "arrière, un bas de caisse, un dernier vinyle (§8du). Géométrie et "
     "texels lus dans la cartouche ; palette d'une capture de course.",
     f"scripts/export_title_demo.py {ROM_ARG} --export assets/native/title_demo "
     "--palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin"),
    ("assets/native/title_demo", "look*.png", 9,
     "Démo de l'écran-titre — atlas à chaque étape",
     "L'atlas 256 × 200 de la voiture après chacune des neuf images du film.",
     f"scripts/export_title_demo.py {ROM_ARG} --export assets/native/title_demo "
     "--palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin"),
    ("assets/native/title_demo", "frame*.png", 9,
     "Démo de l'écran-titre — les neuf images du film",
     "Chaque image telle que stockée : les seuls texels qui changent d'un "
     "look au suivant, le reste transparent. Voir `title_demo_manifest.json`.",
     f"scripts/export_title_demo.py {ROM_ARG} --export assets/native/title_demo "
     "--palette experiments/EXP-0001/dumps/gameplay_settle.palette.bin"),
    ("assets/native/screen_pictures/menus", "picture*.png", 226,
     "Images d'écran — menus",
     "Les 226 images du répertoire des menus, une par fichier : 14 fonds "
     "d'écran 240 × 160 (compressés), 17 sprites, et les petites images 8 "
     "bits. **Couleurs** : sûres pour les sprites, treize fonds (table des "
     "écrans `rom:0x78D014`, routines d'ouverture des états du programme, ou "
     "vus au démarrage) et 100 petites images dont le code ou l'écran donne "
     "la banque (§8dv, §8dw, §8dx) ; 38 autres par leur série ; 5 dans la "
     "banque d'un état du programme, à vérifier ; pour le reste, une "
     "**présentation**. Les images 204 à 219 sont les **cartes des seize "
     "circuits**, chacune pour deux pistes (`map_of_tracks`) — voir "
     "`screen_pictures_manifest.json`.",
     f"scripts/export_screen_pictures.py {ROM_ARG} "
     "--export assets/native/screen_pictures"),
    ("assets/native/screen_pictures/race", "picture*.png", 155,
     "Images d'écran — course",
     "Les 155 images du répertoire de la course : compte à rebours, "
     "compteurs, icônes, libellés dans les quatre langues. 151 sprites "
     "dans la palette d'objets de la scène (couleurs sûres), 4 images 8 bits "
     "en présentation.",
     f"scripts/export_screen_pictures.py {ROM_ARG} "
     "--export assets/native/screen_pictures"),
    ("assets/native/screen_pictures/menus/indices", "picture*.png", 226,
     "Images d'écran — menus, indices",
     "Les mêmes 226 images en indices de palette (gris) : sans perte, et "
     "sans affirmation de couleur.",
     f"scripts/export_screen_pictures.py {ROM_ARG} "
     "--export assets/native/screen_pictures"),
    ("assets/native/screen_pictures/race/indices", "picture*.png", 155,
     "Images d'écran — course, indices",
     "Les mêmes 155 images en indices de palette (gris).",
     f"scripts/export_screen_pictures.py {ROM_ARG} "
     "--export assets/native/screen_pictures"),
    ("out/screens", "*.png", None,
     "Écrans",
     "Écrans d'interface recomposés depuis les mises en page.",
     "scripts/extract_screen_layout.py (voir le README)"),
]

START_HERE = [
    ("Voir un circuit, rien que le circuit",
     "`native/maps/sceneN_circuit.glb`"),
    ("Voir un circuit avec ses décors",
     "`native/maps/sceneN_complete.glb`"),
    ("Une voiture texturée",
     "`native/models/native_textured/vehicle_objNNN_native_tex.glb`"),
    ("Une voiture adverse",
     "`native/models/opponents/opponentNN_objNNN.glb` — champs dans "
     "`native/models/opponents/opponents_manifest.json`"),
    ("Une voiture avec son spoiler, ou un spoiler seul",
     "`native/models/cars_with_spoiler/carNN_objNNN_spoilerNN.glb` et "
     "`native/models/spoilers/spoilerNN_objNNN.glb`"),
    ("La voiture de démonstration de l'écran-titre, à ses neuf étapes",
     "`native/title_demo/car02_lookN.glb`"),
    ("Un fond d'écran, une icône, un compteur, un libellé du jeu",
     "`native/screen_pictures/menus/` et `native/screen_pictures/race/` — "
     "stockage et couleurs dans `screen_pictures_manifest.json`"),
    ("Un véhicule de trafic, un monument, un accessoire",
     "`native/models/world_textured/` — rôles dans "
     "`native/models/world_objects_manifest.json`"),
    ("Un lampadaire, un arbre, un pylône",
     "`native/models/sprites/sprite_assetNNNN.glb`"),
    ("N'importe quelle image de la cartouche",
     "`native/asset_directory/` et son manifeste"),
    ("Savoir ce qui est identifié, exporté, et ce qui reste",
     "`REGISTRE.md` — ligne par ligne dans `ledger.json` "
     "(`scripts/build_asset_ledger.py`)"),
]


def scan(root: Path) -> list[dict]:
    rows = []
    for folder, pattern, expected, title, text, command in LAYOUT:
        directory = root / folder
        found = sorted(directory.glob(pattern)) if directory.is_dir() else []
        state = "ok"
        if not directory.is_dir():
            state = "missing"
        elif expected is not None and len(found) != expected:
            state = "incomplete"
        elif expected is None and not found:
            state = "empty"
        rows.append({"folder": folder, "pattern": pattern,
                     "expected": expected, "found": len(found),
                     "bytes": sum(p.stat().st_size for p in found),
                     "state": state, "title": title, "description": text,
                     "command": command})
    return rows


def render(rows: list[dict]) -> str:
    lines = [
        "# Assets extraits — Need for Speed Underground 2 (GBA)",
        "",
        "Ce fichier est **généré** par `scripts/build_asset_index.py` : ne pas "
        "le modifier à la main, relancer le script. Il décrit ce que contient "
        "chaque dossier, combien de fichiers, et la commande qui le produit. "
        "Rien de ce dossier n'est versionné : tout se régénère depuis la "
        "cartouche.",
        "",
        "## Par où commencer",
        "",
        "| Pour… | Ouvrir |",
        "|---|---|",
    ]
    lines += [f"| {need} | {where} |" for need, where in START_HERE]
    lines += [
        "",
        "## Comment un circuit est fait",
        "",
        "- **Pas de modèle de piste.** Une scène est un ensemble de "
        "**secteurs** au sol, reliés par des arêtes **portails** — "
        "le monde à secteurs d'un moteur de couloirs des années 1990, "
        "disposé en ville.",
        "- **La route est le sol des secteurs** : une page de texture par "
        "secteur, tracée ligne par ligne par une boucle logicielle. Ce n'est "
        "pas un plan de fond incliné : l'affichage est en mode bitmap 4, où "
        "BG2 est le seul plan de fond et n'est autre que le bitmap.",
        "- **Un immeuble est un mur** : une arête de secteur qui nomme une "
        "page, avec un haut et un bas à chacun de ses deux coins.",
        "- **Seuls les décors sont autre chose** : quelques vrais maillages "
        "(monuments, comme les voitures et le trafic) et des sprites plats "
        "tournés vers la caméra (lampadaires, pylônes, poteaux, arbres).",
        "",
        "## Contenu",
        "",
        "| Dossier | Contenu | Fichiers | État |",
        "|---|---|---|---|",
    ]
    marks = {"ok": "complet", "incomplete": "**INCOMPLET**",
             "missing": "**ABSENT**", "empty": "**VIDE**"}
    for row in rows:
        count = (f"{row['found']} / {row['expected']}"
                 if row["expected"] is not None else str(row["found"]))
        lines.append(f"| `{row['folder']}/{row['pattern']}` | "
                     f"**{row['title']}.** {row['description']} | {count} | "
                     f"{marks[row['state']]} |")
    lines += ["", "## Commandes", "",
              "Depuis la racine du projet, `$gbaPython` et `$gbaRom` définis "
              "comme dans le README :", ""]
    seen = set()
    for row in rows:
        if row["command"] in seen:
            continue
        seen.add(row["command"])
        lines += ["```powershell", f"$gbaPython -I {row['command']}", "```", ""]
    lines += [
        "## Limites à garder en tête",
        "",
        "- Les couleurs des objets hors voitures et des décors sont celles "
        "d'une ville qui les montre ; une course tire au hasard deux "
        "peintures, que les véhicules du trafic portent.",
        "- L'échelle des décors repose sur des mesures statiques ; le sens du "
        "cap d'un monument n'est pas décodé ; un sprite regarde +Z dans le "
        "fichier alors que le jeu le tourne vers la caméra.",
        "- Les objets 28, 63 et 66 sont nommés mais sans texture : aucun "
        "placement et aucune écriture lue dans le code ne les nomme. "
        "L'objet 77, le point d'interrogation, porte l'asset 1008.",
        "- Un spoiler porte l'atlas de la voiture qui le porte : ses couleurs "
        "changent donc avec la voiture et sa peinture. Les 19 GLB de "
        "`spoilers/` le montrent sur une seule voiture, et "
        "`cars_with_spoiler/` montre un spoiler par voiture, pas les 342 "
        "combinaisons.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args(argv)

    rows = scan(args.root)
    assets_dir = args.root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "README.md").write_text(render(rows), encoding="utf-8")
    (assets_dir / "index.json").write_text(
        json.dumps({"entries": rows}, indent=1, ensure_ascii=False),
        encoding="utf-8")
    bad = [r for r in rows if r["state"] != "ok"]
    for row in rows:
        print(f"{row['state']:10s} {row['found']:5d} "
              f"{row['folder']}/{row['pattern']}")
    print(f"{len(rows) - len(bad)} of {len(rows)} sets complete; wrote "
          f"{assets_dir / 'README.md'}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
