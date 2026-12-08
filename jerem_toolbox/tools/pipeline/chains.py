# -*- coding: utf-8 -*-
"""
Enchaînements - enchaîner plusieurs outils de la toolbox en UN clic (et un seul Ctrl+Z).

Une recette de docs/RECETTES.md qui se lance toute seule :

    « Nettoyer un import »  =  Noms propres -> Historique -> Freeze -> Pivot en bas
                               -> Model Check (s'arrête s'il y a des erreurs) -> Scene Doctor (sûr)

    - Chaque étape est un outil de la toolbox, utilisé SANS fenêtre, sur la sélection de départ
      (les étapes « Sélectionner... » changent la sélection de travail pour la suite).
    - Étapes « barrière » (Model Check, Bloquer si...) : arrêtent l'enchaînement s'il y a un
      problème, avec le message. Étape « Pause » : te demande de regarder avant de continuer.
    - Un snapshot de la scène est fait avant (automatique si une étape est risquée).
    - Tout l'enchaînement s'annule d'un seul Ctrl+Z (option).
    - Enchaînements fournis : jerem_toolbox/data/chains/*.json (lecture seule : « Dupliquer »).
      Les tiens : Documents/maya/jerem_toolbox/chains/*.json (exportables, partageables).
    - Script / étagère :  jerem_toolbox.run_chain("Nettoyer un import")

Sécurité : un enchaînement ne contient QUE des étapes de cette liste (pas de code libre dans le
JSON). v0.27 : l'étape « Mon script » lance un FICHIER .py / .mel de ton disque ; à l'import d'un
enchaînement de collègue, chaque script qu'il lance est signalé.

Contrat d'un script (.py) appelé avec une fonction :  def run(selection): ...
    retour None / True -> ok ; une phrase -> ok + la phrase au journal ; False -> arrête l'enchaînement ;
    ("warn" | "stop" | "error", "message") -> ce statut.
"""
from __future__ import print_function

import io
import json
import os
import re
import time

TOOL = "Enchaînements"
FORMAT = "jerem_toolbox_chain"
HERE = os.path.dirname(os.path.abspath(__file__))
BUILTIN_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "chains")


class Step(object):
    def __init__(self, id, label, group, func, params=(), level="edit", help="", selects=False):
        self.id = id
        self.label = label
        self.group = group
        self.func = func            # nom d'une fonction _s_<id> de ce module
        self.params = list(params)  # [(cle, libelle, type, defaut, choix)]
        self.level = level          # safe | edit | danger
        self.help = help
        self.selects = selects      # change la selection de travail


def _p(key, label, kind, default, choices=None):
    return (key, label, kind, default, choices)


SD_FIXES = [("unused_shading", u"Shaders / SG inutilisés"), ("empty_namespaces", u"Namespaces vides"),
            ("empty_layers", u"Display layers vides"), ("empty_groups", u"Groupes vides"),
            ("pasted", u"Noms pasted__"), ("shape_names", u"Shapes mal nommées"),
            ("duplicate_names", u"Noms en double"), ("empty_uv_sets", u"UV sets vides"),
            ("unknown_nodes", u"Noeuds inconnus"), ("unknown_plugins", u"Plugins inconnus"),
            ("turtle", u"Noeuds Turtle"), ("suspect_scripts", u"Script nodes suspects"),
            ("orphan_intermediates", u"Shapes intermédiaires orphelines"),
            ("bad_colorspace", u"Colorspaces suspects")]
SD_GATES = [("missing_textures", u"Textures introuvables"), ("suspect_scripts", u"Script nodes suspects"),
            ("no_shader", u"Objets sans shader"), ("no_uvs", u"Meshes sans UV"),
            ("unloaded_refs", u"Références déchargées"), ("ngons", u"N-gons"),
            ("duplicate_names", u"Noms en double"), ("bad_colorspace", u"Colorspaces suspects")]
MC_PROFILES = [(u"Asset set dress", u"Asset set dress"),
               (u"Livraison modeling (strict)", u"Livraison modeling (strict)"),
               (u"Temps réel / jeu", u"Temps réel / jeu"), (u"Essentiel (rapide)", u"Essentiel (rapide)")]

