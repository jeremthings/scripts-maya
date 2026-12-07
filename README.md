<p align="center"><img src="jerem_toolbox/resources/icons/logo.png" width="72"></p>

<h1 align="center">Jerem Toolbox</h1>
<p align="center"><b>La boîte à outils Maya du set dress, du nettoyage de scène et des shaders Arnold.</b><br>
Maya 2022 (Python 3.7 / PySide2), compatible 2023-2025 · Arnold (MtoA) · v0.24.0</p>

---

<img src="docs/img/main_window.png" align="right" width="380">

### Pourquoi

Des dizaines de scripts accumulés en production (nettoyage, builders de shaders,
set dress...) étaient éparpillés dans des fichiers texte et une ancienne toolbox de
80 boutons. Cette version les **réunit en 40 outils clairs**, pensés pour l'artiste et pour **gagner du temps** :

- **une fenêtre** dockable qui s'ouvre sur l'**Accueil** (tes favoris + tes derniers outils), une recherche ;
- **une seule barre d'actions** avec TES gestes épinglés (clic droit pour en ajouter / retirer), et les
  menus **Maya ▾** (Hypershade, Outliner, Render...), **Vue ▾** (textures, wire, isoler...), **Plus ▾** ;
- une **pastille Santé** (✔ / ● / ✖) qui dit tout de suite si la scène est propre, et une fenêtre Santé
  qui mène à Scene Doctor, Model Check et Checklists ;
