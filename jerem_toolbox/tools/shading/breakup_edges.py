# -*- coding: utf-8 -*-
"""
Breakup Edges - usure d'arêtes procédurale ajoutée à un shader, fait ou pas fait.

Réseau (repris du breakup_edges.ma de Jérémie, mêmes valeurs par défaut) :

    aiCurvature (arêtes) ─┐
    aiNoise fin ─────────┼─ aiLayerRgba ─ aiRange (inversé, smoothstep) ─┐
    aiNoise large (opt.) ┘                                               ├─ bump2d ─ shader.normalCamera
    [normal existante] ─ aiRoundCorners (arêtes arrondies) ──────────────┘

La normale déjà branchée sur le shader (normal map, bump) n'est pas perdue : elle passe dans
aiRoundCorners, sous le bump. [Retirer] la rebranche telle qu'elle était.

Moteur pur (testé hors Maya) : DEFAULTS, PRESETS, spec(values), values_from_attrs().
"""
from __future__ import print_function

TOOL = "Breakup Edges"
TAG = "jtbBreakup"          # sur chaque noeud créé : le shader servi
ORIG = "jtbBreakupOrig"     # sur le bump : la source d'origine de normalCamera ("" = rien)
SUFFIX = "_brk"
# sur le bump : les réglages artiste AVANT le mix (sinon le mix à 0 les effacerait)
META = ("jtbDepth", "jtbRound", "jtbMix")

# valeurs artiste (unités de la scène, cm)
DEFAULTS = {
    "depth": 0.4,        # intensité du relief (bump2d.bumpDepth)
    "width": 5.0,        # largeur de l'usure le long des arêtes (aiCurvature.radius)
    "fine": 6.67,        # taille du bruit fin (1 / aiNoise.scale)
    "large_on": False,   # bruit large (3e couche du fichier, désactivée)
    "large": 20.0,       # taille du bruit large
    "threshold": 0.5,    # seuil (centre de aiRange.input_min / max)
    "softness": 0.6,     # douceur (écart input_max - input_min)
    "round_on": True,    # arêtes arrondies (aiRoundCorners)
    "round": 1.0,        # rayon d'arrondi
    "mix_on": False,     # dosage global activé (sinon l'effet est à 100 %)
    "mix": 1.0,          # dosage global 0 -> 1 : multiplie l'intensité et l'arrondi
}
LIMITS = {"depth": (0.0, 2.0), "width": (0.1, 50.0), "fine": (0.5, 100.0), "large": (1.0, 300.0),
          "threshold": (0.0, 1.0), "softness": (0.02, 1.0), "round": (0.0, 10.0),
          "mix": (0.0, 1.0)}
PRESETS = [
    ("leger", u"Léger", {"depth": 0.2, "width": 2.5, "softness": 0.8, "round": 0.5}),
    ("moyen", u"Moyen (ton fichier)", {}),
    ("abime", u"Abîmé", {"depth": 0.8, "width": 9.0, "fine": 4.0, "large_on": True, "softness": 0.4,
                         "round": 1.5}),
]
ROLES = ("curv", "noise", "noise2", "layer", "range", "round", "bump")
LAYER_OP = 23           # opération des couches 2 et 3 de aiLayerRgba, reprise telle quelle du fichier


def clamp(key, v):
    lo, hi = LIMITS.get(key, (None, None))
    if lo is None:
        return v
    return min(max(float(v), lo), hi)


def with_preset(key, base=None):
    v = dict(DEFAULTS)
    v.update(base or {})
    for k, _label, vals in PRESETS:
        if k == key:
            v.update(DEFAULTS)
            v.update(vals)
    return v


def node_names(shader):
    base = shader.split(":")[-1].split("|")[-1]
    return dict((r, "%s%s_%s" % (base, SUFFIX, r)) for r in ROLES)


def spec(values):
    """Attributs à poser sur chaque rôle, d'après les valeurs artiste. (Pur : testé.)"""
    v = dict(DEFAULTS)
    v.update(values or {})
    lo = clamp("threshold", v["threshold"] - v["softness"] / 2.0)
    hi = clamp("threshold", v["threshold"] + v["softness"] / 2.0)
    if hi - lo < 0.01:
        hi = min(lo + 0.01, 1.0)
    m = clamp("mix", v["mix"]) if v["mix_on"] else 1.0
    fine = 1.0 / max(v["fine"], 1e-4)
    large = 1.0 / max(v["large"], 1e-4)
    return {
        "curv": {"radius": float(v["width"])},
        "noise": {"octaves": 4, "distortion": 1.4611872434616089, "scale": (fine, fine, fine),
                  "offset": (1.0, 0.0, 0.0), "coord_space": 0},
        "noise2": {"octaves": 4, "distortion": 0.18264840543270111, "scale": (large, large, large),
                   "offset": (1.0, 0.0, 0.0), "coord_space": 0},
        "layer": {"enable2": True, "operation2": LAYER_OP, "enable3": bool(v["large_on"]), "operation3": LAYER_OP},
        "range": {"input_min": lo, "input_max": hi, "output_min": 0.5, "output_max": 0.0, "smoothstep": True},
        "round": {"radius": float(v["round"]) * m if v["round_on"] else 0.0, "self_only": True},
        "bump": {"bumpDepth": float(v["depth"]) * m, "provide3d": True,
                 # mémoire des réglages (jtbRound < 0 = arrondi coupé, jtbMix < 0 = mix coupé)
                 "jtbDepth": float(v["depth"]),
                 "jtbRound": float(v["round"]) if v["round_on"] else -float(v["round"]),
                 "jtbMix": m if v["mix_on"] else -1.0},
    }


