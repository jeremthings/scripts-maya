# Scénarios de test rapides

Le but : **éprouver la toolbox en 20 à 30 minutes** et remonter ce qui casse.
Chaque scénario dit quoi faire, ce qu'on doit voir, et le piège à vérifier (le « crash »).

## Préparer

1. Glisse `INSTALL_JeremToolbox_<version>.py` dans le viewport : 7 boutons apparaissent sur l'étagère
   *JeremToolbox* (logo = toolbox, cube vert = Modeling & UV).
2. Pipeline > **Crash Test** : une scène neuve se crée avec 7 groupes de test.
3. Ouvre Pipeline > Checklists > « Test de la toolbox » pour cocher au fur et à mesure.

Pour chaque problème : note l'outil, ce que tu as fait, le message (Script Editor) et,
si possible, une capture. Un outil qui passe tous ses scénarios peut perdre son 🧪.

> Règle d'or pendant les tests : **après chaque action, Ctrl+Z**. Un clic doit s'annuler
> en un seul Ctrl+Z et remettre la scène exactement comme avant.

---

## 1. Installation et fenêtre principale (2 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 1.1 | Clique le logo sur l'étagère | La toolbox, version 0.5.0 en haut | Pas d'erreur dans le Script Editor |
| 1.2 | Clique le cube vert « JTB Modeling » | La toolbox ouverte directement sur **Modeling & UV** | Refais un glisser-déposer : les boutons ne se dupliquent pas |
| 1.3 | Tape `pivot` puis `colorspace` puis `udim` dans la recherche | Les bons outils filtrés | Recherche sans accent : `ecran`, `réglage` / `reglage` |
| 1.4 | Survole une carte, clique `?` | Aide + GIF animé | NGon Fixer et Grid Fill ont leur GIF |
| 1.5 | Clic droit sur une carte > Ajouter à l'étagère | Un bouton sur l'étagère JeremToolbox | Le bouton lance bien l'outil |
| 1.6 | Plus > **Exporter mes réglages (JSON)** puis **Importer** | Message « N réglage(s) exporté(s) / importé(s) » | Importer un JSON quelconque : refusé proprement |
| 1.7 | Barre VUE > **Présentation**, puis re-clic | Grille, HUD, manipulateurs cachés, puis tout revient | Les réglages d'origine reviennent à l'identique |
| 1.8 | Ferme la toolbox, Recharger, rouvre | Même catégorie qu'avant | Les fenêtres d'outils ouvertes se ferment au rechargement |

## 2. Scene Doctor (3 min) - groupe `TEST_SceneDoctor` + `TEST_Modeling`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 2.1 | Ouvre Scene Doctor | pasted__, FBXASC, doublons (Crate), shape mal nommée, historique, groupes vides, scale négatif, objet caché, UV set vide, sans UV, sans shader, namespace OLD_IMPORT, layer vide, script node `breed_gene_TEST`, **N-gons** (NGon_Cylinder, NGon_LShape) | Chaque ligne sélectionne les bons objets au clic |
| 2.2 | Ligne « Noms en double » : regarde l'aperçu | `Crate -> Crate_01`, `Crate_02` | L'aperçu = les vrais noms après réparation |
| 2.3 | **Tout réparer (sûr)** | Les lignes sûres disparaissent | Les groupes vides, l'historique, les doublons NE sont PAS touchés (non sûrs) |
| 2.4 | Ctrl+Z une fois | Tout revient | Le script node est bien revenu (et reste inoffensif) |
| 2.5 | Ligne « Colorspace suspect » (Facade_Roughness en sRGB) > Réparer | Passe en Raw | La BaseColor reste en sRGB |

## 3. Renamer (2 min) - groupe `TEST_Renamer`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 3.1 | Sélectionne le groupe, ouvre Renamer, préfixe `PRP_`, numérotation | L'aperçu avant / après | Rien n'est renommé avant le clic |
| 3.2 | Renomme **sans rien sélectionner** | Une confirmation « toute la scène » | Annuler ne touche à rien |
| 3.3 | Action rapide **Noms** sur `pasted__lamp` | `lamp` | Un seul Ctrl+Z |

## 4. Set dress (4 min) - groupe `TEST_SetDress`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 4.1 | Sélectionne les 4 `Prop_Floating` puis `Terrain` en dernier, Transform Tools > Poser > sur une surface | Les props touchent le terrain bosselé | Un prop sans terrain dessous ne part pas à l'infini |
| 4.2 | Sélectionne `Crate_copy_01`, Transform Tools > Sélection > Meshes identiques, puis Instances | Les copies identiques trouvées puis instanciées | `Crate_copy_DIFFERENT_SHADER` : vérifie qu'il garde son shader rouge |
| 4.2c | Déplie autrement les UV de `Crate_copy_02` (UV Editor > Automatic), refais 4.2 | « Meshes identiques » ne le prend plus ; « Même géométrie (UV libres) » oui | Instances : il est ignoré avec « UV différentes » |
| 4.2b | SetDress Organizer sur `TEST_SetDress` (AUTO) | Vides, noms et tri rangés | Le groupe cible n'est jamais renommé |
| 4.3 | Barre : **Grouper** sur 2 props | Groupe nommé d'après les objets, pivot en bas | Ctrl+Z |
| 4.4 | Barre : **Pivot bas**, **Freeze**, **History** | Immédiat | Sur un objet référencé : message clair, pas d'erreur |
| 4.5 | **Copier ⇄** 2 props, nouvelle scène, **Coller ⇄** | Les props reviennent, sans `pasted__` ni namespace | Leurs shaders suivent |

## 5. Modeling & UV (6 min) - groupes `TEST_UV` + `TEST_Modeling`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 5.1 | UV Straighten : sélectionne `UV_CurvedStrip`, UV Editor, **REDRESSER LES UV** (Horizontal) | L'arc devient une bande droite horizontale | Vertical : la bande se met debout ; un seul Ctrl+Z |
| 5.2 | Sélectionne une rangée d'arêtes de la bande > **Redresser la rangée** | Seule cette île est redressée, sur cette rangée | Sélection vide : message, pas d'erreur |
| 5.3 | **Tourner 90° / 180°**, **Ranger (0-1)**, **Aligner en ligne** | Rotation par île ; rangé dans 0-1 ; alignées en ligne | Sans plugin Unfold3D : Arrange passe par le layout de secours |
| 5.4 | Damier : Appliquer, Suivant x3, Répétition 8, Retirer | Le damier change, se répète, puis les shaders d'origine reviennent | `Building_A` (shader par face) retrouve exactement ses shaders |
| 5.4b | Coche « Poser le damier à l'ouverture » et « Retirer en fermant », ferme, sélectionne un mesh, rouvre | Le damier se pose tout seul (motif et répétition retenus), puis part à la fermeture | Rien de sélectionné à l'ouverture : rien ne se passe |
| 5.5 | Transfert : sélectionne la bande (pilote) + un duplicata | Les UV copiés | Topologie différente : choisir « Monde » |
| 5.6 | NGon Fixer : `NGon_Cylinder` > **1. TROUVER** | 2 n-gons (les capuchons) sélectionnés, compteur 2 | Sélection d'un groupe = tous ses meshes |
| 5.7 | **2. CONVERTIR** | Capuchons en quads autour d'un centre, compteurs à jour | UV et shader conservés ; un seul Ctrl+Z |
| 5.8 | NGon Fixer sur `NGon_LShape` (forme creuse) | Triangulé puis regroupé en quads, triangles restants comptés | Aucune face retournée (normales) |
| 5.9 | Coche « Tourner le motif », Ctrl+Z, reconvertir | Les quads centraux tournés d'un cran | - |
| 5.10 | Grid Fill : `Hole_Sphere`, mode Edge, UNE arête du trou > **AUTO FILL** | Le trou rempli en quads | Arête qui n'est pas de bord : message clair |
| 5.11 | Change Segments, Offset, Relax, « Tourner » | L'aperçu se refait à chaque cran | Bouge un autre objet puis change un réglage : l'aperçu s'arrête et **ton déplacement n'est pas annulé** |
| 5.12 | **VALIDER**, puis Ctrl+Z | Bord fusionné ; Ctrl+Z annule le remplissage | `Hole_Pipe` (bout de tuyau) : Triangle puis Quad |
| 5.13 | Scene Doctor à nouveau | Plus de ligne N-gons | - |

## 5b. Model Check (3 min) - groupes `TEST_Modeling`, `TEST_UV`, `TEST_SceneDoctor`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 5b.1 | Rien de sélectionné, profil « Asset set dress », **VÉRIFIER** | Compteurs ERREURS / À VÉRIFIER / OK ; n-gons, historique, sans shader, noms en double trouvés | La ligne de sélection dit « toute la scène » |
| 5b.2 | Clic sur la ligne **N-gons** | Les capuchons de `NGon_Cylinder` sélectionnés en mode face | Le bouton « → NGon Fixer » ouvre l'outil avec l'objet sélectionné |
| 5b.3 | Sélectionne `Hole_Sphere`, profil « Livraison modeling (strict) », VÉRIFIER | Bords ouverts trouvés (le trou) | « → Grid Fill » ouvre l'outil |
| 5b.4 | Ligne **Historique** > [Supprimer] | L'historique part, la ligne passe à ✔ | Un seul Ctrl+Z le remet |
| 5b.5 | Décoche 3 contrôles, clic droit > Erreur sur « Triangles », [Sauver...] « Mon profil » | Le profil apparaît dans la liste, gardé après fermeture | [Suppr.] sur un profil fourni : refusé |
| 5b.6 | [Exporter le rapport (JSON)] | Un JSON lisible : contrôles, gravité, nombre, objets | - |
| 5b.7 | `UV_CurvedStrip` après « UV hors plage » : déplace des UV en négatif | La ligne « UV hors plage » les trouve | « À cheval sur 2 tuiles » : place une face entre 0-1 et 1-2 |

