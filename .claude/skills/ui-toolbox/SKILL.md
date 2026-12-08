---
name: ui-toolbox
description: Construire ou retoucher une fenêtre Qt de la Jerem Toolbox (ToolDialog, PySide2/6) sans chevauchement ni crash - règles de docs/DESIGN.md, audit UI de check.py, pièges déjà rencontrés, capture d'écran hors Maya. À lire avant de créer ou modifier une fenêtre d'outil (jerem_toolbox/tools/*, jerem_grunge/fenetre.py).
---

# Fenêtres de la toolbox : UI / UX

Règles générales : `docs/DESIGN.md` (les relire). L'UI / UX est au cœur de la toolbox :
deux clics pour le cas courant, le reste replié.

## Structure

- Hériter de `ToolDialog` (`jerem_toolbox/ui/`), `TOOL_ID` = id du registry, `DEFAULT_SIZE`.
- Une carte « cible » en haut (ce sur quoi l'outil va agir, mis à jour par un timer ~800 ms
  qui ne rafraîchit **que si la sélection a changé**).
- Une action principale en `big_button` ; actions rares dans un menu ⋯.
- Toute action qui modifie la scène : `undo_chunk` ; un glisser de curseur = un seul chunk
  (ouvrir au press, fermer au release).
- Un décorateur de garde (`@sur`) autour des slots : une exception s'affiche dans la barre
  d'état, jamais de traceback qui casse la fenêtre.

## Pièges déjà payés

- **Chevauchement** : `fit_height` limite la fenêtre à hauteur d'écran − 60 ; les labels à
  hauteur variable (word wrap) + une QListWidget en IconMode qui grandit = des widgets qui
  se recouvrent. Remèdes : hauteur fixe des listes (IconMode en une ligne, défilement
  horizontal, `setWrapping(False)`), lignes de réglages dans un conteneur de hauteur fixe,
  moins de titres de section.
- **Audit G1** : QSpinBox / QDoubleSpinBox hauteur min 30 px (check échoue en dessous).
- Largeur des onglets / boutons calculée avec `fontMetrics`, jamais en dur.
- Curseurs en cm : échelle log (0.5 → 500 cm sur une course utile).
- Ne jamais lire/écrire la scène dans `__init__` sans garde : la fenêtre doit s'ouvrir sur une
  scène vide.

## Animations

- Une seule brique : `jerem_toolbox/ui/fil.py` (`fil.creer(parent, gauche, droite)`, puis `.play(ok)`).
- Règle : animer seulement APRÈS une action, < 1 s, puis minuteur arrêté ; halo = pixmap pré-dessinée,
  jamais QGraphicsBlurEffect ; respecter `settings.get("animations")` ; jamais d'exception dans paintEvent.

## Vérifier hors Maya

- `python dev/check.py` construit toutes les fenêtres (PySide6 + `fake_maya`), lance l'audit
  UI et le test du singe (clics au hasard).
- Capture pour la doc : script qui monte un graphe simulé, ouvre la fenêtre en offscreen,
  `grab()` -> `docs/img/fenetres/<id>.png`, et **vérifie les chevauchements** (rectangles des
  widgets visibles frères qui s'intersectent) avant d'enregistrer.
- `python dev/gen_ui_mock.py` régénère l'aperçu HTML de l'interface.
- Statut 🧪 tant que la fenêtre n'a pas été ouverte dans Maya.