TYPES = {"curv": "aiCurvature", "noise": "aiNoise", "noise2": "aiNoise", "layer": "aiLayerRgba",
         "range": "aiRange", "round": "aiRoundCorners", "bump": "bump2d"}
LINKS = [("curv", "out", "layer", "input1"), ("noise", "out", "layer", "input2"),
         ("noise2", "out", "layer", "input3"), ("layer", "out", "range", "input"),
         ("range", "outColorR", "bump", "bumpValue"), ("round", "out", "bump", "normalCamera")]


def values_from_attrs(a):
    """Inverse de spec : relit les valeurs artiste d'un réseau existant. a = {rôle: {attr: valeur}}."""
    v = dict(DEFAULTS)
    try:
        v["depth"] = float(a["bump"]["bumpDepth"])
        v["width"] = float(a["curv"]["radius"])
        sc = a["noise"]["scale"]
        v["fine"] = round(1.0 / max(float(sc[0] if isinstance(sc, (list, tuple)) else sc), 1e-4), 3)
        sc2 = a["noise2"]["scale"]
        v["large"] = round(1.0 / max(float(sc2[0] if isinstance(sc2, (list, tuple)) else sc2), 1e-4), 3)
        v["large_on"] = bool(a["layer"]["enable3"])
        lo, hi = float(a["range"]["input_min"]), float(a["range"]["input_max"])
        v["threshold"], v["softness"] = round((lo + hi) / 2.0, 4), round(hi - lo, 4)
        r = float(a["round"]["radius"])
        v["round_on"] = r > 0
        v["round"] = r if r > 0 else DEFAULTS["round"]
    except (KeyError, TypeError, ValueError):
        pass
    b = a.get("bump", {}) if isinstance(a, dict) else {}
    try:                                    # v0.26 : réglages d'avant le mix (absents sur un réseau 0.25)
        if "jtbMix" in b:
            mx = float(b["jtbMix"])
            v["mix_on"], v["mix"] = mx >= 0, (mx if mx >= 0 else 1.0)
        if "jtbDepth" in b:
            v["depth"] = float(b["jtbDepth"])
        if "jtbRound" in b:
            r = float(b["jtbRound"])
            v["round_on"] = r > 0
            v["round"] = abs(r) if r else DEFAULTS["round"]
    except (TypeError, ValueError):
        pass
    return v


PRESET_KEYS = ("depth", "width", "fine", "large_on", "threshold", "softness", "round_on", "round")


def preset_of(values):
    """Clé du preset qui correspond à ces réglages, None si retouchés (« perso »). Le mix est
    à part : un preset dosé à 50 % reste ce preset. (Pur : testé.)"""
    v = dict(DEFAULTS)
    v.update(values or {})
    for key, _label, _vals in PRESETS:
        p = with_preset(key)
        keys = PRESET_KEYS + (("large",) if p["large_on"] else ())
        if all(abs(float(v[k]) - float(p[k])) <= 0.011 * max(1.0, abs(float(p[k]))) for k in keys):
            return key
    return None


def changed_values(current, key, value):
    """Réglages d'un shader après avoir touché UN curseur : ses autres réglages restent les siens.
    (Pur : testé.)"""
    v = dict(DEFAULTS)
    v.update(current or {})
    v[key] = bool(value) if key.endswith("_on") else clamp(key, value)
    return v


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


def _set(cmds, node, attr, value):
    plug = "%s.%s" % (node, attr)
    if not cmds.attributeQuery(attr, node=node, exists=True):
        return False
    try:
        if isinstance(value, (list, tuple)):
            try:
                cmds.setAttr(plug, *value)
            except Exception:
                cmds.setAttr(plug, *value, type="double3")
        else:
            cmds.setAttr(plug, value)
        return True
    except Exception:
        return False


def shaders_from_selection(create_missing=True):
    """(shaders, objets sans vrai shader). Sélection : objets, faces, shaders ou SG (Hypershade)."""
    from jerem_toolbox.core import shading
    cmds = _cmds()
    targets, mats, sgs, _tex, _ref = shading.classify_selection()
    out, bare = list(mats), []
    for sg in sgs:
        out += cmds.listConnections(sg + ".surfaceShader") or []
    for t in targets:
        node = t.split(".")[0]
        found = []
        for sg in cmds.listConnections(node, type="shadingEngine") or []:
            if sg == "initialShadingGroup":
                continue
            found += cmds.listConnections(sg + ".surfaceShader") or []
        if found:
            out += found
        else:
            bare.append(t)
    shaders, skipped = surface_shaders(out)
    LAST_SKIPPED[:] = skipped
    return shaders, bare


LAST_SKIPPED = []           # shaders sans normale trouvés à la dernière lecture de la sélection


def surface_shaders(nodes, depth=0):
    """Shaders qui ont une normale (normalCamera). Un shader de mélange (aiMixShader, aiLayerShader,
    aiSwitch...) n'en a pas : on descend dans les shaders qu'il mélange. Retour (shaders, ignorés)."""
    cmds = _cmds()
    found, skipped = [], []
    for n in nodes:
        if n in found:
            continue
        if cmds.attributeQuery("normalCamera", node=n, exists=True):
            found.append(n)
            continue
        inputs = [i for i in (cmds.listConnections(n, source=True, destination=False) or [])
                  if cmds.ls(i, materials=True)]
        if inputs and depth < 4:
            sub, sk = surface_shaders(inputs, depth + 1)
            found += [x for x in sub if x not in found]
            skipped += sk
        else:
            skipped.append(n)
    return found, skipped