- des **aperçus animés** (GIF) qui montrent ce que fait l'outil ; la doc se lit dans Maya, hors ligne ;
- **Quick Sets** : sélections mémorisées (objets ou faces) en pastilles dans la barre SETS (visible dès qu'il y a un set), un clic pour les rappeler ;
- **Assign+** : LA porte pour mettre un shader. Sélection (shader, SG ou textures + objets / faces) assignée QUOI QU'IL ARRIVE (répare « Connection not made »), ou onglets **Par nom / UDIM** et **Bibliothèque** ;
- **elle apprend de ton usage** (local, ~4 Ko, jamais envoyé) : outils oubliés rangés, tes gestes fréquents proposés à l'épinglage, recherche qui comprend « canette », « reste gris », « trou » ;
- **même gabarit partout** : sous le nom, la question à laquelle l'outil répond ; un gros bouton ; les réglages rares rangés dans **⋯** ;
- **Labo 🧪** : tes propres scripts .py / .mel à l'essai, lancés depuis la toolbox (dossier perso, jamais dans le dépôt) ;
- **Paramètres** : TA nomenclature (_SH ou _MAT, _mesh ou _geo...), colorspaces, hiérarchie, sécurité, dossiers ; tous les outils la suivent, une passe de nettoyage remet l'existant d'aplomb ;
- **Path Mapper** et **StandIn Tools** : chemins remappés d'un coup, StandIns exportés / versionnés / bouclés ;
- **Enchaînements** : tes recettes (nettoyer un import, publier, avant rendu...) en UN clic et un seul Ctrl+Z ;
- **Model Check** : sanity check de 39 contrôles (scène, noms, transforms, topologie, UV), jusqu'à la face fautive ;
- **Modeling & UV** : UV redressées, n-gons convertis, trous bouchés en quads (2e bouton d'étagère) ;
- tes **réglages en JSON** (export / import), presets Wetness à partager ;
- **Ingest** : n'importe quel asset (Sketchfab, Blender...) importé propre, shaders compris ;
- clic droit sur un outil : **étagère** ou **raccourci clavier** ;
- chaque outil dit **quand l'utiliser** (survol) et **comment** (bouton **?**) ;
- une **pastille** prévient du risque : 🟢 sûr · 🟠 modifie (Ctrl+Z) · 🔴 sauvegarde avant ;
- **un clic = un seul Ctrl+Z**, partout ;
- **aperçu avant d'appliquer** quand l'action est lourde (Renamer, Scene Doctor, builders).

### Installation (10 secondes)

1. Télécharge ou clone ce dépôt **où tu veux** (disque local, autre disque, réseau), ex : `D:/tools/scripts-maya`.
   Ne le déplace plus ensuite (sinon refais l'étape 2).
2. **Glisse-dépose `INSTALL_JeremToolbox_<version>.py` dans le viewport de Maya.**
3. Une étagère **JeremToolbox** apparaît avec 7 boutons (logo = toolbox, cube vert = Modeling & UV, puis Assign+, Santé, Save +1, Ingest, Brick Wall), et la toolbox s'ouvre.
4. Pour tester : Pipeline > **Crash Test**, puis [docs/TESTS.md](docs/TESTS.md).

Mise à jour : `git pull` (ou recopie le dossier), puis le bouton **⟳ Recharger** en
haut de la toolbox. Détails et installation studio : [docs/INSTALL.md](docs/INSTALL.md).

<br clear="right">

## Les outils

| | Scène & Clean | | Set Dress |
|---|---|---|---|
| <img src="jerem_toolbox/resources/icons/scene_doctor.png" width="24"> | **Scene Doctor** : 24 contrôles, réparation en un clic | <img src="jerem_toolbox/resources/icons/setdress_organizer.png" width="24"> | **SetDress Organizer** : range un set (noms, hiérarchie, tri, lights) |
| <img src="jerem_toolbox/resources/icons/renamer.png" width="24"> | **Renamer** : renommage en lot avec aperçu | <img src="jerem_toolbox/resources/icons/group_per_asset.png" width="24"> | **Group per Asset** : un groupe par mesh sous une racine |
| <img src="jerem_toolbox/resources/icons/scene_setup.png" width="24"> | **Scene Setup** : hiérarchies de groupes (presets JSON) | <img src="jerem_toolbox/resources/icons/transform_tools.png" width="24"> | **Transform Tools** : pivots, poser au sol / sur surface, random, instances, sélection |
| | | <img src="jerem_toolbox/resources/icons/asset_layout.png" width="24"> | **Asset Layout** : aligner les assets pour la review |
| | | <img src="jerem_toolbox/resources/icons/color_tags.png" width="24"> | **Color Tags** : couleurs outliner / viewport |

| | Shading | | Lighting & Pipeline |
|---|---|---|---|
| <img src="jerem_toolbox/resources/icons/texture_builder.png" width="24"> | **Arnold Texture Builder** : dossier de textures -> aiStandardSurface | <img src="jerem_toolbox/resources/icons/light_scatter.png" width="24"> | **Light Scatter** : lights dispersées sur des meshes |
| <img src="jerem_toolbox/resources/icons/material_unifier.png" width="24"> | **Material Unifier** : fusion des doublons FBX | <img src="jerem_toolbox/resources/icons/light_tools.png" width="24"> | **Light Tools** : exposure en stops, AOV, area -> plane |
| <img src="jerem_toolbox/resources/icons/texture_manager.png" width="24"> | **Texture & Colorspace Manager** : colorspaces, manquants, repath, UDIM | <img src="jerem_toolbox/resources/icons/checklist.png" width="24"> | **Checklists** : listes cochables, sauvées dans la scène |
| <img src="jerem_toolbox/resources/icons/wetness.png" width="24"> | **Wetness** : taches, flaques et coulures sur les shaders, réversible | <img src="jerem_toolbox/resources/icons/save_incremental.png" width="24"> | **Save +1** · **Export par Asset** · **Thumb Cam** · **Clipboard** |
| <img src="jerem_toolbox/resources/icons/assign_by_name.png" width="24"> | **Smart Assign** : shader -> mesh du même nom, ou un shader par tuile UDIM | <img src="jerem_toolbox/resources/icons/ingest.png" width="24"> | **Ingest** : importer n'importe quel asset, propre |
| <img src="jerem_toolbox/resources/icons/anti_tiling.png" width="24"> | **Anti-tiling & OSL** : casser la répétition des textures | <img src="jerem_toolbox/resources/icons/shader_library.png" width="24"> | **Shader Library** : tes shaders préférés, rangés, en un clic |
| <img src="jerem_toolbox/resources/icons/roughness_gamma.png" width="24"> | **Roughness Gamma** · **Shader Split Preview** · **TX Converter** | <img src="jerem_toolbox/resources/icons/chains.png" width="24"> | **Enchaînements** : plusieurs outils en un clic · **Crash Test** |
| <img src="jerem_toolbox/resources/icons/path_mapper.png" width="24"> | **Path Mapper** : remapper tous les chemins (table De -> Vers) | <img src="jerem_toolbox/resources/icons/standin_tools.png" width="24"> | **StandIn Tools** : .ass, versions, boucles |

| | Modeling & UV | | |
|---|---|---|---|
| <img src="jerem_toolbox/resources/icons/uv_tools.png" width="24"> | **UV Straighten** : îles redressées, rangées, damier, transfert | <img src="jerem_toolbox/resources/icons/ngon_fixer.png" width="24"> | **NGon Fixer** : n-gons -> quads, un clic |
| <img src="jerem_toolbox/resources/icons/grid_fill.png" width="24"> | **Grid Fill** : boucher un trou en quads, aperçu en direct | <img src="jerem_toolbox/resources/icons/model_check.png" width="24"> | **Model Check** : contrôle qualité, profils, rapport |

➡️ **Fiche complète de chaque outil : [docs/TOOLS.md](docs/TOOLS.md)** (même texte que le bouton **?** dans Maya).

## Documentation

| Fichier | Contenu |
|---|---|
| [docs/apercu_interface.html](docs/apercu_interface.html) | **Aperçu interactif** de la toolbox dans un navigateur, hors ligne : survols, menus, épingles, recherche, vraies fenêtres (généré) |
| [docs/TOOLS.md](docs/TOOLS.md) | Chaque outil : ce qu'il fait, quand l'utiliser, comment (généré) |
| [docs/INSTALL.md](docs/INSTALL.md) | Installation perso, studio, dépannage |
| [docs/CONVENTIONS.md](docs/CONVENTIONS.md) | Conventions de noms, versionnement, ajouter un outil |
| [docs/INVENTAIRE.md](docs/INVENTAIRE.md) | D'où vient chaque outil : script d'origine -> outil actuel, ou pourquoi il a été écarté |
| [docs/TESTS.md](docs/TESTS.md) | **Scénarios de test rapides** sur la scène Crash Test |
| **Pipeline > Exemples** (dans la toolbox) | Ouvre les scènes d'exemple avec leur démarche pas à pas, et l'outil qui va avec |
| [exemple/render_passes/](exemple/render_passes/LISEZMOI.md) | **Scène d'exemple Render Passes** : 9 passes, des cas simples aux complexes (matte, ombres, atmosphère, AOV, StandIn) |
| [docs/RECETTES.md](docs/RECETTES.md) | **Workflows complets** : asset externe, kit FBX, scène reçue, set dress, pluie, rendu, livraison |
| [docs/OSL.md](docs/OSL.md) | Analyse des shaders OSL : lesquels valent le coup |
| [docs/DESIGN.md](docs/DESIGN.md) | Charte de design : anatomie d'une fenêtre, boutons, textes, couleurs |
| [LICENSE](LICENSE) | **Licence MIT** : libre d'utiliser, modifier et redistribuer, en gardant la notice |
| [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md) | Code et idées tiers, avec leur licence |
| [docs/AMELIORATIONS.md](docs/AMELIORATIONS.md) | Améliorations par itération (UI/UX, outils, code, installation, doc), risques repérés, backlog |
| [JOURNAL.md](JOURNAL.md) | Journal de bord : décisions, état, pistes |
| [CHANGELOG.md](CHANGELOG.md) | Historique des versions |

## Arborescence

```
scripts-maya/
├── INSTALL_JeremToolbox_<version>.py        <- glisser dans Maya
├── jerem_toolbox/
│   ├── registry.py             <- LA liste des outils (nom, doc, icône, module)
│   ├── launcher.py             <- lancement + gestion d'erreur
│   ├── core/                   <- Qt, undo, colorspaces, noms, préférences
│   ├── ui/                     <- fenêtre principale, style, widgets communs
│   ├── tools/
│   │   ├── scene/              <- Scene Doctor, Renamer, Scene Setup, actions rapides
│   │   ├── setdress/           <- Organizer, Group per Asset, Transform Tools, Layout, Color Tags
│   │   ├── shading/            <- Texture Builder, Unifier, Texture Manager, Wetness...
│   │   ├── lighting/           <- Light Scatter, Light Tools, Render Passes 🧪
│   │   └── pipeline/           <- Save +1, Checklists, Export, Thumb Cam, Clipboard
│   ├── data/                   <- presets Scene Setup, modèles de checklists
│   └── resources/icons/        <- icônes PNG + sources SVG
├── exemple/render_passes/      <- scène .ma d'exemple + StandIn .ass + LISEZMOI
├── shader_library/             <- bibliothèque de shaders (Glass/, Metal/, Rock/...)
├── docs/                       <- documentation
└── dev/                        <- outils de développement (icônes, doc, tests hors Maya)
```

## Pour les développeurs

```bash
python dev/check.py        # registry cohérent, imports OK, tests des fonctions pures
```
```bash
python dev/gen_docs.py     # régénère docs/TOOLS.md + docs/index.html depuis registry.py
```
```bash
python dev/gen_icons.py    # régénère les icônes (pip install cairosvg)
```
```bash
python dev/gen_previews.py # régénère les GIF d'aperçu (Pillow, numpy)
```
```bash
python dev/ui_preview.py   # captures des fenêtres hors Maya (pip install PySide6)
```
```bash
python dev/capture_windows.py   # captures de chaque fenêtre d'outil pour l'aperçu interactif
```

Ajouter un outil : voir [docs/CONVENTIONS.md](docs/CONVENTIONS.md#ajouter-un-outil).

## Licence

[MIT](LICENSE). Le code repris d'ailleurs garde sa propre licence : voir [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).
