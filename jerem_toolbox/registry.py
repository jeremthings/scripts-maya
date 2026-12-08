# -*- coding: utf-8 -*-
"""
REGISTRE DES OUTILS - la seule liste a modifier pour ajouter / retirer un outil.

Aucun import Maya ici : ce fichier est aussi lu par dev/gen_docs.py pour
generer docs/TOOLS.md, donc la doc et l'UI disent toujours la meme chose.

Ajouter un outil
----------------
1. Ecrire le module dans jerem_toolbox/tools/<categorie>/<mon_outil>.py
   avec une fonction d'entree (show / run ...).
2. Ajouter un Tool(...) dans TOOLS ci-dessous.
3. (Optionnel) une icone resources/icons/<icon>.png  (dev/gen_icons.py).
4. python dev/gen_docs.py  pour regenerer la doc.
5. Noter le changement dans CHANGELOG.md.

Niveaux (pastille de couleur dans l'UI)
---------------------------------------
    safe   : ne detruit rien (lecture, selection, creation)
    edit   : modifie la scene, annulable (Ctrl+Z)
    danger : supprime / fusionne des noeuds -> sauvegarder avant
"""


class Category(object):
    def __init__(self, id, name, color, icon, tagline):
        self.id = id
        self.name = name
        self.color = color
        self.icon = icon
        self.tagline = tagline


class Tool(object):
    def __init__(self, id, name, category, module, entry, icon,
                 short, when, how, level="edit", notes="", origin="",
                 quick=False, keywords=""):
        self.id = id
        self.name = name
        self.category = category
        self.module = module          # chemin python complet
        self.entry = entry            # fonction appelee au clic
        self.icon = icon
        self.short = short            # 1 ligne : ce que ca fait
        self.when = when              # quand l'utiliser (langage artiste)
        self.how = how                # comment, etape par etape
        self.level = level            # safe | edit | danger
        self.notes = notes            # pieges / limites
        self.origin = origin          # scripts d'origine (tracabilite)
        self.quick = quick            # bouton dans la barre d'actions rapides
        self.keywords = keywords      # mots en plus pour la recherche

    @property
    def dotted(self):
        return "{}.{}".format(self.module, self.entry)


T = "jerem_toolbox.tools."

CATEGORIES = [
    Category("scene", u"Scène & Clean", "#4FC1A6", "cat_scene",
             u"Diagnostiquer et nettoyer une scène, renommer proprement."),
    Category("setdress", u"Set Dress", "#E5A54B", "cat_setdress",
             u"Ranger, grouper, poser, disperser et aligner les assets."),
    Category("shading", u"Shading", "#C678DD", "cat_shading",
             u"Reconstruire les shaders Arnold, contrôler textures et colorspaces."),
    Category("modeling", u"Modeling & UV", "#98C379", "cat_modeling",
             u"Redresser les UV, boucher les trous, chasser les n-gons."),
    Category("lighting", u"Lighting", "#E5C07B", "cat_lighting",
             u"Poser, disperser et régler les lights rapidement."),
    Category("pipeline", u"Pipeline", "#61AFEF", "cat_pipeline",
             u"Sauver, exporter, organiser, checklists de livraison."),
    Category("labo", u"Labo 🧪", "#C3A6FF", "cat_labo",
             u"Tes scripts à l'essai, et le banc d'essai de la toolbox (Crash Test)."),
]

