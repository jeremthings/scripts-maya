# Grunge : un « Damage Control » pour Maya / Arnold

> Chantier ouvert le 08/12/2026. **Rien n'est codé ici, rien n'est testé dans Maya (🧪).**
> Ce document fixe l'architecture et les règles AVANT d'écrire le moteur, pour ne pas refaire
> les erreurs déjà payées sur Wetness et Breakup Edges.
> Règles courtes pour Claude : `.claude/skills/grunge-arnold/SKILL.md`.

## 1. Le but

Sur un asset **déjà texturé**, ajouter en **deux clics** de la complexité : rouille, saleté,
poussière, mousse, coulures, arêtes usées. Choisir dans une bibliothèque à vignettes, cliquer
sur l'asset : la couche s'ajoute **par-dessus** les textures de l'artiste, se règle avec 3 à 5
curseurs, se retire proprement.

Ce sera un **outil à côté de la toolbox** (paquet `jerem_grunge`, nom provisoire) : sa propre
fenêtre de bibliothèque, son propre bouton d'étagère, une entrée dans la toolbox pour l'ouvrir.
Il réutilise le socle de la toolbox (undo_chunk, style, garde-fous) mais évolue à son rythme.

## 2. Ce que Damage Control fait, et ce qu'on peut en faire dans Arnold

Damage Control (Embrace FX, add-on Blender payant) : **rien de son contenu n'entre dans le dépôt**.
On reconstruit les techniques, pas les fichiers. Le détail viendra de l'extraction
(`blender/extraire_bibliotheque.py`, skill `blender-vers-arnold`).

