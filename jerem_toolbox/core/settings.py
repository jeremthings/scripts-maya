# -*- coding: utf-8 -*-
"""
PARAMÈTRES - le registre des réglages génériques de la toolbox (une seule source de vérité).

Chaque réglage est déclaré UNE fois ici : clé, valeur par défaut, explication pour l'artiste,
outils qui l'utilisent. La page Paramètres (ui/settings_page.py) est construite à partir de
cette liste, et les outils lisent leurs réglages avec :

    from jerem_toolbox.core import settings
    settings.get("color_maps_role")        # -> "srgb" (ou ce que l'artiste a choisi)

Ajouter un réglage : un Setting(...) dans SETTINGS, puis le lire dans l'outil avec settings.get.
Les clés sont celles des préférences existantes : rien n'est perdu d'une version à l'autre.
"""
from __future__ import print_function


class Setting(object):
    def __init__(self, key, label, section, kind, default, help=u"", choices=None, used_by=()):
        self.key = key
        self.label = label
        self.section = section
        self.kind = kind            # bool | choice | int | path | text | action
        self.default = default
        self.help = help
        self.choices = choices or []   # [(valeur, libellé)]
        self.used_by = tuple(used_by)  # ids d'outils du registre


SECTIONS = [  # (id, titre, phrase d'intro)
    ("nomenclature", u"Nomenclature",
     u"Tes suffixes et tes règles de noms. Les outils qui créent, renomment et contrôlent les suivent."),
    ("shading", u"Shaders & textures",
     u"Colorspaces et reconnaissance des textures, pour tous les outils qui construisent des shaders."),
    ("hierarchy", u"Hiérarchie",
     u"L'organisation de scène attendue : vérifiée par le Scene Doctor, créée par Scene Setup."),
    ("safety", u"Sécurité",
     u"Snapshots et confirmations avant les gestes risqués."),
    ("folders", u"Dossiers",
     u"Les dossiers par défaut des outils (tu peux toujours en choisir un autre sur le moment)."),
    ("export", u"Export & versions",
     u"Formats de fichier et numérotation des versions."),
    ("gestures", u"Gestes rapides",
     u"Comment se comportent les actions en un clic (barre d'actions, Plus ▾, raccourcis)."),
    ("interface", u"Interface",
     u"Messages, aperçus et confort d'affichage."),
    ("backup", u"Sauvegarde des réglages",
     u"Exporter / importer TOUS tes réglages en JSON (nouveau poste, collègue, projet)."),
]

