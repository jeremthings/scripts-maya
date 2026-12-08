# -*- coding: utf-8 -*-
"""
Labo - la zone d'essai : TES scripts (.py / .mel) lancés depuis la toolbox, sans les intégrer.

    Un script à tester, un vieux script utile une fois par mois, un script d'un collègue :
    dépose-le dans ton dossier Labo (Paramètres > Dossiers > Labo, ou [Ouvrir le dossier]).
    Il apparaît dans la liste, avec sa description (docstring ou premières lignes de commentaire).

    [LANCER]                un clic = un Ctrl+Z pour ce que le script fait dans la scène
                            (si ses commandes sont annulables) ; erreur affichée, Maya protégé
    [Ajouter à l'étagère]   bouton qui lance le script sans ouvrir la toolbox
    [Éditer]                ouvre le fichier dans ton éditeur
    [+ Nouveau script]      modèle prêt à remplir (description, sélection, undo)

Les scripts du Labo ne sont PAS vérifiés par la toolbox (statut 🧪) : quand un script devient
indispensable, il passe par l'entonnoir et devient un vrai outil (doc, tests, nomenclature).

Dépôt public : tes scripts restent dans TON dossier (jamais dans le dépôt). Le dépôt ne livre
qu'un exemple, dans labo/ à la racine.
"""
from __future__ import print_function

import io
import os
import re
import time

TOOL = "Labo"
EXTENSIONS = (".py", ".mel")
HERE = os.path.dirname(os.path.abspath(__file__))
REPO_LABO = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "labo")

TEMPLATE = u'''# -*- coding: utf-8 -*-
"""
{name} - une ligne : ce que fait le script.

Quand : dans quelle situation le lancer.
Comment : sélectionne ..., puis lance.
"""
import maya.cmds as cmds

sel = cmds.ls(selection=True, long=True) or []
if not sel:
    cmds.warning("[{name}] Sélectionne quelque chose d'abord.")
else:
    for node in sel:
        print(node)        # ton code ici
    print("[{name}] %d objet(s) traité(s)." % len(sel))
'''


# =========================================================================== pur (testé)
def describe(text, filename):
    """(titre, description) d'un script : docstring Python, sinon premiers commentaires (# ou //)."""
    title = os.path.splitext(os.path.basename(filename))[0].replace("_", " ")
    desc = u""
    m = re.search(r'^\s*(?:#[^\n]*\n|\s)*[rRuU]?("""|\'\'\')(.*?)\1', text, re.S)
    if m and filename.lower().endswith(".py"):
        desc = m.group(2).strip()
    else:
        lines = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                if lines:
                    break
                continue
            if s.startswith(("#", "//")):
                s = s.lstrip("#/").strip()
                if s and not s.startswith(("-*-", "!")):
                    lines.append(s)
            else:
                break
        desc = u"\n".join(lines)
    if desc:
        first = desc.splitlines()[0].strip()
        if " - " in first and len(first.split(" - ")[0]) < 40:
            title, desc_first = first.split(" - ", 1)
            desc = u"\n".join([desc_first] + desc.splitlines()[1:]).strip()
    return title.strip(), desc


def unwrap(desc):
    """Recolle les lignes coupées d'un paragraphe (les retours voulus restent : ligne vide,
    « Quand : », « Comment : », listes)."""
    return re.sub(r"(?<=\S)\n(?!\n|\s*(?:Quand|Comment|Note|Attention|-|\*|\d+\.)\b)(?=\S)", " ", desc or u"")


def safe_filename(name):
    base = re.sub(r"[^\w\-]+", "_", name, flags=re.UNICODE).strip("_") or "mon_script"
    return base + ".py"


# =========================================================================== fichiers
def labo_dir():
    """Dossier Labo de l'artiste (Paramètres > Dossiers), créé au besoin."""
    from jerem_toolbox.core import prefs, settings
    d = settings.get("labo_dir") or os.path.join(prefs.user_dir(), "labo")
    d = d.replace("\\", "/")
    if not os.path.isdir(d):
        try:
            os.makedirs(d)
        except OSError:
            pass
    return d


def scripts():
    """[dict(path, name, title, desc, kind, mtime, example)] : les tiens, puis l'exemple livré."""
    out = []
    seen = set()
    for folder, example in ((labo_dir(), False), (REPO_LABO, True)):
        if not os.path.isdir(folder):
            continue
        for f in sorted(os.listdir(folder), key=lambda x: x.lower()):
            if not f.lower().endswith(EXTENSIONS) or f.startswith(("_", ".")) or f.lower() in seen:
                continue
            seen.add(f.lower())
            path = os.path.join(folder, f).replace("\\", "/")
            try:
                with io.open(path, "r", encoding="utf-8", errors="replace") as fh:
                    text = fh.read(20000)
            except (IOError, OSError):
                text = u""
            title, desc = describe(text, f)
            out.append({"path": path, "name": f, "title": title, "desc": desc,
                        "kind": os.path.splitext(f)[1].lower()[1:], "mtime": os.path.getmtime(path),
                        "example": example})
    return out