| Damage Control (Blender) | Maya / Arnold | Faisable ? |
|---|---|---|
| Masques de grunge (textures N&B) | `file` / `aiImage` en raw + aiTriplanar (pas d'UV nécessaires) | ✅ natif |
| Masque d'arêtes (Pointiness / Geometry) | **aiCurvature** convexe | ✅ natif, plus juste que Pointiness (lancer de rayons, pas de densité de maillage) |
| Masque de creux | aiCurvature concave, ou aiAmbientOcclusion | ✅ natif (coûteux : un seul par asset) |
| Masque « dessus » (poussière, neige, mousse) | aiStateVector N · haut, puis aiRange | ✅ natif (déjà fait dans Wetness) |
| Coulures (sous les arêtes, vers le bas) | Réseau Wetness : position, hauteur, bruit étiré | ✅ natif mais ~15 nœuds : **candidat OSL** (voir §4) |
| Bruits procéduraux (Noise, Voronoi, Musgrave) | aiNoise, aiCellNoise, aiFractal... | ✅ natif |
| Mélange de couches (Mix Shader) | aiLayerRgba / aiLayerFloat sur les **entrées** d'un seul aiStandardSurface | ✅ natif, voir §5 règle P1 |
| Mélange par hauteur (height blend) | aiRange alimenté par (masque + hauteur) | ✅ natif |
| Decals d'arêtes / géométrie | Geometry Nodes : **pas d'équivalent shader** | ❌ hors périmètre (MASH / instancer = autre outil) |
| Smart materials (préréglages de plusieurs couches) | Préréglages JSON `SMT_` qui posent plusieurs couches | ✅ |
| Peinture de masque à la main | Texture peinte ou colorSet (aiUserDataColor) qui **multiplie** le procédural | ✅ |

## 3. Critique de la recette collée (métal + rouille)

| Recette | Problème | Mieux |
|---|---|---|
| aiLayerShader métal + rouille | 2 BSDF évalués partout où le masque est entre 0 et 1 | **Un** aiStandardSurface ; aiLayerRgba sur baseColor, aiLayerFloat sur roughness et metalness, même masque. Rouille et métal sont tous deux opaques : rien ne justifie deux shaders |
| aiCurvature concave × aiNoise → aiRange 0.35-0.65 | Bien. Mais une aiCurvature **par couche** coûte cher | **Une** aiCurvature par asset, partagée par toutes les couches ; samples 3-4 |
| Variation de roughness aiRange 0.15-0.45 | Bien | Garder ; le même bruit sert couleur et roughness (une seule évaluation) |
| aiBump2d 0.02 sur bruit haute fréquence | Si le bump est au-dessus du masque, il réévalue 3× la courbure | Bump **sur le bruit seul** ; le masque ne fait que doser le résultat. Garder la normale de l'artiste dessous |

## 4. L'OSL : où il aide, où il n'aide pas

### Ce que l'OSL coûte (rappel `docs/OSL.md`)
Compilation au premier rendu, un peu plus lent qu'un nœud natif à travail égal, GPU limité,
ferme de rendu à prévoir (sauf code collé dans aiOslShader), licence à vérifier.

### Verdict par besoin

| Besoin | Natif | OSL | Décision |
|---|---|---|---|
| Courbure, AO (lancer de rayons) | aiCurvature, aiAmbientOcclusion | `trace()` en OSL : limité, lent | **Natif, toujours** |
| Masque « dessus », pente | aiStateVector + aiRange | trivial en OSL | **Natif** (pas de gain) |
| Bruits, cellules | aiNoise, aiCellNoise | identique | **Natif** |
| Mélange de couches | aiLayerRgba / aiLayerFloat | Layers.osl (Apache) | **Natif** |
| Triplanaire | aiTriplanar | Triplanar.osl (MIT) | **Natif** |
| Casser la répétition d'une texture de grunge | rotation / décalage par objet (Anti-tiling) | **StochasticBitmapRandomizer** (domaine public) : mélange stochastique sans couture | **OSL utile** pour les grandes surfaces (murs, sols) |
| Coulures complètes (fondu, stries, grain) | ~15 nœuds | 1 nœud | **À mesurer** : un nœud OSL peut battre 15 nœuds natifs. Labo `grunge_perf.py` décide |
| Mélanger la normale de l'artiste et le relief de la couche | bump2d chaîné sur la normale existante | **NormalBlend RNM** (MIT) | Natif d'abord ; RNM seulement quand **deux normal maps** se rencontrent |
| Paillettes (peinture voiture) | rien | Flakes (MIT) | Hors grunge ; noté pour plus tard |
| Faux intérieurs de fenêtres | rien | jiWindowBox | ❌ **Pas de licence** : on ne l'utilise pas. Réécrire la technique si besoin |

**Résumé : l'OSL n'est pas le moteur, c'est un accélérateur ponctuel.** 2 cas sûrs
(stochastique, RNM), 1 cas à mesurer (coulures). Tout le reste est natif.

### Comment l'OSL entre dans l'architecture (règles O1-O5)

- **O1. Une interface, deux réalisations.** Chaque brique (masque ou couche) a une interface
  fixe : entrées nommées → sortie float (masque) ou couleur. Elle a une réalisation **native**
  obligatoire et, éventuellement, une réalisation **OSL**. Le reste du réseau ne sait pas laquelle
  tourne : on change de réalisation sans rien rebrancher ailleurs.
- **O2. Code dans le nœud.** Le code OSL est collé dans un aiOslShader (comme `labo/brume_3d_osl.py`) :
  il voyage avec la scène, rien à installer sur la ferme.
- **O3. Repli automatique.** Après création, on vérifie que MtoA a compilé : les prises de sortie
  existent. Sinon, on construit la réalisation native, et l'interface dit « repli natif ».
- **O4. Licence avant code.** Seuls les fichiers Apache / MIT / domaine public entrent, avec
  attribution dans `docs/THIRD_PARTY.md`. Le reste (licence non commerciale, pas de licence) :
  on peut étudier la technique et la réécrire, jamais copier.
- **O5. Mesurer, puis adopter.** Une réalisation OSL n'est proposée par défaut que si le labo la
  montre plus rapide, ou nettement plus belle à temps égal. Option « Toujours natif » (ferme
  sans OSL, rendu GPU).

## 5. Règles précises, tirées des builders existants

Chaque règle vient d'un outil qui marche déjà ou d'un bug déjà payé (référence entre crochets).

### Performance
- **P1.** Mélanger les **entrées** d'un seul aiStandardSurface, pas deux shaders. aiLayerShader /
  aiMixShader seulement pour une couche de nature différente : verre + autocollant
  [Glass_ShopWindowSticker], transmission, SSS.
- **P2.** Une aiCurvature et une aiAmbientOcclusion par asset, partagées ; samples 3-4 ; rayon en cm.
- **P3.** Bump sur le bruit seul, jamais au-dessus d'un masque à rayons [Breakup : courbure → range → bump].
- **P4.** Un même bruit alimente couleur, roughness et relief d'une couche (une seule évaluation).
- **P5.** « Figer » (phase 5) : bake des masques en textures (arnoldRenderToTexture) pour les assets
  lointains ou très instanciés.

### Construction du réseau
- **C1. Spec pure, puis réalisation.** Une fonction pure dit quels nœuds créer, avec quels
  attributs et quels liens (`spec(values)`, `TYPES`, `LINKS`) ; une autre la réalise dans Maya.
  La spec est testée dans `dev/check.py` sans Maya, ainsi que son inverse (relire les curseurs
  depuis les attributs : `values_from_attrs`) [Breakup Edges].
- **C2. Retrouver par les branchements, pas par les noms.** Un shader dupliqué, renommé ou
  renuméroté par Maya doit être reconnu : on remonte depuis la prise du shader et on vérifie le
  tag [Breakup v0.26.1 `find`]. Les noms ne servent qu'en secours.
- **C3. Tag sur chaque nœud créé** (`jtbGrunge` = le shader servi). Retirer = supprimer les nœuds
  tagués, rien d'autre [Breakup `TAG`, Wetness `_tag`].
- **C4. Réutiliser, jamais de doublon numéroté.** Un nœud au bon nom et au bon type est repris ;
  au mauvais type, il est recréé [Texture Builder `ensure_node`].
- **C5. Vérifier que le type existe** (`node_type_available`) avant de le créer ; sinon repli ou
  message clair [Texture Builder]. Les noms d'attributs qui changent selon MtoA se cherchent
  parmi des candidats (`_first_plug`), les enums se règlent par leur nom (`_enum`) [Wetness].
- **C6. Garder la sélection** : `createNode` sélectionne le nœud créé → `keep_selection()` [Wetness v0.12.1].

### Insertion sur le shader de l'artiste
- **I1. S'insérer après, ne rien remplacer.** Pour chaque prise touchée (baseColor,
  specularRoughness, metalness, normalCamera), mémoriser `{plug: source, value: constante}` en
  JSON sur le shader, puis alimenter la couche avec la source **ou** la constante [Wetness `_remember` / `_feed`].
