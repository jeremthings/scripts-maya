# -*- coding: utf-8 -*-
"""
Audit de sécurité du CODE (hors Maya) : les erreurs qui coûtent cher à l'artiste.

    python dev/audit_code.py           # rapport, code de sortie 1 s'il reste un défaut
    python dev/audit_code.py --regles  # liste des règles

Lancé aussi par dev/check.py. Chaque règle vient d'un VRAI défaut trouvé un jour dans la toolbox :
quand un audit trouve un nouveau type de défaut, on ajoute une règle ici pour qu'il ne revienne jamais
(méthode : skill .claude/skills/audit-securite).

Faux positif justifié : ajouter sur la ligne visée un commentaire « # audit-ok: <raison> ».

Familles
  SCN  perte de scène / de travail     UNDO  Ctrl+Z cassé       SEL  sélection vide = toute la scène
  JOB  scriptJob orphelin              FIC  fichiers           FLUX  recette qui bloque au lieu de demander
  API  contrats internes (statuts)     PY   pièges Python
"""
from __future__ import print_function

import ast
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCAN = ("jerem_toolbox", "jerem_grunge", "labo")
OK_MARK = "audit-ok:"

REGLES = [
    ("SCN1", u"Nouvelle scène / ouverture forcée sans question avant (scène non sauvée perdue)"),
    ("SCN2", u"« Enregistrer sous » (SaveSceneAs) sans vérifier ensuite que la scène a bien été enregistrée"),
    ("UNDO1", u"Bloc d'annulation ouvert sans try/finally ni fermeture garantie à la fermeture de la fenêtre"),
    ("UNDO2", u"Plus de openChunk que de closeChunk dans le fichier"),
    ("SEL1", u"Option « seulement la sélection » sans arrêt quand la sélection est vide (repli sur la scène)"),
    ("JOB1", u"scriptJob créé sans parent= ni kill= dans le fichier (il survivrait à la fenêtre)"),
    ("FIC1", u"Suppression de fichier / dossier hors try (un fichier verrouillé ferait planter l'outil)"),
    ("FLUX1", u"Étape de recette qui s'arrête en demandant de renseigner / faire d'abord (il faut proposer)"),
    ("API1", u"Étape de recette : statut inconnu (ok, warn, stop, error, skip)"),
    ("API2", u"self.status(..., niveau) : niveau inconnu (ok, warn, error, info)"),
    ("PY1", u"except: nu (attrape aussi Ctrl+C / la sortie de Maya, cache les vrais bugs)"),
    ("PY2", u"Fonction qui renvoie tantôt N valeurs, tantôt rien, et un appel « a, b = f() » (plante à l'annulation)"),
]
# quoi faire, affiché avec chaque défaut : l'audit doit dire comment réparer, pas seulement crier
REMEDE = {
    "SCN1": u"passer par maya_utils.new_scene_safely() ou demander (modified=True) avant",
    "SCN2": u"après SaveSceneAs(), relire cmds.file(q=True, sceneName=True) et s'arrêter si vide",
    "UNDO1": u"try/finally autour, ou fermer le bloc dans closeEvent (modèle : Fog 3D _drag_end)",
    "UNDO2": u"chaque openChunk doit avoir son closeChunk (finally)",
    "SEL1": u"si la sélection est vide : return \"warn\", u\"rien de sélectionné, étape sautée\"",
    "JOB1": u"scriptJob(..., parent=FENÊTRE) ou kill dans closeEvent",
    "FIC1": u"try / except OSError : message clair, l'outil continue",
    "FLUX1": u"ouvrir le sélecteur / poser la question, puis retenir la réponse",
    "API1": u"statuts permis : ok, warn, stop, error, skip",
    "API2": u"niveaux permis : ok, warn, error, info",
    "PY1": u"except Exception:",
    "PY2": u"tester le résultat avant de le découper (r = f() ; if not r: return)",
}
STEP_STATUS = {"ok", "warn", "stop", "error", "skip"}
STATUS_LEVELS = {"ok", "warn", "error", "info"}


