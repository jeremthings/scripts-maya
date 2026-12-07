# -*- coding: utf-8 -*-
"""
Génère la scène d'exemple Render Passes (v0.20) :

    exemple/render_passes/scene_render_passes.ma     scène Maya ASCII écrite à la main (sans Maya)
    exemple/render_passes/standins/rochers.ass        StandIn (3 sphères Arnold)

Le tableau des passes (noeud JTB_renderPasses) est EXACTEMENT render_passes.example_model() : ouvrir la
scène puis Render Passes = 9 passes prêtes, du cas simple au cas complexe.

    python dev/gen_exemple_ma.py

Parade si le .ma ne s'ouvre pas bien dans ta version : Render Passes > ⋯ > « Créer la scène exemple »
construit la même scène DANS Maya (build_example_scene).
"""
from __future__ import print_function

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from jerem_toolbox.tools.lighting import render_passes as rp  # noqa: E402

OUT = os.path.join(ROOT, "exemple", "render_passes")


def q(s):
    """Chaîne MEL entre guillemets (échappe \\ et ")."""
    return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class Ma(object):
    def __init__(self):
        self.lines, self.conn = [], []

    def node(self, typ, name, parent=None, shared=False):
        self.lines.append("createNode %s%s -n %s%s;" % (typ, " -s" if shared else "", q(name),
                                                          (" -p %s" % q(parent)) if parent else ""))

    def set(self, attr, *values, **kw):
        t = kw.get("type")
        vals = " ".join(q(v) if isinstance(v, str) else ("yes" if v is True else "no" if v is False else repr(v))
                        for v in values)
        self.lines.append('\tsetAttr %s%s %s;' % (q(attr), (" -type %s" % q(t)) if t else "", vals))

    def connect(self, a, b, na=False):
        self.conn.append("connectAttr %s %s%s;" % (q(a), q(b), " -na" if na else ""))

    def raw(self, line):
        self.lines.append(line)


def transform(ma, name, parent=None, t=None, r=None):
    ma.node("transform", name, parent)
    if t:
        ma.set(".translate", *[float(x) for x in t], type="double3")
    if r:
        ma.set(".rotate", *[float(x) for x in r], type="double3")


def mesh(ma, name, parent, poly, params, t, sg):
    transform(ma, name, parent, t)
    ma.node("mesh", name + "Shape", name)
    ma.raw('\tsetAttr -k off ".visibility";')
    pn = "%s_%s" % (poly, name)
    ma.node(poly, pn)
    for k, v in params:
        ma.set("." + k, float(v) if not isinstance(v, int) else v)
    ma.connect(pn + ".output", name + "Shape.inMesh")
    ma.connect(name + "Shape.instObjGroups", sg + ".dagSetMembers", na=True)


def material(ma, name, rgb, glow=None):
    m, sg = name + "_mat", name + "_SG"
    ma.node("lambert", m)
    ma.set(".color", *[float(x) for x in rgb], type="float3")
    if glow:
        ma.set(".incandescence", *[float(x) for x in glow], type="float3")
    ma.node("shadingEngine", sg)
    ma.set(".isHistoricallyInteresting", 0)
    ma.set(".renderableOnlySet", True)
    ma.node("materialInfo", name + "_materialInfo")
    ma.connect(m + ".outColor", sg + ".surfaceShader")
    ma.connect(sg + ".message", name + "_materialInfo.shadingGroup")
    ma.connect(m + ".message", name + "_materialInfo.material")
    ma.conn.append('relationship "link" ":lightLinker1" "%s.message" ":defaultLightSet.message";' % sg)
    ma.conn.append('relationship "shadowLink" ":lightLinker1" "%s.message" ":defaultLightSet.message";' % sg)
    ma.connect(sg + ".partition", ":renderPartition.sets", na=True)
    ma.connect(m + ".message", ":defaultShaderList1.shaders", na=True)
    return sg


def camera(ma, name, t, r, renderable, ortho=False, shared=False, extra=None):
    ma.node("transform", name, shared=shared)
    if shared:
        ma.set(".visibility", False)
    ma.set(".translate", *[float(x) for x in t], type="double3")
    ma.set(".rotate", *[float(x) for x in r], type="double3")
    ma.node("camera", name + "Shape", name, shared=shared)
    ma.raw('\tsetAttr -k off ".visibility"%s;' % (" no" if shared else ""))
    ma.set(".renderable", renderable)
    if ortho:
        ma.set(".orthographic", True)
        ma.set(".orthographicWidth", 1000.0)
    ma.set(".centerOfInterest", 700.0)
    ma.set(".imageName", name, type="string")
    ma.set(".depthName", name + "_depth", type="string")
    ma.set(".maskName", name + "_mask", type="string")
    for k, v in (extra or []):
        ma.set(k, v, type="string")


