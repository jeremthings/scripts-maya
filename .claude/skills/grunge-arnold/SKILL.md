---
name: grunge-arnold
description: Règles pour construire un shader complexe ou une couche de grunge (rouille, saleté, poussière, mousse, coulures, usure d'arêtes) dans Maya / Arnold, ajoutée en deux clics sur un asset déjà texturé - performances, nomenclature, contrôleur, anti-crash. À lire avant de coder ou modifier un masque, une couche ou un matériau « intelligent » de la toolbox (projet Grunge, Wetness, Breakup Edges, Shader Library).
---

# Grunge pour Arnold : les règles

Feuille de route et état : `docs/GRUNGE.md`. Labos : `labo/grunge_*.py`.
**Les règles détaillées P / C / I / S / E / A / O (avec l'outil ou le bug d'où chacune vient)
sont dans `docs/GRUNGE.md` §4-5 : les relire avant de coder.** Ce qui suit en est le résumé.

## 1. Performances (Arnold CPU, MtoA 5.x)

1. **Mélanger les ENTRÉES, pas les shaders.** Une couche (rouille, saleté, enduit) qui reste un
   matériau opaque « standard » se fait dans UN aiStandardSurface : depuis v0.2, des **piles**
   aiLayerRgba (baseColor) + aiLayerFloat (roughness, metalness), emplacement 1 = l'original,
   2-8 = les couches, masque sur mix<k> (v0.1 : chaîne de blendColors). Coût : 1 BSDF.
   aiLayerShader / aiMixShader (deux aiStandardSurface) = 2 BSDF évalués partout où le masque
   n'est ni 0 ni 1 : réservé aux couches de **nature différente** (verre + autocollant,
   transmission, SSS, coat qui n'existe que dans la couche).
2. **Les masques à lancer de rayons coûtent** : aiCurvature, aiAmbientOcclusion. UN nœud de
   chaque par asset, partagé par toutes les couches ; samples bas (3-4) ; rayon en cm de scène.
3. **Bump jamais au-dessus d'un masque à rayons** (bump = 3 évaluations de tout ce qui est en
   amont). Le relief d'une couche vient d'un bruit seul ; le masque ne fait que le doser (mix).
4. **Natif d'abord, OSL ensuite.** Un nœud C++ natif est plus rapide qu'un OSL. L'OSL seulement
   sans équivalent natif (échantillonnage stochastique, interior mapping, paillettes, mélange
   de normales RNM...). Code OSL dans aiOslShader (voyage avec la scène), repli natif prévu.
5. Bruits en espace **objet** (Pref si déformé) : le grunge ne glisse pas quand l'asset bouge.
6. OSL = accélérateur ponctuel, jamais le moteur : une interface, deux réalisations (native
   obligatoire, OSL facultative), code dans aiOslShader, repli natif si la compilation échoue,
   licence libre seulement.
7. Mesurer plutôt que supposer : `labo/grunge_perf.py` rend les variantes et compare les temps.

## 2. Insertion sur un asset existant (« deux clics »)

- On ne remplace pas le shader de l'artiste : on s'insère **après** ce qui est branché
  (baseColor, roughness, metalness, normalCamera), comme Wetness / Breakup Edges.
  Une entrée vide = sa valeur constante est reprise.
- [Retirer] recoud dessus / dessous ; la dernière couche retirée remet exactement la source
  d'origine (lue au bout de la chaîne : color2 du mixC le plus bas) ou la valeur constante.
- Shader partagé par plusieurs assets : prévenir (la couche touche tous ceux qui l'utilisent).
- Tout dans `undo_chunk` : un clic = un Ctrl+Z. Un objet qui échoue est sauté, les autres passent.
- Retrouver le réseau par les branchements + tag, pas par les noms. Curseurs = setAttr seulement
  si la valeur change. Jamais supprimer / recréer un nœud sous le même nom pendant l'IPR (uid).

- **Couleur, normale et displacement d'une couche lisent LE MÊME masque** (sinon ils se décalent). Une couche qui
  couvre (enduit, mousse) efface la normale du dessous sous son masque (normale lisse Ns) avant son relief.
  La chaîne de normales suit l'ordre des emplacements et s'arrête au « bout » : jamais court-circuiter un bump
  posé au-dessus par un autre outil (Wetness). Une carte qui doit tomber pile sur la texture de l'artiste
  (hauteur) prend SON place2d ; une grunge map reste en triplanaire.

## 3. Nomenclature

- Nœuds : `<shader>_GRG_<couche>_<role>` (ex. `chaise_MAT_GRG_rouille_masque`).
  Couches : `rouille`, `salete`, `poussiere`, `mousse`, `coulures`, `usure`. Rôles : `masque`,
  `couleur`, `rough`, `bruit`, `relief`, `mix`.
- Nœuds partagés de l'asset : `<shader>_GRG_curv`, `<shader>_GRG_ao`.
- **Pas de contrôleur** : l'état vit dans le graphe. Tags `jtbGrunge` (shader), `jtbRole`, `jtbUid` sur
  chaque nœud ; `jtbCouche` / `jtbPrepare` sur le mixC. Ordre = chaîne lue depuis baseColor.
  Nom réel : `<shader>_GRG_<couche>_<uid>_<role>` (uid neuf à chaque ajout ou déplacement).
- Bibliothèque : `MSK_` masques, `LAY_` couches, `SMT_` matériaux intelligents (préréglages de
  plusieurs couches), noms en français sans accent : `SMT_Metal_Rouille`, `MSK_Creux`.

## 4. Les entrées de l'artiste

- Chaque couche expose 3 à 5 réglages (quantité, échelle, couleur, douceur, relief). Le reste vit
  dans le réseau.
- Masque peint optionnel : une texture ou un colorSet (aiUserDataColor) qui MULTIPLIE le masque
  procédural : l'artiste garde la main là où le procédural se trompe.
- Préréglages (léger / moyen / abîmé) comme Breakup Edges.

## 5. Où est le code

`jerem_grunge/spec.py` (pur), `preparer.py` (îlots, colorSet), `maya_grunge.py` (seul à
modifier la scène), `fenetre.py`. Tests : `dev/test_grunge.py` (graphe simulé `FauxMaya`,
appelé par check.py). Ajouter une couche = une entrée `COUCHES` dans spec.py + son test.
Attributs encore à confirmer dans Maya : sorties aiCurvature, aiUserDataColor, aiStateVector,
bump2d.bumpDepth, aiNoise.coordSpace.

## 6. Avant de livrer

- Fonctions pures testées dans `dev/check.py` (specs de réseau, noms, valeurs) ; la fenêtre
  passe l'audit UI et le test du singe.
- Labo ou exemple qui montre le résultat ; statut 🧪 tant que rien n'a été rendu dans Maya.
