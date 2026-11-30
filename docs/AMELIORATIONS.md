# Journal des améliorations

Tenu **à chaque itération** (chaque commit de fond ou chaque version). Son but :
voir ce qui s'améliore et **prévenir les problèmes avant qu'ils arrivent en production**.

Il complète les autres fichiers sans les répéter :

| Fichier | Rôle |
|---|---|
| `CHANGELOG.md` | **Quoi** : liste officielle par version |
| `JOURNAL.md` | **Pourquoi** : décisions, contexte, ce qui a été testé |
| `docs/AMELIORATIONS.md` (ce fichier) | **Qualité** : améliorations par domaine, risques, backlog |

## Les 5 domaines

| Code | Domaine | Ce qu'on y suit |
|---|---|---|
| **UI** | UI / UX | Fenêtres, lisibilité, clics, retours à l'artiste, accessibilité, petits écrans |
| **OUT** | Outils | Comportement des outils côté artiste : résultats, cas limites, sécurité de la scène |
| **CODE** | Scripts / code | Architecture, dette technique, compatibilité Maya / Python, performance, tests |
| **INST** | Installation & pipeline | Installation, mises à jour, versions, GitHub, ferme de rendu |
| **DOC** | Documentation | Fiches outils, journal, conventions, clarté |

## Légende

- **Statut** : ✅ fait · 🔧 en cours · 📋 prévu · 🧪 à tester dans Maya
- **Risque** : 🔴 peut casser ou abîmer une scène · 🟠 gêne ou résultat faux · 🟢 confort
- **Priorité backlog** : P1 prochaine itération · P2 bientôt · P3 un jour

---

## Itération 0.1.0 (suite 2) - 2026-11-30

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Recherche insensible aux accents : « scene » trouve « Scène », « eclairage » trouve « éclairage » | ✅ |
| UI | Renamer : une regex invalide affiche une erreur rouge au lieu d'échouer en silence | ✅ |
| OUT | Transform Tools > Poser sur la surface : rayons lancés seulement depuis le bas de l'objet, 1 500 au maximum. Avant, un rocher de 100 000 vertices lançait 100 000 rayons et pouvait figer Maya | ✅ 🧪 |
| INST | Installeur : chemin du dossier correctement échappé (apostrophes, accents, espaces). Le dossier peut être posé n'importe où | ✅ |
| CODE | `dev/check.py` refuse tout chemin studio ou e-mail dans le dépôt (dépôt public) | ✅ |
| CODE | `dev/check.py` vérifie que `docs/TOOLS.md` est à jour avec le registre | ✅ |
| DOC | Création de ce journal d'améliorations, et règle « mettre à jour à chaque itération » dans `CLAUDE.md` et `docs/CONVENTIONS.md` | ✅ |

---

## Itération 0.1.0 (suite 1) - 2026-11-30 : Wetness v2

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| OUT | Wetness : taches façon marbre (aiNoise + distorsion), flaques au sol, coulures en V depuis le haut de chaque objet, texture de coulures possible | ✅ 🧪 |
| OUT | Wetness : aperçu de chaque étape du masque dans l'IPR (Final / Taches / Flaques / Coulures) | ✅ 🧪 |
| UI | Wetness : réglages groupés par thème (Pluie, Taches, Coulures, Matériau), zone défilante | ✅ |
| CODE | Recette du masque mise au point hors Maya (`dev/preview_wetness.py`) avant la traduction en noeuds | ✅ |
| INST | Version renumérotée 0.1.0 | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| OUT | 🟠 | Les noms de sorties MtoA (`outValueY`, `outValue`) peuvent différer selon la version | L'outil essaie plusieurs noms et prévient s'il ne trouve rien. À confirmer au 1er test (JOURNAL) |
| OUT | 🟠 | Coulures fausses après déplacement ou scale d'un objet (le sommet est mémorisé) | Bouton « Coulures : recalculer les sommets ». P2 : recalcul automatique au moment de « Mouiller » |
| OUT | 🟠 | Échelles pensées pour une scène en cm : en m, taches et coulures 100 fois trop grandes | P2 : lire l'unité de la scène (`cmds.currentUnit`) et compenser |
| OUT | 🟢 | Texture de coulures en triplanaire : orientation à vérifier sur les faces X / Z | P2 : exposer la rotation si besoin |
| OUT | 🟢 | Deux shaders de même nom court dans deux namespaces différents | Les noeuds créés gardent le namespace du shader, pas de collision attendue. À surveiller |

