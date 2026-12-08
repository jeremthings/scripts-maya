# Shaders OSL : est-ce que ça change la donne ?

> Analyse des trois archives envoyées le 30/11/2026 : **Arnold-OSL** (randomUVW),
> **oslShaders** (53 shaders `lc_*` + triplanar) et **scratched** (micro-rayures).
> Ces shaders ne sont **pas** inclus dans le dépôt : aucune licence n'est fournie,
> et le dépôt est public.

## Verdict rapide

**Ça ne change pas la donne pour l'ensemble, mais deux shaders valent vraiment le coup.**

| Shader | Verdict pour toi | Pourquoi |
|---|---|---|
| **randomUVW** (Arnold-OSL) | ✅ **À adopter** | Casse la répétition des textures sur les modules et les instances (sols, murs, dalles, planches), en un seul nœud. Arnold n'a pas d'équivalent en un nœud. |
| **scratch** (scratched) | ✅ **Pour les assets "héros"** | Micro-rayures circulaires sur le métal ou le plastique, en jouant sur l'anisotropie. Superbe en gros plan, invisible en plan large. |
| **lc_layer_normal** | 🟡 Utile parfois | Combine deux normal maps proprement (RNM). Pratique pour ajouter une normale de détail, par exemple de l'eau ou des rayures, sur une normale existante. |
| **lc_jitter_color / lc_plant_color** | ❌ Pas utilisable tel quel | Ils lisent des attributs `lca_face_shell` / `lca_pieces` produits par le pipeline d'un autre studio. Sans ces attributs, il ne se passe rien. Le nœud natif **aiColorJitter** fait la même chose (variation par objet ou par face). |
| **osl_triplanar** | ❌ Redondant | **aiTriplanar** est natif depuis Arnold 5.3. |
| **lc_add, lc_multiply, lc_range, lc_mix, lc_clamp, lc_switch_*, lc_user_data_*...** (~45) | ❌ Redondants | Ils datent d'avant les nœuds utilitaires natifs d'Arnold : aiAdd, aiMultiply, aiRange, aiMixShader, aiSwitch, aiUserData*... Les natifs sont plus rapides et marchent partout. |

**En résumé : 2 shaders utiles sur 56.** Le reste reproduit ce qu'Arnold fait déjà nativement.

## Ce que l'OSL coûte (à savoir avant de l'adopter)

- **Compilation** : chaque shader OSL est compilé au début du rendu. C'est quelques secondes, rien de grave.
- **Vitesse** : un nœud OSL est en général un peu plus lent qu'un nœud C++ natif. C'est négligeable pour 1 ou 2 nœuds dans un shader, mais ça compte si on en empile 20.
- **Ferme de rendu** : chaque machine doit voir le dossier `.osl` (variable `ARNOLD_PLUGIN_PATH`), sinon le nœud rend noir. Une alternative sans variable est le nœud `aiOslShader` avec le code collé dedans : il voyage alors avec la scène.
- **GPU** : le support OSL d'Arnold GPU est limité. Si tu rends sur GPU, teste avant.
- **Licence** : pas de fichier de licence dans les trois archives, donc pas de redistribution (studio, client) sans l'accord des auteurs.

## Comment s'en servir dans Maya (Arnold / MtoA)

### Méthode A : nœuds dans l'Hypershade (recommandée en usage perso)

