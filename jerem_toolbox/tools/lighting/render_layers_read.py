# -*- coding: utf-8 -*-
"""Lecture des render layers DÉJÀ dans la scène (ceux faits à la main dans Render Setup).

Deux étages, pour être fiable et testable hors Maya :
1. `snapshot()` (Maya) : photographie Render Setup en données simples (layers, collections et
   sous-collections, membres résolus, overrides avec leur valeur, shader overrides, réglages de rendu,
   AOV). Rien n'est modifié, aucun changement de layer visible.
2. `read(snap)` (pur, testé) : en déduit les lignes et l'état de chaque case (visible, matte, ombres
   seules, attrape-ombres, clay, absent) + les overrides qui ne rentrent dans aucune case (castsShadows,
   aiExposure...) affichés tels quels. Les membres frères qui se comportent pareil dans tous les layers
   sont regroupés en une ligne (« blockers_wall ×8 ») pour garder le tableau lisible.

Format du snapshot :
{"layers": [{"name", "renderable", "collections": [col], "settings": [{"node","attr","value"}],
             "aovs": {nom: actif}}],
 "kinds": {noeud long: "light"|"mesh"|"group"|"standin"|"camera"|...},
 "errors": [texte]}
col = {"name", "enabled", "filter", "members": [noms longs], "overrides": [ov], "children": [col]}
layer["members"] (facultatif) : membres réels donnés par Maya (RenderLayer.getMembers), qui tiennent
compte des collections désactivées et du solo ; sinon déduits des collections du haut.
API vérifiée sur les stubs du devkit Maya 2022 : Selector.names() / getAbsoluteNames(),
SimpleSelector.getFilterType() (Filters.kTransforms 1, kShapes 2, kShaders 3, kLights 4, kSets 5),
Collection.getChildren() / isEnabled(), Override.attributeName() / isEnabled(), AbsOverride.getAttrValue(),
ShaderOverride / MaterialOverride = ConnectionOverride (source : connexion sur .attrValue).
ov = {"attr", "value", "kind": "abs"|"rel"|"shader"|"material"|"other", "shader", "shader_type", "enabled"}
"""
from __future__ import absolute_import, division, print_function


# attributs « consommés » par l'état de la case ; tous les autres sont montrés en repères
CONSUMED = set(["visibility", "aiMatte", "overrideMatte", "primaryVisibility", "overrideShaders"])
LIGHT_CONSUMED = set(["visibility"])
OWN = "JTB_"            # collections posées par la toolbox dans TES layers (tes changements du tableau)


# =========================================================================== pur (testé)
def _truthy(v):
    if isinstance(v, (list, tuple)):
        v = v[0] if v else 0
    try:
        return float(v) != 0.0
    except (TypeError, ValueError):
        return bool(v)


