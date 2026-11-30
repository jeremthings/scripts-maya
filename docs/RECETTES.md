# Recettes : les workflows complets

Chaque recette enchaîne les outils dans le bon ordre, du fichier reçu jusqu'à la
livraison. Les noms entre crochets sont des boutons. **⏱** = temps gagné estimé par
rapport à la méthode à la main.

Réflexe de sécurité : la toolbox propose un **Snapshot** avant tout outil qui peut
supprimer quelque chose. Et un clic = un Ctrl+Z, partout.

> **Version automatique (v0.6)** : la plupart de ces recettes existent en **Enchaînement**
> (Pipeline > Enchaînements) : un clic les déroule toutes, un seul Ctrl+Z les annule.
>
> | Recette | Enchaînement fourni |
> |---|---|
> | 1. Un asset venu d'ailleurs | « Nettoyer un import (FBX, OBJ, Sketchfab) » |
> | 3. Une scène reçue | « Réception d'une scène » |
> | 6. Avant d'envoyer en rendu | « Avant rendu » |
> | 7. Livrer un set | « Exporter tout le set dress » |
> | Publier un asset dans la bibliothèque | « Publier un asset » |
> | Livrer une modélisation | « Livraison modeling (strict) » |
>
> Duplique-les et adapte-les : tes versions sont des JSON partageables.

---

## 1. Un asset venu d'ailleurs (Sketchfab, Blender, Kitbash, site gratuit)

> ⏱ 15-30 min -> 1-2 min par asset

1. **Ingest** (Pipeline) : glisse le `.zip`, le `.fbx` ou le dossier dans la fenêtre.
   - Plusieurs modèles dans le zip (LOD, variantes) : la toolbox te demande lequel (ou tous).
   - Un dossier plein d'assets : coche **PAR LOT**, tout arrive rangé côte à côte.
   - Garde l'échelle sur **Auto**. Un asset Blender / Sketchfab de 1,8 « unité » est
     reconnu comme exporté en mètres et passe à 180 cm.
   - [IMPORTER PROPRE] : l'asset arrive sous `<Asset>_grp`, posé à l'origine, noms propres,
     sans historique, textures retrouvées, shaders aiStandardSurface aux bons colorspaces.
2. Lis le **rapport** : les matériaux sans texture trouvée y sont listés.
3. **Texture & Colorspace Manager** : [Seulement les problèmes]. S'il reste des textures
   rouges, utilise [Retrouver les fichiers manquants dans un dossier...].
4. **Scene Doctor**, en cochant « Limiter à la sélection » : [Tout réparer (sûr)].
5. Optionnel : **Shader Split Preview** pour vérifier le découpage des matériaux,
   **Roughness Gamma** si tout brille trop.
6. **Thumb Cam** pour la vignette, **Export par Asset** pour la bibliothèque.

Si l'asset est en `.glb` / `.gltf` / `.blend` : ouvre-le dans Blender, puis
File > Export > FBX, et reprends à l'étape 1.

---

## 2. Un kit FBX complet (des dizaines d'assets, matériaux en double)

> ⏱ une demi-journée -> 15 min