TOOLS = [
    # ===================================================================== SCENE
    Tool("health", "Santé", "scene",
         T + "scene.health", "show", "health",
         short=u"Est-ce que ma scène est propre ? Verdict en quelques secondes, Voir / Corriger sur chaque "
               u"problème, puis Scene Doctor, Model Check ou Checklists pour aller plus loin.",
         when=u"Dès que la pastille en haut de la toolbox n'est pas verte ; avant de sauver une version, "
              u"d'envoyer une scène ou de livrer.",
         how=u"1. Clique la pastille Santé (en haut à droite de la toolbox) ou cette carte.\n"
             u"2. Le verdict et les problèmes s'affichent tout de suite, les erreurs en haut.\n"
             u"3. [Voir] sélectionne, [Corriger] répare (un Ctrl+Z), [→ outil] ouvre l'outil qui règle ça. "
             u"[Corriger le sûr] fait tout le sûr d'un coup.\n"
             u"4. ALLER PLUS LOIN : Toute la scène (Scene Doctor), Le modèle (Model Check), Avant livraison "
             u"(Checklists).",
         level="safe",
         notes=u"La pastille se recalcule toute seule à l'ouverture, la sauvegarde et une nouvelle scène, "
               u"sur 8 contrôles rapides seulement, avec un plafond d'une seconde : sur une scène lourde, "
               u"ce qui n'a pas eu le temps est marqué « non vérifié » au lieu de geler Maya. "
               u"Désactivable : Paramètres > Interface > Pastille Santé automatique. Tout reste sur ton poste.",
         origin=u"Nouvel outil (feuille de route UX, phase 2) : réutilise les contrôles de Scene Doctor",
         keywords="sante health propre verdict pastille scene doctor model check checklist livraison verifier"),
    Tool("scene_doctor", "Scene Doctor", "scene",
         T + "scene.scene_doctor", "show", "scene_doctor",
         short=u"Scanne la scène, liste les problèmes et les répare en un clic.",
         when=u"À l'ouverture d'une scène reçue, après un import FBX/ABC, et "
              u"TOUJOURS avant une livraison ou un envoi en rendu.",
         how=u"1. La fenêtre analyse la scène à l'ouverture ([Analyser] pour relancer) : "
             u"chaque contrôle affiche OK ou son nombre de problèmes (orange = à voir, "
             u"rouge = à corriger).\n"
             u"2. Clique une ligne pour lire l'explication et la liste des objets, "
             u"[Sélectionner] pour les retrouver dans Maya.\n"
             u"3. Coche ce que tu veux réparer puis [Réparer les cochés], "
             u"ou [Tout réparer (sûr)] pour les corrections sans risque.",
         level="edit",
         notes=u"Les contrôles 'rapport' (objets sans shader, scale négatif, objets cachés, "
               u"textures manquantes...) ne modifient rien : ils te montrent où regarder. "
               u"Option : limiter l'analyse à la sélection.",
         origin=u"scene_cleanup.py, bandeau 'Bye Bye les NODES / pasted__ / OPTI', "
                u"remove_doubles.py, fix_shape_names.py, nettoyage du KB3D builder",
         quick=True, keywords="clean nettoyer unknown pasted namespace vide history"),
    Tool("renamer", "Renamer", "scene",
         T + "scene.renamer", "show", "renamer",
         short=u"Renommer en lot avec aperçu : préfixe, suffixe, chercher/remplacer, "
               u"numérotation, nettoyage des noms FBX.",
         when=u"Après un import (pasted__, FBXASC, Barrel1, Barrel2...), ou pour "
              u"mettre un set aux conventions avant livraison.",
         how=u"1. Sélectionne les objets (rien = toute la scène pour le nettoyage).\n"
             u"2. Remplis les champs : l'aperçu montre AVANT -> APRÈS en direct.\n"
             u"3. [Appliquer]. Un seul Ctrl+Z annule tout.",
         level="edit",
         notes=u"Les noeuds référencés et les noeuds par défaut de Maya ne sont jamais touchés.",
         origin=u"prefix_suffix.py, remove_doubles.py, fix_shape_names.py, nettoyage FBXASC du BMS builder",
         keywords="rename prefix suffix numero shape fbxasc pasted"),
    Tool("quick_sets", "Quick Sets", "scene",
         T + "scene.quick_sets", "show", "quick_sets",
         short=u"Sélections mémorisées (objets ou faces) rappelées en un clic : barre SETS toujours visible.",
         when=u"Dès que tu resélectionnes souvent les mêmes choses : les vitres d'une façade, les faces d'un "
              u"matériau, les props d'une zone, les lights d'une ambiance.",
         how=u"1. Sélectionne (objets, groupes ou faces), clic sur [+] dans la barre SETS de la toolbox.\n"
             u"2. Clic sur une pastille = sélection ; Shift = ajouter ; Ctrl = retirer ; double-clic = renommer.\n"
             u"3. Alt+clic = la sélection REJOINT le set ; clic molette = supprime le set (Ctrl+Z le ramène).\n"
             u"4. Clic droit : retirer la sélection, couleur, isoler, cacher, supprimer. Clic droit sur [+] : "
             u"prendre tes sets Maya existants.\n"
             u"Cette fenêtre : tous les sets en grand, avec un filtre.",
         level="safe",
         notes=u"Ce sont de vrais sets Maya (Outliner), sauvés dans la scène. Supprimer un set ne supprime "
               u"jamais son contenu. Raccourcis clavier : jerem_toolbox.run_set(1) sélectionne le 1er set.",
         origin=u"Demande Jérémie (v0.12)",
         keywords="set sets selection memoriser quick select faces rappel isoler sets rapides"),
    Tool("scene_setup", "Scene Setup", "scene",
         T + "scene.scene_setup", "show", "scene_setup",
         short=u"Crée la hiérarchie de groupes standard (presets JSON éditables).",
         when=u"Au tout début d'une scène, ou pour ranger une scène reçue en vrac.",
         how=u"Choisis un preset (Shot VFX, ToDelete, Set Dress...) puis [Créer]. "
             u"Les groupes déjà présents sont gardés. [Éditer les presets] ouvre "
             u"le dossier des JSON pour créer les tiens.",
         level="safe",
         origin=u"workflow/scene_setup.py + scene_setup.json, ToDeleteGrp (hello3)",
         keywords="hierarchie groupes outliner todelete"),

    # ===================================================================== SET DRESS
    Tool("setdress_organizer", "SetDress Organizer", "setdress",
         T + "setdress.setdress_organizer", "show", "setdress_organizer",
         short=u"Range un set automatiquement : groupes vides, historique, noms, "
               u"hiérarchie, meshes isolés, tri. Onglet Lighting pour les lights.",
         when=u"Quand un set dress est fini mais en vrac dans l'outliner, avant "
              u"de le livrer au lighting ou de le publier.",
         how=u"1. Sélectionne le groupe du set (la 'cible', jamais renommée).\n"
             u"2. Onglet SetDress > [AUTO : Analyser, Renommer & Organiser].\n"
             u"3. Les actions manuelles permettent de regrouper par famille, "
             u"renuméroter 01, 02... sans trous.\n"
             u"4. Onglet Lighting > [AUTO LIGHTING] renomme et trie les lights.",
         level="danger",
         notes=u"Supprime les groupes vides et l'historique : sauvegarde avant. "
               u"Coche 'Verrouiller la cible' pour travailler dans un groupe précis.",
         origin=u"SetDress & Lighting Toolbox v2.3 (hello3)",
         keywords="ranger organiser outliner hierarchie tri renommer lights"),
    Tool("group_per_asset", "Group per Asset", "setdress",
         T + "setdress.group_per_asset", "show", "group_per_asset",
         short=u"Met chaque mesh dans son propre groupe <nom>_grp, le tout sous une racine.",
         when=u"Après l'import d'un kit FBX où tous les meshes arrivent à plat.",
         how=u"Lance l'outil, donne le nom du groupe racine (mémorisé), valide. "
             u"Relançable sans risque : ce qui est déjà rangé n'est pas touché.",
         level="edit",
         notes=u"Ne touche jamais aux shaders ni aux assignations par face : DAG seulement.",
         origin=u"maya_group_assets 1.0 (hello2)",
         keywords="grouper grp racine kit import"),
    Tool("transform_tools", "Transform Tools", "setdress",
         T + "setdress.transform_tools", "show", "transform_tools",
         short=u"Pivots, freeze, lock, random T/R/S, offset, poser au sol / sur une "
               u"surface, instances, sélection par nom ou par shader.",
         when=u"En permanence pendant le set dress : c'est la boîte à gestes rapides.",
         how=u"Chaque onglet = une famille de gestes. Sélectionne, clique. "
             u"Les randoms ont une graine (seed) : même seed = même résultat.",
         level="edit",
         origin=u"pivots/*, lock/unlock, ungroup, scatter_randomize, batch_offset, "
                u"match_transform, to_instances, select_by_meshname, select_by_shader, "
                u"Snap to Surface (hello3)",
         quick=False,
         keywords="pivot freeze lock random scale rotate snap sol surface instance offset select"),
    Tool("asset_layout", "Asset Layout", "setdress",
         T + "setdress.asset_layout", "show", "asset_layout",
         short=u"Aligne les assets en ligne pour les reviewer un par un, puis restaure.",
         when=u"Pour vérifier un kit (shaders, noms, échelle) asset par asset, "
              u"ou préparer une planche de présentation.",
         how=u"Sélectionne plusieurs groupes (ou UN groupe = ses enfants). "
             u"[Aligner] les pose bord à bord. [<] [>] cadre l'asset précédent / suivant. "
             u"[Restaurer] remet tout à sa place d'origine.",
         level="edit",
         origin=u"Maya Prep -> Asset Layout v1.0 (hello3)",
         keywords="review aligner planche layout kit"),
    Tool("color_tags", "Color Tags", "setdress",
         T + "setdress.color_tags", "show", "color_tags",
         short=u"Colore objets et groupes (viewport + outliner) pour s'y retrouver.",
         when=u"Pour repérer visuellement des familles d'assets, ce qui est à "
              u"refaire, ce qui est validé.",
         how=u"Sélectionne, clique une couleur de la palette. [Random] = une couleur "
             u"par objet. [Reset] enlève les couleurs.",
         level="safe",
         origin=u"Group Color (hello3)",
         keywords="couleur outliner wireframe palette"),

    # ===================================================================== SHADING
    Tool("texture_builder", "Arnold Texture Builder", "shading",
         T + "shading.texture_builder", "launch", "texture_builder",
         short=u"Construit un aiStandardSurface par jeu de textures d'un dossier, "
               u"avec colorspaces justes et correcteurs exposés.",
         when=u"Quand tu as un dossier de textures (Substance, kit acheté, "
              u"Megascans...) et une scène avec des matériaux FBX à remplacer.",
         how=u"1. Choisis le dossier de textures.\n"
             u"2. La fenêtre liste chaque matériau trouvé, avec ses maps et son état "
             u"(couleur = verre, émissif, coulures...).\n"
             u"3. Choisis le colorspace des maps couleur (sRGB / ACEScg) et le mode "
             u"(mettre à jour / recréer / ignorer).\n"
             u"4. [Construire] : basecolor -> aiColorCorrect, roughness/metal -> aiRange, "
             u"normal -> aiNormalMap, verre et émissifs gérés.",
         level="edit",
         notes=u"Les maps couleur sont en sRGB (ou ACEScg), tout le reste en Raw. "
               u"Peut aussi générer les .tx (maketx de MtoA).",
         origin=u"KB3D -> Arnold Shader Builder v1.4 (hello2) ; remplace les "
                u"'Substance Painter -> Arnold' v1 à FINAL (hello1), mega2mat, connect_textures",
         keywords="shader arnold aistandardsurface textures substance megascans colorspace udim"),
    Tool("breakup_edges", "Breakup Edges", "shading",
         T + "shading.breakup_edges", "show", "breakup_edges",
         short=u"Usure d'arêtes procédurale (courbure + bruit + bump + arêtes arrondies) ajoutée à un shader, "
               u"qu'il existe déjà ou non.",
         when=u"Un asset trop propre : arêtes parfaites, sans éclats ni usure, sans repasser par Substance.",
         how=u"1. Sélectionne des objets, des faces ou des shaders (Hypershade).\n"
             u"2. Choisis Léger / Moyen / Abîmé, ajuste les curseurs.\n"
             u"3. [AJOUTER LE BREAKUP]. Ensuite, sélectionner l'objet suffit : les curseurs règlent en direct.\n"
             u"[Retirer] remet la normale d'origine.\n"
             u"Pour baisser tout l'effet d'un coup : coche « Mix » et descends le curseur (0 = plus d'effet). "
             u"Le preset du mesh sélectionné est surligné.\n"
             u"L'usure ne se voit PAS dans le viewport : [Voir en IPR]. [Voir le masque] : le mesh rend le masque "
             u"en noir et blanc (blanc = usé), reclique pour revenir.",
         level="edit",
         notes=u"🧪 Arnold uniquement (aiCurvature, aiNoise, aiRoundCorners). Ta normal map ou ton bump déjà "
               u"branché est gardé sous le breakup. Objet sans shader (lambert1) : un aiStandardSurface est "
               u"créé et nommé selon la nomenclature (option dans ⋯). Un clic = un Ctrl+Z. Bruits en espace "
               u"monde : la taille des éclats est en cm. Un glissé de curseur = un Ctrl+Z ; un curseur ne change que "
               u"son réglage sur chaque shader sélectionné.",
         origin=u"Décortiqué du breakup_edges.ma de Jérémie (v0.25)",
         keywords="breakup edges usure arete eclat curvature courbure bump noise bruit round corners abime wear"),
    Tool("assign_by_name", "Smart Assign", "shading",
         T + "shading.assign_by_name", "show", "assign_by_name",
         short=u"Assigne les shaders tout seul : par nom de mesh (Facade_MAT -> Facade_MESH) "
               u"ou un shader par tuile UDIM, avec les bons colorspaces.",
         when=u"Juste après l'Arnold Texture Builder, quand les assignations ont sauté après un "
              u"import, ou quand chaque tuile UDIM d'un modèle doit avoir SON shader.",
         how=u"Onglet « Par nom de mesh » :\n"
             u"1. [Analyser] : le tableau liste chaque shader et les meshes du même nom "
             u"(<nom>, <nom>_MESH, _mesh, _GEO, _geo, _msh).\n"
             u"2. Vérifie la colonne État, puis [ASSIGNER].\n"
             u"Onglet « Par tuile UDIM » :\n"
             u"1. Choisis le dossier des textures (Nom_BaseColor.1001.png...) : les tuiles s'affichent.\n"
             u"2. Sélectionne le mesh, [ASSIGNER PAR TUILE] : un aiStandardSurface par tuile, "
             u"assigné aux faces dont les UV tombent dans la tuile.\n"
             u"3. [Remettre les shaders d'avant]. Un seul Ctrl+Z dans tous les cas.",
         level="edit",
         notes=u"Par nom : le nom de base du shader ignore namespace et suffixes _MAT, _SH, _SG, "
               u"_mtl, _shader. UDIM : BaseColor / Emissive en sRGB, Roughness / Metal / Normal / "
               u"Opacity en Raw (noms lus dans la config OCIO), normal via aiNormalMap. Une tuile "
               u"utilisée par des faces mais sans texture est signalée et laissée telle quelle.",
         origin=u"Assignation par nom des builders 'Substance Painter -> Arnold' (hello.txt) ; "
                u"mode UDIM = demande 'UDIM Texture Assigner' (upgrade, pas un outil de plus)",
         keywords="assigner assign shader mesh nom substance udim tuile tile smart"),
    Tool("assign_plus", "Assign+", "shading",
         T + "shading.assign_plus", "show", "assign_plus",
         short=u"LA porte pour mettre un shader : la sélection QUOI QU'IL ARRIVE (répare « Connection "
               u"not made »), par nom / UDIM (Smart Assign), ou depuis ta Bibliothèque.",
         when=u"Chaque fois que tu assignes un shader à la main, et surtout quand Maya refuse "
              u"(« Connection not made », mesh qui reste gris après un combine / duplicate / import).",
         how=u"1. Hypershade : sélectionne le shader, le shading group ou juste les TEXTURES.\n"
             u"2. Viewport / Outliner : ajoute (Shift) les objets, groupes ou faces.\n"
             u"3. [ASSIGNER (FORCÉ)]. Textures seules = un aiStandardSurface créé et branché.\n"
             u"Sans fenêtre : Plus > Assign+ (ou un raccourci clavier : clic droit sur la carte).\n"
             u"Onglets : « Par nom / UDIM » = Smart Assign, « Bibliothèque » = Shader Library "
             u"(la fenêtre se souvient du dernier onglet). Réglages et réparations : menu ⋯.",
         level="edit",
         notes=u"Si Maya refuse : déverrouillage, coupure des connexions de shading fantômes / emmêlées "
               u"(instObjGroups), passage par lambert1, puis la cible. Refuse proprement un SG de dôme / "
               u"de light et un objet référencé (à corriger dans le fichier source). Un seul Ctrl+Z. "
               u"Smart Assign et Shader Library utilisent le même moteur.",
         origin=u"Demande Jérémie (v0.10) ; nectar de Connect_textures (entonnoir P2 « Brancher la sélection »)",
         keywords="assign assigner shader force connection not made instobjgroups texture hypershade "
                  "brancher material sg lambert"),
    Tool("material_unifier", "Material Unifier", "shading",
         T + "shading.material_unifier", "main", "material_unifier",
         short=u"Nettoie les matériaux après un import FBX : noms canoniques, fusion "
               u"des doublons (Wood1, Wood2... -> Wood), puis construction Arnold.",
         when=u"Après un import FBX qui a dupliqué les matériaux "
              u"(lambert12, Metal_panel3, FBXASC045...).",
         how=u"1. Onglet NETTOYAGE : chaque ligne propose un nom propre (modifiable, "
             u"[alt] fait défiler les autres candidats). Deux lignes au même nom "
             u"seront fusionnées.\n"
             u"2. [Appliquer] : un matériau + un SG par nom, faces réassignées.\n"
             u"3. Onglet CONSTRUCTION (optionnel) : shaders Arnold depuis un dossier "
             u"parent de textures (sous-dossiers UVmapping / Triplanar / Baked / Mask).",
         level="danger",
         notes=u"Fusionne et supprime des matériaux : sauvegarde avant. Un seul Ctrl+Z pour tout le nettoyage.",
         origin=u"BMS -> Maya Shader Builder v1.4 (hello2)",
         keywords="fbx doublons materiaux fusion merge unify nettoyage"),
    Tool("texture_manager", "Texture & Colorspace Manager", "shading",
         T + "shading.texture_manager", "show", "texture_manager",
         short=u"Tableau de tous les file nodes : chemin, fichier manquant, colorspace, "
               u"UDIM, filtre. Correction en lot + repath.",
         when=u"Avant un rendu, après un déplacement de textures, ou quand le "
              u"rendu a des couleurs délavées / trop contrastées (mauvais colorspace).",
         how=u"1. [Rafraîchir] : une ligne par texture (rouge = fichier introuvable, "
             u"orange = colorspace suspect).\n"
             u"2. [Colorspace AUTO] : couleur -> sRGB/ACEScg, données -> Raw "
             u"(d'après le nom du fichier).\n"
             u"3. Repath : remplace une partie du chemin sur la sélection.\n"
             u"4. Boutons UDIM / filtre / Alpha is Luminance sur les lignes cochées.",
         level="edit",
         origin=u"colorspace_batch.py, colorspace_wish.py, setup_filenodes.py, "
                u"set_udim.py, convert_paths.py",
         quick=False,
         keywords="colorspace srgb raw acescg repath chemin manquant udim file node"),
    Tool("roughness_gamma", "Roughness Gamma", "shading",
         T + "shading.roughness_gamma", "launch", "roughness_gamma",
         short=u"Monte / baisse la roughness des shaders sélectionnés en un clic "
               u"(gamma de l'aiColorCorrect).",
         when=u"En lookdev, quand tout est trop brillant ou trop mat.",
         how=u"Sélectionne des meshes ou des groupes. Slider = gamma absolu, "
             u"[x1.25] [/1.25] = relatif (garde les écarts entre shaders), [Reset 1.0].",
         level="edit",
         notes=u"Gamma > 1 = plus rough. Ne crée ni ne supprime rien.",
         origin=u"Maya Prep -> Roughness Gamma v1.0 (hello3)",
         keywords="roughness gamma lookdev brillant mat"),
    Tool("shader_preview", "Shader Split Preview", "shading",
         T + "shading.shader_preview", "launch", "shader_preview",
         short=u"Couleur aléatoire par shading group pour voir le découpage des "
               u"matériaux, puis restauration exacte.",
         when=u"Pour vérifier qu'un asset a le bon découpage de matériaux avant "
              u"de construire les shaders.",
         how=u"Sélectionne l'asset (ou rien = toute la scène), lance. "
             u"[Restaurer] remet les shaders d'origine.",
         level="safe",
         notes=u"Ne touche ni aux noms ni aux assignations : branche juste un lambert temporaire.",
         origin=u"bms_random_sg_colors v1.0 (hello2)",
         keywords="random couleur sg shading group preview decoupage"),
    Tool("wetness", "Wetness (pluie & coulures)", "shading",
         T + "shading.wetness", "show", "wetness",
         short=u"Pluie automatique sur les shaders d'un asset : taches d'humidité façon "
               u"marbre, flaques au sol, coulures depuis le haut des objets. 100 % noeuds "
               u"natifs, réversible.",
         when=u"Plan de pluie, façades qui ont pris l'eau, coulures sous les corniches et "
              u"fenêtres, sol mouillé après l'averse, look 'nuit humide'.",
         how=u"1. Sélectionne l'asset (ou le set entier) et choisis d'où partent les "
             u"coulures (haut de chaque élément sélectionné, ou de chaque mesh).\n"
             u"2. Optionnel : une texture de coulures (noir = mouillé) à la place du bruit.\n"
             u"3. [Mouiller la sélection] : chaque aiStandardSurface reçoit la couche mouillée "
             u"(couleur assombrie, roughness d'eau, coat), pilotée par un masque commun.\n"
             u"4. Règle en direct : taches, flaques, coulures (longueur, densité, largeur, grain).\n"
             u"5. [Voir le masque] Final / Taches / Flaques / Coulures dans l'IPR, puis "
             u"[Retour shaders]. [Sécher] remet tout exactement comme avant.",
         level="edit",
         notes=u"Les coulures lisent la hauteur de chaque objet (attributs mtoa_constant_jtbTop "
               u"/ jtbHeight posés sur les shapes) : si tu déplaces un objet, clique "
               u"[Coulures : recalculer les sommets]. Taches et flaques sont en espace monde, "
               u"continues d'un asset à l'autre. Un shader qui utilise déjà le coat garde son coat.",
         origin=u"Nouvel outil (demande Jérémie), aperçu du masque : dev/preview_wetness.py",
         keywords="pluie rain wet mouille flaque puddle humide eau coulure leak drip streak taches"),
    Tool("grunge", "Grunge (usure en 2 clics)", "shading",
         "jerem_grunge.fenetre", "show", "grunge",
         short=u"Rouille, saleté, poussière, mousse, coulures, arêtes usées : posées PAR-DESSUS les "
               u"textures d'un asset en deux clics, réglables couche par couche, retirables.",
         when=u"Un asset texturé trop propre : métal qui a vécu, béton sale, bois abîmé.",
         how=u"1. Sélectionne l'asset (objets, faces ou shaders aiStandardSurface).\n"
             u"2. Choisis une vignette : un matériau intelligent (plusieurs couches) ou une couche seule ; "
             u"dosage Léger / Moyen / Abîmé.\n"
             u"3. [AJOUTER SUR LA SÉLECTION] (ou double-clic sur la vignette).\n"
             u"4. Dans « Couches du shader », choisis une couche : quantité, taille, douceur, portée, "
             u"relief, couleur. [Voir le masque] montre où elle est dans l'IPR.\n"
             u"5. Optionnel : [Préparer l'asset] calcule une fois arêtes / haut / bas de chaque pièce "
             u"(colorSet) : rendu plus rapide et plus juste sur un maillage dense.",
         level="edit",
         notes=u"Rien n'est remplacé : chaque couche se mélange à la texture d'origine, la normal map "
               u"reste dessous ; [Retirer] et ⋯ > Tout retirer remettent le shader exactement comme "
               u"avant. Un seul shader, un seul BSDF (rapide). 7 couches au plus par shader. Un shader "
               u"partagé par plusieurs objets les change tous (prévenu). Outil à côté de la toolbox "
               u"(paquet jerem_grunge), 🧪 : à valider dans Maya.",
         origin=u"Nouvel outil (demande Jérémie) inspiré du principe de Damage Control (add-on Blender) : "
                u"techniques réécrites pour Arnold, aucun fichier ni valeur repris. Règles : docs/GRUNGE.md",
         keywords="grunge rouille rust sale dirt poussiere dust mousse moss coulure leak usure wear edge "
                  "damage control smart material vieillir abime weathering"),
    Tool("shader_library", "Shader Library", "shading",
         T + "shading.shader_library", "show", "shader_library",
         short=u"Ta bibliothèque de shaders préférés : enregistrer, ranger par catégorie, "
               u"importer (et assigner) en un clic, avec vignette et description.",
         when=u"Quand un shader est réussi : enregistre-le. Quand tu attaques un asset : "
              u"pars d'un shader de la bibliothèque plutôt que de zéro.",
         how=u"1. Enregistrer : sélectionne le shader (ou un objet qui le porte) > "
             u"[Enregistrer la sélection...] > nom, catégorie, description, tags.\n"
             u"2. Importer : choisis dans la liste (recherche par nom / tag) > [Importer] ou "
             u"[Importer + assigner à la sélection]. Double-clic = importer.\n"
             u"3. Textures introuvables : [Dossier de textures...] une fois, elles seront "
             u"cherchées là.",
         level="edit",
         notes=u"Chaque fichier est NETTOYÉ (enregistrement et import) : un shader importé ne "
               u"peut jamais changer la résolution, l'OCIO ou les AOV de ta scène, ni réclamer "
               u"des plugins d'autres studios. Colorspaces adaptés à la config de la scène. "
               u"Dossier par défaut : shader_library/ du dépôt (modifiable).",
         origin=u"Nouvel outil (demande Jérémie) ; 5 shaders fournis (verres, métal packé, roche)",
         keywords="shader library bibliotheque save load enregistrer importer preset verre metal roche"),
    Tool("uv_tools", "UV Straighten", "modeling",
         T + "modeling.uv_tools", "show", "uv_tools",
         short=u"Redresse les îles UV en un clic (bandes droites, courbes, en arc), range, trie, "
               u"tourne, vérifie au damier et transfère les UV.",
         when=u"Bandes de corniches, trottoirs, câbles, ourlets, tuyaux qui arrivent tordus dans "
              u"l'UV Editor ; avant de texturer ; pour vérifier l'étirement.",
         how=u"1. Sélectionne un mesh (ou des faces / UV), choisis Horizontal ou Vertical.\n"
             u"2. [REDRESSER LES UV] : l'outil trouve le grand côté de chaque île et la redresse.\n"
             u"3. Une île particulière : sélectionne UNE rangée d'arêtes > [Redresser la rangée].\n"
             u"4. [Ranger (0-1)], [Aligner en ligne], [Tourner 90° / 180°].\n"
             u"5. Damier : 8 motifs, [Suivant] pour en changer, [Retirer] remet les shaders.\n"
             u"6. Transfert : objet pilote en premier, puis les cibles.",
         level="edit",
         notes=u"Le redressement utilise Straighten Shell de Maya ; une île sans coins (disque, "
               u"anneau fermé) est ignorée et comptée dans le message. Le damier mémorise les "
               u"shaders d'origine (par face comprise) pour les remettre à l'identique.",
         origin=u"Nouvel outil (fonctions inspirées de 'Straight UVs Maya', code original)",
         keywords="uv straighten redresser shell ile layout arrange sort damier checker transfer"),
    Tool("ngon_fixer", "NGon Fixer", "modeling",
         T + "modeling.ngon_fixer", "show", "ngon_fixer",
         short=u"Trouve les faces de 5 côtés et plus et les convertit en quads, en un clic.",
         when=u"Modèle importé (CAD, Sketchfab, booléens), avant un smooth, un export pour "
              u"le jeu ou un rendu en subdivision ; quand Scene Doctor signale des n-gons.",
         how=u"1. Sélectionne un ou plusieurs objets (ou un groupe).\n"
             u"2. [1. TROUVER LES N-GONS] les sélectionne : regarde-les.\n"
             u"3. [2. CONVERTIR EN QUADS]. Les compteurs disent ce qui a été fait.\n"
             u"Les quads du centre ne suivent pas le flux ? Ctrl+Z, coche « Tourner le motif », relance.",
         level="edit",
         notes=u"Formes rondes (capuchons, couvercles) : sommet central posé sur la courbure + "
               u"quads autour (nombre de côtés impair = 1 triangle). Formes creuses (L, T, U, "
               u"étoile) : triangulées puis regroupées en quads. UV, shaders par face et arêtes "
               u"dures sont gardés. Un seul Ctrl+Z.",
         origin=u"Nouvel outil (demande 'NGon Fixer'), code original",
         keywords="ngon n-gon quad topologie retopo faces cotes convertir"),
    Tool("grid_fill", "Grid Fill", "modeling",
         T + "modeling.grid_fill", "show", "grid_fill",
         short=u"Bouche un trou avec une grille de quads propre, aperçu en direct.",
         when=u"Trou laissé par une suppression de faces, bout de tuyau ou de cylindre à fermer, "
              u"capuchon propre à la place d'un Fill Hole en n-gon.",
         how=u"1. Mode Edge : sélectionne UNE arête du bord du trou.\n"
             u"2. [AUTO FILL] (ou Quad / Triangle) : le trou se remplit.\n"
             u"3. Règle Segments, Rotation, Offset, Relax : l'aperçu se met à jour.\n"
             u"4. [VALIDER (MERGE VERTEX)].",
         level="edit",
         notes=u"Chaque réglage refait le remplissage en annulant SEULEMENT le précédent "
               u"remplissage de l'outil : si tu as touché à la scène entre-temps, l'aperçu "
               u"s'arrête au lieu d'annuler ton geste. Segments = anneaux de quads autour du centre.",
         origin=u"Nouvel outil (demande 'Grid Fill'), code original",
         keywords="grid fill trou hole boucher fermer capuchon cap quad"),
    Tool("brick_wall", "Brick Wall", "modeling",
         T + "modeling.brick_wall", "show", "brick_wall",
         short=u"N'importe quel objet ou face -> mur de briques réaliste (appareils anglais, flamand...), "
               u"usure, mortier, export des points pour Houdini.",
         when=u"Façades, murets, cheminées, pignons, sols pavés : dès qu'un blocking doit devenir de la "
              u"vraie maçonnerie, ou pour préparer un mur à casser / détailler dans Houdini.",
         how=u"1. Sélectionne des objets (boîte = mur plein, 2 parements si épais) ou des FACES "
             u"(briques posées 4 mm devant la face, rangs taillés au contour : pignon, tour de fenêtre ; "
             u"l'objet reste visible et sert de mortier).\n"
             u"2. Choisis la brique (FR, UK, US, romaine, pavé, parpaing ou sur mesure) et l'appareil.\n"
             u"3. Usure : un curseur pour tailles, angles et saillies irréguliers. Abîmées : briques "
             u"marquées pour Houdini. [CONSTRUIRE LE MUR] (un Ctrl+Z, reconstruire remplace).\n"
             u"4. Mur sélectionné + [🎲 Nouveau tirage] : autre disposition, mêmes réglages.\n"
             u"5. Tes briques sculptées : sélectionne-les, [Mes briques sculptées = la sélection], puis "
             u"construis (instances au hasard, retournées à 180°).\n"
             u"6. Houdini : [Exporter pour Houdini...] (.json) + [Copier le code Houdini] (Python SOP). "
             u"Recette complète : docs/HOUDINI_BRIQUES.md.",
         level="edit",
         notes=u"Un seul mesh de blocs (rapide), UV décalés par brique, color set « brickData » "
               u"(R teinte, G variante, B abîmée) pour un aiUserDataColor. Un objet source est caché, jamais "
               u"supprimée ; avec des faces, l'objet reste visible. Mur géant (> 150 000 briques) : "
               u"confirmation avant de construire. Coins harpés tout seuls (un rang sur deux, un mur passe devant l'autre), même sur un pignon. Groupe sélectionné = chaque objet du groupe ; façade en plusieurs faces du même plan = un seul calepinage ; mur tourné puis freezé = orientation retrouvée.",
         origin=u"Nouvel outil (demande « mur de briques », idée de variantes retournées tirée d'un script "
                u"partagé, code entièrement réécrit)",
         keywords="brique mur maconnerie facade appareil pave parpaing houdini"),
    Tool("model_check", "Model Check", "modeling",
         T + "modeling.model_check", "show", "model_check",
         short=u"Sanity check d'un modèle : 39 contrôles (scène, noms, transforms, topologie, UV). "
               u"Un verdict, seulement les problèmes, Voir / Corriger sur chaque ligne.",
         when=u"Avant de livrer ou publier un asset, après un import, après une retopo ; quand "
              u"un rendu, un smooth ou un export fait n'importe quoi sur un objet.",
         how=u"1. Sélectionne l'asset (ou rien = toute la scène).\n"
             u"2. [VÉRIFIER]. Le verdict dit tout de suite si c'est propre.\n"
             u"3. Seuls les problèmes s'affichent, les erreurs en haut : [Voir] sélectionne les "
             u"objets / faces / arêtes en cause, [Corriger] répare (un Ctrl+Z), [→ outil] ouvre "
             u"l'outil qui règle ça.\n"
             u"4. [Corriger le sûr] : tout ce qui ne change rien de visible (nodes inconnus, shapes "
             u"orphelines, noms de shapes, groupes vides), en un seul Ctrl+Z.",
         level="safe",
         notes=u"Ne modifie rien tant que tu ne cliques pas sur Corriger. Profil « Sanity check "
               u"complet » par défaut (tout sauf le chevauchement d'UV, lent) ; autres profils : "
               u"Asset set dress, Livraison modeling, Temps réel, Essentiel. Menu ⋯ : régler les "
               u"contrôles (cases, gravités), sauver ton profil (JSON), rapport JSON. Scene Doctor = "
               u"santé de la SCÈNE ; Model Check = qualité du MODÈLE.",
         origin=u"modelChecker de Jakob Kousholt (MIT, docs/THIRD_PARTY.md) : liste de contrôles ; "
                u"contrôles de scène inspirés du script « Check Asset » apporté par Jérémie (idées "
                u"seulement, aucun code repris) ; moteur, profils, réparations et interface réécrits",
         keywords="model checker qc quality controle qualite topologie lamina manifold uv overlap "
                  "pole triangle ngon livraison sanity check asset contrainte animation inconnu unknown "
                  "cache hidden normales camera lumiere render layer"),
    Tool("anti_tiling", "Anti-tiling & OSL", "shading",
         T + "shading.anti_tiling", "show", "anti_tiling",
         short=u"Casse la répétition des textures : rotation / décalage d'UV aléatoires par "
               u"objet, en noeuds natifs. + bibliothèque de shaders OSL.",
         when=u"Sols, murs, dalles, planches, modules dupliqués qui montrent tous le même motif.",
         how=u"1. Sélectionne les objets qui répètent la même texture.\n"
             u"2. Rotation oui / non (non pour les briques, planches orientées), amplitude du "
             u"décalage, seed.\n"
             u"3. [Appliquer]. [Retirer] remet les textures comme avant.\n"
             u"Onglet OSL : choisis ton dossier de .osl, crée un aiOslShader, clique Compile.",
         level="edit",
         notes=u"Toutes les maps d'un même objet reçoivent le même tirage (basecolor, "
               u"roughness et normal restent alignées). Les textures dont l'alpha est utilisé "
               u"sont ignorées. Équivalent natif de randomUVW (docs/OSL.md).",
         origin=u"Nouvel outil ; analyse des shaders OSL reçus (Arnold-OSL, oslShaders, scratched)",
         keywords="tiling repetition uv random rotation offset osl randomuvw"),
    Tool("tx_converter", "TX Converter", "shading",
         T + "shading.tx_converter", "launch", "tx_converter",
         short=u"Convertit les textures d'un dossier en .tx Arnold (maketx), "
               u"avec le bon colorspace et le nom attendu par Arnold.",
         when=u"Avant de lancer des rendus lourds : les .tx chargent plus vite et "
              u"prennent moins de RAM.",
         how=u"Choisis le dossier, vérifie la liste (colorspace lu depuis la scène), "
             u"[Convertir]. Coche 'Use Existing .tx' pour qu'Arnold les prenne.",
         level="safe",
         notes=u"Ne modifie pas les file nodes : Arnold charge le .tx tout seul.",
         origin=u"BMS TX Converter v1.0 (hello2)",
         keywords="tx maketx arnold optimisation rendu"),

    # ===================================================================== LIGHTING
    Tool("light_scatter", "Light Scatter", "lighting",
         T + "lighting.light_scatter", "show", "light_scatter",
         short=u"Disperse des lights Arnold sur des meshes (centre, surface, vertices) "
               u"avec couleurs en température, dégradé ou palette.",
         when=u"Fenêtres de buildings, guirlandes, lampadaires, villes de nuit.",
         how=u"Sélectionne les meshes, choisis le mode et la couleur, [Scatter]. "
             u"La seed rend le résultat reproductible. [Supprimer le dernier scatter].",
         level="edit",
         origin=u"LightScatterTool (hello1)",
         keywords="lights scatter fenetres ville nuit temperature"),
    Tool("fog_card", "Fog Card", "lighting",
         T + "lighting.fog_card", "show", "fog_card",
         short=u"🧪 Des nappes de brume sur des planes (la fog card EasyFog d'Unreal) : une forme, déjà animée, "
               u"éclairée par ta scène, avec le relief de sa normale.",
         when=u"Brume au sol, nappes contre les rochers et au pied des arbres, fonds qui se perdent dans la "
              u"brume : sans volume, sans temps de rendu d'un aiAtmosphereVolume partout.",
         how=u"1. La première fois : « Textures » = ton dossier EasyFogMaya (celui qui contient textures/). "
             u"Pas de pack ? [Créer des textures de secours].\n"
             u"2. Clique une forme, règle la largeur, [CRÉER UNE CARTE] : un plane à l'origine, face à +Z, déjà "
             u"animé. Place-le dans le décor (le bas peut rentrer dans le sol : il s'efface au contact).\n"
             u"3. Avec des cartes sélectionnées : Couleur, Densité, Relief, Lumière de la scène (combien la nappe "
             u"prend le ciel, le soleil, l'area light...), [Animation] (oui / non), Vitesse, "
             u"Bruit (le bruit global dans la nappe), Direction (↑ → ↓ ← ou un angle : le sens où file le bruit). "
             u"Un clic sur une forme change celle des cartes sélectionnées. Case « toutes les cartes de la scène » : "
             u"règle tout d'un coup.\n"
             u"4. Cartes posées il y a longtemps : sélectionne-les, ou leur groupe, ou rien (= toute la scène), "
             u"[ANIMER LES CARTES] : chacune reçoit une vitesse au hasard entre tes deux bornes et un décalage dans "
             u"le temps, pour que rien ne bouge en même temps. Autre seed = autre tirage.\n"
             u"5. Des planes à toi qui ne sont pas des fog cards : sélectionne-les (ou leur groupe), "
             u"[Convertir en fog cards] : ils gardent leur place, leur forme et leurs UV.\n"
             u"6. IPR Arnold : la nappe ondule, prend la lumière du ciel et du soleil.",
         level="edit",
         notes=u"Tout le reste (fondus caméra / décor, vent, émission, flowmap...) vit dans la Channel Box > "
               u"Extra Attributes de la carte : les maths de l'outil d'origine tournent derrière, intactes. "
               u"Timeline qui rame avec des cartes d'avant : ⋯ > Timeline plus fluide (ANIMER le fait aussi). "
               u"L'animation est une expression sur le temps : elle tourne aussi en rendu batch. Les textures "
               u"EasyFog ne sont pas dans la toolbox (licence du pack) : en rendu sur une autre machine, le "
               u"dossier doit y être accessible au même chemin.",
         origin=u"Fog Card 1.7 de Jérémie (EasyFogMaya), fenêtre simplifiée",
         keywords="fog brouillard brume nappe card carte easyfog unreal mist atmosphere nuage volume animer "
                  "random hasard offset direction convertir"),
    Tool("fog_volume", "Fog 3D", "lighting",
         T + "lighting.fog_volume", "show", "fog_volume",
         short=u"🧪 Ton fog procédural en VRAI volume (fluide texturé, sans simulation) : posé en un clic sur la "
               u"sélection, éclairé par la scène, il bouge tout seul.",
         when=u"Brume de vallée, forêt dans le brouillard, rayons de soleil entre les arbres : quand les cartes ne "
              u"suffisent plus (la caméra traverse la brume, ou la brume doit prendre les ombres).",
         how=u"1. Sélectionne le décor à couvrir (ou rien : 200 x 15 x 150 m à l'origine), [AJOUTER LE FOG].\n"
             u"2. IPR Arnold (un fluide se voit mal dans le viewport).\n"
             u"3. Avec le fog sélectionné : Couleur, Densité, Taille du bruit, Détail, Couverture, [Animation], "
             u"Vitesse et Direction (le sens où glisse la brume, 0° = celui d'origine). ⋯ > Remettre les réglages "
             u"d'origine.\n"
             u"4. Fogs déjà posés : sélectionne-les, ou leur groupe, ou rien (= toute la scène), [ANIMER LES FOGS] : "
             u"vitesse au hasard entre tes deux bornes (1 = l'original), chacun décalé. Les brumes de la démo Labo "
             u"« Brume 3D » sont prises aussi.\n"
             u"5. Ton fog_procedural.ma importé (un fluide à toi) : sélectionne-le, [Reprendre mes fluides] : ses "
             u"clés deviennent l'animation de l'outil, à la même vitesse.",
         level="edit",
         notes=u"Réglages d'origine repris exactement de fog_procedural.ma. Densité, Taille et Vitesse : 1 = "
               u"l'original. L'animation est une expression (image 1001 = ta valeur d'origine) : elle tourne en "
               u"batch. Plus rapide : Détail plus bas, ou Step Size plus grand (Attribute Editor > Arnold).",
         origin=u"fog_procedural.ma de Jérémie",
         keywords="fog brouillard brume volume fluide fluid procedural perlin vallee foret rayons atmosphere 3d "
                  "animer random hasard offset direction"),
    Tool("light_tools", "Light Tools", "lighting",
         T + "lighting.light_tools", "show", "light_tools",
         short=u"Exposure +/- en stops, sélection de toutes les lights, area light "
               u"-> plane, light groups AOV.",
         when=u"Pour équilibrer un lighting rapidement sans ouvrir chaque light.",
         how=u"Sélectionne des lights (ou rien = toutes), clique +1 / -1 stop, etc.",
         level="edit",
         origin=u"exposure_batch.py, aov_lightgroups.py, AreaLightToPlane (hello1)",
         keywords="exposure stop light aov area plane"),
    Tool("render_passes", "Render Layers", "lighting",
         T + "lighting.render_layers", "show", "render_passes",
         short=u"🧪 TES render layers dans un seul tableau coloré, lus tels que Maya les rend : une case = un "
               u"clic (visible, matte, ombres seules, attrape-ombres, clay, absent).",
         when=u"Dès qu'un plan a plus d'un render layer : voir d'un coup d'œil ce que chaque objet devient "
              u"dans chaque layer, et le changer sans déplier les collections de Render Setup.",
         how=u"1. Ouvre l'outil : tes layers (quels que soient leurs noms) sont lus. Lignes = ta hiérarchie "
             u"(déplie les groupes), colonnes = tes layers.\n"
             u"2. Clique une case : ● Visible > ◐ Matte > ◌ Ombres seules > ▢ Attrape-ombres > ◆ Clay > · Absent. "
             u"Clic droit pour choisir ; plusieurs lignes sélectionnées = toutes changent ; touches 1 à 6.\n"
             u"3. Procédural : à droite, les RÈGLES du layer (clic sur son nom) : un motif -> un état "
             u"(« *_bg_* -> Matte », « perso_grp et son contenu -> Visible », « toutes les lumières -> Absent »). "
             u"[+ Ma sélection] devine le motif (rock_01, rock_02 -> rock_*). Les objets ajoutés plus tard qui "
             u"correspondent suivent tout seuls.\n"
             u"4. [APPLIQUER] : écrit règles et cases ✎, relit et vérifie chaque case.\n"
             u"Clic sur un nom de layer = l'afficher dans Maya ; clic droit = rendu oui / non, supprimer, "
             u"retirer les collections JTB_. [+ Layer] : un layer à ton nom (vide, tout visible, tout clay...).",
         level="edit",
         notes=u"Expérimental (🧪). Lecture : chaque layer est affiché un instant et l'outil lit les valeurs que "
               u"Maya applique vraiment (membres, visibility, primaryVisibility, castsShadows, aiMatte, shader), "
               u"puis revient sur ton layer. Écriture : une collection à motif JTB_R.. par règle (dans l'ordre, la "
               u"dernière gagne), puis une collection JTB_<état>__<objet> par case changée (les exceptions gagnent "
               u"sur les règles), le tout APRÈS tes collections ; tes collections ne sont jamais modifiées. Limite : "
               u"si TA collection met un shader (clay...), repasser l'objet en Visible ne retire pas ce shader : "
               u"la vérification le signale. « + » dans une case = groupe mélangé (survol pour le détail) ; "
               u"point orange = autre shader que dans le masterLayer. L'ancienne version reste dans ⋯.",
         origin=u"Nouvel outil (demande « render layers plus simples, façon passes de Karma »)",
         keywords="render layer layers pass passes setup collection matte holdout ombre shadow aov karma "
                  "regle motif pattern procedural expression"),

    # ===================================================================== PIPELINE
    Tool("ingest", "Ingest (importer propre)", "pipeline",
         T + "pipeline.ingest", "show", "ingest",
         short=u"Importe n'importe quel asset (FBX, OBJ, ABC, USD, zip Sketchfab, dossier) et "
               u"le rend propre : échelle, noms, historique, textures retrouvées, shaders Arnold.",
         when=u"À CHAQUE asset qui vient d'ailleurs : Sketchfab, Blender, Kitbash, sites "
              u"gratuits, autre logiciel. Remplace File > Import.",
         how=u"1. Glisse le fichier (ou le zip, ou le dossier) dans la fenêtre.\n"
             u"2. Vérifie les étapes cochées et l'échelle (Auto détecte les sources en mètres).\n"
             u"3. [IMPORTER PROPRE]. L'asset arrive sous <Asset>_grp, posé à l'origine, avec des "
             u"aiStandardSurface (couleur sRGB, données Raw).\n"
             u"4. Lis le rapport : textures retrouvées, matériaux convertis, ce qui manque.\n"
             u"5. Un seul Ctrl+Z annule tout l'ingest.",
         level="edit",
         notes=u"Seuls les noeuds importés sont touchés (namespace temporaire). Packs glTF / "
               u"Sketchfab gérés : metallicRoughness (G = rough, B = metal) et ORM. Les .glb / "
               u".gltf / .blend n'ont pas d'importeur natif dans Maya 2022 : passe par un FBX.",
         origin=u"Nouvel outil (demande Jérémie) ; idées de sketchfab_grab.py et des builders",
         keywords="import importer fbx obj sketchfab blender zip ingest nettoyer asset kit"),
    Tool("save_incremental", "Save +1", "pipeline",
         T + "pipeline.workflow", "save_incremental", "save_incremental",
         short=u"Sauve la scène en version suivante : scene_v003.ma -> scene_v004.ma.",
         when=u"Avant toute opération lourde (nettoyage, fusion de matériaux) et "
              u"régulièrement.",
         how=u"Un clic. Reconnaît toutes les conventions, en gardant le nombre de chiffres : "
             u"shot_v003, shot_V0012, shot.v01, v003_shot, shot_v003_lighting (la dernière « vNNN »), "
             u"et sans v : shot_0001, shot.001. Sans numéro : _v001 est ajouté. Jamais d'écrasement : "
             u"si la version suivante existe, il prend la première libre.",
         level="safe", quick=True,
         origin=u"workflow/save_incremental.py",
         keywords="save sauver version incrementer"),
    Tool("open_scene_folder", "Dossier de la scène", "pipeline",
         T + "pipeline.workflow", "open_scene_folder", "open_scene_folder",
         short=u"Ouvre le dossier de la scène courante dans l'explorateur.",
         when=u"Pour retrouver vite les fichiers à côté de la scène.",
         how=u"Barre d'actions > Plus ▾ > Dossier de la scène (ou épingle-le).", level="safe", quick=True,
         origin=u"workflow/open_scene_folder.py",
         keywords="explorer dossier folder"),
    Tool("checklist", "Checklists", "pipeline",
         T + "pipeline.checklist", "show", "checklist",
         short=u"Listes de choses à vérifier, cochables dans Maya, sauvées avec la scène.",
         when=u"Avant une livraison, un rendu, un publish : pour ne rien oublier. "
              u"Aussi comme to-do list de la journée.",
         how=u"1. Choisis un modèle (Livraison set dress, Avant rendu...) ou une liste vide.\n"
             u"2. Coche au fur et à mesure ; certains points ont un bouton [Vérifier] "
             u"qui lance le contrôle automatique.\n"
             u"3. La liste est enregistrée dans la scène (et exportable en JSON).",
         level="safe", quick=True,
         origin=u"Nouvel outil",
         keywords="todo liste check verification livraison"),
    Tool("export_assets", "Export par Asset", "pipeline",
         T + "pipeline.export_assets", "show", "export_assets",
         short=u"Exporte chaque asset de la scène dans son propre .ma, avec ses shaders.",
         when=u"Pour transformer un kit importé en bibliothèque d'assets réutilisables.",
         how=u"1. Sélectionne UN groupe (= ses enfants sont les assets) ou plusieurs "
             u"assets, ou rien (= groupes de premier niveau).\n"
             u"2. Choisis le dossier de destination.\n"
             u"3. Coche les assets : vert = nouveau, jaune = à réexporter, bleu = à jour.\n"
             u"4. [Exporter]. Rapport CSV disponible.",
         level="safe",
         notes=u"Les textures ne sont pas copiées : les .ma pointent vers les fichiers existants.",
         origin=u"Export par asset v1.1 (hello2)",
         keywords="export ma asset bibliotheque library"),
    Tool("export_clean", "Asset propre", "pipeline",
         T + "pipeline.export_assets", "show_clean", "export_clean",
         short=u"🧪 L'asset (ou le groupe) sélectionné exporté propre : posé en 0,0,0, pivot en bas, freeze, "
               u"noms à la nomenclature, shaders et textures. Ta scène ne bouge pas.",
         when=u"Pour récupérer un asset placé dans un décor et en faire un fichier propre de bibliothèque, "
              u"sans défaire ton set dress.",
         how=u"1. Sélectionne l'asset, ou plusieurs (un fichier chacun).\n"
             u"2. Choisis le dossier (« ... » ou ▾ pour les récents).\n"
             u"3. Recette : pivot en bas ou au centre, remettre droit, noms, textures copiées ou non.\n"
             u"4. [EXTRAIRE L'ASSET PROPRE]. La ligne du bas dit ce qui est écrit et confirme que "
             u"l'original n'a pas bougé.",
         level="safe",
         notes=u"🧪 Tout se fait sur une COPIE, supprimée après l'export : ta scène garde ses positions, ses noms "
               u"et ses chemins (les noms de shaders et chemins de textures ne changent que dans le fichier). "
               u"Le fichier garde les unités et la taille de la scène. Les fichiers écrits ne s'annulent pas. "
               u"Textures lues : nodes « file » (pas aiImage).",
         origin=u"Nouvel outil (demande de Jérémie)",
         keywords="extraire recuperer asset propre export pivot origine freeze nomenclature bibliotheque"),
    Tool("thumb_cam", "Thumb Cam", "pipeline",
         T + "pipeline.thumb_cam", "launch", "thumb_cam",
         short=u"Génère des vignettes carrées d'assets (caméra + lights auto, batch).",
         when=u"Pour illustrer une bibliothèque d'assets ou une planche de review.",
         how=u"Sélectionne l'asset (ou un groupe pour le batch), règle résolution "
             u"et marge, [Render] ou [Capture viewport].",
         level="edit",
         notes=u"Crée une caméra et un rig de lights dédiés (groupes séparés).",
         origin=u"THUMB CAM v1.4 + patchs v1.5 (hello3)",
         keywords="thumbnail vignette render camera batch"),
    Tool("maya_clipboard", "Maya Clipboard", "pipeline",
         T + "pipeline.maya_clipboard", "show_dialog", "maya_clipboard",
         short=u"Copier-coller propre entre scènes Maya (sans pasted__ ni namespaces).",
         when=u"Pour passer des objets d'une scène à une autre, même entre deux Maya ouverts.",
         how=u"Scène A : sélectionne, [Export]. Scène B : [Import].",
         level="safe",
         notes=u"Le presse-papier est un .mb dans Documents/maya/jerem_toolbox/.",
         origin=u"Maya Clipboard (LeDamsss)",
         keywords="copier coller clipboard pasted"),
    Tool("path_mapper", "Path Mapper", "pipeline",
         T + "pipeline.path_mapper", "show", "path_mapper",
         short=u"Remappe tous les chemins de la scène (textures, StandIns, caches, IES, références) "
               u"avec une table De -> Vers.",
         when=u"Scène ouverte sur un autre poste ou un autre OS (Windows <-> Linux), disque ou serveur "
              u"renommé, projet archivé : tout est rouge dans le Texture Manager.",
         how=u"1. [✨ Deviner depuis un dossier...] : montre où sont VRAIMENT les fichiers, les règles se "
             u"remplissent toutes seules (ou tape-les : De D:/projets/  ->  Vers /mnt/projets/).\n"
             u"2. Coche les familles (textures, StandIns...) et regarde l'aperçu : avant / après / trouvé.\n"
             u"3. [REMAPPER].",
         level="edit",
         notes=u"Par défaut un chemin ne change que si le nouveau fichier existe. UDIM et séquences "
               u"(<UDIM>, ####) reconnus. Table gardée dans tes préférences, import / export JSON. Un "
               u"seul Ctrl+Z, sauf les références (rechargées, après confirmation).",
         origin=u"Nectar de jj_convertFilePath (chemins studio en dur) rendu générique",
         keywords="path chemin remap repath linux windows serveur disque mapping relink texture standin"),
    Tool("standin_tools", "StandIn Tools", "pipeline",
         T + "pipeline.standin_tools", "show", "standin_tools",
         short=u"Exporte en .ass, remplace par des StandIns, met à jour les versions, boucle les séquences.",
         when=u"Scènes lourdes (forêts, foules, villes) : alléger le viewport et le rendu ; livrer des "
              u"assets en .ass ; mettre à jour des StandIns après une nouvelle version.",
         how=u"Exporter : sélection, mode (par objet / par enfant / un fichier), dossier, [EXPORTER EN .ASS] ; "
             u"coche « Remplacer par des StandIns » pour alléger la scène dans la foulée.\n"
             u"StandIns de la scène : version et dernière version sur le disque, [↑ TOUT METTRE À LA "
             u"DERNIÈRE VERSION], nouvelle version d'une source, mode d'affichage.\n"
             u"Boucle : sélectionne les StandIns d'une séquence, longueur, [BOUCLER] (décalage aléatoire).",
         level="edit",
         notes=u"Par défaut le .ass contient la géométrie et les shaders (pas de lights ni de caméra). "
               u"« Recentrer à l'origine » : le StandIn reprend la position de l'objet. Les .ass écrits "
               u"restent sur le disque ; Ctrl+Z annule ce qui change dans la scène.",
         origin=u"ASS_increment 1.0.2 + nb_assExporter + nb_ass_loop (entonnoir v0.6)",
         keywords="standin ass arnold export version loop boucle proxy alleger dso"),
    Tool("scene_diff", "Rapport de modifs", "pipeline",
         T + "pipeline.scene_diff", "show", "scene_diff",
         short=u"Ce qui a vraiment changé entre ta scène et une version d'avant : objets, déplacements, "
               u"shaders, lumières, caméras, références, rendu. En clair, trié par importance.",
         when=u"Avant de livrer, en fin de journée, ou quand « quelque chose a changé » et tu ne sais pas quoi.",
         how=u"1. Ouvre ta scène : la version d'avant est proposée d'office (shot_v012 -> shot_v011).\n"
             u"2. [COMPARER] : le fichier d'avant est lu par Maya en fond, ta scène n'est pas touchée.\n"
             u"3. Lis les familles ; « Seulement les majeures » cache les petits gestes. Double-clic = "
             u"sélectionner l'objet. ⋯ : exporter en HTML (dossier _rapports) ou copier en texte.",
         level="safe",
         notes=u"🧪 Objets suivis par UUID : un objet renommé ou rangé ailleurs reste le même. Le contenu des "
               u"références n'est pas comparé (seulement leur chemin). Choisir la version sauvée de la scène "
               u"elle-même = voir tes modifs non sauvées. Aussi en étape d'Enchaînements (Fin de journée).",
         origin=u"Demande Jérémie (v0.27) : « des rapports de modifs légers et lisibles »",
         keywords="diff rapport modifs changements comparer version avant apres difference historique"),
    Tool("chains", "Enchaînements", "pipeline",
         T + "pipeline.chains", "show", "chains",
         short=u"Enchaîne plusieurs outils en un clic (et un seul Ctrl+Z) : tes recettes, "
               u"automatisées.",
         when=u"Dès que tu refais toujours la même suite de gestes : nettoyer un import, publier "
              u"un asset, recevoir une scène, avant rendu, exporter le set dress.",
         how=u"1. Choisis un enchaînement à gauche (★ = fourni) ou [+ Nouveau].\n"
             u"2. [+ Ajouter une étape] (par famille), glisse pour réordonner, double-clic = réglages.\n"
             u"3. Sélectionne ce sur quoi travailler, [▶ LANCER] : le journal montre chaque étape.\n"
             u"4. [Enregistrer], puis [Ajouter à l'étagère] pour le lancer sans fenêtre.\n"
             u"TES SCRIPTS : + Ajouter une étape > Mes scripts (dossier Documents/maya/jerem_toolbox/scripts), "
             u"ou glisse un .py / .mel sur la fenêtre. [▶ Tester l'étape] la lance seule pour mettre au point. "
             u"Modèles dans Mes scripts > Exemples et la recette « Exemple : enchaîner MES scripts ».",
         level="edit",
         notes=u"Les étapes barrière (Model Check, Bloquer si...) arrêtent l'enchaînement s'il y a "
               u"un problème ; la Pause te laisse regarder. Snapshot automatique avant une étape "
               u"risquée (rouge). Pas de code libre dans un enchaînement : ceux d'un collègue "
               u"s'importent sans risque (un script qu'ils lancent est signalé à l'import). Un script avec "
               u"run(selection) : retourner False arrête l'enchaînement, une phrase va au journal. "
               u"En script : jerem_toolbox.run_chain(\"nom\").",
         origin=u"Demande Jérémie (v0.6) : « une page d'enchaînements type recette »",
         keywords="enchainement chaine recette macro batch workflow automatiser sequence pipeline script "
                  "mel python cuisinier cooker"),
    Tool("settings", "Paramètres", "pipeline",
         T + "pipeline.settings_page", "show", "settings",
         short=u"Adapte la toolbox à tes habitudes : nomenclature (_SH ou _MAT...), colorspaces, "
               u"hiérarchie, sécurité, dossiers, export, interface. + passe de nettoyage des noms.",
         when=u"À l'installation, en arrivant sur un projet / un studio qui a ses conventions, ou "
              u"quand un outil ne nomme pas comme toi.",
         how=u"1. Choisis une section à gauche (Nomenclature d'abord).\n"
             u"2. Nomenclature : un préréglage ou tes suffixes un par un (l'ancien suffixe devient une "
             u"variante reconnue), les règles, les exemples se mettent à jour en direct.\n"
             u"3. [LANCER LA PASSE DE NETTOYAGE] : la liste des noms à corriger, tu coches, un Ctrl+Z.\n"
             u"Tout est enregistré tout de suite. Sauvegarde : export / import JSON de tous tes réglages.",
         level="safe",
         notes=u"Les outils qui CRÉENT (Texture Builder, Ingest, Smart Assign, Material Unifier, Shader "
               u"Library, StandIn Tools, Grouper), RENOMMENT (Renamer) et CONTRÔLENT (Scene Doctor, "
               u"Model Check) suivent la nomenclature. Chaque réglage dit quels outils l'utilisent.",
         origin=u"Demande Jérémie (v0.8) : « une section paramètres pour adapter les trucs génériques »",
         keywords="parametres settings preferences reglages nomenclature suffixe convention _sh _mat "
                  "colorspace hierarchie sanitize nettoyage noms"),
    Tool("labo", "Labo", "labo",
         T + "labo.labo", "show", "labo",
         short=u"Tes propres scripts (.py / .mel) à l'essai : liste, description, lancer, étagère, éditer.",
         when=u"Un script à tester, un vieux script utile de temps en temps, un script d'un collègue : "
              u"sans attendre qu'il devienne un vrai outil de la toolbox.",
         how=u"1. Dépose tes scripts dans le dossier Labo ([Ouvrir le dossier], ou glisse-les sur la fenêtre).\n"
             u"2. Choisis-en un : sa description (docstring ou commentaires de tête) s'affiche.\n"
             u"3. [LANCER] (ou double-clic). [Ajouter à l'étagère] pour un bouton 🧪.\n"
             u"[+ Nouveau script] crée un modèle prêt à remplir.",
         level="edit",
         notes=u"🧪 Les scripts du Labo ne sont pas vérifiés par la toolbox. Un clic = un Ctrl+Z pour ce que "
               u"le script fait dans la scène, si ses commandes sont annulables. Ils restent dans TON dossier "
               u"(Paramètres > Dossiers), jamais dans le dépôt public. Un script devenu indispensable passe "
               u"par l'entonnoir et devient un vrai outil.",
         origin=u"Proposé pendant l'entonnoir (tension.osl, nb_camOverscan) ; demandé par Jérémie (v0.9)",
         keywords="labo lab test experimental script perso python mel sandbox essai"),
    Tool("examples", "Exemples", "pipeline",
         T + "pipeline.examples", "show", "examples",
         short=u"Des scènes de démonstration et leur démarche : Render Passes (9 cas Arnold), Brick Wall "
               u"(coins, faces, mur freezé), scène sale à réparer.",
         when=u"Pour voir une façon de faire avant de l'appliquer à ta scène, ou montrer un outil à quelqu'un.",
         how=u"1. Choisis une carte, lis « Démarche ».\n"
             u"2. [Ouvrir la scène] : la toolbox propose d'enregistrer ta scène avant, puis ouvre l'exemple "
             u"et l'outil concerné.\n"
             u"3. Suis les étapes, puis refais pareil sur TA scène (rien n'est imposé à tes fichiers).",
         level="safe",
         notes=u"Les scènes viennent du dossier exemple/ (à côté de jerem_toolbox/). S'il n'a pas été copié, "
               u"la scène est construite dans Maya. Rien n'est écrit dans ton projet.",
         origin=u"Demande de Jérémie : « charger les exemples de workflow depuis le tool » (v0.21)",
         keywords="exemple exemples demo demonstration tutoriel workflow apprendre scene montrer"),
    Tool("crash_test", "Crash Test", "labo",
         T + "pipeline.crash_test", "show", "crash_test",
         short=u"Crée une scène neuve pleine de problèmes volontaires pour éprouver la toolbox.",
         when=u"Après une mise à jour de la toolbox, ou pour apprendre les outils sans risque.",
         how=u"1. [Crash Test] : confirme (tu peux sauver la scène en cours).\n"
             u"2. Suis docs/TESTS.md ou la checklist « Test de la toolbox ».",
         level="safe",
         notes=u"Ferme la scène courante (après confirmation). Rien n'est écrit sur le disque.",
         origin=u"Nouvel outil (scénarios de test de la v0.5)",
         keywords="test crash scene demo apprendre essai"),
]