STEPS = [
    # ------------------------------------------------------------ selection
    Step("sel_meshes", u"Sélection : ses meshes (enfants compris)", u"Sélection", "_s_sel_meshes",
         level="safe", selects=True,
         help=u"Remplace la sélection par tous les meshes qu'elle contient (groupes ouverts)."),
    Step("sel_all_meshes", u"Sélection : tous les meshes de la scène", u"Sélection", "_s_sel_all_meshes",
         level="safe", selects=True),
    Step("sel_top_groups", u"Sélection : groupes de premier niveau", u"Sélection", "_s_sel_top_groups",
         level="safe", selects=True, help=u"Utile avant Export par Asset."),
    Step("sel_pattern", u"Sélection : par nom", u"Sélection", "_s_sel_pattern",
         [_p("pattern", u"Motif (ex : *_GEO, Rock*)", "str", "*_GEO")], level="safe", selects=True),
    # ------------------------------------------------------------ nettoyage
    Step("clean_names", u"Noms propres (pasted__, FBXASC, shapes)", u"Nettoyage", "_s_clean_names"),
    Step("delete_history", u"Supprimer l'historique", u"Nettoyage", "_s_delete_history"),
    Step("freeze", u"Freeze transforms", u"Nettoyage", "_s_freeze"),
    Step("center_pivot", u"Pivot au centre", u"Nettoyage", "_s_center_pivot"),
    Step("sanitize_names", u"Nomenclature : appliquer (sanitize)", u"Nettoyage", "_s_sanitize_names",
         [_p("shading", u"Shaders et SG compris", "bool", True)],
         help=u"Renomme selon Paramètres > Nomenclature : suffixes, variantes, numéros, SG = shader."),
    Step("bottom_pivot", u"Pivot en bas", u"Nettoyage", "_s_bottom_pivot"),
    Step("sd_safe", u"Scene Doctor : tout réparer (sûr)", u"Nettoyage", "_s_sd_safe",
         [_p("only_selection", u"Seulement la sélection (rien = toute la scène)", "bool", False)], level="danger",
         help=u"Les réparations « sûres » du Scene Doctor (poids mort, noms, virus...)."),
    Step("sd_fix", u"Scene Doctor : réparer un contrôle", u"Nettoyage", "_s_sd_fix",
         [_p("check", u"Contrôle", "choice", "unused_shading", SD_FIXES)], level="danger"),
    # ------------------------------------------------------------ modeling
    Step("ngon_convert", u"NGon Fixer : convertir les n-gons", u"Modeling", "_s_ngon_convert",
         [_p("rotate", u"Tourner le motif d'un cran", "bool", False)]),
    Step("uv_arrange", u"UV : ranger les îles dans 0-1", u"Modeling", "_s_uv_arrange"),
    Step("model_check", u"Model Check (barrière)", u"Contrôle", "_s_model_check",
         [_p("profile", u"Profil", "choice", u"Asset set dress", MC_PROFILES),
          _p("stop", u"S'arrêter s'il y a des erreurs", "bool", True)], level="safe",
         help=u"Contrôle qualité de la sélection ; arrête l'enchaînement s'il trouve des erreurs."),
    # ------------------------------------------------------------ shading / set dress
    Step("smart_assign", u"Smart Assign : shaders par nom de mesh", u"Shading", "_s_smart_assign",
         [_p("only_selection", u"Seulement dans la sélection", "bool", True)]),
    Step("fix_colorspaces", u"Colorspaces : corriger (données Raw, couleur sRGB)", u"Shading",
         "_s_fix_colorspaces"),
    Step("group_smart", u"Grouper (nom deviné, pivot en bas)", u"Set dress", "_s_group_smart",
         selects=True),
    Step("combine", u"Combiner (nom du 1er, sans groupe vide)", u"Set dress", "_s_combine",
         selects=True),
    Step("drop_ground", u"Poser au sol (Y = hauteur)", u"Set dress", "_s_drop_ground",
         [_p("height", u"Hauteur", "float", 0.0)]),
    # ------------------------------------------------------------ controle
    Step("sd_gate", u"Bloquer si... (Scene Doctor)", u"Contrôle", "_s_sd_gate",
         [_p("check", u"Problème", "choice", "missing_textures", SD_GATES)], level="safe",
         help=u"Arrête l'enchaînement si le Scene Doctor trouve ce problème."),
    Step("pause", u"Pause : vérifier avant de continuer", u"Contrôle", "_s_pause",
         [_p("message", u"Message", "str", u"Vérifie le résultat avant la suite.")], level="safe",
         help=u"Fenêtre « Continuer / Arrêter ». La scène reste manipulable dans le viewport après."),
    # ------------------------------------------------------------ pipeline
    Step("snapshot", u"Snapshot de la scène", u"Pipeline", "_s_snapshot", level="safe"),
    Step("save_plus", u"Save +1", u"Pipeline", "_s_save_plus", level="safe"),
    Step("export_assets", u"Export par Asset (sélection)", u"Pipeline", "_s_export_assets",
         [_p("folder", u"Dossier (vide = dernier utilisé)", "path", u""),
          _p("zero", u"Recentrer à l'origine", "bool", True),
          _p("skip_existing", u"Ne pas réécrire les fichiers à jour", "bool", False)], level="safe"),
    Step("export_clean", u"Asset propre : exporter la sélection (copie nettoyée)", u"Pipeline", "_s_export_clean",
         [_p("folder", u"Dossier (vide = le dernier, demandé la 1re fois)", "path", u""),
          _p("pivot", u"Pivot posé en 0,0,0", "choice", "bottom", [("bottom", u"en bas au centre"),
                                                                    ("center", u"au centre")]),
          _p("keep_rx", u"Garder la rotation X (ex. Sketchfab -90)", "bool", True),
          _p("keep_ry", u"Garder la rotation Y", "bool", False),
          _p("keep_rz", u"Garder la rotation Z", "bool", False),
          _p("names", u"Noms propres", "bool", True),
          _p("nomenclature", u"Nomenclature (objets)", "bool", True),
          _p("shaders", u"Shaders et SG à la nomenclature (fichier seulement)", "bool", True),
          _p("absolute", u"Chemins de textures en absolu", "bool", True),
          _p("copy_textures", u"Copier les textures à côté", "bool", False),
          _p("per_child", u"Un groupe = un fichier par enfant", "bool", False),
          _p("overwrite", u"Écraser les fichiers existants (sinon Nom_2.ma)", "bool", False),
          _p("single_file", u"Tout dans un seul fichier (disposition gardée)", "bool", False)], level="safe",
         help=u"Noms + nomenclature, historique, pivot, origine, freeze, puis export : sur une COPIE de chaque "
              u"asset sélectionné. Ta scène ne bouge pas (vérifié après chaque fichier)."),
    Step("path_map", u"Path Mapper : remapper avec ma table", u"Pipeline", "_s_path_map",
         [_p("only_existing", u"Seulement si le nouveau fichier existe", "bool", True)],
         help=u"Applique la table de règles du Path Mapper (textures, StandIns, caches, IES)."),
    Step("standin_latest", u"StandIns : passer à la dernière version", u"Pipeline", "_s_standin_latest"),
    Step("frame_all", u"Cadrer dans tous les viewports", u"Vue", "_s_frame_all", level="safe"),
    # ------------------------------------------------------------ v0.27
    Step("breakup", u"Breakup Edges : usure sur la sélection", u"Shading", "_s_breakup",
         [_p("preset", u"Preset", "choice", "moyen", [("leger", u"Léger"), ("moyen", u"Moyen"),
                                                       ("abime", u"Abîmé")]),
          _p("mix", u"Mix (0 à 1)", "float", 1.0)],
         help=u"Ajoute (ou règle) le breakup sur les shaders de la sélection."),
    Step("diff_report", u"Rapport de modifs (vs version d'avant)", u"Pipeline", "_s_diff_report",
         [_p("against", u"Comparer avec", "choice", "previous", [("previous", u"la version d'avant (_v011)"),
                                                                  ("saved", u"le fichier sauvé sur le disque")])],
         level="safe",
         help=u"Écrit un rapport HTML lisible à côté de la scène (dossier _rapports) et le résume au journal."),
    Step("script", u"Mon script (.py / .mel)", u"Mes scripts", "_s_script",
         [_p("path", u"Fichier", "file", u""),
          _p("func", u"Fonction à appeler (vide = tout le fichier)", "str", u""),
          _p("keep_sel", u"Garder sa sélection pour la suite", "bool", False)],
         help=u"Lance un de TES scripts. {mes_scripts} = Documents/maya/jerem_toolbox/scripts. "
              u"Fonction run(selection) : retourne False pour arrêter l'enchaînement."),
]
BY_ID = {s.id: s for s in STEPS}
# carte d'outil de la toolbox -> étape (clic droit sur une carte : « Ajouter comme étape »)
STEP_FOR_TOOL = {
    "qa_clean_names": "clean_names", "qa_delete_history": "delete_history", "qa_freeze": "freeze",
    "qa_center_pivot": "center_pivot", "qa_bottom_pivot": "bottom_pivot", "qa_group_smart": "group_smart",
    "qa_combine": "combine",
    "qa_snapshot": "snapshot", "save_incremental": "save_plus", "scene_doctor": "sd_safe",
    "model_check": "model_check", "ngon_fixer": "ngon_convert", "assign_by_name": "smart_assign",
    "path_mapper": "path_map", "standin_tools": "standin_latest", "export_assets": "export_assets",
    "export_clean": "export_clean",
    "view_frame_all": "frame_all", "uv_tools": "uv_arrange", "texture_manager": "fix_colorspaces",
    "renamer": "sanitize_names", "settings": "sanitize_names",
}
GROUP_ORDER = (u"Sélection", u"Nettoyage", u"Modeling", u"Shading", u"Set dress", u"Contrôle",
               u"Pipeline", u"Vue", u"Mes scripts")
EXAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data", "scripts_exemples")
SCRIPT_EXT = (".py", ".mel")


# =========================================================================== pur (teste)
# étapes qui, sans sélection, passent sur TOUTE la scène (voulu, mais jamais par accident)
WIDE_WHEN_EMPTY = ("clean_names", "sanitize_names", "standin_latest")


def wide_without_selection(chain, has_selection):
    """Libellés des étapes qui partiraient sur toute la scène faute de sélection (avant toute étape qui
    sélectionne). [] = rien à demander. Pur."""
    if has_selection:
        return []
    out = []
    for s in chain.get("steps") or []:
        if not s.get("enabled", True) or s.get("step") not in BY_ID:
            continue
        if BY_ID[s["step"]].selects:
            break                      # une étape choisit la sélection : la suite travaille dessus
        if s["step"] in WIDE_WHEN_EMPTY:
            out.append(BY_ID[s["step"]].label)
    return out