SETTINGS = [
    # ------------------------------------------------------------ shaders & textures
    Setting("color_maps_role", u"Colorspace des maps couleur", "shading", "choice", "srgb",
            u"BaseColor, Albedo, Emissive... Les maps de données (roughness, normal, metal) restent en Raw.",
            [("srgb", u"sRGB (textures classiques, Substance, Megascans)"),
             ("acescg", u"ACEScg (textures déjà converties en ACEScg)")],
            used_by=("assign_by_name", "ingest", "texture_manager", "scene_doctor")),
    Setting("texture_suffixes", u"Suffixes de textures (_D, _N, _R...)", "shading", "action", None,
            u"La table qui dit qu'un fichier « _N » est une normal (donnée) et « _D » une couleur.",
            used_by=("texture_manager", "scene_doctor", "assign_by_name", "ingest")),
    # ------------------------------------------------------------ hierarchie
    Setting("hierarchy_preset", u"Hiérarchie de référence", "hierarchy", "choice", "set_dress.json",
            u"Le preset Scene Setup que la scène doit suivre (contrôle « Hiérarchie » du Scene Doctor).",
            [], used_by=("scene_setup", "scene_doctor")),
    Setting("hierarchy_no_root_mesh", u"Interdire les meshes à la racine de la scène", "hierarchy", "bool",
            True, u"Un mesh doit toujours être dans un groupe.", used_by=("scene_doctor",)),
    Setting("hierarchy_strict", u"Signaler les groupes racine hors du preset", "hierarchy", "bool", True,
            u"Tout groupe de premier niveau qui n'est pas dans la hiérarchie de référence est signalé.",
            used_by=("scene_doctor",)),
    # ------------------------------------------------------------ securite
    Setting("snapshot_before_danger", u"Snapshot avant un outil « SAUVEGARDE AVANT »", "safety", "choice",
            "ask", u"Copie de secours de la scène avant les outils qui suppriment ou fusionnent.",
            [("ask", u"Demander"), ("always", u"Toujours"), ("never", u"Jamais")],
            used_by=("scene_doctor", "material_unifier", "chains")),
    Setting("snapshot_location", u"Où ranger les snapshots", "safety", "choice", "scene",
            u"À côté de la scène (dossier _snapshots) ou dans ton dossier perso.",
            [("scene", u"Dossier de la scène / _snapshots"), ("user", u"Documents/maya/jerem_toolbox/snapshots")],
            used_by=("qa_snapshot", "chains")),
    Setting("chain_snapshot_default", u"Snapshot des nouveaux enchaînements", "safety", "choice", "auto",
            u"Valeur de départ de l'option Snapshot quand tu crées un enchaînement.",
            [("auto", u"Si une étape est risquée"), ("always", u"Toujours"), ("never", u"Jamais")],
            used_by=("chains",)),
    Setting("confirm_whole_scene", u"Confirmer quand rien n'est sélectionné (= toute la scène)", "safety",
            "bool", True, u"Renamer et passes de nettoyage demandent avant de toucher toute la scène.",
            used_by=("renamer", "settings")),
    # ------------------------------------------------------------ dossiers
    Setting("shader_library_dir", u"Bibliothèque de shaders", "folders", "path", "",
            u"Vide = dossier shader_library/ du dépôt.", used_by=("shader_library",)),
    Setting("standin_dir", u"Dossier des .ass", "folders", "path", "", used_by=("standin_tools",)),
    Setting("ingest_export_dir", u"Export des assets ingérés", "folders", "path", "", used_by=("ingest",)),
    Setting("osl_dir", u"Dossier des shaders OSL", "folders", "path", "", used_by=("anti_tiling",)),
    Setting("labo_dir", u"Dossier Labo (tes scripts à l'essai)", "folders", "path", "",
            u"Vide = Documents/maya/jerem_toolbox/labo. Peut être un dossier partagé avec l'équipe.",
            used_by=("labo",)),
    # ------------------------------------------------------------ export
    Setting("export_file_type", u"Format des exports Maya", "export", "choice", "mayaAscii",
            u".ma (texte : lisible, nettoyable, comparable) ou .mb (binaire : plus compact).",
            [("mayaAscii", u".ma (Maya ASCII, conseillé)"), ("mayaBinary", u".mb (Maya Binary)")],
            used_by=("export_assets", "ingest")),
    Setting("version_padding", u"Chiffres des versions (_v001)", "export", "int", 3,
            u"Nombre de chiffres des nouvelles versions (StandIns, Save +1 d'une scène sans version).",
            used_by=("standin_tools", "save_incremental")),
    Setting("standin_compress", u"StandIns compressés (.ass.gz) par défaut", "export", "bool", False,
            u"Plus petits sur le disque, un peu plus lents à lire.", used_by=("standin_tools",)),
    # ------------------------------------------------------------ interface
    Setting("viewport_messages", u"Messages dans le viewport", "interface", "bool", True,
            u"Les bulles vertes / jaunes en haut du viewport. Le Script Editor garde tout de toute façon.",
            used_by=()),
    Setting("health_auto", u"Pastille Santé automatique", "interface", "bool", True,
            u"Recalcule la pastille Santé à l'ouverture de la toolbox, d'une scène et à chaque sauvegarde "
            u"(contrôles rapides, une seconde au plus). Décoche sur une machine très lente.", used_by=("health",)),
    Setting("combine_pivot", u"Combiner : où mettre le pivot", "gestures", "choice", "center",
            u"Au centre du mesh combiné, ou là où était le pivot du PREMIER objet sélectionné (utile quand "
            u"ce pivot était posé exprès : bas de l'asset, charnière...).",
            [("center", u"Recentré sur le résultat"), ("first", u"Pivot du 1er sélectionné")],
            used_by=("qa_combine",)),
    Setting("animations", u"Animations de l'interface", "interface", "bool", True,
            u"Les petits fils lumineux qui montrent qu'une action a abouti (Labo pour l'instant). Ils ne bougent "
            u"que pendant l'action (moins d'une seconde) ; décoche sur une machine lente ou en bureau à distance.",
            used_by=("labo",)),
    Setting("usage_count", u"Compter mes lancements d'outils (local)", "interface", "bool", True,
            u"Un petit fichier (~4 Ko) dans ton dossier perso : une ligne par outil, jamais envoyé nulle "
            u"part. Sert à ranger les outils oubliés et à te proposer des épingles.", used_by=()),
    Setting("usage_tidy", u"Ranger les outils pas ouverts depuis 30 jours", "interface", "bool", True,
            u"Ils passent dans « Rarement utilisés », en bas de leur catégorie (un clic pour les voir). "
            u"Rien n'est supprimé ; favoris et épingles ne sont jamais rangés. Rien ne bouge le 1er mois.",
            used_by=()),
    Setting("usage_reset", u"Effacer mes statistiques d'usage", "interface", "action", None,
            u"Repart de zéro : plus rien n'est rangé pendant 30 jours.", used_by=()),
    Setting("shelf_reset", u"Remettre les boutons d'étagère", "interface", "action", None,
            u"Repose les boutons de l'étagère JeremToolbox (toolbox, Modeling, Assign+, Santé, Save +1, "
            u"Ingest, Brick Wall). Tes autres boutons restent.", used_by=()),
    Setting("help_gifs", u"Aperçus animés (GIF) dans l'aide", "interface", "bool", True,
            u"Désactive-les sur une machine lente ou en partage d'écran.", used_by=()),
]
BY_KEY = {s.key: s for s in SETTINGS}


