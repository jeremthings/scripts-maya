# Conventions

## Noms dans Maya (ce que les outils produisent et vérifient)

| Élément | Convention | Exemple |
|---|---|---|
| Groupe d'asset | `<Asset>_grp` | `Barrel_A_grp` |
| Mesh | `<Asset>_mesh` (ou nom de l'asset seul) | `Barrel_A_mesh` |
| Shape | `<transform>Shape` | `Barrel_A_meshShape` |
| Light | `<Nom>_lgt` | `Key_lgt` |
| Caméra | `<Nom>_cam` | `shot010_cam` |
| Shader Arnold | `<Matériau>_MAT` | `RustyMetal_MAT` |
| Shading group | `<Matériau>_SG` | `RustyMetal_SG` |
| Numérotation | `_01`, `_02`... (2 chiffres minimum) | `Rock_07` |
| Interdits | `pasted__`, `FBXASC045`, chiffres collés ajoutés par Maya (`Rock12`), noms en double | |

Le **Renamer** (option « Suffixe selon le type ») et le **Scene Doctor** appliquent et
contrôlent ces règles. Elles vivent dans `jerem_toolbox/core/naming.py`.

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