def build():
    ma = Ma()
    ma.raw("//Maya ASCII 2022 scene")
    ma.raw("//Name: scene_render_passes.ma")
    ma.raw("//Jerem Toolbox : scène d'exemple Render Passes (écrite par dev/gen_exemple_ma.py, sans Maya)")
    ma.raw("//Codeset: UTF-8")
    ma.raw('requires maya "2022";')
    ma.raw('requires -nodeType "aiOptions" -nodeType "aiAOVDriver" -nodeType "aiAOVFilter" -nodeType "aiAOV" '
           '-nodeType "aiAtmosphereVolume" -nodeType "aiStandIn" "mtoa" "5.0.0";')
    ma.raw("currentUnit -l centimeter -a degree -t film;")
    ma.raw('fileInfo "application" "maya";')
    # caméras par défaut + caméra de plan
    hc = [(".homeCommand", "viewSet -p %camera")]
    camera(ma, "persp", (600, 400, 600), (-25, 45, 0), False, shared=True, extra=hc)
    camera(ma, "top", (0, 1000, 0), (-90, 0, 0), False, ortho=True, shared=True,
           extra=[(".homeCommand", "viewSet -t %camera")])
    camera(ma, "front", (0, 0, 1000), (0, 0, 0), False, ortho=True, shared=True,
           extra=[(".homeCommand", "viewSet -f %camera")])
    camera(ma, "side", (1000, 0, 0), (0, 90, 0), False, ortho=True, shared=True,
           extra=[(".homeCommand", "viewSet -s %camera")])
    camera(ma, "shotCam", (420, 220, 520), (-14, 38, 0), True)
    # matériaux
    hero = material(ma, "hero", (0.75, 0.18, 0.12))
    wall = material(ma, "wall", (0.55, 0.55, 0.58))
    ground = material(ma, "ground", (0.62, 0.55, 0.42))
    crate = material(ma, "crate", (0.45, 0.30, 0.16))
    fx = material(ma, "fx", (0.2, 0.7, 1.0), glow=(0.2, 0.7, 1.0))
    # géométrie (le tableau référence ces chemins exacts)
    for g in ("CHAR_grp", "SET_grp", "GROUND_grp", "PROPS_grp", "FX_grp", "LIGHTS_grp"):
        transform(ma, g)
    mesh(ma, "hero_body", "CHAR_grp", "polyCylinder", [("radius", 18), ("height", 90)], (0, 45, 0), hero)
    mesh(ma, "hero_head", "CHAR_grp", "polySphere", [("radius", 16)], (0, 106, 0), hero)
    mesh(ma, "wall_back", "SET_grp", "polyCube", [("width", 600), ("height", 260), ("depth", 20)], (0, 130, -160), wall)
    mesh(ma, "wall_side", "SET_grp", "polyCube", [("width", 20), ("height", 260), ("depth", 320)], (-290, 130, 0), wall)
    mesh(ma, "ground", "GROUND_grp", "polyPlane", [("width", 800), ("height", 800), ("subdivisionsWidth", 1),
                                                   ("subdivisionsHeight", 1)], (0, 0, 0), ground)
    mesh(ma, "crate_A", "PROPS_grp", "polyCube", [("width", 50), ("height", 50), ("depth", 50)], (120, 25, 40), crate)
    mesh(ma, "crate_B", "PROPS_grp", "polyCube", [("width", 35), ("height", 35), ("depth", 35)], (165, 17.5, -10), crate)
    mesh(ma, "fx_orb", "FX_grp", "polySphere", [("radius", 14)], (-60, 130, 50), fx)
    # StandIn (chemin relatif à la scène ; le script node le rend absolu à l'ouverture si besoin)
    transform(ma, "rochers_standin", None, (-150, 0, 120))
    ma.node("aiStandIn", "rochers_standinShape", "rochers_standin")
    ma.raw('\tsetAttr -k off ".visibility";')
    ma.set(".dso", "standins/rochers.ass", type="string")
    # lumières (directionnelles Maya : rendues par Arnold sans dépendance)
    for name, rot, inten in (("key_light", (-50, 35, 0), 2.5), ("fill_light", (-20, -120, 0), 0.6),
                             ("rim_light", (-30, 170, 0), 1.5)):
        transform(ma, name, "LIGHTS_grp", None, rot)
        ma.node("directionalLight", name + "Shape", name)
        ma.raw('\tsetAttr -k off ".visibility";')
        ma.set(".intensity", float(inten))
        ma.connect(name + ".instObjGroups", ":defaultLightSet.dagSetMembers", na=True)
    # noeuds par défaut
    ma.node("lightLinker", "lightLinker1", shared=True)
    ma.node("displayLayerManager", "layerManager")
    ma.node("displayLayer", "defaultLayer")
    ma.node("renderLayerManager", "renderLayerManager")
    ma.node("renderLayer", "defaultRenderLayer")
    ma.set(".global", True)
    ma.connect("layerManager.displayLayerId[0]", "defaultLayer.identification")
    ma.connect("renderLayerManager.renderLayerId[0]", "defaultRenderLayer.identification")
    ma.raw("select -ne :defaultRenderGlobals;")
    ma.set(".currentRenderer", "arnold", type="string")
    # Arnold : options, pilotes, atmosphère, AOV
    ma.node("aiOptions", rp.OPTIONS, shared=True)
    ma.node("aiAOVFilter", "defaultArnoldFilter", shared=True)
    ma.set(".ai_translator", "gaussian", type="string")
    ma.node("aiAOVDriver", "defaultArnoldDriver", shared=True)
    ma.set(".ai_translator", "exr", type="string")
    ma.node("aiAOVDriver", "defaultArnoldDisplayDriver", shared=True)
    ma.set(".output_mode", 0)
    ma.set(".ai_translator", "maya", type="string")
    ma.connect(":defaultArnoldDisplayDriver.message", ":%s.drivers" % rp.OPTIONS, na=True)
    ma.connect(":defaultArnoldFilter.message", ":%s.filter" % rp.OPTIONS)
    ma.connect(":defaultArnoldDriver.message", ":%s.driver" % rp.OPTIONS)
    ma.node("aiAtmosphereVolume", "fog_atmosphere")
    ma.set(".density", 0.004)
    ma.connect("fog_atmosphere.message", ":%s.atmosphere" % rp.OPTIONS)
    types = {"Z": 4, "N": 7, "P": 7}
    for a in rp.EXAMPLE_AOVS:
        n = "aiAOV_" + a
        ma.node("aiAOV", n)
        ma.set(".name", a, type="string")
        ma.set(".type", types.get(a, 5))
        ma.connect(":defaultArnoldDriver.message", n + ".outputs[0].driver")
        ma.connect(":defaultArnoldFilter.message", n + ".outputs[0].filter")
        ma.connect(n + ".message", ":%s.aovList" % rp.OPTIONS, na=True)
    # StandIn : chemin absolu à l'ouverture (si le relatif n'est pas trouvé), en MEL
    mel = ('string $scn = `file -q -sn`;\n'
           'if ($scn != "" && `objExists rochers_standinShape`) {\n'
           '    string $p = `getAttr rochers_standinShape.dso`;\n'
           '    string $abs = dirname($scn) + "/standins/rochers.ass";\n'
           '    if (!`filetest -f $p` && `filetest -f $abs`) setAttr -type "string" rochers_standinShape.dso $abs;\n'
           '}')
    ma.node("script", "jtb_standin_path")
    ma.set(".before", mel, type="string")
    ma.set(".scriptType", 1)
    ma.set(".sourceType", 0)
    # le tableau Render Passes (9 passes prêtes)
    model = rp.example_model()
    ma.node("network", rp.NODE)
    ma.raw('\taddAttr -ci true -sn "%s" -ln "%s" -dt "string";' % (rp.ATTR, rp.ATTR))
    ma.set("." + rp.ATTR, json.dumps(model, sort_keys=True), type="string")
    text = "\n".join(ma.lines + ma.conn) + "\n// End of scene_render_passes.ma\n"
    return text, model


