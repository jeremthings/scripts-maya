# -*- coding: utf-8 -*-
"""
Rapport de modifs - ce qui a VRAIMENT changé entre la scène ouverte et une version d'avant.

    Avant : shot_v011.ma (choisie dans la liste, la version précédente est proposée d'office)
    Après : la scène ouverte (même non sauvée)

    -> + 3 objets · - 1 objet · 12 déplacés · rock_geo : rock_SH -> stone_SH · soleil : intensité 2 -> 3

Comment :
    - un « relevé » léger de chaque scène : objets (par UUID : un objet renommé ou rangé ailleurs reste
      LE MÊME objet), position, visibilité, topologie, shaders assignés, réglages des shaders, textures,
      lumières, caméras, références, render layers, réglages de rendu ;
    - le fichier d'avant est relevé par mayapy (Maya sans fenêtre, en tâche de fond) : la scène ouverte
      n'est pas touchée. Le relevé est gardé en cache : la 2e comparaison est immédiate ;
    - le contenu des RÉFÉRENCES n'est pas comparé (seulement leur chemin) : c'est le fichier de la
      référence qui porte ses modifs.

Moteur pur (testé hors Maya) : diff(), previous_version(), render_html(), render_text().
"""
from __future__ import print_function

import hashlib
import io
import json
import math
import os
import sys
import time

TOOL = "Rapport de modifs"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))      # dossier qui contient jerem_toolbox

DEFAULT_SHADERS = ("lambert1", "standardSurface1", "particleCloud1", "shaderGlow1")
LIGHT_ATTRS = ("intensity", "aiExposure", "color", "aiUseColorTemperature", "aiColorTemperature", "aiSamples",
               "aiRadius", "aiAngle", "coneAngle", "penumbraAngle", "emitDiffuse", "emitSpecular", "aiNormalize",
               "aiSpread", "aiResolution")
CAM_ATTRS = ("focalLength", "fStop", "focusDistance", "nearClipPlane", "farClipPlane",
             "horizontalFilmAperture", "verticalFilmAperture", "renderable", "aiEnableDOF")
NICE = {"intensity": u"intensité", "aiExposure": u"exposition", "color": u"couleur", "focalLength": u"focale",
        "aiColorTemperature": u"température", "aiSamples": u"samples", "renderable": u"rendue",
        "baseColor": u"couleur de base", "specularRoughness": u"rugosité", "metalness": u"métal",
        "transmission": u"transmission", "emission": u"émission", "opacity": u"opacité",
        "fStop": u"f-stop", "focusDistance": u"distance de mise au point"}

# seuils : en dessous, ce n'est pas une modif ; au-dessus de MAJOR, c'est une modif « majeure »
TOL = {"move": 0.001, "rot": 0.01, "scale": 1e-4, "val": 1e-4}
MAJOR = {"move": 1.0, "rot": 1.0, "scale": 0.01}

SECTIONS = [("objects", u"Objets"), ("moves", u"Déplacements"), ("geometry", u"Géométrie"),
            ("assign", u"Assignations de shaders"), ("shaders", u"Shaders"), ("lights", u"Lumières"),
            ("cameras", u"Caméras"), ("refs", u"Références"), ("render", u"Rendu")]
OPS = {"+": u"ajouté", "-": u"supprimé", "~": u"modifié", ">": u"renommé / déplacé"}


# =========================================================================== pur (testé)
def short(path):
    return (path or u"").split("|")[-1]


def fmt(v):
    """Valeur lisible : 0.5 · (0.5, 0.4, 0.3) · oui / non."""
    if isinstance(v, bool):
        return u"oui" if v else u"non"
    if isinstance(v, (list, tuple)):
        return u"(%s)" % u", ".join(fmt(x) for x in v)
    if isinstance(v, float):
        return (u"%.3f" % v).rstrip("0").rstrip(".") if abs(v) < 1e5 else u"%.4g" % v
    if v is None or v == u"":
        return u"(rien)"
    return u"%s" % v


def _differs(a, b, tol):
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) != len(b) or any(_differs(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(float(a) - float(b)) > tol
    return a != b


def _dist(a, b):
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a or (0, 0, 0), b or (0, 0, 0))))


def _item(op, name, detail, major=True, path=None):
    return {"op": op, "name": name, "detail": detail, "major": bool(major), "path": path or u""}


def _match(old, new):
    """Objets appariés par UUID, puis par nom long pour ceux qui ont perdu leur UUID. -> [(o, n)], ajoutés,
    supprimés."""
    pairs, added, removed = [], [], []
    by_name_old = dict((o["name"], k) for k, o in old.items())
    used = set()
    for k, n in new.items():
        if k in old:
            pairs.append((old[k], n))
            used.add(k)
        elif n["name"] in by_name_old and by_name_old[n["name"]] not in new:
            pairs.append((old[by_name_old[n["name"]]], n))
            used.add(by_name_old[n["name"]])
        else:
            added.append(n)
    removed = [o for k, o in old.items() if k not in used]
    return pairs, added, removed


