# -*- coding: utf-8 -*-
"""
Render Passes (🧪 expérimental, v0.19-0.20) : les render layers de Maya vus comme un TABLEAU.

Idée (adaptée des passes de rendu à la Karma) : on ne fabrique plus des collections à la main dans
Render Setup. On décrit les passes dans un seul tableau :

             | BEAUTY | CHARS | BG    | SHADOW | ATMOS
    CHAR_grp |   ●    |   ●   |   ◌   |   ◌    |  ◐
    SET_grp  |   ●    |   ◐   |   ●   |   ▢    |  ◐
    LIGHTS   |   ●    |   ●   |   ●   |   ●    |  ●
    Arnold   |        |       |       |        | atmosphère ON, AOV : beauty seule

    ● Visible   ◐ Matte (aiMatte ; StandIn : + overrideMatte)   ◌ Ombres seules (primaryVisibility 0)
    ▢ Attrape-ombres (shader aiShadowMatte)   · Absent

Chaque pass a aussi ses réglages Arnold : atmosphère (comme la scène / oui / non), motion blur, et la
liste de ses AOV. Les alertes disent ce qui cloche AVANT le rendu (élément rendu nulle part, pass sans
lumière, AOV absent, atmosphère absente, StandIn dont le .ass est introuvable, moteur pas sur Arnold...).
[APPLIQUER] fabrique les render layers Maya (préfixe rp_) ; réappliquer remplace ceux qu'on avait
créés et ne touche jamais aux autres layers.

Le tableau est enregistré DANS la scène (noeud JTB_renderPasses) : il voyage avec le fichier.
Scène d'exemple : exemple/render_passes/ (tous les cas simples, standards et complexes).
Statut 🧪 : rien n'a encore tourné dans Maya (API renderSetup de Maya 2022, MtoA 5).
"""
from __future__ import print_function

import json
import os
import re

TOOL = "Render Passes"
NODE = "JTB_renderPasses"
ATTR = "jtbPasses"
PREFIX = "rp_"
OPTIONS = "defaultArnoldRenderOptions"
CATCHER = "JTB_shadowCatcher_mat"
CLAY = "JTB_clay_mat"

STATES = ["on", "matte", "shadow", "catcher", "clay", "off"]
STATE_INFO = {
    "on": (u"●", u"Visible", "#6CC17A", u"Rendu normalement."),
    "matte": (u"◐", u"Matte", "#C3A6FF",
              u"Trou noir (aiMatte) : cache ce qui est derrière, alpha à 0. StandIn : + overrideMatte."),
    "shadow": (u"◌", u"Ombres seules", "#61AFEF",
               u"Invisible pour la caméra, mais projette ombres et reflets (primaryVisibility 0)."),
    "catcher": (u"▢", u"Attrape-ombres", "#E5C07B",
                u"Ne montre QUE les ombres qu'il reçoit (shader aiShadowMatte) : le sol d'une passe d'ombres."),
    "clay": (u"◆", u"Clay", "#B9A48A",
             u"Shader gris (clay, aiStandardSurface) à la place des matériaux : la forme et la lumière seules."),
    "off": (u"·", u"Absent", "#7A7A7A", u"Pas dans la pass."),
}
SHORT = {"shadow": u"Ombres", "catcher": u"Attrape"}
LIGHT_STATES = ["on", "off"]               # une lumière est allumée ou pas : ni matte ni « ombres seules »
# overrides posés sur les SHAPES de la collection ; ceux qui n'existent pas sur un type sont ignorés
SHAPE_OVERRIDES = {
    "matte": [("aiMatte", 1), ("overrideMatte", 1)],            # overrideMatte : seulement les aiStandIn
    "shadow": [("primaryVisibility", 0)],
    "catcher": [("overrideShaders", 1)],                         # StandIn : le shader passe au contenu .ass
    "clay": [("overrideShaders", 1)],
}
SHADER_OF = {"catcher": CATCHER, "clay": CLAY}
FEATURES = [("atmosphere", u"Atmosphère", "ignoreAtmosphere"),
            ("motion_blur", u"Motion blur", "ignoreMotionBlur")]
FEATURE_CHOICES = [("scene", u"Comme la scène"), ("on", u"Oui"), ("off", u"Non")]

AOV_GROUPS = [
    ("beauty", u"Beauty seule", []),
    ("light", u"Lumière", ["diffuse", "specular", "transmission", "sss", "coat", "emission"]),
    ("utility", u"Utilitaires", ["Z", "N", "P", "motionvector", "crypto_object", "crypto_material"]),
    ("fx", u"FX", ["emission", "volume", "volume_direct", "volume_indirect"]),
]

PALETTE = ["#61AFEF", "#E5C07B", "#C3A6FF", "#6CC17A", "#EB8A92", "#4FC1A6", "#D19A66", "#56B6C2"]

# (clé, niveau, libellé, nom par défaut, état du reste, état de la sélection, réglages)
PRESETS = [
    ("beauty", u"Simples", u"Beauty : tout visible", "BEAUTY", "on", "on", {}),
    ("chars", u"Simples", u"Personnages : la sélection visible, le reste en matte", "CHARS", "matte", "on", {}),
    ("bg", u"Simples", u"Décor : la sélection en ombres seules, le reste visible", "BG", "on", "shadow", {}),
    ("shadows", u"Standards", u"Ombres : la sélection projette, le reste attrape les ombres", "SHADOW",
     "catcher", "shadow", {"atmosphere": "off", "aovs": []}),
    ("atmos", u"Standards", u"Atmosphère seule : tout en matte, brouillard activé", "ATMOS", "matte", "matte",
     {"atmosphere": "on", "aovs": []}),
    ("utility", u"Standards", u"Utilitaires : Z, N, P, crypto, sans atmosphère ni motion blur", "UTILITY", "on", "on",
     {"atmosphere": "off", "motion_blur": "off", "aovs": ["Z", "N", "P", "crypto_object", "crypto_material"]}),
    ("catcher", u"Standards", u"Shadow catcher : la sélection (le sol) attrape les ombres, le reste visible",
     "CATCHER", "on", "catcher", {}),
    ("clay", u"Standards", u"Clay : tout en clay (shader gris), lumières allumées, sans atmosphère", "CLAY",
     "clay", "clay", {"atmosphere": "off", "aovs": []}),
    ("lightsolo", u"Complexes", u"Lumière solo : les lumières sélectionnées seules, les autres éteintes", "LIGHT",
     "on", "on", {"lights": "selected", "aovs": ["diffuse", "specular"]}),
    ("fx", u"Complexes", u"FX : la sélection visible, le reste en matte, sans atmosphère", "FX", "matte", "on",
     {"atmosphere": "off", "aovs": ["emission", "volume"]}),
    ("empty", u"Complexes", u"Vide : tout absent (on coche ensuite)", "PASS", "off", "off", {}),
]


# =========================================================================== modèle (pur, testé)
def new_model():
    return {"version": 2, "items": [], "passes": [], "applied": []}


def safe_name(name):
    """Nom de layer Maya valide : lettres, chiffres, _ ; jamais vide ni commençant par un chiffre."""
    n = re.sub(r"[^A-Za-z0-9_]+", "_", (name or u"").strip()).strip("_") or "pass"
    return ("p_" + n) if n[0].isdigit() else n


def layer_name(p):
    if p.get("source") == "scene":               # layer de la scène : son vrai nom
        return p.get("layer") or p["name"]
    return PREFIX + safe_name(p["name"])


def is_scene(p):
    return p.get("source") == "scene"


def members_of(item):
    """Noeuds Maya réels d'une ligne : un groupe, un objet, ou les membres d'un set / d'une ligne groupée."""
    return list(item.get("members") or [item["node"]])


def is_light(item):
    return item.get("kind") == "light"


def state_of(p, item):
    st = p["states"].get(item["node"], p.get("default", "off"))
    if st not in STATES:
        st = "off"
    if is_light(item) and st not in LIGHT_STATES:
        return "on"
    return st


def cycle(state, light=False):
    order = LIGHT_STATES if light else STATES
    return order[(order.index(state) + 1) % len(order)] if state in order else order[0]


def unique_name(model, base):
    names = set(p["name"].upper() for p in model["passes"])
    base = safe_name(base).upper()
    if base not in names:
        return base
    i = 2
    while "%s_%d" % (base, i) in names:
        i += 1
    return "%s_%d" % (base, i)


def preset(key):
    return next((p for p in PRESETS if p[0] == key), PRESETS[0])


def add_pass(model, key="beauty", name=None, selected=()):
    """Nouvelle pass (préréglage + sélection d'éléments) ; retour : la pass."""
    sel = set(selected or ())
    _k, _lvl, _txt, base, rest, chosen, opts = preset(key)
    p = {"name": unique_name(model, name or base), "color": PALETTE[len(model["passes"]) % len(PALETTE)],
         "enabled": True, "default": "off", "states": {},
         "atmosphere": opts.get("atmosphere", "scene"), "motion_blur": opts.get("motion_blur", "scene"),
         "aovs": list(opts["aovs"]) if opts.get("aovs") is not None else None}
    for it in model["items"]:
        st = chosen if it["node"] in sel else rest
        if is_light(it):
            if opts.get("lights") == "selected":
                st = "on" if it["node"] in sel else "off"
            else:
                st = "off" if key == "empty" else "on"
        p["states"][it["node"]] = st
    model["passes"].append(p)
    return p


START_MODES = [
    ("all", u"Tout visible"),
    ("sel_matte", u"Sélection visible, reste en matte"),
    ("sel_off", u"Sélection visible, reste absent"),
    ("sel_shadow", u"Sélection en ombres seules, reste visible"),
    ("sel_catcher", u"Sélection en attrape-ombres (sol), reste visible"),
    ("clay_all", u"Tout en clay"),
    ("none", u"Tout absent (je coche ensuite)"),
    ("copy", u"Copie de la pass en focus"),
]


def items_for_selection(model, selected):
    """Sélection Maya (noms longs) -> noeuds du tableau. Un objet DANS un groupe du tableau compte pour
    ce groupe ; retour (noeuds du tableau, sélection qui ne correspond à rien)."""
    nodes, unknown = [], []
    for s in selected or ():
        hit = [it["node"] for it in model["items"] if s == it["node"] or s.startswith(it["node"] + "|")]
        if hit:
            best = max(hit, key=len)                 # le plus précis (une lumière dans LIGHTS_grp)
            if best not in nodes:
                nodes.append(best)
        else:
            unknown.append(s)
    return nodes, unknown


def guess_pass_name(model, labels):
    """Nom deviné depuis la sélection : CHAR_grp -> CHAR ; plusieurs -> CHAR_SET ; rien -> PASS."""
    parts = []
    for lb in labels[:2]:
        n = re.sub(r"(?i)[_\-]?(grp|group|geo|lgt|light)$", "", lb.split("|")[-1]) or lb
        parts.append(n)
    return unique_name(model, "_".join(parts) if parts else "PASS")


def new_custom_pass(model, name, mode="all", selected=(), copy_from=None):
    """Pass de l'artiste : SON nom, un point de départ simple. Les lumières restent allumées (sauf
    « Tout absent ») : une pass ne sort jamais noire par surprise."""
    sel = set(selected or ())
    if mode == "copy" and copy_from is not None:
        p = json.loads(json.dumps(copy_from))
        p["dropped"] = detach(p)
        p["name"] = unique_name(model, name or copy_from["name"])
        p["color"] = PALETTE[len(model["passes"]) % len(PALETTE)]
        model["passes"].append(p)
        return p
    rest, chosen = {"all": ("on", "on"), "sel_matte": ("matte", "on"), "sel_off": ("off", "on"),
                    "sel_shadow": ("on", "shadow"), "sel_catcher": ("on", "catcher"), "clay_all": ("clay", "clay"),
                    "none": ("off", "off")}.get(mode, ("on", "on"))
    p = {"name": unique_name(model, name or "PASS"), "color": PALETTE[len(model["passes"]) % len(PALETTE)],
         "enabled": True, "default": "off", "states": {}, "atmosphere": "scene", "motion_blur": "scene",
         "aovs": None}
    for it in model["items"]:
        if is_light(it):
            p["states"][it["node"]] = "off" if mode == "none" else "on"
        else:
            p["states"][it["node"]] = chosen if it["node"] in sel else rest
    model["passes"].append(p)
    return p


def solo_pass(model, node):
    """L'élément seul (visible), tout le reste en matte, lumières allumées."""
    it = next(i for i in model["items"] if i["node"] == node)
    if is_light(it):
        p = new_custom_pass(model, "LGT_" + it["label"], "all")
        for other in model["items"]:
            if is_light(other):
                p["states"][other["node"]] = "on" if other["node"] == node else "off"
        return p
    return new_custom_pass(model, guess_pass_name(model, [it["label"]]), "sel_matte", [node])


def passes_per_light(model):
    """Une pass par lumière (elle seule allumée) : les contributions à additionner en compo."""
    return [solo_pass(model, it["node"]) for it in list(model["items"]) if is_light(it)]


def passes_per_item(model):
    """Une pass solo par élément (lui visible, le reste en matte)."""
    return [solo_pass(model, it["node"]) for it in list(model["items"]) if not is_light(it)]


SCENE_KEYS = ("source", "layer", "extras", "shaders", "settings_extra")


