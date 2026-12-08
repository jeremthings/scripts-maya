---
name: blender-vers-arnold
description: Lire un export de bibliothèque Blender (fait par blender/extraire_bibliotheque.py) et transposer ses matériaux, masques et groupes de nœuds en réseaux Maya / Arnold optimisés. À utiliser quand Jérémie envoie un dossier d'extraction (LISEZ_MOI.md, index.json, materiaux/, groupes/) ou demande de reprendre un shader Blender dans Maya.
---

# De Blender à Arnold

## Obtenir l'export (côté Jérémie, sur SA machine)

```
blender -b "<fichier>.blend" --python blender/extraire_bibliotheque.py -- --sortie "<dossier vide>" --textures --vignettes
```
Le script refuse de tourner sans `--sortie` (on lui demande toujours le dossier). Il ne
modifie pas le .blend. Testé avec bpy 5.3 (scratchpad) ; API des groupes 2.9 -> 5.x gérée.

## Lire l'export (méthode « gros-volume »)

1. `LISEZ_MOI.md` : comptes, catalogues, **nœuds les plus utilisés** (dit quels nœuds Arnold il faudra).
2. `index.json` : une ligne par élément (genre, catalogue, nb de nœuds, groupes utilisés, octets).
   Le résumer par script ; trier par catalogue ; commencer par les **groupes les plus réutilisés**
   (ce sont les briques : masques de bord, AO, hauteur...).
3. Un élément à la fois : `arbre.noeuds` (type, réglages, entrées) + `arbre.liens`
   (de -> vers, par nom de prise). Un nœud `ShaderNodeGroup` porte `groupe` : ouvrir
   `groupes/<nom>.json` (interface `entrees` / `sorties` = les réglages artiste).
4. Écrire la transposition dans `docs/GRUNGE.md` (tableau élément Blender -> recette Maya)
   AVANT de coder.

## Correspondances (à vérifier dans Maya : 🧪)

| Blender | Arnold / Maya | Remarque |
|---|---|---|
| Principled BSDF | aiStandardSurface | Base Color->baseColor, Roughness->specularRoughness, Metallic->metalness, Normal->normalCamera, Alpha->opacity |
| Noise Texture | aiNoise | Detail ~ octaves ; Roughness sans équivalent exact (jouer octaves / lacunarity) |
| Voronoi | aiCellNoise | Arnold 7+ ; sinon OSL |
| Musgrave / Wave | aiNoise / OSL | |
| White Noise | aiCellNoise (hash) | |
| ColorRamp | aiRampRgb / aiRampFloat | positions et couleurs reprises ; « Constant » = interpolation none |
| Math | aiAdd / aiSubtract / aiMultiply / aiDivide / aiPow / aiMax / aiMin / aiClamp / aiAbs | |
| Map Range | aiRange | smoothstep possible |
| Mix (Color) | aiMixRgba, aiLayerRgba (modes de fusion), aiComposite | |
| Hue/Sat, Bright/Contrast, Gamma, Invert | aiColorCorrect | |
| Geometry > Pointiness | aiCurvature | Pointiness = par sommet (Cycles) ; aiCurvature = lancer de rayons : partager UN nœud par asset |
| Ambient Occlusion | aiAmbientOcclusion | inversé = zones exposées |
| Bevel | aiRoundCorners | |
| Bump | aiBump2d / bump2d | jamais au-dessus d'un aiCurvature / AO (3 évaluations) |
| Normal Map | aiNormalMap | |
| Image Texture | aiImage (ou file) | colorspace : sRGB -> srgb, Non-Color -> raw |
| Texture Coordinate Object / Generated | aiStateVector Po / place3dTexture | |
| Geometry Normal + dot(Z) (masque « dessus ») | aiStateVector N -> aiDot / aiRange | |
| Attribute (couleur de sommet) | aiUserDataColor (colorSet) | |
| Object Info > Random | aiColorJitter (objet) / aiUserDataFloat | |
| Layer Weight / Fresnel | aiFacingRatio | |
| Geometry Nodes | pas d'équivalent | refaire côté shader (masques) ou côté Maya (couleurs de sommet) ; jamais Bifrost par défaut |

## Règles

- Contenu d'un add-on **commercial** (textures, .blend, JSON extraits) : jamais dans le dépôt.
  On étudie la technique, on réécrit un réseau à nous, avec nos valeurs et nos noms.
- Chaque recette transposée suit la skill **grunge-arnold** (perfs, nomenclature, contrôleur).

## Déjà fait : Damage Control (export du 08/12/2026)

Analysé ; ce qu'on en a retenu est écrit **en nos mots** dans `docs/GRUNGE.md` §6 (pré-passe
géométrique -> colorSet, familles de masques, SMT = dosages). Les notes détaillées restent
hors dépôt (scratchpad). Rappel : add-on commercial -> **aucune** texture, valeur, JSON ou
nom de nœud copié dans le dépôt ; on réécrit la technique, on dose nous-mêmes.
