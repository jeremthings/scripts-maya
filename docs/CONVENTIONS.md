# Conventions

## Noms dans Maya : la nomenclature

**Une seule source de vérité** : Paramètres > Nomenclature (`core/nomenclature.py`). Les outils
qui créent (Texture Builder, Ingest, Smart Assign, Material Unifier, Shader Library, StandIn
Tools, Grouper), renomment (Renamer « 5. Convention ») et contrôlent (Scene Doctor
« Nomenclature », Model Check) la suivent. Tu changes `_SH` en `_MAT` : tout suit, et l'ancien
suffixe devient une variante que la passe de nettoyage renomme.

### Suffixes par défaut (modifiables)

| Élément | Suffixe | Variantes reconnues (renommées) | Exemple |
|---|---|---|---|
| Groupe | `_grp` | `_GRP`, `_Grp`, `_group` | `Barrel_A_grp` |
| Mesh | `_mesh` | `_geo`, `_GEO`, `_msh`, `_MSH`, `_Mesh`, `_geom` | `Barrel_A_01_mesh` |
| Light | `_lgt` | `_LGT`, `_light`, `_lt` | `Key_lgt` |
| Caméra | `_cam` | `_CAM`, `_camera` | `shot010_cam` |
| Locator / courbe / joint | `_loc` / `_crv` / `_jnt` | majuscules, mot entier | `Aim_loc` |
| StandIn | `_SI` | `_ass`, `_standin` | `Tree_A_SI` |
| **Shader** | **`_SH`** | `_MAT`, `_mat`, `_mtl`, `_shader`, `_SHD` | `RustyMetal_SH` |
| **Shading group** | **`_SG`** | `SG` collé, `_sg`, `_SGN` | `RustyMetal_SG` |
| Shape | `<transform>Shape` | | `Barrel_A_01_meshShape` |
| Texture / place2d | aucun par défaut | `_file`, `_tex` / `_p2d` | |

### Règles minimales (activables une par une)

1. **Suffixe** : chaque élément finit par le suffixe de son type.
2. **Variante** : une variante reconnue est remplacée par TON suffixe (`_MAT` -> `_SH`).
3. **Unique** : un seul suffixe de type (`Rock_mesh_mesh`, `Rock_grp_mesh` -> `Rock_mesh`).
4. **Numéros** : sur N chiffres (2 par défaut), AVANT le suffixe : `Rock1`, `Rock_mesh1` ->
   `Rock_01_mesh`. Une lettre de variante + numéro complet est gardée : `Barrel_B02_mesh`.
5. **Pas de nom par défaut** de Maya : `pCube1`, `group3`, `lambert2`, `aiStandardSurface1`.
6. **Caractères** : lettres, chiffres, `_` ; commence par une lettre ; pas de `__`.
7. **SG = shader** : le shading group porte le nom de son shader (`Rock_SH` -> `Rock_SG`).
8. **Shape** : `<transform>Shape` (Scene Doctor).
9. **PascalCase** (désactivée par défaut) : `Rock_Wall`, pas `rock_wall`.

Interdits dans tous les cas : `pasted__`, `FBXASC045`, namespaces résiduels, noms en double.

### Hiérarchie

La hiérarchie de référence est un preset Scene Setup (Paramètres > Hiérarchie, ou bouton « En
faire la référence » dans Scene Setup). Le Scene Doctor signale : groupes manquants, groupes
racine hors preset, meshes posés à la racine.

## Colorspaces

| Map | Colorspace |
|---|---|
| basecolor, albedo, diffuse, emissive, subsurface color | **sRGB** (ou ACEScg si la texture est déjà en ACEScg) |
| roughness, metalness, normal, height, displacement, opacity, mask, AO | **Raw** |

Règles dans `jerem_toolbox/core/colorspace.py`. Le nom exact du colorspace est lu dans
la config OCIO active : `sRGB` en config Maya, `Utility - sRGB - Texture` en ACES 1.2.

## Versionnement du dépôt

- **Version** : `jerem_toolbox/VERSION`, en [SemVer](https://semver.org/lang/fr/) :
  - `1.0.1` : correction de bug, sans changement d'usage ;
  - `1.1.0` : nouvel outil ou nouvelle option ;
  - `2.0.0` : changement qui casse les habitudes (outil retiré ou renommé, presets incompatibles).
- **Chaque version** a une entrée dans `CHANGELOG.md` (Ajouté / Modifié / Corrigé / Retiré).
- **Le journal** (`JOURNAL.md`) garde le *pourquoi* : décisions, essais, pistes.
- **Le journal d'améliorations** (`docs/AMELIORATIONS.md`) est mis à jour **à chaque itération** :
  améliorations par domaine (UI/UX, Outils, Scripts/code, Installation, Doc), problèmes
  potentiels repérés avec leur prévention, backlog priorisé.
- **Avant chaque commit** : `python dev/gen_docs.py` puis `python dev/check.py` (doit afficher OK).
- **Commits** : un sujet clair à l'impératif, par exemple `Scene Doctor: ajoute le contrôle des UV sets vides`.
- **Tag git** à chaque version : `git tag v1.1.0 && git push --tags`.

## Ajouter un outil

1. Crée `jerem_toolbox/tools/<catégorie>/<mon_outil>.py`, avec une fonction d'entrée :
   ```python
   from jerem_toolbox.ui.widgets import ToolDialog, button

   def show():
       class MonOutil(ToolDialog):
           TOOL_ID = "mon_outil"
           def build(self, layout):
               layout.addWidget(button(u"Faire", self.faire, kind="primary"))
           def faire(self):
               ...
               self.status(u"Fait.", "ok")
       return MonOutil.launch()
   ```
   `ToolDialog` donne gratuitement l'en-tête (icône, nom, pastille, aide **?**), la ligne
   « Quand : ... » et la barre de statut.
2. Ajoute un `Tool(...)` dans `jerem_toolbox/registry.py` : nom, catégorie, `short`, `when`,
   `how`, `level`, `notes`. **Écris pour un artiste** : « quand » avant « comment », pas de jargon.
3. Icône : ajoute un glyphe dans `dev/gen_icons.py`, puis `python dev/gen_icons.py`.
4. Aperçu animé (conseillé) : une capture de l'outil en action, 320 x 180 px, < 1 Mo,
   dans `jerem_toolbox/resources/previews/<id>.gif` (ou une animation dans `dev/gen_previews.py`).
5. `python dev/gen_docs.py`, puis `python dev/check.py`.
6. Mets à jour `CHANGELOG.md`, `JOURNAL.md` et `docs/AMELIORATIONS.md`, monte `VERSION`, commit.

## Règles de code

- **Python 3.7** (Maya 2022) : pas de `:=`, pas de `print(f"{x=}")`, pas de `dict | dict`.
  Vérifie avec `vermin -t=3.7- jerem_toolbox`.
- Qt **uniquement** via `from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets`
  (PySide2 / PySide6 automatique).
- **Toute modification de scène dans un `undo_chunk`** (`core/maya_utils.py`) : un clic = un Ctrl+Z.
- Ne jamais toucher aux noeuds référencés ni aux noeuds par défaut de Maya (`PROTECTED_NODES`).
- **Aucun chemin studio en dur.** Utilise `prefs.user_dir()` ou demande un dossier.
- Messages à l'artiste en français clair ; le détail technique va dans le Script Editor.