def detach(p):
    """Copie d'une pass de la scène -> pass de la toolbox (modifiable). Retour : réglages non repris
    (overrides que le tableau ne sait pas refaire : castsShadows, aiExposure...)."""
    dropped = []
    for node, ex in sorted((p.get("extras") or {}).items()):
        dropped += [u"%s : %s" % (node.split("|")[-1], e) for e in ex]
    dropped += list(p.get("settings_extra") or [])
    for k in SCENE_KEYS + ("base_states", "base_settings", "edits", "settings_edits", "had_own"):
        p.pop(k, None)
    return dropped


def duplicate_pass(model, index):
    """Duplique une pass ; celle d'un layer de la scène devient une pass de la toolbox (son layer
    rp_ sera créé à côté, l'original n'est jamais touché)."""
    src = model["passes"][index]
    p = json.loads(json.dumps(src))
    p["dropped"] = detach(p)
    p["name"] = unique_name(model, src["name"])
    p["color"] = PALETTE[len(model["passes"]) % len(PALETTE)]
    model["passes"].insert(index + 1, p)
    return p


def add_items(model, items):
    """Ajoute des éléments {node, label, kind} (sans doublon). Dans les passes existantes, un nouvel
    élément est Absent, sauf une lumière : allumée partout (sinon rendu noir surprise)."""
    known = set(it["node"] for it in model["items"])
    added = []
    for it in items:
        if it["node"] in known:
            continue
        model["items"].append(dict(it))
        known.add(it["node"])
        added.append(it)
        for p in model["passes"]:
            if not is_scene(p):                    # état déjà connu (rechargement) : gardé
                p["states"].setdefault(it["node"], "on" if is_light(it) else "off")
    return added


def remove_item(model, node):
    model["items"] = [it for it in model["items"] if it["node"] != node]
    for p in model["passes"]:
        p["states"].pop(node, None)


def signature(model, p):
    return (is_scene(p), tuple(state_of(p, it) for it in model["items"]), p.get("atmosphere", "scene"),
            p.get("motion_blur", "scene"), tuple(p["aovs"]) if p.get("aovs") is not None else None)


def feature_value(choice):
    """Choix de la pass -> valeur de l'attribut ignoreX d'Arnold (None = on ne touche pas)."""
    return {"on": 0, "off": 1}.get(choice)


def pass_badges(p):
    """Petits repères des réglages Arnold d'une pass (pastille, en-tête)."""
    out = []
    a = p.get("atmosphere", "scene")
    if a != "scene":
        out.append(u"atmo ✓" if a == "on" else u"sans atmo")
    if p.get("motion_blur", "scene") == "off":
        out.append(u"MB off")
    if p.get("aovs") is not None:
        out.append(u"AOV %d" % len(p["aovs"]) if p["aovs"] else u"beauty")
    return out


def validate(model, existing=None, scene=None):
    """Alertes (niveau, texte) : ce qui cloche AVANT de lancer un rendu.
    `existing` : noeuds présents dans la scène (None = pas vérifié).
    `scene` (None = pas vérifié) : {"aovs": set, "atmosphere": bool, "options": set d'attributs
    d'Arnold, "standins_missing": [éléments], "renderer": str, "cameras": int}."""
    out = []
    items, passes = model["items"], [p for p in model["passes"] if p.get("enabled", True)]
    if not items:
        return [("info", u"1. Ajoute TES éléments : « Remplir avec la scène » (groupes du haut + lumières), "
                         u"ou sélectionne-les puis « + Sélection »."),
                ("info", u"2. Tape le nom de ta pass, choisis un départ, « + Créer ma pass ».")]
    if not passes:
        return [("info", u"Tape le nom de ta pass (ou laisse vide : deviné depuis la sélection), choisis un départ, "
                         u"« + Créer ma pass ». Les Modèles donnent des points de départ tout faits.")]
    sc = scene or {}
    if sc.get("renderer") not in (None, "arnold"):
        out.append(("error", u"Le moteur de rendu est « %s » : Render Settings > Arnold." % sc["renderer"]))
    if sc.get("cameras") == 0:
        out.append(("error", u"Aucune caméra « renderable » : coche Renderable sur ta caméra de plan."))
    elif (sc.get("cameras") or 0) > 1:
        out.append(("warn", u"%d caméras renderable : chaque pass sortira %d fois." % (sc["cameras"], sc["cameras"])))
    if existing is not None:
        gone = [it["label"] for it in items if it["node"] not in existing and not it.get("scene")]
        if gone:
            out.append(("error", u"Introuvable(s) dans la scène : %s (renommé ou supprimé ?)." % u", ".join(gone[:4])))
    for it in sc.get("standins_missing") or []:
        out.append(("error", u"StandIn %s : fichier .ass introuvable (rendu vide)." % it))
    nowhere = [it["label"] for it in items if not is_light(it)
               and all(state_of(p, it) in ("off", "matte") for p in passes)]
    if nowhere:
        out.append(("warn", u"Visible dans aucune pass : %s." % u", ".join(nowhere[:4])))
    has_lights = any(is_light(it) for it in items)
    for p in passes:
        sts = [state_of(p, it) for it in items if not is_light(it)]
        vis = [s for s in sts if s in ("on", "shadow", "catcher", "clay")]
        atmo_on = p.get("atmosphere") == "on" or (p.get("atmosphere", "scene") == "scene" and sc.get("atmosphere"))
        if not vis and not atmo_on:
            out.append(("warn", u"%s : rien de visible, la pass sortira vide." % p["name"]))
        lit = any(is_light(it) and state_of(p, it) == "on" for it in items)
        if has_lights and (vis or atmo_on) and not lit:
            out.append(("error", u"%s : aucune lumière allumée, le rendu sera noir." % p["name"]))
        if "catcher" in sts and not any(s in ("on", "shadow", "clay") for s in sts):
            out.append(("warn", u"%s : un attrape-ombres sans rien qui projette d'ombre (ni visible ni "
                                u"ombres seules)." % p["name"]))
        if p.get("atmosphere") == "on" and sc.get("atmosphere") is False:
            out.append(("error", u"%s : atmosphère demandée mais la scène n'en a pas (Render Settings > "
                                 u"Arnold > Environment > Atmosphere)." % p["name"]))
        if p.get("aovs") and sc.get("aovs") is not None:
            miss = [a for a in p["aovs"] if a not in sc["aovs"]]
            if miss:
                out.append(("info", u"%s : AOV %s pas encore dans la scène, APPLIQUER les crée."
                            % (p["name"], u", ".join(miss[:5]))))
        opts = sc.get("options")
        if opts is not None:
            for key, txt, attr in FEATURES:
                if feature_value(p.get(key, "scene")) is not None and attr not in opts:
                    out.append(("warn", u"%s : réglage « %s » impossible, ta version de MtoA n'a pas %s."
                                % (p["name"], txt, attr)))
    seen = {}
    for p in passes:
        sig = signature(model, p)
        if sig in seen:
            out.append(("warn", u"%s et %s sont identiques : une des deux est en trop ?" % (seen[sig], p["name"])))
        else:
            seen[sig] = p["name"]
    names = [layer_name(p) for p in model["passes"] if p.get("enabled", True) or is_scene(p)]
    dup = sorted(set(n for n in names if names.count(n) > 1))
    if dup:
        out.append(("error", u"Deux passes donnent le même nom de layer : %s." % u", ".join(dup)))
    order = {"error": 0, "warn": 1, "info": 2}
    return sorted(out, key=lambda x: order[x[0]])


def plan(model, scene_aovs=None):
    """Ce que [APPLIQUER] va créer, pass par pass (pur, testé) :
    {layer, color, collections: [{name, state, members, overrides, shader}],
     settings: [(noeud, attribut, valeur)], aovs: {nom: actif} ou None, create_aovs: [noms]}."""
    out = []
    known = list(scene_aovs or [])
    for p in model["passes"]:
        if not p.get("enabled", True) or is_scene(p):    # les layers de la scène ne sont jamais refaits
            continue
        lname = layer_name(p)
        cols = []
        for st in ("on", "shadow", "catcher", "clay", "matte"):
            members = []
            for it in model["items"]:
                if state_of(p, it) == st:
                    members += [m for m in members_of(it) if m not in members]
            if members:
                cols.append({"name": "%s_%s" % (lname, {"on": "visible", "shadow": "ombres", "matte": "matte",
                                                         "catcher": "attrape", "clay": "clay"}[st]),
                             "state": st, "members": members, "overrides": list(SHAPE_OVERRIDES.get(st, [])),
                             "shader": SHADER_OF.get(st)})
        settings = []
        for key, _txt, attr in FEATURES:
            v = feature_value(p.get(key, "scene"))
            if v is not None:
                settings.append((OPTIONS, attr, v))
        aovs, create = None, []
        if p.get("aovs") is not None:
            wanted = list(p["aovs"])
            create = [a for a in wanted if a not in known]
            aovs = dict((a, a in wanted) for a in known + create)
        out.append({"layer": lname, "color": p["color"], "collections": cols, "settings": settings,
                    "aovs": aovs, "create_aovs": create})
    return out


# Tes layers à toi, modifiés depuis le tableau : on n'édite JAMAIS tes collections. Chaque changement
# va dans une collection JTB_<état> ajoutée à la FIN du layer (dans Render Setup, la dernière gagne),
# refaite à chaque APPLIQUER. Tes collections restent telles quelles.
OWN = "JTB_"
EDIT_OVERRIDES = {
    "on": [("aiMatte", 0), ("primaryVisibility", 1), ("visibility", 1)],
    "off": [("visibility", 0)],
    "matte": [("aiMatte", 1), ("overrideMatte", 1), ("primaryVisibility", 1), ("visibility", 1)],
    "shadow": [("primaryVisibility", 0), ("aiMatte", 0), ("visibility", 1)],
    "catcher": [("overrideShaders", 1), ("aiMatte", 0), ("primaryVisibility", 1), ("visibility", 1)],
    "clay": [("overrideShaders", 1), ("aiMatte", 0), ("primaryVisibility", 1), ("visibility", 1)],
}
EDIT_LIGHT_OVERRIDES = {"on": [("visibility", 1)], "off": [("visibility", 0)]}


def set_state(model, p, node, st):
    """Change une case. Sur un layer de la scène, le changement est noté (edits) : APPLIQUER l'écrit
    dans le layer ; revenir à l'état lu efface la note."""
    if is_scene(p):
        base = (p.get("base_states") or {}).get(node, "off")
        edits = p.setdefault("edits", {})
        if st == base:
            edits.pop(node, None)
        else:
            edits[node] = st
    p["states"][node] = st


def set_feature(p, key, value):
    if is_scene(p):
        base = (p.get("base_settings") or {}).get(key, "scene")
        se = p.setdefault("settings_edits", {})
        if value == base:
            se.pop(key, None)
        else:
            se[key] = value
    p[key] = value


def pending(p):
    """Nombre de changements pas encore écrits dans un layer de la scène."""
    return len(p.get("edits") or {}) + len(p.get("settings_edits") or {})


def revert(p):
    """Oublie les changements faits depuis le tableau sur un layer de la scène."""
    for node in list((p.get("edits") or {})):
        p["states"][node] = (p.get("base_states") or {}).get(node, "off")
    for key in list((p.get("settings_edits") or {})):
        p[key] = (p.get("base_settings") or {}).get(key, "scene")
    p["edits"], p["settings_edits"] = {}, {}


def plan_scene_edits(model):
    """Ce que [APPLIQUER] écrit dans TES layers (pur, testé) :
    [{layer, collections: [{name, state, members, overrides, shader}], settings: [(noeud, attr, valeur)]}].
    Une entrée par layer de la scène qui a des changements OU des collections JTB_ à retirer."""
    out = []
    for p in model["passes"]:
        if not is_scene(p):
            continue
        cols = []
        edits = p.get("edits") or {}
        for light in (False, True):
            for st in STATES:
                members = []
                for it in model["items"]:
                    if is_light(it) == light and edits.get(it["node"]) == st:
                        members += [m for m in members_of(it) if m not in members]
                if not members:
                    continue
                ovs = (EDIT_LIGHT_OVERRIDES if light else EDIT_OVERRIDES).get(st, [])
                cols.append({"name": OWN + ("lights_" if light else "") + st, "state": st, "members": members,
                             "overrides": list(ovs), "shader": None if light else SHADER_OF.get(st)})
        settings = []
        for key, _txt, attr in FEATURES:
            if key in (p.get("settings_edits") or {}):
                v = feature_value(p["settings_edits"][key])
                settings.append((OPTIONS, attr, v))      # None = revenir « comme la scène » (override retiré)
        out.append({"layer": p["layer"], "collections": cols, "settings": settings,
                    "touched": bool(cols or settings or p.get("had_own"))})
    return [o for o in out if o["touched"]]