def _files():
    for top in SCAN:
        base = os.path.join(ROOT, top)
        for d, _dirs, files in os.walk(base):
            if "__pycache__" in d:
                continue
            for f in sorted(files):
                if f.endswith(".py"):
                    yield os.path.join(d, f)


def _parents(tree):
    par = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            par[child] = node
    return par


def _inside(node, par, kinds):
    while node in par:
        node = par[node]
        if isinstance(node, kinds):
            return node
    return None


def _func_of(node, par):
    return _inside(node, par, (ast.FunctionDef,))


def _call_name(call):
    f = call.func
    if isinstance(f, ast.Attribute):
        return f.attr
    if isinstance(f, ast.Name):
        return f.id
    return ""


def _kw(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k.value
    return None


def _const(v):
    """Valeur d'une constante (Python 3.7 à 3.14), sinon un marqueur."""
    if v.__class__.__name__ in ("Constant", "NameConstant", "Str"):
        return v.value if hasattr(v, "value") else getattr(v, "s", None)
    return _const


def _true(v):
    return v is not None and _const(v) is True


def _str(v):
    c = _const(v)
    return c if isinstance(c, str) else None


def audit_file(path, root=ROOT):
    """[(fichier, ligne, règle, message)] pour un fichier."""
    rel = os.path.relpath(path, root).replace("\\", "/")
    src = io.open(path, encoding="utf-8").read()
    lines = src.split("\n")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [(rel, e.lineno or 0, "PY0", u"syntaxe : %s" % e)]
    par = _parents(tree)
    out = []

    def add(node_or_line, rule, msg):
        ln = node_or_line if isinstance(node_or_line, int) else node_or_line.lineno
        if OK_MARK in lines[ln - 1]:
            return
        out.append((ln, rule, msg))

    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}

    def fsrc(fn):
        return "\n".join(lines[fn.lineno - 1:getattr(fn, "end_lineno", fn.lineno + 200)]) if fn else ""

    opens = closes = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            add(node, "PY1", u"except: nu -> except Exception:")
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node)
        fn = _func_of(node, par)
        # ------------------------------------------------ SCN1
        if name == "file" and (_true(_kw(node, "new")) or _true(_kw(node, "open"))) and _true(_kw(node, "force")):
            body = fsrc(fn)
            before = "\n".join(lines[max(0, (fn.lineno if fn else 1) - 1):node.lineno])
            asks = re.search(r"modified=True|QMessageBox|confirmDialog|confirm\(|standalone", before)
            if not asks and not (fn and fn.name in ("_worker",)):
                add(node, "SCN1", u"cmds.file(new/open, force=True) sans question dans %s()" % (
                    fn.name if fn else "?"))
            del body
        # ------------------------------------------------ SCN2
        if name == "SaveSceneAs":
            after = "\n".join(lines[node.lineno:node.lineno + 8])
            if not re.search(r"sceneName=True|modified=True", after):
                add(node, "SCN2", u"SaveSceneAs() : vérifier ensuite sceneName / modified (annulé ?)")
        # ------------------------------------------------ UNDO1
        if name == "undoInfo":
            if _true(_kw(node, "openChunk")):
                opens += 1
                guarded = _inside(node, par, (ast.Try,)) is not None
                nxt = "\n".join(lines[node.lineno:node.lineno + 4])
                if not guarded and "try:" not in nxt and "undo_chunk" not in (fn.name if fn else ""):
                    ce = funcs.get("closeEvent")
                    called = set(_call_name(c) for c in ast.walk(ce) if isinstance(c, ast.Call)) if ce else set()
                    closers = [f for f in called if f in funcs and "closeChunk" in fsrc(funcs[f])]
                    if not closers:
                        add(node, "UNDO1", u"openChunk dans %s() : ni try/finally, ni fermeture dans closeEvent" % (
                            fn.name if fn else "?"))
            if _true(_kw(node, "closeChunk")):
                closes += 1
        # ------------------------------------------------ JOB1
        if name == "scriptJob" and any(k.arg in ("event", "e", "attributeChange", "ac", "conditionChange",
                                                 "idleEvent", "ie", "timeChange", "tc") for k in node.keywords):
            if _kw(node, "parent") is None and "kill=" not in src:
                add(node, "JOB1", u"scriptJob sans parent= et aucun kill= dans le fichier")
        # ------------------------------------------------ FIC1
        if name in ("remove", "unlink", "rmtree", "rmdir") and isinstance(node.func, ast.Attribute) and \
                isinstance(node.func.value, ast.Name) and node.func.value.id in ("os", "shutil"):
            if _inside(node, par, (ast.Try,)) is None:
                add(node, "FIC1", u"%s.%s hors try" % (node.func.value.id, name))
        # ------------------------------------------------ API2
        if name == "status" and isinstance(node.func, ast.Attribute) and len(node.args) >= 2:
            lv = _str(node.args[1])
            if lv is not None and lv not in STATUS_LEVELS:
                add(node, "API2", u"niveau de statut inconnu « %s »" % lv)
    # ------------------------------------------------ PY2
    mixed = set()
    for fn in funcs.values():
        rets = [r for r in ast.walk(fn) if isinstance(r, ast.Return) and _func_of(r, par) is fn]
        if any(isinstance(r.value, ast.Tuple) for r in rets) and \
                any(r.value is None or _const(r.value) is None for r in rets):
            mixed.add(fn.name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple) \
                and isinstance(node.value, ast.Call) and _call_name(node.value) in mixed \
                and isinstance(node.value.func, ast.Name):
            add(node, "PY2", u"« ... = %s() » : %s() peut renvoyer None" % (
                _call_name(node.value), _call_name(node.value)))
    if opens > closes:
        add(1, "UNDO2", u"%d openChunk pour %d closeChunk" % (opens, closes))

    # ------------------------------------------------ étapes de recette (chains.py)
    if rel.endswith("pipeline/chains.py"):
        for fn in funcs.values():
            if not fn.name.startswith("_s_"):
                continue
            body = fsrc(fn)
            if "only_selection" in body and not re.search(r"sautée|_need_sel|scope_from_selection", body):
                add(fn, "SEL1", u"%s() : « only_selection » sans arrêt sur sélection vide" % fn.name)
            for r in ast.walk(fn):
                if not isinstance(r, ast.Return) or not isinstance(r.value, ast.Tuple) or not r.value.elts:
                    continue
                st = _str(r.value.elts[0])
                if st is not None and st not in STEP_STATUS:
                    add(r, "API1", u"%s() renvoie le statut « %s »" % (fn.name, st))
                msg = _str(r.value.elts[1]) if len(r.value.elts) > 1 else None
                if st == "stop" and msg and re.search(u"renseigne|d'abord", msg, re.IGNORECASE):
                    add(r, "FLUX1", u"%s() : « %s » -> proposer (sélecteur, question) au lieu d'arrêter" % (
                        fn.name, msg[:50]))
    return [(rel, ln, rule, msg) for ln, rule, msg in sorted(out)]


