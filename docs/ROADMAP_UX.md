# Feuille de route UX : « savoir tout de suite où regarder »

Demande de Jérémie (v0.14) : « j'ai l'impression d'avoir beaucoup trop de boutons, je m'y perds un
peu alors que ça devrait être super utile au quotidien ; je devrais savoir direct où regarder ».
Contrainte studio : **pas d'internet, jamais de navigateur** (la doc s'ouvre dans Maya depuis la v0.14).

Statut : phases 0, 1 et 2 faites (v0.14 et v0.15, 🧪 à tester dans Maya) ; phases 3 et 4 📋 à valider.

---

## 1. Diagnostic (état avant la v0.14)

Avant de voir le premier outil, la fenêtre empile **5 bandeaux** :

| Bandeau | Contenu | Boutons |
|---|---|---|
| En-tête | recherche + doc / recharger / paramètres / récents | 5 |
| Actions rapides (MAYA) | Doctor, Save +1, Snapshot, History, Freeze, pivots, Origine, Grouper, Noms + « ⋯ » | 11 |
| Fenêtres Maya | Outliner, Hypershade, Render View... | ~8 |
| VUE | 9 bascules d'affichage | 9 |
| SETS | Quick Sets | variable |

Ensuite viennent une barre latérale de 9 catégories, une grille de **39 cartes** et un panneau d'aide
avec un GIF. Au total, **plus de 40 éléments cliquables sont visibles en même temps**.

Les problèmes, par ordre d'impact :
1. **Tout se ressemble** : une action d'un clic (Freeze) et un outil d'une heure (Wetness) ont le
   même poids visuel.
2. **Doublons de sens** :
   - Scene Doctor, Model Check et Checklists répondent tous à « est-ce que c'est propre ? » ;
   - Assign+, Smart Assign et Shader Library répondent tous à « mettre un shader ».
3. **Les réglages passent avant les résultats** dans plusieurs fenêtres : il faut lire avant de
   pouvoir cliquer.
4. **Rien ne dit l'état de la scène** : il faut penser à lancer Doctor.

## 2. Principes (la charte, à appliquer à chaque écran)

1. **Une question par écran.** Le titre de chaque fenêtre est la question à laquelle elle répond.
2. **Un gros bouton.** Il est déjà dans `docs/DESIGN.md` et sera vérifié partout.
3. **Les résultats avant les réglages.** Les réglages vont dans un menu « ⋯ » ou un volet repliable.
   Le modèle à suivre est Model Check v0.14 (voir § 5).
4. **Au plus 7 boutons visibles par bandeau.** Le reste passe dans « ⋯ ».
5. **Seulement ce qui demande une action.** Ce qui est OK est masqué, avec un compteur
   (« ✔ 31 OK masqués »).
6. **Couleur = gravité, toujours la même** : rouge = à corriger, orange = à vérifier, gris = info,
   vert = propre.
7. **Hors ligne.** Aide, doc et mises à jour passent par le disque ou le réseau du studio, jamais
   par internet (`dev/check.py` le bloque).

## 3. Phases

### Phase 0 : fait en v0.14 ✅
- Model Check refait selon la charte (verdict, cartes, Voir / Corriger, « Corriger le sûr »).
- Documentation lue **dans Maya** : lecteur intégré, recherche dans la page, aucun lien externe.
- Le garde-fou `check.py` interdit navigateur et réseau dans la toolbox.
- « Combiner » arrive en action rapide (dans le menu ⋯ : pas de bouton de plus dans la barre).