def merge_scene(model, reading, own=None):
    """Remplace dans le tableau les layers de la scène par une lecture fraîche. Les passes de la
    toolbox et leurs états sont gardés ; les lignes lues s'ajoutent aux tiennes ; tes changements
    (edits) sont reposés par-dessus l'état lu. `own` : layers qui ont déjà des collections JTB_."""
    old = dict((p["layer"], p) for p in model["passes"] if is_scene(p))
    saved = model.get("scene_edits") or {}
    model["passes"] = [p for p in model["passes"] if not is_scene(p)]
    keep = set(it["node"] for it in model["items"] if not it.get("scene"))
    model["items"] = [it for it in model["items"] if not it.get("scene")]
    add_items(model, [it for it in reading["items"] if it["node"] not in keep])
    known = set(it["node"] for it in model["items"])
    for p in reading["passes"]:
        q = dict(p)
        q["states"] = dict(p["states"])
        for node in known:                         # tes lignes à toi : absentes du layer si pas lues
            q["states"].setdefault(node, "off")
        q["base_states"] = dict(q["states"])
        q["base_settings"] = {"atmosphere": q.get("atmosphere", "scene"), "motion_blur": q.get("motion_blur", "scene")}
        prev = old.get(q["layer"]) or saved.get(q["layer"]) or {}
        q["edits"] = dict((n, st) for n, st in (prev.get("edits") or {}).items() if n in known)
        q["settings_edits"] = dict(prev.get("settings_edits") or {})
        q["had_own"] = q["layer"] in set(own or ())
        if "color" in prev:
            q["color"] = prev["color"]
        for n, st in q["edits"].items():
            q["states"][n] = st
        for k, v in q["settings_edits"].items():
            q[k] = v
        model["passes"].insert(len([x for x in model["passes"] if is_scene(x)]), q)
    model["scene_edits"] = {}
    return len(reading["passes"])


def stored(model):
    """Ce qui est enregistré dans la scène : sans les layers lus (relus à chaque ouverture)."""
    edits = dict(model.get("scene_edits") or {})
    for p in model["passes"]:
        if is_scene(p):
            edits[p["layer"]] = {"edits": dict(p.get("edits") or {}),
                                 "settings_edits": dict(p.get("settings_edits") or {}), "color": p["color"]}
    return {"version": model.get("version", 2), "applied": list(model.get("applied") or []),
            "items": [it for it in model["items"] if not it.get("scene")],
            "passes": [p for p in model["passes"] if not is_scene(p)], "scene_edits": edits}


def pass_summary(model, p):
    """Ce que contient une pass, en clair (la carte sous les pastilles) :
    [(état, [libellés])] dans l'ordre des états, lumières à part, puis les réglages en plus."""
    by = dict((st, []) for st in STATES)
    lights_on, lights_off = [], []
    for it in model["items"]:
        st = state_of(p, it)
        if is_light(it):
            (lights_on if st == "on" else lights_off).append(it["label"])
        else:
            by[st].append(it["label"])
    out = [(st, by[st]) for st in STATES if by[st] and st != "off"]
    extra = []
    for node, ex in sorted((p.get("extras") or {}).items()):
        lab = next((it["label"] for it in model["items"] if it["node"] == node), node.split("|")[-1])
        extra += [u"%s : %s" % (lab, e) for e in ex]
    extra += list(p.get("settings_extra") or [])
    return {"states": out, "absent": by["off"], "lights_on": lights_on, "lights_off": lights_off,
            "extras": extra, "shaders": sorted(set((p.get("shaders") or {}).values()))}


def counts(model, p):
    c = dict((s, 0) for s in STATES)
    for it in model["items"]:
        c[state_of(p, it)] += 1
    return c


def kind_icon(kind):
    return {"group": u"▣", "mesh": u"▲", "light": u"☀", "camera": u"◎", "standin": u"⬡", "bundle": u"▤",
            "set": u"⧉"}.get(kind, u"•")


# =========================================================================== scène d'exemple (pur)
EXAMPLE_ITEMS = [
    {"node": "|CHAR_grp", "label": "CHAR_grp", "kind": "group"},
    {"node": "|SET_grp", "label": "SET_grp", "kind": "group"},
    {"node": "|GROUND_grp", "label": "GROUND_grp", "kind": "group"},
    {"node": "|PROPS_grp", "label": "PROPS_grp", "kind": "group"},
    {"node": "|rochers_standin", "label": "rochers_standin", "kind": "standin"},
    {"node": "|FX_grp", "label": "FX_grp", "kind": "group"},
    {"node": "|LIGHTS_grp|key_light", "label": "key_light", "kind": "light"},
    {"node": "|LIGHTS_grp|fill_light", "label": "fill_light", "kind": "light"},
    {"node": "|LIGHTS_grp|rim_light", "label": "rim_light", "kind": "light"},
]
EXAMPLE_AOVS = ["diffuse", "specular", "emission", "Z", "N", "P"]


def example_model():
    """Le tableau de la scène d'exemple : un cas par pass, du plus simple au plus complexe."""
    m = new_model()
    add_items(m, EXAMPLE_ITEMS)
    ch, gr, st = "|CHAR_grp", "|GROUND_grp", "|rochers_standin"
    key, fill, rim = "|LIGHTS_grp|key_light", "|LIGHTS_grp|fill_light", "|LIGHTS_grp|rim_light"
    add_pass(m, "beauty")                                                   # 1 simple
    add_pass(m, "chars", selected=[ch])                                     # 2 simple
    add_pass(m, "bg", selected=[ch])                                        # 3 simple
    p = add_pass(m, "shadows", selected=[ch])                               # 4 standard
    for n in ("|SET_grp", "|PROPS_grp", st, "|FX_grp"):
        p["states"][n] = "off"                                              # seul le sol attrape
    p["states"][gr] = "catcher"
    add_pass(m, "atmos")                                                    # 5 standard
    add_pass(m, "utility")                                                  # 6 standard
    add_pass(m, "lightsolo", name="KEY", selected=[key])                    # 7 complexe
    p = add_pass(m, "chars", name="STANDIN_MATTE", selected=[ch, "|SET_grp", gr, "|PROPS_grp", "|FX_grp"])
    p["aovs"] = ["diffuse", "specular"]                                     # 8 complexe : StandIn en matte
    p = add_pass(m, "fx", selected=["|FX_grp"])                             # 9 complexe
    for n in (fill, rim):
        p["states"][n] = "off"
    return m


ASS_ROCKS = u"""### Jerem Toolbox : rochers pour la scène d'exemple Render Passes (StandIn)
### Trois sphères Arnold : léger, sans texture, lisible par n'importe quel Arnold 5+.
sphere
{
 name rocher_A
 center 0 18 0
 radius 22
}
sphere
{
 name rocher_B
 center 34 11 8
 radius 14
}
sphere
{
 name rocher_C
 center -26 8 14
 radius 10
}
"""


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def describe(node):
    """Noeud -> élément {node, label, kind} ; un set Maya garde ses membres (une ligne = tout le set)."""
    cmds = _cmds()
    if cmds.nodeType(node) == "objectSet":
        return {"node": node, "label": node.split("|")[-1], "kind": "set", "members": set_members(node)}
    kind = "other"
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
    types = set(cmds.nodeType(s) for s in shapes)
    if "aiStandIn" in types:
        kind = "standin"
    elif any("Light" in t or (t.startswith("ai") and "light" in t.lower()) for t in types):
        kind = "light"
    elif "camera" in types:
        kind = "camera"
    elif "mesh" in types:
        kind = "mesh"
    elif not shapes and cmds.listRelatives(node, children=True):
        kind = "group"
    return {"node": node, "label": node.split("|")[-1], "kind": kind}


def scene_top_items():
    """Les groupes du haut de la scène (hors caméras par défaut) ; un groupe de lumières est détaillé
    (une ligne par lumière : on les allume / éteint une par une)."""
    cmds = _cmds()
    out = []
    for n in cmds.ls(assemblies=True, long=True) or []:
        if n.split("|")[-1] in ("persp", "top", "front", "side", NODE):
            continue
        d = describe(n)
        if d["kind"] == "camera":
            continue
        kids = cmds.listRelatives(n, children=True, type="transform", fullPath=True) or []
        lights = [describe(k) for k in kids]
        if d["kind"] == "group" and kids and all(x["kind"] == "light" for x in lights):
            out += lights
        else:
            out.append(d)
    return out


def load():
    cmds = _cmds()
    if cmds.objExists(NODE) and cmds.attributeQuery(ATTR, node=NODE, exists=True):
        try:
            m = json.loads(cmds.getAttr(NODE + "." + ATTR) or "{}")
            if isinstance(m.get("passes"), list) and isinstance(m.get("items"), list):
                m.setdefault("applied", [])
                for p in m["passes"]:
                    p.setdefault("atmosphere", "scene")
                    p.setdefault("motion_blur", "scene")
                    p.setdefault("aovs", None)
                return m
        except ValueError:
            pass
    return new_model()


def save(model):
    """Écrit le tableau dans la scène SANS entrée d'undo (chaque clic ne doit pas polluer Ctrl+Z)."""
    cmds = _cmds()
    state = cmds.undoInfo(query=True, stateWithoutFlush=True)
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        if not cmds.objExists(NODE):
            cmds.createNode("network", name=NODE, skipSelect=True)
        if not cmds.attributeQuery(ATTR, node=NODE, exists=True):
            cmds.addAttr(NODE, longName=ATTR, dataType="string")
        cmds.setAttr(NODE + "." + ATTR, json.dumps(stored(model)), type="string")
    finally:
        cmds.undoInfo(stateWithoutFlush=state)


def set_members(name):
    """Membres d'un set (noms longs, transforms ; les faces comptent pour leur objet)."""
    cmds = _cmds()
    out = []
    for m in cmds.sets(name, query=True) or []:
        n = (cmds.ls(m.split(".")[0], long=True) or [None])[0]
        if n and cmds.nodeType(n) != "transform":
            n = (cmds.listRelatives(n, parent=True, fullPath=True) or [n])[0]
        if n and n not in out:
            out.append(n)
    return out


IGNORED_SETS = ("defaultLightSet", "defaultObjectSet", "initialShadingGroup", "initialParticleSE",
                "initialTextureBakeSet", "initialVertexBakeSet")


def scene_sets():
    """Les sets de l'artiste (pas ceux de Maya, ni les shading groups, ni ceux de Render Setup)."""
    cmds = _cmds()
    out = []
    for n in cmds.ls(type="objectSet") or []:
        if cmds.nodeType(n) != "objectSet" or n in IGNORED_SETS or n.startswith(("JTB_", "rs_")):
            continue
        try:
            if cmds.sets(n, query=True, renderable=True) or cmds.listConnections(n, type="renderSetupLayer"):
                continue
        except Exception:
            pass
        out.append(describe(n))
    return out


def refresh_sets(model):
    """Un set a pu changer depuis son ajout : ses membres sont relus avant d'appliquer."""
    cmds = _cmds()
    for it in model["items"]:
        if it.get("kind") == "set" and cmds.objExists(it["node"]):
            it["members"] = set_members(it["node"])


def existing_nodes(model):
    cmds = _cmds()
    return set(it["node"] for it in model["items"]
               if cmds.objExists(it["node"]) or any(cmds.objExists(m) for m in members_of(it)[:1]))


def read_scene(model):
    """Lit les render layers de la scène (ceux que la toolbox n'a pas créés) et les met dans le
    tableau en lecture seule. Retour : (nombre de layers, soucis de lecture)."""
    from jerem_toolbox.tools.lighting import render_layers_read as rlr
    snap = rlr.snapshot()
    reading = rlr.read(snap, PALETTE[3:] + PALETTE[:3], skip=model.get("applied") or [])
    own = [l["name"] for l in snap["layers"] if any(c["name"].startswith(OWN) for c in l["collections"])]
    return merge_scene(model, reading, own), reading["notes"]


def scene_aovs():
    """{nom d'AOV: noeud aiAOV} de la scène."""
    cmds = _cmds()
    out = {}
    for n in cmds.ls(type="aiAOV") or []:
        try:
            out[cmds.getAttr(n + ".name")] = n
        except Exception:
            pass
    return out


def _standin_path(cmds, shape):
    path = cmds.getAttr(shape + ".dso") or ""
    path = os.path.expandvars(path.replace("#", "0"))
    if os.path.isabs(path):
        return path, os.path.isfile(path)
    bases = [os.path.dirname(cmds.file(query=True, sceneName=True) or "")]
    try:
        bases.append(cmds.workspace(query=True, rootDirectory=True))
    except Exception:
        pass
    for b in bases:
        if b and os.path.isfile(os.path.join(b, path)):
            return os.path.join(b, path), True
    return path, False


def scene_info(model):
    """Ce que la scène Maya offre à Arnold : moteur, AOV, atmosphère, attributs d'options, StandIns
    sans fichier, caméras renderable. Utilisé par les alertes (validate)."""
    cmds = _cmds()
    info = {}
    try:
        info["renderer"] = cmds.getAttr("defaultRenderGlobals.currentRenderer")
    except Exception:
        pass
    info["cameras"] = sum(1 for c in cmds.ls(type="camera") or [] if cmds.getAttr(c + ".renderable"))
    if cmds.objExists(OPTIONS):
        info["aovs"] = set(scene_aovs())
        info["options"] = set(cmds.listAttr(OPTIONS) or [])
        try:
            info["atmosphere"] = bool(cmds.listConnections(OPTIONS + ".atmosphere"))
        except Exception:
            pass
    missing = []
    for it in model["items"]:
        if not cmds.objExists(it["node"]):
            continue
        for sh in cmds.listRelatives(it["node"], allDescendents=True, type="aiStandIn", fullPath=True) or []:
            if not _standin_path(cmds, sh)[1]:
                missing.append(sh.split("|")[-1])
    info["standins_missing"] = missing
    return info


def _rs():
    import maya.app.renderSetup.model.renderSetup as renderSetup
    return renderSetup.instance()