def _attr_changes(a, b, keys=None):
    out = []
    for k in sorted(set(keys or (list((a or {}).keys()) + list((b or {}).keys())))):
        va, vb = (a or {}).get(k), (b or {}).get(k)
        if va is None and vb is None:
            continue
        if _differs(va, vb, TOL["val"]):
            out.append((k, va, vb))
    return out


def diff(old, new):
    """Deux relevés -> rapport {"sections": [(clé, titre, [items])], "summary": {...}, "old", "new"}."""
    sec = dict((k, []) for k, _t in SECTIONS)
    oo, no = old.get("objects", {}), new.get("objects", {})
    pairs, added, removed = _match(oo, no)
    kind_txt = {"mesh": u"mesh", "group": u"groupe", "light": u"lumière", "camera": u"caméra",
                "locator": u"locator", "curve": u"courbe", "other": u"objet"}
    for n in sorted(added, key=lambda x: x["name"]):
        target = "lights" if n["kind"] == "light" else "cameras" if n["kind"] == "camera" else "objects"
        extra = u", %d faces" % n["faces"] if n.get("faces") else u""
        sec[target].append(_item("+", short(n["name"]), u"%s ajouté%s" % (kind_txt.get(n["kind"], u"objet"), extra),
                                 path=n["name"]))
    for o in sorted(removed, key=lambda x: x["name"]):
        target = "lights" if o["kind"] == "light" else "cameras" if o["kind"] == "camera" else "objects"
        sec[target].append(_item("-", short(o["name"]), u"%s supprimé (était dans %s)" % (
            kind_txt.get(o["kind"], u"objet"), short(o.get("parent")) or u"la racine")))
    for o, n in sorted(pairs, key=lambda p: p[1]["name"]):
        name, path = short(n["name"]), n["name"]
        if short(o["name"]) != name:
            sec["objects"].append(_item(">", name, u"renommé : %s -> %s" % (short(o["name"]), name), path=path))
        if (o.get("parent") or u"") != (n.get("parent") or u""):
            sec["objects"].append(_item(">", name, u"rangé ailleurs : %s -> %s" % (
                short(o.get("parent")) or u"racine", short(n.get("parent")) or u"racine"), path=path))
        if o.get("vis") != n.get("vis") and n.get("vis") is not None:
            sec["objects"].append(_item("~", name, u"montré" if n["vis"] else u"caché", path=path))
        d = _dist(o.get("t"), n.get("t"))
        rot = max([abs(float(x) - float(y)) for x, y in zip(o.get("r") or (0, 0, 0), n.get("r") or (0, 0, 0))] or [0])
        sc = max([abs(float(x) - float(y)) for x, y in zip(o.get("s") or (1, 1, 1), n.get("s") or (1, 1, 1))] or [0])
        bits, major = [], False
        if d > TOL["move"]:
            bits.append(u"déplacé de %s" % fmt(round(d, 3)))
            major = major or d >= MAJOR["move"]
        if rot > TOL["rot"]:
            bits.append(u"tourné de %s°" % fmt(round(rot, 2)))
            major = major or rot >= MAJOR["rot"]
        if sc > TOL["scale"]:
            bits.append(u"échelle %s -> %s" % (fmt(o.get("s")), fmt(n.get("s"))))
            major = major or sc >= MAJOR["scale"]
        if bits:
            sec["moves"].append(_item("~", name, u", ".join(bits), major, path))
        if (o.get("faces"), o.get("verts")) != (n.get("faces"), n.get("verts")) and n.get("faces") is not None:
            sec["geometry"].append(_item("~", name, u"topologie : %s -> %s faces (%s -> %s points)" % (
                fmt(o.get("faces")), fmt(n.get("faces")), fmt(o.get("verts")), fmt(n.get("verts"))), path=path))
        if sorted(o.get("shaders") or []) != sorted(n.get("shaders") or []) and n["kind"] == "mesh":
            sec["assign"].append(_item("~", name, u"%s -> %s" % (u", ".join(o.get("shaders") or []) or u"aucun",
                                                                 u", ".join(n.get("shaders") or []) or u"aucun"),
                                       path=path))
        if n["kind"] in ("light", "camera"):
            for k, va, vb in _attr_changes(o.get("attrs"), n.get("attrs")):
                sec["lights" if n["kind"] == "light" else "cameras"].append(
                    _item("~", name, u"%s : %s -> %s" % (NICE.get(k, k), fmt(va), fmt(vb)), path=path))
    # shaders
    os_, ns_ = old.get("shaders", {}), new.get("shaders", {})
    for k in sorted(set(ns_) - set(os_)):
        sec["shaders"].append(_item("+", k, u"%s ajouté" % ns_[k].get("type", u"shader"), path=k))
    for k in sorted(set(os_) - set(ns_)):
        sec["shaders"].append(_item("-", k, u"%s supprimé" % os_[k].get("type", u"shader")))
    for k in sorted(set(os_) & set(ns_)):
        a, b = os_[k], ns_[k]
        if a.get("type") != b.get("type"):
            sec["shaders"].append(_item("~", k, u"type : %s -> %s" % (a.get("type"), b.get("type")), path=k))
        for t in sorted(set(b.get("textures") or []) - set(a.get("textures") or [])):
            sec["shaders"].append(_item("+", k, u"texture : %s" % os.path.basename(t), path=k))
        for t in sorted(set(a.get("textures") or []) - set(b.get("textures") or [])):
            sec["shaders"].append(_item("-", k, u"texture retirée : %s" % os.path.basename(t), path=k))
        for attr, va, vb in _attr_changes(a.get("inputs"), b.get("inputs")):
            sec["shaders"].append(_item("~", k, u"%s branché : %s -> %s" % (NICE.get(attr, attr), va or u"rien",
                                                                         vb or u"rien"), path=k))
        for attr, va, vb in _attr_changes(a.get("attrs"), b.get("attrs")):
            sec["shaders"].append(_item("~", k, u"%s : %s -> %s" % (NICE.get(attr, attr), fmt(va), fmt(vb)),
                                        attr in NICE, path=k))
    # références
    orf, nrf = old.get("refs", {}), new.get("refs", {})
    for k in sorted(set(nrf) - set(orf)):
        sec["refs"].append(_item("+", k, os.path.basename(nrf[k])))
    for k in sorted(set(orf) - set(nrf)):
        sec["refs"].append(_item("-", k, os.path.basename(orf[k])))
    for k in sorted(set(orf) & set(nrf)):
        if orf[k] != nrf[k]:
            sec["refs"].append(_item("~", k, u"%s -> %s" % (os.path.basename(orf[k]), os.path.basename(nrf[k]))))
    # rendu
    ol, nl = old.get("layers", []), new.get("layers", [])
    for k in [x for x in nl if x not in ol]:
        sec["render"].append(_item("+", k, u"render layer ajouté"))
    for k in [x for x in ol if x not in nl]:
        sec["render"].append(_item("-", k, u"render layer supprimé"))
    for k, va, vb in _attr_changes(old.get("settings"), new.get("settings")):
        sec["render"].append(_item("~", k, u"%s -> %s" % (fmt(va), fmt(vb))))
    sections = [(k, t, sec[k]) for k, t in SECTIONS if sec[k]]
    items = [i for _k, _t, its in sections for i in its]
    summary = {"total": len(items), "major": len([i for i in items if i["major"]]),
               "added": len([i for i in items if i["op"] == "+"]),
               "removed": len([i for i in items if i["op"] == "-"]),
               "changed": len([i for i in items if i["op"] in ("~", ">")]),
               "by_section": dict((k, len(its)) for k, _t, its in sections)}
    return {"sections": sections, "summary": summary, "old": old.get("file", u""), "new": new.get("file", u""),
            "date": time.strftime("%Y-%m-%d %H:%M")}