---

## Itération 0.1.0 - 2026-11-30 : refonte

### Améliorations faites

| Domaine | Amélioration | Statut |
|---|---|---|
| UI | Fenêtre unique dockable : catégories, recherche, favoris, actions rapides | ✅ |
| UI | Chaque outil affiche « Quand l'utiliser », une pastille de risque et une aide **?** | ✅ |
| UI | 41 icônes cohérentes (une couleur par catégorie), thème sombre aligné sur Maya | ✅ |
| OUT | 80 boutons + 26 scripts -> 23 outils + 6 actions rapides (détail dans INVENTAIRE.md) | ✅ |
| OUT | Nouveaux : Scene Doctor, Renamer, Texture Manager, Transform Tools, Checklists, Wetness | ✅ 🧪 |
| OUT | Un clic = un Ctrl+Z, noeuds référencés et noeuds par défaut jamais touchés | ✅ |
| CODE | Registre unique -> UI + doc générées, impossible qu'elles divergent | ✅ |
| CODE | Socle commun : `core/` (Qt, undo, colorspaces, noms, préférences) | ✅ |
| CODE | 100 % Python 3.7 (vérifié par vermin), PySide2 / PySide6 automatique | ✅ |
| INST | Installeur glisser-déposer + étagère | ✅ |
| INST | Aucun chemin studio, aucun outil tiers (dépôt public) | ✅ |
| DOC | README, TOOLS (généré), INSTALL, CONVENTIONS, INVENTAIRE, OSL, JOURNAL | ✅ |

### Problèmes potentiels repérés

| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|
| CODE | 🔴 | **Rien n'a encore tourné dans un vrai Maya** : tests hors Maya uniquement (faux module maya) | Protocole de premier test dans JOURNAL.md. Chaque outil passe à ✅ seulement après un test réel |
| OUT | 🔴 | Scene Doctor > « Shaders / SG inutilisés » appelle `MLdeleteUnused`, qui peut aussi supprimer des noeuds utilitaires non branchés gardés exprès | Pastille + Save +1 conseillé. P1 : n'effacer que les noeuds listés, sans `MLdeleteUnused` |
| OUT | 🔴 | Scene Doctor > « Historique » supprime aussi les déformeurs et les rigs | Pas inclus dans « Tout réparer (sûr) », manuel seulement, explication dans la fiche |
| OUT | 🟠 | Scene Doctor > « Noms en double » renomme en `_01`, `_02`... : des scripts ou exports qui visent l'ancien nom ne le trouvent plus | Manuel seulement. P2 : aperçu des nouveaux noms avant d'appliquer |
| OUT | 🟠 | Transform Tools > « Copies -> instances » supprime les copies : leurs shaders, attributs ou enfants propres sont perdus | P1 : vérifier que copies et master ont le même shader, et prévenir sinon |
| OUT | 🟠 | Texture Manager > AUTO : rôle deviné par le nom. Les suffixes d'une lettre (`_D`, `_N`, `_R`) ne sont volontairement pas reconnus | Ligne marquée « ? » + compteur « non devinées ». P2 : table de suffixes éditable |
| OUT | 🟠 | Renamer en scène entière avec préfixe / numérotation renommerait tout | Confirmation obligatoire si rien n'est sélectionné |
| OUT | 🟢 | Thumb Cam : les patchs v1.5 s'appliquent par-dessus la v1.4 (fonctions remplacées au chargement) | P2 : fusionner les patchs dans le code |
| CODE | 🟠 | Outils intégrés très longs (Material Unifier 3 200 lignes, Texture Builder 2 000) avec leurs propres helpers en double (colorspaces, noms) | P2 : brancher progressivement leurs helpers sur `core/`, sans changer leur comportement |
| CODE | 🟠 | « Recharger » pendant qu'une fenêtre d'outil est ouverte : ses boutons pointent encore vers l'ancien code | Fermer les outils avant de recharger. P2 : `reload_toolbox` ferme les fenêtres connues |
| UI | 🟢 | Les outils intégrés (fenêtres `cmds`) n'ont pas le même look que les outils Qt | P3 : habillage commun (en-tête Quand / ?) via un wrapper |
| UI | 🟢 | La fenêtre dockée n'est pas restaurée au redémarrage de Maya | Bouton de l'étagère. P3 : `uiScript` du workspaceControl |
| UI | 🟢 | Petits écrans : la fenêtre Wetness fait 820 px de haut | Zone défilante. P3 : sections repliables |
| INST | 🟠 | Le bouton de l'étagère retient l'emplacement du dossier : s'il est déplacé, le bouton ne marche plus | Documenté. Refaire le glisser-déposer |
| INST | 🟢 | Les tags / releases ne peuvent pas être poussés depuis la session Claude | Jérémie crée la release sur GitHub (Releases > Draft a new release) |
| DOC | 🟢 | `docs/TOOLS.md` à régénérer après chaque modification du registre | Vérifié automatiquement par `dev/check.py` |

