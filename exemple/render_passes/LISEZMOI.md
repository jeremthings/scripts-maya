# Scène d'exemple : Render Passes 🧪

> Une scène, 9 passes : tous les cas de render layers qu'on rencontre en production, du plus simple au
> plus complexe, prêts dans le tableau de **Render Passes** (Lighting). Statut 🧪 : écrite sans Maya,
> à valider dans Maya 2022 + MtoA 5.

## Ouvrir

1. Copie le dossier `render_passes/` (le `.ma` **et** `standins/`) où tu veux.
2. Ouvre `scene_render_passes.ma`. Si Maya demande d'autoriser le script node `jtb_standin_path`,
   accepte-le : il rend le chemin du StandIn absolu (`standins/rochers.ass`).
3. Jerem Toolbox > Lighting > **Render Passes** : les 9 passes sont déjà là.
4. Lis les alertes, puis **APPLIQUER AUX RENDER LAYERS** et **Rendre la pass** sur chacune.

**Parade :** si le `.ma` s'ouvre mal chez toi, va dans Render Passes > ⋯ > **Créer la scène exemple**.
Maya construit alors la même scène lui-même, et le `.ass` est écrit dans ton dossier de préférences.

## Contenu

| Élément | Quoi | Sert à montrer |
|---|---|---|
| `CHAR_grp` | personnage rouge (cylindre + sphère) | le sujet : visible, matte, ombres seules |
| `SET_grp` | deux murs gris | le décor |
| `GROUND_grp` | le sol | l'attrape-ombres de la passe d'ombres |
| `PROPS_grp` | deux caisses | des props classiques |
| `rochers_standin` | **aiStandIn** (`standins/rochers.ass`, 3 sphères) | le matte d'un StandIn, qui a besoin de `overrideMatte` |
| `FX_grp` | orbe bleue émissive | une passe FX + l'AOV emission |
| `key_light`, `fill_light`, `rim_light` | 3 lumières directionnelles | une lumière solo, et le piège de la pass sans lumière |
| `fog_atmosphere` | aiAtmosphereVolume branché dans les options Arnold | l'atmosphère activée ou coupée par pass |
| AOV | diffuse, specular, emission, Z, N, P | des AOV différents par pass |
| `shotCam` | seule caméra *renderable* | rendu sans ambiguïté |

## Les 9 passes

| # | Pass | Niveau | Ce qu'on règle | Rendu attendu | Ce qu'Arnold reçoit |
|---|---|---|---|---|---|
| 1 | BEAUTY | simple | tout ● | l'image complète, avec brouillard | tout est visible ; l'atmosphère et les AOV restent ceux de la scène |
| 2 | CHARS | simple | perso ●, le reste ◐ | le perso seul ; le décor est un trou noir (alpha 0) qui cache le perso là où il passe derrière | override `aiMatte = 1` sur les shapes du reste. Sur le StandIn, s'ajoute `overrideMatte = 1` |
| 3 | BG | simple | perso ◌, le reste ● | le décor seul, avec l'ombre et les reflets du perso, mais sans le perso | `primaryVisibility = 0` sur le perso |
| 4 | SHADOW | standard | perso ◌, sol ▢, le reste · ; atmosphère coupée ; beauty seule | l'ombre du perso seule, sur fond transparent, pour multiplier en compo | shader override `aiShadowMatte` sur le sol, `ignoreAtmosphere = 1`, tous les AOV coupés |
| 5 | ATMOS | standard | tout ◐, atmosphère forcée ; beauty seule | le brouillard seul, découpé par les objets | `aiMatte` partout, `ignoreAtmosphere = 0` |
| 6 | UTILITY | standard | tout ● ; atmosphère et motion blur coupés ; AOV Z, N, P, crypto | des passes techniques propres, sans brouillard ni flou | `ignoreAtmosphere = 1`, `ignoreMotionBlur = 1` ; crypto_object et crypto_material sont créés à l'application |
| 7 | KEY | complexe | key ☀ seule, fill et rim éteintes ; AOV diffuse + specular | la contribution de la key seule, à additionner en compo | fill et rim sont hors du layer |
| 8 | STANDIN_MATTE | complexe | StandIn ◐, le reste ● ; AOV diffuse + specular | les rochers en trou noir, et pas seulement la boîte du StandIn | `aiMatte` + `overrideMatte` sur la shape aiStandIn |
| 9 | FX | complexe | FX ●, le reste ◐ ; atmosphère coupée ; AOV emission + volume ; key seule | l'orbe seule, découpée par le décor | `aiMatte` sur le reste ; l'AOV volume est créé à l'application |

Légende : ● Visible · ◐ Matte · ◌ Ombres seules · ▢ Attrape-ombres · Absent (·). Une lumière n'a que
deux états : allumée ou éteinte.

## Les pièges qu'Arnold ne pardonne pas (et que le tableau signale)

| Piège | Symptôme | Ce que fait la toolbox |
|---|---|---|
| Pass sans lumière allumée | rendu noir | alerte rouge, et question avant d'appliquer |
| Matte sur un StandIn sans `overrideMatte` | le contenu du .ass reste visible | ajoute `overrideMatte = 1` à chaque matte |
| Attrape-ombres sans rien qui projette | image vide | alerte orange |
| Atmosphère forcée sans `aiAtmosphereVolume` dans la scène | pas de brouillard | alerte rouge |
| AOV demandé mais absent de la scène | AOV manquant au rendu | alerte bleue ; APPLIQUER le crée |
| StandIn dont le `.ass` est introuvable | objet vide au rendu | alerte rouge avec le nom |
| Moteur de rendu pas sur Arnold | rien ne marche | alerte rouge |
| 0 ou plusieurs caméras renderable | rien, ou chaque pass rendue plusieurs fois | alerte |
| Deux passes identiques | du temps de rendu perdu | alerte orange |
| Réglage fait à la main DANS un layer `rp_` | perdu au prochain APPLIQUER | règle tout dans le tableau ; les autres layers ne sont jamais touchés |