# Actions rapides sans fenetre (barre du haut). Meme format que TOOLS.
QUICK_ACTIONS = [
    Tool("qa_delete_history", "History", "scene",
         T + "scene.quick_actions", "delete_history", "qa_history",
         short=u"Supprime l'historique de construction de la sélection.",
         when=u"Après modélisation / déformation, avant livraison.",
         how=u"Sélectionne, clique.", level="edit", quick=True),
    Tool("qa_freeze", "Freeze", "scene",
         T + "scene.quick_actions", "freeze_transforms", "qa_freeze",
         short=u"Gèle translate / rotate / scale de la sélection.",
         when=u"Assets à remettre à zéro avant export.",
         how=u"Sélectionne, clique.", level="edit", quick=True),
    Tool("qa_center_pivot", "Pivot centre", "scene",
         T + "scene.quick_actions", "center_pivot", "qa_pivot_center",
         short=u"Pivot au centre de la bounding box.",
         when=u"Avant de tourner / scaler un objet sur lui-même.",
         how=u"Sélectionne, clique.", level="edit", quick=True),
    Tool("qa_bottom_pivot", "Pivot bas", "scene",
         T + "scene.quick_actions", "bottom_pivot", "qa_pivot_bottom",
         short=u"Pivot en bas au centre de la bounding box (props posés au sol).",
         when=u"Props et modules d'archi avant de les disperser au sol.",
         how=u"Sélectionne, clique.", level="edit", quick=True),
    Tool("qa_to_origin", "Origine", "scene", T + "scene.quick_actions", "bottom_pivot_to_origin",
         "qa_to_origin", short=u"Pivot en bas au centre, et l'asset posé au centre du monde (0, 0, 0).",
         when=u"Avant d'exporter, de publier ou de faire une vignette d'un asset : il repart de l'origine.",
         how=u"Sélectionne le ou les assets (groupe ou mesh), clic. Un seul Ctrl+Z.",
         level="edit", origin=u"Demande Jérémie (v0.11)", keywords="origine centre monde world pivot bas zero"),
    Tool("qa_clean_names", "Noms propres", "scene",
         T + "scene.quick_actions", "clean_import_names", "qa_names",
         short=u"Retire pasted__, décode FBXASC, renomme les shapes comme leur transform.",
         when=u"Juste après un import ou un copier-coller.",
         how=u"Sélection (rien = toute la scène), clique.", level="edit", quick=True),
    Tool("qa_isolate", "Isoler", "scene",
         T + "scene.quick_actions", "toggle_isolate", "qa_isolate",
         short=u"Isole / désisole la sélection dans le viewport actif.",
         when=u"Pour travailler sur un asset au milieu d'un gros set.",
         how=u"Clique (bascule).", level="safe", quick=True),
]