## 6. Shading (6 min) - groupe `TEST_Shading`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 6.1 | Texture Manager | 2 textures introuvables, 1 colorspace suspect | Repath vers un dossier vide : rien de cassé |
| 6.2 | Texture Manager > **Suffixes...** : ajoute `alb` -> couleur, Enregistrer | La table est gardée à la réouverture | Défauts : la table d'origine revient |
| 6.3 | Smart Assign, onglet **Par nom** : crée un mesh `Facade_MESH` | Facade_MAT trouvé, « à assigner » | Assigner puis Ctrl+Z |
| 6.4 | Smart Assign, onglet **Par tuile UDIM** : dossier avec `X_BaseColor.1001.png`, `X_BaseColor.1002.png`, `X_Roughness.1001.png` ; un plan dont les UV couvrent 0-2 en U | 2 shaders `X_1001_MAT`, `X_1002_MAT`, faces réparties | Roughness en Raw, BaseColor en sRGB ; **Remettre les shaders d'avant** remet le shader d'avant |
| 6.5 | Wetness sur `Building_A` : preset **Averse**, Mouiller | Façade mouillée + coulures (IPR) | Sécher la sélection = shaders d'origine exacts |
| 6.6 | Wetness : Sauver un preset « Test », fermer, rouvrir | « Test » dans la liste | Suppr. sur « Averse » (fourni) : refusé gentiment |
| 6.7 | Shader Library : enregistrer `Facade_MAT` avec vignette « Rendu Arnold » | Vignette de sphère | Sans `kick` trouvé : bascule sur la capture viewport |
| 6.8 | Shader Library : importer *Rock* | Shader importé, colorspaces adaptés | La résolution / l'OCIO de la scène ne changent PAS |
| 6.8b | Sélectionne `Building_A`, Shader Library > *Glass_FacadeJitter* > **⇄ Remplacer le shader de la sélection** | Facade devient du verre partout où Facade_MAT était utilisé | Les assignations par face restent ; Ctrl+Z remet Facade_MAT |
| 6.4b | Smart Assign > onglet UDIM : **glisse le dossier** de textures depuis l'explorateur sur la fenêtre | L'onglet UDIM s'ouvre, le dossier et les tuiles se remplissent | Glisser UNE texture = son dossier |
| 6.9 | Anti-tiling sur les 3 `Crate_copy` | Textures tournées / décalées différemment | Retirer remet tout |

## 7. Lighting (2 min) - groupe `TEST_Lighting`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 7.1 | Light Tools sur les 2 area lights : exposure +1 | Les deux changent | Ctrl+Z |
| 7.2 | Light Scatter sur `Terrain` | Lights dispersées sur la surface | Nombre 0 ou rien de sélectionné : message, pas d'erreur |

## 8. Pipeline (4 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 8.1 | **Save +1** sur une scène jamais sauvée | Message + fenêtre Save As | Puis `_v002`, `_v003` aux clics suivants |
| 8.2 | Ingest : un .zip Sketchfab (FBX + textures), coche « Vérifier les correspondances » | Le tableau matériau -> textures, modifiable | Change une ligne : la conversion suit ton choix |
| 8.3 | Ingest avec « Exporter l'asset en .ma + vignette » | Un .ma + .png dans le dossier choisi | Le .ma ne contient aucun `requires` étranger |
| 8.3b | Ingest d'un zip qui contient 2 modèles (ex : `hero.fbx` + `hero_LOD1.fbx`) | Une fenêtre demande lequel (le plus probable en premier) | Coche « TOUS » : 2 assets côte à côte |
| 8.3c | Glisse un DOSSIER de 3 assets (zip, fbx, sous-dossier) | « PAR LOT » se coche tout seul ; 3 assets rangés côte à côte | Un asset cassé ne bloque pas les autres ; un seul Ctrl+Z annule le lot |
| 8.4 | Export par Asset sur 2 groupes | 2 fichiers | Nom de fichier = nom du groupe |
| 8.5 | Checklists : coche 3 lignes, ferme Maya, rouvre | Les coches sont gardées | Bouton « vérifier » des lignes liées au Scene Doctor |

---