def headline(report):
    """Une phrase : « 16 différences : 3 ajouts, 1 suppression, 12 modifs · 2 mineures »."""
    s = report["summary"]
    if not s["total"]:
        return u"Aucune différence."
    bits = []
    if s["added"]:
        bits.append(u"%d ajout%s" % (s["added"], u"s" if s["added"] > 1 else u""))
    if s["removed"]:
        bits.append(u"%d suppression%s" % (s["removed"], u"s" if s["removed"] > 1 else u""))
    if s["changed"]:
        bits.append(u"%d modif%s" % (s["changed"], u"s" if s["changed"] > 1 else u""))
    minor = s["total"] - s["major"]
    return u"%d différence%s : %s%s" % (s["total"], u"s" if s["total"] > 1 else u"", u", ".join(bits),
                                        u" · %d mineure%s" % (minor, u"s" if minor > 1 else u"") if minor else u"")


def previous_version(path, listing):
    """La version juste avant celle-ci dans le même dossier (shot_v012 -> shot_v011, même si v011 manque :
    la plus haute en dessous). listing = noms de fichiers du dossier. None s'il n'y en a pas."""
    from jerem_toolbox.tools.pipeline.workflow import split_version
    name, ext = os.path.splitext(os.path.basename(path))
    base, num, _pad, tail = split_version(name)
    best = None
    for f in listing:
        n, e = os.path.splitext(f)
        if e.lower() not in (".ma", ".mb"):
            continue
        b, v, _p, t = split_version(n)
        if b == base and t == tail and v < num and (best is None or v > best[0]):
            best = (v, f)
    return os.path.join(os.path.dirname(path), best[1]).replace("\\", "/") if best else None