def new_script(name):
    path = os.path.join(labo_dir(), safe_filename(name))
    if os.path.exists(path):
        raise IOError(u"%s existe déjà." % os.path.basename(path))
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE.replace("{name}", os.path.splitext(os.path.basename(path))[0]))
    return path


# =========================================================================== Maya
def run(path):
    """Lance un script du Labo dans un bloc d'undo. Retourne (ok, message, secondes)."""
    import runpy
    import traceback
    import maya.cmds as cmds
    import maya.mel as mel
    t0 = time.time()
    cmds.undoInfo(openChunk=True, chunkName="jtbLabo")
    try:
        if path.lower().endswith(".mel"):
            mel.eval('source "%s";' % path.replace("\\", "/"))
        else:
            runpy.run_path(path, run_name="__main__")
        ok, msg = True, u"terminé"
    except SystemExit:
        ok, msg = True, u"terminé (sys.exit)"
    except Exception as e:  # noqa - un script d'essai ne doit jamais casser Maya
        traceback.print_exc()
        ok, msg = False, u"%s: %s" % (type(e).__name__, e)
    finally:
        cmds.undoInfo(closeChunk=True)
    dt = time.time() - t0
    print(u"[Labo] %s -> %s (%.1f s)" % (os.path.basename(path), msg, dt))
    return ok, msg, dt


def run_by_name(name):
    """jerem_toolbox.run_labo("mon_script.py") : depuis l'étagère ou un raccourci."""
    from jerem_toolbox.core.maya_utils import info, warn
    for s in scripts():
        if s["name"] == name or s["title"] == name:
            ok, msg, _dt = run(s["path"])
            (info if ok else warn)(u"Labo : %s -> %s" % (s["title"], msg), TOOL)
            return ok
    warn(u"Script Labo introuvable : %s (dossier : %s)" % (name, labo_dir()), TOOL)
    return False


def add_to_shelf(script):
    from jerem_toolbox.core import shortcuts
    shortcuts.add_command_to_shelf(u"🧪 " + script["title"], script["desc"].splitlines()[0] if script["desc"]
                                   else script["title"], "labo",
                                   "import jerem_toolbox\njerem_toolbox.run_labo(%r)" % script["name"])


def open_path(path):
    from jerem_toolbox.tools.pipeline import workflow
    workflow.open_path(path)