---

## Backlog par domaine

Repris et réordonné à chaque itération. Un point fait passe dans l'itération concernée ci-dessus.

### UI / UX
| Prio | Amélioration |
|---|---|
| P2 | Raccourcis clavier configurables pour les actions rapides |
| P2 | Historique des derniers outils utilisés (section « Récents ») |
| P3 | Habillage commun des outils intégrés (en-tête Quand / ? / pastille) |
| P3 | Sections repliables dans les longues fenêtres (Wetness) |
| P3 | Restauration de la fenêtre dockée au redémarrage de Maya |

### Outils
| Prio | Amélioration |
|---|---|
| P1 | Texture Builder : mode « un mesh = un jeu de textures Substance » (`<Mat>_MESH`, comme les scripts de hello.txt) |
| P1 | Scene Doctor : « Shaders inutilisés » sans `MLdeleteUnused` (n'effacer que la liste) |
| P1 | Copies -> instances : vérification du shader avant de remplacer |
| P2 | Wetness : prise en compte de l'unité de scène, recalcul auto des sommets, normale aplatie dans les flaques |
| P2 | Texture Manager : table de suffixes éditable (`_D`, `_N`, `_R`...) |
| P2 | Outil « OSL Library / Anti-tiling » avec randomUVW (si validé, voir docs/OSL.md) |
| P2 | Scene Doctor : UV sets vides, textures non `.tx` |
| P3 | Place Decals / Cables (ancienne toolbox) si le besoin revient |

### Scripts / code
| Prio | Amélioration |
|---|---|
| P1 | Premier passage de test dans Maya 2022 et correction des retours |
| P2 | Outils intégrés : helpers dupliqués -> `core/` |
| P2 | Thumb Cam : fusion des patchs v1.5 |
| P2 | `reload_toolbox` ferme les fenêtres d'outils ouvertes |
| P3 | Tests automatiques dans `mayapy` (Maya en batch) sur une scène de test versionnée |

### Installation & pipeline
| Prio | Amélioration |
|---|---|
| P2 | Bouton « Vérifier les mises à jour » (compare `VERSION` local / GitHub) |
| P3 | Option d'installation par `Maya.env` / module Maya (`.mod`) pour les studios |

### Documentation
| Prio | Amélioration |
|---|---|
| P2 | Mini-tutos GIF / captures dans les fiches des outils principaux |
| P2 | Page « Recettes » : workflows complets (import FBX -> clean -> shaders -> livraison) |

---

## Modèle d'itération (à copier en haut, sous la légende)

```
## Itération X.Y.Z - AAAA-MM-JJ : titre

### Améliorations faites
| Domaine | Amélioration | Statut |
|---|---|---|

### Problèmes potentiels repérés
| Domaine | Risque | Problème possible | Prévention / parade |
|---|---|---|---|

(puis mettre à jour le Backlog : retirer ce qui est fait, ajouter ce qui est découvert)
```