# ------------------------------------------------------------------ auto-test : chaque règle VOIT son bug
# (mauvais code -> détecté ; même code réparé -> silence). Une règle aveugle fait échouer check.py.
CAS = [
    ("SCN1", "def f():\n    cmds.file(new=True, force=True)\n",
     "def f():\n    if cmds.file(query=True, modified=True):\n        return\n    cmds.file(new=True, force=True)\n"),
    ("SCN2", "def f():\n    cmds.SaveSceneAs()\n    cmds.file(new=True, force=True)  # audit-ok: test\n",
     "def f():\n    cmds.SaveSceneAs()\n    if not cmds.file(query=True, sceneName=True):\n        return\n"),
    ("UNDO1", "def f():\n    cmds.undoInfo(openChunk=True)\n    g()\n    cmds.undoInfo(closeChunk=True)\n",
     "def f():\n    cmds.undoInfo(openChunk=True)\n    try:\n        g()\n    finally:\n"
     "        cmds.undoInfo(closeChunk=True)\n"),
    ("JOB1", "def f():\n    cmds.scriptJob(event=['SelectionChanged', g])\n",
     "def f():\n    cmds.scriptJob(event=['SelectionChanged', g], parent='WIN')\n"),
    ("FIC1", "import os\ndef f(p):\n    os.remove(p)\n",
     "import os\ndef f(p):\n    try:\n        os.remove(p)\n    except OSError:\n        pass\n"),
    ("API2", "def f(self):\n    self.status(u'x', 'warning')\n", "def f(self):\n    self.status(u'x', 'warn')\n"),
    ("PY1", "try:\n    g()\nexcept:\n    pass\n", "try:\n    g()\nexcept Exception:\n    pass\n"),
    # le bug du labo Grunge perfs (2026-12-08) : Annuler faisait planter « sh, objs, cam = scene() »
    ("PY2", "def scene():\n    if annule():\n        return\n    return 1, 2, 3\n\ndef lancer():\n"
            "    sh, objs, cam = scene()\n",
     "def scene():\n    if annule():\n        return\n    return 1, 2, 3\n\ndef lancer():\n"
     "    r = scene()\n    if not r:\n        return\n    sh, objs, cam = r\n"),
]
CAS_CHAINS = [
    ("SEL1", "def _s_x(p):\n    roots = sel() if p.get('only_selection') else None\n    return 'ok', u'x'\n",
     "def _s_x(p):\n    roots = sel() if p.get('only_selection') else None\n    if not roots:\n"
     "        return 'warn', u'rien de sélectionné, étape sautée'\n    return 'ok', u'x'\n"),
    ("FLUX1", "def _s_x(p):\n    return 'stop', u\"aucun dossier (renseigne-le dans l'étape)\"\n",
     "def _s_x(p):\n    return 'stop', u'aucun dossier choisi : rien exporté'\n"),
    ("API1", "def _s_x(p):\n    return 'fini', u'x'\n", "def _s_x(p):\n    return 'ok', u'x'\n"),
]