# =========================================================================== UI
def show():
    from jerem_toolbox.core.qt import QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label, row

    class Labo(ToolDialog):
        TOOL_ID = "labo"
        DEFAULT_SIZE = (720, 560)

        def build(self, layout):
            self.items = []
            self.where = label(u"", "faint")
            layout.addWidget(self.where)
            split = QtWidgets.QHBoxLayout()
            left = QtWidgets.QVBoxLayout()
            self.filter = QtWidgets.QLineEdit()
            self.filter.setPlaceholderText(u"Filtrer...")
            self.filter.textChanged.connect(lambda *_: self._fill())
            left.addWidget(self.filter)
            self.list = QtWidgets.QListWidget()
            self.list.setMinimumWidth(240)
            self.list.currentRowChanged.connect(self._pick)
            self.list.itemDoubleClicked.connect(lambda *_: self._run())
            left.addWidget(self.list, 1)
            left.addLayout(row(button(u"+ Nouveau script", self._new, kind="flat"),
                               button(u"Ouvrir le dossier", lambda: open_path(labo_dir()), kind="flat")))
            split.addLayout(left)
            right = QtWidgets.QVBoxLayout()
            self.title = label(u"", "h1", wrap=False)
            self.badge = label(u"🧪 Expérimental : non vérifié par la toolbox", "faint")
            self.badge.setStyleSheet("color:%s;" % style.C["edit"])
            self.desc = QtWidgets.QTextBrowser()
            self.desc.setStyleSheet("QTextBrowser{background:#262626;border:1px solid #4A4A4A;"
                                    "border-radius:4px;padding:6px;}")
            self.meta = label(u"", "faint")
            right.addWidget(self.title)
            right.addWidget(self.badge)
            right.addWidget(self.desc, 1)
            right.addWidget(self.meta)
            from jerem_toolbox.ui import fil
            self.fil = fil.creer(self, u"SCRIPT", u"SCÈNE")
            self.fil.setToolTip(u"S'anime quand un script a tourné (vert = OK, rouge = erreur). "
                                u"Paramètres > Interface > Animations pour le couper.")
            right.addWidget(self.fil)
            self.run_btn = big_button(u"LANCER", self._run,
                                      tip=u"Un seul Ctrl+Z annule ce que le script fait dans la scène "
                                          u"(si ses commandes sont annulables). Double-clic = lancer.")
            right.addWidget(self.run_btn)
            right.addLayout(row(button(u"Ajouter à l'étagère", self._shelf, kind="flat",
                                       tip=u"Un bouton 🧪 qui lance ce script sans ouvrir la toolbox."),
                                button(u"Éditer", self._edit, kind="flat", tip=u"Ouvre le fichier dans ton éditeur."),
                                None, button(u"Rafraîchir", self._reload, kind="flat")))
            split.addLayout(right, 1)
            layout.addLayout(split, 1)
            self.setAcceptDrops(True)
            self._reload()

        def _reload(self):
            self.items = scripts()
            self.where.setText(u"Dossier Labo : %s  (Paramètres > Dossiers pour le changer ; "
                               u"glisse un .py / .mel sur cette fenêtre pour l'y copier)" % labo_dir())
            self._fill()

        def _visible(self):
            f = self.filter.text().strip().lower()
            return [s for s in self.items if not f or f in (s["title"] + s["name"] + s["desc"]).lower()]

        def _fill(self):
            self.list.blockSignals(True)
            self.list.clear()
            for s in self._visible():
                it = QtWidgets.QListWidgetItem((u"[exemple] " if s["example"] else u"") + s["title"])
                it.setToolTip(s["path"])
                if s["example"]:
                    it.setForeground(QtGui.QBrush(QtGui.QColor(style.C["text_faint"])))
                self.list.addItem(it)
            self.list.blockSignals(False)
            self.list.setCurrentRow(0 if self.list.count() else -1)
            self._pick(self.list.currentRow())
            self.status(u"%d script(s) dans le Labo." % len(self.items), "info")

        def _current(self):
            vis = self._visible()
            r = self.list.currentRow()
            return vis[r] if 0 <= r < len(vis) else None

        def _pick(self, _r):
            s = self._current()
            self.run_btn.setEnabled(s is not None)
            if s is None:
                self.title.setText(u"Labo vide")
                self.desc.setPlainText(u"Dépose tes scripts .py / .mel dans le dossier Labo, ou crée-en un "
                                       u"avec [+ Nouveau script].")
                self.meta.setText(u"")
                return
            self.title.setText(s["title"])
            self.desc.setPlainText(unwrap(s["desc"]) or u"(pas de description : ajoute une docstring "
                                                         u"ou des commentaires en tête du fichier)")
            self.meta.setText(u"%s · %s · modifié le %s" % (s["name"], s["kind"].upper(),
                                                            time.strftime("%d/%m/%Y %H:%M",
                                                                          time.localtime(s["mtime"]))))

        def _run(self):
            s = self._current()
            if s is None:
                return
            ok, msg, dt = run(s["path"])
            self.fil.play(ok)
            self.status(u"%s : %s (%.1f s).%s" % (s["title"], msg, dt, u" Ctrl+Z pour annuler." if ok else
                                                   u" Détail dans le Script Editor."), "ok" if ok else "error")

        def _shelf(self):
            s = self._current()
            if s:
                add_to_shelf(s)
                self.status(u"Bouton 🧪 « %s » ajouté à l'étagère JeremToolbox." % s["title"], "ok")

        def _edit(self):
            s = self._current()
            if s:
                open_path(s["path"])

        def _new(self):
            name, ok = QtWidgets.QInputDialog.getText(self, u"Nouveau script Labo", u"Nom du script :")
            if not ok or not (name or u"").strip():
                return
            try:
                path = new_script(name.strip())
            except IOError as e:
                self.status(u"%s" % e, "warn")
                return
            self._reload()
            open_path(path)
            self.status(u"Script créé : %s (ouvert dans ton éditeur)." % os.path.basename(path), "ok")

        # glisser-déposer : copie le fichier dans le dossier Labo
        def dragEnterEvent(self, e):
            if e.mimeData().hasUrls():
                e.acceptProposedAction()

        def dropEvent(self, e):
            import shutil
            n = 0
            for url in e.mimeData().urls():
                p = url.toLocalFile()
                if os.path.isfile(p) and p.lower().endswith(EXTENSIONS):
                    dst = os.path.join(labo_dir(), os.path.basename(p))
                    if os.path.abspath(dst) != os.path.abspath(p):
                        shutil.copy2(p, dst)
                        n += 1
            self._reload()
            self.status(u"%d script(s) copié(s) dans le Labo." % n, "ok" if n else "info")

    return Labo.launch()
