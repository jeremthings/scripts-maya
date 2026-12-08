# -*- coding: utf-8 -*-
"""
Verifications hors Maya, a lancer avant chaque commit :

    python dev/check.py

1. Chaque outil du registry pointe vers un module + une fonction qui existent.
2. Chaque icone du registry existe.
3. Tous les modules s'importent (avec un faux module maya).
4. Tests des fonctions pures (noms, colorspaces, versions).
5. Aucun chemin studio ni donnee perso (depot public).
6. docs/TOOLS.md a jour par rapport au registry.
7. Toutes les fenetres Qt se construisent (attrape les ecarts PySide2 / PySide6).
"""
from __future__ import print_function

import ast
import importlib
import glob
import io
import json
import re
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import fake_maya  # noqa: E402
fake_maya.install()

from jerem_toolbox import registry  # noqa: E402

errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


# 1-2 registry
ids = set()
for t in registry.all_tools():
    check(t.id not in ids, "id en double : %s" % t.id)
    ids.add(t.id)
    path = os.path.join(ROOT, *t.module.split(".")) + ".py"
    check(os.path.isfile(path), "%s : module absent %s" % (t.id, path))
    if os.path.isfile(path):
        tree = ast.parse(open(path, "rb").read())
        names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        names |= {tg.id for n in tree.body if isinstance(n, ast.Assign)
                  for tg in n.targets if isinstance(tg, ast.Name)}
        check(t.entry in names, "%s : fonction d'entree '%s' absente de %s" % (t.id, t.entry, t.module))
    check(os.path.isfile(os.path.join(ROOT, "jerem_toolbox", "resources", "icons", t.icon + ".png")),
          "%s : icone absente %s.png" % (t.id, t.icon))
    check(t.level in ("safe", "edit", "danger"), "%s : niveau inconnu %s" % (t.id, t.level))
    check(registry.get_category(t.category) is not None, "%s : categorie inconnue" % t.id)
    for field in ("short", "when", "how"):
        check(len(getattr(t, field)) > 10, "%s : champ '%s' vide" % (t.id, field))

# 3 imports (la toolbox et l'outil à côté : jerem_grunge)
for root, _, files in [w for pk in ("jerem_toolbox", "jerem_grunge") for w in os.walk(os.path.join(ROOT, pk))]:
    for f in files:
        if f.endswith(".py"):
            rel = os.path.relpath(os.path.join(root, f), ROOT)[:-3].replace(os.sep, ".")
            if rel.endswith("__init__"):
                rel = rel[:-9]
            try:
                importlib.import_module(rel)
            except Exception as e:  # noqa
                errors.append("import %s : %s: %s" % (rel, type(e).__name__, e))

# 4-grunge : moteur de couches (pur + graphe simulé), voir dev/test_grunge.py
try:
    import test_grunge as _tg  # noqa: E402
    errors.extend(_tg.lancer())
except Exception as e:  # noqa
    errors.append("grunge : %s: %s" % (type(e).__name__, e))

# 4 fonctions pures
from jerem_toolbox.ui import fil as _fil  # noqa: E402
check(_fil.traine(0.0)[0][0] == 0.0 and _fil.traine(1.0) != [], "fil : traine au départ / à l'arrivée")
check(all(0 <= t <= 1 and 0 < k <= 1 for p in (0.1, 0.5, 0.9) for t, k in _fil.traine(p)), "fil : traine bornée")
check(all(0 <= t <= 1 for p in (0.3, 0.8) for t, _d, _k in _fil.etincelles(p)), "fil : étincelles bornées")
_c = _fil.controles(300, 50)
_sg = _fil.segments(5, 400, 40)
check(len(_sg) == 4 and _sg[0][0][0] == 34 and abs(_sg[-1][3][0] - 366) < 1e-6, "fil : 5 bornes = 4 courbes")
check(_fil.point(_sg, 0.0) == _sg[0][0] and _fil.point(_sg, 1.0) == _sg[-1][3], "fil : point début / fin")
check(_fil.bezier(*(_c + (0.0,))) == _c[0] and _fil.bezier(*(_c + (1.0,))) == _c[3], "fil : bornes de la courbe")
from jerem_toolbox.core import naming, colorspace  # noqa: E402
check(naming.decode_fbxasc("Wall_07FBXASC04508") == "Wall_07-08", "decode_fbxasc")
check(naming.clean_import_name("pasted__ns:Barrel12", True) == "Barrel", "clean_import_name")
check(naming.strip_trailing_digits("Rock_01") == "Rock_01", "padded digits gardes")
check(naming.strip_trailing_digits("A01") == "A01", "A01 garde")
check(naming.legalize("my rock-02") == "my_rock_02", "legalize")
check(naming.numbered("Rock", 3) == "Rock_03", "numbered")
for name, role in (("Wood_BaseColor.1001.exr", "color"), ("Wood_Roughness_raw.1001.exr", "data"),
                   ("MetalBridge_Metalness_1001.png", "data"), ("Bridge_Normal_OpenGL.png", "data"),
                   ("ind_wood_01_mt_albedo.jpg", "color"), ("T_Rock_D.png", "color"),
                   ("T_Rock_N.tga", "data"), ("Rock_tex_04.png", "")):
    got = colorspace.guess_role(name)
    check(got == role, "guess_role(%s) = %r, attendu %r" % (name, got, role))
spaces = ["ACES - ACEScg", "Utility - Raw", "Utility - sRGB - Texture", "Utility - Linear - sRGB"]
check(colorspace.find("srgb", spaces) == "Utility - sRGB - Texture", "find srgb ACES")
check(colorspace.find("raw", spaces) == "Utility - Raw", "find raw ACES")
check(colorspace.find("acescg", spaces) == "ACES - ACEScg", "find acescg")
check(colorspace.find("srgb", ["sRGB", "Raw", "ACEScg"]) == "sRGB", "find srgb maya")
from jerem_toolbox.tools.pipeline import workflow  # noqa: E402
import tempfile  # noqa: E402
d = tempfile.mkdtemp()
check(workflow.next_version_path(d + "/shot_v003.ma") == d.replace("\\", "/") + "/shot_v004.ma", "version +1")
check(workflow.next_version_path(d + "/shot.mb").endswith("/shot_v001.mb"), "version initiale")
open(os.path.join(d, "shot_v004.ma"), "w").close()
check(workflow.next_version_path(d + "/shot_v003.ma").endswith("shot_v005.ma"), "jamais d'ecrasement")
for _a, _b in (("shot_v0001", "shot_v0002"), ("shot_V012", "shot_V013"), ("shot.v01", "shot.v02"),
               ("v003_shot", "v004_shot"), ("shot_v003_lighting", "shot_v004_lighting"),
               ("shot_v2_v009", "shot_v2_v010"), ("shot_0001", "shot_0002"), ("shot.001", "shot.002"),
               ("shot-12", "shot-13"), ("shot_v999", "shot_v1000"), ("rev_shot", "rev_shot_v001"),
               ("level2", "level2_v001")):
    _got = os.path.basename(workflow.next_version_path(d + "/zz_" + _a + ".mb"))
    check(_got == "zz_" + _b + ".mb", "Save +1 : %s -> %s (obtenu %s)" % (_a, _b, _got))

# 4b. Ingest : detection des maps, cles de materiaux, extraction zip protegee
from jerem_toolbox.tools.pipeline import ingest as ING  # noqa: E402
for fname, kind, key in (("material_0_baseColor.png", "basecolor", "material0"),
                         ("material_0_metallicRoughness.png", "metalrough", "material0"),
                         ("T_Rock_N.tga", "normal", "rock"), ("Chair_ORM.png", "orm", "chair"),
                         ("Wood_Floor_4k_Diffuse.1001.jpg", "basecolor", "woodfloor"),
                         ("Barrel_AO.png", "ignore", "barrel")):
    got = ING.map_type(fname)
    check(got == (kind, key), "ingest.map_type(%s) = %r" % (fname, got))
for mat, key in (("material_0", "material0"), ("M_Rock", "rock"), ("WoodFloor_mtl", "woodfloor")):
    check(ING.norm_key(mat) == key, "ingest.norm_key(%s) = %r" % (mat, ING.norm_key(mat)))
check(ING.auto_scale(1.8, ".fbx") == 100.0 and ING.auto_scale(180, ".fbx") == 1.0, "ingest.auto_scale")
import zipfile  # noqa: E402
zdir = tempfile.mkdtemp()
evil = os.path.join(zdir, "evil.zip")
with zipfile.ZipFile(evil, "w") as z:
    z.writestr("../../outside.txt", "x")
try:
    ING.safe_extract(evil)
    errors.append("ingest.safe_extract a accepte un zip avec ../ (zip slip)")
except ValueError:
    pass
check(not os.path.exists(os.path.join(os.path.dirname(zdir), "outside.txt")), "zip slip : fichier ecrit dehors")
from jerem_toolbox.core import shortcuts  # noqa: E402
check(shortcuts.parse_keys("Ctrl+Alt+D") == ("d", True, True, False), "parse_keys ctrl+alt+d")
check(shortcuts.parse_keys("Alt+Shift+F5") == ("F5", False, True, True), "parse_keys F5")
check(shortcuts.parse_keys("Ctrl+") is None, "parse_keys invalide")

# 4c. nettoyage des .ma (bibliotheque de shaders, ingest)
from jerem_toolbox.core.ma_sanitize import sanitize_ma  # noqa: E402
_ma = ('//Maya ASCII 2022 scene\nrequires maya "2022";\nrequires "dnAssets" "5.1";\n'
       'requires -nodeType "aiStandardSurface" "mtoa" "5.3";\nfileInfo "osv" "Linux host";\n'
       'createNode aiStandardSurface -n "env:Glass_SH";\n\tsetAttr ".thin_walled" yes;\n'
       'createNode file -n "env:file1";\n\tsetAttr ".ftn" -type "string" "/s/prods/x/tex/a.jpg";\n'
       'createNode lightLinker -s -n "lightLinker1";\n\tsetAttr -s 3 ".lnk";\n'
       'select -ne :defaultColorMgtGlobals;\n\tsetAttr ".cfp" -type "string" "/s/prods/x/ocio";\n'
       'select -ne :defaultResolution;\n\tsetAttr ".w" 5148;\n'
       'connectAttr "env:file1.oc" "env:Glass_SH.base_color";\n'
       'connectAttr "env:Glass_SH.out" ":internal_standInSE.ss";\n'
       'dataStructure -fmt "raw" -as "name=x:string=value";\n')
_clean, _rep = sanitize_ma(_ma, anonymize_paths=True)
for bad in ("dnAssets", "/s/prods", "defaultColorMgtGlobals", "defaultResolution", "lightLinker",
            "dataStructure", "internal_standInSE", "env:", "osv"):
    check(bad not in _clean, "sanitize_ma laisse '%s'" % bad)
for good in ('requires maya "2022"', '"mtoa"', 'createNode aiStandardSurface -n "Glass_SH"',
             '"a.jpg"', 'connectAttr "file1.oc" "Glass_SH.base_color"'):
    check(good in _clean, "sanitize_ma a perdu '%s'" % good)

# 4d. UV : detection du grand cote d'une bande de quads (logique pure)
def _strip(nx, ny, sx=1.0, sy=1.0):
    """Grille nx x ny quads ; uv(i,j) = j*(nx+1)+i ; retourne (border, usage)."""
    uid = lambda i, j: j * (nx + 1) + i
    count, info, usage = {}, {}, {}
    e = 0
    for j in range(ny):
        for i in range(nx):
            quad = [uid(i, j), uid(i + 1, j), uid(i + 1, j + 1), uid(i, j + 1)]
            for k in range(4):
                a, b2 = quad[k], quad[(k + 1) % 4]
                key = (min(a, b2), max(a, b2))
                count[key] = count.get(key, 0) + 1
                horiz = (k % 2 == 0)
                info.setdefault(key, (e, sx if horiz else sy))
                e += 1
                usage[a] = usage.get(a, 0) + 1
    border = [(k[0], k[1], info[k][0], info[k][1]) for k, c in count.items() if c == 1]
    return border, usage
from jerem_toolbox.tools.modeling import uv_tools as UVT  # noqa: E402
_b, _u = _strip(10, 2, 1.0, 1.0)            # bande 10 x 2 : le grand cote fait 10 aretes
_side = UVT.pick_longest_side(_b, _u)
check(_side is not None and len(_side) == 10, "uv longest side = %r" % (len(_side) if _side else None))
_b, _u = _strip(2, 12, 1.0, 1.0)            # bande verticale
_side = UVT.pick_longest_side(_b, _u)
check(_side is not None and len(_side) == 12, "uv longest side vertical")
check(UVT.pick_longest_side([], {}) is None, "uv bord vide")
check(abs(UVT._norm180(270.0) - 90.0) < 1e-6 or abs(UVT._norm180(270.0) + 90.0) < 1e-6, "norm180")