1. Copie les `.osl` utiles (et leurs `.mtd` s'ils en ont) dans un dossier, par exemple
   `Documents/maya/osl/`.
2. Ajoute ce dossier à la variable `ARNOLD_PLUGIN_PATH`, dans `Documents/maya/2022/Maya.env` :
   ```
   ARNOLD_PLUGIN_PATH = C:/Users/<toi>/Documents/maya/osl
   ```
3. Redémarre Maya. Les shaders apparaissent dans l'Hypershade, section Arnold > OSL
   (le `.mtd` donne le nom et le menu, par exemple `randomUVW` dans `osl/uvw`).

### Méthode B : `aiOslShader` (zéro installation, voyage avec la scène)

1. Hypershade > Arnold > Utility > **aiOslShader**.
2. Colle le contenu du `.osl` dans le champ **Code**, puis clique **Compile**.
3. Les paramètres du shader apparaissent comme attributs, et on les branche comme n'importe quel nœud.

### Recette 1 : casser la répétition d'un sol modulaire (randomUVW)

Principe : randomUVW ne lit pas de texture. Il fabrique des **UV modifiés**,
sortis sous forme de couleur (R = U, G = V), qu'on donne à un nœud image.

1. Sur chaque objet à varier, ajoute un attribut `mtoa_constant_tileId` avec une
   valeur différente par objet. MtoA exporte tout attribut `mtoa_constant_*`
   comme user data Arnold.
2. Crée un **aiUserDataFloat** (attribute = `tileId`) et branche-le dans
   **Object_ID** du randomUVW. Chaque objet aura alors son propre tirage.
3. Règle randomUVW : **Rotate_Step = 90** (quarts de tour),
   **Uniform_Scale_Varience = 0.1**, **Offset_Varience = (1, 1, 0)**.
4. Remplace le `file` par un **aiImage** et branche la sortie de randomUVW
   (R -> `uvcoordsX`, G -> `uvcoordsY`) dans son entrée **uvcoords**.
5. Résultat : chaque dalle ou planche est tournée, décalée et mise à l'échelle
   différemment. Plus de motif répété visible.

Les noms exacts des prises peuvent varier selon la version de MtoA : vérifie dans
l'Attribute Editor au premier essai. L'étape 1 est exactement ce qu'un outil de la
toolbox pourra faire automatiquement (voir plus bas).

Gain concret pour toi : les sols et façades modulaires dupliqués par le set dress ne
"tuilent" plus, sans retoucher les UV ni dupliquer de textures.

### Recette 2 : métal rayé pour un asset héros (scratch)

D'après le README de l'auteur :
- sortie **R** -> `specularRoughness`
- sortie **G** -> `specularRotation`, à travers un **aiNegate** et un décalage de 0.25 (la convention d'Arnold diffère)
- sortie **B** -> `specularAnisotropy`
- départ : `density 0.1`, `width 0.001`, puis joue sur `offset` pour faire des rayures radiales ou en spirale.

La scène d'exemple `scratched-master/example_scenes/maya.ma` montre le branchement complet.

## Et pour la toolbox ?

Si randomUVW ou scratch entrent dans ton usage, l'étape suivante logique est un petit
outil **« OSL Library »** dans l'onglet Shading :
- il pointe vers ton dossier `.osl` ;
- un clic crée un `aiOslShader` déjà compilé (méthode B, rien à installer sur la ferme) ;
- un bouton « Anti-tiling » pose un `mtoa_constant_tileId` aléatoire sur chaque objet
  sélectionné et branche randomUVW sur les textures du shader.

Ce n'est pas fait dans la v1.0 : je préfère que tu valides d'abord ces deux shaders sur
un vrai plan. Voir [JOURNAL.md](../JOURNAL.md), section « Pistes ».

## Archive OSL-Shaders (reçue le 08/12/2026) : tri par licence

33 shaders. **Aucun n'est copié dans le dépôt pour l'instant** ; ceux sous licence libre pourront
l'être avec leur en-tête et une ligne dans `docs/THIRD_PARTY.md`. Usage pour le grunge :
`docs/GRUNGE.md` §4.

| Licence | Shaders | Verdict |
|---|---|---|
| Domaine public | StochasticBitmapRandomizer, RPGrids, VolumeDisplacement | ✅ **Stochastic** retenu (casser la répétition des masques de grunge) |
| MIT | NormalBlend (RNM), Flakes, Normal_CustomColor, Triplanar, ifCase | ✅ **NormalBlend** retenu (deux normal maps) ; Flakes pour plus tard ; Triplanar redondant (aiTriplanar) |
| Apache 2.0 (Autodesk) | SimpleTiles, SimpleTiles_herring, Layers, Flowmap, FrontBack, HDRIEnviron_blur, OSLBitmap_albedo, RPSmoke, RPUVW | 🟡 SimpleTiles utile (briques, carrelage) ; Layers redondant (aiLayerRgba) |
| « Free » (sans texte) | VectorDispMIX | 🟡 à clarifier avant usage |
| CC BY-NC-SA (non commercial) | FractalMarble, Shapes, SubstanceFlow, TileNoise, smoketunnel | ❌ exclus |
| Aucune licence | DirectionalMask, FlakesAlpha, NeuralAI_*, RPFlowmap, RPPBR, Scratches, UV2Spherical, jiWindowBox_Arnold | ❌ exclus ; technique étudiable seulement (jiWindowBox : faux intérieurs, intéressant pour les bâtiments, à réécrire) |

`arnold_osl_shaders.zip` contient les mêmes `lc_*` que l'archive du 30/11 (voir plus haut).