### Phase 1 : désencombrer l'accueil ✅ v0.15
| Changement | Avant -> après |
|---|---|
| Fusionner les bandeaux MAYA, Fenêtres et VUE en **une barre de 6 boutons épinglables** + « ⋯ » | 28 -> 7 boutons visibles |
| **Épingler** : clic droit sur n'importe quelle action -> « Épingler dans la barre » | barre à soi, sans réglage |
| SETS repliable (fermé par défaut s'il est vide) | un bandeau de moins |
| Accueil = **Récents + Favoris** (6 cartes), catégories en dessous | la journée commence là où elle s'est arrêtée |
| 9 entrées -> 7 : Accueil + Scène, Set dress, Shading, Modeling, Lighting, Pipeline. Labo est rangé en bas de Pipeline. | moins de lecture |
| Cartes « actions d'un clic » plus petites que les cartes « outils à fenêtre » | les poids visuels se distinguent |

### Phase 2 : un hub « Santé » ✅ v0.15
- **Une pastille dans l'en-tête** : ✔ / ● n / ✖ n. Elle est calculée sur les contrôles rapides
  seulement, à l'ouverture et à la sauvegarde. Clic = le hub.
- **Le hub** (fenêtre Santé), avec le même design de cartes que Model Check : le verdict des
  contrôles rapides, puis trois portes « ALLER PLUS LOIN » :
  - **Toute la scène** (Scene Doctor),
  - **Le modèle** (Model Check),
  - **Avant livraison** (Checklists).
- Choix fait en v0.15 : des portes plutôt que des onglets qui emboîteraient les trois fenêtres.
  C'est moins risqué, et chaque outil garde sa fenêtre et ses habitudes.
- Les trois outils restent appelables seuls (enchaînements, scripts), mais l'artiste n'a plus qu'**une
  porte d'entrée** pour « est-ce que c'est propre ? ».

### Phase 3 : un gabarit unique pour les fenêtres ✅ v0.16
- Le gabarit commun :
  - en-tête « question + pastille de sécurité + ? » ;
  - le gros bouton ;
  - les résultats ;
  - « ⋯ » pour les réglages, les presets et l'export.
- **Assign+ = porte unique pour « mettre un shader »**. Smart Assign et la Shader Library
  deviennent des onglets ou des modes.
- Passer en Qt les 13 fenêtres cmds restantes, les plus petites d'abord (backlog P2).

### Phase 4 : la toolbox apprend de l'usage ✅ v0.17
- **Compteur d'usage local** : un JSON dans le dossier prefs, **jamais de réseau**.
  - Les outils jamais utilisés après 30 jours glissent dans « ⋯ ».
  - Les plus utilisés sont proposés à l'épinglage.
- Une recherche qui comprend le métier : « canette » -> Combiner, « sale » -> Santé, etc.
  Le champ `keywords` du registre existe déjà.

## 4. Gains attendus et risques

| Gain | Mesure |
|---|---|
| Moins de lecture à l'ouverture | > 40 éléments visibles -> ~15 |
| Un seul endroit pour « c'est propre ? » | 3 outils -> 1 hub |
| Moins de clics sur les gestes du quotidien | barre épinglée = 1 clic, sans chercher |

| Risque | Prévention |
|---|---|
| Jérémie ne retrouve plus un bouton déplacé | Recherche toujours en haut ; « ⋯ » contient TOUT ; note de version qui dit où chaque bouton est parti |
| Réglages cachés oubliés | « ⋯ » marqué d'un point quand un réglage diffère du défaut |
| Pastille Santé lente sur une grosse scène | Contrôles rapides seulement, avec un plafond de temps ; désactivable dans Paramètres |
| Casser les enchaînements ou les scripts | Les ids d'outils et les fonctions ne changent pas ; seule l'interface bouge (check.py) |

## 4 bis. Résultat v0.15

![Accueil et Santé v0.15](img/accueil_sante_v015.png)

- **Barre d'actions** : 7 boutons par défaut (Save +1, Snapshot, History, Freeze, Pivot bas, Grouper,
  Isoler), puis Maya ▾ / Vue ▾ / Plus ▾. Chaque menu a « Épingler dans la barre » ; clic droit sur un
  bouton = retirer / déplacer ; Plus ▾ > Réinitialiser la barre. Au plus 10 épingles. Elles sont
  gardées dans les préférences de Maya du poste (optionVar), donc rien ne part ailleurs.
- **Accueil** : Favoris, Récents (8), puis les catégories en tuiles. Les actions d'un clic ont des
  cartes compactes. La toolbox s'ouvre toujours ici.
- **Santé** : la pastille passe par 8 contrôles rapides, avec un plafond d'une seconde quand elle se
  lance toute seule. Elle est recalculée à l'ouverture de la toolbox, d'une scène et à chaque
  sauvegarde. Paramètres > Interface permet de la couper.