def confirm_wide(chain):
    """Rien de sélectionné et une étape partirait sur toute la scène : on demande. True = lancer."""
    import maya.cmds as cmds
    wide = wide_without_selection(chain, bool(_sel()))
    if not wide:
        return True
    try:
        if cmds.about(batch=True):
            return True
    except Exception:
        pass
    from jerem_toolbox.core.maya_utils import confirm
    return confirm(u"« %s »" % chain.get("name", u""),
                   u"Rien n'est sélectionné : ces étapes vont travailler sur TOUTE la scène :\n\n  - %s\n\n"
                   u"Continuer quand même ? (un Ctrl+Z annule tout)" % u"\n  - ".join(wide),
                   ok=u"Toute la scène", cancel=u"Annuler")


def default_params(step_id):
    return {k: d for k, _l, _t, d, _c in BY_ID[step_id].params}


def validate(chain):
    """(chaîne propre, [avertissements]) : étapes inconnues retirées, paramètres complétés."""
    warnings = []
    if not isinstance(chain, dict) or chain.get("format") != FORMAT:
        raise ValueError(u"Ce fichier n'est pas un enchaînement de la Jerem Toolbox.")
    steps = []
    for raw in chain.get("steps") or []:
        sid = (raw or {}).get("step")
        if sid not in BY_ID:
            warnings.append(u"étape inconnue ignorée : %s" % sid)
            continue
        params = default_params(sid)
        for k, v in ((raw.get("params") or {}).items()):
            if k in params:
                params[k] = v
        steps.append({"step": sid, "enabled": bool(raw.get("enabled", True)), "params": params})
    clean = {"format": FORMAT, "name": (chain.get("name") or u"Sans nom").strip(),
             "description": chain.get("description") or u"",
             "undo_single": bool(chain.get("undo_single", True)),
             "snapshot": chain.get("snapshot") if chain.get("snapshot") in ("auto", "always", "never") else "auto",
             "stop_on_error": bool(chain.get("stop_on_error", True)),
             "steps": steps}
    return clean, warnings


def new_chain(name=u"Nouvel enchaînement"):
    try:
        from jerem_toolbox.core import settings
        snap = settings.get("chain_snapshot_default")
    except Exception:
        snap = "auto"
    return validate({"format": FORMAT, "name": name, "steps": [], "snapshot": snap})[0]


def needs_snapshot(chain):
    mode = chain.get("snapshot", "auto")
    if mode == "always":
        return True
    if mode == "never":
        return False
    return any(BY_ID[s["step"]].level == "danger" for s in chain["steps"] if s["enabled"])


def step_summary(step):
    """« Pivot en bas » ou « Model Check (barrière) - Profil : Asset set dress »."""
    st = BY_ID[step["step"]]
    if st.id == "script":
        p = step["params"]
        name = os.path.basename((p.get("path") or u"").replace("\\", "/")) or u"(aucun fichier)"
        return u"Script : %s%s" % (name, u"  ->  %s()" % p["func"] if p.get("func") else u"")
    bits = []
    for k, lab, kind, _d, choices in st.params:
        v = step["params"].get(k)
        if kind == "bool":
            if v:
                bits.append(lab)
            continue
        if kind == "choice":
            v = dict(choices).get(v, v)
        if v not in (None, u""):
            bits.append(u"%s : %s" % (lab.split(" (")[0], v))
    return st.label + (u"  -  " + u", ".join(bits) if bits else u"")


def file_name(name):
    base = re.sub(r"[^\w\-]+", "_", name, flags=re.UNICODE).strip("_") or "enchainement"
    return base + ".json"


# =========================================================================== stockage
def user_dir():
    from jerem_toolbox.core import prefs
    d = os.path.join(prefs.user_dir(), "chains").replace("\\", "/")
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


def _read(path):
    with io.open(path, "r", encoding="utf-8") as f:
        return json.loads(f.read())


def load_all():
    """[chaîne] : fournies (builtin=True) puis les tiennes. Les tiennes gagnent à nom égal."""
    out = {}
    for folder, builtin in ((BUILTIN_DIR, True), (user_dir(), False)):
        if not os.path.isdir(folder):
            continue
        for f in sorted(os.listdir(folder)):
            if not f.lower().endswith(".json"):
                continue
            path = os.path.join(folder, f)
            try:
                chain, _w = validate(_read(path))
            except (ValueError, IOError, OSError) as e:
                print("[%s] %s ignoré : %s" % (TOOL, f, e))
                continue
            chain["builtin"] = builtin
            chain["path"] = path.replace("\\", "/")
            out[chain["name"]] = chain
    # fournis : dans l'ordre de travail (01_, 02_...) ; les tiens : par nom
    return sorted(out.values(), key=lambda c: (not c["builtin"],
                                               os.path.basename(c["path"]).lower() if c["builtin"]
                                               else c["name"].lower()))


def find(name):
    for c in load_all():
        if c["name"] == name:
            return c
    return None


def save(chain, path=None):
    from jerem_toolbox.core import settings_io
    clean, _w = validate(dict(chain, format=FORMAT))
    path = path or os.path.join(user_dir(), file_name(clean["name"]))
    settings_io.write_json(path, clean)
    return path.replace("\\", "/")


def delete(chain):
    if chain.get("builtin") or not chain.get("path"):
        return False
    try:
        os.remove(chain["path"])
        return True
    except OSError:
        return False


def import_file(path):
    chain, warnings = validate(_read(path))
    warnings += script_warnings(chain)
    return save(chain), warnings


def script_warnings(chain):
    """Un enchaînement importé qui lance des scripts : on le dit, script par script. (Pur : testé.)"""
    return [u"lance le script %s : vérifie-le avant" % (s["params"].get("path") or u"?")
            for s in chain.get("steps", []) if s.get("step") == "script"]


def scripts_dir():
    from jerem_toolbox.core import prefs
    d = os.path.join(prefs.user_dir(), "scripts").replace("\\", "/")
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            pass
    return d


def resolve_path(path, mes_scripts=None, exemples=EXAMPLES_DIR):
    """{mes_scripts}/x.py et {exemples}/x.py -> chemin réel. (Pur : testé.)"""
    path = (path or u"").strip().strip('"')
    if u"{mes_scripts}" in path:
        path = path.replace(u"{mes_scripts}", mes_scripts if mes_scripts is not None else scripts_dir())
    path = path.replace(u"{exemples}", exemples)
    return os.path.normpath(os.path.expanduser(path)).replace("\\", "/") if path else u""


def short_path(path, mes_scripts=None, exemples=EXAMPLES_DIR):
    """Inverse de resolve_path : un chemin dans Mes scripts devient {mes_scripts}/x.py (portable)."""
    p = os.path.normpath(path).replace("\\", "/")
    for token, base in ((u"{exemples}", exemples), (u"{mes_scripts}", mes_scripts)):
        if base:
            b = os.path.normpath(base).replace("\\", "/").rstrip("/") + "/"
            if p.lower().startswith(b.lower()):
                return token + "/" + p[len(b):]
    return p


def list_scripts(folder):
    if not folder or not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(SCRIPT_EXT) and not f.startswith("_"))


def script_result(ret):
    """Ce que retourne la fonction d'un script -> (statut, message). (Pur : testé.)"""
    if ret is None or ret is True:
        return "ok", u"fait"
    if ret is False:
        return "stop", u"le script a demandé l'arrêt"
    if isinstance(ret, (tuple, list)) and len(ret) == 2 and ret[0] in ("ok", "warn", "stop", "error"):
        return ret[0], u"%s" % ret[1]
    return "ok", u"%s" % ret