## 9. Enchaînements (4 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 9.1 | Sélectionne `TEST_Renamer`, ouvre Enchaînements, « Nettoyer un import », **▶ LANCER** | Le journal se remplit étape par étape (✔ / ! / ■) | **Un seul Ctrl+Z** remet tout comme avant |
| 9.2 | « Publier un asset » sur `TEST_Modeling` | S'arrête à « Model Check (barrière) » (n-gons) avec le message | Le snapshot de sécurité a été fait (dossier `_snapshots`) |
| 9.3 | « Avant rendu » sur la scène de test | Arrêt sur « Textures introuvables » (Facade) | Rien après la barrière n'a tourné (pas de Save +1) |
| 9.4 | Modifie « Nettoyer un import » (★) : retire une étape, Enregistrer | Une copie « (perso) » apparaît, l'original ★ est intact | - |
| 9.5 | [+ Nouveau] : Sélection par nom `Crate*` -> Pivot en bas -> Pause -> Grouper ; Enregistrer ; LANCER | La pause demande « Continuer / Arrêter » ; Arrêter stoppe tout | Glisser les étapes pour les réordonner |
| 9.6 | [Ajouter à l'étagère] puis clique le bouton ▶ sur l'étagère | L'enchaînement tourne sans fenêtre, message de fin | - |
| 9.7 | [Exporter...] puis [Importer...] le JSON (ou celui d'un collègue) | Réimporté à l'identique | Un JSON modifié avec une étape inconnue : étape ignorée et signalée |

## 10. Path Mapper, StandIn Tools, micro-gains (6 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 10.1 | Path Mapper sur la scène de test : [✨ Deviner depuis un dossier...] vers un dossier où tu as copié `Facade_BaseColor.png` | Une règle `/missing/textures/` -> ton dossier ; l'aperçu montre ✔ trouvé | Sans « Seulement si le nouveau fichier existe », les introuvables changent aussi |
| 10.2 | [REMAPPER], puis Ctrl+Z | Les chemins changent, puis reviennent | Coche Références : confirmation demandée |
| 10.3 | [Exporter...] la table, vide-la, [Importer...] | La table revient | Un JSON d'un autre outil : refusé |
| 10.4 | StandIn Tools > Exporter : sélectionne 2 `Crate_copy`, « Remplacer par des StandIns », [EXPORTER EN .ASS] | 2 fichiers `_v001.ass`, 2 StandIns sous `STANDINS_grp` aux bonnes positions, originaux cachés | Ctrl+Z : StandIns retirés, originaux visibles (fichiers restés sur le disque) |
| 10.5 | Copie un `.ass` en `_v002`, onglet « StandIns de la scène » | « ↑ v002 disponible » ; [↑ TOUT METTRE À LA DERNIÈRE VERSION] | Une source + un StandIn sélectionnés : [Nouvelle version] écrit `_v003` |
| 10.6 | Onglet Boucle sur les StandIns (séquence) | Expressions `frame % N`, décalées | [Retirer la boucle] |
| 10.7 | Plus > Sélectionner > Même taille / Tout le caché ; Plus > Rendre la sélection | Sélections justes ; le Render View rend la zone de l'objet | Objet hors caméra : message |
| 10.8 | Scene Doctor, ligne N-gons > [→ NGon Fixer] ; ligne Textures introuvables > [→ Path Mapper] | L'outil s'ouvre avec les objets sélectionnés | - |
| 10.9 | Checklist : clic droit sur un point > Lancer un enchaînement | Le point se coche si tout passe | - |
| 10.10 | Clic droit sur la carte **Model Check** > Ajouter comme étape d'enchaînement | Enchaînements s'ouvre avec l'étape ajoutée | - |
| 10.11 | Grid Fill : + / - / [ ] / R / Entrée au clavier | Les réglages bougent sans viser les champs | Échap sans remplissage en cours : ferme la fenêtre |
| 10.12 | ▾ à côté des dossiers (Ingest, StandIn, UDIM) | Les derniers dossiers utilisés | - |
| 10.13 | Ouvre Export par Asset, Texture Builder, Thumb Cam (fenêtres Maya d'origine) | Même en-tête que les autres (icône, Quand, pastille, ?), mêmes couleurs | Aucun bouton coupé ; si oui, le noter (fenêtre + bouton) |

## 11. Paramètres et nomenclature (5 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 11.1 | En-tête de la toolbox > ⚙ Paramètres > Nomenclature | Tes suffixes (_grp, _mesh, _SH, _SG...), règles, exemples en direct | - |
| 11.2 | Shader : choisis `_MAT` dans la liste | `_SH` passe dans les variantes ; l'exemple « Rock_SH » donne Rock_MAT | Reviens à `_SH` |
| 11.3 | Préréglage « Classique » puis « Ma nomenclature » | Tout le tableau change, les exemples suivent | - |
| 11.4 | Sur la scène Crash Test : [LANCER LA PASSE DE NETTOYAGE] | Liste : `Wood_MATSG` -> `Wood_SG`, `pCube1` (nom par défaut), `rock12` -> `rock_12_mesh`... | Décoche une ligne, corrige un nom à la main (double-clic) ; un seul Ctrl+Z |
| 11.5 | Texture Builder / Ingest / Smart Assign UDIM après le choix | Shaders créés en `_SH` (ou ton choix) et SG en `_SG` | - |
| 11.6 | Renamer > coche « Shaders et SG », « 5. Ma nomenclature » | Aperçu : shaders et SG renommés, SG = nom de son shader | - |
| 11.7 | Scene Doctor : lignes « Nomenclature » et « Hiérarchie » | Aperçu exact avant / après ; Hiérarchie : groupes manquants, racines hors preset | [→ Paramètres] / [→ Scene Setup] |
| 11.8 | Scene Setup > « Vérifier la scène » puis « En faire la référence » | Bilan dans la barre de statut | Le Scene Doctor suit ce preset |
| 11.9 | Paramètres > Shaders & textures : colorspace couleur en ACEScg ; Interface : messages viewport off | Smart Assign UDIM pose ACEScg ; plus de bulles dans le viewport | Remets en sRGB |
| 11.10 | Paramètres > Sauvegarde : Exporter, Tout remettre par défaut, Importer | Réglages revenus | - |

## 12. Labo (3 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 12.1 | Catégorie Labo 🧪 > Labo | « [exemple] Exemple Labo », sa description, [LANCER] | Le chemin du dossier Labo en haut |
| 12.2 | Glisse `nb_camOverscan.py` (ou un de tes scripts) sur la fenêtre | Copié dans ton dossier Labo, apparaît dans la liste | Un script qui plante : message rouge, Maya intact |
| 12.3 | [LANCER] un script qui crée des objets, puis Ctrl+Z | Tout ce qu'il a créé disparaît d'un coup | - |
| 12.4 | [Ajouter à l'étagère], clic sur le bouton 🧪 | Le script tourne sans ouvrir la toolbox | - |
| 12.5 | [+ Nouveau script] | Un modèle s'ouvre dans ton éditeur | - |
| 12.6 | Paramètres > Dossiers > Dossier Labo : un dossier partagé | Le Labo liste ce dossier | - |

## 13. Assign+ (4 min) - `TEST_Shading`

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 13.1 | Scene Doctor : ligne « Assignations emmêlées » | `Tangled_Box` trouvé | [→ Assign+] |
| 13.2 | Hypershade : sélectionne `Facade_MAT` ; Shift + `Tangled_Box` dans le viewport ; Assign+ > ASSIGNER (FORCÉ) | Assigné ; le détail dit « réparé puis assigné » si Maya refusait | Un seul Ctrl+Z remet l'état emmêlé |
| 13.3 | Hypershade : sélectionne seulement 2-3 file nodes (BaseColor, Roughness, Normal) + un mesh | Un `<Nom>_SH` créé, textures branchées, Raw sur roughness / normal | Le nom deviné vient des textures |
| 13.4 | Un shader + des file nodes + un mesh | Les textures se branchent sur CE shader | - |
| 13.5 | Sélectionne le SG d'un aiSkyDomeLight (ou la light) + un mesh | Refusé avec l'explication, rien de cassé | - |
| 13.6 | Faces seulement (mode face) + un shader | Seulement ces faces changent | - |
| 13.7 | Plus > Assign+ (sans fenêtre) | Même résultat, message dans le viewport | Clic droit sur la carte > raccourci clavier |
| 13.2b | Scene Doctor : « Shading groups hors renderPartition » trouve `HDRI_Orphan_SHSG` ; NE répare PAS, assigne-le d'abord à `Orphan_Target` avec Assign+ | Assigné ; le rapport dit « shading group réparé » (rattaché au renderPartition) | C'est TON cas « cannot make assignment to 'HDRI2_SG' shader » |
| 13.8 | Mesh référencé + shader | Message « référencé : corrige dans le fichier source » | - |

## 14. Version 0.11 (6 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 14.1 | Sélectionne un asset déplacé / tourné, barre du haut > **Origine** | Pivot en bas au centre, asset posé en 0,0,0 | Un seul Ctrl+Z |
| 14.2 | Titre de la fenêtre (panneau flottant ou docké) | « Jerem Toolbox 0.11.0 » (plus jamais 0.4.0) | - |
| 14.3 | Ctrl+F, tape `orm` puis Entrée | Le premier outil trouvé s'ouvre | Échap vide la recherche |
| 14.4 | Wetness > Calques > + Calque > Hauteur, mode Ajouter ; + Calque > Texture perso (ton image), Multiplier 60 % | La pluie change en direct (IPR) ; 5, 10, 20 calques possibles | Décocher un calque = ignoré ; ↑ ↓ change l'ordre |
| 14.5 | Base > Flaques : Étirement X = 4 | Flaques allongées dans un sens, les taches des murs ne bougent pas | Étirement Y (profondeur) dans l'autre sens |
| 14.5b | Flaques : Bord (falloff) de 0 à 1 ; un calque : Falloff 0 puis 0.5, Forme 0.2 puis 0.8 | Bord net -> fondu large ; le blanc s'éteint vite / tient plus longtemps | Les taches des murs ne bougent pas quand on règle les flaques |
| 14.6 | Preset « Pied de mur mouillé (calques) », Sauver un preset perso, le recharger | Les calques reviennent avec le preset | - |
| 14.7 | Dossier de textures `X_BaseColor`, `X_ORM` (ou `_ARM`, `_AORM`), `X_Normal` dans Texture Builder / Assign+ / Smart Assign UDIM / Ingest | Roughness = canal vert, Metalness = canal bleu, en Raw ; occlusion ignorée | `_RMA` / `_MRA` : canaux dans leur ordre |

## 15. Quick Sets (3 min)

![Quick Sets](img/quick_sets.png)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 15.1 | Sélectionne 3 objets, barre SETS > [+] | Une pastille colorée « Nom  3 » ; message ✔ dans la barre | Nom deviné (préfixe commun) |
| 15.2 | Mode face, sélectionne des faces, [+] | Pastille « …_faces  N » ; un clic resélectionne les faces en mode composant | - |
| 15.3 | Clic / Shift+clic / Ctrl+clic sur des pastilles | Remplacer / ajouter / retirer de la sélection | - |
| 15.4 | Double-clic : renommer ; clic droit : couleur, isoler, cacher / montrer, ajouter / retirer la sélection | Chaque geste immédiat, un Ctrl+Z | Supprimer le set ne supprime pas les objets |
| 15.5 | 12 sets | Les pastilles passent à la ligne, rien n'est coupé | ⋯ ouvre la fenêtre Quick Sets (filtre) |
| 15.6 | Sauve, rouvre la scène | Les sets sont là (vrais sets Maya, Outliner) | Un Quick Select Set créé avec Maya apparaît aussi |

## 16. Pluie stable (3 min)

![Pluie allégée](img/wetness_light.png)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 16.1 | IPR Arnold lancé, Wetness > Mouiller la sélection | Shaders mouillés, la sélection reste | Pas de fatal error |
| 16.2 | Calques > + Texture, choisis une image, bouge Échelle et Opacité pendant l'IPR | Le rendu suit, la sélection reste | Aucune fatal error |
| 16.3 | Clique les boutons de valeur conseillée | La valeur s'applique | Un Ctrl+Z par clic |
| 16.4 | Ajoute / retire / réordonne un calque pendant l'IPR | Le masque se reconstruit | Si crash : le noter (conseil : pause IPR) |
| 16.6 | Sélectionne l'asset mouillé, [Final] puis [Taches] puis [Retour aux shaders] | Le masque en noir et blanc, puis les shaders d'origine | Si rien : lire la barre d'état et le Script Editor |
| 16.5 | Coche « Réglages avancés » | Les autres réglages apparaissent | - |

## 17. Repère de la pluie et occlusion (4 min)

![Repère et AO](img/wetness_ao_space.png)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 17.1 | Un asset tourné (ou importé Z-up), Repère = Monde, Mouiller, aperçu [Coulures] | Les coulures descendent vers le sol, une seule direction | Plus de stries « de gauche à droite » |
| 17.2 | Repère = Objet, puis scale x3 et rotation de l'objet, [Coulures : recalculer] | Motif propre à l'objet ; taches de même taille qu'avant ; coulures toujours de haut en bas | Un Ctrl+Z revient en Monde |
| 17.2b | Repère = Objet ; duplique un bâtiment, tourne la copie de 90° ; [Coulures : recalculer] | Les deux bâtiments ont le même rendu (étirements dans le même sens par rapport au bâtiment) | Toit : regarder aussi l'aperçu Flaques |
| 17.3 | Calques > + Calque > Occlusion : abri au sec, sous un balcon | Plus de pluie sous l'avancée | Temps de rendu raisonnable |
| 17.4 | Bouge Distance (5, 50, 500) et Étalement pendant l'IPR | L'abri s'agrandit / se resserre, pas de fatal error | Scène en mètres : Distance à l'échelle ? |
| 17.5 | + Calque > Occlusion : creux mouillés | Les recoins plus mouillés | - |

## 18. Calques texture pendant l'IPR (3 min)

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 18.1 | IPR lancé, asset mouillé, + Calque > Texture perso (3 fois de suite) | Chaque texture s'ajoute, pas de fatal error | - |
| 18.2 | Bouge l'opacité d'un calque | Le rendu suit, sans recharger les images | - |
| 18.3 | ↑ / ↓, coche / décoche un calque | L'ordre et l'effet changent, pas de crash | - |
| 18.4 | Retire un calque, change le mode d'un autre | Pas de crash | Si crash : le noter (piste : pause auto de l'IPR) |
| 18.5 | Scène mouillée avec une ancienne version : règle un calque | Fonctionne ; les noeuds `JTB_Wet_L00_*` sont remplacés une fois | - |

## 19. Sanity check, Combiner, doc hors ligne (6 min) - v0.14

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 19.1 | Model Check sur un asset propre, [VÉRIFIER] | Verdict vert « ✔ », aucune carte, « n contrôles OK masqués » | - |
| 19.2 | Ajoute une contrainte, une clé d'anim, cache un mesh, verrouille des normales (Set Normal Angle), puis [VÉRIFIER] | Une carte par problème, triée par gravité, avec un compteur | Le contrôle « normales verrouillées » reste rapide sur un gros mesh |
| 19.3 | [Voir] sur une carte, puis [Corriger] | Les objets en cause sont sélectionnés ; la correction se fait et Ctrl+Z l'annule en entier | - |
| 19.4 | Scène avec un node inconnu (ouvrir un .ma d'un plugin absent) : [Corriger le sûr] | Node supprimé, un seul Ctrl+Z | Sauvegarde en .ma possible ensuite |
| 19.5 | Menu ⋯ > Régler les contrôles, décoche un contrôle, ← Résultats | Résultats effacés, verdict « Prêt » | - |
| 19.6 | Combiner : sélectionne SodaCan, puis Lid et Tab (sous un groupe), menu ⋯ de la barre > Combiner | Un seul mesh **SodaCan** sous le même parent, sans groupe ni transform vide, sans historique, pivot au centre | Les shaders par face sont gardés ; un Ctrl+Z remet tout |
| 19.7 | Combiner avec un seul objet, ou avec un objet référencé | Message clair, rien ne change | - |
| 19.8 | Bouton Documentation (en-tête) | La doc s'ouvre **dans Maya**, sans navigateur ; la recherche marche ; un lien http ne s'ouvre pas | Maya 2022 : rendu Markdown (sinon texte brut) |

## 20. Accueil, barre d'actions, Santé (6 min) - v0.15

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 20.1 | Ouvre la toolbox | Elle s'ouvre sur **Accueil** (Favoris, Récents, catégories), une seule barre de 7 boutons + Maya ▾ / Vue ▾ / Plus ▾ | Pas de défilement horizontal, même dockée étroite |
| 20.2 | Vue ▾ > Épingler dans la barre > Textures | Le bouton Textures apparaît dans la barre ; dans Vue ▾ il porte un 📌 | - |
| 20.3 | Clic droit sur Textures dans la barre > Déplacer à gauche, puis Retirer | Il bouge, puis disparaît | - |
| 20.4 | Ferme et rouvre Maya, puis la toolbox | Tes épingles sont gardées | - |
| 20.5 | Plus ▾ > Réinitialiser la barre | Les 7 boutons par défaut reviennent | - |
| 20.6 | Clic droit sur une carte (ex. Combiner) > Épingler dans la barre d'actions | Le bouton apparaît dans la barre | - |
| 20.7 | Ouvre une scène avec une texture manquante | La pastille passe rouge (Santé ✖) en moins d'une seconde ; l'infobulle dit pourquoi | Scène lourde : pas de gel |
| 20.8 | Clique la pastille | Fenêtre Santé : verdict, cartes ; [Voir], [Corriger] sur un pasted__ ; Ctrl+Z annule | La pastille suit la fenêtre |
| 20.9 | Portes « Toute la scène / Le modèle / Avant livraison » | Scene Doctor, Model Check, Checklists s'ouvrent | - |
| 20.10 | Plus ▾ > Nouveau set depuis la sélection | Le bandeau SETS apparaît avec le set | Sans set, le bandeau reste caché |
| 20.11 | Paramètres > Interface > décoche « Pastille Santé automatique », rouvre une scène | La pastille ne se recalcule plus seule (clic = vérifier) | - |
| 20.12 | 2e icône d'étagère (Modeling) | La toolbox s'ouvre sur Modeling & UV | - |

## 21. Gabarit des fenêtres, Assign+, fenêtres passées en Qt (10 min) - v0.16

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 21.1 | Ouvre Model Check | Sous le nom : « Est-ce que ce modèle est livrable ? » ; en haut à droite ⋯ et ? | ⋯ > Sauver ce profil / Exporter le rapport marchent |
| 21.2 | Model Check : VÉRIFIER puis [Corriger] sur une ligne | Le contrôle se relance tout seul, la ligne passe au vert | Un Ctrl+Z annule la correction |
| 21.3 | Assign+ : onglets Sélection, Par nom / UDIM, Bibliothèque | Smart Assign et la Shader Library s'affichent DANS Assign+ ; refermer / rouvrir = dernier onglet | Le 1er clic sur un onglet prend une seconde (construction), les suivants sont instantanés |
| 21.4 | Assign+ : ⋯ | Les 3 options (cochées) + Remettre sur lambert1 + Démêler | Assigner marche comme avant (Connection not made réparé) |
| 21.5 | Catégorie Shading | Plus de carte Smart Assign / Shader Library ; la recherche « udim » les trouve encore | Tes boutons d'étagère / épingles existants marchent toujours |
| 21.6 | Color Tags | Palette, sélection affichée en direct, UNE COULEUR PAR OBJET ; Ctrl+Z | ⋯ > « Colorer aussi le nom dans l'outliner » est retenu |
| 21.7 | Asset Layout : sélectionne un groupe d'assets, ALIGNER, ◀ ▶, Restaurer | Alignés, parcourus un par un, puis remis en place | - |
| 21.8 | Roughness Gamma : ▲ Plus rugueux, curseur, Lire | Le gamma change ; le curseur s'applique au relâché (1 Ctrl+Z) | Avant : à chaque pas du curseur |
| 21.9 | Shader Split Preview sur un asset | Couleurs par shader, clic sur une couleur = nouvelle couleur seule, Restaurer = vrais shaders | - |
| 21.10 | Group per Asset | Liste colorée par état, CRÉER LES GROUPES ; UN Ctrl+Z annule tout | Avant : un Ctrl+Z par groupe |
| 21.11 | Light Scatter | Réglages essentiels visibles, « Plus de réglages » replié ; SCATTER ; rouvrir = mêmes réglages | Couleur Palette / Dégradé : les bons champs apparaissent |
| 21.12 | TX Converter : Choisir le dossier, double-clic sur une ligne, CONVERTIR | Bascule sRGB / Raw ; .tx créés ; barre annulable | maketx introuvable = message clair en rouge |
| 21.13 | Export par Asset : destination, Nouveaux + à réexporter, EXPORTER | Un .ma par asset, liste rafraîchie (bleu = à jour) | ⋯ : recentrage, chemins absolus, rapport CSV |
| 21.14 | Clic molette sur une carte | Épinglée dans la barre (re-clic molette = retirée) | - |
| 21.15 | Paramètres > Gestes rapides > Combiner : Pivot du 1er, puis Combiner | Le pivot reste celui du premier objet sélectionné | - |

## 22. La toolbox apprend de l'usage (5 min) - v0.17

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 22.1 | Ouvre 5 fois Renamer (pas épinglé), puis Accueil | « À ÉPINGLER ? » : Renamer · ouvert 5 fois [📌 Épingler] [✕] | ✕ : il n'est plus jamais proposé |
| 22.2 | Recherche « canette », « reste gris », « trou » | Combiner, Assign+, Grid Fill en premier | Entrée ouvre bien le premier affiché |
| 22.3 | Documents/maya/jerem_toolbox/usage.json | Une ligne par outil ouvert, quelques Ko | - |
| 22.4 | Paramètres > Interface > Effacer mes statistiques | Message vert ; usage.json repart vide | - |
| 22.5 | (dans 30 jours) une catégorie | « ▸ Rarement utilisés (n) » en bas, replié ; favoris et épingles jamais dedans | Décocher « Ranger... » : tout revient |
| 22.6 | Assign+ : décoche une option dans ⋯ | Le bouton devient « ⋯• » orange, l'infobulle dit laquelle | Recoche : redevient « ⋯ » |
| 22.7 | TX Converter sans dossier retenu, projet Maya réglé | Il propose sourceimages du projet | - |
| 22.8 | Export par Asset : tri par état + filtre, ferme, rouvre | Tri et filtre retenus | - |
| 22.9 | Ouvre `docs/apercu_interface.html` dans un navigateur | La toolbox s'affiche, survols / menus / épingles marchent, hors ligne | - |

## Après les tests

- Note les retours dans une issue GitHub ou envoie-les directement : ils deviennent la P1
  de l'itération suivante (`docs/AMELIORATIONS.md`).
- Un outil qui a passé ses scénarios dans Maya 2022 perd son 🧪 dans le journal.

## 23. Brick Wall, étagère, dock étroit (10 min) - v0.18

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 23.1 | Glisse l'installeur 0.18.0 | 7 boutons sur l'étagère JeremToolbox (toolbox, Modeling, Assign+, Santé, Save +1, Ingest, Brick Wall) | Re-glisser : pas de doublon. Tes propres boutons restent |
| 23.2 | Cube 400 x 250 x 30 cm, Brick Wall, CONSTRUIRE LE MUR | BRICKS_<cube>_grp : briques + mortier, cube caché, ~1 400 briques en ~1 s | Ctrl+Z une fois : tout disparaît, le cube revient |
| 23.3 | Appareil Anglais puis Flamand, reconstruire | Les boutisses traversent le mur (vues des deux côtés) | Aucune brique ne dépasse du mur |
| 23.4 | Sélectionne 2 faces d'une maison dont un pignon, construire | Un panneau par face, rangs taillés au contour du pignon | Briques juste DEVANT la face, la maison reste visible (mortier) ; normales vers l'extérieur |
| 23.5 | Mur sélectionné, 🎲 Nouveau tirage | Autre disposition, mêmes réglages | Le cube source n'est pas dupliqué |
| 23.6 | Usure 100 %, Abîmées 30 %, Manquantes 10 % | Briques irrégulières, trous, mortier visible derrière | Pas de briques qui se traversent |
| 23.7 | Sélectionne 3 briques modélisées (couchées sur X), « Mes briques sculptées = la sélection », construire | Instances au hasard, à la taille de chaque place, retournées | Échelle et orientation justes |
| 23.8 | Exporter pour Houdini, puis Copier le code Houdini, coller dans un Python SOP | Un point par brique avec orient, scale, variant, tint, damaged | Unités : mur de 4 m dans Houdini |
| 23.9 | Arnold : aiUserDataColor « brickData » -> rampe dans la couleur | Teinte différente par brique | Si tout est noir : Export Vertex Colors coché sur la shape ? |
| 23.10 | Docke la toolbox à côté du viewport et rétrécis à ~420 px | Barre latérale en icônes, titre masqué, cartes entières | Infobulle de chaque catégorie |
| 23.11 | Renamer : tape un nom puis Entrée | Rien ne s'ouvre (avant : l'aide s'ouvrait) | Checklists : Entrée ajoute le point, sans ouvrir l'aide |
| 23.12 | Cube de 40 x 25 x 3 **m** (ou scène en mm), construire | Question « très gros mur : environ N briques… Construire quand même ? » avec l'unité | Non = rien n'est créé. Oui puis Ctrl+Z = tout retiré |
| 23.13 | Faces + 🎲 Nouveau tirage | Le mur change, la maison reste visible | Pas de second mur empilé |
| 23.14 | Scene Setup / Labo : « Ouvrir le dossier » sur un dossier supprimé | Message clair dans la barre | Aucune erreur Python rouge |

## 24. Coins harpés, Render Passes 🧪 (15 min) - v0.19

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 24.1 | Cube 400 x 250 x 300, sélectionne ses 4 faces de côté, Brick Wall | « 4 coin(s) harpé(s) » ; à chaque angle, un rang sur deux passe devant | Aucune brique ne traverse l'autre mur ; rangs au même niveau sur les 4 faces |
| 24.2 | Deux cubes en L (400 x 250 x 30 et 30 x 250 x 300), sélectionne les deux, construire | « 1 coin(s) harpé(s) » | ⋯ > décoche Harpage, reconstruire : les briques se croisent (avant) |
| 24.3 | Maison avec pignon : face avant (pignon) + face de côté | Coin harpé jusqu'à l'avant-toit, pignon libre au-dessus | Rangs alignés entre le pignon et le côté |
| 24.4 | Façade subdivisée (4 faces dans le même plan), construire | Un seul appareil continu, pas de couture entre les faces | Message « N face(s) du même plan réunies » |
| 24.5 | Mur tourné de 30°, Freeze Transformations, construire | Briques dans l'axe du mur (pas une grosse boîte de travers) | |
| 24.6 | Sélectionne un GROUPE de 3 murs, construire | Un mur de briques par objet du groupe | Le groupe n'est pas pris comme une seule boîte |
| 24.7 | Supprime la source d'un mur, sélectionne le mur, CONSTRUIRE | Message « la source du mur n'existe plus » | Pas d'erreur Python |
| 24.8 | Render Passes : sélectionne CHAR_grp, SET_grp et 2 lumières, [+ Sélection] | 4 lignes, icônes groupe / lumière | Rien n'est créé dans Render Setup à ce stade |
| 24.9 | [+ Pass] Beauty, puis CHAR_grp sélectionné + [+ Pass] Personnages | BEAUTY tout ● ; CHARS : CHAR_grp ●, SET_grp ◐ | Clic sur une case : ● > ◐ > ◌ > · ; une lumière : ● / · seulement |
| 24.10 | Éteins les 2 lumières d'une pass | Alerte rouge « aucune lumière allumée, le rendu sera noir » | APPLIQUER demande confirmation |
| 24.11 | APPLIQUER | Render Setup : rp_BEAUTY, rp_CHARS avec collections _visible / _matte, override aiMatte | Tes layers faits à la main sont intacts ; Ctrl+Z retire tout |
| 24.12 | Rendu de rp_CHARS dans l'Arnold RenderView | Persos rendus, décor en noir (alpha 0) | Ombres seules : objet invisible mais son ombre est là |
| 24.13 | Change une case, APPLIQUER encore | Les layers rp_ sont remplacés, pas dupliqués | Enregistrer, rouvrir la scène : le tableau est revenu |
| 24.14 | ⋯ > Importer les render layers existants | Chaque layer fait à la main devient une colonne | |

## 25. Render Passes : tous les cas Arnold (20 min) - v0.20

Scène : `exemple/render_passes/scene_render_passes.ma`, ou Render Passes > ⋯ > Créer la scène exemple.
Le détail de chaque cas est dans `exemple/render_passes/LISEZMOI.md`.

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 25.1 | Ouvre le .ma (autorise le script node), ouvre Render Passes | 9 passes, 9 lignes, alertes bleues seulement (crypto / volume à créer) | Si le .ma bloque : ⋯ > Créer la scène exemple |
| 25.2 | APPLIQUER | 9 layers rp_ dans Render Setup ; AOV crypto_object, crypto_material, volume créés | Aucune erreur dans le Script Editor (sinon copie-la-moi) |
| 25.3 | Rendre BEAUTY | Scène complète avec brouillard | |
| 25.4 | Rendre CHARS | Perso seul, décor noir (alpha 0) | Le StandIn est AUSSI noir (overrideMatte) |
| 25.5 | Rendre BG | Décor seul avec l'ombre du perso | Perso invisible, son reflet / ombre présents |
| 25.6 | Rendre SHADOW | Seulement l'ombre du perso au sol, fond transparent, sans brouillard | Seul le RGBA : AOV coupés |
| 25.7 | Rendre ATMOS | Brouillard seul, découpé par les objets | Atmosphère allumée même si elle est coupée ailleurs |
| 25.8 | Rendre UTILITY | AOV Z, N, P, crypto ; pas de brouillard ni de motion blur | Render Settings dans ce layer : Ignore Atmosphere coché |
| 25.9 | Rendre KEY | Contribution de la key seule (fill / rim éteintes) | AOV diffuse + specular seulement |
| 25.10 | Rendre STANDIN_MATTE | Rochers en trou noir, reste normal | Les 3 sphères du .ass sont noires, pas seulement la boîte |
| 25.11 | Rendre FX | Orbe bleue seule, découpée par le décor | AOV emission présent |
| 25.12 | Change l'atmosphère de BEAUTY sur Non, APPLIQUER, rendre | Plus de brouillard dans BEAUTY seulement | Les autres passes ne bougent pas |
| 25.13 | Renomme rochers.ass, rouvre Render Passes | Alerte rouge « StandIn ... introuvable » | |
| 25.14 | Render Settings > Common > moteur = Maya Software | Alerte rouge « moteur de rendu » | |
| 25.15 | Batch render (Render > Batch Render) | Un dossier d'images par layer rp_ | AOV par layer différents |

## 26. Tes propres passes, Exemples (10 min) - v0.21

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 26.1 | Pipeline > Exemples | 4 cartes, Démarche dépliable | |
| 26.2 | « Render Passes : 9 cas Arnold » > Ouvrir la scène, avec une scène modifiée ouverte | Question Enregistrer / Ne pas enregistrer / Annuler | Annuler ne ferme rien |
| 26.3 | Sur TA scène, Render Passes > Remplir avec la scène | Tes groupes du haut + tes lumières | |
| 26.4 | Sélectionne un mesh DANS un de tes groupes, nom vide, départ « Sélection visible, reste en matte », + Créer ma pass | Pass au nom du groupe, le groupe Visible, le reste Matte, lumières allumées | |
| 26.5 | Clic droit sur une lumière > Nouvelle pass : X seul | LGT_<lumière>, elle seule allumée | |
| 26.6 | Modèles > Générer > Une pass par lumière | Une pass par lumière | Ctrl+Z annule tout d'un coup |
| 26.7 | Départ « Copie de la pass en focus » | Même tableau, nom différent | |
| 26.8 | APPLIQUER | Un layer rp_ par pass créée | Tes layers à toi intacts |

## 27. Render Passes sur TES layers (15 min) - v0.22

Sur une copie de ta vraie scène (Render_FG / MG / BG...).

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 27.1 | Ouvre Render Passes | Tes layers en ◇ pointillés, une colonne chacun ; « ◇ N layer(s) de ta scène » | Rien ne s'affiche : ⋯ > Copier le diagnostic, colle-moi le Script Editor |
| 27.2 | Compare avec Render Setup, layer par layer | Visible / matte / ombres / absent justes ; murs regroupés (×8) | Une case fausse : survole-la (overrides listés) et dis-moi laquelle |
| 27.3 | Survole une case avec un point orange | castsShadows, aiExposure... listés | |
| 27.4 | Clique la carte sous les pastilles (focus sur un layer) | Le contenu du layer en clair, atmosphère, AOV | |
| 27.5 | Change 2 cases d'un layer, APPLIQUER | Question « écrire dans TES layers » ; collections JTB_ à la fin du layer | Tes collections inchangées ; Ctrl+Z retire tout |
| 27.6 | Rendre ce layer | Le changement est dans l'image | |
| 27.7 | Clic droit sur le layer > Oublier mes changements, APPLIQUER | Les JTB_ disparaissent | |
| 27.8 | + Layer « Render_TEST », clique des cases, APPLIQUER | Le layer existe dans Render Setup, rempli | |
| 27.9 | Modèles > Clay, puis Shadow catcher (le sol sélectionné) | Passes rp_CLAY (gris) et rp_CATCHER (ombres au sol) | |
| 27.10 | Sélectionne un set Maya, + Sélection | Une ligne ⧉ avec tous ses membres | |
| 27.11 | Barre SETS : Alt+clic sur un set avec une sélection ; clic molette sur un autre | Ajouté au set ; set supprimé, Ctrl+Z le ramène | Le contenu n'est jamais supprimé |
| 27.12 | Clic droit sur [+] de la barre SETS > Prendre mes sets Maya | Tes sets apparaissent en pastilles | |

## 28. Les 4 fenêtres passées en Qt (15 min) - v0.23

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 28.1 | SetDress Organizer, sélectionne un dossier | Carte « Cible / Portée » à jour en moins d'une seconde | Verrou : la cible reste quand tu sélectionnes dedans |
| 28.2 | AUTO, puis onglet Lighting > AUTO LIGHTING | Même résultat que l'ancienne fenêtre ; journal rempli ; un Ctrl+Z par clic | |
| 28.3 | Thumb Cam, sélectionne un asset, Créer / cadrer, bouge Azimut | La caméra suit le curseur en direct | Lumières qui suivent la caméra |
| 28.4 | Sortie : dossier, format png ; RENDU ARNOLD | Image écrite, nommée d'après l'asset | Ferme / rouvre : tes réglages sont restés |
| 28.5 | Batch sur un groupe de 3 assets | 3 images | Couleur de sortie choisie respectée |
| 28.6 | Texture Builder : glisse ton dossier de textures sur la fenêtre | Liste colorée (émissif rouge, verre vert, coulures bleu) | Rouvre : le dossier est mémorisé |
| 28.7 | Tester la correspondance, puis CONSTRUIRE (mode « mettre à jour ») | Compte rendu dans la fenêtre ; shaders créés ; Ctrl+Z annule | |
| 28.8 | Material Unifier après un import FBX | Onglet Nettoyage : doublons regroupés (×) | Clic droit sur un nom : les autres candidats |
| 28.9 | NETTOYER ET FUSIONNER, puis onglet Construction > CONSTRUIRE | Un matériau par nom ; shaders construits | Un seul Ctrl+Z pour tout le nettoyage |
| 28.10 | ⋯ > Ancienne fenêtre dans chacun | L'ancienne fenêtre cmds s'ouvre encore | |

## 29. Render Layers simplifié (15 min) - v0.24

Sur une COPIE d'une vraie scène, avec tes layers (n'importe quels noms).

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 29.1 | Ouvre Render Layers | Une colonne par layer, tes groupes en lignes ; le viewport revient sur ton layer | Temps de lecture sur une grosse scène ? |
| 29.2 | Déplie tes groupes, compare 3 layers avec Render Setup | Chaque case = ce qui sort au rendu | Case fausse : ⋯ > Copier ce que l'outil lit, colle-moi le texte |
| 29.3 | Clique le nom d'un layer | Il s'affiche dans Maya (● devant son nom) | |
| 29.4 | Change 3 cases (dont un groupe et un enfant dedans), APPLIQUER | Question, puis « écrit et vérifié » | Collections JTB_ à la fin du layer, les tiennes intactes |
| 29.5 | Rends ce layer | Les changements sont dans l'image | |
| 29.6 | Ctrl+Z | Tout APPLIQUER annulé d'un coup | |
| 29.7 | Clic droit sur un layer > Retirer les collections JTB_ | Retour à ton layer d'origine | |
| 29.8 | + Layer « test », départ Tout en clay | Layer créé, colonne en ◆ Clay | |
| 29.9 | Sélectionne un objet dans Maya > Ma sélection | Le tableau se déplie jusqu'à lui | |

## 30. Breakup Edges (20 min) - v0.25-0.27

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 30.1 | Sélectionne un asset avec un shader + normal map, Moyen, AJOUTER | Réseau _brk_ dans l'Hypershade, normal map sous aiRoundCorners | Rendu proche de ton breakup_edges.ma |
| 30.2 | Garde l'objet sélectionné, bouge Intensité / Largeur | Le rendu IPR suit | |
| 30.3 | Un objet en lambert1, AJOUTER | aiStandardSurface créé à son nom, avec le breakup | |
| 30.4 | Retirer | Réseau supprimé, normal map rebranchée sur le shader | |
| 30.5 | Ctrl+Z après AJOUTER | Tout annulé d'un coup | |
| 30.6 | Exemples > Breakup Edges : bâtiment + cube, IPR par exemple_cam | Arêtes usées sur le bâtiment et le cube | cube_SH créé, breakup sur les deux |
| 30.7 | Coche « Mix », descends le curseur Mix à 0 puis remonte à 1 | L'usure disparaît puis revient, réglages intacts | Les noeuds _brk restent à 0 |
| 30.8 | Applique Abîmé sur un mesh, Léger sur un autre, sélectionne-les l'un après l'autre | Le bon preset surligné à chaque fois ; retouché = « Réglages perso » | |
| 30.9 | Glisse un curseur longuement, puis Ctrl+Z | Revient d'un coup à la valeur d'avant le glissé | Pas 50 Ctrl+Z |
| 30.10 | Duplique un shader avec breakup (Hypershade > Edit > Duplicate > Shading Network), assigne, bouge un curseur | Seule la copie bouge | Barre d'état : « Réglé en direct sur 1 shader(s) » |
| 30.11 | v0.27 : bouge un curseur, regarde la carte en haut | « Sur Rock_SH : relief … » change aussitôt | Sinon : ⋯ > Diagnostic, copier le Script Editor |
| 30.12 | Voir le masque, IPR ouverte | Mesh en noir / blanc (blanc = arêtes usées), bouger Seuil / Douceur le fait varier | Reclique : rendu normal, ancien Surface Shader Arnold remis |

## 31. Rapport de modifs (10 min) - v0.27

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 31.1 | Ouvre shot_v012 (avec un v011 à côté), outil Rapport de modifs | « Avant » = shot_v011 proposé | |
| 31.2 | COMPARER | Bouton « LECTURE… » puis le rapport (temps noté ?) | mayapy trouvé ; ta scène n'a pas bougé |
| 31.3 | Renomme un objet, déplace-en un autre, change un shader, re-COMPARER | Renommé (pas supprimé + ajouté), déplacé de X, assignation | 2e lecture immédiate (cache) |
| 31.4 | Choisis la version sauvée de la scène elle-même | Seulement tes modifs non sauvées | |
| 31.5 | ⋯ Exporter (HTML) | Fichier dans _rapports/, lisible dans un navigateur plus tard | |

## 32. Render Layers : règles (10 min) - v0.27

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 32.1 | Clic sur un layer, + Règle : Toute la scène -> Matte, puis groupe perso_grp -> Visible, APPLIQUER | Collections JTB_R01a_matte__all, JTB_R02g_on__perso_grp ; cases relues | Ordre : la 2e gagne |
| 32.2 | Crée un nouvel objet dans perso_grp, ↻ Relire | Il est Visible sans rien faire (procédural) | |
| 32.3 | Sélectionne rock_01, rock_02, + Ma sélection | Motif rock_* proposé, compte d'objets | |
| 32.4 | Une case du tableau contre une règle, APPLIQUER | La case gagne (exception écrite après les règles) | |

## 33. Enchaînements : mes scripts (10 min) - v0.27

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 33.1 | Recette « Exemple : enchaîner MES scripts », sélection vide, LANCER | Arrêt à l'étape 2 (barrière) | |
| 33.2 | Avec une sélection, LANCER | ✔ compter : « N mesh(es), N faces », MEL affiché au Script Editor | |
| 33.3 | Glisse un de tes .py sur la fenêtre, ▶ Tester l'étape | Étape « Script : x.py -> run() » ajoutée et lancée seule | |
| 33.4 | Fin de journée (Save +1 et rapport) | Nouvelle version + rapport HTML dans _rapports | |

## 34. Scène d'exemple Wetness (5 min) - v0.28

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 34.1 | Exemples > « Wetness : un sol et un cube sous la pluie » > Ouvrir | sol_geo, cube_geo, ciel_lgt, soleil_lgt, exemple_cam active | Pas d'erreur au Script Editor |
| 34.2 | IPR Arnold par exemple_cam | Flaques qui reflètent le ciel, cube taché avec coulures depuis le haut | Pas de fatal error |
| 34.3 | Wetness : preset Bruine, puis curseur Intensité | L'IPR suit ; un glissé = un Ctrl+Z | |
| 34.4 | Sécher le cube | cube_SH redevient exactement comme avant | |

## 35. Fog Card (10 min) - v0.29

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 35.1 | Fog Card, Textures = ton dossier EasyFogMaya | Galerie des formes mountainFog, « N forme(s) » | Ton ancien réglage est déjà repris |
| 35.2 | Une forme, CRÉER UNE CARTE, IPR Arnold avec un ciel | Nappe éclairée par le ciel, contour qui ondule | Pas de fatal error ; pas d'area light nécessaire |
| 35.3 | Densité, Relief, Vitesse, Bruit en glissant | L'IPR suit ; un glissé = un Ctrl+Z | |
| 35.4 | Décoche Animation, joue la timeline | Nappe figée ; recoche = elle repart | |
| 35.5 | Rendu batch (Render Sequence) de 10 images | La nappe bouge d'une image à l'autre | |
| 35.6 | Dossier vide + Créer des textures de secours, CRÉER | Forme P_brume avec du relief | |
| 35.7 | Exemples > Fog Card | Sous-bois, nappes, camDemo | Atmosphère pas en mur blanc |

## 36. Fog 3D et Brume 3D (15 min) - v0.30

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 36.1 | Exemples > Fog 3D, IPR par fog_cam | Brume entre les sapins, rayons de soleil | Même look que ton fog_procedural.ma |
| 36.2 | Fog 3D : Densité 2, Taille 2, Couverture 0 | L'IPR suit, un glissé = un Ctrl+Z | |
| 36.3 | Timeline 1001 -> 1193 | La brume glisse ; Animation décochée = figée | |
| 36.4 | Sur ta scène : sélection du décor, AJOUTER LE FOG | Le fog couvre la sélection | |
| 36.5 | Labo > Brume 3D > LANCER | Temple dans la nappe, nuage OSL qui tourbillonne | Script Editor : « Nuage : OSL » (sinon repli natif) |
| 36.6 | Fog Card : choisir directement V:/.../textures | Les formes apparaissent | Le parent marche aussi |

## 37. Fog Card : animer d'anciennes cartes (10 min) - v0.31

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 37.1 | Ouvre une vieille scène avec des fog cards posées, Fog Card | Liste remplie, « N carte(s) dans la scène » | Cartes de l'ancien outil reconnues |
| 37.2 | Sélectionne leur GROUPE, ANIMER LES CARTES (0.3 / 0.7) | Toutes animées, vitesses différentes, pas en phase | Un Ctrl+Z = tout annulé |
| 37.3 | Rien de sélectionné, ANIMER LES CARTES | Toute la scène animée | |
| 37.4 | Seed 2, ANIMER | Autre tirage ; seed 1 = le premier revient | |
| 37.5 | Direction → sur une carte, IPR | Le bruit file vers la droite de la carte | Le contour ondule toujours sur place |
| 37.6 | Coche « toutes les cartes de la scène », Vitesse 0.8 | Toutes changent | Décoche = retour à la sélection |
| 37.7 | Un plane à toi + son groupe, Convertir en fog cards | Il devient une nappe animée, garde place et UV | Pas d'ombre portée |
| 37.8 | Rendu batch 10 images | Chaque carte bouge à sa vitesse | |

## 38. Fog 3D / Brume animés, timeline, curseurs (15 min) - v0.32

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 38.1 | Ouvre n'importe quelle fenêtre avec des curseurs | Rainure bien visible, partie remplie en vert, poignée claire | Grisé quand inactif |
| 38.2 | Scène avec 30 fog cards d'avant, scrub la timeline (IPR fermée) | Fluide après ⋯ > Timeline plus fluide | Plus lent avant ? |
| 38.3 | Fog Card : Lumière de la scène 0 puis 2, IPR | Nappe presque éteinte puis bien éclairée par ciel / area | Pas d'erreur sur une vieille carte |
| 38.4 | Rendu batch 5 images de cartes allégées | Même rendu qu'avant | Couleur / contraste pas à zéro |
| 38.5 | Importe ton fog_procedural.ma, sélectionne-le, Reprendre mes fluides | Même mouvement qu'avant, réglable dans la fenêtre | Ctrl+Z rend tes clés |
| 38.6 | Groupe de 2 Fog 3D + Labo Brume 3D, rien de sélectionné, ANIMER LES FOGS | Tout animé, pas en phase | Un Ctrl+Z |
| 38.7 | Fog 3D Direction 90°, timeline | La brume glisse dans un autre sens | |

## 39. Grunge (20 min) - v0.33

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 39.1 | Labo > grunge_couches.py, IPR Arnold | 7 objets vieillis, un par matériau intelligent | Une couche invisible ? ⋯ > Diagnostic, copie-le moi |
| 39.2 | Sélectionne un objet, Shading > Grunge | Ses couches listées, curseurs à leurs valeurs | |
| 39.3 | Bouge Quantité / Taille pendant l'IPR | L'IPR suit, pas de fatal error | Un glissé = un Ctrl+Z |
| 39.4 | Voir le masque, puis le recliquer | Noir et blanc, puis le shader revient | |
| 39.5 | ▲ ▼ sur une couche, puis Retirer | L'ordre change ; le retrait garde les autres | |
| 39.6 | Ton asset texturé : double-clic Métal rouillé, puis ⋯ > Tout retirer | Rouille sur ta texture ; puis ton shader exact | Normal map toujours là |
| 39.7 | Préparer l'asset, rerends | Arêtes plus justes et/ou plus rapide | colorSet jtbGrunge présent |
| 39.8 | Labo > grunge_perf.py | Tableau de 5 temps dans le Script Editor | **Envoie-le à Claude** |

## 40. Asset propre + Scene Doctor sur la sélection (15 min) - v0.34

Prends une scène de décor avec un asset déplacé, tourné et mis à l'échelle DANS un groupe, texturé.

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 40.1 | Note la position de l'asset (Channel Box), sélectionne-le, Asset propre, dossier, EXTRAIRE | Statut vert « 1 asset(s) exporté(s) (...) · original intact (vérifié) » | L'asset n'a PAS bougé, ses noms et ceux des shaders sont les mêmes qu'avant |
| 40.2 | Ouvre le .ma écrit dans une scène vide | Asset posé en 0,0,0, pivot en bas au centre, transforms à zéro, même taille que dans le décor | Rotation annulée (« Remettre droit ») ; pas de groupe vide ; shapes = <objet>Shape |
| 40.3 | Même fichier : Hypershade, rendu | Shaders renommés (_SH, _SG), textures trouvées (chemins absolus) | Pas de shader en double, pas de lambert1 sur l'objet |
| 40.4 | Recommence avec « Copier les textures à côté » sur un asset en UDIM | Dossier textures/ avec toutes les tuiles ; le .ma pointe dessus | Deux textures de même nom ne s'écrasent pas (_2) |
| 40.5 | Sélectionne 3 assets dont un référencé, EXTRAIRE 3 ASSETS | 3 fichiers, le référencé compris | Un asset en échec n'arrête pas les autres (statut orange + Script Editor) |
| 40.6 | Juste après, Ctrl+Z | Rien ne change dans la scène (la copie était déjà partie) | Pas d'objet « _JTBtmp » qui traîne dans l'Outliner |
| 40.7 | Enchaînements > « Asset propre pour export », sélection, LANCER | Même résultat que la fenêtre | Dossier vide dans l'étape = le dernier utilisé dans la fenêtre |
| 40.8 | Scene Doctor : sélectionne un asset, Analyser | Statut « Analyse terminée (sélection : ...) » ; seuls ses problèmes (textures de SES shaders comprises) | Rien de sélectionné = « toute la scène » |
| 40.9 | Puis Checklist > un [Vérifier] du Scene Doctor | Il parle de toute la scène | |
| 40.11 | Asset importé avec namespace (ns:Rock, shaders ns:Rock_MAT), EXTRAIRE | Dans le .ma : Rock_grp, Rock_SH, file1... sans « ns: » | Ta scène garde ses ns: ; un shader RÉFÉRENCÉ garde le sien (message au Script Editor) |
| 40.12 | Export par Asset (l'ancien) : un shader non assigné dans la scène, EXPORTER | Le shader est toujours là après | ⋯ > Optimiser décoché ; un Ctrl+Z défait l'export |
| 40.13 | Barre du haut > Recettes ▾ > « Asset propre pour export », un asset sélectionné | Lancée sans ouvrir de fenêtre, message en haut du viewport | Dossier : le dernier de la fenêtre Asset propre |
| 40.14 | Enchaînements : choisis une recette, « 📌 Épingler dans la barre » | Bouton « ▶ Nom… » dans la barre de la toolbox, tout de suite | Clic droit dessus : retirer / déplacer ; 10 boutons au plus |
| 40.10 | Asset avec skin ou blendshape | Le fichier contient la pose du moment, sans historique | Signale-moi si la pose est fausse |
| 40.15 | Labo : lance un script qui marche, puis un qui plante | Une impulsion verte puis rouge parcourt le fil SCRIPT → SCÈNE | Script Editor : « [Fil animé] … ms / image » : envoie-moi le chiffre ; IPR ouverte, ça ne doit rien ralentir |
| 40.20 | Sans jamais avoir ouvert Asset propre : sélection, Recettes ▾ > Asset propre pour export | Le sélecteur de dossiers s'ouvre (dossier de la scène) ; après le choix, export fait | Relance : plus de question, même dossier ; Annuler = rien d'exporté, message clair |
| 40.21 | Scène jamais sauvée, une recette avec Save +1 (ex. Fin de journée) | « Enregistrer sous » s'ouvre ; après l'enregistrement la recette CONTINUE | Annuler = recette arrêtée, message clair |
| 40.22 | Rien de sélectionné, Recettes ▾ > Publier un asset | Question « ces étapes vont travailler sur TOUTE la scène » | Annuler = rien ne bouge |
| 40.23 | Crash Test sur une scène jamais sauvée : Sauver, puis Annuler dans Enregistrer sous | Rien ne se passe, ta scène est toujours là | |
| 40.24 | Grunge : attrape un curseur, ferme la fenêtre en tenant, puis Ctrl+Z | Le Ctrl+Z défait le réglage normalement | |
| 40.25 | Scène modifiée non sauvée, Labo > grunge_couches (ou grunge_perf) | Question Sauver / Ne pas sauver / Annuler | Annuler : ta scène reste, pas d'erreur rouge |
| 40.26 | Asset propre : exporte un asset, puis réexporte le même (ou un autre de même nom) dans le même dossier | 2e fichier = Nom_2.ma, état « existe : renommé », statut « 1 nom changé » | Le 1er fichier n'a pas changé (date) |
| 40.27 | Double-clic sur le nom de fichier, tape « Caisse bleue », EXTRAIRE | Fichier Caisse_bleue.ma | Champ vidé = nom de l'asset revient |
| 40.28 | Objet dans un groupe tourné, translate VERROUILLÉS, transforms freezés ; bouton Origine | L'objet (pas seulement le pivot) descend : bas de l'objet au sol, pivot pile en 0,0,0 ; verrous remis | Si échec : copie le message jaune (il dit pourquoi) |
| 40.29 | Asset propre sur un asset Sketchfab (X -90) tourné de 30 en Y dans le décor, réglage par défaut | Colonne Rotation « X -90 · Y 30 » ; le fichier rouvert : couché comme à l'import, de face (Y à 0) | Décoche X : le fichier est debout autrement |
| 40.30 | Ouvre la toolbox (barre déjà personnalisée) | « Origine » apparaît après « Piv. bas » | Retire-le (clic droit) puis rouvre : il ne revient pas |
| 40.31 | Sélectionne 3 assets d'une rue, coche « Tout dans un seul fichier », EXTRAIRE | Un fichier (nom du groupe parent) ; rouvert : les 3 à leur place les uns par rapport aux autres, ensemble posé en 0,0,0 | Rue intacte dans ta scène ; « original intact (vérifié) » |
| 40.32 | Grunge : pose Poussière puis Coulures, Retirer la Poussière | Les coulures restent intactes (rendu inchangé) | Statut vert |
| 40.33 | Puis Ctrl+Z (IPR FERMÉE), puis Ctrl+Y | La poussière revient puis repart, la liste des couches suit | Si crash : IPR ouverte ou pas ? envoie le log de crash |
| 40.34 | Grunge > Sali (occlusion) sur un asset | Noir sali dans les recoins, sous les pièces, aux jointures | Portée : plus grande = l'ombre de contact s'étale |
| 40.35 | Grunge > Sali (occlusion) sur un asset TEXTURÉ, IPR | La texture reste visible dans les recoins, assombrie (pas de noir plein) | Couleur… : une teinte brune salit en brun |
| 40.36 | Variations : grand à fond, moyen et petit à 0, puis l'inverse | Grandes plaques, puis grain fin | Aucun noir plein dans les deux cas |
| 40.37 | Exemples > Wetness, IPR | Flaques en relief sur le sol, cube lisse ; eau qui stagne au pied du cube | Force du relief : 0.3 lisible ? trop fort ? |
| 40.38 | Wetness > Voir le masque > Final, puis Couleurs, IPR ouverte | Le masque s'affiche (gris), puis rouge / vert / bleu | Retour aux shaders : rendu exactement comme avant |
| 40.39 | Un asset avec normal map : coche Relief (sélection), puis Sécher | Relief ajouté puis retiré | Après séchage : SA normal map est rebranchée |
| 40.40 | Météo : Rosée, puis Orage | Les curseurs bougent, le bouton reste allumé | Ctrl+Z revient au réglage d'avant |
| 40.41 | Exemples > Grunge : banc d'essai, une station par couche | 9 stations sol + cube, une caméra chacune ; IPR sur cam_04_crasse | Chaque couche visible sur le cube ET la dalle |
| 40.42 | Sélectionne un cube du banc, Grunge : règle sa couche, Retirer, Ctrl+Z | Réglage en direct, retrait, retour | Pas de crash |
| 40.43 | Grunge > ⋯ > Banc d'essai : stations vierges, sur une scène modifiée | Question Sauver / Ne pas sauver / Annuler | Annuler garde ta scène |
| 40.44 | Grunge > ⋯ > Banc d'essai : murs de briques enduits, IPR sur cam_02_mur_enduit_moyen | L'enduit remplit les joints et les briques en retrait, bords nets, briques qui ressortent | Bord de l'enduit en léger relief |
| 40.45 | Sélectionne un mur, Grunge : Enduit, Quantité / Douceur / Variations en direct | Plus / moins d'enduit, bord plus net / fondu | Aucun nœud créé pendant un glissé (Hypershade) |
| 40.46 | Cartes ▾ > Carte N&B sur une couche (n'importe quelle texture noir et blanc) | Le masque est découpé par ta texture | Retirer la carte : retour au procédural |
| 40.47 | ▲ ▼ sur une couche, puis Ctrl+Z, IPR OUVERTE | L'ordre change, l'IPR suit, pas de crash | |
| 40.48 | Scène avec couches Grunge d'AVANT (0.36) : Ajouter une couche | Les anciennes passent en layers RGBA, réglages gardés | Rendu inchangé pour les anciennes |
| 40.49 | Grunge > Rapport… sur un shader | Section compatibilité : attributs aiLayerRgba / aiLayerFloat trouvés | Si « absents » : m'envoyer le rapport |
| 40.50 | Exemples > Grunge : enduit sur tous les types de shader, IPR sur banc_vue_ensemble | 5 murs : albédo, bump, normal map, displacement, normal + displacement ; enduit + crasse sur chacun | Sur les 5, l'enduit est au MÊME endroit (même masque, mêmes UV) |
| 40.51 | IPR sur cam_03_shader_normal, soleil rasant | Briques en relief (normal map) ; SOUS l'enduit, surface lisse ; petit bourrelet au bord de l'enduit | Pas de motif de briques qui « traverse » l'enduit ; si l'enduit paraît noir / faux : m'envoyer une capture (espace de la normale lisse) |
| 40.52 | IPR sur cam_04_shader_displacement puis cam_05 | Les joints et briques en retrait sont REMPLIS par l'enduit en vrai relief | Le relief de l'enduit suit exactement sa couleur (pas de décalage) |
| 40.53 | Sur un mur : ▲ ▼ l'enduit sous la crasse, puis Retirer tout | Normale et displacement suivent ; après retrait, le mur est exactement comme avant | Hypershade : plus aucun nœud _GRG_, displacementShader rebranché sur sa texture |
| 40.54 | Exemples > Grunge : asset poussiéreux et patiné, IPR | 3 dosages Intempéries ; 3 pentes de poussière : dessus seul -> descend sur les côtés | La poussière tombe sur ce qui regarde le ciel (dessus de la boule, du socle, de la caisse penchée) |
| 40.55 | Sur un asset mouillé (Wetness, relief des flaques coché), ajoute une couche Grunge avec relief, puis retire-la | Les flaques gardent leur relief | Sécher ensuite : normale d'origine rebranchée |
| 40.56 | Exemples > Grunge : murs de briques enduits | 3 murs, enduit léger / moyen / fort dans les joints | Question Sauver avant si ta scène est modifiée |
| 40.57 | Asset à plusieurs shaders sur un mesh (dont une vitre « GlassDirty_MAT ») : Intempéries, AJOUTER | Tous les shaders salis SAUF la vitre ; message « Vitres sautées » | Le cadre de fenêtre (WindowFrame) est bien sali |
| 40.58 | Refais AJOUTER sur le même asset | Question Remplacer / Ajouter par-dessus / Annuler ; Remplacer = mêmes couches, pas empilées | Un seul Ctrl+Z revient à avant |

## 41. Rapport Grunge (5 min) - v0.35

| # | Fais | Tu dois voir | Piège à vérifier |
|---|---|---|---|
| 41.1 | Sélectionne un objet avec du grunge, Grunge > Rapport…, écris une note, GÉNÉRER | Le dossier s'ouvre : rapport.md, rapport.json, rendu.png ; un .zip à côté | Le texte est dans le presse-papiers (colle-le ici) |
| 41.2 | Même chose avec « masque de chaque couche » | Un masque_*.png noir et blanc par couche | Le shader revient normal après ; un Ctrl+Z |
| 41.3 | Lance grunge_perf.py puis refais un rapport | Section « Dernier labo de perfs » | |
| 41.4 | Ouvre rapport.md | Aucun chemin complet (seulement des noms de fichiers) | |
| 41.5 | Enchaînements : lance une recette de 4 étapes ou plus | Les bornes s'allument une à une, puis une impulsion parcourt le fil | Une étape en erreur = borne rouge, l'impulsion s'arrête là |
