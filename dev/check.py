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
"""
from __future__ import print_function

import ast
import importlib
import io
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

# 3 imports
for root, _, files in os.walk(os.path.join(ROOT, "jerem_toolbox")):
    for f in files:
        if f.endswith(".py"):
            rel = os.path.relpath(os.path.join(root, f), ROOT)[:-3].replace(os.sep, ".")
            if rel.endswith("__init__"):
                rel = rel[:-9]
            try:
                importlib.import_module(rel)
            except Exception as e:  # noqa
                errors.append("import %s : %s: %s" % (rel, type(e).__name__, e))

# 4 fonctions pures
from jerem_toolbox.core import naming, colorspace  # noqa: E402
check(naming.decode_fbxasc("Wall_07FBXASC04508") == "Wall_07-08", "decode_fbxasc")
check(naming.clean_import_name("pasted__ns:Barrel12", True) == "Barrel", "clean_import_name")
check(naming.strip_trailing_digits("Rock_01") == "Rock_01", "padded digits gardes")
check(naming.strip_trailing_digits("A01") == "A01", "A01 garde")
check(naming.legalize("my rock-02") == "my_rock_02", "legalize")
check(naming.numbered("Rock", 3) == "Rock_03", "numbered")
for name, role in (("Wood_BaseColor.1001.exr", "color"), ("Wood_Roughness_raw.1001.exr", "data"),
                   ("MetalBridge_Metalness_1001.png", "data"), ("Bridge_Normal_OpenGL.png", "data"),
                   ("ind_wood_01_mt_albedo.jpg", "color"), ("T_Rock_D.png", "")):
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

# 5. depot public : aucun chemin studio / donnee perso
import re  # noqa: E402
FORBIDDEN = re.compile(r"(/s/prods|[A-Z]:[\\/]+VFXBOX|vfxbox/tmp|Dams_joe|sgtk|@gmail\.com)", re.I)
for root, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in (".git", "screenshots", "__pycache__")]
    for f in files:
        if not f.endswith((".py", ".json", ".md", ".html", ".txt")) or f in ("JOURNAL.md", "AMELIORATIONS.md"):
            continue
        path = os.path.join(root, f)
        if os.path.abspath(path) == os.path.abspath(__file__):
            continue
        for n, line in enumerate(io.open(path, encoding="utf-8", errors="replace"), 1):
            if FORBIDDEN.search(line):
                errors.append("chemin studio / donnee perso : %s:%d" % (os.path.relpath(path, ROOT), n))

# 6. doc a jour (sinon : python dev/gen_docs.py)
import gen_docs  # noqa: E402
with io.open(os.path.join(ROOT, "docs", "TOOLS.md"), encoding="utf-8") as fh:
    check(fh.read() == gen_docs.markdown(), "docs/TOOLS.md n'est pas a jour : python dev/gen_docs.py")

if errors:
    print("ECHEC (%d)" % len(errors))
    for e in errors:
        print("  - " + e)
    sys.exit(1)
print("OK : %d outils, %d actions, imports et tests purs valides." % (
    len(registry.TOOLS), len(registry.QUICK_ACTIONS)))