def _set_members(col, members):
    """Membres par chemin complet. v0.24 : staticSelection n'a pas de .set() (devkit 2022) : c'est .add() ;
    l'ancien code retombait sur un motif par nom court, qui pouvait viser d'autres objets."""
    sel = col.getSelector()
    try:
        sel.staticSelection.add(list(members))
        return
    except AttributeError:
        pass
    try:
        sel.setStaticSelection("\n".join(members))   # API dépréciée, versions anciennes
    except Exception:
        sel.setPattern(" ".join(m.split("|")[-1] for m in members))


def _shape_with(members, attr):
    """Première shape (sous les membres) qui porte l'attribut : sert de modèle à l'override."""
    cmds = _cmds()
    for m in members:
        for s in cmds.listRelatives(m, allDescendents=True, type="shape", fullPath=True) or []:
            if cmds.getAttr(s + ".intermediateObject"):
                continue
            if cmds.attributeQuery(attr, node=s, exists=True):
                return s
    return None


def _shape_overrides(col, cname, members, overrides, problems):
    """Sous-collection « shapes » + overrides absolus (aiMatte, overrideMatte, primaryVisibility...).
    Un attribut absent de toutes les shapes (overrideMatte sans StandIn) est simplement sauté."""
    todo = [(a, v, _shape_with(members, a)) for a, v in overrides]
    todo = [t for t in todo if t[2]]
    if not todo:
        return None
    try:
        import maya.app.renderSetup.model.selector as selector
        sub = col.createCollection(cname + "_shapes")
        sub.getSelector().setFilterType(selector.Filters.kShapes)
    except Exception as e:  # noqa
        problems.append(u"%s : sous-collection shapes non créée (%s)" % (cname, e))
        return None
    for attr, value, shape in todo:
        try:
            ov = sub.createAbsoluteOverride(shape, attr)
            ov.setAttrValue(value)
        except Exception as e:  # noqa : un override raté ne casse pas le reste
            problems.append(u"%s : override %s non créé (%s)" % (cname, attr, e))
    return sub


def clay_shader():
    """Shader clay partagé : aiStandardSurface gris moyen, reflet doux (créé une fois, réglable ensuite)."""
    cmds = _cmds()
    if not cmds.objExists(CLAY):
        cmds.shadingNode("aiStandardSurface", asShader=True, name=CLAY)
        cmds.setAttr(CLAY + ".baseColor", 0.5, 0.5, 0.5, type="double3")
        cmds.setAttr(CLAY + ".specular", 0.3)
        cmds.setAttr(CLAY + ".specularRoughness", 0.55)
    return CLAY


def shader_for(name):
    return clay_shader() if name == CLAY else catcher_shader()


def catcher_shader():
    """Shader aiShadowMatte partagé (créé une fois) : le sol ne montre que les ombres reçues."""
    cmds = _cmds()
    if not cmds.objExists(CATCHER):
        cmds.shadingNode("aiShadowMatte", asShader=True, name=CATCHER)
    return CATCHER


def _shader_override(col, cname, shader, problems):
    try:
        import maya.app.renderSetup.model.typeIDs as typeIDs
        ov = col.createOverride(cname + "_shader", typeIDs.shaderOverride)
        ov.setShader(shader)
    except Exception as e:  # noqa
        problems.append(u"%s : shader override non créé (%s)" % (cname, e))


def _settings_override(layer, node, attr, value, problems):
    cmds = _cmds()
    if not cmds.objExists(node) or not cmds.attributeQuery(attr, node=node, exists=True):
        problems.append(u"%s : %s.%s absent (MtoA chargé ?)" % (layer.name(), node, attr))
        return
    try:
        ov = layer.renderSettingsCollectionInstance().createAbsoluteOverride(node, attr)
        ov.setAttrValue(value)
    except Exception as e:  # noqa
        problems.append(u"%s : override %s.%s non créé (%s)" % (layer.name(), node, attr, e))


def _create_aov(name, problems):
    try:
        import mtoa.aovs as aovs
        aovs.AOVInterface().addAOV(name)
        return True
    except Exception as e:  # noqa
        problems.append(u"AOV %s non créé (%s)" % (name, e))
        return False


def _aov_override(layer, name, node, enabled, problems):
    """AOV actif / coupé dans CE layer : collection AOV de Render Setup (repli : réglages de rendu)."""
    try:
        import maya.app.renderSetup.model.collection as collection
        sub = collection.create(name, collection.AOVChildCollection.kTypeId, aovName=name)
        layer.aovCollectionInstance().appendChild(sub)
        ov = sub.createAbsoluteOverride(node, "enabled")
        ov.setAttrValue(1 if enabled else 0)
        return
    except Exception:
        pass
    try:
        ov = layer.renderSettingsCollectionInstance().createAbsoluteOverride(node, "enabled")
        ov.setAttrValue(1 if enabled else 0)
    except Exception as e:  # noqa
        problems.append(u"%s : AOV %s non réglé (%s)" % (layer.name(), name, e))


def _delete_layer(rs, layer):
    import maya.app.renderSetup.model.renderLayer as renderLayer
    rs.detachRenderLayer(layer)
    renderLayer.delete(layer)


def apply(model):
    """Fabrique les render layers. Remplace UNIQUEMENT les layers créés par l'outil (liste `applied`).
    Retour : (nombre de layers, problèmes)."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    problems = []
    with undo_chunk("renderPasses"):
        refresh_sets(model)
        known = scene_aovs()
        todo = plan(model, sorted(known))
        for name in sorted(set(a for t in todo for a in t["create_aovs"])):
            if _create_aov(name, problems):
                known = scene_aovs()
        try:
            rs.switchToLayer(rs.getDefaultRenderLayer())
        except Exception:
            pass
        mine = set(model.get("applied") or []) | set(t["layer"] for t in todo)
        for layer in list(rs.getRenderLayers()):
            if layer.name() in mine:
                try:
                    _delete_layer(rs, layer)
                except Exception as e:  # noqa
                    problems.append(u"%s : ancien layer non retiré (%s)" % (layer.name(), e))
        made = []
        for t in todo:
            layer = rs.createRenderLayer(t["layer"])
            for c in t["collections"]:
                col = layer.createCollection(c["name"])
                _set_members(col, c["members"])
                if c["overrides"]:
                    _shape_overrides(col, c["name"], c["members"], c["overrides"], problems)
                if c["shader"]:
                    _shader_override(col, c["name"], shader_for(c["shader"]), problems)
            for node, attr, value in t["settings"]:
                _settings_override(layer, node, attr, value, problems)
            for name, on in sorted((t["aovs"] or {}).items()):
                if name in known:
                    _aov_override(layer, name, known[name], on, problems)
            made.append(t["layer"])
        model["applied"] = made
        edited = _apply_scene_edits(rs, model, problems)
    save(model)
    model["last_edited"] = edited
    return len(made), problems


def _find_layer(rs, name):
    for layer in rs.getRenderLayers():
        if layer.name() == name:
            return layer
    return None


def _settings_override_set(layer, node, attr, value, problems):
    """Réglage de rendu dans TON layer : l'override existant est mis à jour, sinon créé."""
    try:
        rsc = layer.renderSettingsCollectionInstance()
        stack = [rsc]
        while stack:
            c = stack.pop(0)
            for k in list(c.getChildren()):
                if hasattr(k, "getSelector"):
                    stack.append(k)
                    continue
                try:
                    if k.attributeName() == attr:
                        if value is not None:
                            k.setAttrValue(value)
                        return
                except Exception:
                    pass
    except Exception:
        pass
    if value is not None:
        _settings_override(layer, node, attr, value, problems)


def _apply_scene_edits(rs, model, problems):
    """Écrit tes changements du tableau dans TES layers : les anciennes collections JTB_ du layer sont
    retirées, puis une collection JTB_<état> par état changé est ajoutée à la fin. Retour : layers touchés."""
    import maya.app.renderSetup.model.collection as collection
    done = []
    for e in plan_scene_edits(model):
        layer = _find_layer(rs, e["layer"])
        if layer is None:
            problems.append(u"%s : layer introuvable (renommé ?), changements non écrits" % e["layer"])
            continue
        for col in list(layer.getCollections()):
            if col.name().startswith(OWN):
                try:
                    layer.detachCollection(col)
                    collection.delete(col)
                except Exception as ex:  # noqa
                    problems.append(u"%s : %s non retirée (%s)" % (e["layer"], col.name(), ex))
        for c in e["collections"]:
            try:
                col = layer.createCollection(c["name"])
                _set_members(col, c["members"])
            except Exception as ex:  # noqa
                problems.append(u"%s : collection %s non créée (%s)" % (e["layer"], c["name"], ex))
                continue
            if c["overrides"]:
                _shape_overrides(col, col.name(), c["members"], c["overrides"], problems)
            if c["shader"]:
                _shader_override(col, col.name(), shader_for(c["shader"]), problems)
        for node, attr, value in e["settings"]:
            _settings_override_set(layer, node, attr, value, problems)
        done.append(e["layer"])
    return done


def delete_scene_layer(name):
    """Supprime UN de tes layers (demandé explicitement, Ctrl+Z annule)."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    layer = _find_layer(rs, name)
    if layer is None:
        return False
    with undo_chunk("renderPassesDeleteLayer"):
        try:
            if rs.getVisibleRenderLayer().name() == name:
                rs.switchToLayer(rs.getDefaultRenderLayer())
        except Exception:
            pass
        _delete_layer(rs, layer)
    return True


def create_scene_layer(name):
    """Nouveau layer VIDE à ton nom (sans préfixe rp_) : il apparaît comme tes autres layers ◇."""
    from jerem_toolbox.core.maya_utils import undo_chunk
    rs = _rs()
    if _find_layer(rs, name) is not None:
        return False
    with undo_chunk("renderPassesNewLayer"):
        rs.createRenderLayer(name)
    return True


def remove_layers(model):
    """Retire les layers créés par l'outil (jamais les autres)."""
    rs = _rs()
    n = 0
    from jerem_toolbox.core.maya_utils import undo_chunk
    with undo_chunk("renderPassesRemove"):
        try:
            rs.switchToLayer(rs.getDefaultRenderLayer())
        except Exception:
            pass
        for layer in list(rs.getRenderLayers()):
            if layer.name() in set(model.get("applied") or []):
                _delete_layer(rs, layer)
                n += 1
    model["applied"] = []
    save(model)
    return n


def switch_to(name):
    """Affiche un layer dans le viewport (None = masterLayer). Retour : True si trouvé."""
    rs = _rs()
    if name is None:
        rs.switchToLayer(rs.getDefaultRenderLayer())
        return True
    for layer in rs.getRenderLayers():
        if layer.name() == name:
            rs.switchToLayer(layer)
            return True
    return False


def render_pass(name):
    """Bascule sur le layer puis lance un rendu dans l'Arnold RenderView (repli : Render View Maya)."""
    cmds = _cmds()
    if not switch_to(name):
        return False
    cam = next((c for c in cmds.ls(type="camera") or [] if cmds.getAttr(c + ".renderable")), None)
    cam_t = (cmds.listRelatives(cam, parent=True) or ["persp"])[0] if cam else "persp"
    try:
        cmds.arnoldRenderView(cam=cam_t)
    except Exception:
        import maya.mel as mel
        mel.eval('renderWindowRenderCamera render renderView "%s";' % cam_t)
    return True