QUICK_ACTIONS += [
    Tool("qa_snapshot", "Snapshot", "scene",
         T + "scene.quick_actions", "snapshot", "qa_snapshot",
         short=u"Copie de secours de la scène dans _snapshots/, sans changer de fichier.",
         when=u"Juste avant une opération risquée (nettoyage, fusion, gros renommage). "
              u"Proposé automatiquement avant les outils 'SAUVEGARDE AVANT'.",
         how=u"Un clic. Le fichier courant ne change pas ; le snapshot est daté.",
         level="safe", quick=True, keywords="backup sauvegarde secours copie"),
    Tool("qa_group_smart", "Grouper", "scene",
         T + "scene.quick_actions", "group_smart", "qa_group",
         short=u"Ctrl+G en mieux : groupe nommé d'après la sélection (_grp), pivot en bas au centre.",
         when=u"À chaque fois que tu groupes des objets en set dress.",
         how=u"Sélectionne, clique : Barrel_01, Barrel_02 -> Barrel_grp.", level="edit",
         quick=True, keywords="group grouper ctrl+g grp"),
    Tool("qa_combine", "Combiner", "scene",
         T + "scene.quick_actions", "smart_combine", "qa_combine",
         short=u"Combine en mieux : un seul mesh, nommé comme le PREMIER sélectionné, rangé à sa place, "
               u"sans groupe ni transform vide, historique supprimé, pivot recentré.",
         when=u"Quand tu fusionnes les morceaux d'un objet (canette + couvercle + languette) et que tu ne "
              u"veux pas l'outliner pollué par les groupes et transforms vides du Combine de Maya.",
         how=u"Sélectionne d'abord l'objet dont tu veux garder le nom, puis les autres (ou un groupe), "
             u"clique. Un seul Ctrl+Z.",
         level="edit", quick=True,
         notes=u"Les objets venant d'une référence sont refusés. Les UV sets sont fusionnés par nom. "
               u"Les shaders sont conservés par face. Pivot du 1er objet gardé au lieu de recentrer : "
               u"Paramètres > Gestes rapides.",
         origin=u"Demande Jérémie (v0.14, « Smart Combine ») ; code original",
         keywords="combine combiner fusion fusionner merge unite polyunite outliner propre"),
    Tool("qa_copy_names", "Copier les noms", "scene",
         T + "scene.quick_actions", "copy_names", "qa_copy_names",
         short=u"Copie les noms de la sélection dans le presse-papier (un par ligne).",
         when=u"Pour un mail, un ticket, une note de review, un script.",
         how=u"Sélectionne, clique, colle où tu veux.", level="safe", quick=True,
         keywords="copier noms clipboard presse papier"),
    Tool("qa_copy_scene_path", "Copier le chemin de la scène", "scene",
         T + "scene.quick_actions", "copy_scene_path", "qa_copy_names",
         short=u"Copie le chemin complet de la scène dans le presse-papier.",
         when=u"Pour envoyer la scène à quelqu'un ou la noter dans un ticket.",
         how=u"Barre d'actions > Plus ▾ (ou épingle-le : clic droit sur sa carte).", level="safe", quick=True,
         keywords="chemin path scene copier"),
    Tool("qa_clip_copy", "Copier ⇄", "scene",
         T + "pipeline.maya_clipboard", "copy_to_clipboard", "qa_clip_copy",
         short=u"Copie la sélection vers le presse-papier INTER-SCÈNES (aucune fenêtre).",
         when=u"Pour envoyer des objets vers une autre scène, ou un autre Maya ouvert.",
         how=u"Sélectionne, clique. Dans l'autre scène : Coller ⇄.", level="safe", quick=True,
         keywords="copier clipboard inter scene envoyer"),
    Tool("qa_clip_paste", "Coller ⇄", "scene",
         T + "pipeline.maya_clipboard", "paste_from_clipboard", "qa_clip_paste",
         short=u"Colle le presse-papier inter-scènes : sans pasted__, sans namespace.",
         when=u"Dans la scène qui reçoit, après un Copier ⇄.",
         how=u"Un clic : les objets arrivent sélectionnés, prêts à placer.", level="edit", quick=True,
         keywords="coller paste clipboard inter scene recevoir"),
    Tool("qa_render_region", "Rendre la sélection", "scene", T + "scene.viewport", "render_selection",
         "qa_render_region", short=u"Rendu de la seule région de l'image qui contient la sélection.",
         when=u"Vérifier un shader, une texture, un détail sans rendre toute l'image.",
         how=u"Sélectionne l'objet (visible dans la caméra), clic : le Render View s'ouvre et rend la région.",
         level="safe", origin=u"Micro-gain v0.7", keywords="render region rendu zone selection arnold"),
    Tool("qa_sel_material", "Même matériau", "scene", T + "setdress.transform_tools", "select_by_shader",
         "qa_sel_material", short=u"Sélectionne tout ce qui partage les shaders de la sélection.",
         when=u"Modifier ou isoler tous les objets d'un même matériau.", how=u"Sélectionne un objet, clic.",
         level="safe", origin=u"Micro-gain v0.7", keywords="selection materiau shader meme"),
    Tool("qa_sel_size", "Même taille", "scene", T + "setdress.transform_tools", "select_same_size",
         "qa_sel_size", short=u"Sélectionne les objets de même taille (±5 %, même tournés).",
         when=u"Retrouver toutes les caisses, chaises, lampadaires du même modèle.",
         how=u"Sélectionne un exemplaire, clic.", level="safe", origin=u"Micro-gain v0.7",
         keywords="selection taille size meme bbox"),
    Tool("qa_sel_hidden", "Tout le caché", "scene", T + "setdress.transform_tools", "select_hidden",
         "qa_sel_hidden", short=u"Sélectionne tout ce qui est caché (visibility off).",
         when=u"Avant livraison : supprimer ou assumer les objets cachés.",
         how=u"Clic (rien à sélectionner avant) : tous les objets cachés sont sélectionnés.",
         level="safe", origin=u"Micro-gain v0.7 (nectar de nb_cleanup)", keywords="selection cache hidden visibility"),
    Tool("qa_assign_plus", "Assign+", "shading", T + "shading.assign_plus", "quick", "qa_assign_plus",
         short=u"Assigne la sélection (shader / SG / textures + objets / faces), en forçant si Maya refuse.",
         when=u"Assigner à la main sans ouvrir l'Hypershade d'assignation ni rater sur un mesh cassé.",
         how=u"Sélectionne le shader (ou les textures) puis les objets / faces, clic.",
         level="edit", origin=u"Micro-gain v0.10", keywords="assign force shader rapide"),
    Tool("qa_new_set", "Nouveau set", "scene", T + "scene.quick_sets", "new_from_selection", "qa_new_set",
         short=u"Mémorise la sélection dans un set (pastille dans la barre SETS).",
         when=u"Sauver une sélection pour la rappeler en un clic.", how=u"Sélectionne, clic (ou raccourci clavier).",
         level="safe", origin=u"Demande Jérémie (v0.12)", keywords="set selection memoriser nouveau"),
    Tool("qa_open_snapshots", "Dossier des snapshots", "scene",
         T + "scene.quick_actions", "open_snapshots_folder", "open_scene_folder",
         short=u"Ouvre le dossier _snapshots de la scène courante.",
         when=u"Pour récupérer une version d'avant un nettoyage.",
         how=u"Barre d'actions > Plus ▾ (ou épingle-le : clic droit sur sa carte).", level="safe", quick=True,
         keywords="snapshot backup dossier"),
]