- **I2. Retirer = remettre exactement.** Source rebranchée si elle existe encore, sinon constante
  reposée ; attribut mémoire supprimé [Wetness `dry_shader`, Breakup `remove`].
- **I3. Garder la normale de l'artiste dessous** : le relief de la couche s'empile sur la normal
  map ou le bump existants [Breakup : `round.normal` ou `bump.normalCamera`].
- **I4. Ne pas écraser ce que l'artiste utilise déjà** : un coat déjà réglé n'est pas repris par
  la couche, on le dit [Wetness `coat_busy`].
- **I5. Shader partagé par plusieurs assets** : prévenir avant (la couche les touchera tous).
- **I6. Masques en raw** : textures de masque en espace couleur raw (`colorspace.find("raw")`) [Wetness].

### Stabilité (IPR, crash)
- **S1. Un clic = un Ctrl+Z** (`undo_chunk`) ; un shader qui échoue est sauté, les autres passent,
  le compte rendu dit lesquels [Wetness `wet_selection`, Breakup `apply_to_selection`].
- **S2. Les curseurs ne font que des setAttr**, et seulement si la valeur change (`same_value`) :
  sinon l'IPR recharge tout [Wetness v0.12.1].
- **S3. Ne jamais supprimer puis recréer un nœud sous le même nom pendant l'IPR** : MtoA retrouve
  ses nœuds par leur nom → fatal error. Identité stable par couche (uid) ; un changement de
  structure (type, mode) donne un **nouvel** uid [Wetness v0.13.1 `plan_layers`].
- **S4. Changer la structure rarement** : ajouter / retirer une couche, oui ; bouger un curseur, jamais.
- **S5. Aperçu du masque** : aiFlat branché sur `shadingEngine.aiSurfaceShader` (qu'Arnold lit en
  priorité), branchements d'origine mémorisés en JSON sur le SG, SG trouvés par l'aval
  (`listHistory future`) [Wetness v0.12.2].

### Espace et variation
- **E1. Un seul repère pour tout** (monde ou objet) : bruits, positions, directions [Wetness v0.13].
- **E2. Variation par objet** via `mtoa_constant_*` sur les shapes, lue par aiUserDataFloat /
  aiUserDataColor : un seul shader, un grunge différent sur chaque instance [Wetness, Anti-tiling].

### Artiste
- **A1. 3 à 5 curseurs par couche**, préréglages léger / moyen / abîmé ; `preset_of` affiche
  « perso » dès qu'on retouche [Breakup].
- **A2. Toucher un curseur ne change que lui** (`changed_values`) [Breakup].
- **A3. Ne jamais changer un défaut en silence** : un nouveau conseil va dans un préréglage, pas
  dans les défauts [Wetness v0.12.3].
