---
name: grunge-arnold
description: Règles pour construire un shader complexe ou une couche de grunge (rouille, saleté, poussière, mousse, coulures, usure d'arêtes) dans Maya / Arnold, ajoutée en deux clics sur un asset déjà texturé - performances, nomenclature, contrôleur, anti-crash. À lire avant de coder ou modifier un masque, une couche ou un matériau « intelligent » de la toolbox (projet Grunge, Wetness, Breakup Edges, Shader Library).
---

# Grunge pour Arnold : les règles

Feuille de route et état : `docs/GRUNGE.md`. Labos : `labo/grunge_*.py`.
**Les règles détaillées P / C / I / S / E / A / O (avec l'outil ou le bug d'où chacune vient)
sont dans `docs/GRUNGE.md` §4-5 : les relire avant de coder.** Ce qui suit en est le résumé.

## 1. Performances (Arnold CPU, MtoA 5.x)

1. **Mélanger les ENTRÉES, pas les shaders.** Une couche (rouille, saleté) qui reste un
   matériau opaque « standard » se fait dans UN aiStandardSurface : aiLayerRgba sur baseColor,
   aiLayerFloat sur roughness / metalness, même masque. Coût : 1 BSDF.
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
- [Retirer] remet exactement les branchements d'origine (mémorisés sur le contrôleur).
- Shader partagé par plusieurs assets : prévenir (la couche touche tous ceux qui l'utilisent).
- Tout dans `undo_chunk` : un clic = un Ctrl+Z. Un objet qui échoue est sauté, les autres passent.
- Retrouver le réseau par les branchements + tag, pas par les noms. Curseurs = setAttr seulement
  si la valeur change. Jamais supprimer / recréer un nœud sous le même nom pendant l'IPR (uid).

## 3. Nomenclature

- Nœuds : `<shader>_GRG_<couche>_<role>` (ex. `chaise_MAT_GRG_rouille_masque`).
  Couches : `rouille`, `salete`, `poussiere`, `mousse`, `coulures`, `usure`. Rôles : `masque`,
  `couleur`, `rough`, `bruit`, `relief`, `mix`.
- Nœuds partagés de l'asset : `<shader>_GRG_curv`, `<shader>_GRG_ao`.
- Contrôleur : `<shader>_GRG_CTRL` (nœud `network`), attributs `rouille_quantite`, `rouille_echelle`,
  `rouille_couleur`... visibles en Channel Box. Tag `jtbGrunge` (le shader servi) sur chaque nœud.
- Bibliothèque : `MSK_` masques, `LAY_` couches, `SMT_` matériaux intelligents (préréglages de
  plusieurs couches), noms en français sans accent : `SMT_Metal_Rouille`, `MSK_Creux`.

## 4. Les entrées de l'artiste

- Chaque couche expose 3 à 5 réglages (quantité, échelle, couleur, douceur, relief). Le reste vit
  dans le réseau.
- Masque peint optionnel : une texture ou un colorSet (aiUserDataColor) qui MULTIPLIE le masque
  procédural : l'artiste garde la main là où le procédural se trompe.
- Préréglages (léger / moyen / abîmé) comme Breakup Edges.

## 5. Avant de livrer

- Fonctions pures testées dans `dev/check.py` (specs de réseau, noms, valeurs) ; la fenêtre
  passe l'audit UI et le test du singe.
- Labo ou exemple qui montre le résultat ; statut 🧪 tant que rien n'a été rendu dans Maya.