def make_shader_for(targets):
    """aiStandardSurface neuf (nommé selon la nomenclature) pour des objets sans vrai shader."""
    from jerem_toolbox.core import nomenclature, shading
    cmds = _cmds()
    base = targets[0].split(".")[0].split("|")[-1]
    for sfx in ("Shape", nomenclature.suffix("mesh") or "_mesh", "_geo"):
        if base.endswith(sfx):
            base = base[:-len(sfx)]
    name = base + (nomenclature.suffix("material") or "_SH")
    sh = cmds.shadingNode("aiStandardSurface", asShader=True, name=name)
    shading.force_assign(targets, shading.sg_of(sh))
    return sh


def _upstream(cmds, node, attr):
    """Noeud breakup (tagué) branché sur node.attr, sinon None."""
    src = cmds.listConnections("%s.%s" % (node, attr), source=True, destination=False) or []
    src = src[0].split(".")[0] if src else None
    return src if src and cmds.attributeQuery(TAG, node=src, exists=True) else None


def find(shader):
    """{rôle: noeud} du breakup de ce shader (vide s'il n'en a pas).

    v0.26.1 : on suit les BRANCHEMENTS depuis shader.normalCamera, pas les noms. Un shader dupliqué
    (rock_SH1), renommé ou dont Maya a renuméroté les noeuds (…_brk_bump1) est retrouvé quand même."""
    cmds = _cmds()
    out = {}
    bump = _upstream(cmds, shader, "normalCamera")
    if bump:
        out["bump"] = bump
        # LINKS à l'envers : (a.out -> b.inp) ; on remonte depuis le bump
        for _ in range(3):
            for a, _out, b, inp in LINKS:
                if b in out and a not in out:
                    n = _upstream(cmds, out[b], inp)
                    if n:
                        out[a] = n
        return out
    for role, name in node_names(shader).items():          # réseau débranché à la main : par les noms
        if cmds.objExists(name) and cmds.attributeQuery(TAG, node=name, exists=True):
            out[role] = name
    return out


def read(shader):
    cmds = _cmds()
    nodes = find(shader)
    a = {}
    for role, node in nodes.items():
        a[role] = {}
        for attr in spec({})[role]:
            try:
                val = cmds.getAttr("%s.%s" % (node, attr))
                a[role][attr] = val[0] if isinstance(val, list) and val and isinstance(val[0], tuple) else val
            except Exception:
                pass
    return values_from_attrs(a)


def _ensure_meta(cmds, bump):
    for attr in META:
        if not cmds.attributeQuery(attr, node=bump, exists=True):
            cmds.addAttr(bump, longName=attr, attributeType="double")


def update(shader, values):
    """Règle un breakup existant (sliders en direct)."""
    cmds = _cmds()
    nodes = find(shader)
    if "bump" in nodes:
        _ensure_meta(cmds, nodes["bump"])
    sp = spec(values)
    for role, node in nodes.items():
        for attr, val in sp[role].items():
            _set(cmds, node, attr, val)
    prev = preview_nodes(shader)
    if "rng" in prev:                          # l'aperçu du masque suit les curseurs
        for attr, val in mask_spec(values).items():
            _set(cmds, prev["rng"], attr, val)
    return bool(nodes)


# --------------------------------------------------------------------------- aperçu du masque (IPR)
PREVIEW_TAG = "jtbBreakupPreview"   # sur les noeuds d'aperçu : le shader servi
PREVIEW_PREV = "jtbPrevSurface"     # sur l'aiFlat : « sg=source;sg2=; » (Arnold Surface Shader d'avant)


def mask_spec(values):
    """aiRange d'aperçu : même seuil / douceur que le vrai, sortie 0 -> 1 (blanc = usé). (Pur : testé.)"""
    r = spec(values)["range"]
    return {"input_min": r["input_min"], "input_max": r["input_max"], "output_min": 0.0, "output_max": 1.0,
            "smoothstep": True}


def preview_nodes(shader):
    cmds = _cmds()
    base = shader.split(":")[-1].split("|")[-1]
    out = {}
    for role in ("rng", "flat"):
        n = "%s%s_mask%s" % (base, SUFFIX, role.capitalize())
        if cmds.objExists(n) and cmds.attributeQuery(PREVIEW_TAG, node=n, exists=True):
            out[role] = n
    return out


def shading_groups(shader):
    return [sg for sg in (_cmds().listConnections(shader, type="shadingEngine") or [])]


def preview_on(shader, values):
    """Le mesh rend le MASQUE d'usure (noir / blanc) dans Arnold, via le « Surface Shader » Arnold du SG :
    le vrai shader n'est pas touché. False si impossible (pas de breakup, MtoA absent)."""
    cmds = _cmds()
    nodes = find(shader)
    if "layer" not in nodes or preview_nodes(shader):
        return bool(preview_nodes(shader))
    sgs = [sg for sg in shading_groups(shader) if cmds.attributeQuery("aiSurfaceShader", node=sg, exists=True)]
    if not sgs:
        return False
    base = shader.split(":")[-1].split("|")[-1]
    rng = cmds.shadingNode("aiRange", asUtility=True, name="%s%s_maskRng" % (base, SUFFIX))
    flat = cmds.shadingNode("aiFlat", asShader=True, name="%s%s_maskFlat" % (base, SUFFIX))
    for n in (rng, flat):
        cmds.addAttr(n, longName=PREVIEW_TAG, dataType="string")
        cmds.setAttr(n + "." + PREVIEW_TAG, shader, type="string")
    for attr, val in mask_spec(values).items():
        _set(cmds, rng, attr, val)
    cmds.connectAttr(nodes["layer"] + ".out", rng + ".input", force=True)
    cmds.connectAttr(rng + ".outColor", flat + ".color", force=True)
    prev = []
    for sg in sgs:
        src = cmds.listConnections(sg + ".aiSurfaceShader", source=True, destination=False, plugs=True) or []
        prev.append(u"%s=%s" % (sg, src[0] if src else u""))
        cmds.connectAttr(flat + ".outColor", sg + ".aiSurfaceShader", force=True)
    cmds.addAttr(flat, longName=PREVIEW_PREV, dataType="string")
    cmds.setAttr(flat + "." + PREVIEW_PREV, u";".join(prev), type="string")
    return True