# 4e. Topologie (NGon Fixer / Grid Fill)
from jerem_toolbox.tools.modeling import grid_fill as GF, topo as TOPO  # noqa: E402
_sq = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]
check(TOPO.is_convex(_sq, (0, 0, 1)), "carre convexe")
check(not TOPO.is_convex([(0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (1, 2, 0), (0, 2, 0)], (0, 0, 1)),
      "L concave")
for _n in (5, 6, 7, 8, 16):
    _d = TOPO.spokes_to_delete(list(range(_n)), 0)
    _d1 = TOPO.spokes_to_delete(list(range(_n)), 1)
    check(len(_d) == _n // 2 and len(_d1) == _n // 2, "rayons supprimes n=%d" % _n)
    check(all((b - a) % _n not in (1, _n - 1) for a in _d for b in _d if a != b), "rayons voisins n=%d" % _n)
_flat = TOPO.curved_center(_sq, [(0, 0, 1)] * 4, (0, 0, 1))
check(abs(_flat[2]) < 1e-9 and abs(_flat[0] - 0.5) < 1e-9, "centre plat")
_bump = TOPO.curved_center(_sq, [TOPO._norm((p[0] - .5, p[1] - .5, 1)) for p in _sq], (0, 0, 1))
check(_bump[2] > 0, "centre bombe vers l'exterieur")
check(GF.auto_segments(8) == 0 and GF.auto_segments(32) == 3, "grid fill segments auto")
check(abs(GF.hole_radius([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]) - 1) < 1e-9, "rayon du trou")

# 4f. Smart Assign UDIM + reglages JSON
from jerem_toolbox.tools.shading import udim_assign as UA  # noqa: E402
check(UA.tile_of(0.5, 0.5) == 1001 and UA.tile_of(1.2, 0.1) == 1002 and UA.tile_of(0.3, 1.7) == 1011,
      "tuile UDIM")
for _name, _kind in (("Rock_BaseColor.1001.png", "basecolor"), ("Rock_Roughness.1002.exr", "roughness"),
                     ("rock_n.1001.tif", "normal"), ("Rock_Metalness_1003.png", "metalness"),
                     ("Rock_height.1001.png", None)):
    check(UA.map_type(os.path.splitext(_name)[0]) == _kind, "map_type %s" % _name)
_tiles, _base = UA.scan_names(["Rock_BaseColor.1001.png", "Rock_BaseColor.1001.tx", "Rock_Normal.1002.png",
                               "notes.txt", "Rock_BaseColor.png"])
check(sorted(_tiles) == [1001, 1002] and _base == "Rock", "scan UDIM %r %r" % (_tiles, _base))
check(_tiles[1001]["basecolor"].endswith(".png"), "UDIM garde la source plutot que le .tx")
from jerem_toolbox.core import settings_io as SIO  # noqa: E402
_doc = SIO.pack({"favorites": ["renamer"], "recents": ["x"]}, "0.5.0")
check(SIO.unpack(_doc) == {"favorites": ["renamer"]}, "settings pack/unpack")
try:
    SIO.unpack({"prefs": {}})
    check(False, "settings : un JSON etranger doit etre refuse")
except ValueError:
    pass

# 4g. Model Check + Enchainements (logique pure)
from jerem_toolbox.tools.modeling import model_check as MC  # noqa: E402
check(MC.ends_with_digit("|grp|pCube1") and not MC.ends_with_digit("ns:Rock_GEO"), "chiffre final")
check(not MC.crosses_tile([0.1, 0.9, 0.9], [0.1, 0.1, 0.9]), "face dans une tuile")
check(MC.crosses_tile([0.8, 1.2, 1.2], [0.1, 0.1, 0.5]), "face a cheval")
check(not MC.crosses_tile([1.0, 2.0, 2.0], [0.0, 0.0, 1.0]), "face posee sur les bords de la tuile 1002")
check(MC.out_of_range(-0.1, 0.5) and MC.out_of_range(10.5, 0.2) and not MC.out_of_range(9.5, 3.0), "plage UV")
check(MC.on_border(1.0, 0.5) and not MC.on_border(0.5, 0.5), "UV sur bordure")
check(MC.ranges([0, 1, 2, 5, 7, 8]) == ["0:2", "5", "7:8"] and MC.ranges([]) == [], "plages compactes")
check(MC.resolve_profile({"ngons": "error", "nope": "warn", "lamina": "grave"}) == {"ngons": "error"},
      "profil nettoye")
check(MC.summarize({"ngons": {"a": [1, 2]}, "lamina": {}}, {"ngons": "error", "lamina": "error",
                                                           "history": "warn"})
      == {"error": 1, "warn": 0, "info": 0, "ok": 2}, "resume Model Check")
for _name, _prof in MC.PROFILES.items():
    check(MC.resolve_profile(_prof) == _prof, "profil fourni valide : %s" % _name)
check(len({c.id for c in MC.CHECKS}) == len(MC.CHECKS), "ids Model Check uniques")
for _c in MC.CHECKS:
    check(_c.fix is None or callable(getattr(MC, _c.fix, None)), "reparation absente %s" % _c.id)
    check(_c.link is None or registry.get_tool(_c.link) is not None, "lien d'outil casse %s" % _c.id)
# v0.14 : sanity check complet + « Corriger le sûr »
_full = MC.PROFILES[MC.DEFAULT_PROFILE]
check(MC.DEFAULT_PROFILE == u"Sanity check complet", "profil par defaut : sanity check complet")
check("uv_overlap" not in _full and "has_shader" not in _full and "no_shader" in _full,
      "sanity complet : sans le controle lent ni les deux controles de shader opposes")
check(all(c.id in _full for c in MC.CHECKS if c.group == u"Scène"), "sanity complet : tous les controles de scene")
check(all(c.group in MC.GROUPS for c in MC.CHECKS), "chaque controle a un groupe affiche")
check(all(BYID in MC.BY_ID and MC.BY_ID[BYID].fix for BYID in MC.SAFE_FIXES), "corrections sures : toutes reparables")
check(not ({"hidden", "unfrozen", "pivot_origin", "lights", "cameras", "animation", "history"} & set(MC.SAFE_FIXES)),
      "« Corriger le sur » ne touche jamais a ce qui se voit (cacher, transforms, lumieres, anim, historique)")
check(MC.safe_fixable({"unknown_nodes": ["x"], "hidden": ["a"], "empty_groups": [], "intermediate": ["b"]})
      == ["unknown_nodes", "intermediate"], "corrections sures proposees")
from jerem_toolbox.tools.scene import quick_actions as _QA
check(_QA.combine_plan(["|grp|ns:SodaCan"], ["|grp"]) == ("SodaCan", "|grp"), "combine : garde le nom du 1er")
check(_QA.combine_plan([], []) == ("combined", None), "combine : rien -> nom par defaut")
# v0.15 : barre d'actions épinglable (pur)
from jerem_toolbox.ui import pins as _PN
check(_PN.clean(["a", "a", "zz", "b"], known={"a", "b"}) == ["a", "b"], "pins : doublons et inconnus retires")
_p, _m = _PN.toggle(["a"], "b")
check(_p == ["a", "b"] and "épinglé" in _m, "pins : epingler")
check(_PN.toggle(["a", "b"], "a")[0] == ["b"], "pins : retirer")
check(_PN.toggle(list("abcdefghij"), "z")[0] == list("abcdefghij"), "pins : barre pleine refusee")
check(_PN.move(["a", "b", "c"], "c", -1) == ["a", "c", "b"] and _PN.move(["a", "b"], "a", -1) == ["a", "b"],
      "pins : deplacer (bornes)")
check(all(p in _PN.known_ids() for p in _PN.DEFAULT_PINS), "pins : les boutons par defaut existent")
check(all(_PN.resolve(p) for p in _PN.DEFAULT_PINS) and _PN.resolve("win:hypershade") and
      _PN.resolve("n_existe_pas") is None, "pins : resolve (outils, fenetres Maya, inconnu)")
# v0.17 : compteur d'usage local (pur) + recherche métier
from jerem_toolbox.core import usage as _US
_u = _US.empty("2026-01-01")
for _d in ("2026-01-02", "2026-01-03"):
    _US.bump(_u, "assign_plus", _d)
_US.bump(_u, "ghost", "2026-01-03")
check(_US.count(_u, "assign_plus") == 2 and _u["tools"]["assign_plus"]["last"] == "2026-01-03", "usage : compte")
check("ghost" not in _US.prune(_u, {"assign_plus"})["tools"], "usage : outil disparu retire")
check(_US.dormant(_u, ["assign_plus", "renamer"], day="2026-01-20") == set(),
      "usage : rien range le 1er mois")
check(_US.dormant(_u, ["assign_plus", "renamer", "wetness"], day="2026-02-01", keep={"wetness"})
      == {"renamer"}, "usage : range les oublies, jamais favoris / epingles")
check(_US.dormant(_u, ["assign_plus"], day="2026-03-15") == {"assign_plus"}, "usage : 30 jours sans = range")
for _i in range(6):
    _US.bump(_u, "renamer", "2026-02-01")
check(_US.suggest_pins(_u, pinned=set()) == ["renamer"] and _US.suggest_pins(_u, pinned={"renamer"}) == [],
      "usage : suggestion d'epingle (>= 5 lancements, pas deja epinglee)")
check(_US.suggest_pins(_u, pinned=set(), dismissed={"renamer"}) == [], "usage : suggestion refusee oubliee")
check(len(json.dumps(dict(_u, tools={t.id: {"count": 99999, "last": "2026-12-07"} for t in registry.all_tools()})))
      < 8000, "usage : le fichier reste minuscule")
check(registry.search("canette")[0].id == "qa_combine", "recherche : jargon (canette -> Combiner)")
check(registry.search("reste gris")[0].id == "assign_plus", "recherche : jargon (gris -> Assign+)")
check(registry.search("Scène doctor")[0].id == "scene_doctor", "recherche : accents et nom d'abord")
check(registry.search("   ") == [], "recherche : vide")
_rk = [t.id for t in registry.search("origine", {"tools": {"qa_to_origin": {"count": 50}}})]
check(_rk and _rk[0] == "qa_to_origin", "recherche : nom d'abord")
_rk = [t.id for t in registry.search("pivot", {"tools": {"qa_bottom_pivot": {"count": 50}}})]
_rk0 = [t.id for t in registry.search("pivot")]
check(_rk.index("qa_bottom_pivot") <= _rk0.index("qa_bottom_pivot"), "recherche : les plus lances remontent")
check(all(registry.get_tool(k) for k in registry.JARGON), "jargon : ids connus")
# v0.15 : Santé (scan à budget de temps, pastille)
from jerem_toolbox.tools.scene import health as _HL


class _FC(object):
    def __init__(self, cid, sev, nodes, boom=False):
        self.id, self.severity, self.label, self._n, self._boom = cid, sev, cid, nodes, boom
        self.fix, self.auto = None, False

    def find(self):
        if self._boom:
            raise RuntimeError("casse")
        return self._n


_t = [0.0]


def _clk():
    _t[0] += 0.2
    return _t[0]


_r = _HL.scan(checks=[_FC("a", "warn", ["x"]), _FC("b", "error", ["y", "z"]), _FC("c", "info", []),
                      _FC("d", "warn", [], boom=True), _FC("e", "warn", ["w"])], budget=0.9, clock=_clk)
check([c.id for c, n in _r["found"]] == ["b", "a"], "sante : erreurs d'abord %r" % [c.id for c, n in _r["found"]])
check(_r["ok"] == ["c"] and _r["failed"] == ["d"] and _r["skipped"] == ["e"],
      "sante : ok / casse / budget depasse %r" % ((_r["ok"], _r["failed"], _r["skipped"]),))
check(_HL.pill(_r)[1] == "error" and _HL.pill(None)[1] == "none", "sante : pastille rouge / neutre")
check(_HL.pill({"found": [], "ok": ["a"], "skipped": [], "failed": [], "counts": {}})[0].endswith(u"✔"),
      "sante : pastille verte")
check(set(_HL.FAST) <= set(c.id for c in __import__("jerem_toolbox.tools.scene.scene_doctor",
                                                     fromlist=["x"]).CHECKS), "sante : controles rapides existent")
from jerem_toolbox.ui import main_window as _MW
check(_MW.CATEGORY_ALIASES["labo"] == "pipeline" and _MW.CATEGORY_ALIASES["favorites"] == _MW.HOME,
      "accueil : anciens ids de categorie rediriges")
# v0.15 : lisibilité (WCAG AA) : chaque couleur de texte >= 4.5:1 sur le fond et les cartes
from jerem_toolbox.ui import style as _ST
_bad = ["%s/%s %.1f" % (k, b, _ST.contrast(_ST.C[k], bc))
        for k in ("text", "text_dim", "text_faint", "accent", "safe", "edit", "danger", "info")
        for b, bc in (("fond", _ST.C["bg"]), ("carte", "#363636")) if _ST.contrast(_ST.C[k], bc) < 4.5]
_bad += ["blanc/gros bouton %s %.1f" % (c, _ST.contrast("#FFFFFF", c)) for c in _ST.BIG_GRADIENT
         if _ST.contrast("#FFFFFF", c) < 4.5]
check(not _bad, "contrastes insuffisants (WCAG AA 4.5:1) : %r" % _bad)
# v0.16 : gabarit : chaque outil à fenêtre a sa question, posée comme une question
from jerem_toolbox import registry as _RG
_noq = [t.id for t in _RG.TOOLS if not _RG.question(t.id).endswith("?")]
check(not _noq, "gabarit : question manquante pour %r" % _noq)
from jerem_toolbox.tools.pipeline import chains as CH  # noqa: E402
for _s in CH.STEPS:
    check(callable(getattr(CH, _s.func, None)), "etape sans fonction %s" % _s.id)
_raw = {"format": CH.FORMAT, "name": " Test ", "steps": [{"step": "freeze"}, {"step": "rm_rf"},
                                                         {"step": "model_check", "params": {"stop": False}}]}
_clean, _warn = CH.validate(_raw)
check([x["step"] for x in _clean["steps"]] == ["freeze", "model_check"] and len(_warn) == 1,
      "enchainement : etape inconnue retiree")
check(_clean["steps"][1]["params"]["stop"] is False and _clean["steps"][1]["params"]["profile"],
      "enchainement : parametres completes")
check(_clean["name"] == "Test" and _clean["snapshot"] == "auto", "enchainement : defauts")
check(not CH.needs_snapshot(_clean) and CH.needs_snapshot(CH.validate(dict(_raw, steps=[{"step": "sd_safe"}]))[0]),
      "snapshot auto si etape risquee")
check(CH.file_name(u"Publier : asset/vf") == u"Publier_asset_vf.json", "nom de fichier d'enchainement")
for _f in sorted(os.listdir(CH.BUILTIN_DIR)):
    _c, _w = CH.validate(json.load(io.open(os.path.join(CH.BUILTIN_DIR, _f), encoding="utf-8")))
    check(not _w and _c["steps"], "enchainement fourni invalide : %s %s" % (_f, _w))
    for _st in _c["steps"]:
        if _st["step"] == "model_check":
            check(_st["params"]["profile"] in MC.PROFILES, "profil inconnu dans %s" % _f)
try:
    CH.validate({"steps": []})
    check(False, "enchainement etranger accepte")
except ValueError:
    pass

# 4h. Ingest par lot / choix du modele, empreinte UV des instances
from jerem_toolbox.tools.pipeline import ingest as ING  # noqa: E402
_tmp = tempfile.mkdtemp(prefix="jtb_batch_")
for _rel in ("a_chair.fbx", "b_table/table.obj", "b_table/textures/t_d.png", "c_lamp.zip",
             "c_lamp/lamp.fbx", "d_notes/readme.txt", "e_rock.fbm/x.png", "_old/old.fbx"):
    _p = os.path.join(_tmp, _rel)
    if not os.path.isdir(os.path.dirname(_p)):
        os.makedirs(os.path.dirname(_p))
    if _rel.endswith(".zip"):
        with zipfile.ZipFile(_p, "w") as _z:
            _z.writestr("lamp.fbx", "x")
    else:
        io.open(_p, "w").write(u"x")
_names = [os.path.basename(x) for x in ING.batch_sources(_tmp)]
check(_names == ["a_chair.fbx", "b_table", "c_lamp.zip"], "ingest par lot : %r" % _names)
_multi = os.path.join(_tmp, "multi")
os.makedirs(_multi)
for _f, _size in (("hero.fbx", 300), ("hero_LOD1.fbx", 100), ("hero.obj", 50)):
    io.open(os.path.join(_multi, _f), "w").write(u"x" * _size)
_root, _models = ING.importable_models(_multi)
check([os.path.basename(m) for m in _models] == ["hero.fbx", "hero_LOD1.fbx", "hero.obj"],
      "ingest : modeles proposes %r" % _models)
_m, _r, _o = ING.resolve_source(_multi, os.path.join(_multi, "hero_LOD1.fbx"))
check(os.path.basename(_m) == "hero_LOD1.fbx", "ingest : modele choisi respecte")
from jerem_toolbox.tools.setdress import transform_tools as TT  # noqa: E402
check(TT.uv_hash([0.1, 0.5], [0.2, 0.7]) == TT.uv_hash([0.10001, 0.5], [0.2, 0.69999]), "uv hash arrondi")
check(TT.uv_hash([0.1, 0.5], [0.2, 0.7]) != TT.uv_hash([0.5, 0.1], [0.7, 0.2]), "uv hash ordre")

# 4i. Path Mapper + StandIn Tools (logique pure)
from jerem_toolbox.tools.pipeline import path_mapper as PM, standin_tools as SI  # noqa: E402
_rules = PM.clean_rules([{"from": "D:\\old\\", "to": "/mnt/new/"}, {"from": "//srv/bank", "to": "P:/bank"},
                         {"from": ""}, {"from": "D:/old/", "to": "dup"}, {"from": "X:/", "to": "Y:/", "enabled": False}])
check(len(_rules) == 3, "regles nettoyees %r" % _rules)
check(PM.apply_rules("d:\\OLD\\tex\\a.png", _rules) == "/mnt/new/tex/a.png", "remap insensible a la casse")
check(PM.apply_rules("//srv/bank/x/y.tx", _rules) == "P:/bank/x/y.tx", "remap UNC")
check(PM.apply_rules("X:/a.png", _rules) == "X:/a.png", "regle desactivee ignoree")
check(PM.apply_rules("E:/z.png", _rules) == "E:/z.png", "chemin hors regle intact")
check(PM.apply_rules("D:/old/a.png", _rules, "\\") == "\\mnt\\new\\a.png", "separateur windows")
check(PM.derive_rule("D:/old/proj/tex/wood.png", "/mnt/new/proj/tex/wood.png") == ("D:/old/", "/mnt/new/"),
      "regle devinee")
check(PM.derive_rule("a/b.png", "c/d.png") is None and PM.derive_rule("X:/t/a.png", "X:/t/a.png") is None,
      "regle devinee impossible")
check(PM.pattern_of("/a/b.<UDIM>.exr") == "/a/b.*.exr" and PM.pattern_of("/s/q.####.ass") == "/s/q.*.ass",
      "jetons udim / sequence")
_d = tempfile.mkdtemp(prefix="jtb_si_")
for _f in ("tree_v001.ass", "tree_v002.ass", "tree_v010.ass", "tree_v003.ass.gz", "rock_v001.ass"):
    io.open(os.path.join(_d, _f), "w").write(u"x")
check(SI.version_of("/a/b_v012.ass") == (12, 3) and SI.version_of("/a/b.ass") == (None, 0), "version_of")
check(SI.next_version("/a/b_v009.ass.gz") == "/a/b_v010.ass.gz", "version suivante")
check(SI.with_version("x_v01_tree_v004.ass", 5) == "x_v01_tree_v005.ass", "derniere mention de version")
_lv, _lp = SI.latest_version(os.path.join(_d, "tree_v001.ass"))
check(_lv == 10 and _lp.endswith("tree_v010.ass"), "derniere version sur le disque %r" % _lp)
check(SI.loop_expression("si1", 24, 5) == "si1.frameNumber = (frame + 5) % 24;", "expression de boucle")
check(SI.export_name("|grp|ns:Tree 01", u"SET_{name}", 1) == "SET_Tree_01_v001", "nom d'export")

# 4j. micro-gains v0.7
check(TT.same_size((1, 2, 3), (3.05, 1, 2)) and not TT.same_size((1, 2, 3), (1, 2, 4)), "meme taille")
from jerem_toolbox.tools.scene import viewport as VP  # noqa: E402
_r = VP.region_from_ndc([(-0.5, -0.5), (0.5, 0.5)], margin=0.0)
check(_r == (0.75, 0.25, 0.25, 0.75), "region de rendu %r" % (_r,))
check(VP.region_from_ndc([(-3, -3), (3, 3)]) == (1.0, 0.0, 0.0, 1.0) and VP.region_from_ndc([]) is None,
      "region bornee")
for _tid, _sid in CH.STEP_FOR_TOOL.items():
    check(registry.get_tool(_tid) is not None and _sid in CH.BY_ID, "etape d'outil %s" % _tid)
from jerem_toolbox.tools.scene import scene_doctor as SDX  # noqa: E402
for _c in SDX.CHECKS:
    check(_c.tool is None or registry.get_tool(_c.tool) is not None, "lien Scene Doctor %s" % _c.id)

# 4k. charte de design (docs/DESIGN.md) sur les fenetres Qt de la toolbox
_ENGLISH = re.compile(r"^(?:[^\w]*)(Apply|Cancel|Refresh|Export|Import|Select|Browse|Save|Load|Delete|Close|"
                      r"Arrange|Sort|Rectify|Rotate|Straight|Repath|Run|Reset|Remove|Add)\b")
_LABEL_OBJ = {"h1", "h2", "section", "dim", "faint", "when"}
for _root, _dirs, _files in [w for pk in ("jerem_toolbox", "jerem_grunge") for w in os.walk(os.path.join(ROOT, pk))]:
    for _f in _files:
        if not _f.endswith(".py"):
            continue
        _path = os.path.join(_root, _f)
        _src = io.open(_path, encoding="utf-8").read()
        _rel = os.path.relpath(_path, ROOT)
        if "ToolDialog" not in _src or _f == "widgets.py":
            continue
        for _tid in re.findall(r'TOOL_ID = "(\w+)"', _src):
            check(registry.get_tool(_tid) is not None, "design : TOOL_ID inconnu %s (%s)" % (_tid, _rel))
        _bigs = re.findall(r'big_button\(u?"([^"]*)"', _src)
        for _fn in re.split(r"\n\s*def ", _src):          # un gros bouton par vue = par fonction
            _nb = len(re.findall(r"big_button\(", _fn))
            check(_nb <= 1, "design : %d gros boutons dans une meme vue (%s : def %s)" % (
                _nb, _rel, _fn.split("(")[0][:40]))
        for _b in _bigs:
            check(_b == _b.upper(), "design : gros bouton pas en MAJUSCULES '%s' (%s)" % (_b, _rel))
        for _k in re.findall(r'kind="(\w+)"', _src):
            if _k.startswith("as") or _k in ("utility", "shader", "texture", "light"):   # shadingNode du moteur
                continue
            check(_k in ("primary", "flat", "danger"), "design : kind inconnu '%s' (%s)" % (_k, _rel))
        for _b in re.findall(r'\bbutton\(u?"([^"]+)"', _src):
            check(not _ENGLISH.match(_b), "design : libelle anglais '%s' (%s)" % (_b, _rel))
        for _o in re.findall(r'\blabel\([^()]*?,\s*"(\w+)"', _src):
            check(_o in _LABEL_OBJ, "design : style de label inconnu '%s' (%s)" % (_o, _rel))

# 4l. Nomenclature + Paramètres (v0.8)
from jerem_toolbox.core import nomenclature as NM, settings as ST  # noqa: E402
_c = NM.clean(NM.DEFAULT)
for _n, _k, _want in (("Rock_MAT", "material", "Rock_SH"), ("Rock_SH", "material", "Rock_SH"),
                      ("rock_geo", "mesh", "rock_mesh"), ("Rock_mesh1", "mesh", "Rock_01_mesh"),
                      ("Rock1", "mesh", "Rock_01_mesh"), ("Rock_grp_mesh", "mesh", "Rock_mesh"),
                      ("RockSG", "shading_group", "Rock_SG"), ("Barrel_A", "group", "Barrel_A_grp"),
                      ("ns:Rock_GEO", "mesh", "ns:Rock_mesh"), ("Barrel_B02_mesh", "mesh", "Barrel_B02_mesh"),
                      ("My Rock-03", "mesh", "My_Rock_03_mesh"), ("Key_lgt", "light", "Key_lgt")):
    check(NM.expected(_n, _k, _c) == _want, "nomenclature %s -> %s (obtenu %s)" % (_n, _want, NM.expected(_n, _k, _c)))
for _n, _k in (("Rock_01_mesh", "mesh"), ("Rock_SH", "material"), ("Rock_SG", "shading_group"),
               ("Barrel_A_grp", "group"), ("lambert1", "material"), ("initialShadingGroup", "shading_group")):
    check(NM.issues(_n, _k, _c) == [], "nom conforme signale : %s %r" % (_n, NM.issues(_n, _k, _c)))
check([r for r, _m in NM.issues("pCube1", "mesh", _c)][0] == "default_name", "nom par defaut Maya")
check(NM.sg_name("Rock_SH", _c) == "Rock_SG" and NM.sg_name("Rock_MAT", _c) == "Rock_SG", "SG = shader")
from jerem_toolbox.tools.pipeline import settings_page as SP  # noqa: E402
_c2 = SP.choose_suffix(_c, "material", "_MAT")
check(_c2["suffixes"]["material"] == "_MAT" and "_SH" in _c2["aliases"]["material"]
      and "_MAT" not in _c2["aliases"]["material"], "choisir _MAT : _SH devient variante")
check(NM.expected("Rock_SH", "material", _c2) == "Rock_MAT", "passe de nettoyage suit le choix _MAT")
check(NM.clean({"suffixes": {"material": "_X", "bogus": "1"}, "padding": 99})["padding"] == 6, "nomenclature bornee")
for _s in ST.SETTINGS:
    for _t in _s.used_by:
        check(registry.get_tool(_t) is not None, "parametre %s : outil inconnu %s" % (_s.key, _t))
    check(_s.section in [x[0] for x in ST.SECTIONS], "parametre %s : section inconnue" % _s.key)
check(ST.get("color_maps_role") == "srgb" and ST.get("version_padding") == 3, "defauts des parametres")
from jerem_toolbox.tools.scene import scene_setup as SS  # noqa: E402
_pre = {"groups": [{"name": "SET_grp", "children": [{"name": "PROPS_grp"}]}, {"name": "LIGHTS_grp"}]}
check(SS.expected_paths(_pre) == ["|SET_grp", "|SET_grp|PROPS_grp", "|LIGHTS_grp"], "chemins attendus")
_cmp = SS.compare(SS.expected_paths(_pre), ["|SET_grp", "|LIGHTS_grp"], ["|SET_grp", "|OLD_grp"], ["|pCube1"])
check(_cmp["missing"] == ["|SET_grp|PROPS_grp"] and _cmp["extra_roots"] == ["|OLD_grp"]
      and _cmp["root_meshes"] == ["|pCube1"], "comparaison de hierarchie %r" % _cmp)

# 4m. NON-REGRESSION v0.8.1 : reinstaller ne doit JAMAIS garder une ancienne version en memoire
import importlib.util as _ilu  # noqa: E402
_d = tempfile.mkdtemp(prefix="jtb_stale_")
for _v, _num in (("old", "0.4.0"), ("new", "9.9.9")):
    os.makedirs(os.path.join(_d, _v, "jerem_toolbox"))
    io.open(os.path.join(_d, _v, "jerem_toolbox", "__init__.py"), "w").write(
        u"import os\n__version__ = open(os.path.join(os.path.dirname(__file__), 'VERSION')).read().strip()\n")
    io.open(os.path.join(_d, _v, "jerem_toolbox", "VERSION"), "w").write(u"%s\n" % _num)
_installers = sorted(glob.glob(os.path.join(ROOT, "INSTALL_*.py")))
_want_inst = "INSTALL_JeremToolbox_%s.py" % io.open(os.path.join(ROOT, "jerem_toolbox", "VERSION")).read().strip().replace(".", "_")
check([os.path.basename(x) for x in _installers] == [_want_inst],
      "installeur : un seul fichier, nommé %s (renomme-le à chaque version : Maya garde en mémoire "
      "un installeur glissé sous le même nom) ; trouvé %r" % (_want_inst, [os.path.basename(x) for x in _installers]))
_inst_spec = _ilu.spec_from_file_location("jtb_installer", _installers[0] if _installers else os.path.join(ROOT, _want_inst))
_inst = _ilu.module_from_spec(_inst_spec)
_inst_spec.loader.exec_module(_inst)
from jerem_toolbox.core import shortcuts as _SC  # noqa: E402
_saved_mods = {n: m for n, m in sys.modules.items() if n == "jerem_toolbox" or n.startswith("jerem_toolbox.")}
_saved_path = list(sys.path)
try:
    for _how in ("installeur", "etagere", "carte"):
        for _n in list(_saved_mods):
            sys.modules.pop(_n, None)
        sys.path[:] = [os.path.join(_d, "old")] + _saved_path + [os.path.join(_d, "new")]
        import jerem_toolbox as _jt  # noqa: E402  - la 0.4 est chargee
        check(_jt.__version__ == "0.4.0", "test stale : ancienne version non chargee")
        _ns = {}
        if _how == "installeur":
            _inst._activate(os.path.join(_d, "new"))
            exec("import jerem_toolbox\nv = jerem_toolbox.__version__", _ns)
        else:
            _boot = _inst.BOOTSTRAP if _how == "etagere" else _SC.BOOTSTRAP
            exec(_boot % os.path.join(_d, "new") + "import jerem_toolbox\nv = jerem_toolbox.__version__", _ns)
        check(_ns.get("v") == "9.9.9", "REINSTALL (%s) garde l'ancienne version en memoire : %s" % (_how, _ns.get("v")))
finally:
    for _n in [n for n in list(sys.modules) if n == "jerem_toolbox" or n.startswith("jerem_toolbox.")]:
        del sys.modules[_n]
    sys.modules.update(_saved_mods)
    sys.path[:] = _saved_path
# glisser-deposer facon Maya : un ANCIEN installeur deja importe sous l'ancien nom, son dossier
# en tete du sys.path ; on depose le NOUVEAU : c'est lui qui doit s'executer.
_old_inst_dir = os.path.join(_d, "old")
io.open(os.path.join(_old_inst_dir, "INSTALL_DRAG_DROP.py"), "w").write(u"WHO = 'old'\n")
sys.path.insert(0, _old_inst_dir)
import INSTALL_DRAG_DROP  # noqa: E402,F401  - l'installeur 0.4 en memoire
_new_file = _installers[0] if _installers else ""
_new_dir, _new_name = os.path.dirname(_new_file), os.path.splitext(os.path.basename(_new_file))[0]
sys.path.insert(0, _new_dir)
try:
    _dropped = importlib.import_module(_new_name)
    check(os.path.abspath(_dropped.__file__) == os.path.abspath(_new_file),
          "glisser-deposer : Maya executerait un ANCIEN installeur (%s)" % _dropped.__file__)
finally:
    sys.modules.pop(_new_name, None)
    sys.modules.pop("INSTALL_DRAG_DROP", None)
    sys.path[:] = _saved_path
# copie PAR-DESSUS dans le meme dossier (cas de Jérémie) : meme dossier, version differente
_same_dir = os.path.join(_d, "same")
os.makedirs(os.path.join(_same_dir, "jerem_toolbox"))
io.open(os.path.join(_same_dir, "jerem_toolbox", "__init__.py"), "w").write(
    u"import os\n__version__ = open(os.path.join(os.path.dirname(__file__), 'VERSION')).read().strip()\n")
io.open(os.path.join(_same_dir, "INSTALL_DRAG_DROP.py"), "w").write(u"# installeur 0.4 oublie\n")
try:
    for _how in ("installeur", "etagere", "carte"):
        for _n in [n for n in list(sys.modules) if n == "jerem_toolbox" or n.startswith("jerem_toolbox.")]:
            del sys.modules[_n]
        io.open(os.path.join(_same_dir, "jerem_toolbox", "VERSION"), "w").write(u"0.4.0\n")
        sys.path[:] = [_same_dir] + _saved_path
        import jerem_toolbox as _jt  # noqa: E402
        check(_jt.__version__ == "0.4.0", "test meme dossier : 0.4 non chargee")
        io.open(os.path.join(_same_dir, "jerem_toolbox", "VERSION"), "w").write(u"9.9.9\n")   # copie par-dessus
        _ns = {}
        if _how == "installeur":
            _inst._activate(_same_dir)
            exec("import jerem_toolbox\nv = jerem_toolbox.__version__", _ns)
            check(not os.path.exists(os.path.join(_same_dir, "INSTALL_DRAG_DROP.py")),
                  "l'ancien installeur reste dans le dossier (il relancerait l'ancienne version)")
        else:
            _boot = _inst.BOOTSTRAP if _how == "etagere" else _SC.BOOTSTRAP
            exec(_boot % _same_dir + "import jerem_toolbox\nv = jerem_toolbox.__version__", _ns)
        check(_ns.get("v") == "9.9.9", "COPIE PAR-DESSUS (%s) garde la version en memoire : %s" % (_how, _ns.get("v")))
finally:
    for _n in [n for n in list(sys.modules) if n == "jerem_toolbox" or n.startswith("jerem_toolbox.")]:
        del sys.modules[_n]
    sys.modules.update(_saved_mods)
    sys.path[:] = _saved_path
from jerem_toolbox import launcher as _LN  # noqa: E402
check(_LN.other_installs([os.path.join(_d, "old"), os.path.join(_d, "new")], os.path.join(_d, "new"))
      == [os.path.abspath(os.path.join(_d, "old"))], "detection des autres installations")

# 4n. Labo (v0.9)
from jerem_toolbox.tools.labo import labo as LB  # noqa: E402
check(LB.describe(u'# -*- coding: utf-8 -*-\n"""\nCam Overscan - duplique la camera.\n\nQuand : ...\n"""\nx=1', "nb_cam.py")
      == (u"Cam Overscan", u"duplique la camera.\n\nQuand : ..."), "labo : docstring %r" % (LB.describe(
          u'"""\nCam Overscan - duplique la camera.\n"""', "a.py"),))
check(LB.describe(u"// Nettoie les layers\n// vides\nproc x(){}", "clean_layers.mel")
      == (u"clean layers", u"Nettoie les layers\nvides"), "labo : commentaires MEL")
check(LB.describe(u"import maya.cmds\n", "mon_outil.py") == (u"mon outil", u""), "labo : sans description")
check(LB.safe_filename(u"Cam Overscan !") == u"Cam_Overscan.py", "labo : nom de fichier")
check(LB.unwrap(u"Copie ce fichier dans\nton dossier.\nQuand : ici") == u"Copie ce fichier dans ton dossier.\nQuand : ici",
      "labo : lignes recollees %r" % LB.unwrap(u"Copie ce fichier dans\nton dossier.\nQuand : ici"))
check(os.path.isfile(os.path.join(ROOT, "labo", "exemple_labo.py")), "labo : exemple livre")
_lab_py = [f for f in os.listdir(os.path.join(ROOT, "labo")) if f.endswith((".py", ".mel"))]
check(sorted(_lab_py) == ["brume_3d_osl.py", "exemple_labo.py", "grunge_couches.py", "grunge_perf.py"],
      "labo/ du depot : seuls les exemples sont versionnes (depot public) %r" % _lab_py)

# 4o. Assign+ (v0.10) : logique pure du moteur d'assignation
from jerem_toolbox.core import shading as SH  # noqa: E402
check(SH.is_surface_classification(["shader/surface:drawdb/shader/surface/aiStandardSurface"]), "surface : aiStandardSurface")
check(SH.is_surface_classification(["shader/surface"]), "surface : lambert")
check(not SH.is_surface_classification(["light/general:drawdb/light/aiSkyDomeLight"]), "dome refuse")
check(not SH.is_surface_classification(["texture/2d"]), "texture refusee comme shader")
check(SH.split_components(["|a", "|a.f[2:4]", "|b"]) == {"|a": ["|a.f[2:4]"], "|b": []}, "composants")
for _paths, _want in ((["/t/Rock_BaseColor.1001.png", "/t/Rock_Roughness.1001.png"], "Rock"),
                      (["/t/Wall_D.png", "/t/Wall_N.png", "/t/Wall_R.png"], "Wall"),
                      (["/t/HDRI2_albedo.jpg"], "HDRI2"), ([], "Texture")):
    check(SH.material_name_from_textures(_paths) == _want, "nom depuis textures %r -> %r" % (
        _paths, SH.material_name_from_textures(_paths)))
check(SH.texture_kind("/t/Wall_Normal.png") == "normal" and SH.texture_kind("/t/Wall_BaseColor.png") == "basecolor",
      "type de texture")

# 4p. NON-REGRESSION v0.10.1 : Assign+ doit assigner COÛTE QUE COÛTE (cas réel de Jérémie :
#     « cannot make assignment to 'HDRI2_SG' shader » = warning SANS erreur, SG hors renderPartition)
class _FakeCmds(object):
    def __init__(self, sg_in_partition=True, sg_referenced=False, shape_broken=False):
        self.members = {}
        self.partition = {"HDRI2_SG": sg_in_partition}
        self.referenced = {"HDRI2_SG": sg_referenced}
        self.shape_broken = shape_broken
        self.warnings = []
        self.created = []

    def nodeType(self, n):
        return {"HDRI2_SG": "shadingEngine", "HDRI2": "aiStandardSurface"}.get(n.split(".")[0], "mesh")

    def listRelatives(self, *a, **k):
        return []

    def listConnections(self, plug, **k):
        if k.get("connections") and self.shape_broken and "Shape" in plug:
            return [plug + ".instObjGroups[0]", "HDRI2_SG.dagSetMembers[0]"]   # connexion emmêlée
        if plug.endswith(".surfaceShader"):
            return ["HDRI2.outColor"] if k.get("plugs") else ["HDRI2"]
        if plug.endswith(".partition"):
            return ["renderPartition"] if self.partition.get(plug.split(".")[0]) else []
        return []

    def getClassification(self, t):
        return ["shader/surface"]

    def sets(self, *a, **k):
        if k.get("isMember"):
            return all(i in self.members.get(k["isMember"], set()) for i in a[0])
        if k.get("empty"):
            name = k.get("name", "newSG")
            self.created.append(name)
            self.partition[name] = True
            return name
        sg = k["forceElement"]
        items = a[0] if isinstance(a[0], list) else [a[0]]
        if not self.partition.get(sg, True) or (self.shape_broken and sg != "initialShadingGroup"
                                                and not getattr(self, "repaired", False)):
            self.warnings.append("cannot make assignment to '%s' shader" % sg)
            return None                                   # warning, AUCUNE erreur (comme Maya)
        for m in self.members.values():
            m.difference_update(items)
        self.members.setdefault(sg, set()).update(items)

    def referenceQuery(self, n, **k):
        return self.referenced.get(n, False)

    def lockNode(self, *a, **k):
        return [False]

    def setAttr(self, *a, **k):
        pass

    def disconnectAttr(self, *a):
        self.repaired = True

    def partition_(self, sg, add=None):
        self.partition[sg] = True

    def attributeQuery(self, attr, node=None, exists=False):
        return attr == "surfaceShader"

    def connectAttr(self, *a, **k):
        pass

    def duplicate(self, *a, **k):
        return None


def _run_escalade(**kw):
    import types
    fake = _FakeCmds(**kw)
    mod = types.ModuleType("maya.cmds")
    for _a in dir(fake):
        if not _a.startswith("__"):
            setattr(mod, _a, getattr(fake, _a))
    mod.partition = fake.partition_
    _maya = sys.modules.get("maya")
    _old = sys.modules.get("maya.cmds")
    sys.modules["maya.cmds"] = mod
    if _maya is not None:
        _old_attr = getattr(_maya, "cmds", None)
        _maya.cmds = mod
    try:
        _rep = []
        _res = SH.force_assign(["|Choco_mesh2Shape", "|Choco_mesh5Shape"], "HDRI2_SG", True, _rep, rebuild=False)
    finally:
        sys.modules["maya.cmds"] = _old
        if _maya is not None:
            _maya.cmds = _old_attr
    return _res, _rep, fake


(_ok, _fx, _fail), _rep, _fk = _run_escalade(sg_in_partition=False)
check(not _fail and _ok + _fx == 2 and _fk.partition["HDRI2_SG"],
      "ASSIGN+ SG hors renderPartition : doit réparer le SG et assigner (%r %r)" % ((_ok, _fx, _fail), _rep))
(_ok, _fx, _fail), _rep, _fk = _run_escalade(sg_in_partition=False, sg_referenced=True)
check(not _fail and _ok + _fx == 2 and _fk.created,
      "ASSIGN+ SG référencé et cassé : doit contourner par un nouveau SG (%r %r)" % ((_ok, _fx, _fail), _rep))
(_ok, _fx, _fail), _rep, _fk = _run_escalade(shape_broken=True)
check(not _fail and _ok + _fx == 2, "ASSIGN+ mesh emmêlé : doit réparer le mesh et assigner (%r)" % (_rep,))
(_ok, _fx, _fail), _rep, _fk = _run_escalade()
check(_ok == 2 and not _fx and not _fail, "ASSIGN+ cas normal : assigné du premier coup")

# 4q. Pluie en calques (v0.11)
from jerem_toolbox.tools.shading import wetness as WT  # noqa: E402
_L = WT.normalize_layer({"type": "bogus", "mode": "x", "opacity": 3})
check(_L["type"] == "noise" and _L["mode"] == "add" and _L["opacity"] == 1.0, "calque normalise %r" % _L)
check(WT.normalize_layer({"type": "texture"})["projection"] == "triplanar", "calque texture : triplanaire par defaut")
_e = WT.edge_to_range(0.5, 0.2)
check(abs(_e[0] - 0.4) < 1e-9 and abs(_e[1] - 0.6) < 1e-9, "contour : seuil + falloff -> bas / haut")
_t, _f = WT.range_to_edge(0.4, 0.6)
check(abs(_t - 0.5) < 1e-9 and abs(_f - 0.2) < 1e-9, "contour : bas / haut -> seuil + falloff")
check(WT.normalize_layer({"bias": 5})["bias"] == 0.99, "forme du contour bornee")
# v0.12.1 (fatal errors) : régler une valeur ne doit JAMAIS reconstruire les noeuds (IPR)
_a = [{"type": "texture", "path": "a.png", "scale": 1.0}, {"type": "noise", "mode": "multiply"}]
_b = [dict(_a[0], scale=7.0, path="b.png", opacity=0.2, stretch_x=3.0), dict(_a[1], low=0.1, high=0.9, bias=0.8)]
# v0.13.1 : identite stable par calque (uid) ; un nom de noeud supprime n'est JAMAIS reutilise
_cnt = [0]


def _uid(taken):
    _cnt[0] += 1
    return "u%06d" % _cnt[0]


_p1, _k1 = WT.plan_layers([], _a, _uid)
check([l["uid"] for l in _p1] == ["u000001", "u000002"], "calques neufs : uid neufs")
_p2, _k2 = WT.plan_layers(_p1, [dict(_p1[0], scale=7.0, path="b.png", opacity=0.2), dict(_p1[1], low=0.1)], _uid)
check([l["uid"] for l in _p2] == ["u000001", "u000002"], "regler echelle / opacite / chemin = memes noeuds (SUR PLACE)")
_p3, _ = WT.plan_layers(_p1, [_p1[1], _p1[0]], _uid)
check([l["uid"] for l in _p3] == ["u000002", "u000001"], "reordonner = memes noeuds, juste rebranches")
_p4, _ = WT.plan_layers(_p1, [_p1[0], dict(_p1[1], mode="add")], _uid)
check(_p4[0]["uid"] == "u000001" and _p4[1]["uid"] not in ("u000001", "u000002"),
      "changer de mode = noeuds NEUFS sous un nom neuf (jamais l'ancien)")
_p5, _ = WT.plan_layers(_p1, [_p1[0], _p1[1], dict(_p1[0])], _uid)
check(len({l["uid"] for l in _p5}) == 3, "dupliquer un calque = uid neuf pour la copie")
_p6, _ = WT.plan_layers([{"type": "noise"}], [{"type": "noise"}], _uid)
check(_p6[0]["uid"].startswith("u"), "scene d'avant 0.13.1 (sans uid) : uid neuf, anciens noeuds L00_ supprimes")
check(WT.node_uid("JTB_Wet_Lu1a2b3c_file") == "u1a2b3c" and WT.node_uid("JTB_Wet_L00_file") == "00", "uid lu dans un nom")
# _set n'ecrit que si la valeur change (sinon l'IPR recharge les textures a chaque slider)
check(WT.same_value(0.6000000238418579, (0.6,)), "float32 arrondi = meme valeur")
check(not WT.same_value(0.5, (0.6,)), "valeur differente")
check(WT.same_value("a.png", ("a.png",)) and not WT.same_value("a.png", ("b.png",)), "chemin de texture")
check(WT.same_value([(1.0, 1.0, 1.0)], (1, 1, 1)) and not WT.same_value([(1.0, 0.5, 1.0)], (1, 1, 1)), "double3")
check(not WT.same_value(None, ("",)), "attribut vide : on ecrit")
_lay = lambda mode, o=1.0, on=True: {"type": "noise", "mode": mode, "opacity": o, "enabled": on}  # noqa: E731
check(abs(WT.combine(0.3, [0.5], [_lay("add")]) - 0.8) < 1e-9, "calque : ajouter")
check(abs(WT.combine(0.3, [0.5], [_lay("subtract")]) - 0.0) < 1e-9, "calque : soustraire borne a 0")
check(abs(WT.combine(0.8, [0.5], [_lay("multiply", 0.5)]) - 0.6) < 1e-9, "calque : multiplier avec opacite")
check(abs(WT.combine(0.5, [0.5], [_lay("screen")]) - 0.75) < 1e-9, "calque : ecran")
check(abs(WT.combine(0.9, [0.9], [_lay("add")]) - 1.0) < 1e-9, "calque : borne a 1")
check(abs(WT.combine(0.3, [1.0] * 12, [_lay("add", 0.05)] * 12) - 0.9) < 1e-9, "calque : illimites (12)")
check(abs(WT.combine(0.3, [0.5], [_lay("add", 1.0, False)]) - 0.3) < 1e-9, "calque desactive ignore")
for _pn, _pv in WT.PRESETS.items():
    for _l in _pv.get("layers", []):
        check(WT.normalize_layer(_l)["type"] == _l["type"], "preset %s : calque invalide" % _pn)

# 4q-bis. Aperçu du masque (v0.12.2) : petit graphe Maya simulé
class _Graph(object):
    """Graphe minimal : connexions dst -> src, attributs dynamiques."""
    def __init__(self):
        self.con = {"W.outColor>SG1.surfaceShader": 1, "W.outColor>SG2.aiSurfaceShader": 1,
                    "L.outColor>SG2.surfaceShader": 1}
        self.dyn = {}
        self.nodes = {"W", "SG1", "SG2", "L", "JTB_Wet_mask"}

    def _src(self, plug):
        return [k.split(">")[0] for k in self.con if k.split(">")[1] == plug]

    def ls(self, *a, **k):
        if k.get("type") == "shadingEngine":
            return ["SG1", "SG2"]
        return []

    def listHistory(self, n, **k):
        return sorted(set(k_.split(">")[1].split(".")[0] for k_ in self.con if k_.startswith(n + ".")))

    def listConnections(self, plug, **k):
        src = self._src(plug)
        if not k.get("plugs"):
            src = [x.split(".")[0] for x in src]
        return src or None

    def attributeQuery(self, a, node=None, exists=True):
        return a in ("surfaceShader", "aiSurfaceShader") or (node, a) in self.dyn

    def objExists(self, n):
        return n.split(".")[0] in self.nodes

    def connectAttr(self, src, dst, force=False):
        for k in [k for k in self.con if k.split(">")[1] == dst]:
            del self.con[k]
        self.con[src + ">" + dst] = 1

    def disconnectAttr(self, src, dst):
        self.con.pop(src + ">" + dst, None)

    def shadingNode(self, t, asShader=True, name=None):
        self.nodes.add(name)
        return name

    def addAttr(self, n, longName=None, **k):
        self.dyn[(n, longName)] = ""

    def setAttr(self, plug, *v, **k):
        n, a = plug.split(".", 1)
        if (n, a) in self.dyn:
            self.dyn[(n, a)] = v[0]

    def getAttr(self, plug):
        return self.dyn.get(tuple(plug.split(".", 1)), "")

    def deleteAttr(self, plug):
        self.dyn.pop(tuple(plug.split(".", 1)), None)

    def delete(self, n):
        self.nodes.discard(n)
        for k in [k for k in self.con if k.startswith(n + ".") or (">" + n + ".") in k]:
            del self.con[k]

    def select(self, *a, **k):
        pass

    def undoInfo(self, *a, **k):
        pass


from jerem_toolbox.core import maya_utils as _MU  # noqa: E402
_g = _Graph()
_patch = {"cmds": _g, "refresh_leak_sources": lambda: None, "wet_shaders": lambda: ["W"],
          "info": lambda *a, **k: None, "warn": lambda *a, **k: None, "_tag": lambda *a: None}
_saved = {k: getattr(WT, k) for k in _patch}
_saved_mu = _MU.cmds
try:
    for _k, _v in _patch.items():
        setattr(WT, _k, _v)
    _MU.cmds = _g
    _orig = dict(_g.con)
    _n = WT.preview_mask("final")
    check(_n == 2, "apercu : 2 SG trouves (dont celui branche par aiSurfaceShader) : %r" % _n)
    check("JTB_Wet_preview.outColor>SG1.surfaceShader" in _g.con, "apercu : SG1 montre le masque")
    check("JTB_Wet_preview.outColor>SG2.aiSurfaceShader" in _g.con,
          "apercu : aiSurfaceShader (prioritaire pour Arnold) bascule aussi")
    WT.preview_mask("puddles")                          # changer d'etape garde les originaux
    check(WT.preview_mask(None) == 2 and _g.con == _orig, "retour aux shaders : branchements d'origine %r" % _g.con)
    check("JTB_Wet_preview" not in _g.nodes, "retour aux shaders : noeud d'apercu supprime")
finally:
    for _k, _v in _saved.items():
        setattr(WT, _k, _v)
    _MU.cmds = _saved_mu

# NON-REGRESSION 0.12.3 : un calque neuf a la meme force qu'en 0.11.1 (sinon masque terne)
check(WT.normalize_layer({"type": "noise"})["opacity"] == 1.0, "calque neuf : opacite 1 (comme 0.11.1)")
check([WT.normalize_layer({"type": t})[k] for t, k in (("height", "low"), ("height", "high"), ("height", "invert"))]
      == [0.0, 100.0, False], "calque hauteur : defauts 0.11.1")
check((WT.normalize_layer({"type": "noise"})["low"], WT.normalize_layer({"type": "noise"})["high"]) == (0.0, 1.0),
      "calque bruit : plage complete 0-1 (comme 0.11.1)")

# v0.13 : repère de la pluie (monde / objet) et calque Occlusion
check(not WT.space_plan("world")["local"] and WT.space_plan("world")["position"] == "P", "repere monde : P du monde")
_po = WT.space_plan("object")
check(_po["local"] and _po["position"] == "P" and _po["coordSpace"] == "world",
      "repere objet (0.13.2) : P monde - ancre ; JAMAIS Po (sinon l'echelle / la rotation de l'objet deforment la pluie)")
check(WT.leak_anchor([-1, 10, -3, 1, 50, 5], 1.0) == (0.0, 10, 1.0), "ancre : bas-centre de la boite")
check(WT.leak_anchor([0, 1, 0, 2, 3, 2], 100.0) == (100.0, 100.0, 100.0), "ancre : metres -> cm")
check(WT.space_plan("bogus") == WT.space_plan(WT.DEFAULT_SPACE), "repere inconnu = defaut")
check(WT.DEFAULT_SPACE == "world", "defaut : monde (la pluie tombe du ciel, meme sur un asset Z-up)")
check(WT.leak_top_world([0, -10, 0, 1, 190, 1], 1.0) == (190, 200), "coulures monde : sommet / hauteur de la boite")
check(WT.leak_top_world([0, 0, 0, 1, 2, 1], 100.0) == (200.0, 200.0), "coulures monde : metres -> cm")
_ao = WT.normalize_layer({"type": "ao"})
check(_ao["type"] == "ao" and _ao["distance"] == 50.0 and _ao["spread"] == 0.8, "calque AO : defauts %r" % _ao)
check(WT.layer_signature(_ao) == WT.layer_signature(dict(_ao, distance=5.0, spread=0.2, samples=6)),
      "calque AO : distance / etalement / echantillons = reglage SUR PLACE")
_menu = [(k, e) for _t, k, e in WT.LAYER_MENU if k == "ao"]
check(len(_menu) == 2 and {e["mode"] for _k, e in _menu} == {"add", "multiply"},
      "menu + Calque : AO creux mouilles (ajout) et abri au sec (multiplier)")
check(all(k in dict(WT.LAYER_TYPES) for _t, k, _e in WT.LAYER_MENU), "menu + Calque : types connus")

# v0.13.1 : set_layers sur une scene simulee (cause des fatal errors en ajoutant des textures)
import fnmatch  # noqa: E402


class _Scene(object):
    OUTS = {"aiUserDataFloat": ("outValue",), "aiNoise": ("P",)}

    def __init__(self):
        self.nodes = {"JTB_Wet_amount": {"t": "multiplyDivide", "a": {}},
                      "JTB_Wet_mask": {"t": "clamp", "a": {"jtbLayers": "[]", "jtbWetRole": "mask"}}}
        self.con = {"JTB_Wet_mask.inputR": "JTB_Wet_amount.outputX"}
        self.created, self.deleted, self.writes = [], [], {}

    def objExists(self, n):
        return n.split(".")[0] in self.nodes

    def ls(self, *pats, **k):
        if k.get("selection"):
            return []
        names = sorted(self.nodes)
        if pats:
            names = [n for n in names if any(fnmatch.fnmatchcase(n, p) for p in pats)]
        if k.get("type"):
            ty = k["type"] if isinstance(k["type"], (list, tuple)) else [k["type"]]
            names = [n for n in names if self.nodes[n]["t"] in ty]
        return names

    def shadingNode(self, t, name=None, **k):
        assert name not in self.nodes, "nom deja pris : " + name
        self.nodes[name] = {"t": t, "a": {k_: None for k_ in self.OUTS.get(t, ())}}
        self.created.append(name)
        return name

    def attributeQuery(self, attr, node=None, exists=False, listEnum=False):
        if listEnum:
            raise RuntimeError("enum")
        return attr in self.nodes.get(node, {"a": {}})["a"]

    def addAttr(self, node, longName=None, **k):
        self.nodes[node]["a"][longName] = None

    def getAttr(self, plug):
        n, a = plug.split(".", 1)
        if n not in self.nodes:
            raise ValueError("No object matches name: " + plug)      # comme Maya
        if a not in self.nodes[n]["a"]:
            raise RuntimeError("pas de valeur")
        return self.nodes[n]["a"][a]

    def setAttr(self, plug, *v, **k):
        n, a = plug.split(".", 1)
        if n not in self.nodes:
            raise RuntimeError("noeud absent " + n)
        self.nodes[n]["a"][a] = v[0] if len(v) == 1 else [tuple(v)]
        self.writes[plug] = self.writes.get(plug, 0) + 1

    def connectAttr(self, src, dst, force=False):
        assert self.objExists(src) and self.objExists(dst), (src, dst)
        self.con[dst] = src

    def disconnectAttr(self, src, dst):
        self.con.pop(dst, None)

    def listConnections(self, plug, source=True, destination=True, plugs=False, **k):
        res = []
        if source and plug in self.con:
            res.append(self.con[plug])
        if destination:
            res += [d for d, s_ in self.con.items() if s_ == plug]
        if not plugs:
            res = [r.split(".")[0] for r in res]
        return res or None

    def delete(self, nodes):
        for n in nodes if isinstance(nodes, list) else [nodes]:
            self.nodes.pop(n, None)
            self.deleted.append(n)
            for d in [d for d, s_ in self.con.items() if d.startswith(n + ".") or s_.startswith(n + ".")]:
                del self.con[d]

    def allNodeTypes(self):
        return ["aiTriplanar"]

    def select(self, *a, **k):
        pass

    def undoInfo(self, *a, **k):
        pass

    def step(self, layers):
        self.created, self.deleted = [], []
        WT.set_layers(layers)
        return list(self.created), list(self.deleted)


_sc = _Scene()
_saved = WT.cmds, _MU.cmds
_gone = set()
try:
    WT.cmds = _MU.cmds = _sc
    _tex_writes = lambda: sum(c for p_, c in _sc.writes.items() if p_.endswith("fileTextureName"))  # noqa: E731
    L = [WT.normalize_layer({"type": "noise", "name": "A"})]
    _c, _d = _sc.step(L)
    _A = L[0]["uid"]
    check(_A and _sc.con["JTB_Wet_mask.inputR"] == WT.layer_prefix(_A) + "clamp.outputR",
          "calque 1 branche sur la sortie (%r)" % _sc.con.get("JTB_Wet_mask.inputR"))
    L.append(WT.normalize_layer({"type": "texture", "path": "pluie.png", "name": "T"}))
    _c, _d = _sc.step(L)
    _T = L[1]["uid"]
    check(not _d, "AJOUTER une texture ne supprime AUCUN noeud (cause des fatal errors) : %r" % _d)
    check(_c and all(WT.layer_prefix(_T) in n for n in _c), "ajouter : seuls les noeuds du nouveau calque sont crees")
    check(_sc.con["JTB_Wet_mask.inputR"] == WT.layer_prefix(_T) + "clamp.outputR"
          and _sc.con[WT.layer_prefix(_T) + "blend.input1D[0]"] == WT.layer_prefix(_A) + "clamp.outputR",
          "ajouter : base -> A -> T -> sortie")
    _w = _tex_writes()
    L[0]["opacity"] = 0.3
    _c, _d = _sc.step(L)
    check(not _c and not _d, "regler une opacite : rien de cree ni supprime")
    check(_tex_writes() == _w, "regler un AUTRE calque ne reecrit pas le chemin de la texture (pas de rechargement)")
    check(_sc.nodes[WT.layer_prefix(_A) + "weight"]["a"]["input2X"] == 0.3, "opacite appliquee sur place")
    L.reverse()
    _c, _d = _sc.step(L)
    check(not _c and not _d, "reordonner : rien de cree ni supprime, juste rebranche")
    check(_sc.con["JTB_Wet_mask.inputR"] == WT.layer_prefix(_A) + "clamp.outputR"
          and _sc.con[WT.layer_prefix(_A) + "blend.input1D[0]"] == WT.layer_prefix(_T) + "clamp.outputR"
          and _sc.con[WT.layer_prefix(_T) + "blend.input1D[0]"] == "JTB_Wet_amount.outputX",
          "reordonner : base -> T -> A -> sortie")
    L[1]["mode"] = "multiply"
    _c, _d = _sc.step(L)
    _gone.update(_d)
    check(_d and all(WT.layer_prefix(_A) in n for n in _d) and L[1]["uid"] != _A,
          "changer de mode : anciens noeuds de A supprimes, A recree sous un nom NEUF")
    check(not (set(_c) & _gone), "aucun nom de noeud supprime n'est reutilise")
    check(not any(_sc.con[k_].split(".")[0] in _gone for k_ in _sc.con), "plus rien ne lit un noeud supprime")
    del L[0]
    _c, _d = _sc.step(L)
    check(not _c and _d and all(WT.layer_prefix(_T) in n for n in _d), "retirer : seuls les noeuds de ce calque partent")
    check(_sc.con["JTB_Wet_mask.inputR"] == WT.layer_prefix(L[0]["uid"]) + "clamp.outputR"
          and _sc.con[WT.layer_prefix(L[0]["uid"]) + "blend.input1X"] == "JTB_Wet_amount.outputX",
          "retirer : base -> A -> sortie")
    L[0]["enabled"] = False
    _c, _d = _sc.step(L)
    check(not _c and not _d and _sc.con["JTB_Wet_mask.inputR"] == "JTB_Wet_amount.outputX",
          "desactiver : sortie = base, rien de supprime")
finally:
    WT.cmds, _MU.cmds = _saved

# v0.13.3 : orientation d'un batiment autour de la verticale (pour que ses etirements le suivent)
import math  # noqa: E402


def _yaw_m(deg, lie=False):
    """Matrice monde (xform -m) d'un objet tourne de deg autour de Y ; lie = couche (Z-up, X a -90)."""
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    if lie:   # axe X local = ciel ; axe Z local = horizontal
        return [0, 1, 0, 0, -s_, 0, c, 0, c, 0, s_, 0, 0, 0, 0, 1]
    return [c, 0, -s_, 0, 0, 1, 0, 0, s_, 0, c, 0, 0, 0, 0, 1]


def _close(a, b):
    return all(abs(x - y) < 1e-6 for x, y in zip(a, b))


check(_close(WT.yaw_cs(_yaw_m(0)), (1, 0)), "batiment non tourne : identite")
_c90 = WT.yaw_cs(_yaw_m(90))
check(_close(_c90, (0, -1)), "batiment tourne de 90 : %r" % (_c90,))
# un point sur l'axe X local du batiment tourne doit retomber sur x' (meme rendu que non tourne)
_px, _pz = _yaw_m(90)[0] * 5, _yaw_m(90)[2] * 5
check(_close((_c90[0] * _px + _c90[1] * _pz, _c90[0] * _pz - _c90[1] * _px), (5, 0)),
      "tourne de 90 : son axe X local redevient x' (les etirements suivent le batiment)")
check(abs(math.hypot(*WT.yaw_cs(_yaw_m(37, lie=True))) - 1) < 1e-6, "asset couche (X vers le ciel) : repli sur son axe Z")
check(_close(WT.yaw_cs([0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1]), (1, 0)), "matrice degeneree : identite")

# v0.13.2 : bascule Monde <-> Objet sur la scene simulee
_sc = _Scene()
_sc.nodes.update({"JTB_Wet_position": {"t": "aiStateVector", "a": {"outValue": None, "outValueY": None}},
                  "JTB_Wet_blotchNoise": {"t": "aiNoise", "a": {"P": None}},
                  "JTB_Wet_leakDist": {"t": "plusMinusAverage", "a": {}}})
_sc.con["JTB_Wet_leakDist.input1D[1]"] = "JTB_Wet_position.outValueY"
_saved = WT.cmds, _MU.cmds
try:
    WT.cmds = _MU.cmds = _sc
    WT.set_space("object")
    check(_sc.con.get("JTB_Wet_blotchNoise.P") == "JTB_Wet_rotPos.output",
          "objet : le bruit lit (P - ancre) tourne comme le batiment")
    check(_sc.con.get("JTB_Wet_rotA.input2Z") == "JTB_Wet_yawSin.outValue"
          and _sc.con.get("JTB_Wet_rotPos.input1Y") == "JTB_Wet_localPos.output3Dy",
          "objet : rotation autour de la verticale seulement (Y = hauteur du monde)")
    check(_sc.con.get("JTB_Wet_leakDist.input1D[1]") == "JTB_Wet_localPos.output3Dy", "objet : les coulures lisent la hauteur locale")
    check(_sc.con.get("JTB_Wet_localPos.input3D[0]") == "JTB_Wet_position.outValue"
          and _sc.con.get("JTB_Wet_localPos.input3D[1].input3Dy") == "JTB_Wet_pivotY.outValue",
          "objet : P du monde - ancre (user data par shape)")
    WT.set_space("world")
    check("JTB_Wet_blotchNoise.P" not in _sc.con, "monde : le bruit ne lit plus l'ancre")
    check(_sc.con.get("JTB_Wet_leakDist.input1D[1]") == "JTB_Wet_position.outValueY", "monde : coulures en Y monde")
finally:
    WT.cmds, _MU.cmds = _saved

# 4r. Maps packées ORM / ARM / AORM (v0.11) : une définition, tous les outils
from jerem_toolbox.core import texmaps as TXM  # noqa: E402
for _f, _want in (("Rock_ORM.png", {"G": "roughness", "B": "metalness"}),
                  ("Rock_arm.1001.exr", {"G": "roughness", "B": "metalness"}),
                  ("wall_AORM_4k.tif", {"G": "roughness", "B": "metalness"}),
                  ("x_RMA.png", {"R": "roughness", "G": "metalness"}),
                  ("x_mra.png", {"R": "metalness", "G": "roughness"}),
                  ("helmet_metallicRoughness.png", {"G": "roughness", "B": "metalness"}),
                  ("Rock_Roughness.png", None), ("Charm_BaseColor.png", None), ("Farm_D.png", None)):
    check(TXM.packed_layout(_f) == _want, "map packee %s -> %r" % (_f, TXM.packed_layout(_f)))
from jerem_toolbox.tools.shading import texture_builder as TBX  # noqa: E402
check(TBX.detect_type_and_material("Rock_ORM")[:2] == ("packed", "Rock"), "Texture Builder : ORM %r" % (
    TBX.detect_type_and_material("Rock_ORM"),))
check(TBX.detect_type_and_material("Wall_AORM")[0] == "packed", "Texture Builder : AORM")
check(UA.map_type("Rock_arm.1001") == "packed" and UA.map_type("Rock_BaseColor.1001") == "basecolor", "UDIM : ARM")
check(SH.texture_kind("/t/Wall_ORM.png") == "packed", "Assign+ : ORM")

# 4s. Quick Sets (v0.12)
from jerem_toolbox.tools.scene import quick_sets as QS  # noqa: E402
check(QS.guess_name(["|SET_grp|Facade_A_mesh", "|SET_grp|Facade_B_mesh"]) == "Facade", "set : nom commun %r" % (
    QS.guess_name(["|SET_grp|Facade_A_mesh", "|SET_grp|Facade_B_mesh"]),))
check(QS.guess_name(["|Building_mesh.f[0:12]"]) == "Building_faces", "set : faces %r" % QS.guess_name(["|Building_mesh.f[0:12]"]))
check(QS.guess_name(["|Lamp_01_grp", "|Lamp_02_grp"]) == "Lamp", "set : numeros retires")
check(QS.guess_name([]) == "Set", "set : selection vide")
check(QS.next_color([QS.PALETTE[0]]) == QS.PALETTE[1] and QS.next_color([]) == QS.PALETTE[0], "set : couleur suivante")
check(QS.short("ns:Vitres_set") == "Vitres", "set : libelle")

# 4z. Studio hors ligne (v0.14) : la toolbox n'ouvre JAMAIS de navigateur ni d'URL
_net = []
for _dp, _dn, _fn in os.walk(os.path.join(ROOT, "jerem_toolbox")):
    for _f in _fn:
        if _f.endswith(".py"):
            _txt = io.open(os.path.join(_dp, _f), encoding="utf-8").read()
            for _bad in ("import webbrowser", "webbrowser.open", "QDesktopServices", "openUrl(", "showHelp(",
                         "urlopen(", "urllib.request", "import requests"):
                if _bad in _txt:
                    _net.append("%s : %s" % (_f, _bad))
check(not _net, "studio hors ligne : ouverture de navigateur / reseau interdite %r" % _net)

# 5. depot public : aucun chemin studio / donnee perso
import re  # noqa: E402
FORBIDDEN = re.compile(r"(/s/prods|[A-Z]:[\\/]+VFXBOX|vfxbox/tmp|Dams_joe|sgtk|@gmail\.com)", re.I)
# Noms de prod : liste LOCALE, jamais publiée (dev/mots_interdits_local.txt, un mot par ligne, ignoré par git)
_LOCAL = os.path.join(ROOT, "dev", "mots_interdits_local.txt")
if os.path.isfile(_LOCAL):
    _mots = [l.strip() for l in io.open(_LOCAL, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if _mots:
        FORBIDDEN = re.compile(FORBIDDEN.pattern[:-1] + "|" + "|".join(re.escape(m) for m in _mots) + ")", re.I)
for root, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in (".git", "screenshots", "__pycache__")]
    for f in files:
        if not f.endswith((".py", ".json", ".md", ".html", ".txt", ".ma")) or f in ("JOURNAL.md", "AMELIORATIONS.md"):
            continue
        path = os.path.join(root, f)
        if os.path.abspath(path) in (os.path.abspath(__file__), os.path.abspath(_LOCAL)):
            continue
        for n, line in enumerate(io.open(path, encoding="utf-8", errors="replace"), 1):
            if FORBIDDEN.search(line):
                errors.append("chemin studio / donnee perso : %s:%d" % (os.path.relpath(path, ROOT), n))

# 6. doc a jour (sinon : python dev/gen_docs.py)
import gen_docs  # noqa: E402
with io.open(os.path.join(ROOT, "docs", "TOOLS.md"), encoding="utf-8") as fh:
    check(fh.read() == gen_docs.markdown(), "docs/TOOLS.md n'est pas a jour : python dev/gen_docs.py")

# 6 bis. Brick Wall (v0.18) : appareillages, coupes, géométrie fermée, Houdini, étagère
try:
    from collections import Counter as _Counter
    from jerem_toolbox.tools.modeling import brick_wall as _bw
    for _pat, _t in _bw.PATTERNS:
        for _r in range(4):
            _p = _bw.clip_pieces(_bw.row_pieces(_pat, _r, 300.0, 22, 10.5, 1.0, min_piece=0.0), 0.0, 300.0, 22)
            check(abs(_p[0][0]) < 1e-9 and abs(_p[-1][1] - 300) < 1e-9, "briques %s : rang %d couvre le mur" % (_pat, _r))
            check(all(b[0] >= a[1] - 1e-9 for a, b in zip(_p, _p[1:])), "briques %s : pas de chevauchement" % _pat)
            check(all(q[1] - q[0] >= 0.22 * 22 - 1e-9 for q in _p), "briques %s : pas d'éclat au bord" % _pat)
    _n, _pitch = _bw.courses(250, 5.5, 1.0)
    check(abs(_n * _pitch - 1.0 - 250) < 1e-6, "briques : les rangs tombent juste en hauteur")
    for _ch in (False, True):
        _E = _Counter()
        for _f in _bw.template(_ch):
            for _a, _b in zip(_f, _f[1:] + _f[:1]):
                _E[(_a, _b)] += 1
        check(all(_E[(_b, _a)] == 1 and _v == 1 for (_a, _b), _v in _E.items()),
              "briques : maillage %s fermé et orienté" % ("chanfreiné" if _ch else "simple"))
    _q = _bw.quat_from_matrix(_bw.euler_matrix(0, 90, 0))
    check(abs(_q[1] - 0.7071) < 1e-3 and abs(_q[3] - 0.7071) < 1e-3, "briques : quaternion Houdini")
    _wall = _bw.panel_from_box((-200, 0, -15), (200, 250, 15), [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
    check(_wall["thickness"] == 30 and _wall["N"] == (0.0, 0.0, 1.0), "briques : boîte -> mur (épaisseur Z)")
    _b1, _sl = _bw.generate([_wall], {"seed": 3})
    _b2, _sl2 = _bw.generate([_wall], {"seed": 3})
    check(len(_b1) > 1000 and [x["P"] for x in _b1] == [x["P"] for x in _b2], "briques : même tirage = même mur")
    check(all(abs(x["P"][2]) <= 15.01 for x in _b1), "briques : rien ne dépasse du mur")
    _gable = _bw.panel_from_points([(0, 0, 0), (400, 0, 0), (400, 100, 0), (200, 250, 0), (0, 100, 0)])
    _bg, _s = _bw.generate([_gable], {"seed": 1})
    check(all(_bw.point_in_poly(x["P"][0], x["P"][1], _gable["poly"]) for x in _bg), "briques : pignon suivi")
    _js = _bw.houdini_points(_b1[:3], 0.01)
    check(len(_js["bricks"]) == 3 and len(_js["bricks"][0]["orient"]) == 4, "briques : export Houdini")
    _est = _bw.estimate([_wall], {})
    check(abs(_est - len(_b1)) < 0.15 * len(_b1), "briques : estimation proche du réel (%d / %d)" % (_est, len(_b1)))
    _huge = _bw.panel_from_box((-20000, 0, -15), (20000, 2500, 15), [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
    check(_bw.estimate([_huge], {}) > _bw.LIMIT_BLOCKS, "briques : mur géant détecté avant construction")
    check(_bw.unit_factor("m")[0] == 0.01 and abs(_bw.unit_factor("cm")[1] - 0.01) < 1e-12, "briques : unités")
    # v0.19 : harpage des coins, faces coplanaires réunies, mur tourné puis freezé
    def _aabb(_b):
        _ex = [sum(abs(_bw.mat_apply(_b["R"], _ax)[_i]) * _sz / 2 for _ax, _sz in
                   zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), _b["size"])) for _i in range(3)]
        return [_b["P"][_i] - _ex[_i] for _i in range(3)], [_b["P"][_i] + _ex[_i] for _i in range(3)]

    def _crossings(_br):
        _boxes = [(_x["panel"], _aabb(_x)) for _x in _br]
        _n = 0
        for _i in range(len(_boxes)):
            for _k in range(_i + 1, len(_boxes)):
                (_pa, (_a0, _a1)), (_pb, (_c0, _c1)) = _boxes[_i], _boxes[_k]
                if _pa != _pb and all(min(_a1[_d], _c1[_d]) - max(_a0[_d], _c0[_d]) > 0.05 for _d in range(3)):
                    _n += 1
        return _n
    _W, _Hh, _Dp = 150.0, 80.0, 120.0
    _cube = [[(0, 0, _Dp), (_W, 0, _Dp), (_W, _Hh, _Dp), (0, _Hh, _Dp)],
             [(_W, 0, _Dp), (_W, 0, 0), (_W, _Hh, 0), (_W, _Hh, _Dp)],
             [(_W, 0, 0), (0, 0, 0), (0, _Hh, 0), (_W, _Hh, 0)],
             [(0, 0, 0), (0, 0, _Dp), (0, _Hh, _Dp), (0, _Hh, 0)]]
    _cp = _bw.panels_from_faces(_cube)
    for _pat, _t in _bw.PATTERNS:
        _info = {}
        _br, _s = _bw.generate(_cp, {"wear": 0, "missing": 0, "pattern": _pat}, _info)
        check(_info["corners"] == 4 and _crossings(_br) == 0, "briques %s : harpage des 4 coins sans croisement" % _pat)
    _br0, _s = _bw.generate(_cp, {"wear": 0, "missing": 0, "corners": False})
    check(_crossings(_br0) > 0, "briques : sans harpage les coins se croisent (le test voit bien le défaut)")
    _I4 = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    _LA = _bw.panel_from_box((0, 0, 0), (200, 80, 30), _I4)
    _LB = _bw.panel_from_box((170, 0, 0), (200, 80, 150), _I4)
    _info = {}
    _br, _s = _bw.generate([_LA, _LB], {"wear": 0, "missing": 0}, _info)
    check(_info["corners"] == 1 and _crossings(_br) == 0, "briques : deux murs pleins en L harpés")
    _four = [[(_x, _y, 0), (_x + 200, _y, 0), (_x + 200, _y + 125, 0), (_x, _y + 125, 0)]
             for _x in (0, 200) for _y in (0, 125)]
    _one = _bw.panels_from_faces([[(0, 0, 0), (400, 0, 0), (400, 250, 0), (0, 250, 0)]])
    _b4, _s = _bw.generate(_bw.panels_from_faces(_four), {"wear": 0})
    _b1x, _s = _bw.generate(_one, {"wear": 0})
    check(len(_bw.panels_from_faces(_four)) == 1 and sorted(_x["P"] for _x in _b4) == sorted(_x["P"] for _x in _b1x),
          "briques : façade en 4 faces = même calepinage qu'une face")
    _a = math.radians(30)
    _rot = [(_x * math.cos(_a) - _z * math.sin(_a), _y, _x * math.sin(_a) + _z * math.cos(_a))
            for _x in (0, 400) for _y in (0, 250) for _z in (0, 30)]
    _bmin, _bmax, _R = _bw.yawed_box(_rot)
    _P = _bw.panel_from_box(_bmin, _bmax, _bw.mat4_mul(_R, _I4))
    check(abs(_P["width"] - 400) < 0.01 and abs(_P["thickness"] - 30) < 0.01, "briques : mur tourné puis freezé")
    # v0.25 : Breakup Edges (réseau repris du fichier de Jérémie)
    from jerem_toolbox.tools.shading import breakup_edges as _be
    _sp = _be.spec({})
    check(abs(_sp["range"]["input_min"] - 0.2) < 1e-6 and abs(_sp["range"]["input_max"] - 0.8) < 1e-6,
          "breakup : défauts = ton fichier (range 0.2 -> 0.8)")
    check(_sp["range"]["output_min"] == 0.5 and _sp["range"]["output_max"] == 0.0, "breakup : range inversé")
    check(abs(_sp["noise"]["scale"][0] - 0.15) < 0.001 and _sp["curv"]["radius"] == 5.0
          and _sp["bump"]["bumpDepth"] == 0.4 and _sp["round"]["radius"] == 1.0, "breakup : valeurs du fichier")
    check(_sp["layer"]["enable3"] is False and _sp["layer"]["operation2"] == 23, "breakup : couches du fichier")
    for _k, _l, _v in _be.PRESETS:
        _vv = _be.with_preset(_k)
        _back = _be.values_from_attrs(_be.spec(_vv))
        check(all(abs(float(_back[x]) - float(_vv[x])) < 0.01 for x in ("depth", "width", "fine", "threshold",
                                                                          "softness", "round")),
              "breakup : relecture des réglages (%s)" % _k)
    check(_be.spec({"round_on": False})["round"]["radius"] == 0.0, "breakup : arêtes arrondies coupées")
    # v0.26 : mix global optionnel, réglage d'un seul curseur
    _m = _be.spec({"mix_on": True, "mix": 0.5})
    check(abs(_m["bump"]["bumpDepth"] - 0.2) < 1e-6 and abs(_m["round"]["radius"] - 0.5) < 1e-6
          and abs(_m["curv"]["radius"] - 5.0) < 1e-6, "breakup : mix 0.5 = moitié intensité et arrondi, reste intact")
    check(_be.spec({"mix_on": False, "mix": 0.0})["bump"]["bumpDepth"] == 0.4, "breakup : mix coupé = effet entier")
    _z = _be.values_from_attrs(_be.spec({"mix_on": True, "mix": 0.0, "depth": 0.7, "round": 2.0}))
    check(_z["mix_on"] and _z["mix"] == 0.0 and abs(_z["depth"] - 0.7) < 1e-6 and abs(_z["round"] - 2.0) < 1e-6
          and _z["round_on"], "breakup : mix à 0 ne perd pas les réglages")
    _o = _be.values_from_attrs(_be.spec({"round_on": False, "round": 3.0}))
    check(not _o["round_on"] and abs(_o["round"] - 3.0) < 1e-6 and not _o["mix_on"],
          "breakup : arrondi coupé relu avec sa valeur")
    _old = {"bump": {"bumpDepth": 0.3, "provide3d": True}, "curv": {"radius": 4.0}}
    check(_be.values_from_attrs(_old)["depth"] == 0.3, "breakup : réseau 0.25 (sans mémoire) relu")
    _cv = _be.changed_values(_be.with_preset("abime"), "softness", 0.9)
    check(_cv["softness"] == 0.9 and _cv["depth"] == 0.8 and _cv["width"] == 9.0,
          "breakup : un curseur touché ne change que lui")
    check(_be.changed_values({}, "mix", 5)["mix"] == 1.0, "breakup : mix borné à 1")
    _ms = _be.mask_spec({})
    check(abs(_ms["input_min"] - 0.2) < 1e-6 and _ms["output_min"] == 0.0 and _ms["output_max"] == 1.0,
          "breakup : masque d'aperçu = même seuil, blanc = usé")
    check([_be.preset_of(_be.values_from_attrs(_be.spec(_be.with_preset(_k)))) for _k, _l, _v in _be.PRESETS]
          == [_k for _k, _l, _v in _be.PRESETS], "breakup : preset reconnu à la relecture du shader")
    check(_be.preset_of(_cv) is None, "breakup : preset retouché -> perso")
    check(_be.preset_of(dict(_be.with_preset("leger"), mix_on=True, mix=0.3)) == "leger",
          "breakup : un preset dosé au mix reste ce preset")
    check(_be.node_names("ns:Rock_SH")["bump"] == "Rock_SH_brk_bump", "breakup : noms sans namespace")
    check(set(r for l in _be.LINKS for r in (l[0], l[2])) == set(_be.ROLES), "breakup : tous les noeuds branchés")
    _G = {"mix": [], "a_SH": ["n"], "b_SH": ["n"], "flat": []}
    _CN = {"mix": ["a_SH", "b_SH", "ramp1"]}

    class _BC(object):
        def attributeQuery(self, a, node, exists):
            return "n" in _G.get(node, [])

        def listConnections(self, n, **k):
            return _CN.get(n, [])

        def ls(self, i, materials):
            return [i] if i in _G else []
    _old_cmds = _be._cmds
    _be._cmds = lambda: _BC()
    check(_be.surface_shaders(["mix", "flat", "a_SH"]) == (["a_SH", "b_SH"], ["flat"]),
          "breakup : shader de mélange -> ses shaders ; sans normale -> signalé")
    # v0.26.1 : réseau retrouvé par les branchements (shader dupliqué, noeuds renumérotés)
    _W = {"dup_SH.normalCamera": "x_brk_bump7", "x_brk_bump7.bumpValue": "x_brk_range7",
          "x_brk_bump7.normalCamera": "x_brk_round7", "x_brk_range7.input": "x_brk_layer7",
          "x_brk_layer7.input1": "x_brk_curv7", "x_brk_layer7.input2": "x_brk_noise7",
          "x_brk_layer7.input3": "x_brk_noise27"}

    class _BW(object):
        def listConnections(self, plug, **k):
            return [_W[plug]] if plug in _W else []

        def attributeQuery(self, a, node, exists):
            return node.startswith("x_brk_")

        def objExists(self, n):
            return False
    _be._cmds = lambda: _BW()
    _f = _be.find("dup_SH")
    check(len(_f) == 7 and _f["noise2"] == "x_brk_noise27" and _f["round"] == "x_brk_round7",
          "breakup : shader dupliqué retrouvé par ses branchements")
    _be._cmds = _old_cmds
    # v0.27 : Rapport de modifs (diff de deux relevés)
    from jerem_toolbox.tools.pipeline import scene_diff as _sd
    _o = {"file": "/p/shot_v011.ma", "objects": {
        "u1": {"name": "|set|rock_geo", "kind": "mesh", "parent": "|set", "t": [0, 0, 0], "r": [0, 0, 0],
               "s": [1, 1, 1], "vis": True, "faces": 100, "verts": 102, "shaders": ["rock_SH"]},
        "u2": {"name": "|old_geo", "kind": "mesh", "parent": "", "t": [0, 0, 0], "r": [0, 0, 0], "s": [1, 1, 1],
               "vis": True, "faces": 6, "verts": 8, "shaders": []},
        "u3": {"name": "|sun", "kind": "light", "parent": "", "t": [0, 0, 0], "r": [0, 0, 0], "s": [1, 1, 1],
               "vis": True, "attrs": {"intensity": 2.0}},
        "u5": {"name": "|tiny", "kind": "mesh", "parent": "", "t": [0, 0, 0], "r": [0, 0, 0], "s": [1, 1, 1],
               "vis": True, "faces": 6, "verts": 8, "shaders": []}},
        "shaders": {"rock_SH": {"type": "aiStandardSurface", "attrs": {"baseColor": [0.5, 0.5, 0.5],
                                                                       "coat": 0.0},
                                "inputs": {}, "textures": ["/t/rock_diff.tx"]}},
        "refs": {"treeRN": "/lib/tree_v1.ma"}, "layers": ["beauty"], "settings": {u"moteur": "arnold"}}
    import copy as _copy
    _n = _copy.deepcopy(_o)
    _n["file"] = "/p/shot_v012.ma"
    _n["objects"]["u1"].update(name="|props|rocher_geo", parent="|props", t=[120, 0, 0], faces=150,
                               shaders=["stone_SH"])
    del _n["objects"]["u2"]
    _n["objects"]["u3"]["attrs"]["intensity"] = 3.0
    _n["objects"]["u4"] = {"name": "|new_geo", "kind": "mesh", "parent": "", "t": [0, 0, 0], "r": [0, 0, 0],
                           "s": [1, 1, 1], "vis": True, "faces": 6, "verts": 8, "shaders": []}
    _n["objects"]["u5"]["t"] = [0.2, 0, 0]
    _n["shaders"]["rock_SH"]["attrs"]["baseColor"] = [0.6, 0.5, 0.5]
    _n["shaders"]["rock_SH"]["attrs"]["coat"] = 0.1
    _n["shaders"]["rock_SH"]["textures"] = ["/t/rock_diff_v2.tx"]
    _n["refs"]["treeRN"] = "/lib/tree_v2.ma"
    _n["layers"] = ["beauty", "ombres"]
    _rep = _sd.diff(_o, _n)
    _txt = _sd.render_text(_rep)
    for _w in (u"renommé : rock_geo -> rocher_geo", u"rangé ailleurs : set -> props", u"déplacé de 120",
               u"topologie : 100 -> 150", u"rock_SH -> stone_SH", u"old_geo", u"new_geo", u"intensité : 2 -> 3",
               u"rock_diff_v2.tx", u"tree_v1.ma -> tree_v2.ma", u"ombres", u"couleur de base"):
        check(_w in _txt, u"rapport : « %s » trouvé" % _w)
    _mv = dict((i["name"], i) for _k, _t, _its in _rep["sections"] for i in _its if _k == "moves")
    check(_mv["tiny"]["major"] is False and _mv["rocher_geo"]["major"] is True,
          "rapport : petit déplacement = mineur, 120 = majeur")
    check(not [i for _k, _t, _its in _rep["sections"] for i in _its if "coat" in i["detail"] and i["major"]],
          "rapport : réglage secondaire de shader = mineur")
    check(_sd.diff(_o, _copy.deepcopy(_o))["summary"]["total"] == 0, "rapport : même scène = aucune différence")
    check("<html" in _sd.render_html(_rep) and "rocher_geo" in _sd.render_html(_rep), "rapport : HTML")
    check(_sd.previous_version("/p/shot_v012.ma", ["shot_v009.ma", "shot_v011.mb", "shot_v012.ma", "shot_v013.ma",
                                                   "autre_v011.ma", "shot_v011_lgt.ma"]) == "/p/shot_v011.mb",
          "rapport : version d'avant trouvée (même nom, numéro plus petit)")
    check(_sd.previous_version("/p/shot_v001.ma", ["shot_v001.ma"]) is None, "rapport : pas de version d'avant")
    check(_sd.versions("/p/a_v3.ma", ["a_v1.ma", "a_v2.ma", "a_v3.ma", "b_v1.ma"]) == ["/p/a_v2.ma", "/p/a_v1.ma"],
          "rapport : versions listées, récente d'abord")
    check(_sd.fmt(0.5) == "0.5" and _sd.fmt([1.0, 0.25]) == "(1, 0.25)" and _sd.fmt(True) == u"oui",
          "rapport : valeurs lisibles")
    # v0.27 : Enchaînements - mes scripts
    check(CH.resolve_path("{mes_scripts}/a.py", "/home/x/scripts") == "/home/x/scripts/a.py"
          and CH.short_path("/home/x/scripts/sub/a.py", "/home/x/scripts") == "{mes_scripts}/sub/a.py",
          "enchaînements : {mes_scripts} aller-retour")
    check(CH.resolve_path("{exemples}/bonjour.mel").endswith("data/scripts_exemples/bonjour.mel"),
          "enchaînements : {exemples}")
    check(CH.script_result(None) == ("ok", u"fait") and CH.script_result(False)[0] == "stop"
          and CH.script_result(("warn", "x")) == ("warn", "x") and CH.script_result("12 faces") == ("ok", "12 faces"),
          "enchaînements : retour d'un script")
    check(CH.guess_function_in("x=1\ndef main():\n  pass\ndef run(s):\n  pass") == "run"
          and CH.guess_function_in("global proc string jtbA() {}", mel=True) == "jtbA"
          and CH.guess_function_in("print(1)") == "", "enchaînements : fonction devinée")
    check(len(CH.script_warnings({"steps": [{"step": "script", "params": {"path": "x.py"}},
                                            {"step": "freeze", "params": {}}]})) == 1,
          "enchaînements : import d'un collègue -> scripts signalés")
    check(sorted(CH.list_scripts(CH.EXAMPLES_DIR)) == ["arreter_si_vide.py", "bonjour.mel", "compter_selection.py"],
          "enchaînements : exemples de scripts fournis")
    check(all(os.path.isfile(CH.resolve_path(s["params"]["path"])) for c in CH.load_all() if c["builtin"]
              for s in c["steps"] if s["step"] == "script"), "enchaînements : scripts des recettes fournies présents")
    # v0.24 : Render Layers (lecture « ce que Maya rend » + écriture JTB_ ordonnée)
    # v0.27 : règles procédurales
    from jerem_toolbox.tools.lighting import render_layers as _rl2
    check(_rl2.guess_pattern(["|a|rock_01_geo", "|a|rock_02_geo", "|b|rock_13_geo"]) == "rock_*_geo",
          "règles : motif deviné rock_*_geo")
    check(_rl2.guess_pattern(["|x|bg_grp"]) == "bg_grp" and _rl2.guess_pattern(["a", "zz"]) == "a zz",
          "règles : motif d'un seul objet / sans rien en commun")
    _T = ["|set|bg_grp|mur_01", "|set|bg_grp|mur_02", "|perso_grp|body", "|lights|key_lgt", "|set|rock_01_geo"]
    check(_rl2.rule_matches(_rl2.new_rule("bg_grp", "group"), _T) == _T[:2], "règles : groupe + contenu")
    check(_rl2.rule_matches(_rl2.new_rule("rock_* body", "name"), _T) == ["|perso_grp|body", "|set|rock_01_geo"],
          "règles : plusieurs motifs séparés par des espaces")
    check(_rl2.rule_matches(_rl2.new_rule("", "lights"), _T, ["|lights|key_lgt"]) == ["|lights|key_lgt"],
          "règles : toutes les lumières")
    for _i, _r in enumerate([_rl2.new_rule("*_bg_*", "name", "matte"), _rl2.new_rule("", "lights", "off"),
                             _rl2.new_rule("perso_grp", "group", "on"), _rl2.new_rule("", "all", "clay")]):
        check(_rl2.parse_rule_collection(_rl2.rule_collection_name(_i, _r)) == (_i, _r["kind"], _r["state"]),
              "règles : nom de collection relu (%s)" % _r["kind"])
    check(_rl2.parse_collection(_rl2.rule_collection_name(0, _rl2.new_rule("x", "name", "on"))) is None,
          "règles : une règle n'est pas prise pour une exception objet")
    _pr = _rl2.plan_rules([_rl2.new_rule("", "all", "matte"), _rl2.new_rule("perso_grp", "group", "on")])
    check([x["pattern"] for x in _pr] == ["*", "perso_grp"] and _pr[1]["name"].startswith("JTB_R02g_on__"),
          "règles : ordre et motifs (la dernière gagne)")
    _tb = _rl2.Table(_rl2.demo_reading())
    check(len(_tb.rules_of("perso_seul")) == 4 and not _tb.rule_layers(), "règles : lues, rien en attente")
    _tb.set_rules("perso_seul", _tb.rules_of("perso_seul")[:2])
    check(_tb.rule_layers() == ["perso_seul"] and "perso_seul" in _tb.all_pending_layers(), "règles : en attente")
    _tb.set_rules("perso_seul", _rl2.demo_reading()["rules"]["perso_seul"])
    check(not _tb.rule_layers(), "règles : revenues à l'identique = rien à écrire")
    from jerem_toolbox.tools.lighting import render_layers as _rl
    _ss = _rl.shape_state
    check(_ss({"member": False})[0] == "off", "layers : non membre -> absent")
    check(_ss({"member": True, "hidden": True})[0] == "off", "layers : parent caché -> absent")
    check(_ss({"member": True, "prim": False, "casts": False})[0] == "off", "layers : ni caméra ni ombres -> absent")
    check(_ss({"member": True, "prim": False, "casts": True})[0] == "shadow", "layers : ombres seules")
    check(_ss({"member": True, "matte": True})[0] == "matte", "layers : aiMatte -> matte")
    check(_ss({"member": True, "shader_type": "aiShadowMatte", "shader": "x"})[0] == "catcher", "layers : catcher")
    check(_ss({"member": True, "shader": "Clay_SH", "base_shader": "wood"})[0] == "clay", "layers : clay au nom")
    check(_ss({"member": True, "shader": "alt", "base_shader": "wood"}) == ("on", u"shader : alt"),
          "layers : autre shader signalé")
    check(_ss({"light": True, "member": True})[0] == "on" and _ss({"light": True, "member": False})[0] == "off",
          "layers : lumières on / off")
    _T = _rl.Table(_rl.demo_reading())
    check(_T.roots == ["|fx_grp", "|lights_grp", "|perso_grp", "|set_grp"], "layers : racines de la hiérarchie")
    check(_T.layers == ["beauty", "perso_seul", "ombres_sol", "clay_check"], "layers : noms lus tels quels")
    check(_T.cell("ombres_sol", "|set_grp")[1] == {"catcher": 1, "off": 8}, "layers : groupe mélangé compté")
    _T.set("beauty", "|set_grp|props_grp", "matte")
    check(_T.cell("beauty", "|set_grp")[:3] == ("on", {"on": 5, "matte": 4}, True), "layers : changement propagé")
    _T.set("beauty", "|set_grp|props_grp", "on")
    check(not _T.pending(), "layers : revenir à l'état lu efface le changement")
    _T.set("beauty", "|lights_grp", "matte")
    check(not _T.pending(), "layers : une lumière ne devient pas matte")
    _T.set("perso_seul", "|set_grp|sol_grp", "off")
    _T.set("perso_seul", "|set_grp", "on")
    check(_T.pending("perso_seul") == [("perso_seul", "|set_grp")], "layers : le groupe absorbe ses enfants")
    _T.set("perso_seul", "|set_grp|sol_grp", "off")
    _pl = _rl.plan_layer({"|fx_grp|x": "clay"}, dict((k[1], v) for k, v in _T.edits.items() if k[0] == "perso_seul"))
    check([c["node"] for c in _pl] == ["|set_grp", "|fx_grp|x", "|set_grp|sol_grp"],
          "layers : collections du groupe vers l'enfant (l'enfant gagne)")
    check(_pl[1]["shader"] == _rl.CLAY and _pl[2]["overrides"] == [("visibility", 0)], "layers : overrides par état")
    check(_rl.parse_collection(_pl[0]["name"]) == "on" and _rl.parse_collection("Render_FG_col") is None,
          "layers : nos collections reconnues, pas les tiennes")
    _W = _rl.Table(_rl.demo_reading())
    _W.set("beauty", "|fx_grp", "off")
    check(_W.mismatches(_rl.Table(_rl.demo_reading())) == [("beauty", "|fx_grp")], "layers : vérification après écriture")
    # v0.19 : Render Passes (modèle pur)
    from jerem_toolbox.tools.lighting import render_passes as _rp
    _m = _rp.new_model()
    check(_rp.validate(_m)[0][0] == "info", "passes : tableau vide -> consigne")
    _rp.add_items(_m, [{"node": "|CHAR_grp", "label": "CHAR_grp", "kind": "group"},
                       {"node": "|SET_grp", "label": "SET_grp", "kind": "group"},
                       {"node": "|key", "label": "key", "kind": "light"}])
    _pb = _rp.add_pass(_m, "beauty")
    _pc = _rp.add_pass(_m, "chars", selected=["|CHAR_grp"])
    check(_pc["states"] == {"|CHAR_grp": "on", "|SET_grp": "matte", "|key": "on"}, "passes : préréglage Personnages")
    check(_rp.validate(_m, {"|CHAR_grp", "|SET_grp", "|key"}) == [], "passes : tableau sain = aucune alerte")
    _pd = _rp.duplicate_pass(_m, 0)
    check(_pd["name"] == "BEAUTY_2" and any(u"identiques" in _t for _l, _t in _rp.validate(_m)),
          "passes : doublon nommé et signalé")
    _pd["states"]["|key"] = "off"
    check(any(_l == "error" and u"noir" in _t for _l, _t in _rp.validate(_m)), "passes : pass sans lumière signalée")
    check(any(u"Introuvable" in _t for _l, _t in _rp.validate(_m, {"|SET_grp"})), "passes : élément disparu signalé")
    check(_rp.cycle("on") == "matte" and _rp.cycle("off") == "on" and _rp.cycle("on", light=True) == "off",
          "passes : cycle des états (lumière : on / off)")
    check(_rp.safe_name(u"3D pass é!") == "p_3D_pass" and _rp.layer_name(_pc) == "rp_CHARS", "passes : noms de layer")
    _plan = _rp.plan(_m)
    _cm = [_c for _x in _plan if _x["layer"] == "rp_CHARS" for _c in _x["collections"] if _c["state"] == "matte"]
    check(len(_plan) == 3 and _cm and ("aiMatte", 1) in _cm[0]["overrides"] and _cm[0]["members"] == ["|SET_grp"],
          "passes : plan des layers et override matte")
    _pd["enabled"] = False
    check(len(_rp.plan(_m)) == 2, "passes : pass désactivée = pas de layer")
    _added = _rp.add_items(_m, [{"node": "|fill", "label": "fill", "kind": "light"},
                                {"node": "|FX", "label": "FX", "kind": "mesh"}])
    check(len(_added) == 2 and _pb["states"]["|fill"] == "on" and _pb["states"]["|FX"] == "off",
          "passes : nouvel élément absent, nouvelle lumière allumée")
    _rp.remove_item(_m, "|FX")
    check(all("|FX" not in _p["states"] for _p in _m["passes"]), "passes : retrait d'une ligne")
    # v0.20 : réglages Arnold, StandIn, attrape-ombres, scène d'exemple
    _ex = _rp.example_model()
    _sc = {"aovs": set(_rp.EXAMPLE_AOVS), "atmosphere": True, "options": {"ignoreAtmosphere", "ignoreMotionBlur"},
           "renderer": "arnold", "cameras": 1, "standins_missing": []}
    check(len(_ex["passes"]) == 9 and not [_x for _x in _rp.validate(_ex, None, _sc) if _x[0] != "info"],
          "passes : l'exemple (9 cas) ne lève aucune alerte")
    _pl = dict((_x["layer"], _x) for _x in _rp.plan(_ex, _rp.EXAMPLE_AOVS))
    _sm = [_c for _c in _pl["rp_STANDIN_MATTE"]["collections"] if _c["state"] == "matte"][0]
    check(_sm["members"] == ["|rochers_standin"] and ("overrideMatte", 1) in _sm["overrides"],
          "passes : StandIn en matte = aiMatte + overrideMatte")
    _sh = _pl["rp_SHADOW"]
    check([_c["shader"] for _c in _sh["collections"] if _c["state"] == "catcher"] == [_rp.CATCHER]
          and (_rp.OPTIONS, "ignoreAtmosphere", 1) in _sh["settings"] and not any(_sh["aovs"].values()),
          "passes : ombres = aiShadowMatte, atmosphère coupée, beauty seule")
    check((_rp.OPTIONS, "ignoreAtmosphere", 0) in _pl["rp_ATMOS"]["settings"], "passes : atmosphère forcée")
    check(_pl["rp_UTILITY"]["create_aovs"] == ["crypto_object", "crypto_material"]
          and _pl["rp_UTILITY"]["aovs"]["Z"] and not _pl["rp_UTILITY"]["aovs"]["diffuse"]
          and (_rp.OPTIONS, "ignoreMotionBlur", 1) in _pl["rp_UTILITY"]["settings"],
          "passes : utilitaires (AOV choisis, crypto créés, motion blur coupé)")
    check(_pl["rp_BEAUTY"]["aovs"] is None and _pl["rp_BEAUTY"]["settings"] == [], "passes : beauty ne touche à rien")
    _key = [_c for _c in _pl["rp_KEY"]["collections"] if _c["state"] == "on"][0]["members"]
    check("|LIGHTS_grp|key_light" in _key and "|LIGHTS_grp|fill_light" not in _key, "passes : lumière solo")
    _bad = dict(_sc, atmosphere=False, renderer="mayaSoftware", cameras=0, standins_missing=["rochers_standinShape"],
                options=set())
    _txt = u" ".join(_t for _l, _t in _rp.validate(_ex, None, _bad))
    check(all(_w in _txt for _w in (u"moteur", u"caméra", u"rochers_standinShape", u"atmosphère demandée",
                                    u"ignoreMotionBlur")), "passes : pièges Arnold signalés")
    _m2 = _rp.new_model()
    _rp.add_items(_m2, [{"node": "|G", "label": "G", "kind": "group"}, {"node": "|L", "label": "L", "kind": "light"}])
    _p2 = _rp.add_pass(_m2, "empty")
    _p2["states"]["|G"] = "catcher"
    _p2["states"]["|L"] = "on"
    check(any(u"attrape-ombres sans" in _t for _l, _t in _rp.validate(_m2)), "passes : attrape-ombres seul signalé")
    check(_rp.cycle("shadow") == "catcher" and _rp.cycle("catcher") == "clay" and _rp.cycle("clay") == "off",
          "passes : 6 états dans l'ordre")
    # v0.21 : passes de l'artiste (nom + départ), sélection dans un groupe, générateurs ; Exemples
    _m3 = _rp.new_model()
    _rp.add_items(_m3, _rp.EXAMPLE_ITEMS)
    _n, _u = _rp.items_for_selection(_m3, ["|CHAR_grp|hero_body", "|LIGHTS_grp|key_light", "|cam1"])
    check(_n == ["|CHAR_grp", "|LIGHTS_grp|key_light"] and _u == ["|cam1"], "passes : sélection dans un groupe")
    check(_rp.guess_pass_name(_m3, ["CHAR_grp", "SET_grp"]) == "CHAR_SET", "passes : nom deviné")
    _pc3 = _rp.new_custom_pass(_m3, "mes persos", "sel_matte", ["|CHAR_grp"])
    check(_pc3["name"] == "MES_PERSOS" and _pc3["states"]["|CHAR_grp"] == "on" and _pc3["states"]["|SET_grp"] == "matte"
          and _pc3["states"]["|LIGHTS_grp|key_light"] == "on", "passes : pass de l'artiste (sélection / reste matte)")
    check(all(_v == "off" for _v in _rp.new_custom_pass(_m3, "x", "none")["states"].values()), "passes : départ vide")
    _cp3 = _rp.new_custom_pass(_m3, "", "copy", copy_from=_pc3)
    check(_cp3["states"] == _pc3["states"] and _cp3["name"] != _pc3["name"], "passes : copie de la pass en focus")
    _lg = _rp.passes_per_light(_m3)
    check(len(_lg) == 3 and sum(1 for _k, _v in _lg[0]["states"].items() if "LIGHTS" in _k and _v == "on") == 1,
          "passes : une pass par lumière (elle seule allumée)")
    check(len(_rp.passes_per_item(_m3)) == 6, "passes : une pass solo par élément")
    from jerem_toolbox.tools.lighting import fog_card as _fc
    check(_fc.vitesse_valeurs(0.5) == {"flowSpeed": 0.3, "flowIntensity": 0.2, "detailEvolve": 0.15,
                                       "detailDriftX": 0.0, "detailDriftY": 8.0}, "fog : vitesse 0.5 = réglages d'origine")
    _lig = lambda t: set(x for x in t.strip().splitlines() if x.strip())
    check(_lig(_fc.EXPRESSION) == _lig(_fc.EXPRESSION_FIXE) | _lig(_fc.EXPRESSION_TEMPS)
          and "time" not in _fc.EXPRESSION_FIXE and "$t" not in _fc.EXPRESSION_FIXE
          and len(_lig(_fc.EXPRESSION_TEMPS)) <= 10,
          "fog : expression coupée en fixe / temps sans perdre de ligne (timeline fluide)")
    _dx, _dy = _fc.derive(1.0, 90)
    check(abs(_dx - 16.0) < 1e-6 and abs(_dy) < 1e-6, "fog : direction 90° = dérive vers la droite")
    _t1 = _fc.tirages(["a", "b", "c"], 0.2, 0.6, 3)
    check(_t1 == _fc.tirages(["c", "b", "a"], 0.2, 0.6, 3)
          and all(0.2 <= v <= 0.6 and 0 <= o <= 10 for v, o in _t1.values())
          and _t1["a"] != _t1["b"] and _t1 != _fc.tirages(["a", "b", "c"], 0.2, 0.6, 4),
          "fog : tirages au hasard stables par carte, bornés, changent avec la seed")
    check(_fc.tirages(["a"], 0.7, 0.3)["a"][0] <= 0.7, "fog : min/max inversés tolérés")
    check(len(set(_fc.tirages(["g1|fogCard1", "g2|fogCard1"], 0, 1).values())) == 2,
          "fog : deux cartes de même nom dans deux groupes = deux tirages")
    check(_fc.taille_carte((300, 2, 100)) == (300, 100) and _fc.taille_carte((0, 0, 0)) == (1, 1),
          "fog : taille de carte devinée depuis la boîte")
    check(_fc.vitesse_de({"flowSpeed": 0.3}) == 0.5 and _fc.vitesse_de({"flowSpeed": 9}) == 1.0,
          "fog : vitesse relue")
    check(_fc.bruit_valeurs(2) == {"detailStrength": 1.0, "detailColor": 0.8}, "fog : bruit borné")
    check(_fc.choisir_espace(["ACEScg", "Utility - Raw"]) == "Utility - Raw" and _fc.choisir_espace([]) == "Raw"
          and _fc.choisir_espace(["my_raw_x"]) == "my_raw_x", "fog : colorspace raw")
    check(_fc.court("a/T_mountainFog_03_mask.PNG") == "mountainFog_03", "fog : nom court")
    check(_fc.nom_mouvement("T_Flowmap_02_Directional.PNG").startswith(u"Derive"), "fog : mouvement")
    _n = _fc.normale_secours([[0.3] * 4 for _ in range(4)])
    check(_n[1][:3] == (0.5, 0.5, 1.0) or [round(x, 3) for x in _n[1][:3]] == [0.5, 0.5, 1.0], "fog : normale plate")
    _f = _fc.fbm(16, 3, base=2, octaves=3)
    check(len(_f) == 16 and abs(min(min(r) for r in _f)) < 1e-9 and abs(max(max(r) for r in _f) - 1) < 1e-9,
          "fog : fbm normalisé")
    _sf = _fc.forme_secours(32, 16)
    check(max(_sf[0]) < 0.05 and max(r[0] for r in _sf) < 0.05 and max(max(r) for r in _sf) > 0.2,
          "fog : forme de secours noire aux bords")
    import tempfile as _tf
    _rt = _tf.mkdtemp()
    os.makedirs(os.path.join(_rt, "textures", "Fog"))
    os.makedirs(os.path.join(_rt, "textures", "vignettes"))
    for _x in ("textures/Fog/T_a_mask.PNG", "textures/vignettes/T_a_mask.png"):
        io.open(os.path.join(_rt, _x), "w").close()
    check(len(_fc.formes(_rt)) == 1 and len(_fc.formes(os.path.join(_rt, "textures"))) == 1,
          "fog : dossier textures choisi directement ou son parent ; vignettes ignorées")
    _pp = os.path.join(_tf.mkdtemp(), "t.png")
    _fc._png(_pp, 3, 2, [[0, 0.5, 1], [1, 1, 1]], 1)
    check(_fc.taille_image(_pp) == (3, 2), "fog : PNG écrit et relu")
    check(all(a in [r[0] for r in _fc.REGLAGES] for a in ("fogDensity", "normalIntensity", "flowSpeed",
                                                            "detailStrength", "animate")), "fog : attributs pilotés")
    from jerem_toolbox.tools.lighting import fog_volume as _fv
    check(abs(_fv.densite_vers_transparence(1) - 0.9972145) < 1e-9 and _fv.densite_vers_transparence(1e6) == 0.0
          and abs(_fv.transparence_vers_densite(0.9972145) - 1) < 1e-9, "fog 3D : densité <-> transparence")
    check(abs(_fv.frequence_vers_taille(_fv.taille_vers_frequence(2.5)) - 2.5) < 1e-9, "fog 3D : taille")
    check(_fv.nom_long("opa[2].opfv") == "opacity[2].opacity_FloatValue" and _fv.nom_long("fq") == "fq"
          and _fv.nom_long("cl[0].clc") == "color[0].color_Color", "fog 3D : noms longs")
    check(_fv.cadrage((-100, 0, -50, 100, 400, 50)) == ((220.0, 1500.0, 110.00000000000001), (0.0, 0, 0.0))
          or _fv.cadrage((-100, 0, -50, 100, 400, 50))[1] == (0.0, 0, 0.0), "fog 3D : cadrage")
    check("(frame - 1001)" in _fv.expression("F", "T") and abs(_fv.ORIGINE_Z - 27.019499) < 1e-6,
          "fog 3D : image 1001 = valeur d'origine")
    _ex = _fv.expression("F", "T")
    check("F.textureOriginX" in _ex and "T.jtbDirection" in _ex and "T.jtbDecalage" in _ex,
          "fog 3D : expression avec direction et décalage")
    _tv = _fv.tirages(["g1|FOG", "g2|FOG"], 0.5, 1.5, 1)
    check(len(set(_tv.values())) == 2 and all(0.5 <= v <= 1.5 and 0 <= d <= 1 for v, d in _tv.values())
          and _tv == _fv.tirages(["g2|FOG", "g1|FOG"], 1.5, 0.5, 1), "fog 3D : tirages stables et bornés")
    check(abs(_fv.vitesse_de_courbe(27.019498825073242, 27.13) - 1.0) < 1e-3, "fog 3D : vitesse lue sur tes clés")
    check(dict(_fv.ORIGINE)["fq"] == _fv.FREQUENCE_ORIGINE and dict(_fv.ORIGINE)["dm"] == 7,
          "fog 3D : réglages d'origine")
    from jerem_toolbox.tools.pipeline import examples as _exs
    for _e in _exs.EXAMPLES:
        check(all(registry.get_tool(_t) for _t in _e["tools"]) and _e["steps"], "exemples : %s incomplet" % _e["id"])
        check(not _e["file"] or _exs.example_file(_e), "exemples : fichier absent pour %s" % _e["id"])
        check(_e["builder"] in (None, "render_passes", "brick_wall", "crash_test", "breakup_edges", "wetness", "fog_card", "fog_volume"), "exemples : constructeur inconnu")
    # v0.22 : lire TES render layers (Render Setup fait main) et y écrire les changements du tableau
    from jerem_toolbox.tools.lighting import render_layers_read as _rlr
    _rd = _rlr.read(_rlr.demo_snapshot(), _rp.PALETTE)
    _lab = dict((_i["label"], _i) for _i in _rd["items"])
    check("blockers_wall ×8" in _lab and _lab["blockers_wall ×8"]["kind"] == "bundle"
          and len(_lab["blockers_wall ×8"]["members"]) == 8, "layers : 8 murs identiques regroupés")
    check("LIGHTS" not in _lab and "key_light" in _lab and "rim_light" in _lab, "layers : groupe de lumières détaillé")
    _ps = dict((_q["name"], _q) for _q in _rd["passes"])
    _st = lambda _l, _n: _ps[_l]["states"][_lab[_n]["node"]]
    check(_st("Render_FG", "street") == "matte" and _st("Render_FG", "hero_house") == "on"
          and _st("Render_FG", "fog_card") == "off", "layers : visible / matte (sous-collection shapes) / absent")
    check("castsShadows = 0" in _ps["Render_FG"]["extras"][_lab["street"]["node"]], "layers : override en plus gardé")
    check(_ps["Render_FG"]["atmosphere"] == "off" and _ps["Render_FogCard"]["atmosphere"] == "on"
          and _ps["Render_FogCard"]["aovs"] == ["volume"], "layers : atmosphère et AOV lus")
    check(_st("Render_BG", "hero_house") == "shadow" and _st("Render_Shadow", "mountains") == "catcher"
          and _st("Render_ClayOverride", "street") == "clay", "layers : ombres seules / attrape-ombres / clay")
    check(_st("Render_FogCard", "rim_light") == "off" and _st("Render_FogCard", "key_light") == "on"
          and not _ps["Render_Shadow"]["enabled"], "layers : lumières par layer, layer non renderable")
    check(_st("Render_ClayOverride", "fog_card") == "off", "layers : collection désactivée ignorée")
    _snap = _rlr.demo_snapshot()
    _snap["layers"][0]["collections"].append({"name": "JTB_matte", "enabled": True, "filter": "transforms",
                                              "members": ["|ENV|FG|hero_house"], "overrides": [
                                                  {"attr": "aiMatte", "value": 1, "kind": "abs"}], "children": []})
    check(_rlr.read(_snap)["passes"][0]["states"]["|ENV|FG|hero_house"] == "on", "layers : collections JTB_ hors état de base")
    _mm = _rp.new_model()
    _rp.add_items(_mm, [{"node": "|MY_grp", "label": "MY_grp", "kind": "group"}])
    _rp.new_custom_pass(_mm, "mine", "all")
    _rp.merge_scene(_mm, _rd)
    _fg = [_q for _q in _mm["passes"] if _q.get("layer") == "Render_FG"][0]
    check(_rp.is_scene(_mm["passes"][0]) and not _rp.is_scene(_mm["passes"][-1]) and len(_mm["passes"]) == 7,
          "layers : tes layers + tes passes dans un seul tableau")
    check(_rp.plan(_mm) and all(_t["layer"].startswith("rp_") for _t in _rp.plan(_mm)), "layers : jamais refaits par plan()")
    _rp.set_state(_mm, _fg, "|ENV|FX|nothing", "on")
    _rp.set_state(_mm, _fg, _lab["mountains"]["node"], "matte")
    _rp.set_state(_mm, _fg, _lab["hero_house"]["node"], "on")              # = état lu : pas de changement
    _rp.set_feature(_fg, "atmosphere", "on")
    check(_rp.pending(_fg) == 3, "layers : changements comptés (cases + atmosphère)")
    _pe = [_e for _e in _rp.plan_scene_edits(_mm) if _e["layer"] == "Render_FG"][0]
    _jm = [_c for _c in _pe["collections"] if _c["name"] == "JTB_matte"][0]
    check(_jm["members"] == [_lab["mountains"]["node"]] and ("aiMatte", 1) in _jm["overrides"]
          and (_rp.OPTIONS, "ignoreAtmosphere", 0) in _pe["settings"], "layers : écrit en collections JTB_ + réglage")
    _st2 = _rp.stored(_mm)
    check(not any(_rp.is_scene(_q) for _q in _st2["passes"]) and _st2["scene_edits"]["Render_FG"]["edits"],
          "layers : enregistré sans les layers lus, avec tes changements")
    _mm2 = _rp.new_model()
    _mm2.update(json.loads(json.dumps(_st2)))
    _rp.merge_scene(_mm2, _rlr.read(_rlr.demo_snapshot(), _rp.PALETTE))
    _fg2 = [_q for _q in _mm2["passes"] if _q.get("layer") == "Render_FG"][0]
    check(_fg2["states"][_lab["mountains"]["node"]] == "matte" and _fg2["atmosphere"] == "on",
          "layers : changements retrouvés à la réouverture")
    _rp.revert(_fg2)
    check(_rp.pending(_fg2) == 0 and _fg2["states"][_lab["mountains"]["node"]] == "on", "layers : oublier mes changements")
    _dup = _rp.duplicate_pass(_mm, 0)
    check(not _rp.is_scene(_dup) and _dup["dropped"] and _rp.layer_name(_dup).startswith("rp_"),
          "layers : dupliquer en pass toolbox (overrides non repris listés)")
    _sm = _rp.pass_summary(_mm, _fg)
    check(any(_s == "matte" for _s, _l in _sm["states"]) and _sm["lights_on"], "layers : résumé de la pass")
    _mc = _rp.new_model()
    _rp.add_items(_mc, [{"node": "|G", "label": "G", "kind": "group"}, {"node": "S", "label": "S", "kind": "set",
                                                                         "members": ["|a", "|b"]}])
    _pc = _rp.add_pass(_mc, "clay")
    check(all(_v == "clay" for _v in _pc["states"].values()) and _pc["atmosphere"] == "off", "passes : préréglage Clay")
    _cc = [_c for _t in _rp.plan(_mc) for _c in _t["collections"]][0]
    check(_cc["shader"] == _rp.CLAY and set(["|G", "|a", "|b"]) == set(_cc["members"]), "passes : clay + membres d'un set")
    _pk = _rp.add_pass(_mc, "catcher", selected=["|G"])
    check(_pk["states"]["|G"] == "catcher" and _pk["states"]["S"] == "on", "passes : préréglage Shadow catcher")
    import gen_exemple_ma as _gem
    _txt_ma, _mod = _gem.build()
    check(not _gem.lint(_txt_ma), "exemple .ma : forme valide (%s)" % _gem.lint(_txt_ma)[:2])
    _fma = os.path.join(ROOT, "exemple", "render_passes", "scene_render_passes.ma")
    check(os.path.isfile(_fma) and io.open(_fma, encoding="utf-8").read() == _txt_ma,
          "exemple .ma pas à jour : python dev/gen_exemple_ma.py")
    check(os.path.isfile(os.path.join(ROOT, "exemple", "render_passes", "standins", "rochers.ass")),
          "exemple : standins/rochers.ass absent")
    from jerem_toolbox.core import shelf_defaults as _sd
    for _lab, _tip, _img, _cmd in _sd.BUTTONS:
        check(os.path.isfile(os.path.join(ROOT, "jerem_toolbox", "resources", "icons", _img)),
              "étagère : icône %s absente" % _img)
        _m = re.search(r'run\("(\w+)"\)', _cmd)
        check(_m is None or registry.get_tool(_m.group(1)) is not None, "étagère : outil inconnu %s" % _cmd)
except Exception as e:  # noqa
    errors.append("Brick Wall / étagère : %s: %s" % (type(e).__name__, e))

# Asset propre (non publié) : calculs purs + mini-scène simulée (dev/sim_extract.py)
try:
    from jerem_toolbox.tools.pipeline import export_assets as _EA
    check(_EA.pivot_point([-1, 2, -3, 3, 6, 5], "bottom") == (1.0, 2, 1.0)
          and _EA.pivot_point([-1, 2, -3, 3, 6, 5], "center") == (1.0, 4.0, 1.0), "asset propre : pivot bas / centre")
    check(_EA.clean_root_name("|SET|ns:pasted__Crate") == "Crate", "asset propre : namespace / pasted retirés")
    _tk = set()
    check([_EA.extract_file_name(n, ".ma", _tk) for n in ("Rock", "rock", "Rock", 'a/b:c')]
          == ["Rock.ma", "rock_2.ma", "Rock_3.ma", "c.ma"], "asset propre : noms de fichiers uniques")
    check(_EA.top_roots(["|A|b", "|A", "|C", "|A|b|c", "|C"]) == ["|A", "|C"], "asset propre : racines les plus hautes")
    # jamais d'écrasement par défaut : un fichier existant -> nom suivant libre
    _pl = _EA.extract_plan(["|SET|Crate_grp", "|Crate_grp"], "/x", ".mb", ["crate_grp.mb", "crate_grp_2.mb"])
    check([(i["file"], i["exists"], i["bumped"]) for i in _pl] == [("Crate_grp_3.mb", False, True),
                                                                     ("Crate_grp_4.mb", False, True)]
          and _pl[0]["path"] == os.path.join("/x", "Crate_grp_3.mb"), "asset propre : jamais d'écrasement")
    _pl = _EA.extract_plan(["|SET|Crate_grp", "|Crate_grp"], "/x", ".mb", ["crate_grp.mb"], overwrite=True)
    check([(i["file"], i["exists"]) for i in _pl] == [("Crate_grp.mb", True), ("Crate_grp_2.mb", False)],
          "asset propre : écraser (option)")
    _pl = _EA.extract_plan(["|A|Rock", "|B|Rock"], "/x", ".ma", ["caisse.ma"],
                           names={"|A|Rock": u"Caisse bleue.ma", "|B|Rock": u"caisse"})
    check([(i["file"], i["custom"]) for i in _pl] == [("Caisse_bleue.ma", True), ("caisse_2.ma", True)]
          and _EA.file_base(u"  Rock v2.MA ") == u"Rock_v2" and _EA.file_base(u"") == u"",
          "asset propre : nom de fichier choisi")
    _m = [1.0] * 16
    check(_EA.same_matrix(_m, [1.00000001] * 16) and not _EA.same_matrix(_m, [1.0] * 15 + [1.1])
          and _EA.moved_nodes({"a": _m, "b": _m}, {"a": _m}) == ["b"], "asset propre : matrices comparées")
    _used = {}
    check(_EA.texture_target("/a/diff.png", "/o/textures", _used) == "/o/textures/diff.png"
          and _EA.texture_target("/b/diff.png", "/o/textures", _used) == "/o/textures/diff_2.png"
          and _EA.texture_target("/a/diff.png", "/o/textures", _used) == "/o/textures/diff.png",
          "asset propre : textures homonymes séparées")
    check(_EA.tile_files("/t/rock_<UDIM>.exr", ["rock_1001.exr", "rock_1002.exr", "rock.exr", "x_1001.exr"])
          == ["rock_1001.exr", "rock_1002.exr"] and _EA.tile_files("/t/a.png", ["a.png"]) == ["a.png"]
          and _EA.tile_files("/t/a.png", []) == [], "asset propre : tuiles UDIM")
    check(_EA.clean_options({"pivot": "nope", "zzz": 1, "file_type": "obj"}) == _EA.CLEAN_DEFAULTS,
          "asset propre : options bornées")
    check(_EA.status_line([])[1] == "warn"
          and _EA.status_line([{"name": "A", "file": "A.ma", "error": None, "moved": []}])
          == (u"1 asset(s) exporté(s) (A.ma) · original intact (vérifié)", "ok")
          and _EA.status_line([{"name": "A", "file": "A.ma", "error": None, "moved": ["u1"]}])[1] == "error"
          and _EA.status_line([{"name": "A", "file": "A.ma", "error": None, "moved": []},
                               {"name": "B", "file": "B.ma", "error": "x", "moved": []}])[1] == "warn",
          "asset propre : ligne de statut")
    _ck = CH.validate(json.load(io.open(os.path.join(CH.BUILTIN_DIR, "11_asset_propre_export.json"),
                                        encoding="utf-8")))[0]
    check([s_["step"] for s_ in _ck["steps"] if s_["enabled"]] == ["export_clean"]
          and not CH.needs_snapshot(_ck) and set(CH.default_params("export_clean")) - {"folder"}
          <= set(_EA.CLEAN_DEFAULTS), "asset propre : recette des Enchaînements")
    check(_EA.kept_rotation((-90, 37, 5), (True, False, False)) == [-90.0, 0.0, 0.0]
          and _EA.kept_rotation((-90, 37, 5), (False, False, False)) == [0.0, 0.0, 0.0]
          and _EA.rotation_text((-90, 37.5, 0)) == u"X -90 · Y 37.5" and _EA.rotation_text((0, 0.001, 0)) == u"0"
          and _EA.clean_options({"unrotate": False})["keep_ry"] is True
          and _EA.clean_options({})["keep_rx"] is True and _EA.clean_options({})["keep_ry"] is False,
          "asset propre : rotations gardées (X par défaut)")
    check(_EA.set_name(["|SET|A", "|SET|B"]) == "SET" and _EA.set_name(["|SET|A", "|B"]) == "Assets_2"
          and [(i["file"], len(i["nodes"])) for i in _EA.single_plan(["|SET|A", "|SET|B"], "/x", ".ma", ["set.ma"])]
          == [("SET_2.ma", 2)]
          and _EA.single_plan(["|A", "|B"], "/x", ".ma", names={_EA.SINGLE_KEY: u"Ma rue"})[0]["file"] == "Ma_rue.ma"
          and _EA.single_plan([], "/x", ".ma") == [], "asset propre : tout dans un seul fichier")
    _wc = {"steps": [{"step": "clean_names"}, {"step": "freeze"}, {"step": "sanitize_names", "enabled": False}]}
    check(len(CH.wide_without_selection(_wc, False)) == 1 and CH.wide_without_selection(_wc, True) == []
          and CH.wide_without_selection({"steps": [{"step": "sel_top_groups"}, {"step": "clean_names"}]}, False) == []
          and CH.wide_without_selection({"steps": [{"step": "freeze"}]}, False) == [],
          "recettes : alerte « toute la scène » sans sélection")
    import tempfile as _tf
    _d1 = _tf.mkdtemp()
    check(_EA.clean_dir_start(_d1, "/nulle/part/scene.ma", "/x") == _d1
          and _EA.clean_dir_start("/nulle/part", os.path.join(_d1, "s.ma"), "") == _d1
          and _EA.clean_dir_start("", "", "") == "", "asset propre : dossier proposé (dernier, scène, projet)")
    os.rmdir(_d1)
    from jerem_toolbox.ui import pins as _PN
    _b, _d = _PN.add_new_defaults(["save_incremental", "qa_bottom_pivot", "qa_isolate"], [])
    _b2, _d2 = _PN.add_new_defaults(["qa_isolate"], ["pins_added_origin"])      # retiré par l'artiste : pas remis
    check(_b == ["save_incremental", "qa_bottom_pivot", "qa_to_origin", "qa_isolate"] and "pins_added_origin" in _d
          and _b2 == ["qa_isolate"] and _PN.add_new_defaults(["x"] * _PN.PIN_MAX, [])[0] == ["x"] * _PN.PIN_MAX,
          "barre : Origine ajouté une fois aux barres existantes")
    _r = _PN.resolve(_PN.chain_pid(u"Asset propre pour export"))
    check(_r is not None and _r[0] == u"▶ Asset propr…" and _r[1] == "chains"
          and _PN.resolve(u"chain:recette inconnue") is None
          and _PN.chain_pid(u"Asset propre pour export") in _PN.known_ids()
          and _PN.chain_label(u"Court") == u"▶ Court", "recettes : épingle dans la barre")
    import sim_origin as _SO              # « Origine » : bug « bouge le pivot et pas le mesh » (0.36.2)
    for _e in _SO.run():
        errors.append(u"Origine (scène simulée) : %s" % _e)
    import sim_extract as _SX
    for _e in _SX.run(verbose=False):
        errors.append(u"asset propre (scène simulée) : %s" % _e)
except Exception as e:  # noqa
    import traceback
    traceback.print_exc()
    errors.append("Asset propre : %s: %s" % (type(e).__name__, e))

# Audit de sécurité du code (dev/audit_code.py) : perte de scène, Ctrl+Z, sélection vide, scriptJobs,
# fichiers, recettes qui bloquent... + auto-test (chaque règle doit voir son bug). Méthode : skill audit-securite.
try:
    import audit_code as _AC
    for _e in _AC.selftest():
        errors.append(u"audit code (auto-test) : %s" % _e)
    for _rel, _ln, _rule, _msg in _AC.run(verbose=False):
        errors.append(u"audit code %s %s:%d : %s -> %s" % (_rule, _rel, _ln, _msg, _AC.REMEDE.get(_rule, u"")))
except Exception as e:  # noqa
    errors.append("audit code : %s: %s" % (type(e).__name__, e))

# 7. fumee UI : chaque fenetre Qt se construit (PySide2 ou PySide6 hors Maya)
try:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from jerem_toolbox.core.qt import QtWidgets as _QW
    _app = _QW.QApplication.instance() or _QW.QApplication([])
    from jerem_toolbox.ui import main_window as _mw
    _w = _mw.MainWindow()
    for _row in range(_w.sidebar.count()):
        _w.sidebar.setCurrentRow(_row)
    _w.search.setText("pivot")
    for _t in registry.all_tools():
        _w._show_help(_t)
    _w.close()
    for _t in registry.TOOLS:
        _mod = importlib.import_module(_t.module)
        _src = open(os.path.join(ROOT, *_t.module.split(".")) + ".py", encoding="utf-8").read()
        if "ToolDialog" not in _src:
            continue                      # outils integres en fenetres cmds : non testables ici
        try:
            _d = getattr(_mod, _t.entry)()
            if _d is not None:
                _d.close()
        except Exception as e:  # noqa
            errors.append("UI %s : %s: %s" % (_t.id, type(e).__name__, e))
    # Assign+ = porte unique (v0.16) : chaque onglet se construit, intégré, sans en-tête en double
    try:
        from jerem_toolbox.tools.shading import assign_plus as _ap
        _d = _ap.show("library")
        check(_d.modes.currentIndex() == 2 and "library" in _d._embedded, "Assign+ : onglet Bibliothèque")
        _d.modes.setCurrentIndex(1)
        check("by_name" in _d._embedded and _d._embedded["by_name"].embedded, "Assign+ : onglet Par nom")
        check(_d.repair.isChecked() and _d.more_btn.isVisibleTo(_d), "Assign+ : réglages dans ⋯")
        check(_ap.mode_index("zzz") == 0, "Assign+ : mode inconnu -> Sélection")
        _d.close()
    except Exception as e:  # noqa
        errors.append("UI Assign+ onglets : %s: %s" % (type(e).__name__, e))
    # Audit UI/UX automatique (v0.17.1) : champs écrasés, textes coupés, débordements, Entrée qui
    # déclenche un bouton, anglais, contrastes... dans CHAQUE fenêtre, chaque onglet, et la fenêtre
    # principale à 640 et 420 px. Rapport complet : python dev/audit_ui.py
    import audit_ui as _audit
    _n_err, _n_warn, _res = _audit.run(errors_only=True, verbose=False)
    for _tid, _items in sorted(_res.items()):
        for _sev, _code, _msg in _items:
            if _sev == "E":
                errors.append(u"audit UI %s %s : %s" % (_tid, _code, _msg))
    # Test singe (v0.18.2) : clique chaque bouton / liste / onglet / menu ⋯ de chaque fenêtre et
    # bloque sur toute erreur Python de code (les erreurs dues à la fausse scène sont ignorées).
    # Lancé en DERNIER : il neutralise les boîtes de dialogue. Rapport : python dev/monkey_ui.py
    import monkey_ui as _monkey
    _nb, _rep = _monkey.run(verbose=False)
    for _tid, _items in sorted(_rep.items()):
        for _kind, _label, _msg, _tb in _items:
            if _kind == "bug":
                errors.append(u"singe %s %s : %s" % (_tid, _label, _msg))
except ImportError:
    print("(PySide absent : test UI saute)")
except Exception as e:  # noqa
    errors.append("UI fenetre principale : %s: %s" % (type(e).__name__, e))

if errors:
    print("ECHEC (%d)" % len(errors))
    for e in errors:
        print("  - " + e)
    sys.exit(1)
print("OK : %d outils, %d actions, imports et tests purs valides." % (
    len(registry.TOOLS), len(registry.QUICK_ACTIONS)))