def write():
    text, model = build()
    os.makedirs(os.path.join(OUT, "standins"), exist_ok=True)
    with io.open(os.path.join(OUT, "scene_render_passes.ma"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    with io.open(os.path.join(OUT, "standins", "rochers.ass"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(rp.ASS_ROCKS)
    return text


def lint(text):
    """Contrôle de forme du .ma sans Maya : chaque instruction finit par « ; », guillemets équilibrés,
    chaque connexion vise un noeud déclaré (ou un noeud par défaut « : »)."""
    errs = []
    declared = set()
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith("//"):
            continue
        if not s.endswith(";"):
            errs.append("pas de ; : " + s[:60])
        unesc = s.replace('\\\\', '').replace('\\"', '')
        if unesc.count('"') % 2:
            errs.append("guillemets : " + s[:60])
        if s.startswith("createNode"):
            parts = s.split('"')
            declared.add(parts[1])
            if " -p " in s and parts[3] not in declared:
                errs.append("parent pas encore créé : " + s[:60])
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("connectAttr"):
            for plug in s.split('"')[1::2][:2]:
                node = plug.split(".")[0]
                if not node.startswith(":") and node not in declared:
                    errs.append("noeud inconnu : " + plug)
    return errs


if __name__ == "__main__":
    t = write()
    e = lint(t)
    print("scène d'exemple : %d lignes, %d souci(s)%s" % (len(t.splitlines()), len(e),
                                                        "".join("\n  - " + x for x in e)))