# =========================================================================== étapes
def _sel():
    import maya.cmds as cmds
    return cmds.ls(selection=True, long=True) or []


def _need_sel():
    return None if _sel() else ("warn", u"rien de sélectionné, étape sautée")


def _s_sel_meshes(_p):
    from jerem_toolbox.tools.modeling import model_check
    trs = model_check.targets(_sel() or None)
    import maya.cmds as cmds
    cmds.select(trs, replace=True) if trs else cmds.select(clear=True)
    return "ok", u"%d mesh(es)" % len(trs)


def _s_sel_all_meshes(_p):
    from jerem_toolbox.tools.modeling import model_check
    import maya.cmds as cmds
    trs = model_check.targets([])
    cmds.select(trs, replace=True) if trs else cmds.select(clear=True)
    return "ok", u"%d mesh(es)" % len(trs)


def _s_sel_top_groups(_p):
    import maya.cmds as cmds
    skip = {"|persp", "|top", "|front", "|side"}
    tops = [n for n in cmds.ls(assemblies=True, long=True) or [] if n not in skip]
    cmds.select(tops, replace=True) if tops else cmds.select(clear=True)
    return "ok", u"%d groupe(s)" % len(tops)


def _s_sel_pattern(p):
    import maya.cmds as cmds
    found = cmds.ls(p.get("pattern") or "*", type="transform", long=True) or []
    cmds.select(found, replace=True) if found else cmds.select(clear=True)
    return ("ok" if found else "warn"), u"%d objet(s)" % len(found)


def _qa(name):
    def run(_p):
        skip = _need_sel()
        if skip:
            return skip
        from jerem_toolbox.tools.scene import quick_actions as qa
        getattr(qa, name)()
        return "ok", u"%d objet(s)" % len(_sel())
    return run


_s_delete_history = _qa("delete_history")
_s_freeze = _qa("freeze_transforms")
_s_center_pivot = _qa("center_pivot")
_s_bottom_pivot = _qa("bottom_pivot")


def _s_clean_names(_p):
    from jerem_toolbox.tools.scene import quick_actions as qa
    qa.clean_import_names()
    return "ok", u"sélection" if _sel() else u"toute la scène"


def _s_group_smart(_p):
    skip = _need_sel()
    if skip:
        return skip
    from jerem_toolbox.tools.scene import quick_actions as qa
    g = qa.group_smart()
    return "ok", g.split("|")[-1] if g else u"-"


def _s_combine(_p):
    skip = _need_sel()
    if skip:
        return skip
    from jerem_toolbox.tools.scene import quick_actions as qa
    res = qa.smart_combine()
    return ("ok", res.split("|")[-1]) if res else ("skip", u"moins de 2 meshes")


def _s_sanitize_names(p):
    from jerem_toolbox.core import nomenclature
    import maya.cmds as cmds
    roots = cmds.ls(selection=True, long=True, type="transform") or None
    rows = nomenclature.plan(nomenclature.scene_nodes(roots, shading=bool(p.get("shading", True))))
    n = nomenclature.apply(rows)
    return "ok", u"%d nom(s) remis à la nomenclature%s" % (n, u"" if roots else u" (toute la scène)")


def _s_sd_safe(p):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    roots = sd.scope_from_selection() if p.get("only_selection") else None
    done = sd.fix_all_safe(report=False, roots=roots)
    return "ok", u"%d réparation(s)%s" % (sum(v or 0 for v in done.values()), u" (sélection)" if roots else u"")


def _s_sd_fix(p):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    c = sd.get_check(p.get("check"))
    if c is None or not c.fix:
        return "error", u"contrôle inconnu : %s" % p.get("check")
    nodes = c.find() or []
    n = c.fix(nodes) if nodes else 0
    return "ok", u"%s : %d" % (c.label, n or 0)


def _s_fix_colorspaces(_p):
    return _s_sd_fix({"check": "bad_colorspace"})


def _s_sd_gate(p):
    from jerem_toolbox.tools.scene import scene_doctor as sd
    c = sd.get_check(p.get("check"))
    if c is None:
        return "error", u"contrôle inconnu : %s" % p.get("check")
    n, _nodes = sd.run_check(c.id)
    if n:
        return "stop", u"%s : %d trouvé(s). Ouvre le Scene Doctor." % (c.label, n)
    return "ok", u"%s : aucun" % c.label


def _s_ngon_convert(p):
    skip = _need_sel()
    if skip:
        return skip
    from jerem_toolbox.tools.modeling import ngon_fixer
    total, q, t = ngon_fixer.convert(1 if p.get("rotate") else 0)
    return "ok", u"%d n-gon(s) converti(s), %d triangle(s)" % (total, t)


def _s_uv_arrange(_p):
    skip = _need_sel()
    if skip:
        return skip
    from jerem_toolbox.tools.modeling import uv_tools
    uv_tools.arrange_shells()
    return "ok", u"îles rangées"


def _s_model_check(p):
    from jerem_toolbox.tools.modeling import model_check
    errors, msg = model_check.gate(p.get("profile") or model_check.DEFAULT_PROFILE, _sel() or None)
    if errors and p.get("stop", True):
        return "stop", msg + u". Ouvre Model Check pour voir le détail."
    return ("warn" if errors else "ok"), msg


def _s_smart_assign(p):
    import maya.cmds as cmds
    from jerem_toolbox.tools.shading import assign_by_name
    roots = cmds.ls(selection=True, long=True, type="transform") if p.get("only_selection", True) else None
    if p.get("only_selection", True) and not roots:
        return "warn", u"rien de sélectionné, étape sautée (case « seulement dans la sélection »)"
    plan = assign_by_name.build_plan(roots or None)
    n = assign_by_name.apply(plan)
    return "ok", u"%d mesh(es) assigné(s)" % n


def _s_drop_ground(p):
    skip = _need_sel()
    if skip:
        return skip
    from jerem_toolbox.tools.setdress import transform_tools
    transform_tools.drop_to_ground(float(p.get("height") or 0.0))
    return "ok", u"%d objet(s)" % len(_sel())


def _s_pause(p):
    import maya.cmds as cmds
    r = cmds.confirmDialog(title=TOOL, message=p.get("message") or u"Continuer ?",
                           button=[u"Continuer", u"Arrêter"], defaultButton=u"Continuer",
                           cancelButton=u"Arrêter", dismissString=u"Arrêter")
    return ("ok", u"continué") if r == u"Continuer" else ("stop", u"arrêté à la pause")


def _s_snapshot(_p):
    from jerem_toolbox.tools.scene import quick_actions as qa
    return "ok", os.path.basename(qa.snapshot(silent=True))


def _s_save_plus(_p):
    from jerem_toolbox.tools.pipeline import workflow
    path = workflow.save_incremental()
    return ("ok", os.path.basename(path)) if path else ("stop", u"scène pas enregistrée (Enregistrer sous annulé)")


def _s_export_assets(p):
    import maya.cmds as cmds
    from jerem_toolbox.tools.pipeline import export_assets as ea
    ea.refresh_file_type()
    folder = p.get("folder") or ea.remembered_dir() or ea.ask_destination()
    if not folder:
        return "stop", u"aucun dossier choisi : rien n'est exporté"
    if not os.path.isdir(folder):
        os.makedirs(folder)
    stamp, dirty = ea.scene_reference_time()
    used = set()
    nodes = [n for n in ea.collect_assets() if cmds.objExists(n)]
    assets = [ea.describe(n, folder, used, stamp, dirty) for n in nodes]
    if not assets:
        return "warn", u"aucun asset"
    res = ea.export_batch(assets, folder, zero=bool(p.get("zero", True)),
                          skip_existing=bool(p.get("skip_existing")))
    return "ok", u"%d asset(s) -> %s (%s)" % (len(assets), folder, res)


