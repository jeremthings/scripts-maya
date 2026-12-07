# Charte de design - Jerem Toolbox

Une seule règle derrière toutes les autres : **l'artiste doit retrouver ses repères dans
chaque fenêtre, sans lire**. Même tête, même bouton principal au même endroit, mêmes
couleurs pour le même sens, mêmes mots pour le même geste.

`dev/check.py` vérifie automatiquement les règles marquées 🤖.

---

## 1. Anatomie d'une fenêtre

```
┌──────────────────────────────────────────────────────────┐
│ [icône] Nom de l'outil              [PASTILLE] [⋯] [?]   │  en-tête commun (ToolDialog)
│         la QUESTION à laquelle l'outil répond ?          │  registry.QUESTIONS 🤖
│ ▌Quand : dans quelle situation l'ouvrir                  │  bandeau « Quand »
│                                                          │
│  ce sur quoi on agit   (sélection vivante, dossier...)   │  1. la cible
│  réglages              (cadres, cases, curseurs)         │  2. les réglages
│ ┌──────────────────────────────────────────────────────┐ │
│ │               ACTION PRINCIPALE                      │ │  3. UN gros bouton
│ └──────────────────────────────────────────────────────┘ │
│  résultat              (compteurs, tableau, journal)     │  4. le résultat
│  actions secondaires   (rares : le reste va dans ⋯)      │
│ statut du dernier clic (vert / orange / rouge)           │  5. la ligne de statut
└──────────────────────────────────────────────────────────┘
```

- Toutes les fenêtres Qt héritent de `ToolDialog` 🤖 (TOOL_ID présent dans le registre).
- **La question** (v0.16) : chaque outil a une question dans `registry.QUESTIONS`, qui finit par « ? » 🤖.
  Elle dit au premier coup d'œil si c'est la bonne fenêtre ; le résumé passe en infobulle.
- **« ⋯ »** (v0.16) : tout ce qu'on règle une fois ou rarement (cases d'options, presets, import /
  export JSON, rapports, « Réparer... »). `self.add_more(texte, fonction)` ; une option cochable =
  `act = self.add_more(texte)` puis `act.setCheckable(True)`. Le bouton est caché tant que le menu est vide.