def build_example_scene(folder):
    """Construit DANS MAYA la scène d'exemple (tous les cas), avec le tableau prêt. Même contenu que
    exemple/render_passes/scene_render_passes.ma, mais fabriquée par Maya lui-même : la parade si
    le .ma écrit à la main ne s'ouvre pas bien chez toi. `folder` : où écrire le .ass du StandIn."""
    cmds = _cmds()
    from jerem_toolbox.core.maya_utils import undo_chunk
    try:
        cmds.loadPlugin("mtoa", quiet=True)
    except Exception:
        pass
    if not os.path.isdir(folder):
        os.makedirs(folder)
    ass = os.path.join(folder, "rochers.ass")
    with open(ass, "w") as fh:
        fh.write(ASS_ROCKS)
    with undo_chunk("renderPassesExample"):
        def grp(name, parent=None):
            return cmds.group(empty=True, name=name, **({"parent": parent} if parent else {"world": True}))

        def mat(name, rgb):
            sh = cmds.shadingNode("lambert", asShader=True, name=name + "_mat")
            cmds.setAttr(sh + ".color", *rgb, type="double3")
            sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=name + "_SG")
            cmds.connectAttr(sh + ".outColor", sg + ".surfaceShader", force=True)
            return sg

        def put(obj, sg, t=(0, 0, 0), parent=None):
            cmds.sets(obj, edit=True, forceElement=sg)
            cmds.xform(obj, translation=t, worldSpace=True)
            if parent:
                cmds.parent(obj, parent)

        grp("CHAR_grp")
        grp("SET_grp")
        grp("GROUND_grp")
        grp("PROPS_grp")
        grp("FX_grp")
        grp("LIGHTS_grp")
        red, grey, sand, wood, glow = (mat("hero", (0.75, 0.18, 0.12)), mat("wall", (0.55, 0.55, 0.58)),
                                       mat("ground", (0.62, 0.55, 0.42)), mat("crate", (0.45, 0.3, 0.16)),
                                       mat("fx", (0.2, 0.7, 1.0)))
        put(cmds.polyCylinder(name="hero_body", radius=18, height=90)[0], red, (0, 45, 0), "CHAR_grp")
        put(cmds.polySphere(name="hero_head", radius=16)[0], red, (0, 106, 0), "CHAR_grp")
        put(cmds.polyCube(name="wall_back", width=600, height=260, depth=20)[0], grey, (0, 130, -160), "SET_grp")
        put(cmds.polyCube(name="wall_side", width=20, height=260, depth=320)[0], grey, (-290, 130, 0), "SET_grp")
        put(cmds.polyPlane(name="ground", width=800, height=800, sx=1, sy=1)[0], sand, (0, 0, 0), "GROUND_grp")
        put(cmds.polyCube(name="crate_A", width=50, height=50, depth=50)[0], wood, (120, 25, 40), "PROPS_grp")
        put(cmds.polyCube(name="crate_B", width=35, height=35, depth=35)[0], wood, (165, 17.5, -10), "PROPS_grp")
        put(cmds.polySphere(name="fx_orb", radius=14)[0], glow, (-60, 130, 50), "FX_grp")
        try:
            cmds.setAttr("fx_mat.incandescence", 0.2, 0.7, 1.0, type="double3")
        except Exception:
            pass
        si = cmds.createNode("aiStandIn", name="rochers_standinShape")
        st = cmds.listRelatives(si, parent=True)[0]
        st = cmds.rename(st, "rochers_standin")
        cmds.setAttr(st + "|rochers_standinShape.dso", ass, type="string")
        cmds.xform(st, translation=(-150, 0, 120), worldSpace=True)
        for name, kind, rot, inten in (("key_light", "directionalLight", (-50, 35, 0), 2.5),
                                       ("fill_light", "directionalLight", (-20, -120, 0), 0.6),
                                       ("rim_light", "directionalLight", (-30, 170, 0), 1.5)):
            sh = cmds.createNode(kind, name=name + "Shape")
            t = cmds.rename(cmds.listRelatives(sh, parent=True)[0], name)
            cmds.setAttr(t + ".rotate", *rot, type="double3")
            cmds.setAttr(t + "|" + name + "Shape.intensity", inten)
            cmds.parent(t, "LIGHTS_grp")
        cam = cmds.camera(name="shotCam")[0]
        cmds.xform(cam, translation=(420, 220, 520), rotation=(-14, 38, 0), worldSpace=True)
        cmds.setAttr(cam + ".renderable", 1)
        try:
            cmds.setAttr("perspShape.renderable", 0)
        except Exception:
            pass
        try:
            cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
            fog = cmds.createNode("aiAtmosphereVolume", name="fog_atmosphere")
            cmds.setAttr(fog + ".density", 0.004)
            cmds.connectAttr(fog + ".message", OPTIONS + ".atmosphere", force=True)
            import mtoa.aovs as aovs
            iface = aovs.AOVInterface()
            for a in EXAMPLE_AOVS:
                if a not in scene_aovs():
                    iface.addAOV(a)
        except Exception as e:  # noqa
            print("[%s] partie Arnold de l'exemple incomplète : %s" % (TOOL, e))
    model = example_model()
    save(model)
    cmds.select(clear=True)
    return model, ass