- **SETS** : le bandeau n'apparaît que s'il y a des sets (Plus ▾ > Nouveau set depuis la sélection).

## 4 ter. Résultat v0.16 (phase 3)

![Assign+ v0.16](img/assign_plus_v016.png)

- **Gabarit** : chaque fenêtre affiche la QUESTION à laquelle elle répond sous son nom (« Est-ce que ce
  modèle est livrable ? »), la pastille, un bouton « ⋯ » (réglages, presets, import / export, rapports)
  et « ? ». « ⋯ » n'apparaît que s'il contient quelque chose. Les fenêtres Maya habillées ont la même
  question en tête.
- **Où sont partis les boutons** :
  - Model Check : profils et rapport, dans le « ⋯ » de l'en-tête (avant, à côté du profil) ;
  - Checklists, Path Mapper, Enchaînements : Importer / Exporter JSON passent dans « ⋯ » ;
  - Assign+ : les 3 cases (réparer, reconstruire, textures seules) et « Remettre sur lambert1 » /
    « Démêler » sont dans « ⋯ ».
- **Assign+ = porte unique** : onglets Sélection · Par nom / UDIM (Smart Assign) · Bibliothèque
  (Shader Library), construits au premier clic, dernier onglet retenu. Smart Assign et Shader Library
  n'ont plus de carte dans Shading mais restent dans la recherche, les épingles et les étagères.
- **9 fenêtres passées en Qt** (même moteur, l'ancienne fenêtre reste appelable) : Color Tags, Asset
  Layout, Roughness Gamma, Shader Split Preview, Group per Asset, Light Scatter, TX Converter, Export
  par Asset, (Assign+ refait).
- **4 restent en fenêtre Maya habillée** : SetDress Organizer, Thumb Cam, Texture Builder, Material
  Unifier (1 400 à 3 200 lignes, 30 à 80 contrôles chacun). Les porter sans pouvoir les tester dans
  Maya risquerait de casser des outils de production qui marchent. Ils gardent l'en-tête commun (avec
  la question). À reprendre un par un, après retours sur les ports de la v0.16.

## 4 quater. Résultat v0.17 (phase 4)

- **Compteur local** `core/usage.py` : `Documents/maya/jerem_toolbox/usage.json`, une ligne par outil
  (nombre, dernier jour), ~4 Ko pour toute la toolbox, jamais de réseau. Paramètres > Interface : couper
  le compteur, ne jamais ranger, effacer les statistiques.
- **Rangement** : un outil pas ouvert depuis 30 jours passe dans « ▸ Rarement utilisés », replié en bas de
  sa catégorie. Jamais les favoris ni les épingles, et rien ne bouge pendant le premier mois.
- **Suggestions** : l'Accueil propose « À ÉPINGLER ? » pour les outils ouverts 5 fois ou plus (3 au plus,
  ✕ = ne plus proposer).
- **Recherche métier** : `registry.JARGON` (canette, reste gris, trou, se répète, sale...), classement nom
  d'abord puis les plus utilisés ; Entrée ouvre exactement le premier résultat affiché.
- **Aperçu interactif** : `docs/apercu_interface.html`, la toolbox dans un navigateur hors ligne.

## 5. Le modèle à copier : Model Check v0.14

![Model Check v0.14](img/model_check_v014.png)

- **Verdict en une ligne**, en couleur.
- **Trois chiffres** : erreurs / à vérifier / OK.
- **Une carte par problème**, triée par gravité. Chaque carte porte une explication d'une ligne et
  deux boutons : [Voir] et [Corriger] ou [→ outil].
- **« Corriger le sûr »** répare en un seul Ctrl+Z tout ce qui ne change rien de visible.
- **Les réglages** sont derrière « ⋯ ».

## 6. Micro-gains repérés pendant l'analyse
- Recherche : Entrée lance le premier résultat (sans souris).
- Clic milieu sur une carte : l'épingler dans la barre.
- Barre d'état de la toolbox : « dernière action : Combiner (Ctrl+Z pour annuler) ».
- Model Check : se relancer tout seul après un [Corriger] (sans recliquer sur VÉRIFIER).