- **Onglets d'une autre fenêtre** : `ToolDialog(parent, embedded=True)` donne la même fenêtre sans
  en-tête, à poser dans un onglet (modes d'Assign+).
- Les outils encore en fenêtre Maya « cmds » reçoivent la **même en-tête** et les mêmes
  couleurs à l'ouverture (`ui/cmds_skin.py`), sans changer leur code.
- Une fenêtre = une instance : la rouvrir ramène la même.

## 2. Boutons : une hiérarchie, pas une couleur au hasard

| Rang | Widget | Rendu | Quand |
|---|---|---|---|
| 1 | `big_button("VERBE EN MAJUSCULES")` | dégradé bleu-vert, 44 px | L'action pour laquelle on a ouvert la fenêtre. **Un seul par vue** (une fenêtre, un onglet, une section de la page Paramètres) 🤖, texte en MAJUSCULES 🤖 |
| 2 | `button(..., kind="primary")` | vert | L'action principale d'un sous-bloc (Enregistrer, Appliquer le damier, OK d'un dialogue) |
| 3 | `button(...)` | gris | Actions courantes |
| 4 | `button(..., kind="flat")` | contour | Actions secondaires : Rafraîchir, Importer / Exporter, Retirer, « ... » |
| ! | `button(..., kind="danger")` | rouge | Seulement ce qui **supprime ou défait beaucoup** (Tout sécher). Jamais sur un bouton « sûr » |

`kind` n'accepte que `primary`, `flat`, `danger` 🤖.

## 3. Placement

- Le gros bouton **suit ce sur quoi il agit** : après la cible et les réglages, avant le
  résultat. Outils « sur la sélection » (UV, NGon Fixer, Grid Fill, Model Check) : il est en
  haut, la sélection étant la cible. Outils « à configurer » (Path Mapper, StandIn Tools,
  Smart Assign) : il est sous les réglages.
- Les boutons secondaires sont **sous** le gros bouton, alignés à gauche, avec un ressort.
- « ... » ouvre toujours un sélecteur de fichier / dossier ; « ▾ » donne les récents.

## 4. Textes

- **Français, tutoiement**, phrases courtes. Pas d'anglais dans les libellés de bouton 🤖
  (sauf les noms propres de Maya / Arnold : UV Editor, StandIn, aiStandardSurface, IES...).
- Un bouton = un **verbe à l'infinitif** (Remapper, Exporter, Redresser les UV).
  Majuscule seulement au premier mot ; MAJUSCULES pour le gros bouton.
- « ... » à la fin d'un libellé = une fenêtre va s'ouvrir avant d'agir.
- Chaque bouton a une **infobulle** qui dit ce qui se passe, et « Ctrl+Z » si c'est annulable.
- Ligne de statut après CHAQUE clic : vert fait, orange à regarder, rouge arrêté.
  Elle dit combien (« 12 chemins remappés »), et comment revenir en arrière.
- Accents partout, y compris dans les messages d'erreur.

## 5. Couleurs (`ui/style.py`, dictionnaire `C`)

| Jeton | Sens unique |
|---|---|
| `accent` #4FC1A6 | focus, cases cochées, bandeau « Quand », progression |
| `safe` #6CC17A | OK, trouvé, ✔ |
| `edit` #E5A54B | à vérifier, modifie la scène, en retard |
| `danger` #E06C75 | erreur, introuvable, supprime |
| `info` #61AFEF | information neutre |
| `text` / `text_dim` / `text_faint` | texte, secondaire, aide |

Une couleur ne change jamais de sens d'un outil à l'autre. Les couleurs de catégorie (vert
Modeling, violet Shading...) ne servent qu'aux icônes et aux titres de catégorie.

## 6. Titres et blocs

- `label(texte, "section")` : titre de section (petit, gras, souligné d'un filet) ; même
  style que le titre d'un `QGroupBox`. Un cadre `QGroupBox` quand les contrôles forment un
  tout (Damier UV, Transfert d'UV, Règles) ; un titre de section quand c'est une liste de
  boutons (Pivots, Exposition).
- `label(texte, "faint")` : aide sous un bloc. `"dim"` : libellé de champ.
- Objets de label autorisés : `h1`, `h2`, `section`, `dim`, `faint`, `when` 🤖.
- Compteurs : `stat_box("LIBELLÉ EN MAJUSCULES")`, trois au plus par rangée.

## 7. Comportement

- Un clic = un Ctrl+Z (`undo_chunk`). Ce qui ne s'annule pas (fichiers écrits, références
  rechargées) est **dit** dans l'infobulle, et demandé avant si c'est risqué.
- Rien ne se passe à l'ouverture d'une fenêtre, sauf une analyse en lecture seule.
- Les réglages se souviennent d'eux-mêmes (préférences) : dossier, mode, onglet, options.
- Les tableaux : clic sur une ligne = sélection dans Maya.
- Glisser-déposer accepté partout où on attend un fichier ou un dossier.

## 8. Icônes et aperçus

- Icône d'outil : pastille 64 px, dégradé de la couleur de catégorie, glyphe blanc au trait
  (`dev/gen_icons.py`). Actions rapides et barres : glyphe gris au trait, sans fond.
- GIF d'aperçu : **illustratifs** (choix de Jérémie), 320 x 180, même palette sombre,
  titre en vert d'accent en haut à gauche, légende grise en bas (`dev/gen_previews.py`).

## 9. Avant de livrer une fenêtre

1. Capture : `python dev/ui_preview.py <id>` et relire l'image.
2. Les 5 zones de l'anatomie sont-elles dans l'ordre ? Un seul gros bouton ?
3. Tout est en français, avec accents, infobulles comprises ?
4. Chaque clic écrit une ligne de statut ?
5. `python dev/check.py` : OK.