def preview_off(shader):
    """Remet le rendu normal (et l'éventuel Surface Shader Arnold d'avant)."""
    cmds = _cmds()
    prev = preview_nodes(shader)
    if not prev:
        return False
    if "flat" in prev and cmds.attributeQuery(PREVIEW_PREV, node=prev["flat"], exists=True):
        for pair in (cmds.getAttr(prev["flat"] + "." + PREVIEW_PREV) or u"").split(u";"):
            sg, _eq, src = pair.partition(u"=")
            if src and cmds.objExists(src.split(".")[0]) and cmds.objExists(sg):
                cmds.connectAttr(src, sg + ".aiSurfaceShader", force=True)
    cmds.delete(list(prev.values()))
    return True


def previews_in_scene():
    """Shaders dont l'aperçu du masque est encore actif (à couper avant de sauver)."""
    cmds = _cmds()
    out = []
    for n in cmds.ls(type="aiFlat") or []:
        if cmds.attributeQuery(PREVIEW_TAG, node=n, exists=True):
            out.append(cmds.getAttr(n + "." + PREVIEW_TAG))
    return out


def check_applied(shader, values):
    """Relit les noeuds après un réglage : liste des « noeud.attr » que Maya n'a pas pris."""
    cmds = _cmds()
    sp = spec(values)
    bad = []
    for role, node in find(shader).items():
        for attr, want in sp[role].items():
            if not cmds.attributeQuery(attr, node=node, exists=True):
                continue
            try:
                got = cmds.getAttr("%s.%s" % (node, attr))
            except Exception:
                continue
            if isinstance(got, list) and got and isinstance(got[0], tuple):
                got = got[0]
            w = want if isinstance(want, (list, tuple)) else (want,)
            g = got if isinstance(got, (list, tuple)) else (got,)
            try:
                if any(abs(float(a) - float(b)) > 1e-3 for a, b in zip(w, g)):
                    bad.append(u"%s.%s" % (node, attr))
            except (TypeError, ValueError):
                pass
    return bad


def readout_text(shader):
    """Ligne courte « ce qui est VRAIMENT sur les noeuds » (relu dans Maya)."""
    cmds = _cmds()
    n = find(shader)
    if "bump" not in n:
        return u""
    g = lambda node, a: cmds.getAttr("%s.%s" % (node, a))
    parts = [u"relief %.2f" % g(n["bump"], "bumpDepth")]
    if "curv" in n:
        parts.append(u"usure %.1f cm" % g(n["curv"], "radius"))
    if "range" in n:
        parts.append(u"seuil %.2f-%.2f" % (g(n["range"], "input_min"), g(n["range"], "input_max")))
    if "round" in n:
        parts.append(u"arrondi %.2f cm" % g(n["round"], "radius"))
    return u"Sur %s : %s" % (shader.split("|")[-1], u" · ".join(parts))


def diagnostic(shaders, bare):
    cmds = _cmds()
    out = [u"[%s] DIAGNOSTIC" % TOOL, u"  shaders trouvés : %s" % (shaders or u"aucun"),
           u"  objets sans shader : %s" % (bare or u"aucun"), u"  ignorés : %s" % (LAST_SKIPPED or u"aucun")]
    for s in shaders:
        src = cmds.listConnections(s + ".normalCamera", source=True, destination=False, plugs=True) or []
        out.append(u"  - %s.normalCamera <- %s" % (s, src[0] if src else u"(rien)"))
        nodes = find(s)
        if not nodes:
            out.append(u"      pas de breakup (cherché : %s_brk_*)" % node_names(s)["bump"].rsplit("_", 1)[0])
            continue
        for role in ROLES:
            node = nodes.get(role)
            if not node:
                out.append(u"      %-6s MANQUANT" % role)
                continue
            vals = []
            for attr in spec({})[role]:
                try:
                    vals.append(u"%s=%s" % (attr, cmds.getAttr("%s.%s" % (node, attr))))
                except Exception:
                    vals.append(u"%s=?" % attr)
            locked = [a for a in spec({})[role] if cmds.attributeQuery(a, node=node, exists=True)
                      and cmds.getAttr("%s.%s" % (node, a), lock=True)]
            out.append(u"      %-6s %s  %s%s" % (role, node, u" ".join(vals),
                                                u"  VERROUILLÉ : %s" % locked if locked else u""))
        out.append(u"      réglages relus : %s" % read(s))
    return u"\n".join(out)


def open_ipr():
    """Ouvre l'Arnold RenderView (l'usure ne se voit qu'au rendu). True si ouverte."""
    try:
        from mtoa.ui import arnoldmenu
        arnoldmenu.arnoldMtoARenderView()
        return True
    except Exception:
        pass
    try:
        _cmds().arnoldRenderView(mode="open")
        return True
    except Exception:
        return False