- **A4. Masque peint optionnel** (texture ou colorSet) qui multiplie le procédural.

## 6. Architecture réelle (v0.2 depuis la toolbox 0.37.0, 🧪)

**v0.2 : les couches vivent dans des PILES** (demande de Jérémie). Par shader : un **aiLayerRgba**
sur baseColor, un **aiLayerFloat** sur specularRoughness, un **aiLayerFloat** sur metalness.
Emplacement 1 = l'original de l'artiste (source ou valeur, I1) ; emplacements 2 à 8 = les couches
(2 = la plus basse) ; le masque d'une couche pilote `mix<k>` des trois piles. Toujours P1 : on
mélange les entrées d'UN shader.

- **Ordre** = ordre des emplacements. **Monter / descendre = échanger deux emplacements**
  (branchements et valeurs) : aucun nœud recréé (S3, plus sûr que la v0.1 qui retirait / reposait).
- **Retirer** : nœuds de la couche supprimés (débranchés d'abord), emplacements du dessus tassés
  d'un cran ; la dernière couche retirée supprime les piles et rebranche l'original (I2).
- **Salissures (teinte)** : `operation<k>` = multiply (tout ce qu'il y a dessous x la couleur) ; si
  MtoA ne nomme pas ce mode, repli : aiMultiply(original, couleur) dans l'emplacement.
- **Cartes perso** (A4, demandé) : par couche, une **carte N&B** qui multiplie le masque (nœud
  `carte` toujours présent, input2R = 1 sans carte), une **texture couleur** dans l'emplacement
  (double texture mélangée par le masque), une **carte de hauteur** (famille `hauteur`). Fichier en
  aiTriplanar repère objet (I6 : raw pour les masques). Chemin vide = débranché, nœuds gardés (S3).
- **Famille hauteur** (couche Enduit) : mélange par hauteur = 55 % des 3 bruits + 45 % des creux de
  la carte de hauteur du dessous, rampe nette ; relief au BORD (le bump lit le masque : permis, P3,
  car ni courbure ni occlusion en amont). La carte de hauteur a sa propre taille de répétition (cm),
  la même que la texture qu'elle accompagne.
- **Crasse (occlusion)** : AO et courbure des creux **partagées** (P2), la portée règle farClip.
- **Variations** : 3 bruits (x1/4, x1, x4) dosés, moyenne normalisée ; relief des couches = ces bruits.
- **Normales (0.38.0)** : chaque couche a un SEGMENT de normale : `relief` (bump2d) seul, ou pour les
  couches qui **couvrent** (Enduit, Mousse) `nrmMix` (blendColors : normale d'en dessous -> normale lisse
  `aiStateVector Ns`, partagée, sous le masque) puis le relief. La chaîne est **reconstruite dans l'ordre des
  emplacements** à chaque ajout / retrait / échange, entre la normale de l'artiste (trouvée en descendant depuis
  le bout, en sautant nos nœuds) et le **bout** : shader.normalCamera, ou l'entrée d'un bump posé au-dessus par
  un autre outil (Wetness), jamais court-circuité.
- **Displacement (0.38.0)** : `pileD` (aiLayerFloat) entre la source du displacementShader du shading group et
  lui ; emplacement 1 = l'original, emplacements alignés sur la couleur (trous éteints). Une couche `deplace`
  (Enduit : 0.95) y pose son niveau avec le même masque : **couleur, normale et displacement coïncident**.
- **Projection des cartes** : la carte de hauteur suit le place2d de la texture de l'artiste (auto) ; grunge map
  et texture en triplanaire objet (Taille des taches) ; « uv » / « triplanaire » forçables (valeur `projection`).
- **Dépôts par le dessus** : masque = normale Y dans une rampe réglée par **Pente** (0 = le plat du dessus, 1 =
  descend sur les côtés).
- **Aperçu du masque** : par le shader (émission), plus par le shading group (leçon Wetness 0.36.7).
- **Compatibilité** : les couches v0.1 (blendColors) restent lues et retirables ; elles sont converties
  au premier ajout, ou par ⋯ > Convertir les anciennes couches.

Historique v0.1 : **blendColors** au lieu d'aiLayerRgba (natif Maya, un nœud = une couche),
**pas de nœud contrôleur** (l'état vit dans le graphe : rien à désynchroniser), **fichiers plats**.

```
jerem_grunge/            à côté de jerem_toolbox (réutilise core/ et ui/)
  VERSION
  spec.py        pur : couches, SMT_, réglages bornés, seuils, noms, réseau d'une couche
  preparer.py    pur + OpenMaya : îlots, distance aux bords, colorSet jtbGrunge
  maya_grunge.py seul module qui modifie la scène : ajouter / regler / retirer / deplacer / aperçu
  fenetre.py     fenêtre deux clics (vignettes générées par le code, jamais celles de DC)
dev/test_grunge.py       graphe Maya simulé : insertion, ordre, retrait exact, aperçu
labo/grunge_perf.py      5 variantes, temps de rendu
labo/grunge_couches.py   vitrine : un objet par SMT_, moitié préparés
```

Une couche :

```
famille (courbure partagée | colorSet | normale Y) ─┐
bruit objet (aiNoise) ──────────────────────────────┴─► aiMultiply ─► aiRange (quantité, douceur) = masque
masque ─► blendColors mixC / mixR / mixM : color1 = couche, color2 = ce qu'il y avait dessous
masque × relief ─► bumpDepth ; bruit seul ─► bump2d (normal map d'origine dessous)
```

- **État dans le graphe** : chaque nœud porte `jtbGrunge` (shader), `jtbRole`, `jtbUid` ;
  le mixC porte aussi `jtbCouche`, `jtbPrepare`. L'ordre des couches = la chaîne lue depuis
  baseColor. Nœuds d'une couche = uid ∩ listHistory(shader). 7 couches au maximum.
- **Retirer** recoud la couche du dessus sur celle du dessous ; la dernière retirée remet la
  source d'origine ou la valeur constante. **Déplacer** = retirer + rajouter avec de nouveaux uid
  (jamais un nœud recréé sous un nom supprimé, S3).
- **Préparer l'asset** : colorSet RGBA (R = cm au bord de l'îlot, G = cm sous le haut de l'îlot,
  B = cm au-dessus du bas, A = hasard de l'îlot) ; `aiExportColors = 1` sur la shape.
  Sans préparation : aiCurvature / aiStateVector au rendu (repli automatique).

### Ce que l'export Damage Control a appris (en nos mots)

- Le gros du travail est une **pré-passe géométrique** qui découpe en îlots et range des
  distances ; le shader ne fait que lire. C'est ce qui rend leur grunge juste sur les arêtes et
  rapide : d'où notre « Préparer l'asset ».
- Chaque famille de masque mélange **deux bruits** et un mode (multiplier / ajouter / mélanger) :
  chez nous, famille × bruit puis aiRange suffit pour l'instant (moins de réglages).
- Les matériaux « intelligents » ne sont que des **combinaisons dosées** de couches : nos `SMT_`
  sont nos propres dosages, sans aucune valeur reprise.
- Scatter, fils, fenêtres, biomes = Geometry Nodes : hors périmètre d'un outil de shading.

## 7. Roadmap

| Phase | Contenu | État |
|---|---|---|
| 0 | Extraction Blender, analyse de l'export, OSL triés, skills, ce document | ✅ |
| 1 | Moteur : spec pure, insertion / retrait / ordre, préparation colorSet, tests check.py | 🧪 v0.1 (testé hors Maya) |
| 2 | 8 couches : usure, rouille, saleté, poussière, mousse, coulures, terre, taches ; aperçu du masque | 🧪 v0.1 |
| 3 | Fenêtre deux clics, 7 `SMT_`, dosage léger / moyen / abîmé | 🧪 v0.1 |
| 4 | Réalisations OSL : stochastique, RNM, coulures si le labo les valide | à faire |
| 5 | Figer (bake) pour les plans larges ; variation par objet ; masque peint (A4) | à faire |

Labos : `labo/grunge_perf.py` (shader seul / grunge au rendu / préparé / aiLayerShader /
bump au-dessus du masque, temps affichés) et `labo/grunge_couches.py` (vitrine).

## 8. Sources

- Shaders reçus le 08/12 : les 3 .ma sont déjà dans `shader_library/` (Glass_*, Rock_MountainLayered).
- OSL : `docs/OSL.md` (tri des licences, archives du 30/11 et du 08/12).
- Builders étudiés : `tools/shading/wetness.py`, `breakup_edges.py`, `anti_tiling.py`,
  `texture_builder.py`, `shader_library.py`, `core/shading.py`, `labo/brume_3d_osl.py`, et le
  journal de leurs bugs (`JOURNAL.md` v0.12.1 à v0.26.1).