# Bascules du viewport (menu Vue ▾ de la barre d'actions). Agissent sur la vue active, sinon sur toutes les vues.
VIEW_ACTIONS = [
    Tool("view_textures", "Textures", "scene", T + "scene.viewport", "toggle_textures",
         "view_textures", short=u"Affiche / cache les textures dans le viewport (touche 6).",
         when=u"Pour vérifier les shaders ou alléger l'affichage.", how=u"Un clic (bascule).",
         level="safe", quick=True, keywords="textures viewport affichage"),
    Tool("view_wireframe", "Wire", "scene", T + "scene.viewport", "toggle_wireframe",
         "view_wireframe", short=u"Wireframe on shaded on / off.",
         when=u"Pour voir la densité du maillage ou les arêtes en set dress.",
         how=u"Un clic (bascule).", level="safe", quick=True, keywords="wireframe fil de fer"),
    Tool("view_xray", "X-Ray", "scene", T + "scene.viewport", "toggle_xray", "view_xray",
         short=u"Mode X-Ray (transparence) on / off.",
         when=u"Pour voir ce qui est caché derrière ou dans les objets.",
         how=u"Un clic (bascule).", level="safe", quick=True, keywords="xray transparence"),
    Tool("view_default_material", "Gris", "scene", T + "scene.viewport",
         "toggle_default_material", "view_default_mat",
         short=u"Matériau par défaut (gris) on / off : juger les formes sans les shaders.",
         when=u"Pour lire la composition et les volumes d'un set.", how=u"Un clic (bascule).",
         level="safe", quick=True, keywords="materiau defaut gris clay"),
    Tool("view_geometry_only", "Géo seule", "scene", T + "scene.viewport",
         "toggle_geometry_only", "view_geo_only",
         short=u"N'affiche que la géométrie (cache locators, curves, lights, caméras...).",
         when=u"Pour une vue propre en review ou en capture.", how=u"Un clic (bascule).",
         level="safe", quick=True, keywords="geometrie seulement show filtre"),
    Tool("view_lights", "Lumières", "scene", T + "scene.viewport", "toggle_lights",
         "view_lights", short=u"Éclairage du viewport par les lights de la scène (touche 7).",
         when=u"Pour un aperçu rapide du lighting dans le viewport.", how=u"Un clic (bascule).",
         level="safe", quick=True, keywords="lights eclairage viewport 7"),
    Tool("view_polycount", "Polys", "scene", T + "scene.viewport", "toggle_polycount",
         "view_polycount", short=u"Affiche / cache le compteur de polygones (HUD).",
         when=u"Pour surveiller le poids d'un asset ou d'un set.", how=u"Un clic (bascule).",
         level="safe", quick=True, keywords="polycount polygones hud triangles"),
    Tool("view_presentation", "Présentation", "scene", T + "scene.viewport",
         "toggle_presentation", "view_presentation",
         short=u"Vue propre en un clic : grille, HUD, manipulateurs, locators, lights, caméras, "
               u"curves et ViewCube cachés. Re-clic = tout revient.",
         when=u"Review avec le sup, capture d'écran, partage d'écran, playblast propre.",
         how=u"Un clic pour cacher, un clic pour revenir exactement comme avant.",
         level="safe", quick=True, keywords="presentation review capture propre grille hud"),
    Tool("view_frame_all", "Cadrer", "scene", T + "scene.viewport", "frame_all_views",
         "view_frame", short=u"Cadre la sélection (ou toute la scène) dans TOUTES les vues.",
         when=u"Quand tu as perdu un objet, ou après un import.",
         how=u"Un clic : toutes les vues visibles se recadrent.",
         level="safe", quick=True, keywords="frame cadrer focus f"),
]