def add(shader, values):
    """Construit le réseau sur ce shader (ou le règle s'il existe déjà). Retour : texte de compte rendu."""
    cmds = _cmds()
    if find(shader):
        update(shader, values)
        return u"%s : breakup déjà là, réglé" % shader
    names = node_names(shader)
    sp = spec(values)
    nodes = {}
    for role in ROLES:
        n = cmds.shadingNode(TYPES[role], asUtility=True, name=names[role])
        cmds.addAttr(n, longName=TAG, dataType="string")
        cmds.setAttr(n + "." + TAG, shader, type="string")
        if role == "bump":
            _ensure_meta(cmds, n)
        for attr, val in sp[role].items():
            _set(cmds, n, attr, val)
        nodes[role] = n
    for a, out, b, inp in LINKS:
        cmds.connectAttr("%s.%s" % (nodes[a], out), "%s.%s" % (nodes[b], inp), force=True)
    src = (cmds.listConnections(shader + ".normalCamera", source=True, destination=False, plugs=True) or [""])[0]
    cmds.addAttr(nodes["bump"], longName=ORIG, dataType="string")
    cmds.setAttr(nodes["bump"] + "." + ORIG, src, type="string")
    note = u""
    if src:
        if cmds.attributeQuery("normal", node=nodes["round"], exists=True):
            cmds.connectAttr(src, nodes["round"] + ".normal", force=True)
            note = u" (ta normale %s gardée dessous)" % src.split(".")[0]
        else:
            cmds.connectAttr(src, nodes["bump"] + ".normalCamera", force=True)
            note = u" (normale %s gardée, sans arêtes arrondies)" % src.split(".")[0]
    cmds.connectAttr(nodes["bump"] + ".outNormal", shader + ".normalCamera", force=True)
    return u"%s : breakup ajouté%s" % (shader, note)


def remove(shader):
    """Retire le breakup et rebranche la normale d'origine."""
    cmds = _cmds()
    nodes = find(shader)
    if not nodes:
        return False
    preview_off(shader)
    src = u""
    if "bump" in nodes and cmds.attributeQuery(ORIG, node=nodes["bump"], exists=True):
        src = cmds.getAttr(nodes["bump"] + "." + ORIG) or u""
    cmds.delete(list(nodes.values()))
    if src and cmds.objExists(src.split(".")[0]):
        cmds.connectAttr(src, shader + ".normalCamera", force=True)
    return True


def apply_to_selection(values, create_missing=True):
    from jerem_toolbox.core.maya_utils import ensure_arnold, undo_chunk
    ensure_arnold()
    with undo_chunk("breakupEdges"):
        shaders, bare = shaders_from_selection()
        lines = []
        if bare and create_missing:
            sh = make_shader_for(bare)
            shaders.append(sh)
            lines.append(u"%s : créé pour %d objet(s) sans shader" % (sh, len(bare)))
        for s in shaders:
            try:
                lines.append(add(s, values))
            except Exception as e:  # noqa : shader verrouillé, référencé en lecture seule...
                lines.append(u"%s : NON fait (%s)" % (s, e))
        for s in LAST_SKIPPED:
            lines.append(u"%s : ignoré (pas de normale : ni normalCamera ni shader dedans)" % s)
    return shaders, lines


def _box(cmds, name, w, h, d, pos, parent=None):
    n = cmds.polyCube(name=name, width=w, height=h, depth=d)[0]
    cmds.xform(n, translation=pos)
    if parent:
        n = cmds.parent(n, parent)[0]
    return n


def build_example():
    """Scène d'exemple (scène neuve déjà ouverte) : un bâtiment qui partage UN shader avec breakup, comme
    dans breakup_edges.ma (2 shapes sur le même SG), et un cube à côté, parti de lambert1 (shader créé par
    l'outil). Sol, ciel, soleil, caméra. Retour : la liste des shaders."""
    from jerem_toolbox.core import shading
    from jerem_toolbox.core.maya_utils import ensure_arnold
    cmds = _cmds()
    ensure_arnold()
    grp = cmds.group(empty=True, name="batiment_grp")
    parts = [
        _box(cmds, "batiment_corps_geo", 600, 900, 400, (0, 450, 0), grp),          # le volume
        _box(cmds, "batiment_corniche_geo", 660, 40, 460, (0, 920, 0), grp),        # corniche du toit
        _box(cmds, "batiment_socle_geo", 640, 80, 440, (0, 40, 0), grp),            # socle
        _box(cmds, "batiment_pilastre_G_geo", 50, 820, 30, (-275, 450, 215), grp),  # pilastres
        _box(cmds, "batiment_pilastre_D_geo", 50, 820, 30, (275, 450, 215), grp),
    ]
    for i, y in enumerate((300, 600)):                                             # bandeaux d'étage
        parts.append(_box(cmds, "batiment_bandeau_%d_geo" % (i + 1), 620, 20, 420, (0, y, 0), grp))
    for i, x in enumerate((-150, 150)):                                            # appuis de fenêtre
        for j, y in enumerate((180, 480, 780)):
            parts.append(_box(cmds, "batiment_appui_%d%d_geo" % (i + 1, j + 1), 120, 12, 30, (x, y, 210), grp))
    bat = cmds.shadingNode("aiStandardSurface", asShader=True, name="batiment_SH")
    cmds.setAttr(bat + ".baseColor", 0.55, 0.5, 0.44, type="double3")
    cmds.setAttr(bat + ".specularRoughness", 0.6)
    shading.force_assign(parts, shading.sg_of(bat))
    add(bat, with_preset("moyen"))

    cube = _box(cmds, "cube_geo", 100, 100, 100, (550, 50, 150))                     # parti de lambert1
    cube_sh = make_shader_for([cube])
    add(cube_sh, with_preset("moyen"))

    ground = cmds.polyPlane(name="sol_geo", width=3000, height=3000, subdivisionsX=1, subdivisionsY=1)[0]
    try:
        sky = cmds.shadingNode("aiSkyDomeLight", asLight=True, name="ciel_lgt")
        sky_shape = (cmds.listRelatives(sky, shapes=True, fullPath=True) or [sky])[0]
        cmds.setAttr(sky_shape + ".intensity", 0.6)
    except Exception:
        pass
    sun = cmds.directionalLight(name="soleil_lgtShape", intensity=2.5)
    sun_t = (cmds.listRelatives(sun, parent=True) or [sun])[0]
    cmds.xform(sun_t, rotation=(-40, 35, 0))
    cam, _shape = cmds.camera(name="exemple_cam", focalLength=50)
    cmds.xform(cam, translation=(900, 450, 1500), rotation=(-8, 28, 0))
    try:
        cmds.setAttr("defaultRenderGlobals.currentRenderer", "arnold", type="string")
    except Exception:
        pass
    cmds.select(clear=True)
    return [bat, cube_sh, ground]