1. **Ingest** du FBX du kit (ou File > Import si tu veux garder sa hiérarchie d'origine).
2. **Material Unifier** (Shading) : onglet NETTOYAGE.
   - `Wood1`, `Wood2`, `lambert12`, `FBXASC045`... sont regroupés sous un nom propre.
   - [Appliquer] : un seul matériau et un seul SG par nom, faces réassignées.
3. **Arnold Texture Builder** : dossier de textures du kit -> shaders construits
   (verre, émissifs et coulures gérés), matériaux FBX remplacés.
   - Workflow « un mesh = un jeu Substance » : enchaîne avec **Assign by Mesh Name**.
4. **Group per Asset** : un `<asset>_grp` par mesh, sous une racine.
5. **Asset Layout** : aligne tout en ligne pour la review, [<] [>] pour passer
   d'un asset à l'autre, [Restaurer] à la fin.
6. **TX Converter** : génère les `.tx`.
7. **Export par Asset** : un `.ma` par asset, avec ses shaders.

---

## 3. Ranger et nettoyer une scène reçue

> ⏱ 1 h -> 5 min

1. **Checklists** > modèle « Réception d'une scène » > [Vérifier les points auto].
2. **Scene Doctor** : [Analyser]. Le rouge passe en premier (virus Maya, textures introuvables).
   - **Snapshot** (barre d'actions), puis [Tout réparer (sûr)].
   - Revois à la main les lignes « manuel » : groupes vides, noms en double (aperçu
     des nouveaux noms), historique.
3. **Scene Setup** > preset « Set Dress » ou « Shot VFX ».
4. **SetDress Organizer** : sélectionne le groupe du set > [AUTO].
5. **Renamer** : « Suffixe selon le type » pour mettre aux conventions.

---

## 4. Set dress d'un environnement

> ⏱ des centaines de petits gestes par jour

- Barre d'actions : **Pivot bas** sur les props, **Grouper** (nom + pivot automatiques),
  **Isoler**, **Snapshot** avant les grosses manips.
- **Transform Tools** :
  - Poser : **Poser sur la surface** (props sur un terrain), **Poser au sol** (Y = 0).
  - Random : rotation Y 180° + scale 0.9-1.1 avec une **seed** (même résultat à chaque fois).
  - Instances : **Copies -> instances** (le master en premier) pour alléger la scène.
  - Sélection : **Meshes identiques** pour retrouver toutes les copies d'un asset.
- **Anti-tiling** sur les sols et murs dupliqués : plus de motif répété.
- **Color Tags** pour repérer des familles d'assets dans l'outliner.
- Barre **VUE** : **Gris** pour juger les volumes, **Polys** pour surveiller le poids,
  **Cadrer** quand tu as perdu un objet.
- Barre **MAYA** : Hypershade, Outliner, Render Settings, Layers, Références, UV Editor
  en un clic.
- Clic droit sur un outil que tu utilises souvent > **Assigner un raccourci clavier**.

---

## 5. Look « pluie / nuit humide » sur un set

> ⏱ 1 journée de lookdev -> 20 min

1. **Snapshot**.
2. **Wetness** : choisis l'échelle de la scène (cm ou m), puis « Coulures depuis le haut
   de chaque élément sélectionné ».
3. Sélectionne les bâtiments > [Mouiller la sélection].
4. IPR Arnold, puis [Voir le masque : Coulures] pour régler longueur, densité, largeur et
   grain. [Taches] pour le look marbre des murs. [Retour shaders].
5. Règle **Intensité** en dernier : c'est le « bouton pluie » général.
6. **Light Scatter** sur les façades (mode Surface, couleurs en température) pour les
   fenêtres éclairées.
7. Si besoin, **Roughness Gamma** sur les zones restées trop mates.

[Sécher] (ou [Tout sécher]) remet les shaders exactement comme avant.

---

## 5b. Lookdev rapide avec la bibliothèque de shaders

> ⏱ repartir d'un shader réussi au lieu de zéro

1. **Shader Library** : cherche « verre », « métal », « roche »...
2. Sélectionne les objets > [Importer + assigner à la sélection].
3. Si des textures manquent : [Dossier de textures...] une fois, puis réimporte.
4. Ajuste, et quand le résultat te plaît : [Enregistrer la sélection...] avec une
   description et des tags, pour la prochaine fois.

Bons réflexes :
- `Metal_PackedMask` pour tout asset livré avec un masque RGB (rough / metal / AO) ;
- `Glass_WindowPaneTilt` pour des façades vitrées vivantes ;
- `Glass_ShopWindowSticker` pour les vitrines de commerces.

---

## 6. Avant d'envoyer en rendu

> ⏱ évite les rendus ratés (textures manquantes, colorspaces faux)

1. **Checklists** > « Avant rendu » > [Vérifier les points auto].
2. **Texture & Colorspace Manager** : [Colorspace AUTO], puis aucune ligne rouge ni orange.
3. **TX Converter** : génère les `.tx` et coche « Use Existing .tx ».
4. **Light Tools** : light groups AOV depuis le nom des groupes.
5. **Save +1**.

---

## 7. Livrer un set

1. **Checklists** > « Livraison set dress » : tout doit être coché, les points auto au vert.
2. **Scene Doctor** : rien en rouge ni en orange.
3. **Save +1**, puis barre d'actions > Plus > **Copier le chemin de la scène** pour le mail ou le ticket.