def _s_export_clean(p):
    from jerem_toolbox.core import prefs
    from jerem_toolbox.tools.pipeline import export_assets as ea
    opts = ea.clean_options(p)
    roots = ea.extract_roots(opts["per_child"])
    if not roots:
        return "warn", u"rien de sélectionné, étape sautée"
    folder = p.get("folder") or prefs.get("export_clean_dir", u"") or u""
    if not folder:
        folder = ea.ask_clean_dir()       # 1re fois : on demande, puis c'est retenu
    if not folder:
        return "stop", u"aucun dossier choisi : rien n'est exporté"
    res = ea.extract_batch(roots, folder, opts)
    txt, lvl = ea.status_line(res)
    return {"ok": "ok", "warn": "warn"}.get(lvl, "error"), txt


def _s_path_map(p):
    from jerem_toolbox.tools.pipeline import path_mapper as pm
    rules = pm.load_rules()
    if not rules:
        return "warn", u"table vide (ouvre Path Mapper pour la remplir)"
    rows = pm.plan(rules, [f for f, _l in pm.FAMILIES if f != "references"])
    done, skipped, _r = pm.apply(rows, bool(p.get("only_existing", True)))
    return ("ok" if not skipped else "warn"), u"%d remappé(s), %d ignoré(s)" % (done, skipped)


def _s_standin_latest(_p):
    from jerem_toolbox.tools.pipeline import standin_tools as st
    n = st.update_to_latest(st.standins(_sel() or None))
    return "ok", u"%d StandIn(s) mis à jour" % n


def guess_function(path):
    """Fonction à appeler devinée dans le fichier : run(), main(), ou la 1re global proc MEL."""
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read()
    except (IOError, OSError):
        return u""
    return guess_function_in(txt, path.lower().endswith(".mel"))


def guess_function_in(txt, mel=False):
    """(Pur : testé.)"""
    if mel:
        m = re.search(r"global\s+proc\s+(?:\w+\s+)?(\w+)\s*\(\s*\)", txt)
        return m.group(1) if m else u""
    for name in ("run", "main"):
        if re.search(r"^def\s+%s\s*\(" % name, txt, re.M):
            return name
    return u""


def _open_folder(path):
    """Dossier local dans l'explorateur (pas de navigateur)."""
    import subprocess
    import sys
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)                         # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as e:  # noqa
        print(u"[%s] %s" % (TOOL, e))


def _s_script(p):
    import runpy
    path = resolve_path(p.get("path"))
    if not path or not os.path.isfile(path):
        return "error", u"script introuvable : %s" % (p.get("path") or u"(vide)")
    func = (p.get("func") or u"").strip()
    if path.lower().endswith(".mel"):
        import maya.mel as mel
        mel.eval('source "%s";' % path.replace("\\", "/"))
        if func:
            mel.eval(func if func.endswith(";") else func + ";")
        return "ok", os.path.basename(path)
    import sys
    folder = os.path.dirname(path)
    added = folder not in sys.path
    if added:                                   # ton script peut importer ses voisins du même dossier
        sys.path.insert(0, folder)
    try:
        ns = runpy.run_path(path, run_name="__main__" if not func else "jtb_chain_script")
    finally:
        if added and folder in sys.path:
            sys.path.remove(folder)
    if not func:
        return "ok", os.path.basename(path)
    fn = ns.get(func)
    if not callable(fn):
        return "error", u"pas de fonction %s() dans %s" % (func, os.path.basename(path))
    try:
        import inspect
        try:
            n_args = len(inspect.signature(fn).parameters)
        except (TypeError, ValueError):
            n_args = 0
    except ImportError:
        n_args = 0
    status, msg = script_result(fn(_sel()) if n_args else fn())
    return status, u"%s : %s" % (os.path.basename(path), msg)


def _s_breakup(p):
    from jerem_toolbox.tools.shading import breakup_edges as be
    if _need_sel():
        return _need_sel()
    v = be.with_preset(p.get("preset") or "moyen")
    mix = float(p.get("mix", 1.0))
    if mix < 1.0:
        v["mix_on"], v["mix"] = True, max(0.0, mix)
    shaders, lines = be.apply_to_selection(v, create_missing=True)
    bad = [l for l in lines if u"NON fait" in l]
    return ("warn" if bad else "ok"), u"%d shader(s)%s" % (len(shaders), u", " + bad[0] if bad else u"")


def _s_diff_report(p):
    from jerem_toolbox.tools.pipeline import scene_diff
    return scene_diff.chain_step(p.get("against") or "previous")


def _s_frame_all(_p):
    from jerem_toolbox.tools.scene import viewport
    viewport.frame_all_views()
    return "ok", u""


# =========================================================================== moteur
def run(chain, on_step=None):
    """Lance l'enchaînement. on_step(index, step, statut, message, secondes) à chaque étape.

    Retourne [(libellé, statut, message, secondes)]. Statuts : ok, warn, stop, error, skip.
    """
    import maya.cmds as cmds
    from jerem_toolbox.core.maya_utils import quiet
    chain, _w = validate(dict(chain, format=FORMAT))
    log = []
    steps = [s for s in chain["steps"] if s["enabled"]]
    if not steps:
        return log
    if needs_snapshot(chain):
        t0 = time.time()
        msg = _s_snapshot({})[1]
        log.append((u"Snapshot de sécurité", "ok", msg, time.time() - t0))
        if on_step:
            on_step(-1, None, "ok", u"Snapshot de sécurité : " + msg, time.time() - t0)
    work = _sel()
    if chain["undo_single"]:
        cmds.undoInfo(openChunk=True, chunkName="jtbChain")
    try:
        for i, s in enumerate(steps):
            st = BY_ID[s["step"]]
            alive = [n for n in work if cmds.objExists(n.split(".")[0])]
            if alive:
                cmds.select(alive, replace=True)
            else:
                cmds.select(clear=True)
            t0 = time.time()
            try:
                with quiet():
                    status, msg = globals()[st.func](s["params"])
            except Exception as e:  # noqa - une étape ne doit jamais casser Maya
                status, msg = "error", u"%s: %s" % (type(e).__name__, e)
            dt = time.time() - t0
            log.append((step_summary(s), status, msg, dt))
            print(u"[%s] %d. %s -> %s %s" % (TOOL, i + 1, st.label, status, msg))
            if on_step:
                on_step(i, s, status, msg, dt)
            if (st.selects or s["params"].get("keep_sel")) and status in ("ok", "warn"):
                work = _sel()
            if status == "stop" or (status == "error" and chain["stop_on_error"]):
                break
    finally:
        if chain["undo_single"]:
            cmds.undoInfo(closeChunk=True)
    return log


def run_by_name(name):
    """jerem_toolbox.run_chain("Nettoyer un import") : sans fenêtre (étagère, script)."""
    from jerem_toolbox.core.maya_utils import info, warn
    chain = find(name)
    if chain is None:
        warn(u"Enchaînement introuvable : %s" % name, TOOL)
        return None
    if not confirm_wide(chain):
        info(u"« %s » annulé : sélectionne d'abord ce sur quoi travailler." % name, TOOL)
        return None
    log = run(chain)
    bad = [l for l in log if l[1] in ("stop", "error")]
    if bad:
        warn(u"« %s » arrêté : %s" % (name, bad[-1][2]), TOOL)
    else:
        info(u"« %s » : %d étape(s) faites. Ctrl+Z pour tout annuler." % (name, len(log)), TOOL)
    return log