def versions(path, listing):
    """Toutes les versions de la même scène, la plus récente d'abord (pour la liste « Avant »)."""
    from jerem_toolbox.tools.pipeline.workflow import split_version
    name, _ext = os.path.splitext(os.path.basename(path))
    base, num, _pad, tail = split_version(name)
    out = []
    for f in listing:
        n, e = os.path.splitext(f)
        if e.lower() in (".ma", ".mb") and f != os.path.basename(path):
            b, v, _p, t = split_version(n)
            if b == base and t == tail:
                out.append((v, f))
    return [os.path.join(os.path.dirname(path), f).replace("\\", "/") for _v, f in sorted(out, reverse=True)]


def _esc(t):
    return (u"%s" % t).replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;")


def render_text(report, major_only=False):
    out = [u"Rapport de modifs : %s -> %s" % (os.path.basename(report["old"]) or u"?",
                                              os.path.basename(report["new"]) or u"scène ouverte"),
           report["date"], headline(report), u""]
    for _k, title, items in report["sections"]:
        items = [i for i in items if i["major"] or not major_only]
        if not items:
            continue
        out.append(u"## %s (%d)" % (title, len(items)))
        out += [u"  %s %s : %s" % (i["op"], i["name"], i["detail"]) for i in items]
        out.append(u"")
    return u"\n".join(out)


HTML_CSS = u"""
:root{--bg:#f6f5f2;--card:#fff;--text:#222;--dim:#777;--line:#e3e0da;--add:#2e8b57;--rem:#c0392b;
--mod:#c77d14;--ren:#2f74b5}
@media (prefers-color-scheme:dark){:root{--bg:#202020;--card:#2a2a2a;--text:#ddd;--dim:#999;--line:#3a3a3a}}
body{background:var(--bg);color:var(--text);font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:0;
padding:24px 16px}main{max-width:860px;margin:auto}h1{font-size:20px;margin:0 0 4px}.dim{color:var(--dim)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}.chip{background:var(--card);border:1px solid var(--line);
border-radius:8px;padding:8px 12px}.chip b{font-size:18px;display:block}
section{background:var(--card);border:1px solid var(--line);border-radius:10px;margin:12px 0;padding:4px 14px}
h2{font-size:15px;margin:10px 0}ul{list-style:none;margin:0 0 10px;padding:0}li{padding:3px 0;
border-top:1px solid var(--line)}li.minor{opacity:.6}.op{display:inline-block;width:18px;font-weight:700}
.op-add{color:var(--add)}.op-rem{color:var(--rem)}.op-mod{color:var(--mod)}.op-ren{color:var(--ren)}
.name{font-weight:600}"""


def render_html(report):
    cls = {"+": "op-add", "-": "op-rem", "~": "op-mod", ">": "op-ren"}
    sym = {"+": u"+", "-": u"−", "~": u"~", ">": u"→"}
    s = report["summary"]
    chips = [(s["added"], u"ajouts"), (s["removed"], u"suppressions"), (s["changed"], u"modifs"),
             (s["total"] - s["major"], u"mineures (grisées)")]
    h = [u"<!doctype html><html lang='fr'><head><meta charset='utf-8'>",
         u"<meta name='viewport' content='width=device-width,initial-scale=1'>",
         u"<title>Rapport de modifs</title><style>%s</style></head><body><main>" % HTML_CSS,
         u"<h1>%s → %s</h1>" % (_esc(os.path.basename(report["old"]) or u"?"),
                                _esc(os.path.basename(report["new"]) or u"scène ouverte")),
         u"<div class='dim'>%s · %s</div>" % (_esc(report["date"]), _esc(headline(report))),
         u"<div class='chips'>%s</div>" % u"".join(u"<div class='chip'><b>%d</b>%s</div>" % c for c in chips)]
    for _k, title, items in report["sections"]:
        h.append(u"<section><h2>%s <span class='dim'>(%d)</span></h2><ul>" % (_esc(title), len(items)))
        for i in items:
            h.append(u"<li class='%s'><span class='op %s'>%s</span><span class='name'>%s</span> : %s</li>" % (
                u"" if i["major"] else u"minor", cls[i["op"]], sym[i["op"]], _esc(i["name"]), _esc(i["detail"])))
        h.append(u"</ul></section>")
    if not report["sections"]:
        h.append(u"<section><h2>Aucune différence</h2></section>")
    h.append(u"</main></body></html>")
    return u"\n".join(h)


# =========================================================================== relevé (Maya)
def _r(v, n=4):
    if isinstance(v, float):
        return round(v, n)
    if isinstance(v, (list, tuple)):
        return [_r(x, n) for x in v]
    return v


def _get(cmds, plug):
    try:
        v = cmds.getAttr(plug)
    except Exception:
        return None
    if isinstance(v, list) and v and isinstance(v[0], tuple):
        v = list(v[0])
    if isinstance(v, (bool, int, float)) or (isinstance(v, list) and all(isinstance(x, (int, float)) for x in v)):
        return _r(v)
    return None