# =========================================================================== fenêtre
def show():
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label

    SLIDERS = [("depth", u"Intensité", 2, u"Force du relief d'usure (bump)."),
               ("width", u"Largeur de l'usure (cm)", 1, u"Jusqu'où l'usure mord depuis l'arête (rayon de courbure)."),
               ("fine", u"Taille des éclats (cm)", 1, u"Taille du bruit qui casse l'arête."),
               ("threshold", u"Seuil", 2, u"Plus haut = moins d'usure."),
               ("softness", u"Douceur", 2, u"Transition nette (bas) ou fondue (haut)."),
               ("round", u"Arrondi des arêtes (cm)", 2, u"aiRoundCorners : adoucit l'arête vive au rendu.")]

    class Breakup(ToolDialog):
        TOOL_ID = "breakup_edges"
        DEFAULT_SIZE = (430, 660)

        def build(self, layout):
            self.vals = dict(DEFAULTS)
            self.vals.update(prefs.get("breakup_values", {}) or {})
            self.spins = {}
            self._sel = None
            self._loading = False
            card = QtWidgets.QFrame()
            card.setObjectName("brkCard")
            card.setStyleSheet("#brkCard{background:%s;border:1px solid %s;border-left:4px solid %s;"
                               "border-radius:8px;}" % (style.C["card"], style.C["line"], style.C["accent"]))
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(12, 8, 12, 8)
            self.target = label(u"Cible : sélectionne des objets ou des shaders", "h2", wrap=False)
            self.detail = label(u"", "dim")
            self.readout = label(u"", "faint")
            self.readout.setToolTip(u"Relu sur les noeuds du shader après chaque réglage : la preuve que ça bouge.")
            cl.addWidget(self.target)
            cl.addWidget(self.detail)
            cl.addWidget(self.readout)
            layout.addWidget(card)

            pr = QtWidgets.QHBoxLayout()
            self.preset_btns = {}
            for key, text, _v in PRESETS:
                b = button(text, lambda *_a, k=key: self._preset(k), kind="flat",
                           tip=u"Surligné = le preset du shader sélectionné.")
                b.setCheckable(True)
                self.preset_btns[key] = b
                pr.addWidget(b)
            layout.addLayout(pr)
            self.preset_lbl = label(u"", "dim")
            layout.addWidget(self.preset_lbl)

            # dosage global, optionnel : la case fait apparaître le curseur
            self.mix_on = QtWidgets.QCheckBox(u"Mix : doser tout l'effet de 0 à 1")
            self.mix_on.setToolTip(u"0 = plus d'effet (les noeuds restent), 1 = tes réglages tels quels. "
                                   u"Agit sur l'intensité et l'arrondi ; tes autres réglages ne bougent pas.")
            self.mix_on.toggled.connect(self._mix_toggled)
            layout.addWidget(self.mix_on)
            self.mix_grid = QtWidgets.QWidget()
            mg = QtWidgets.QGridLayout(self.mix_grid)
            mg.setContentsMargins(0, 0, 0, 0)
            mg.setHorizontalSpacing(8)
            mg.setColumnStretch(1, 1)
            mg.setColumnMinimumWidth(0, 140)
            self._slider_row(mg, 0, ("mix", u"Mix", 2, u"Dosage global de l'effet."))
            layout.addWidget(self.mix_grid)

            g = QtWidgets.QGridLayout()
            g.setHorizontalSpacing(8)
            g.setColumnStretch(1, 1)
            g.setColumnMinimumWidth(0, 140)
            for r, row in enumerate(SLIDERS):
                self._slider_row(g, r, row)
            layout.addLayout(g)
            self.large_on = QtWidgets.QCheckBox(u"Ajouter un bruit large (grandes zones abîmées)")
            self.large_on.toggled.connect(lambda on: self._changed("large_on", on))
            self.round_on = QtWidgets.QCheckBox(u"Arêtes arrondies au rendu (aiRoundCorners)")
            self.round_on.toggled.connect(lambda on: self._changed("round_on", on))
            layout.addWidget(self.large_on)
            layout.addWidget(self.round_on)
            layout.addStretch(1)

            layout.addWidget(big_button(u"AJOUTER LE BREAKUP", self._add,
                                        tip=u"Sur les shaders de la sélection (objets, faces, shaders ou SG). "
                                            u"Ta normal map est gardée dessous. Un clic = un Ctrl+Z."))
            row = QtWidgets.QHBoxLayout()
            row.addWidget(button(u"Retirer", self._remove, kind="flat",
                                 tip=u"Supprime le réseau et rebranche la normale d'origine."))
            self.mask_btn = button(u"Voir le masque", self._mask, kind="flat",
                                   tip=u"Le mesh rend le masque d'usure en noir et blanc (blanc = usé) dans "
                                       u"l'IPR Arnold. Ton shader n'est pas touché ; reclique pour revenir.")
            self.mask_btn.setCheckable(True)
            row.addWidget(self.mask_btn)
            row.addWidget(button(u"Voir en IPR", self._ipr, kind="flat",
                                 tip=u"Ouvre l'Arnold RenderView : l'usure ne se voit pas dans le viewport."))
            row.addWidget(button(u"Sélectionner les noeuds", self._select_nodes, kind="flat",
                                 tip=u"Pour les ouvrir dans l'Hypershade."))
            layout.addLayout(row)
            self.add_more(u"Diagnostic (Script Editor)", self._diagnostic,
                          tip=u"Ce que l'outil trouve sur la sélection et les valeurs sur les noeuds.")
            self.create = self.add_option(u"Créer un aiStandardSurface pour les objets sans shader", True,
                                          prefs.get("breakup_create", True),
                                          on_change=lambda on: prefs.set("breakup_create", on))
            self._show_values(self.vals)
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(self._tick)
            self._timer.start(700)
            self._tick()

        def _slider_row(self, g, r, row):
            key, text, dec, tip = row
            lo, hi = LIMITS[key]
            lb = label(text, wrap=False)
            lb.setToolTip(tip)
            sl = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            sl.setRange(0, 1000)
            sp = QtWidgets.QDoubleSpinBox()
            sp.setMinimumHeight(30)
            sp.setRange(lo, hi)
            sp.setDecimals(dec)
            sp.setFixedWidth(80)
            sp.setSingleStep((hi - lo) / 100.0)
            # v0.26.2 : les slots relisent la VALEUR DU WIDGET au lieu de l'argument du signal
            # (PySide2 : valueChanged de QDoubleSpinBox a aussi une version texte « 0,40 »)
            sl.valueChanged.connect(self._from_slider(key, sp, sl, lo, hi))
            sp.valueChanged.connect(self._from_spin(key, sp, sl, lo, hi))
            # un glissé de curseur = un seul Ctrl+Z
            sl.sliderPressed.connect(self._drag_start)
            sl.sliderReleased.connect(self._drag_end)
            g.addWidget(lb, r, 0)
            g.addWidget(sl, r, 1)
            g.addWidget(sp, r, 2)
            self.spins[key] = (sp, sl)

        def _from_slider(self, key, sp, sl, lo, hi):
            def slot(*_a):
                sp.setValue(lo + (hi - lo) * sl.value() / 1000.0)
            return slot

        def _from_spin(self, key, sp, sl, lo, hi):
            def slot(*_a):
                val = float(sp.value())
                sl.blockSignals(True)
                sl.setValue(int(round((val - lo) / (hi - lo) * 1000)))
                sl.blockSignals(False)
                self._changed(key, val)
            return slot

        def _drag_start(self):
            if not getattr(self, "_drag", False):
                try:
                    _cmds().undoInfo(openChunk=True, chunkName="breakupEdgesTune")
                    self._drag = True
                except Exception:
                    self._drag = False

        def _drag_end(self):
            if getattr(self, "_drag", False):
                self._drag = False
                try:
                    _cmds().undoInfo(closeChunk=True)
                except Exception:
                    pass

        def closeEvent(self, event):
            self._drag_end()
            if getattr(self, "_masked", None):          # jamais d'aperçu oublié dans une scène sauvée
                try:
                    for s in self._masked:
                        preview_off(s)
                except Exception:
                    pass
                self._masked = []
            super(Breakup, self).closeEvent(event)

        def _highlight(self, keys, prefix=u""):
            """keys = preset de chaque shader (None = retouché). Surligne le preset commun."""
            keys = list(keys)
            names = dict((k, t) for k, t, _v in PRESETS)
            common = keys[0] if keys and all(k == keys[0] for k in keys) else u"*"
            for k, b in self.preset_btns.items():
                b.setChecked(k == common)
            if not keys:
                txt = u""
            elif common == u"*":
                txt = u"Presets différents : " + u", ".join(sorted(set(names.get(k, u"perso") for k in keys)))
            elif common is None:
                txt = u"Réglages perso (retouchés)"
            else:
                txt = u"Preset : " + names[common]
            mix = self.vals.get("mix", 1.0)
            if keys and self.vals.get("mix_on") and mix < 1.0:
                txt += u"  ·  mix %d %%" % round(mix * 100)
            self.preset_lbl.setText(prefix + txt if txt else u"")

        def _mix_toggled(self, on):
            self.mix_grid.setVisible(bool(on))
            self._changed("mix_on", on)

        def _show_values(self, v):
            self._loading = True
            try:
                for key, (sp, _sl) in self.spins.items():
                    sp.setValue(float(v.get(key, DEFAULTS[key])))
                self.large_on.setChecked(bool(v["large_on"]))
                self.round_on.setChecked(bool(v["round_on"]))
                self.mix_on.setChecked(bool(v.get("mix_on")))
                self.mix_grid.setVisible(bool(v.get("mix_on")))
            finally:
                self._loading = False
            self.vals = dict(DEFAULTS)
            self.vals.update(v)

        def _changed(self, key, val):
            if self._loading:
                return
            self.vals = changed_values(self.vals, key, val)
            prefs.set("breakup_values", self.vals)
            self._live(key)
            self._highlight([preset_of(self.vals)])

        def _live(self, key=None):
            """key = le curseur touché : chaque shader garde ses autres réglages.
            key None (preset) : tous les réglages affichés."""
            from jerem_toolbox.core.maya_utils import undo_chunk
            try:
                shaders, _bare = shaders_from_selection()
                live = [s for s in shaders if find(s)]
                if not live:
                    self.status(u"Pas encore de breakup sur la sélection : ces réglages serviront à "
                                u"[AJOUTER LE BREAKUP]." if shaders else
                                u"Rien de sélectionné : ces réglages serviront au prochain ajout.", "warn")
                    return

                wrong = []

                def go():
                    for s in live:
                        v = changed_values(read(s), key, self.vals[key]) if key else self.vals
                        update(s, v)
                        wrong.extend(check_applied(s, v))
                if getattr(self, "_drag", False):
                    go()                    # déjà dans le bloc d'annulation du glissé
                else:
                    with undo_chunk("breakupEdgesTune"):
                        go()
                if wrong:
                    self.status(u"Maya a refusé : %s (verrouillé ? référencé ?)" % u", ".join(wrong[:3]), "error")
                else:
                    self.status(u"Réglé en direct sur %d shader(s) ✓ : l'usure se voit en IPR Arnold, "
                                u"pas dans le viewport." % len(live), "ok")
                self._readout(live[0])
            except Exception as e:                  # plus de silence : on veut savoir pourquoi
                import traceback
                traceback.print_exc()
                self.status(u"Réglage en direct impossible : %s (détail dans le Script Editor)" % e, "error")

        def _preset(self, key):
            v = with_preset(key)
            v["mix_on"], v["mix"] = self.vals.get("mix_on", False), self.vals.get("mix", 1.0)   # le mix reste
            self._show_values(v)
            prefs.set("breakup_values", self.vals)
            self._live()
            self._highlight([key])

        def _tick(self):
            try:
                sel = tuple(_cmds().ls(sl=True) or ())
            except Exception:
                sel = ()
            if sel == self._sel:
                return
            self._sel = sel
            try:
                shaders, bare = shaders_from_selection()
            except Exception:
                shaders, bare = [], []
            done = [s for s in shaders if find(s)]
            if not shaders and not bare:
                self.target.setText(u"Cible : sélectionne des objets ou des shaders")
                self.detail.setText(u"")
                self._highlight([])
                return
            self.target.setText(u"Cible : %d shader(s)%s" % (len(shaders), u" + %d objet(s) sans shader" % len(bare)
                                                                if bare else u""))
            self.detail.setText(u", ".join(s.split("|")[-1] for s in shaders[:4]) + (u"…" if len(shaders) > 4 else u"")
                                + (u"  ·  %d avec breakup (les curseurs les règlent)" % len(done) if done else u""))
            if done:
                got = [read(s) for s in done]
                self._show_values(got[0])
                self._highlight([preset_of(v) for v in got])
                self._readout(done[0])
            else:
                self._highlight([preset_of(self.vals)], u"À l'ajout : ")
                self.readout.setText(u"")

        def _add(self):
            try:
                shaders, lines = apply_to_selection(self.vals, self.create.isChecked() if self.create else True)
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                return
            if not shaders:
                self.status(u"Sélectionne des objets, des faces ou des shaders.", "warn")
                return
            print(u"[%s]\n  %s" % (TOOL, u"\n  ".join(lines)))
            self._sel = None
            bad = [l for l in lines if u"NON fait" in l or u"ignoré" in l]
            if bad:
                self.status(u"Breakup sur %d shader(s), %d souci(s) : %s" % (
                    len(shaders) - len([l for l in bad if u"NON fait" in l]), len(bad), bad[0]), "warn")
            else:
                self.status(u"Breakup sur %d shader(s). Ctrl+Z pour annuler." % len(shaders), "ok")

        def _remove(self):
            from jerem_toolbox.core.maya_utils import undo_chunk
            try:
                shaders, _bare = shaders_from_selection()
                with undo_chunk("breakupEdgesRemove"):
                    n = sum(1 for s in shaders if remove(s))
            except Exception as e:
                self.status(u"Erreur : %s" % e, "error")
                return
            self._sel = None
            self.status(u"Breakup retiré de %d shader(s)." % n if n else u"Aucun breakup sur la sélection.",
                        "ok" if n else "warn")

        def _mask(self):
            from jerem_toolbox.core.maya_utils import undo_chunk
            on = self.mask_btn.isChecked()
            try:
                with undo_chunk("breakupEdgesMask"):
                    if on:
                        shaders, _bare = shaders_from_selection()
                        live = [s for s in shaders if find(s)]
                        done = [s for s in live if preview_on(s, read(s))]
                        self._masked = sorted(set(getattr(self, "_masked", []) + done))
                    else:
                        for s in set(getattr(self, "_masked", []) + previews_in_scene()):
                            preview_off(s)
                        self._masked = []
            except Exception as e:
                self.status(u"Aperçu du masque impossible : %s" % e, "error")
                self.mask_btn.setChecked(False)
                return
            if on and not self._masked:
                self.mask_btn.setChecked(False)
                self.status(u"Sélectionne un objet qui a déjà le breakup (et MtoA chargé).", "warn")
            elif on:
                self.status(u"Masque affiché sur %d shader(s) : blanc = usé. Regarde l'IPR ; reclique pour "
                            u"revenir au rendu normal." % len(self._masked), "ok")
                open_ipr()
            else:
                self.status(u"Rendu normal rétabli.", "ok")

        def _readout(self, shader):
            try:
                self.readout.setText(readout_text(shader))
            except Exception:
                self.readout.setText(u"")

        def _ipr(self):
            ok = open_ipr()
            self.status(u"RenderView ouverte : lance l'IPR (▶) si besoin." if ok else
                        u"RenderView introuvable (MtoA chargé ?) : Arnold > Render.", "info" if ok else "warn")

        def _diagnostic(self):
            try:
                shaders, bare = shaders_from_selection()
            except Exception as e:
                print(u"[%s] diagnostic : sélection illisible : %s" % (TOOL, e))
                return
            print(diagnostic(shaders, bare))
            self.status(u"Diagnostic écrit dans le Script Editor.", "info")

        def _select_nodes(self):
            try:
                shaders, _bare = shaders_from_selection()
                nodes = [n for s in shaders for n in find(s).values()]
            except Exception:
                nodes = []
            if nodes:
                _cmds().select(nodes, replace=True)
            else:
                self.status(u"Aucun breakup sur la sélection.", "warn")

    return Breakup.launch()