def fmt_value(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return ("%.3f" % v).rstrip("0").rstrip(".")
    if isinstance(v, (list, tuple)):
        return "(" + ", ".join(fmt_value(x) for x in v) + ")"
    return u"%s" % (v,)


def _under(node, root):
    """node est root ou un descendant de root (noms longs)."""
    return node == root or node.startswith(root + "|")


def _transform_of(node, kinds):
    """Une shape -> son transform (le parent dans le nom long)."""
    if kinds.get(node) == "shape" and "|" in node.strip("|"):
        return node.rsplit("|", 1)[0]
    return node


def _walk(cols, parent_on=True):
    """Collections dans l'ordre d'évaluation de Render Setup (le dernier override gagne)."""
    for c in cols or []:
        on = parent_on and c.get("enabled", True)
        yield c, on
        for x in _walk(c.get("children"), on):
            yield x


def candidate_rows(snap):
    """Lignes candidates : les membres des collections du haut de chaque layer, plus les lumières des
    sous-collections « lights » ; une shape compte pour son transform."""
    kinds = snap.get("kinds") or {}
    lgroups = snap.get("light_groups") or {}
    rows = []
    seen = set()

    def add(n):
        n = _transform_of(n, kinds)
        if n in lgroups:                          # groupe de lumières : une ligne par lumière
            for x in lgroups[n]:
                add(x)
            return
        if n and n not in seen:
            seen.add(n)
            rows.append(n)
    for layer in snap.get("layers") or []:
        for c in layer.get("collections") or []:
            for m in c.get("members") or []:
                add(m)
        for c, _on in _walk(layer.get("collections")):
            if c.get("filter") == "lights":
                for m in c.get("members") or []:
                    t = _transform_of(m, kinds)
                    if kinds.get(t) == "light" or kinds.get(m) == "light":
                        add(m)
    return rows


def effective(layer, node, kinds):
    """(membre du layer ?, {attr: valeur}, shader override (nom, type) ou None) pour un noeud."""
    member = False
    attrs = {}
    shader = None
    for c, on in _walk(layer.get("collections")):
        if not on:
            continue
        mem = [_transform_of(m, kinds) for m in c.get("members") or []]
        top = any(c is x for x in layer.get("collections") or [])
        hit_up = any(_under(node, m) for m in mem)                 # le noeud est dans un membre
        hit_down = any(_under(m, node) for m in mem)               # un membre est sous le noeud (shapes)
        if top and hit_up and layer.get("members") is None:
            member = True
        if not (hit_up or hit_down):
            continue
        for ov in c.get("overrides") or []:
            if not ov.get("enabled", True):
                continue
            k = ov.get("kind", "abs")
            if k in ("shader", "material"):
                shader = (ov.get("shader") or u"?", ov.get("shader_type") or u"")
            elif ov.get("attr"):
                attrs[ov["attr"]] = ov.get("value")
    if layer.get("members") is not None:              # vérité de Maya (collections off / solo compris)
        member = any(_under(node, m) for m in layer["members"])
    return member, attrs, shader


def state_for(layer, node, kinds):
    """(état, repères) d'un noeud dans un layer."""
    member, attrs, shader = effective(layer, node, kinds)
    light = kinds.get(node) == "light"
    extras = []
    if not member:
        return "off", extras
    used = LIGHT_CONSUMED if light else CONSUMED
    for a in sorted(attrs):
        if a not in used:
            extras.append(u"%s = %s" % (a, fmt_value(attrs[a])))
    if light:
        if "visibility" in attrs and not _truthy(attrs["visibility"]):
            return "off", extras
        if "intensity" in attrs and not _truthy(attrs["intensity"]):
            return "off", extras
        return "on", extras
    if "visibility" in attrs and not _truthy(attrs["visibility"]):
        return "off", [u"visibility = 0 (membre caché)"] + extras
    if _truthy(attrs.get("aiMatte", 0)) or _truthy(attrs.get("overrideMatte", 0)):
        return "matte", extras
    if shader is not None:
        name, typ = shader
        if typ == "aiShadowMatte" or "shadowmatte" in name.lower().replace("_", "") \
                or "catcher" in name.lower():
            return "catcher", extras
    if "primaryVisibility" in attrs and not _truthy(attrs["primaryVisibility"]):
        return "shadow", extras
    if shader is not None:
        return "clay", extras
    return "on", extras


def _common_label(names):
    """blockers_wall1..8 -> « blockers_wall » ; rien de commun -> ''."""
    leaves = [n.split("|")[-1] for n in names]
    p = leaves[0]
    for x in leaves[1:]:
        while not x.startswith(p):
            p = p[:-1]
    return p.rstrip("_-0123456789") or p


def compress(rows, vectors, min_group=3):
    """Frères (même parent) au comportement identique dans tous les layers -> une ligne groupée.
    Retour : [(clé, [membres])]."""
    by_parent = {}
    order = []
    for r in rows:
        par = r.rsplit("|", 1)[0] if "|" in r.strip("|") else ""
        key = (par, vectors[r])
        if key not in by_parent:
            by_parent[key] = []
            order.append(key)
        by_parent[key].append(r)
    out = []
    done = set()
    for r in rows:
        if r in done:
            continue
        par = r.rsplit("|", 1)[0] if "|" in r.strip("|") else ""
        grp = by_parent[(par, vectors[r])]
        nested = any(_under(o, g) and o != g for g in grp for o in rows)   # un membre en contient un autre
        if len(grp) >= min_group and par and not nested:
            out.append((par + "|*" + _common_label(grp), list(grp)))
            done.update(grp)
        else:
            out.append((r, [r]))
            done.add(r)
    return out


def read(snap, palette=None, skip=()):
    """Snapshot -> {"items": [...], "passes": [...], "notes": [...]} au format du tableau Render Passes.
    Les passes lues portent source="scene" (lecture seule) et layer = le nom réel du layer.
    `skip` : noms de layers à ignorer (ceux créés par la toolbox, déjà dans le tableau)."""
    palette = palette or ["#61AFEF"]
    kinds = snap.get("kinds") or {}
    layers = []
    for l in snap.get("layers") or []:
        if l.get("name") in set(skip):
            continue
        l = dict(l)                               # état « de base » : sans les collections JTB_ (la toolbox)
        l["collections"] = [c for c in l.get("collections") or [] if not c.get("name", "").startswith(OWN)]
        layers.append(l)
    rows = candidate_rows({"layers": layers, "kinds": kinds, "light_groups": snap.get("light_groups")})
    cells = {}
    for r in rows:
        vec = []
        for l in layers:
            st, ex = state_for(l, r, kinds)
            cells[(l["name"], r)] = (st, ex)
            vec.append((st, tuple(ex)))
        cells[r] = tuple(vec)
    groups = compress(rows, dict((r, cells[r]) for r in rows))
    items = []
    for key, members in groups:
        first = members[0]
        kind = kinds.get(first, "group")
        if len(members) > 1:
            base = key.split("|*")[-1] or key.split("|*")[0].split("|")[-1]
            items.append({"node": key, "label": u"%s ×%d" % (base, len(members)), "kind": "bundle",
                          "members": members, "scene": True, "first_kind": kind})
        else:
            items.append({"node": first, "label": first.split("|")[-1], "kind": kind, "scene": True})
    # lumières en bas, comme dans le tableau fait main
    items.sort(key=lambda it: 1 if it["kind"] == "light" else 0)
    passes = []
    for i, l in enumerate(layers):
        p = {"name": l["name"], "layer": l["name"], "source": "scene", "color": palette[i % len(palette)],
             "enabled": l.get("renderable", True), "default": "off", "states": {}, "extras": {},
             "atmosphere": "scene", "motion_blur": "scene", "aovs": None, "settings_extra": [], "shaders": {}}
        for it in items:
            first = (it.get("members") or [it["node"]])[0]
            st, ex = cells[(l["name"], first)]
            p["states"][it["node"]] = st
            if ex:
                p["extras"][it["node"]] = list(ex)
            if st in ("clay", "catcher"):
                sh = effective(l, first, kinds)[2]
                if sh:
                    p["shaders"][it["node"]] = sh[0]
        for s in l.get("settings") or []:
            a, v = s.get("attr"), s.get("value")
            if a == "ignoreAtmosphere":
                p["atmosphere"] = "off" if _truthy(v) else "on"
            elif a == "ignoreMotionBlur":
                p["motion_blur"] = "off" if _truthy(v) else "on"
            else:
                p["settings_extra"].append(u"%s.%s = %s" % (s.get("node") or u"?", a, fmt_value(v)))
        aovs = l.get("aovs")
        if aovs:
            p["aovs"] = sorted(n for n, on in aovs.items() if on)
        passes.append(p)
    notes = list(snap.get("errors") or [])
    return {"items": items, "passes": passes, "notes": notes}


# =========================================================================== Maya
def _type_name(obj):
    for getter in ("typeName", "kTypeName"):
        v = getattr(obj, getter, None)
        try:
            v = v() if callable(v) else v
        except Exception:
            v = None
        if v:
            return u"%s" % v
    return type(obj).__name__


def _members(cmds, col, errors):
    """Membres résolus d'une collection (expressions, sélection statique, filtres) en noms longs."""
    sel = col.getSelector()
    names = None
    for getter in ("getAbsoluteNames", "names"):
        fn = getattr(sel, getter, None)
        if fn is None:
            continue
        try:
            names = list(fn())
            break
        except Exception:
            names = None
    if names is None:
        names = []
        try:
            names += list(sel.staticSelection.asList())
        except Exception:
            pass
        try:
            pat = sel.getPattern()
            for tok in (pat or "").split():
                if not tok.startswith("-"):
                    names += cmds.ls(tok, long=True) or []
        except Exception:
            pass
        if not names:
            errors.append(u"%s : membres illisibles (sélecteur %s)" % (col.name(), type(sel).__name__))
    names = [u"%s" % n for n in names if n]
    return sorted(set(cmds.ls(names, long=True) or [])) if names else []


def _filter(col):
    try:
        f = col.getSelector().getFilterType()
    except Exception:
        return "transforms"
    try:
        import maya.app.renderSetup.model.selector as selector
        F = selector.Filters
        return {getattr(F, "kShapes", -1): "shapes", getattr(F, "kLights", -2): "lights",
                getattr(F, "kSets", -3): "sets", getattr(F, "kTransforms", -4): "transforms",
                getattr(F, "kShaders", -5): "shaders"}.get(f, "transforms")
    except Exception:
        return "transforms"


def _override(cmds, ov):
    tn = _type_name(ov).lower()
    d = {"attr": None, "value": None, "kind": "other", "shader": None, "shader_type": None,
         "enabled": True, "name": ov.name()}
    try:
        d["enabled"] = bool(ov.isEnabled())
    except Exception:
        pass
    if "shader" in tn or "material" in tn:
        d["kind"] = "material" if "material" in tn else "shader"
        src = None
        for getter in ("getShader", "getMaterial"):     # absents en 2022 : la connexion attrValue fait foi
            fn = getattr(ov, getter, None)
            if fn is None:
                continue
            try:
                src = fn()
                if src:
                    break
            except Exception:
                src = None
        if not src:
            src = (cmds.listConnections(ov.name() + ".attrValue", source=True, destination=False) or [None])[0]
        src = (u"%s" % src).split(".")[0] if src else u"?"
        d["shader"] = src
        try:
            d["shader_type"] = cmds.nodeType(src) if src != u"?" else u""
        except Exception:
            d["shader_type"] = u""
        return d
    try:
        d["attr"] = ov.attributeName()
    except Exception:
        return d
    try:
        d["value"] = ov.getAttrValue()
        d["kind"] = "rel" if "rel" in tn else "abs"
    except Exception:
        try:
            d["value"] = cmds.getAttr(ov.name() + ".attrValue")
        except Exception:
            d["value"] = None
    return d


def _collection(cmds, col, errors):
    d = {"name": col.name(), "enabled": True, "filter": _filter(col), "members": [], "overrides": [],
         "children": []}
    try:
        d["enabled"] = bool(col.isEnabled())
    except Exception:
        pass
    try:
        d["members"] = _members(cmds, col, errors)
    except Exception as e:  # noqa
        errors.append(u"%s : %s" % (col.name(), e))
    try:
        kids = list(col.getChildren())
    except Exception:
        kids = list(getattr(col, "getOverrides", lambda: [])()) + list(getattr(col, "getCollections", lambda: [])())
    for k in kids:
        tn = _type_name(k).lower()
        if "collection" in tn or hasattr(k, "getSelector"):
            d["children"].append(_collection(cmds, k, errors))
        else:
            try:
                d["overrides"].append(_override(cmds, k))
            except Exception as e:  # noqa
                errors.append(u"%s : override illisible (%s)" % (col.name(), e))
    return d


def _settings(cmds, layer, errors):
    out = []
    try:
        rsc = layer.renderSettingsCollectionInstance()
    except Exception:
        return out
    stack = [rsc]
    while stack:
        c = stack.pop(0)
        try:
            kids = list(c.getChildren())
        except Exception:
            kids = []
        for k in kids:
            if hasattr(k, "getChildren") and "collection" in _type_name(k).lower():
                stack.append(k)
                continue
            try:
                d = _override(cmds, k)
                node = None
                try:
                    node = k.targetNodeName()
                except Exception:
                    pass
                if d["attr"] and d["enabled"]:
                    out.append({"node": node, "attr": d["attr"], "value": d["value"]})
            except Exception as e:  # noqa
                errors.append(u"%s : réglage illisible (%s)" % (layer.name(), e))
    return out


def _aovs(cmds, layer):
    out = {}
    try:
        aoc = layer.aovCollectionInstance()
        kids = list(aoc.getChildren())
    except Exception:
        return out
    for k in kids:
        name = None
        for getter in ("getAOVName", "aovName"):
            fn = getattr(k, getter, None)
            try:
                name = fn() if callable(fn) else fn
            except Exception:
                name = None
            if name:
                break
        name = name or k.name()
        try:
            ovs = list(k.getChildren())
        except Exception:
            ovs = []
        for ov in ovs:
            try:
                if ov.attributeName() == "enabled":
                    out[name] = _truthy(ov.getAttrValue())
            except Exception:
                pass
    return out


def _kind(cmds, node):
    try:
        t = cmds.nodeType(node)
    except Exception:
        return "group"
    if t != "transform":
        return "shape" if cmds.objectType(node, isAType="shape") else t
    shapes = cmds.listRelatives(node, shapes=True, fullPath=True, noIntermediate=True) or []
    types = set(cmds.nodeType(s) for s in shapes)
    if "aiStandIn" in types:
        return "standin"
    if any("Light" in x or (x.startswith("ai") and "light" in x.lower()) for x in types):
        return "light"
    if "camera" in types:
        return "camera"
    if "mesh" in types:
        return "mesh"
    return "group"


def snapshot(skip_prefix=None):
    """Photographie Render Setup (rien n'est modifié). skip_prefix : ignore les layers qui commencent
    ainsi (ceux de la toolbox)."""
    import maya.cmds as cmds
    import maya.app.renderSetup.model.renderSetup as renderSetup
    rs = renderSetup.instance()
    errors = []
    layers = []
    for layer in rs.getRenderLayers():
        name = layer.name()
        if skip_prefix and name.startswith(skip_prefix):
            continue
        d = {"name": name, "renderable": True, "collections": [], "settings": [], "aovs": {}, "members": None}
        try:                                          # membres réels du layer selon Maya (getMembers)
            got = [u"%s" % n for n in (layer.getMembers() or [])]
            d["members"] = sorted(set(cmds.ls(got, long=True) or [])) if got else []
        except Exception:
            d["members"] = None
        try:
            d["renderable"] = bool(layer.isRenderable())
        except Exception:
            pass
        try:
            cols = list(layer.getCollections())
        except Exception as e:  # noqa
            errors.append(u"%s : collections illisibles (%s)" % (name, e))
            cols = []
        for c in cols:
            tn = _type_name(c).lower()
            if "rendersettings" in tn or "aovcollection" in tn or "lightscollection" in tn.replace(" ", ""):
                continue
            d["collections"].append(_collection(cmds, c, errors))
        d["settings"] = _settings(cmds, layer, errors)
        d["aovs"] = _aovs(cmds, layer)
        layers.append(d)
    kinds = {}
    lgroups = {}
    for l in layers:
        for c, _on in _walk(l["collections"]):
            for m in c["members"]:
                if m not in kinds:
                    kinds[m] = _kind(cmds, m)
                    if kinds[m] == "shape" and "|" in m.strip("|"):
                        par = m.rsplit("|", 1)[0]
                        kinds.setdefault(par, _kind(cmds, par))
                if kinds[m] == "group" and m not in lgroups:
                    lights = []
                    for sh in cmds.listRelatives(m, allDescendents=True, fullPath=True, shapes=True) or []:
                        t = cmds.nodeType(sh)
                        if "Light" in t or (t.startswith("ai") and "light" in t.lower()):
                            lights.append(sh.rsplit("|", 1)[0])
                    kids = cmds.listRelatives(m, allDescendents=True, fullPath=True, type="mesh") or []
                    if lights and not kids:
                        lgroups[m] = sorted(set(lights))
                        for x in lgroups[m]:
                            kinds[x] = "light"
    return {"layers": layers, "kinds": kinds, "light_groups": lgroups, "errors": errors}


# =========================================================================== exemple (tests, aperçu)
def demo_snapshot():
    """Un Render Setup « fait main » typique : layers FG / MG / BG / FOG / CLAY, collections par
    expressions, sous-collections shapes (aiMatte, castsShadows), lumières avec aiExposure, ignoreAtmosphere,
    shader override clay et shadow catcher. Sert aux tests et à l'aperçu hors Maya."""
    walls = ["|ENV|FG|blockers_wall%d" % i for i in range(1, 9)]
    fg, mg, bg = "|ENV|FG|hero_house", "|ENV|MG|street", "|ENV|BG|mountains"
    key, rim, fogc = "|LIGHTS|key_light", "|LIGHTS|rim_light", "|FX|fog_card"
    kinds = dict((w, "mesh") for w in walls)
    kinds.update({fg: "mesh", mg: "group", bg: "group", key: "light", rim: "light", fogc: "mesh",
                  "|LIGHTS": "group"})

    def col(name, members, overrides=(), children=(), flt="transforms", enabled=True):
        return {"name": name, "enabled": enabled, "filter": flt, "members": list(members),
                "overrides": list(overrides), "children": list(children)}

    def ov(attr, value):
        return {"attr": attr, "value": value, "kind": "abs", "enabled": True}

    def shader(name, typ):
        return {"attr": None, "value": None, "kind": "shader", "shader": name, "shader_type": typ, "enabled": True}
    lights = col("lights", ["|LIGHTS"], children=[col("lights_exposure", [key, rim], [ov("aiExposure", 11.0)],
                                                       flt="lights")])
    return {"kinds": kinds, "errors": [], "light_groups": {"|LIGHTS": [key, rim]}, "layers": [
        {"name": "Render_FG", "renderable": True, "aovs": {}, "members": None,
         "settings": [{"node": "defaultArnoldRenderOptions", "attr": "ignoreAtmosphere", "value": 1}],
         "collections": [col("GEO", [fg] + walls), lights,
                         col("MG_BG_matte", [mg, bg], children=[col("MG_BG_shapes", [mg + "|streetShape"],
                                                                    [ov("aiMatte", 1), ov("castsShadows", 0)],
                                                                    flt="shapes")])]},
        {"name": "Render_MG", "renderable": True, "aovs": {}, "members": None, "settings": [],
         "collections": [col("GEO", [mg]), lights,
                         col("FG_matte", [fg] + walls, children=[col("FG_shapes", [fg + "|hero_houseShape"],
                                                                     [ov("aiMatte", 1)], flt="shapes")])]},
        {"name": "Render_BG", "renderable": True, "aovs": {}, "members": None, "settings": [],
         "collections": [col("GEO", [bg]), lights, col("FG_MG_hidden", [fg, mg] + walls,
                                                       [ov("primaryVisibility", 0)])]},
        {"name": "Render_FogCard", "renderable": True, "aovs": {"diffuse": False, "volume": True},
         "members": None, "settings": [{"node": "defaultArnoldRenderOptions", "attr": "ignoreAtmosphere",
                                        "value": 0}],
         "collections": [col("FOG", [fogc]), col("lights", [key])]},
        {"name": "Render_Shadow", "renderable": False, "aovs": {}, "members": None, "settings": [],
         "collections": [col("ground", [bg], [shader("shadowCatcher_mat", "aiShadowMatte")]),
                         col("casters", [fg], [ov("primaryVisibility", 0)]), lights]},
        {"name": "Render_ClayOverride", "renderable": True, "aovs": {}, "members": None, "settings": [],
         "collections": [col("ALL", [fg, mg, bg] + walls, [shader("clay_mat", "aiStandardSurface")]), lights,
                         col("old", [fogc], enabled=False)]},
    ]}