def get_category(cat_id):
    for c in CATEGORIES:
        if c.id == cat_id:
            return c
    return None


# Gabarit v0.16 : la QUESTION à laquelle chaque outil répond, affichée sous son nom.
# L'artiste lit sa situation, pas une description technique.
QUESTIONS = {
    "health": u"Est-ce que ma scène est propre ?",
    "scene_doctor": u"Qu'est-ce qui ne va pas dans ma scène ou ma sélection ?",
    "renamer": u"Comment renommer tout ça d'un coup, proprement ?",
    "quick_sets": u"Comment retrouver cette sélection en un clic ?",
    "scene_setup": u"Ma scène a-t-elle la bonne hiérarchie de groupes ?",
    "setdress_organizer": u"Comment ranger ce set sans y passer l'après-midi ?",
    "group_per_asset": u"Comment mettre chaque asset dans son propre groupe ?",
    "transform_tools": u"Comment poser, aligner ou varier mes objets vite ?",
    "asset_layout": u"Comment passer mes assets en revue un par un ?",
    "color_tags": u"Comment repérer mes groupes d'un coup d'oeil ?",
    "texture_builder": u"Comment créer mes shaders Arnold depuis mes textures ?",
    "breakup_edges": u"Comment user les arêtes de ce shader ?",
    "grunge": u"Comment vieillir cet asset sans retoucher ses textures ?",
    "assign_by_name": u"Quel shader va sur quel mesh, automatiquement ?",
    "assign_plus": u"Comment mettre un shader sur ces objets, quoi qu'il arrive ?",
    "material_unifier": u"Comment nettoyer et fusionner les matériaux d'un import ?",
    "texture_manager": u"Mes textures sont-elles trouvées, avec le bon colorspace ?",
    "roughness_gamma": u"Comment rendre ces shaders plus ou moins brillants ?",
    "shader_preview": u"Comment voir d'un coup d'oeil où commence chaque matériau ?",
    "wetness": u"Comment mouiller cet asset sous la pluie ?",
    "fog_card": u"Comment poser une nappe de brume qui bouge ?",
    "fog_volume": u"Comment remplir mon décor de vraie brume en volume ?",
    "shader_library": u"Où sont mes shaders préférés ?",
    "uv_tools": u"Comment redresser ces UV ?",
    "ngon_fixer": u"Comment me débarrasser de ces n-gons ?",
    "grid_fill": u"Comment boucher ce trou avec des quads propres ?",
    "model_check": u"Est-ce que ce modèle est livrable ?",
    "examples": u"Comment on s'en sert, sur un exemple ?",
    "render_passes": u"Que devient chaque objet dans chacun de mes render layers ?",
    "brick_wall": u"Comment transformer ce volume en vrai mur de briques ?",
    "anti_tiling": u"Comment casser la répétition de cette texture ?",
    "tx_converter": u"Mes textures sont-elles prêtes pour Arnold (.tx) ?",
    "light_scatter": u"Comment disperser des lights sur ces objets ?",
    "light_tools": u"Comment régler toutes mes lights vite ?",
    "ingest": u"Comment importer cet asset propre, shaders compris ?",
    "save_incremental": u"Comment sauver une nouvelle version ?",
    "open_scene_folder": u"Où est le fichier de ma scène ?",
    "checklist": u"Est-ce que je n'ai rien oublié avant de livrer ?",
    "export_assets": u"Comment exporter chaque asset dans son propre fichier ?",
    "export_clean": u"Comment sortir cet asset du décor en fichier propre ?",
    "thumb_cam": u"Comment faire des vignettes propres de mes assets ?",
    "maya_clipboard": u"Comment copier ces objets dans une autre scène, proprement ?",
    "path_mapper": u"Comment remapper tous mes chemins d'un coup ?",
    "standin_tools": u"Comment passer ces assets en StandIns et les tenir à jour ?",
    "chains": u"Comment faire ma recette habituelle en un seul clic ?",
    "scene_diff": u"Qu'est-ce qui a changé depuis ma version d'avant ?",
    "settings": u"Comment adapter la toolbox à mes habitudes ?",
    "labo": u"Comment lancer mes propres scripts à l'essai ?",
    "crash_test": u"Comment éprouver la toolbox sur une scène piégée ?",
}