def get(key, default=None):
    """Valeur d'un réglage (préférences de l'artiste, sinon défaut déclaré ici)."""
    s = BY_KEY.get(key)
    dflt = s.default if s is not None else default
    try:
        from jerem_toolbox.core import prefs
        v = prefs.get(key, None)
    except Exception:
        v = None
    if v is None or (s is not None and s.kind == "choice" and s.choices and
                     v not in [c[0] for c in s.choices]):
        return dflt
    if s is not None and s.kind == "int":
        try:
            return int(v)
        except (TypeError, ValueError):
            return dflt
    if s is not None and s.kind == "bool" and not isinstance(v, bool):
        return dflt
    return v


def set(key, value):  # noqa: A001 - API voulue simple
    from jerem_toolbox.core import prefs
    prefs.set(key, value)


def reset(keys=None):
    """Remet des réglages (ou tous) à leur valeur par défaut."""
    import maya.cmds as cmds
    from jerem_toolbox.core import prefs
    for k in (keys or [s.key for s in SETTINGS] + ["nomenclature"]):
        var = prefs.PREFIX + k
        if cmds.optionVar(exists=var):
            cmds.optionVar(remove=var)


def section_settings(section_id):
    return [s for s in SETTINGS if s.section == section_id]


def hierarchy_choices():
    """[(id, nom)] des presets Scene Setup disponibles."""
    try:
        from jerem_toolbox.tools.scene import scene_setup
        return [(k, data.get("name", k)) for k, (_p, data) in sorted(scene_setup.list_presets().items())]
    except Exception:
        return [("set_dress.json", u"Set Dress")]


def choices(key):
    """Choix d'un réglage (dynamiques pour la hiérarchie)."""
    if key == "hierarchy_preset":
        return hierarchy_choices()
    return BY_KEY[key].choices