def selftest():
    """[messages d'échec] : une règle qui rate son bug, ou qui crie sur le code réparé."""
    import tempfile
    errs = []
    d = tempfile.mkdtemp()
    sub = os.path.join(d, "pipeline")
    os.makedirs(sub)
    try:
        for cas, nom in ((CAS, "x.py"), (CAS_CHAINS, os.path.join("pipeline", "chains.py"))):
            for rule, bad, good in cas:
                for code, want in ((bad, True), (good, False)):
                    path = os.path.join(d, nom)
                    with io.open(path, "w", encoding="utf-8") as f:
                        f.write(code)
                    got = any(r[2] == rule for r in audit_file(path, root=d))
                    if got != want:
                        errs.append(u"%s %s" % (rule, u"ne voit pas son bug" if want else u"crie sur le code réparé"))
    finally:
        import shutil
        shutil.rmtree(d, ignore_errors=True)
    return errs


def run(verbose=True):
    res = []
    for f in _files():
        res.extend(audit_file(f))
    if verbose:
        for rel, ln, rule, msg in res:
            print(u"%-6s %s:%d  %s" % (rule, rel, ln, msg))
            if rule in REMEDE:
                print(u"       -> %s" % REMEDE[rule])
        print(u"Audit code : %d fichier(s), %d défaut(s), %d règle(s)." % (
            len(list(_files())), len(res), len(REGLES)))
    return res


if __name__ == "__main__":
    st = selftest()
    for e in st:
        print(u"AUTO-TEST  " + e)
    if "--regles" in sys.argv:
        for rid, txt in REGLES:
            print(u"%-6s %s" % (rid, txt))
        sys.exit(0)
    sys.exit(1 if (run() or st) else 0)