def question(tool_id):
    return QUESTIONS.get(tool_id, u"")


def all_tools():
    return list(TOOLS) + list(QUICK_ACTIONS) + list(VIEW_ACTIONS)


def get_tool(tool_id):
    for t in all_tools():
        if t.id == tool_id:
            return t
    return None


# Vocabulaire d'artiste env (v0.17, phase 4) : ce que tu TAPES quand tu ne connais pas le nom de l'outil.
# Ajouté aux mots-clés pour la recherche seulement (sans accents, minuscules).
JARGON = {
    "qa_combine": "canette couvercle morceaux un seul objet coller ensemble souder",
    "health": "sale propre ok pret nickel probleme erreur",
    "scene_doctor": "sale crade pourri lourd ralentit nettoyage menage",
    "assign_plus": "gris reste gris materiau marche pas couleur appliquer poser mettre un shader",
    "assign_by_name": "par nom automatique substance painter udim tuiles",
    "anti_tiling": "repetition se repete motif pattern carrelage visible casser",
    "wetness": "mouille pluie humide flaque sale traces",
    "fog_card": "brouillard brume fumee nuage nappe vapeur",
    "fog_volume": "brouillard brume volume fumee vallee foret rayons",
    "uv_tools": "uv tordu de travers damier deplie",
    "ngon_fixer": "plus de 4 cotes ngones triangles bizarre",
    "grid_fill": "trou boucher fermer",
    "model_check": "livrer pret publier qc verifier",
    "examples": "exemple demo tuto tutoriel montrer apprendre comment faire workflow scene type modele",
    "render_passes": "render layer calque rendu pass passes perdu collection matte trou noir holdout "
                     "ombre seule shadow persos decor fond separer compo",
    "brick_wall": "brique briques mur muret maconnerie facade pignon cheminee pave paves parpaing "
                  "appareillage panneresse boutisse joint mortier houdini scatter",
    "transform_tools": "poser au sol sol coller surface aleatoire disperser random tourner",
    "qa_bottom_pivot": "pivot en bas poser",
    "qa_to_origin": "remettre au centre 0 0 0",
    "group_per_asset": "un groupe par objet ranger kit",
    "setdress_organizer": "ranger outliner bordel organiser",
    "renamer": "noms renommer numeroter",
    "texture_manager": "texture manquante rose introuvable colorspace srgb raw",
    "path_mapper": "chemins casses relinker serveur lettre lecteur",
    "light_scatter": "fenetres allumees ville nuit guirlande lampadaires",
    "light_tools": "trop fort trop sombre exposure stops",
    "save_incremental": "version sauver v002",
    "qa_snapshot": "securite backup avant de tout casser",
    "ingest": "telecharge sketchfab kitbash importer propre",
    "export_assets": "bibliotheque un fichier par asset publier",
    "export_clean": "recuperer sortir asset scene decor propre pivot bas",
    "standin_tools": "alleger proxy ass lourd",
    "tx_converter": "rendu lent memoire tx",
    "shader_library": "mes shaders favoris verre metal",
    "color_tags": "couleur outliner reperer",
    "asset_layout": "planche review aligner presenter",
    "quick_sets": "memoriser selection retrouver faces",
    "qa_isolate": "isoler cacher le reste solo",
    "qa_render_region": "tester rendu zone",
}

