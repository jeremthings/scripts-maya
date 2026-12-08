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

## 6. Architecture du paquet (proposition)

```
jerem_grunge/
  VERSION
  spec/          pur, testé sans Maya
    briques.py     interface de chaque brique (entrées, sortie, réglages, bornes)
    masques.py     MSK_ : creux, aretes, dessus, ao, bruit, peint -> spec de réseau
    couches.py     LAY_ : rouille, salete, poussiere, mousse, coulures, usure
    smart.py       SMT_ : préréglages de plusieurs couches (JSON)
    noms.py        <shader>_GRG_<couche>_<role>, uid de couche
  maya/          réalisation (seul endroit qui importe maya.cmds)
    construire.py  spec -> nœuds (C1-C6, S2-S3)
    inserer.py     mémoire / alimentation / retrait (I1-I6)
    controleur.py  <shader>_GRG_CTRL : curseurs visibles en Channel Box
    osl.py         aiOslShader + vérification + repli (O1-O3)
    apercu.py      aperçu du masque (S5)
  osl/           seulement des .osl sous licence libre, avec en-tête et attribution
  ui/
    bibliotheque.py  grille de vignettes, recherche, « Ajouter sur la sélection »
    reglages.py      couches du shader sélectionné : curseurs, ordre, retirer
  vignettes/     rendus faits par nous (jamais ceux de Damage Control)
```

Un réseau, une couche :

```
                   ┌──────────── GRG_curv (partagée) ─┐
bruit (objet) ─────┤                                  ├─► masque couche ─┬─► aiLayerRgba  ─► baseColor
masque peint ──────┘ (multiplie)                      │                  ├─► aiLayerFloat ─► specularRoughness
                                                      │                  ├─► aiLayerFloat ─► metalness
source d'origine (mémorisée) ────────────────────────────────────────────┘   (couche 1 = l'original)
bruit seul ─► bump2d (normalCamera d'origine dessous) ─► dosé par le masque ─► normalCamera
```

## 7. Roadmap

| Phase | Contenu | État |
|---|---|---|
| 0 | Extraction Blender, analyse des .ma et des OSL, skills de méthode, ce document | ✅ en cours (extraction à lancer par Jérémie) |
| 1 | Moteur : spec pure + réalisation + insertion / retrait ; masques creux, arêtes, dessus, AO, bruit ; tests check.py | à faire |
| 2 | Couches rouille, saleté, poussière, mousse, coulures, usure ; aperçu du masque | à faire |
| 3 | Bibliothèque à vignettes « deux clics », préréglages `SMT_`, fenêtre de réglages | à faire |
| 4 | Réalisations OSL : stochastique, RNM, coulures si le labo les valide | à faire |
| 5 | Figer (bake) pour les plans larges ; variation par objet | à faire |

Labos prévus : `labo/grunge_perf.py` (mêmes couches en natif / aiLayerShader / OSL, temps
affichés) et `labo/grunge_couches.py` (démonstration sur un asset texturé).

## 8. Sources

- Shaders reçus le 08/12 : les 3 .ma sont déjà dans `shader_library/` (Glass_*, Rock_MountainLayered).
- OSL : `docs/OSL.md` (tri des licences, archives du 30/11 et du 08/12).
- Builders étudiés : `tools/shading/wetness.py`, `breakup_edges.py`, `anti_tiling.py`,
  `texture_builder.py`, `shader_library.py`, `core/shading.py`, `labo/brume_3d_osl.py`, et le
  journal de leurs bugs (`JOURNAL.md` v0.12.1 à v0.26.1).