# =========================================================================== interface
def show():
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, FlowLayout, big_button, button, label, row, rgba

    class StateDelegate(QtWidgets.QStyledItemDelegate):
        """Case = pastille arrondie de la couleur de l'état ; colonne en focus plus vive ; case
        sélectionnée cerclée. Dessinée à la main : nette sous Maya comme hors Maya."""

        def __init__(self, owner):
            super(StateDelegate, self).__init__(owner.table)
            self.owner = owner

        def paint(self, painter, option, index):
            st = index.data(QtCore.Qt.UserRole) or "off"
            sym, name, col, _tip = STATE_INFO[st]
            painter.save()
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            focus = index.column() == self.owner.focus
            painter.fillRect(option.rect, QtGui.QColor(style.C["card"] if focus else style.C["panel"]))
            r = option.rect.adjusted(5, 4, -5, -4)
            hover = bool(option.state & QtWidgets.QStyle.State_MouseOver)
            fill = QtGui.QColor(col)
            fill.setAlphaF(0.10 if st == "off" else (0.34 if focus or hover else 0.22))
            painter.setBrush(fill)
            pen = QtGui.QColor(col)
            pen.setAlphaF(0.9 if focus else 0.5)
            painter.setPen(QtGui.QPen(pen, 1))
            painter.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)
            if index.data(QtCore.Qt.UserRole + 2):   # changé dans le tableau, pas encore appliqué : liseré pointillé
                pen = QtGui.QPen(QtGui.QColor(style.C["accent"]), 1.6, QtCore.Qt.DashLine)
                painter.setPen(pen)
                painter.setBrush(QtCore.Qt.NoBrush)
                painter.drawRoundedRect(r.adjusted(-1, -1, 1, 1), r.height() / 2.0 + 1, r.height() / 2.0 + 1)
            if option.state & QtWidgets.QStyle.State_Selected:
                painter.setBrush(QtCore.Qt.NoBrush)
                painter.setPen(QtGui.QPen(QtGui.QColor(style.C["accent"]), 2))
                painter.drawRoundedRect(r.adjusted(-2, -2, 2, 2), r.height() / 2.0 + 2, r.height() / 2.0 + 2)
            painter.setPen(QtGui.QColor(style.C["text"] if st != "off" else style.C["text_faint"]))
            f = painter.font()
            f.setBold(st == "on")
            painter.setFont(f)
            short = SHORT.get(st, name)
            fm = painter.fontMetrics()
            text = u"%s  %s" % (sym, short)
            width = fm.horizontalAdvance(text) if hasattr(fm, "horizontalAdvance") else fm.width(text)
            if width > r.width() - 8:
                text = sym                       # colonne étroite (beaucoup de passes) : le symbole suffit
            painter.drawText(r, QtCore.Qt.AlignCenter, text)
            n_extra = index.data(QtCore.Qt.UserRole + 1) or 0
            if n_extra:                          # overrides en plus (castsShadows, aiExposure...) : point orange
                d = 7
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor(style.C["edit"]))
                painter.drawEllipse(QtCore.QRectF(r.right() - d - 6, r.center().y() - d / 2.0, d, d))
            painter.restore()

    class PassChip(QtWidgets.QPushButton):
        """Pastille de pass : couleur, nom, nombre d'éléments visibles. Clic = focus, clic droit = menu."""

        def __init__(self, owner, index):
            p = owner.model["passes"][index]
            c = counts(owner.model, p)
            badges = pass_badges(p)
            scene = is_scene(p)
            todo = pending(p)
            super(PassChip, self).__init__(u"%s  %s   %d%s%s" % (u"◇" if scene else u"●", p["name"],
                                                             c["on"] + c["shadow"] + c["catcher"] + c["clay"],
                                                             (u"   ✎ %d" % todo) if todo else u"",
                                                             (u"   " + u" · ".join(badges)) if badges else u""))
            self.owner, self.index = owner, index
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setAutoDefault(False)
            self.setCheckable(True)
            self.setChecked(index == owner.focus)
            off = not p.get("enabled", True)
            self.setToolTip(u"%s : %d visible(s), %d matte, %d ombres seules, %d attrape-ombres.\n"
                            u"Atmosphère : %s · Motion blur : %s · AOV : %s\n"
                            u"%s%s"
                            % (p["name"], c["on"], c["matte"], c["shadow"], c["catcher"],
                               dict(FEATURE_CHOICES)[p.get("atmosphere", "scene")],
                               dict(FEATURE_CHOICES)[p.get("motion_blur", "scene")],
                               u"tous ceux de la scène" if p.get("aovs") is None else
                               (u", ".join(p["aovs"]) or u"beauty seule"),
                               (u"Layer de TA scène (◇). Tes changements (✎) s'écrivent dedans à APPLIQUER, dans "
                               u"des collections JTB_ à la fin du layer : tes collections ne sont jamais touchées."
                               + (u"\n✎ %d changement(s) pas encore appliqué(s)." % todo if todo else u"")) if scene else
                               u"Clic : focus. Clic droit : renommer, couleur, dupliquer, rendu on/off, supprimer.",
                               (u"\nNon renderable dans Render Setup." if scene else
                                u"\nRendu désactivé : pas de layer créé.") if off else u""))
            col = p["color"]
            self.setStyleSheet(
                "QPushButton{background:%s;border:1px %s %s;border-radius:13px;padding:4px 12px;"
                "color:%s;font-weight:600;%s}"
                "QPushButton:hover{background:%s;}"
                "QPushButton:checked{background:%s;border:2px %s %s;color:#FFFFFF;}"
                % (rgba(col, 0.14), "dashed" if scene else "solid", rgba(col, 0.55), style.C["text"] if not off else style.C["text_faint"],
                   "text-decoration:line-through;" if off else "",
                   rgba(col, 0.26), rgba(col, 0.42), "dashed" if scene else "solid", col))
            self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.customContextMenuRequested.connect(lambda pos: owner._pass_menu(index, self.mapToGlobal(pos)))
            self.clicked.connect(lambda *_: owner._set_focus(index))

    class RenderPasses(ToolDialog):
        TOOL_ID = "render_passes"
        DEFAULT_SIZE = (820, 760)

        def build(self, layout):
            self.focus = 0
            try:
                self.model = load()
            except Exception:                    # hors scène / hors Maya : tableau vide
                self.model = new_model()

            tag = label(u"🧪 EXPÉRIMENTAL : rien n'a encore tourné dans Maya. Tes collections ne sont jamais "
                        u"réécrites : tes changements vont dans des collections JTB_, Ctrl+Z annule.", "faint")
            tag.setStyleSheet("color:%s;" % STATE_INFO["matte"][2])
            layout.addWidget(tag)
            self._scene = None
            self._existing = None
            self._read_notes = []

            # ---- TES layers Render Setup : lus à l'ouverture, modifiables (◇)
            sbar = QtWidgets.QHBoxLayout()
            sbar.setSpacing(6)
            self.scene_lbl = label(u"", "dim", False)
            self.scene_lbl.setTextFormat(QtCore.Qt.RichText)
            sbar.addWidget(self.scene_lbl, 1)
            sbar.addWidget(button(u"+ Layer", self._new_scene_layer, kind="flat",
                                  tip=u"Nouveau render layer VIDE à ton nom dans Render Setup (◇). Remplis-le ensuite "
                                      u"dans le tableau : les cases deviennent des collections JTB_ à APPLIQUER."))
            sbar.addWidget(button(u"↻ Relire", self._reread, kind="flat",
                                  tip=u"Relit tes render layers (après un changement fait dans Render Setup)."))
            layout.addLayout(sbar)

            # ---- passes : TES passes (nom + départ), modèles en option, pastilles colorées
            head = QtWidgets.QHBoxLayout()
            head.addWidget(label(u"Passes", "h2", False))
            head.addStretch(1)
            self.add_btn = button(u"Modèles", None, kind="flat",
                                  tip=u"Points de départ tout faits, appliqués à TES éléments (ta sélection = le "
                                      u"sujet) : Ombres, Atmosphère seule, Utilitaires... et générateurs.")
            menu = QtWidgets.QMenu(self.add_btn)
            level = None
            for key, lvl, txt, _b, _r, _c, _o in PRESETS:
                if lvl != level:
                    menu.addSection(lvl)
                    level = lvl
                a = menu.addAction(txt)
                a.triggered.connect(lambda *_, k=key: self._new_pass(k))
            menu.addSection(u"Générer")
            menu.addAction(u"Une pass par lumière (elle seule allumée)", lambda: self._generate("lights"))
            menu.addAction(u"Une pass solo par élément (lui visible, le reste en matte)",
                           lambda: self._generate("items"))
            self.add_btn.setMenu(menu)
            head.addWidget(self.add_btn)
            layout.addLayout(head)
            mk = QtWidgets.QHBoxLayout()
            mk.setSpacing(6)
            self.new_name = QtWidgets.QLineEdit()
            self.new_name.setPlaceholderText(u"Nom de ta pass (vide = deviné depuis la sélection)")
            self.new_name.returnPressed.connect(self._create)
            self.new_mode = QtWidgets.QComboBox()
            for key, txt in START_MODES:
                self.new_mode.addItem(txt, key)
            self.new_mode.setToolTip(u"Point de départ. « Sélection » = ce qui est sélectionné dans Maya (un objet "
                                     u"dans un groupe compte pour le groupe ; un objet absent du tableau y est ajouté).")
            mk.addWidget(self.new_name, 3)
            mk.addWidget(self.new_mode, 2)
            mk.addWidget(button(u"+ Créer ma pass", self._create, kind="primary",
                                tip=u"Crée la pass avec ce nom et ce départ (Entrée dans le champ marche aussi)."))
            layout.addLayout(mk)
            self.chips_host = QtWidgets.QWidget()
            self.chips = FlowLayout(self.chips_host, spacing=6)
            layout.addWidget(self.chips_host)

            # ---- réglages Arnold de la pass en focus (atmosphère, motion blur, AOV)
            bar = QtWidgets.QHBoxLayout()
            bar.setSpacing(8)
            self.focus_label = label(u"", "dim", False)
            bar.addWidget(self.focus_label)
            self.feat = {}
            for key, txt, attr in FEATURES:
                cb = QtWidgets.QComboBox()
                for val, vtxt in FEATURE_CHOICES:
                    cb.addItem(u"%s : %s" % (txt, vtxt), val)
                cb.setToolTip(u"%s dans cette pass. « Comme la scène » = on ne touche pas ; Oui / Non = "
                              u"override de %s.%s dans le layer." % (txt, OPTIONS, attr))
                cb.currentIndexChanged.connect(lambda *_, k=key: self._feature_changed(k))
                self.feat[key] = cb
                bar.addWidget(cb)
            self.aov_btn = button(u"AOV : tous", self._edit_aovs, kind="flat",
                                  tip=u"Les AOV écrits par cette pass (les autres sont coupés dans son layer).")
            bar.addWidget(self.aov_btn)
            bar.addStretch(1)
            layout.addLayout(bar)
            self.card = QtWidgets.QLabel()
            self.card.setObjectName("passCard")
            self.card.setWordWrap(True)
            self.card.setTextFormat(QtCore.Qt.RichText)
            layout.addWidget(self.card)

            # ---- le tableau
            ebar = QtWidgets.QHBoxLayout()
            ebar.addWidget(label(u"Éléments × passes", "h2", False))
            self.row_filter = QtWidgets.QLineEdit()
            self.row_filter.setPlaceholderText(u"Filtrer les lignes...")
            self.row_filter.setClearButtonEnabled(True)
            self.row_filter.setMaximumWidth(200)
            self.row_filter.textChanged.connect(self._apply_filter)
            ebar.addWidget(self.row_filter)
            ebar.addStretch(1)
            ebar.addWidget(button(u"+ Sélection", self._add_selection, kind="flat",
                                  tip=u"Ajoute les objets / groupes / lumières / SETS sélectionnés comme lignes "
                                      u"(un set = une ligne avec tous ses membres)."))
            fill = button(u"Remplir", None, kind="flat",
                          tip=u"Ajoute des lignes d'un coup : groupes du haut de l'Outliner, ou tes sets.")
            fm = QtWidgets.QMenu(fill)
            fm.addAction(u"Groupes du haut de la scène (+ lumières)", self._fill_scene)
            fm.addAction(u"Mes sets (un set = une ligne)", self._fill_sets)
            fill.setMenu(fm)
            ebar.addWidget(fill)
            layout.addLayout(ebar)
            self.table = QtWidgets.QTableWidget()
            self.table.setObjectName("passTable")
            self.table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
            self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
            self.table.setMouseTracking(True)
            self.table.verticalHeader().setDefaultSectionSize(30)
            self.table.horizontalHeader().setMinimumSectionSize(58)
            self.table.horizontalHeader().setTextElideMode(QtCore.Qt.ElideRight)
            self.table.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
            self.table.horizontalHeader().setDefaultSectionSize(104)
            self.table.setShowGrid(False)
            self.table.setItemDelegate(StateDelegate(self))
            self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
            self.table.verticalHeader().setDefaultSectionSize(34)
            self.table.setStyleSheet(
                "QTableWidget{background:%(panel)s;border:1px solid %(line)s;border-radius:8px;}"
                "QHeaderView{background:%(panel)s;border:none;}"
                "QHeaderView::section{background:%(panel)s;padding:6px 10px;border:none;"
                "border-bottom:1px solid %(line)s;font-weight:600;}"
                "QHeaderView::section:vertical{border-bottom:none;border-right:1px solid %(line)s;}"
                "QTableCornerButton::section{background:%(panel)s;border:none;"
                "border-bottom:1px solid %(line)s;border-right:1px solid %(line)s;}" % style.C)
            self.table.cellClicked.connect(self._cell_clicked)
            self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.table.customContextMenuRequested.connect(self._cell_menu)
            self.table.horizontalHeader().sectionClicked.connect(self._set_focus)
            self.table.verticalHeader().sectionClicked.connect(self._select_item)
            vh = self.table.verticalHeader()
            vh.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            vh.customContextMenuRequested.connect(self._item_menu)
            layout.addWidget(self.table, 1)

            # ---- légende cliquable : applique l'état aux cases sélectionnées
            leg = QtWidgets.QHBoxLayout()
            leg.setSpacing(6)
            for st in STATES:
                sym, name, col, tip = STATE_INFO[st]
                b = QtWidgets.QPushButton(u"%s %s" % (sym, name))
                b.setAutoDefault(False)
                b.setCursor(QtCore.Qt.PointingHandCursor)
                b.setToolTip(tip + u"\nClic : applique à toutes les cases sélectionnées (touche %d)."
                             % (STATES.index(st) + 1))
                b.setStyleSheet("QPushButton{background:%s;border:1px solid %s;border-radius:11px;"
                                "padding:3px 10px;color:%s;}QPushButton:hover{background:%s;}"
                                % (rgba(col, 0.16), rgba(col, 0.6), style.C["text"], rgba(col, 0.32)))
                b.clicked.connect(lambda *_, s=st: self._set_selected(s))
                leg.addWidget(b)
            leg.addStretch(1)
            leg.addWidget(label(u"Clic = état suivant · Maj / Ctrl = plusieurs · 1 à 6 · Suppr = retirer les lignes · "
                                u"<span style='color:%s'>●</span> = override en plus" % style.C["edit"], "faint", False))
            layout.addLayout(leg)

            # ---- alertes
            self.alerts = label(u"", "faint")
            self.alerts.setTextFormat(QtCore.Qt.RichText)
            layout.addWidget(self.alerts)

            self.apply_btn = big_button(u"APPLIQUER AUX RENDER LAYERS", self._apply,
                                        tip=u"Écrit tes changements (✎) dans tes layers ◇ (collections JTB_ à la fin), "
                                            u"et refait les passes ● (layers rp_). Un clic = un Ctrl+Z.")
            layout.addWidget(self.apply_btn)
            self.view_btn = button(u"Voir la pass dans le viewport", self._view, kind="flat",
                                   tip=u"Bascule Maya sur le layer de la pass en focus (après APPLIQUER).")
            self.render_btn = button(u"Rendre la pass", self._render, kind="flat",
                                     tip=u"Bascule sur le layer de la pass en focus et lance un rendu (Arnold RenderView).")
            layout.addLayout(row(self.view_btn, self.render_btn,
                                 button(u"Revenir au masterLayer", lambda: self._view(master=True), kind="flat"), None))

            self.add_more(u"Copier le diagnostic Render Setup (pour Jérémie)", self._diagnostic,
                          tip=u"Écrit dans le Script Editor ce que la toolbox lit de tes layers (si une case semble fausse).")
            self.add_more(u"Retirer les layers créés par l'outil", self._remove, separator=True)
            self.add_more(u"Vider le tableau", self._clear)
            self.add_more(u"Exemples et démarches (toolbox)...", lambda: __import__(
                "jerem_toolbox.launcher", fromlist=["run_tool"]).run_tool("examples"), separator=True)
            self.add_more(u"Créer la scène exemple (tous les cas)...", self._example,
                          tip=u"Nouvelle scène : persos, décor, sol, caisses, StandIn, FX, 3 lumières, brouillard, "
                              u"AOV, et 9 passes du plus simple au plus complexe.")
            self._read_scene(quiet=True)
            self._rescan()
            self._refresh()

        # -------------------------------------------------- dessin
        def _refresh(self):
            m = self.model
            self.focus = max(0, min(self.focus, len(m["passes"]) - 1))
            self._clear_chips()
            for i in range(len(m["passes"])):
                self.chips.addWidget(PassChip(self, i))
            if not m["passes"]:
                self.chips.addWidget(label(u"Aucune pass : tape un nom, choisis un départ, « + Créer ma pass ».", "faint", False))
            t = self.table
            t.blockSignals(True)
            t.clear()
            t.setRowCount(len(m["items"]))
            t.setColumnCount(len(m["passes"]))
            for c, p in enumerate(m["passes"]):
                h = QtWidgets.QTableWidgetItem((u"▸ " if c == self.focus else u"") + (u"◇ " if is_scene(p) else u"") +
                                               (p["name"] if p.get("enabled", True) else u"⏸ " + p["name"]) +
                                               (u" ✎" if pending(p) else u""))
                h.setForeground(QtGui.QColor(p["color"]))
                h.setToolTip(u"%s\nClic : focus. Clic droit sur la pastille : options." %
                             (u"Ton layer Render Setup « %s »" % p["layer"] if is_scene(p) else
                              u"Pass générée par la toolbox (layer %s)" % layer_name(p)))
                t.setHorizontalHeaderItem(c, h)
            for r, it in enumerate(m["items"]):
                h = QtWidgets.QTableWidgetItem(u"%s  %s" % (kind_icon(it["kind"]), it["label"]))
                h.setForeground(QtGui.QColor(style.C["text"]))
                h.setToolTip(u"%s\nClic : sélectionne dans Maya. Clic droit : retirer la ligne, tout visible..."
                             % (u"\n".join(members_of(it)[:12]) + (u"\n…" if len(members_of(it)) > 12 else u"")))
                t.setVerticalHeaderItem(r, h)
                for c, p in enumerate(m["passes"]):
                    t.setItem(r, c, self._make_cell(it, p))
            t.horizontalHeader().setStretchLastSection(False)
            # le tableau grandit avec ses lignes (pas d'ascenseur pour 10 éléments), plafonné
            t.setMinimumHeight(min(36 + 34 * max(3, len(m["items"])) + 18, 460))
            t.blockSignals(False)
            self._apply_filter()
            self._paint_alerts()
            self._paint_focus_bar()
            self._paint_card()
            self._paint_scene_label()
            self.view_btn.setEnabled(bool(m["passes"]))
            self.render_btn.setEnabled(bool(m["passes"]))

        def _clear_chips(self):
            while self.chips.count():
                w = self.chips.takeAt(0).widget()
                if w is not None:                    # cachée tout de suite : pas de pastille fantôme
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()

        def _make_cell(self, it, p):
            st = state_of(p, it)
            sym, name, col, tip = STATE_INFO[st]
            cell = QtWidgets.QTableWidgetItem(u"%s  %s" % (sym, name))
            cell.setData(QtCore.Qt.UserRole, st)
            extras = (p.get("extras") or {}).get(it["node"]) or []
            edited = it["node"] in (p.get("edits") or {})
            cell.setData(QtCore.Qt.UserRole + 1, len(extras))
            cell.setData(QtCore.Qt.UserRole + 2, edited)
            more = u""
            sh = (p.get("shaders") or {}).get(it["node"])
            if sh:
                more += u"\nShader override : %s" % sh
            if extras:
                more += u"\nOverrides en plus (gardés tels quels) :\n  " + u"\n  ".join(extras)
            if edited:
                more += u"\n✎ Changé ici (avant : %s) : écrit dans le layer à APPLIQUER." % \
                    STATE_INFO[(p.get("base_states") or {}).get(it["node"], "off")][1]
            cell.setToolTip(u"%s / %s : %s\n%s%s\nClic : état suivant. Touches 1 à 6 sur une sélection."
                            % (it["label"], p["name"], name, tip, more))
            return cell

        def _update_cell(self, r, c):
            """Une case changée : on ne redessine qu'elle + pastilles / carte / alertes (fluide)."""
            self.table.blockSignals(True)
            self.table.setItem(r, c, self._make_cell(self.model["items"][r], self.model["passes"][c]))
            self.table.blockSignals(False)

        def _paint_card(self):
            m = self.model
            if not m["passes"]:
                self.card.setText(u"")
                self.card.hide()
                return
            self.card.show()
            p = m["passes"][self.focus]
            sm = pass_summary(m, p)
            parts = []
            for st, labels in sm["states"]:
                sym, name, col, _t = STATE_INFO[st]
                parts.append(u"<span style='color:%s'><b>%s %s</b></span> %s" % (
                    col, sym, name, u", ".join(labels[:6]) + (u" +%d" % (len(labels) - 6) if len(labels) > 6 else u"")))
            if sm["lights_on"] or sm["lights_off"]:
                parts.append(u"<span style='color:%s'><b>☀ Lumières</b></span> %s%s" % (
                    STATE_INFO["on"][2], u", ".join(sm["lights_on"]) or u"<b>aucune</b>",
                    (u" <span style='color:%s'>(éteintes : %s)</span>" % (style.C["text_faint"], u", ".join(sm["lights_off"])))
                    if sm["lights_off"] else u""))
            feats = []
            for key, txt, _a in FEATURES:
                v = p.get(key, "scene")
                if v != "scene":
                    feats.append(u"%s %s" % (txt, u"forcée" if v == "on" else u"coupée"))
            a = p.get("aovs")
            feats.append(u"AOV : " + (u"tous" if a is None else (u", ".join(a) or u"beauty seule")))
            parts.append(u"<span style='color:%s'>%s</span>" % (style.C["text_dim"], u" · ".join(feats)))
            if sm["shaders"]:
                parts.append(u"<span style='color:%s'>Shader override : %s</span>" % (style.C["text_dim"],
                                                                                    u", ".join(sm["shaders"])))
            if sm["extras"]:
                parts.append(u"<span style='color:%s'>● Overrides en plus : %s</span>" % (
                    style.C["edit"], u" · ".join(sm["extras"][:5]) + (u" …" if len(sm["extras"]) > 5 else u"")))
            if is_scene(p):
                head = u"◇ Ton layer <b>%s</b>%s" % (p["layer"], u" · <span style='color:%s'>✎ %d changement(s) à "
                                                    u"appliquer</span>" % (style.C["accent"], pending(p)) if pending(p) else u"")
            else:
                head = u"● Pass toolbox <b>%s</b> → layer %s" % (p["name"], layer_name(p))
            self.card.setText(u"<div>%s</div><div style='margin-top:4px'>%s</div>" % (head, u"<br>".join(parts)))
            self.card.setStyleSheet("#passCard{background:%s;border:1px solid %s;border-left:4px solid %s;"
                                    "border-radius:8px;padding:8px 12px;color:%s;}"
                                    % (style.C["card"], style.C["line"], p["color"], style.C["text"]))

        def _paint_scene_label(self):
            sc = [p for p in self.model["passes"] if is_scene(p)]
            todo = sum(pending(p) for p in sc)
            if sc:
                txt = u"<b>◇ %d layer(s) de ta scène</b>, modifiables ici" % len(sc)
                if todo:
                    txt += u" · <span style='color:%s'>✎ %d changement(s) à appliquer</span>" % (style.C["accent"], todo)
            else:
                txt = u"Aucun render layer dans la scène : crée tes passes ci-dessous, ou « + Layer »."
            if self._read_notes:
                txt += u" · <span style='color:%s'>%d souci(s) de lecture (⋯ > diagnostic)</span>" % (
                    style.C["edit"], len(self._read_notes))
            self.scene_lbl.setText(txt)
            if hasattr(self, "apply_btn"):
                self.apply_btn.setText(u"APPLIQUER AUX RENDER LAYERS" + (u"  (✎ %d)" % todo if todo else u""))

        def _apply_filter(self, *_):
            txt = self.row_filter.text().strip().lower() if hasattr(self, "row_filter") else u""
            for r, it in enumerate(self.model["items"]):
                hide = bool(txt) and txt not in it["label"].lower() and txt not in it["node"].lower()
                self.table.setRowHidden(r, hide)

        def _read_scene(self, quiet=False):
            try:
                n, notes = read_scene(self.model)
                self._read_notes = notes
            except Exception as e:  # noqa : hors Maya, Render Setup absent...
                self._read_notes = [u"%s" % e] if not quiet else []
                return 0
            return n

        def _rescan(self):
            """Infos de scène (lentes) : relues à l'ouverture, après Relire / APPLIQUER, pas à chaque clic."""
            try:
                self._existing = existing_nodes(self.model)
            except Exception:
                self._existing = None
            try:
                self._scene = scene_info(self.model)
            except Exception:
                self._scene = None

        def _reread(self):
            n = self._read_scene()
            self._rescan()
            self._changed()
            self.status(u"%d layer(s) relu(s) dans Render Setup. Tes changements pas encore appliqués sont gardés." % n,
                        "ok" if n else "info")

        def _new_scene_layer(self):
            txt, ok = QtWidgets.QInputDialog.getText(self, u"Nouveau render layer", u"Nom du layer (ex : Render_FG) :")
            if not ok or not txt.strip():
                return
            name = safe_name(txt)
            try:
                made = create_scene_layer(name)
            except Exception as e:  # noqa
                self.status(u"Layer non créé : %s" % e, "error")
                return
            if not made:
                self.status(u"%s existe déjà." % name, "warn")
                return
            self._read_scene()
            self.focus = next((i for i, p in enumerate(self.model["passes"]) if p.get("layer") == name), self.focus)
            self._changed()
            self.status(u"Layer %s créé (vide). Clique ses cases puis APPLIQUER. Ctrl+Z annule." % name, "ok")

        def _diagnostic(self):
            try:
                from jerem_toolbox.tools.lighting import render_layers_read as rlr
                snap = rlr.snapshot()
                print(json.dumps(snap, indent=1, default=str)[:20000])
                for n in snap.get("errors") or []:
                    print("[%s] %s" % (TOOL, n))
                self.status(u"Diagnostic écrit dans le Script Editor (%d layer(s))." % len(snap["layers"]), "ok")
            except Exception as e:  # noqa
                import traceback
                traceback.print_exc()
                self.status(u"Diagnostic impossible : %s" % e, "warn")

        def _paint_focus_bar(self):
            m = self.model
            has = bool(m["passes"])
            for w in list(self.feat.values()) + [self.aov_btn]:
                w.setEnabled(has)
            if not has:
                self.focus_label.setText(u"Réglages Arnold : ajoute une pass")
                return
            p = m["passes"][self.focus]
            self.focus_label.setText(u"<b style='color:%s'>%s%s</b> :" % (p["color"], u"◇ " if is_scene(p) else u"", p["name"]))
            self.aov_btn.setEnabled(not is_scene(p))
            for key, cb in self.feat.items():
                cb.blockSignals(True)
                cb.setCurrentIndex(max(0, cb.findData(p.get(key, "scene"))))
                cb.blockSignals(False)
            a = p.get("aovs")
            self.aov_btn.setText(u"AOV : tous" if a is None else (u"AOV : beauty seule" if not a else
                                                                 u"AOV : %d" % len(a)))
            self.aov_btn.setToolTip(u"AOV de %s : %s" % (p["name"], u"tous ceux de la scène" if a is None
                                                        else (u", ".join(a) or u"beauty seule")))

        def _feature_changed(self, key):
            if not self.model["passes"]:
                return
            set_feature(self.model["passes"][self.focus], key, self.feat[key].currentData())
            self._changed()

        def _edit_aovs(self):
            if not self.model["passes"]:
                return
            p = self.model["passes"][self.focus]
            try:
                known = sorted(scene_aovs())
            except Exception:
                known = []
            names = []
            for n in known + [x for _k, _t, grp in AOV_GROUPS for x in grp] + list(p.get("aovs") or []):
                if n not in names:
                    names.append(n)
            dlg = QtWidgets.QDialog(self)
            dlg.setObjectName("jtbDialog")
            dlg.setWindowTitle(u"AOV de la pass %s" % p["name"])
            dlg.setStyleSheet(style.QSS)
            v = QtWidgets.QVBoxLayout(dlg)
            allb = QtWidgets.QCheckBox(u"Tous les AOV de la scène (on ne touche à rien)")
            allb.setChecked(p.get("aovs") is None)
            v.addWidget(allb)
            v.addWidget(label(u"Sinon, seulement ceux cochés (les absents de la scène sont créés à "
                              u"APPLIQUER ; aucun coché = beauty seule) :", "faint"))
            grid = QtWidgets.QGridLayout()
            boxes = {}
            cur = set(p.get("aovs") or [])
            for i, n in enumerate(names):
                b = QtWidgets.QCheckBox(n + (u"" if n in known else u"  (+)"))
                b.setChecked(n in cur)
                b.setToolTip(u"Déjà dans la scène." if n in known else u"Pas encore dans la scène : créé à APPLIQUER.")
                boxes[n] = b
                grid.addWidget(b, i // 3, i % 3)
            v.addLayout(grid)
            quick = QtWidgets.QHBoxLayout()
            for key, txt, grp in AOV_GROUPS:
                qb = button(txt, None, kind="flat", tip=u"Coche : " + (u", ".join(grp) or u"rien (beauty seule)"))
                qb.clicked.connect(lambda *_, g=grp: ([bx.setChecked(n in g) for n, bx in boxes.items()],
                                                       allb.setChecked(False)))
                quick.addWidget(qb)
            quick.addStretch(1)
            v.addLayout(quick)

            def sync(*_):
                for bx in boxes.values():
                    bx.setEnabled(not allb.isChecked())
            allb.toggled.connect(sync)
            sync()
            ok = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
            ok.accepted.connect(dlg.accept)
            ok.rejected.connect(dlg.reject)
            v.addWidget(ok)
            if dlg.exec_():
                p["aovs"] = None if allb.isChecked() else [n for n in names if boxes[n].isChecked()]
                self._changed()

        def _paint_alerts(self):
            al = validate(self.model, self._existing, self._scene)
            if not al:
                self.alerts.setText(u"<span style='color:%s'>✔ Tableau cohérent : %d pass(es), %d élément(s).</span>"
                                    % (style.C["safe"], len(self.model["passes"]), len(self.model["items"])))
                return
            col = {"error": style.C["danger"], "warn": style.C["edit"], "info": style.C["text_dim"]}
            more = len(al) - 6
            self.alerts.setText(u"<br>".join(u"<span style='color:%s'>%s</span> %s"
                                             % (col[lv], u"●" if lv != "info" else u"○", txt) for lv, txt in al[:6])
                                + (u"<br>… et %d autre(s) alerte(s)." % more if more > 0 else u""))

        def _changed(self):
            try:
                save(self.model)
            except Exception:
                pass
            self._refresh()

        def _light_changed(self):
            """Après un clic de case : pastilles, en-têtes, carte et alertes, sans refaire le tableau."""
            try:
                save(self.model)
            except Exception:
                pass
            self._clear_chips()
            for i in range(len(self.model["passes"])):
                self.chips.addWidget(PassChip(self, i))
            p = self.model["passes"][self.focus]
            h = self.table.horizontalHeaderItem(self.focus)
            if h is not None:
                h.setText(u"▸ " + (u"◇ " if is_scene(p) else u"") + p["name"] + (u" ✎" if pending(p) else u""))
            self._paint_alerts()
            self._paint_card()
            self._paint_scene_label()

        # -------------------------------------------------- passes
        def _selected_nodes(self):
            try:
                return _cmds().ls(selection=True, long=True) or []
            except Exception:
                return []

        def _selection_items(self):
            """Sélection Maya -> noeuds du tableau ; ce qui n'y est pas encore est ajouté (micro-gain)."""
            nodes, unknown = items_for_selection(self.model, self._selected_nodes())
            if unknown:
                try:
                    added = add_items(self.model, [describe(n) for n in unknown if "." not in n])
                except Exception:
                    added = []
                nodes += [it["node"] for it in added]
            return nodes

        def _create(self):
            mode = self.new_mode.currentData()
            sel = self._selection_items() if mode.startswith("sel") else []
            if mode.startswith("sel") and not sel:
                self.status(u"Sélectionne d'abord le sujet dans Maya (ou choisis « Tout visible »).", "warn")
                return
            name = self.new_name.text().strip()
            if not name:
                labels = [it["label"] for it in self.model["items"] if it["node"] in sel]
                name = guess_pass_name(self.model, labels) if labels else "PASS"
            src = self.model["passes"][self.focus] if (mode == "copy" and self.model["passes"]) else None
            p = new_custom_pass(self.model, name, mode, sel, copy_from=src)
            self.new_name.clear()
            self.focus = len(self.model["passes"]) - 1
            self._changed()
            self.status(u"Pass %s créée (%s). Règle les cases, puis APPLIQUER." % (p["name"], self.new_mode.currentText()),
                        "ok")

        def _generate(self, what):
            if not self.model["items"]:
                self.status(u"Ajoute d'abord des éléments (+ Sélection ou Remplir avec la scène).", "warn")
                return
            made = passes_per_light(self.model) if what == "lights" else passes_per_item(self.model)
            if not made:
                self.status(u"Aucune lumière dans le tableau : ajoute-les avec + Sélection." if what == "lights"
                            else u"Aucun élément (hors lumières) dans le tableau.", "warn")
                return
            self.focus = len(self.model["passes"]) - 1
            self._changed()
            self.status(u"%d pass(es) créée(s) : %s." % (len(made), u", ".join(p["name"] for p in made[:6])), "ok")

        def _solo(self, r):
            p = solo_pass(self.model, self.model["items"][r]["node"])
            self.focus = len(self.model["passes"]) - 1
            self._changed()
            self.status(u"Pass %s créée." % p["name"], "ok")

        def _new_pass(self, preset):
            add_pass(self.model, preset, selected=self._selection_items())
            self.focus = len(self.model["passes"]) - 1
            self._changed()
            self.status(u"Pass %s ajoutée. Clique les cases pour régler chaque élément."
                        % self.model["passes"][self.focus]["name"], "ok")

        def _set_focus(self, index):
            self.focus = index
            self._refresh()

        def _pass_menu(self, index, pos):
            p = self.model["passes"][index]
            menu = QtWidgets.QMenu(self)
            if is_scene(p):
                menu.addSection(u"◇ Ton layer %s" % p["layer"])
                if pending(p):
                    menu.addAction(u"Oublier mes changements (✎ %d)" % pending(p), lambda: (revert(p), self._changed()))
                menu.addAction(u"Changer la couleur (dans le tableau)", lambda: self._recolor(index))
                menu.addAction(u"Dupliquer en pass toolbox (●)", lambda: self._dup(index))
                menu.addSeparator()
                for st in STATES:
                    menu.addAction(u"Toute la colonne : %s" % STATE_INFO[st][1],
                                   lambda s=st: self._fill_column(index, s))
                menu.addSeparator()
                menu.addAction(u"Supprimer ce layer de Render Setup...", lambda: self._delete(index))
                menu.exec_(pos)
                return
            menu.addAction(u"Renommer...", lambda: self._rename(index))
            menu.addAction(u"Changer la couleur", lambda: self._recolor(index))
            menu.addAction(u"Dupliquer", lambda: self._dup(index))
            menu.addAction(u"Désactiver le rendu" if p.get("enabled", True) else u"Activer le rendu",
                           lambda: self._toggle(index))
            menu.addSeparator()
            if index > 0:
                menu.addAction(u"◀ Déplacer à gauche", lambda: self._move(index, -1))
            if index < len(self.model["passes"]) - 1:
                menu.addAction(u"Déplacer à droite ▶", lambda: self._move(index, 1))
            menu.addSeparator()
            for st in STATES:
                menu.addAction(u"Toute la colonne : %s" % STATE_INFO[st][1], lambda s=st: self._fill_column(index, s))
            menu.addSeparator()
            menu.addAction(u"Supprimer la pass", lambda: self._delete(index))
            menu.exec_(pos)

        def _rename(self, index):
            p = self.model["passes"][index]
            txt, ok = QtWidgets.QInputDialog.getText(self, u"Renommer la pass", u"Nom :", text=p["name"])
            if ok and txt.strip():
                p["name"] = safe_name(txt).upper()
                self._changed()

        def _recolor(self, index):
            p = self.model["passes"][index]
            p["color"] = PALETTE[(PALETTE.index(p["color"]) + 1) % len(PALETTE)] if p["color"] in PALETTE else PALETTE[0]
            self._changed()

        def _dup(self, index):
            p = duplicate_pass(self.model, index)
            self.focus = index + 1
            self._changed()
            dropped = p.pop("dropped", None) or []
            if dropped:
                self.status(u"Pass %s créée. Non repris (à refaire à la main si besoin) : %s"
                            % (p["name"], u" · ".join(dropped[:3]) + (u" …" if len(dropped) > 3 else u"")), "warn")

        def _toggle(self, index):
            p = self.model["passes"][index]
            p["enabled"] = not p.get("enabled", True)
            self._changed()

        def _move(self, index, d):
            ps = self.model["passes"]
            ps[index], ps[index + d] = ps[index + d], ps[index]
            self.focus = index + d
            self._changed()

        def _fill_column(self, index, st):
            p = self.model["passes"][index]
            for it in self.model["items"]:
                set_state(self.model, p, it["node"], st if (st in LIGHT_STATES or not is_light(it)) else "on")
            self._changed()

        def _delete(self, index):
            p = self.model["passes"][index]
            if is_scene(p):
                ans = QtWidgets.QMessageBox.question(
                    self, u"Render Passes", u"Supprimer TON layer « %s » de Render Setup ?\n\nCtrl+Z dans Maya le "
                    u"ramène." % p["layer"])
                if ans != QtWidgets.QMessageBox.Yes:
                    return
                try:
                    delete_scene_layer(p["layer"])
                except Exception as e:  # noqa
                    self.status(u"Suppression impossible : %s" % e, "error")
                    return
                self._read_scene()
                self._changed()
                self.status(u"Layer %s supprimé. Ctrl+Z le ramène." % p["layer"], "ok")
                return
            name = self.model["passes"][index]["name"]
            del self.model["passes"][index]
            self._changed()
            self.status(u"Pass %s supprimée du tableau (son layer reste jusqu'au prochain APPLIQUER)." % name, "info")

        # -------------------------------------------------- cases
        def _cell_clicked(self, r, c):
            if QtWidgets.QApplication.keyboardModifiers() & (QtCore.Qt.ShiftModifier | QtCore.Qt.ControlModifier):
                return                               # sélection multiple : la légende ou 1-4 appliquent
            it, p = self.model["items"][r], self.model["passes"][c]
            set_state(self.model, p, it["node"], cycle(state_of(p, it), is_light(it)))
            refocus = c != self.focus
            self.focus = c
            if refocus:
                self._changed()
            else:                                    # même colonne : on ne redessine que la case (fluide)
                self._update_cell(r, c)
                self._light_changed()
            self.table.setCurrentCell(r, c)

        def _set_selected(self, st):
            cells = self.table.selectedIndexes()
            if not cells:
                self.status(u"Sélectionne des cases (glisser, Maj ou Ctrl), puis choisis l'état.", "warn")
                return
            for ix in cells:
                it, p = self.model["items"][ix.row()], self.model["passes"][ix.column()]
                set_state(self.model, p, it["node"], st if (st in LIGHT_STATES or not is_light(it)) else "on")
            self._changed()

        def keyPressEvent(self, event):
            keys = {QtCore.Qt.Key_1: "on", QtCore.Qt.Key_2: "matte", QtCore.Qt.Key_3: "shadow",
                    QtCore.Qt.Key_4: "catcher", QtCore.Qt.Key_5: "clay", QtCore.Qt.Key_6: "off"}
            if event.key() in keys and self.table.selectedIndexes():
                self._set_selected(keys[event.key()])
                return
            if event.key() in (QtCore.Qt.Key_Delete, QtCore.Qt.Key_Backspace) and self.table.selectedIndexes():
                self._remove_rows(sorted(set(ix.row() for ix in self.table.selectedIndexes())))
                return
            super(RenderPasses, self).keyPressEvent(event)

        def _cell_menu(self, pos):
            ix = self.table.indexAt(pos)
            if not ix.isValid():
                return
            if not self.table.selectionModel().isSelected(ix):
                self.table.setCurrentCell(ix.row(), ix.column())
            menu = QtWidgets.QMenu(self)
            for st in STATES:
                sym, name, col, tip = STATE_INFO[st]
                menu.addAction(u"%s  %s" % (sym, name), lambda s=st: self._set_selected(s))
            menu.exec_(self.table.viewport().mapToGlobal(pos))

        # -------------------------------------------------- éléments
        def _add_selection(self):
            sel = self._selected_nodes()
            if not sel:
                self.status(u"Sélectionne des groupes, objets ou lumières dans Maya, puis reclique.", "warn")
                return
            added = add_items(self.model, [describe(n) for n in sel if "." not in n])
            self._rescan()
            self._changed()
            self.status(u"%d ligne(s) ajoutée(s). Elles sont Absentes des passes existantes (lumières : allumées)."
                        % len(added), "ok")

        def _fill_scene(self):
            try:
                items = scene_top_items()
            except Exception:
                items = []
            added = add_items(self.model, items)
            self._rescan()
            self._changed()
            self.status(u"%d groupe(s) du haut de la scène ajouté(s)." % len(added), "ok" if added else "info")

        def _fill_sets(self):
            try:
                items = scene_sets()
            except Exception:
                items = []
            added = add_items(self.model, items)
            self._rescan()
            self._changed()
            self.status(u"%d set(s) ajouté(s) (un set = une ligne avec tous ses membres)." % len(added)
                        if added else u"Aucun set à ajouter (Create > Sets > Set pour en faire un).",
                        "ok" if added else "info")

        def _remove_rows(self, rows):
            items = [self.model["items"][r] for r in rows if 0 <= r < len(self.model["items"])]
            if not items:
                return
            if len(items) > 1 and QtWidgets.QMessageBox.question(
                    self, u"Render Passes", u"Retirer %d lignes du tableau ?\n%s\n\n(Rien n'est supprimé dans Maya ; "
                    u"dans tes layers ◇, la ligne réapparaît à la prochaine lecture.)"
                    % (len(items), u", ".join(it["label"] for it in items[:8]))) != QtWidgets.QMessageBox.Yes:
                return
            for it in items:
                remove_item(self.model, it["node"])
            self._changed()
            self.status(u"%d ligne(s) retirée(s) du tableau." % len(items), "ok")

        def _select_item(self, r):
            try:
                it = self.model["items"][r]
                _cmds().select([m for m in members_of(it) if _cmds().objExists(m)] or it["node"], replace=True)
            except Exception as e:  # noqa
                self.status(u"Introuvable dans la scène : %s" % e, "warn")

        def _item_menu(self, pos):
            r = self.table.verticalHeader().logicalIndexAt(pos)
            if r < 0:
                return
            it = self.model["items"][r]
            menu = QtWidgets.QMenu(self)
            menu.addAction(u"Sélectionner dans Maya", lambda: self._select_item(r))
            menu.addAction(u"Nouvelle pass : %s seul%s" % (it["label"], u"e allumée" if is_light(it) else u" (reste en matte)"),
                           lambda: self._solo(r))
            menu.addSeparator()
            for st in STATES:
                if is_light(it) and st not in LIGHT_STATES:
                    continue
                menu.addAction(u"Toute la ligne : %s" % STATE_INFO[st][1], lambda s=st: self._fill_row(r, s))
            menu.addSeparator()
            menu.addAction(u"Retirer la ligne", lambda: (remove_item(self.model, it["node"]), self._changed()))
            menu.exec_(self.table.verticalHeader().mapToGlobal(pos))

        def _fill_row(self, r, st):
            it = self.model["items"][r]
            for p in self.model["passes"]:
                set_state(self.model, p, it["node"], st)
            self._changed()

        # -------------------------------------------------- Maya
        def _apply(self):
            try:
                sc = scene_info(self.model)
            except Exception:
                sc = None
            al = validate(self.model, existing_nodes(self.model), sc)
            errs = [t for lv, t in al if lv == "error"]
            if errs:
                ans = QtWidgets.QMessageBox.question(
                    self, u"Render Passes", u"Le tableau a des erreurs :\n\n- " + u"\n- ".join(errs)
                    + u"\n\nAppliquer quand même ?")
                if ans != QtWidgets.QMessageBox.Yes:
                    self.status(u"Annulé : corrige d'abord les alertes rouges.", "warn")
                    return
            touched = [(p["layer"], pending(p)) for p in self.model["passes"] if is_scene(p) and pending(p)]
            if touched and QtWidgets.QMessageBox.question(
                    self, u"Render Passes", u"Écrire tes changements dans TES layers ?\n\n" +
                    u"\n".join(u"◇ %s : ✎ %d changement(s)" % t for t in touched) +
                    u"\n\nIls vont dans des collections JTB_ ajoutées à la fin de chaque layer ; tes collections "
                    u"ne sont pas modifiées. Ctrl+Z annule tout.") != QtWidgets.QMessageBox.Yes:
                return
            try:
                n, problems = apply(self.model)
            except Exception as e:  # noqa : jamais d'erreur Python brute pour l'artiste
                import traceback
                traceback.print_exc()
                self.status(u"Échec : %s (détail dans le Script Editor). Ctrl+Z annule ce qui a été créé." % e,
                            "error")
                return
            edited = self.model.pop("last_edited", [])
            self._read_scene()
            self._rescan()
            self._changed()
            done = []
            if n:
                done.append(u"%d pass(es) ● refaite(s)" % n)
            if edited:
                done.append(u"%d layer(s) ◇ mis à jour (%s)" % (len(edited), u", ".join(edited[:4])))
            txt = u" · ".join(done) or u"Rien à écrire"
            if problems:
                for pb in problems:
                    print("[%s] %s" % (TOOL, pb))
                self.status(u"%s, %d souci(s) (détail dans le Script Editor). Ctrl+Z annule." % (txt, len(problems)),
                            "warn")
            else:
                self.status(u"%s. Ctrl+Z annule." % txt, "ok")

        def _view(self, master=False):
            try:
                if master:
                    switch_to(None)
                    self.status(u"Viewport : masterLayer.", "info")
                    return
                if not self.model["passes"]:
                    return
                name = layer_name(self.model["passes"][self.focus])
                if switch_to(name):
                    self.status(u"Viewport : %s." % name, "ok")
                else:
                    self.status(u"%s n'existe pas encore : clique APPLIQUER." % name, "warn")
            except Exception as e:  # noqa
                self.status(u"Render Setup indisponible : %s" % e, "warn")

        def _render(self):
            if not self.model["passes"]:
                return
            name = layer_name(self.model["passes"][self.focus])
            try:
                if render_pass(name):
                    self.status(u"Rendu de %s lancé." % name, "ok")
                else:
                    self.status(u"%s n'existe pas encore : clique APPLIQUER." % name, "warn")
            except Exception as e:  # noqa
                self.status(u"Rendu impossible : %s" % e, "warn")

        def _example(self):
            cmds = _cmds()
            try:
                dirty = cmds.file(query=True, modified=True)
            except Exception:
                dirty = False
            msg = u"Ouvrir une NOUVELLE scène et y construire l'exemple (9 passes, tous les cas) ?"
            if dirty:
                msg += u"\n\nLa scène actuelle a des changements non enregistrés : ils seront perdus."
            if QtWidgets.QMessageBox.question(self, u"Render Passes", msg) != QtWidgets.QMessageBox.Yes:
                return
            try:
                cmds.file(new=True, force=True)
                folder = os.path.join(cmds.internalVar(userAppDir=True), "jerem_toolbox", "exemple_render_passes")
                self.model, ass = build_example_scene(folder)
            except Exception as e:  # noqa
                import traceback
                traceback.print_exc()
                self.status(u"Exemple incomplet : %s (détail dans le Script Editor)." % e, "error")
                return
            self.focus = 0
            self._read_scene(quiet=True)
            self._rescan()
            self._refresh()
            self.status(u"Scène exemple prête : 9 passes. Lis les alertes, puis APPLIQUER. StandIn : %s" % ass, "ok")

        def _remove(self):
            try:
                n = remove_layers(self.model)
            except Exception as e:  # noqa
                self.status(u"Retrait impossible : %s" % e, "warn")
                return
            self._refresh()
            self.status(u"%d layer(s) rp_ retirés. Ctrl+Z annule." % n, "ok")

        def _clear(self):
            ans = QtWidgets.QMessageBox.question(self, u"Render Passes", u"Vider le tableau (les layers restent) ?")
            if ans == QtWidgets.QMessageBox.Yes:
                applied = self.model.get("applied", [])
                self.model = new_model()
                self.model["applied"] = applied
                self._read_scene(quiet=True)
                self._changed()

    return RenderPasses.launch()