def snapshot():
    """Relevé léger de la scène OUVERTE (le contenu des références est laissé de côté)."""
    import maya.cmds as cmds
    ref = set(cmds.ls(referencedNodes=True, long=True) or [])
    ref |= set(cmds.ls(referencedNodes=True) or [])
    objects = {}
    for tr in cmds.ls(type="transform", long=True) or []:
        if tr in ref:
            continue
        shapes = cmds.listRelatives(tr, shapes=True, fullPath=True, noIntermediate=True) or []
        stype = cmds.nodeType(shapes[0]) if shapes else None
        if stype == "camera":
            try:
                if cmds.camera(shapes[0], query=True, startupCamera=True):
                    continue
            except Exception:
                pass
        cls = (cmds.getClassification(stype) or [u""])[0] if stype else u""
        kind = ("mesh" if stype == "mesh" else "camera" if stype == "camera" else
                "light" if stype and "light" in cls.lower() else "locator" if stype == "locator" else
                "curve" if stype == "nurbsCurve" else "group" if not shapes else "other")
        uid = (cmds.ls(tr, uuid=True) or [tr])[0]
        parent = (cmds.listRelatives(tr, parent=True, fullPath=True) or [u""])[0]
        e = {"name": tr, "kind": kind, "parent": parent,
             "t": _r(cmds.xform(tr, query=True, worldSpace=True, translation=True), 3),
             "r": _r(cmds.xform(tr, query=True, worldSpace=True, rotation=True), 3),
             "s": _r(cmds.xform(tr, query=True, relative=True, scale=True), 4),
             "vis": bool(cmds.getAttr(tr + ".visibility"))}
        if kind == "mesh":
            f_, v_ = cmds.polyEvaluate(shapes[0], face=True), cmds.polyEvaluate(shapes[0], vertex=True)
            e["faces"] = f_ if isinstance(f_, int) else 0
            e["verts"] = v_ if isinstance(v_, int) else 0
            mats = []
            for sh in shapes:
                for sg in cmds.listConnections(sh, type="shadingEngine") or []:
                    mats += cmds.listConnections(sg + ".surfaceShader") or [sg]
            e["shaders"] = sorted(set(mats))
        elif kind in ("light", "camera"):
            e["attrs"] = dict((a, _get(cmds, shapes[0] + "." + a)) for a in
                              (LIGHT_ATTRS if kind == "light" else CAM_ATTRS)
                              if cmds.attributeQuery(a, node=shapes[0], exists=True))
        objects[uid] = e
    shaders = {}
    for m in cmds.ls(materials=True) or []:
        if m in ref or m in DEFAULT_SHADERS:
            continue
        attrs, inputs = {}, {}
        names = [a for a in (cmds.listAttr(m, keyable=True) or []) if "." not in a]
        have = set(names)
        for a in names:
            if a[-1:] in ("R", "G", "B", "X", "Y", "Z") and a[:-1] in have:
                continue
            v = _get(cmds, m + "." + a)
            if v is not None:
                attrs[a] = v
        for dst, src in zip(*[iter(cmds.listConnections(m, source=True, destination=False, connections=True,
                                                         plugs=True) or [])] * 2):
            attr = dst.split(".", 1)[1]
            node = src.split(".")[0]
            inputs[attr] = u"%s (%s)" % (node, cmds.nodeType(node))
        tex = []
        for h in cmds.listHistory(m) or []:
            t = cmds.nodeType(h)
            if t == "file":
                tex.append(cmds.getAttr(h + ".fileTextureName") or u"")
            elif t == "aiImage":
                tex.append(cmds.getAttr(h + ".filename") or u"")
        shaders[m] = {"type": cmds.nodeType(m), "attrs": attrs, "inputs": inputs,
                      "textures": sorted(set(t.replace("\\", "/") for t in tex if t))}
    refs = {}
    for rn in cmds.ls(type="reference") or []:
        if "sharedReferenceNode" in rn or rn.startswith("_UNKNOWN_REF_NODE_"):
            continue
        try:
            refs[rn] = cmds.referenceQuery(rn, filename=True, withoutCopyNumber=True).replace("\\", "/")
        except Exception:
            pass
    layers = sorted(cmds.ls(type="renderSetupLayer") or [])

    def g(p):
        return _get(cmds, p) if cmds.objExists(p.split(".")[0]) else None
    settings = {u"moteur": cmds.getAttr("defaultRenderGlobals.currentRenderer"),
                u"résolution": [g("defaultResolution.width"), g("defaultResolution.height")],
                u"images": [g("defaultRenderGlobals.startFrame"), g("defaultRenderGlobals.endFrame")]}
    if cmds.objExists("defaultArnoldRenderOptions"):
        for a, lab in (("AASamples", u"AA samples"), ("GIDiffuseSamples", u"diffuse samples"),
                       ("GISpecularSamples", u"specular samples")):
            settings[lab] = g("defaultArnoldRenderOptions." + a)
    return {"file": (cmds.file(query=True, sceneName=True) or u"").replace("\\", "/"), "date": time.time(),
            "objects": objects, "shaders": shaders, "refs": refs, "layers": layers, "settings": settings}