# Outils devenus des onglets d'un autre (v0.16) : plus de carte dans leur catégorie (une seule porte),
# mais toujours trouvables par la recherche, épinglables et lançables seuls (étagères existantes).
INSIDE = {"assign_by_name": "assign_plus", "shader_library": "assign_plus"}


def fold(text):
    """Minuscules sans accents : 'Scène' et 'scene' se trouvent pareil."""
    import unicodedata
    text = unicodedata.normalize("NFKD", u"%s" % text)
    return u"".join(c for c in text if not unicodedata.combining(c)).lower()


def search(query, usage_data=None):
    """Outils qui contiennent TOUS les mots tapés (nom, résumé, quand, mots-clés, jargon, question).
    Classement : nom qui commence par la recherche, puis nom qui la contient, puis les plus lancés.
    Utilisé par la recherche ET par Entrée (le premier résultat est celui qu'on voit en haut)."""
    words = fold(query).split()
    if not words:
        return []
    q = u" ".join(words)
    out = []
    for i, t in enumerate(all_tools()):
        hay = fold(u" ".join([t.name, t.short, t.when, t.keywords, t.category, t.id,
                              JARGON.get(t.id, u""), QUESTIONS.get(t.id, u"")]))
        if all(w in hay for w in words):
            name = fold(t.name)
            first = 0 if name.startswith(q) else (1 if q in name else 2)
            uses = int((usage_data or {}).get("tools", {}).get(t.id, {}).get("count", 0))
            out.append(((first, -uses, i), t))
    out.sort(key=lambda x: x[0])
    return [t for _k, t in out]


def tools_in(cat_id):
    return [t for t in TOOLS if t.category == cat_id]