def add_step_from_tool(tool_id):
    """Ouvre Enchaînements (ou reprend la fenêtre ouverte) et ajoute l'étape de cet outil."""
    sid = STEP_FOR_TOOL.get(tool_id)
    if not sid:
        return None
    dlg = None
    try:
        from jerem_toolbox.ui.widgets import ToolDialog
        dlg = ToolDialog._instances.get("Chains")
        if dlg is not None and not dlg.isVisible():
            dlg = None
    except RuntimeError:
        dlg = None
    dlg = dlg or show()
    dlg.raise_()
    dlg._add(sid)
    dlg.status(u"Étape « %s » ajoutée. Enregistrer pour la garder." % BY_ID[sid].label, "ok")
    return dlg


def add_to_shelf(chain):
    from jerem_toolbox.core import shortcuts
    cmd = "import jerem_toolbox\njerem_toolbox.run_chain(%r)" % chain["name"]
    shortcuts.add_command_to_shelf(u"▶ " + chain["name"], chain.get("description") or chain["name"],
                                   "chains", cmd)


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets, qexec
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    ICON = {"ok": u"✔", "warn": u"!", "stop": u"■", "error": u"✖", "skip": u"·"}
    COL = {"ok": style.C["safe"], "warn": style.C["edit"], "stop": style.C["danger"],
           "error": style.C["danger"], "skip": style.C["text_faint"]}

    class Chains(ToolDialog):
        TOOL_ID = "chains"
        DEFAULT_SIZE = (780, 740)

        def build(self, layout):
            self.chain = None
            self.last = {}              # index d'étape -> statut du dernier lancement (pastille)
            self.setAcceptDrops(True)
            split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
            layout.addWidget(split, 1)
            # ---------------------------------------------------- gauche : la liste
            left = QtWidgets.QWidget()
            lv = QtWidgets.QVBoxLayout(left)
            lv.setContentsMargins(0, 0, 0, 0)
            lv.addWidget(label(u"ENCHAÎNEMENTS", "dim"))
            self.list = QtWidgets.QListWidget()
            self.list.setTextElideMode(QtCore.Qt.ElideRight)
            self.list.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            self.list.setWordWrap(True)
            self.list.currentRowChanged.connect(self._pick)
            self.list.itemDoubleClicked.connect(lambda *_: self._run())
            lv.addWidget(self.list, 1)
            lv.addLayout(row(button(u"+ Nouveau", self._new, kind="flat"),
                             button(u"Dupliquer", self._duplicate, kind="flat")))
            self.add_more(u"Importer un enchaînement (JSON)...", self._import)
            self.add_more(u"Exporter cet enchaînement (JSON)...", self._export)
            lv.addWidget(button(u"Supprimer", self._delete, kind="flat"))
            split.addWidget(left)
            # ---------------------------------------------------- droite : l'éditeur
            right = QtWidgets.QWidget()
            rv = QtWidgets.QVBoxLayout(right)
            rv.setContentsMargins(6, 0, 0, 0)
            self.name = QtWidgets.QLineEdit()
            self.name.setPlaceholderText(u"Nom de l'enchaînement")
            self.name.textEdited.connect(lambda *_: self._dirty())
            self.desc = QtWidgets.QLineEdit()
            self.desc.setPlaceholderText(u"Quand l'utiliser (une phrase)")
            self.desc.textEdited.connect(lambda *_: self._dirty())
            rv.addWidget(self.name)
            rv.addWidget(self.desc)
            self.ro = label(u"", "faint")
            rv.addWidget(self.ro)
            self.steps = QtWidgets.QListWidget()
            self.steps.setDragDropMode(QtWidgets.QAbstractItemView.InternalMove)
            self.steps.setToolTip(u"Glisse pour réordonner. Case décochée = étape sautée. "
                                  u"Double-clic = réglages de l'étape.")
            self.steps.model().rowsMoved.connect(lambda *_: self._from_list())
            self.steps.itemChanged.connect(lambda *_: self._from_list())
            self.steps.itemDoubleClicked.connect(lambda *_: self._edit_step())
            rv.addWidget(self.steps, 3)
            add = button(u"+ Ajouter une étape", None, kind="primary")
            add.clicked.connect(lambda *_: self._add_menu(add))
            rv.addLayout(row(add, button(u"▶ Tester l'étape", self._run_one, kind="flat",
                                         tip=u"Lance seulement l'étape choisie, sur la sélection : pour "
                                             u"mettre au point ta recette."),
                             button(u"Réglages...", self._edit_step, kind="flat"),
                             button(u"↑", lambda: self._move(-1), kind="flat"),
                             button(u"↓", lambda: self._move(1), kind="flat"),
                             button(u"Retirer", self._remove_step, kind="flat")))
            opts = QtWidgets.QHBoxLayout()
            self.o_undo = QtWidgets.QCheckBox(u"Un seul Ctrl+Z")
            self.o_stop = QtWidgets.QCheckBox(u"Arrêt à la 1re erreur")
            self.o_snap = QtWidgets.QComboBox()
            for k, t in (("auto", u"Snapshot : si étape risquée"), ("always", u"Snapshot : toujours"),
                         ("never", u"Snapshot : jamais")):
                self.o_snap.addItem(t, k)
            for w in (self.o_undo, self.o_stop):
                w.toggled.connect(lambda *_: self._dirty())
                opts.addWidget(w)
            self.o_snap.activated.connect(lambda *_: self._dirty())
            opts.addWidget(self.o_snap)
            rv.addLayout(opts)
            from jerem_toolbox.ui import fil
            self.fil = fil.creer(self, hauteur=50, noms=[u"", u""])
            self.fil.setToolTip(u"Une borne par étape : elle s'allume pendant le lancement (vert OK, orange "
                                u"avertissement, rouge erreur). Paramètres > Interface > Animations.")
            rv.addWidget(self.fil)
            self.run_btn = big_button(u"▶  LANCER L'ENCHAÎNEMENT", self._run,
                                      tip=u"Sur la sélection actuelle. Un seul Ctrl+Z si l'option est cochée.")
            rv.addWidget(self.run_btn)
            rv.addLayout(row(button(u"Enregistrer", self._save, kind="primary"),
                             button(u"📌 Épingler dans la barre", self._pin, kind="flat",
                                    tip=u"Un bouton dans la barre du haut de la toolbox : un clic = la recette "
                                        u"lancée sur la sélection. Toutes les recettes : menu Recettes ▾."),
                             button(u"Ajouter à l'étagère", self._shelf, kind="flat",
                                    tip=u"Un bouton qui lance l'enchaînement sans ouvrir de fenêtre."),
                             None))
            self.log = QtWidgets.QListWidget()
            self.log.setMaximumHeight(110)
            self.log.setToolTip(u"Journal du dernier lancement.")
            self.log.addItem(u"Le journal du lancement s'affichera ici, étape par étape.")
            rv.addWidget(self.log)
            split.addWidget(right)
            split.setSizes([250, 510])
            self._reload()

        # ------------------------------------------------------ liste
        def _reload(self, select_name=None):
            self.chains = load_all()
            self.list.blockSignals(True)
            self.list.clear()
            for c in self.chains:
                it = QtWidgets.QListWidgetItem((u"★ " if c["builtin"] else u"") + c["name"])
                it.setToolTip(c["description"] or c["name"])
                self.list.addItem(it)
            self.list.blockSignals(False)
            names = [c["name"] for c in self.chains]
            idx = names.index(select_name) if select_name in names else (0 if names else -1)
            self.list.setCurrentRow(idx)
            self._pick(idx)

        def _pick(self, idx):
            self.last = {}
            if idx < 0 or idx >= len(self.chains):
                self.chain = new_chain()
            else:
                self.chain = json.loads(json.dumps(self.chains[idx]))
            self._show_chain()

        def _show_chain(self):
            c = self.chain
            for w in (self.name, self.desc, self.o_undo, self.o_stop, self.o_snap):
                w.blockSignals(True)
            self.name.setText(c["name"])
            self.desc.setText(c.get("description", u""))
            self.o_undo.setChecked(c["undo_single"])
            self.o_stop.setChecked(c["stop_on_error"])
            self.o_snap.setCurrentIndex(max(0, self.o_snap.findData(c["snapshot"])))
            for w in (self.name, self.desc, self.o_undo, self.o_stop, self.o_snap):
                w.blockSignals(False)
            self.ro.setText(u"★ Enchaînement fourni : tes modifications seront enregistrées comme "
                            u"une copie à toi." if c.get("builtin") else u"")
            self._fill_steps()

        def _fill_steps(self):
            self.steps.blockSignals(True)
            self.steps.clear()
            for i, s in enumerate(self.chain["steps"]):
                st = BY_ID[s["step"]]
                mark = ICON.get(self.last.get(i), u"") if hasattr(self, "last") else u""
                it = QtWidgets.QListWidgetItem(u"%s%d.  %s" % (mark + u"  " if mark else u"", i + 1,
                                                                step_summary(s)))
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsDragEnabled)
                it.setCheckState(QtCore.Qt.Checked if s["enabled"] else QtCore.Qt.Unchecked)
                it.setData(QtCore.Qt.UserRole, json.dumps(s))
                it.setToolTip(st.help or st.label)
                if self.last.get(i) in COL:
                    it.setForeground(QtGui.QBrush(QtGui.QColor(COL[self.last[i]])))
                elif st.level == "danger":
                    it.setForeground(QtGui.QBrush(QtGui.QColor(style.C["danger"])))
                elif st.group == u"Contrôle":
                    it.setForeground(QtGui.QBrush(QtGui.QColor(style.C["accent"])))
                self.steps.addItem(it)
            self.steps.blockSignals(False)

        def _from_list(self):
            steps = []
            for i in range(self.steps.count()):
                it = self.steps.item(i)
                s = json.loads(it.data(QtCore.Qt.UserRole))
                s["enabled"] = it.checkState() == QtCore.Qt.Checked
                steps.append(s)
            self.chain["steps"] = steps
            self._fill_steps()
            self._dirty()

        def _dirty(self):
            c = self.chain
            c["name"] = self.name.text().strip() or c["name"]
            c["description"] = self.desc.text().strip()
            c["undo_single"] = self.o_undo.isChecked()
            c["stop_on_error"] = self.o_stop.isChecked()
            c["snapshot"] = self.o_snap.currentData()

        # ------------------------------------------------------ étapes
        def _add_menu(self, anchor):
            m = QtWidgets.QMenu(self)
            for grp in GROUP_ORDER:
                sub = m.addMenu(grp)
                if grp == u"Mes scripts":
                    self._scripts_menu(sub)
                    continue
                for st in [s for s in STEPS if s.group == grp]:
                    a = sub.addAction(st.label)
                    a.setToolTip(st.help)
                    a.triggered.connect(lambda *_, i=st.id: self._add(i))
            qexec(m, anchor.mapToGlobal(QtCore.QPoint(0, anchor.height())))

        def _scripts_menu(self, sub):
            mine = scripts_dir()
            files = list_scripts(mine)
            for f in files:
                a = sub.addAction(f)
                a.triggered.connect(lambda *_, f=f: self._add_script(u"{mes_scripts}/" + f))
            if not files:
                a = sub.addAction(u"(dossier Mes scripts vide)")
                a.setEnabled(False)
            ex = sub.addMenu(u"Exemples")
            for f in list_scripts(EXAMPLES_DIR):
                a = ex.addAction(f)
                a.triggered.connect(lambda *_, f=f: self._add_script(u"{exemples}/" + f))
            sub.addSeparator()
            sub.addAction(u"Choisir un fichier .py / .mel...").triggered.connect(lambda *_: self._pick_script())
            sub.addAction(u"Ouvrir le dossier Mes scripts").triggered.connect(lambda *_: _open_folder(mine))

        def _pick_script(self):
            path, _f = QtWidgets.QFileDialog.getOpenFileName(self, u"Choisir un script", scripts_dir(),
                                                             u"Scripts (*.py *.mel)")
            if path:
                self._add_script(short_path(path, scripts_dir()))

        def _add_script(self, path):
            func = guess_function(resolve_path(path))
            self._add("script", {"path": path, "func": func, "keep_sel": False}, edit=False)
            self.status(u"Script ajouté%s. Double-clic pour régler." % (
                u" (fonction %s trouvée)" % func if func else u""), "ok")

        # glisser des .py / .mel depuis l'explorateur sur la fenêtre = étapes « Mon script »
        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(SCRIPT_EXT)
                                              for u in e.mimeData().urls()):
                e.acceptProposedAction()

        def dropEvent(self, e):
            for u in e.mimeData().urls():
                f = u.toLocalFile()
                if f.lower().endswith(SCRIPT_EXT):
                    self._add_script(short_path(f, scripts_dir()))

        def _add(self, sid, params=None, edit=True):
            row_ = self.steps.currentRow()
            pos = row_ + 1 if row_ >= 0 else len(self.chain["steps"])
            pp = default_params(sid)
            pp.update(params or {})
            self.chain["steps"].insert(pos, {"step": sid, "enabled": True, "params": pp})
            self._fill_steps()
            self.steps.setCurrentRow(pos)
            if edit and BY_ID[sid].params:
                self._edit_step()

        def _run_one(self):
            """Tester l'étape sélectionnée seule, sur la sélection : pour mettre au point sa recette."""
            r = self.steps.currentRow()
            if r < 0:
                self.status(u"Choisis une étape à tester.", "info")
                return
            one = dict(self.chain, steps=[dict(self.chain["steps"][r], enabled=True)], snapshot="never")
            log = run(one)
            if log:
                lab, st_, msg, dt = log[-1]
                self.last[r] = st_
                self._fill_steps()
                self.steps.setCurrentRow(r)
                self.status(u"%s %s : %s (%.1f s). Ctrl+Z pour annuler." % (ICON[st_], lab, msg, dt),
                            "ok" if st_ == "ok" else "warn" if st_ == "warn" else "error")

        def _move(self, d):
            r = self.steps.currentRow()
            n = len(self.chain["steps"])
            if r < 0 or not (0 <= r + d < n):
                return
            s = self.chain["steps"]
            s[r], s[r + d] = s[r + d], s[r]
            self._fill_steps()
            self.steps.setCurrentRow(r + d)

        def _remove_step(self):
            r = self.steps.currentRow()
            if r >= 0:
                del self.chain["steps"][r]
                self._fill_steps()
                self.steps.setCurrentRow(min(r, self.steps.count() - 1))

        def _edit_step(self):
            r = self.steps.currentRow()
            if r < 0:
                return
            s = self.chain["steps"][r]
            st = BY_ID[s["step"]]
            if not st.params:
                self.status(u"« %s » n'a pas de réglage." % st.label, "info")
                return
            dlg = QtWidgets.QDialog(self)
            dlg.setWindowTitle(st.label)
            dlg.setStyleSheet(style.QSS)
            form = QtWidgets.QFormLayout(dlg)
            widgets = {}
            for k, lab, kind, _d, choices in st.params:
                v = s["params"].get(k)
                if kind == "bool":
                    w = QtWidgets.QCheckBox()
                    w.setChecked(bool(v))
                elif kind == "choice":
                    w = QtWidgets.QComboBox()
                    for key, txt in choices:
                        w.addItem(txt, key)
                    w.setCurrentIndex(max(0, w.findData(v)))
                elif kind == "float":
                    w = QtWidgets.QDoubleSpinBox()
                    w.setRange(-100000, 100000)
                    w.setDecimals(3)
                    w.setValue(float(v or 0))
                else:
                    w = QtWidgets.QLineEdit(u"%s" % (v or u""))
                    if kind in ("path", "file"):
                        h = QtWidgets.QHBoxLayout()
                        h.addWidget(w)
                        if kind == "file":
                            pick = (lambda w=w, lab=lab: w.setText(short_path(
                                QtWidgets.QFileDialog.getOpenFileName(dlg, lab, scripts_dir(),
                                                                      u"Scripts (*.py *.mel)")[0]
                                or resolve_path(w.text()), scripts_dir())))
                        else:
                            pick = (lambda w=w, lab=lab: w.setText(
                                QtWidgets.QFileDialog.getExistingDirectory(dlg, lab, w.text()) or w.text()))
                        b = button(u"...", pick, kind="flat")
                        h.addWidget(b)
                        form.addRow(lab, h)
                        widgets[k] = (kind, w)
                        continue
                form.addRow(lab, w)
                widgets[k] = (kind, w)
            form.addRow(row(None, button(u"OK", dlg.accept, kind="primary"), button(u"Annuler", dlg.reject)))
            if not qexec(dlg):
                return
            for k, (kind, w) in widgets.items():
                s["params"][k] = (w.isChecked() if kind == "bool" else w.currentData() if kind == "choice"
                                  else w.value() if kind == "float" else w.text())
            self._fill_steps()
            self.steps.setCurrentRow(r)

        # ------------------------------------------------------ fichiers
        def _new(self):
            self.chain = new_chain()
            self.list.clearSelection()
            self._show_chain()
            self.name.setFocus()
            self.name.selectAll()

        def _duplicate(self):
            self.chain = dict(json.loads(json.dumps(self.chain)), builtin=False, path=None)
            self.chain["name"] += u" (copie)"
            self._show_chain()
            self.status(u"Copie prête : modifie puis Enregistrer.", "info")

        def _save(self):
            self._dirty()
            if self.chain.get("builtin") or not self.chain.get("path"):
                path = None
                if self.chain.get("builtin") and any(c["name"] == self.chain["name"] and c["builtin"]
                                                     for c in self.chains):
                    self.chain["name"] += u" (perso)"
            else:
                path = self.chain["path"]
                new_path = os.path.join(user_dir(), file_name(self.chain["name"]))
                if os.path.normpath(new_path) != os.path.normpath(path):     # renommé
                    try:
                        os.remove(path)
                    except OSError:
                        pass
                    path = None
            saved = save(self.chain, path)
            self._reload(self.chain["name"])
            self.status(u"Enregistré : %s" % saved, "ok")

        def _delete(self):
            if self.chain.get("builtin"):
                self.status(u"Les enchaînements fournis (★) ne se suppriment pas.", "info")
                return
            from jerem_toolbox.core.maya_utils import confirm
            if self.chain.get("path") and confirm(TOOL, u"Supprimer « %s » ?" % self.chain["name"],
                                                  ok=u"Supprimer"):
                delete(self.chain)
                self._reload()

        def _import(self):
            path, _f = QtWidgets.QFileDialog.getOpenFileName(self, u"Importer un enchaînement", "",
                                                             "JSON (*.json)")
            if not path:
                return
            try:
                saved, warnings = import_file(path)
            except (ValueError, IOError, OSError) as e:
                self.status(u"%s" % e, "error")
                return
            self._reload(_read(saved).get("name"))
            self.status(u"Importé." + (u" " + u" ; ".join(warnings) if warnings else u""),
                        "warn" if warnings else "ok")

        def _export(self):
            self._dirty()
            path, _f = QtWidgets.QFileDialog.getSaveFileName(self, u"Exporter l'enchaînement",
                                                             file_name(self.chain["name"]), "JSON (*.json)")
            if path:
                from jerem_toolbox.core import settings_io
                settings_io.write_json(path, validate(dict(self.chain, format=FORMAT))[0])
                self.status(u"Exporté : %s" % path, "ok")

        def _pin(self):
            from jerem_toolbox.ui import pins as _pins
            self._dirty()
            if not self.chain.get("path"):
                self._save()
            pins, msg = _pins.toggle(_pins.load(), _pins.chain_pid(self.chain["name"]))
            _pins.save(pins)
            try:
                from jerem_toolbox.ui import main_window
                main_window.refresh_pins()
            except Exception as e:  # noqa - la barre se mettra à jour à la prochaine ouverture
                print("[%s] barre : %s" % (TOOL, e))
            self.status(u"« %s » : %s." % (self.chain["name"], msg), "warn" if u"pleine" in msg else "ok")

        def _shelf(self):
            self._dirty()
            if not self.chain.get("path"):
                self._save()
            add_to_shelf(self.chain)
            self.status(u"Bouton « ▶ %s » ajouté à l'étagère JeremToolbox." % self.chain["name"], "ok")

        # ------------------------------------------------------ lancer
        def _run(self):
            self._dirty()
            if not [s for s in self.chain["steps"] if s["enabled"]]:
                self.status(u"Ajoute au moins une étape.", "warn")
                return
            if not confirm_wide(self.chain):
                self.status(u"Annulé : sélectionne d'abord ce sur quoi travailler.", "warn")
                return
            self.log.clear()
            self.run_btn.setEnabled(False)
            self.last = {}
            enabled = [k for k, s in enumerate(self.chain["steps"]) if s["enabled"]]
            self.fil.depart([step_summary(self.chain["steps"][k]) for k in enabled])

            def on_step(i, s, status, msg, dt):
                if s is not None and 0 <= i < len(enabled):
                    self.last[enabled[i]] = status
                    try:
                        self.fil.etape(i, status)
                    except Exception:  # noqa : le fil ne doit jamais gêner le lancement
                        pass
                txt = (u"%s  %s" % (ICON[status], msg)) if s is None else \
                    u"%s  %d. %s  -  %s  (%.1f s)" % (ICON[status], i + 1, BY_ID[s["step"]].label, msg, dt)
                it = QtWidgets.QListWidgetItem(txt)
                it.setForeground(QtGui.QBrush(QtGui.QColor(COL[status])))
                self.log.addItem(it)
                self.log.scrollToBottom()
                QtWidgets.QApplication.processEvents()

            try:
                log = run(self.chain, on_step)
            finally:
                self.run_btn.setEnabled(True)
                self._fill_steps()
            bad = [l for l in log if l[1] in ("stop", "error")]
            try:
                self.fil.fin(not bad)
            except Exception:  # noqa
                pass
            if bad:
                self.status(u"Arrêté : %s" % bad[-1][2], "error")
            else:
                self.status(u"%d étape(s) faites. %s" % (
                    len(log), u"Ctrl+Z annule tout." if self.chain["undo_single"] else u""), "ok")

    return Chains.launch()
