# Need for Speed: Underground 2 (GBA), décompilé

*[English version](README.md)*

Cette décompilation a été faite en pensant au développement sur GBA : construire une documentation et un wiki, et
apprendre de tout le travail contenu dans ce jeu, pour faire nos propres homebrews et nos propres jeux avec de bons
systèmes. Venez dire bonjour sur notre [serveur Discord](https://discord.gg/UAmhDExrK8), où nous travaillons à
toujours améliorer ce qu'on peut faire sur GBA avec les outils modernes, y compris l'aide de l'IA.

Le jeu Game Boy Advance de 2004, réécrit en sources lisibles qui **reconstruisent la cartouche octet pour octet**. Ce
dépôt permet trois choses :

1. **Découvrir ce que les développeurs ont laissé caché dans le jeu final.** Un mode underground entier, inachevé,
   leur propre éditeur d'épreuves, la pluie, une course de sprint, un véhicule jamais vu dans le trafic, des objets de
   rue, des kits de performance, un permis de conduire... Tout est documenté, et une commande construit une version du
   jeu où l'on peut y jouer.
2. **Faire sa propre version, « moddée ».** Textes, images, voitures, circuits, modèles 3D, musiques, bruitages, film
   du titre, prix, physique, difficulté : on les sort en fichiers ordinaires, on les change ou on met son propre
   contenu à la place, et on construit sa ROM. Le code se change aussi, et on peut en ajouter.
3. **Comprendre comment un jeu en 3D tourne sur une console portable à 16 MHz.** Chaque fonction a un nom et un rôle,
   chaque structure et chaque variable est décrite, et un
   [wiki](https://github.com/sparklinghammer/nfsu2-gba/wiki/Accueil) explique le moteur sujet par sujet.

## Les contenus cachés

La cartouche vendue contient encore des écrans, des modes, des objets et des sons que personne ne pouvait atteindre en
jouant.

![Des contenus que les développeurs ont laissés dans la cartouche, joués](wiki/screenshots/hidden-content.png)

| Trouvé dans la cartouche | Ce qu'il en restait | Dans la version augmentée |
|---|---|---|
| **Le mode underground** | un jeu dans le jeu, inachevé : ses règles, ses tirages, ses pages | se joue depuis son menu, avec des rivaux et sa propre sauvegarde |
| **L'éditeur d'épreuves** | le menu de réglage des développeurs, dix-huit champs | ouvert, et la course qu'il décrit peut se lancer |
| **La pluie** | deux routines et la mémoire de 32 gouttes, jamais lancées | légère, forte ou au hasard |
| **Le sprint et le plan des rues** | un type de course avec sa liste de circuits, une routine qui dessine les rues | un septième type de course, un plan dans le coin de l'écran |
| **Les pièces d'une course de combat** | un objet à lancer, un compteur de santé dans chaque voiture, une course perdue par une épave : jamais assemblés | une course de survie, dont les règles sont celles de ce projet : les adversaires lancent du feu, une barre montre la santé |
| **Un SUV, des lampadaires, un kiosque, une benne, un engin de chantier** | des modèles 3D que rien ne dessinait | dans le trafic et au bord des circuits |
| **Kits de performance, teintes de vitres, permis, note de la voiture** | des noms seuls, ou des écrans et des routines entiers | au garage et dans le profil |
| **Juke-box, test des sons, « tout débloquer »** | des textes, une place dans la sauvegarde, une routine qui ouvre tout | des lignes d'un nouveau menu EXTRAS |

`python build.py augmented` construit cette version. Ce qui était là, ce qu'il a fallu écrire pour le finir, et
comment cela a été vérifié : [la page du
wiki](https://github.com/sparklinghammer/nfsu2-gba/wiki/Contenu-cache-et-version-augmentee) et [le document
détaillé](docs/NFSU2_AUGMENTED_BUILD.md), en anglais.

## Sa propre version du jeu

![Le jeu d'origine à côté d'un jeu modifié](wiki/screenshots/modded-game.png)

```powershell
python build.py contents      # sort le contenu du jeu de votre cartouche, dans assets/
# ... changer les fichiers, ou les remplacer par les siens ...
python build.py modified      # construit build/nfsu2_modified.gba
python build.py augmented --base build/nfsu2_modified.gba    # la même, avec aussi les contenus cachés
```

| Pour changer | Modifier |
|---|---|
| les textes, en quatre langues | `assets/text/`, un texte par ligne ; leur place est pleine, donc un texte plus long en demande un plus court ailleurs |
| les images des menus, les textures des voitures et de la ville, les couleurs | `assets/pictures/`, des fichiers PNG et des palettes |
| les villes et les circuits | `assets/tracks/`, des tableaux pour un tableur |
| les modèles 3D | `assets/models/`, des fichiers OBJ |
| les musiques, les instruments, les bruitages | `assets/sounds/`, du texte de tracker et des fichiers WAV |
| le film du titre | `assets/film/`, des fichiers PNG |
| la masse, le moteur et l'adhérence des voitures, la difficulté, les prix, la carrière, les peintures, les caméras | les tables de `src/data/` |

Rien ne se déplace dans une cartouche modifiée : un fichier doit tenir dans la place qu'avait l'original, et la
construction dit de combien il dépasse. Le code nouveau va dans les 464 Ko que la cartouche laisse libres, comme le
montre [`augmented/`](augmented/). Tout ce qui se change, où, et les limites : [Reconstruire et
modifier](https://github.com/sparklinghammer/nfsu2-gba/wiki/Reconstruire-et-modifier).

## Dans le moteur

![Une image de course démontée](wiki/screenshots/frame-anatomy.png)

*Une image de course, démontée. La ville est un ensemble de secteurs reliés par des ouvertures, dessinés de l'arrière
vers l'avant, sans tampon de profondeur.*

![Le circuit vu de haut, et les secteurs qu'une image dessine](wiki/screenshots/sectors-and-camera.png)

*La même image vue de haut : les secteurs que le jeu a choisi de dessiner, et la caméra.*

![Une fonction en C à côté des instructions de la cartouche](wiki/screenshots/source-and-cartridge.png)

*Une fonction en C et les instructions qu'elle redonne : les octets mêmes de la cartouche.*

<details>
<summary><b>Et aussi : la mémoire vidéo, une structure, la carte de la cartouche, le garage 3D</b></summary>

![La mémoire vidéo de la console pendant une course](wiki/screenshots/video-memory.png)

![Une structure du jeu, avec les valeurs d'une course en cours](wiki/screenshots/structures.png)

![La carte des huit mégaoctets de la cartouche](wiki/screenshots/cartridge-map.png)

![Le garage 3D du wiki](wiki/screenshots/wiki-garage.png)

</details>

Le texte de ces images est en anglais.

| En chiffres | |
|---|---|
| Fonctions | 1 517 : 1 499 en C ou dans l'assembleur de leurs auteurs, 18 gardées en assembleur commenté, chacune avec son C à côté |
| Données | toutes mises en place par des sources : images, circuits, modèles, sons, textes, tables |
| Cartouche reconstruite | 8 388 608 octets, tous identiques |

## Ce qui n'est pas ici

**Le jeu n'est pas ici.** Ce dépôt ne contient ni ROM, ni fichier d'image, de son, de modèle ou de texte du jeu, à
part quelques lignes citées : la construction les prend dans votre propre copie de la cartouche. Les captures sont des
images du jeu en marche et des dessins faits pour ces explications, montrés comme le ferait un guide ou un
documentaire. Ce que le dépôt contient en sources, c'est le programme et ses tables de réglages.

C'est un projet non officiel, sans lien avec Electronic Arts, Pocketeers ou Nintendo ; le jeu et ses noms
appartiennent à leurs propriétaires.

## L'IA a été utilisée

**Des outils d'intelligence artificielle ont servi tout au long de ce projet**, pour décompiler le code et pour écrire
la documentation : lire l'assembleur, écrire le C, nommer les fonctions et les variables, écrire les scripts, le wiki
et ces pages.

- Ce qu'une machine peut vérifier l'a été : les sources reconstruisent la cartouche octet pour octet, et les scripts
  ont des tests.
- Ce qu'elle ne peut pas vérifier reste une lecture : les noms, les commentaires et les explications ne sont pas ceux
  des développeurs, et certains peuvent être faux. Les documents disent ce qui a été mesuré et ce qui est interprété.

Si vous trouvez une erreur, merci d'[ouvrir un ticket](https://github.com/sparklinghammer/nfsu2-gba/issues).

## Ce qu'il faut

**1. Votre propre copie de la cartouche**, nommée `baserom.gba` et posée à côté de ce fichier.

| Champ | Valeur |
|---|---|
| Code du jeu | `BNFE`, révision 0 (Europe et États-Unis ; anglais, français, italien, allemand) |
| Taille | 8 388 608 octets |
| SHA-256 | `cf9be79fb71b89667ac4b1b24eb956deb2ec0481a454319889b66ded3dbc4ded` |
| SHA-1 | `f772000fbdfb84d8d5de9f69bd9c0de551389929` |

**2. Les outils.**

| Outil | Version | Pour quoi |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.11 ou plus (utilisé : 3.12.10) ; aucun paquet à installer | tous les scripts |
| [Git](https://git-scm.com/) | toutes | récupérer les deux sources ci-dessous |
| [agbcc](https://github.com/pret/agbcc) | commit `da598c1d918402c42c0c0d7128ba14567f3175e9` | les compilateurs du jeu |
| [Luvdis](https://github.com/aarant/luvdis) | v0.9.0, commit `ec3a4e3ee3afe3e9b4a9c7ae8fffc65e1ea2096c` | lire le code de la cartouche |
| [devkitARM](https://devkitpro.org/wiki/Getting_Started) | l'actuelle (essayée : GCC 16.1, binutils 2.46), ou la r47 (binutils 2.28) | l'assembleur et l'éditeur de liens |
| [MSYS2](https://www.msys2.org/) | toutes, avec `make` et `mingw-w64-x86_64-gcc` | compiler agbcc, une fois, sous Windows |

Tout a été construit et vérifié sous Windows 11. Les scripts ne dépendent pas de Windows, mais aucun autre système n'a
été essayé.

## Démarrer

Les commandes sont pour PowerShell, depuis ce dossier.

**1. Récupérer agbcc et Luvdis** dans `tools/`, que Git ignore :

```powershell
git clone -c core.autocrlf=false https://github.com/pret/agbcc tools/agbcc
git -C tools/agbcc checkout da598c1d918402c42c0c0d7128ba14567f3175e9
git clone https://github.com/aarant/luvdis tools/luvdis
git -C tools/luvdis checkout ec3a4e3ee3afe3e9b4a9c7ae8fffc65e1ea2096c
```

**2. Compiler les compilateurs**, une seule fois. Si MSYS2 n'a pas encore de compilateur, lancer d'abord
`pacman -S make mingw-w64-x86_64-gcc` dans son terminal.

```powershell
& C:\msys64\usr\bin\env.exe MSYSTEM=MINGW64 C:\msys64\usr\bin\bash.exe -l "$PWD/scripts/build_agbcc.sh"
& C:\msys64\usr\bin\env.exe MSYSTEM=MINGW64 C:\msys64\usr\bin\bash.exe -l "$PWD/scripts/build_agbcc_arm.sh"
```

Ils mettent `agbcc`, `old_agbcc` et `agbcc_arm` dans `tools/agbcc_build/`. Sous un autre système, lancer les deux
scripts avec `bash`, un compilateur C et `make`.

**3. Vérifier que tous les outils sont trouvés :**

```powershell
python build.py tools
```

devkitARM se trouve tout seul quand son installateur a donné sa valeur à `DEVKITARM` et pris son dossier habituel,
`C:\devkitPro`. Pour un outil rangé ailleurs, écrire un `tools.json` à côté de ce fichier, avec les seules lignes
utiles :

```json
{
  "agbcc": "D:/tools/agbcc_build",
  "binutils": "D:/devkitPro/devkitARM/bin",
  "luvdis": "D:/tools/luvdis"
}
```

**4. Reconstruire la cartouche :**

```powershell
python build.py
```

Il y en a pour quelques minutes, et la dernière ligne est `identical to the cartridge`. L'image est
`build/nfsu2.gba`. La commande échoue aussi quand une source ne donne plus les octets de la cartouche : une telle
source est remplacée par les octets d'origine, et l'image seule ne montrerait pas la faute.

## Les autres commandes

| Commande | Ce qu'elle fait |
|---|---|
| `python build.py test` | les tests des scripts (il faut `baserom.gba`, et une première reconstruction) |
| `python build.py media` | écrit les images, les sons et les modèles que le wiki montre |
| `python build.py site` | fait `site/`, le wiki en site web |
| `python build.py contents` | sort les textes, images, circuits, modèles, sons et film dans `assets/`, pour les modifier ; un fichier déjà là est gardé |
| `python build.py modified` | construit `build/nfsu2_modified.gba`, votre version, avec ce que vous avez changé dans `assets/` et `src/data/` |
| `python build.py augmented` | construit `build/nfsu2_augmented.gba`, avec les contenus cachés rallumés |

`modified` et `augmented` partent du résultat de `python build.py`, et le lancent d'abord s'il n'est pas là. Il
compare les sources à la cartouche : lancez-le donc avant de changer une table, pas après. Une table changée ne
redonne plus les octets de la cartouche, et la vérification le dit.

Les documents écrivent leurs commandes avec deux variables. Pour les lancer telles quelles :

```powershell
$gbaPython = "python"
$gbaRom = "baserom.gba"
```

**Ne jamais publier ce qui est construit ou exporté** : `build/`, `assets/`, `out/` et `output/` contiennent le jeu.
Git les ignore.

## Le wiki

Deux formes des mêmes pages, en anglais et en français :

- [le wiki de ce dépôt sur GitHub](https://github.com/sparklinghammer/nfsu2-gba/wiki/Accueil), à lire en ligne ;
- [`wiki/fr/index.html`](wiki/fr/index.html), à ouvrir dans un navigateur depuis une copie du dépôt, sans serveur. Il
  montre davantage : un garage 3D, les lecteurs des musiques et des bruitages, les galeries d'images et de modèles.
  Tout cela vient de votre cartouche : `python build.py media` l'écrit.

`python build.py site` fait `site/`, les pages HTML prêtes à mettre chez n'importe quel hébergeur : les liens vers les
sources mènent à ce dépôt, et un mot tient la place des médias du jeu.

## Où sont les choses

| Dossier | Ce qu'il contient |
|---|---|
| `src/game/` | le jeu, un fichier par sujet |
| `src/data/` | les tables, en C et en assembleur |
| `src/libc/`, `src/libgcc/`, `src/syscall/`, `src/packed/`, `src/crt0.s` | les bibliothèques, les appels du BIOS, les mixeurs compressés et le démarrage |
| `include/` | les structures, les constantes et les variables |
| `augmented/` | le code que la version augmentée ajoute |
| `ghidra/` | les noms des fonctions et des variables avec leurs preuves, en fichiers CSV |
| `scripts/`, `tests/` | la construction, les exports et les tests |
| `docs/`, `specs/` | les documents, en anglais |
| `wiki/` | le wiki, en anglais et en français (`wiki/fr/`) |

| Pour savoir | Lire |
|---|---|
| comment le jeu marche, page par page | [le wiki](https://github.com/sparklinghammer/nfsu2-gba/wiki/Accueil) |
| ce qui est établi, sujet par sujet | [la synthèse](docs/NFSU2_OVERVIEW.md) |
| le programme : mémoire, structures, fichiers | [la page moteur](docs/NFSU2_ENGINE.md) |
| ce que fait une fonction et qui l'appelle | [l'index des fonctions](docs/NFSU2_FUNCTION_INDEX.md) |
| ce que contient une variable | [la carte de la RAM](docs/NFSU2_RAM_MAP.md) |
| ce qui se trouve à une adresse | [la carte de la ROM](docs/NFSU2_ROM_MAP.md), [le code en mémoire rapide](docs/NFSU2_IWRAM_CODE.md) |
| un format et ses preuves | les specs : [modèles et circuits](specs/NFSU2_MODEL_FORMAT.md), [textures](specs/NFSU2_TEXTURE_FORMAT.md), [LZSS](specs/NFSU2_LZSS_CODEC.md), [personnalisation](specs/NFSU2_CUSTOMISATION.md), [textes et épreuves](specs/NFSU2_TEXT_AND_EVENTS.md), [sauvegarde](specs/NFSU2_SAVE_FORMAT.md), [son](specs/NFSU2_AUDIO.md) |
| ce qui reste ouvert | [STATUS.md](STATUS.md) |
| comment cela s'est fait, lot par lot | [le journal](docs/NFSU2_DECOMPILATION.md) |

Les documents nomment, comme preuves, des scripts, des tests et des captures absents de ce dépôt : ceux qui font
tourner le jeu sur un émulateur, ou qui regardent dans le compilateur. Le dépôt garde ce que la construction, les
exports et leurs tests demandent. Les specs et le journal sont des carnets de recherche, lot après lot.

## Crédits

Le jeu a été fait par Pocketeers pour EA Canada, avec une musique d'Allister Brimble. Ce travail s'appuie sur
[agbcc](https://github.com/pret/agbcc), [Luvdis](https://github.com/aarant/luvdis), devkitARM et mGBA.

## Licence

Les outils (`scripts/`, `tests/`, `build.py`) et le texte du wiki sont sous [licence MIT](LICENSE). Elle ne couvre ni
le programme et les tables du jeu, ni leurs documents, ni les captures d'écran : aucun droit n'est accordé ici sur
eux. `include/libc/` et `include/libgcc/` sont sous les licences qui y sont écrites.
