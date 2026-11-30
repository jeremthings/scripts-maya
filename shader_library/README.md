# Shader Library

Bibliothèque de shaders Arnold réutilisables, gérée par l'outil **Shader Library**
(Toolbox > Shading). Une entrée = trois fichiers du même nom :

| Fichier | Rôle |
|---|---|
| `<Nom>.ma` | le réseau du shader, **nettoyé** (voir plus bas) |
| `<Nom>.json` | description, tags, textures utilisées, nombre de noeuds |
| `<Nom>.png` | vignette 256 x 256 (optionnelle) |

Rangement : un dossier par catégorie (`Glass/`, `Metal/`, `Rock/`...). Un nouveau
dossier crée une nouvelle catégorie.

## Shaders livrés

| Shader | Ce qu'il fait |
|---|---|
| `Glass/Glass_FacadeJitter` | Verre de façade thin-walled, variation de teinte par objet (aiColorJitter), transmission pilotée par masques |
| `Glass/Glass_ShopWindowSticker` | Vitrine : verre + autocollant / vitrophanie mélangés par aiLayerShader |
| `Glass/Glass_WindowPaneTilt` | Vitres réfléchissantes : chaque face légèrement inclinée (normal jitter par face), les reflets cassent d'un carreau à l'autre |
| `Metal/Metal_PackedMask` | Métal à masque RGB packé (R rough, G metal, B AO) : modèle pour tous les assets à masques |
| `Rock/Rock_MountainLayered` | Roche en couches : curvature, noise, neige procédurale |

Les vignettes livrées sont des **illustrations** (`dev/gen_swatches.py`). Pour une vraie
vignette : réenregistre le shader avec « Vignette » coché, ou remplace le PNG.

## Nettoyage (garde-fou)

Tout `.ma` est nettoyé à l'enregistrement **et** à l'import (`jerem_toolbox/core/ma_sanitize.py`) :
- plus aucun réglage de scène : un shader importé ne peut pas changer l'OCIO, la
  résolution, les render settings ou les AOV de ta scène ;
- plus de `requires` vers des plugins d'autres studios, ni de `dataStructure`, ni de
  lightLinker ou de noeuds internes ;
- namespaces de prod retirés (`env_01:entrepot_09:Glass_SH` -> `Glass_SH`).

## Chemins de textures

Ce dossier est dans un dépôt **public** : les chemins y sont réduits au **nom de fichier**.
À l'import, l'outil cherche les textures :
1. dans `<Catégorie>/textures/` et `shader_library/textures/` ;
2. dans les dossiers d'origine mémorisés **sur ta machine** à l'enregistrement ;
3. dans le « Dossier de textures » réglé dans l'outil.

Les textures ne sont pas versionnées ici (droits des textures tierces).
Pour une bibliothèque studio privée : bouton **Changer de dossier...** vers un partage
réseau, et décoche « Chemins réduits au nom de fichier ».