# =========================================================================== fichier d'avant (mayapy)
def mayapy():
    loc = os.environ.get("MAYA_LOCATION", "")
    exe = os.path.join(loc, "bin", "mayapy.exe" if sys.platform.startswith("win") else "mayapy")
    return exe if loc and os.path.isfile(exe) else None


def cache_path(path):
    from jerem_toolbox.core import prefs
    d = os.path.join(prefs.user_dir(), "diff_cache")
    if not os.path.isdir(d):
        os.makedirs(d)
    key = hashlib.md5(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]
    return os.path.join(d, "%s_%d.json" % (key, int(os.path.getmtime(path))))


def cached(path):
    try:
        with io.open(cache_path(path), "r", encoding="utf-8") as f:
            return json.loads(f.read())
    except (IOError, OSError, ValueError):
        return None


def worker_env():
    """Environnement du Maya de fond : celui de la session, sans les userSetup (Maya 2022+)."""
    env = dict(os.environ)
    env["MAYA_SKIP_USERSETUP_PY"] = "1"
    env["MAYA_DISABLE_CIP"] = "1"
    env["MAYA_DISABLE_CER"] = "1"
    return env


def worker_command(path, out):
    """Ligne de commande mayapy qui relève `path` dans `out` (JSON)."""
    exe = mayapy()
    if not exe:
        return None
    return [exe, os.path.abspath(__file__), "--snapshot", path, out]


def snapshot_file(path, timeout=600):
    """Relevé d'un fichier sans l'ouvrir dans CE Maya (mayapy, bloquant). Cache par date du fichier."""
    import subprocess
    snap = cached(path)
    if snap is not None:
        return snap
    out = cache_path(path)
    cmd = worker_command(path, out)
    if not cmd:
        raise RuntimeError(u"mayapy introuvable (MAYA_LOCATION) : impossible de lire le fichier d'avant")
    try:
        subprocess.call(cmd, timeout=timeout, env=worker_env())
    except subprocess.TimeoutExpired:
        raise RuntimeError(u"lecture de %s trop longue (> %d s)" % (os.path.basename(path), timeout))
    snap = cached(path)
    if snap is None:
        raise RuntimeError(u"le relevé de %s a échoué (voir la console de mayapy)" % os.path.basename(path))
    return snap


def report_folder(scene):
    d = os.path.join(os.path.dirname(scene), "_rapports")
    if not os.path.isdir(d):
        os.makedirs(d)
    return d


def write_report(report, folder=None):
    folder = folder or report_folder(report["new"] or report["old"])
    name = u"%s_vs_%s.html" % (os.path.splitext(os.path.basename(report["new"]) or u"scene")[0],
                               os.path.splitext(os.path.basename(report["old"]) or u"avant")[0])
    path = os.path.join(folder, name).replace("\\", "/")
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(render_html(report))
    return path


def chain_step(against="previous"):
    """Étape d'Enchaînements : écrit le rapport HTML à côté de la scène."""
    import maya.cmds as cmds
    cur = (cmds.file(query=True, sceneName=True) or u"").replace("\\", "/")
    if not cur:
        return "warn", u"scène jamais sauvée : rien à comparer"
    old = previous_version(cur, os.listdir(os.path.dirname(cur))) if against == "previous" else cur
    if not old:
        return "warn", u"pas de version d'avant à côté de %s" % os.path.basename(cur)
    rep = diff(snapshot_file(old), snapshot())
    path = write_report(rep)
    return "ok", u"%s -> %s" % (headline(rep), os.path.basename(path))


# =========================================================================== fenêtre
def show():
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label

    COL = {"+": style.C["safe"], "-": style.C["danger"], "~": style.C["edit"], ">": style.C["accent"]}
    SYM = {"+": u"+", "-": u"−", "~": u"~", ">": u"→"}

    class SceneDiff(ToolDialog):
        TOOL_ID = "scene_diff"
        DEFAULT_SIZE = (640, 720)

        def build(self, layout):
            self.report = None
            self.proc = None
            g = QtWidgets.QGridLayout()
            g.setColumnStretch(1, 1)
            g.addWidget(label(u"Avant", "h2"), 0, 0)
            self.before = QtWidgets.QComboBox()
            self.before.setMinimumHeight(30)
            self.before.setToolTip(u"La version d'avant est proposée d'office (même nom, numéro plus petit).")
            g.addWidget(self.before, 0, 1)
            g.addWidget(button(u"...", self._browse, kind="flat", tip=u"Choisir un autre fichier"), 0, 2)
            g.addWidget(label(u"Après", "h2"), 1, 0)
            self.after = label(u"", "dim")
            g.addWidget(self.after, 1, 1, 1, 2)
            layout.addLayout(g)
            self.go = big_button(u"COMPARER", self._compare,
                                 tip=u"Le fichier d'avant est lu par Maya sans fenêtre, en fond : ta scène "
                                     u"n'est pas touchée. Mis en cache pour la fois suivante.")
            layout.addWidget(self.go)
            self.head = label(u"", "h2")
            layout.addWidget(self.head)
            self.chips = QtWidgets.QHBoxLayout()
            layout.addLayout(self.chips)
            f = QtWidgets.QHBoxLayout()
            self.filter = QtWidgets.QLineEdit()
            self.filter.setPlaceholderText(u"Filtrer (nom, shader, « déplacé »...)")
            self.filter.textChanged.connect(lambda *_: self._fill())
            self.major = QtWidgets.QCheckBox(u"Seulement les majeures")
            self.major.setToolTip(u"Cache les petits déplacements (< 1 unité, < 1°) et les retouches de "
                                  u"réglages secondaires.")
            self.major.setChecked(bool(prefs.get("diff_major_only", False)))
            self.major.toggled.connect(lambda on: (prefs.set("diff_major_only", on), self._fill()))
            f.addWidget(self.filter, 1)
            f.addWidget(self.major)
            layout.addLayout(f)
            self.tree = QtWidgets.QTreeWidget()
            self.tree.setHeaderHidden(True)
            self.tree.setRootIsDecorated(True)
            self.tree.setToolTip(u"Double-clic : sélectionner dans la scène.")
            self.tree.itemDoubleClicked.connect(self._select)
            layout.addWidget(self.tree, 1)
            self.add_more(u"Exporter le rapport (HTML)...", self._export)
            self.add_more(u"Copier le rapport (texte)", self._copy)
            self.add_more(u"Vider le cache des relevés", self._clear_cache, separator=True)
            self._fill_before()

        # -------------------------------------------------------------- fichiers
        def _fill_before(self, extra=None):
            import maya.cmds as cmds
            cur = (cmds.file(query=True, sceneName=True) or u"").replace("\\", "/")
            self.after.setText(u"%s (ouverte, même non sauvée)" % (os.path.basename(cur) or u"scène sans nom"))
            self.before.clear()
            items = []
            if cur and os.path.isdir(os.path.dirname(cur)):
                items = versions(cur, os.listdir(os.path.dirname(cur)))
                items.append(cur)          # la version sauvée de la scène elle-même : « mes modifs non sauvées »
            if extra and extra not in items:
                items.insert(0, extra)
            for p in items:
                txt = os.path.basename(p) + (u"  (sauvée : tes modifs non sauvées)" if p == cur else u"")
                self.before.addItem(txt, p)
            if not items:
                self.before.addItem(u"Choisis un fichier avec « ... »", u"")

        def _browse(self):
            path, _f = QtWidgets.QFileDialog.getOpenFileName(self, u"Fichier d'avant", u"",
                                                             u"Scènes Maya (*.ma *.mb)")
            if path:
                self._fill_before(path.replace("\\", "/"))
                self.before.setCurrentIndex(0)

        # -------------------------------------------------------------- comparer
        def _compare(self):
            path = self.before.currentData()
            if not path or not os.path.isfile(path):
                self.status(u"Choisis le fichier d'avant.", "warn")
                return
            snap = cached(path)
            if snap is not None:
                self._done(snap)
                return
            cmd = worker_command(path, cache_path(path))
            if not cmd:
                self.status(u"mayapy introuvable : impossible de lire le fichier d'avant.", "error")
                return
            self.go.setEnabled(False)
            self.go.setText(u"LECTURE DE %s..." % os.path.basename(path).upper())
            self.status(u"Lecture du fichier d'avant par Maya en fond (souvent 20-60 s la 1re fois)...", "info")
            self.proc = QtCore.QProcess(self)
            penv = QtCore.QProcessEnvironment.systemEnvironment()
            for k, v in worker_env().items():
                if k.startswith("MAYA_SKIP") or k.startswith("MAYA_DISABLE"):
                    penv.insert(k, v)
            self.proc.setProcessEnvironment(penv)
            self.proc.finished.connect(lambda *_a: self._read_done(path))
            try:
                self.proc.errorOccurred.connect(lambda *_a: self._read_done(path)
                                                if self.proc.state() == QtCore.QProcess.NotRunning else None)
            except AttributeError:
                pass
            self.proc.start(cmd[0], cmd[1:])

        def _read_done(self, path):
            if self.go.isEnabled():                  # déjà traité (erreur + fin)
                return
            self.go.setEnabled(True)
            self.go.setText(u"COMPARER")
            snap = cached(path)
            if snap is None:
                err = bytes(self.proc.readAllStandardError()).decode("utf-8", "replace")[-400:]
                print(u"[%s] mayapy :\n%s" % (TOOL, err))
                self.status(u"Lecture impossible (détail dans le Script Editor).", "error")
                return
            self._done(snap)

        def _done(self, old):
            try:
                self.report = diff(old, snapshot())
            except Exception as e:
                self.status(u"Comparaison impossible : %s" % e, "error")
                return
            self.head.setText(headline(self.report))
            self._fill()
            self.status(u"Comparé. Double-clic sur une ligne : la sélectionner dans la scène.", "ok")

        # -------------------------------------------------------------- affichage
        def _fill(self):
            while self.chips.count():
                w = self.chips.takeAt(0).widget()
                if w:
                    w.deleteLater()
            self.tree.clear()
            if not self.report:
                return
            s = self.report["summary"]
            for n, txt, col in ((s["added"], u"ajouts", style.C["safe"]), (s["removed"], u"suppressions",
                                                                          style.C["danger"]),
                                (s["changed"], u"modifs", style.C["edit"]),
                                (s["total"] - s["major"], u"mineures", style.C["text_faint"])):
                c = QtWidgets.QLabel(u"<b style='font-size:16px'>%d</b><br>%s" % (n, txt))
                c.setAlignment(QtCore.Qt.AlignCenter)
                c.setStyleSheet("background:%s;border:1px solid %s;border-left:3px solid %s;border-radius:6px;"
                                "padding:6px 10px;" % (style.C["card"], style.C["line"], col))
                self.chips.addWidget(c)
            q = self.filter.text().strip().lower()
            major = self.major.isChecked()
            for _k, title, items in self.report["sections"]:
                shown = [i for i in items if (i["major"] or not major) and
                         (not q or q in (i["name"] + u" " + i["detail"]).lower())]
                if not shown:
                    continue
                top = QtWidgets.QTreeWidgetItem([u"%s  (%d)" % (title, len(shown))])
                fnt = top.font(0)
                fnt.setBold(True)
                top.setFont(0, fnt)
                self.tree.addTopLevelItem(top)
                for i in shown:
                    it = QtWidgets.QTreeWidgetItem([u"%s  %s  :  %s" % (SYM[i["op"]], i["name"], i["detail"])])
                    it.setForeground(0, QtGui.QBrush(QtGui.QColor(COL[i["op"]] if i["major"]
                                                                  else style.C["text_faint"])))
                    it.setData(0, QtCore.Qt.UserRole, i["path"])
                    it.setToolTip(0, OPS[i["op"]] + (u"" if i["major"] else u" (mineur)"))
                    top.addChild(it)
                top.setExpanded(len(shown) <= 40)

        def _select(self, item, _col=0):
            import maya.cmds as cmds
            p = item.data(0, QtCore.Qt.UserRole)
            if p and cmds.objExists(p):
                cmds.select(p, replace=True)
                self.status(u"Sélectionné : %s" % short(p), "ok")
            elif p:
                self.status(u"%s n'existe plus dans la scène." % short(p), "warn")

        def _export(self):
            if not self.report:
                self.status(u"Compare d'abord.", "info")
                return
            try:
                path = write_report(self.report)
            except (IOError, OSError) as e:
                self.status(u"%s" % e, "error")
                return
            self.status(u"Rapport écrit : %s" % path, "ok")

        def _copy(self):
            if self.report:
                QtWidgets.QApplication.clipboard().setText(render_text(self.report, self.major.isChecked()))
                self.status(u"Rapport copié (texte) : colle-le dans un mail ou un ticket.", "ok")

        def _clear_cache(self):
            from jerem_toolbox.core import prefs as _p
            d = os.path.join(_p.user_dir(), "diff_cache")
            n = 0
            for f in (os.listdir(d) if os.path.isdir(d) else []):
                try:
                    os.remove(os.path.join(d, f))
                    n += 1
                except OSError:
                    pass
            self.status(u"Cache vidé (%d relevé(s))." % n, "ok")

        def closeEvent(self, event):
            if self.proc is not None and self.proc.state() != QtCore.QProcess.NotRunning:
                self.proc.kill()
            super(SceneDiff, self).closeEvent(event)

    return SceneDiff.launch()


# =========================================================================== mayapy
def _worker(path, out):
    sys.path.insert(0, ROOT)
    import maya.standalone
    maya.standalone.initialize(name="python")
    import maya.cmds as cmds
    try:
        cmds.loadPlugin("mtoa", quiet=True)            # pour lire les shaders Arnold (sinon : noeuds inconnus)
    except Exception:
        pass
    try:
        cmds.file(path, open=True, force=True, loadReferenceDepth="none", ignoreVersion=True, prompt=False)
    except Exception as e:  # noqa : Maya lève aussi pour de simples erreurs de lecture, la scène est ouverte
        print("[%s] ouverture avec erreurs : %s" % (TOOL, e))
        if not cmds.file(query=True, sceneName=True):
            raise
    snap = snapshot()
    snap["file"] = path.replace("\\", "/")
    tmp = out + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(snap, ensure_ascii=False))
    os.replace(tmp, out)
    try:
        maya.standalone.uninitialize()
    except Exception:
        pass


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "--snapshot":
    _worker(sys.argv[2], sys.argv[3])
    os._exit(0)
