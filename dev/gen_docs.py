# -*- coding: utf-8 -*-
"""
Genere la documentation des outils a partir du registry (hors Maya) :

    docs/TOOLS.md     lisible sur GitHub
    docs/index.html   ouverte par le bouton "Documentation" de la toolbox

    python dev/gen_docs.py

Ne jamais editer ces deux fichiers a la main : modifier registry.py puis relancer.
"""
from __future__ import print_function

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import jerem_toolbox  # noqa: E402
from jerem_toolbox import registry  # noqa: E402

LEVEL = {"safe": u"🟢 Sûr - ne détruit rien",
         "edit": u"🟠 Modifie la scène - Ctrl+Z annule tout le clic",
         "danger": u"🔴 Supprime / fusionne - fais un Save +1 avant"}
LEVEL_HTML = {"safe": ("#6CC17A", u"SÛR"), "edit": ("#E5A54B", u"MODIFIE"),
              "danger": ("#E06C75", u"SAUVEGARDE AVANT")}


def anchor(tool):
    return tool.id.replace("_", "-")


def markdown():
    L = []
    L.append(u"# Jerem Toolbox - les outils (v%s)\n" % jerem_toolbox.__version__)
    L.append(u"> Fichier généré par `dev/gen_docs.py` depuis `jerem_toolbox/registry.py`. "
             u"Ne pas éditer à la main.\n")
    L.append(u"Chaque fiche répond à trois questions : **ce que ça fait**, **quand l'utiliser**, "
             u"**comment**. Dans Maya, la même fiche s'affiche avec le bouton **?** de chaque outil.\n")
    L.append(u"| Pastille | Sens |\n|---|---|")
    for k in ("safe", "edit", "danger"):
        head, _, tail = LEVEL[k].partition(" - ")
        L.append(u"| %s | %s |" % (head, tail))
    L.append(u"")
    L.append(u"## Sommaire\n")
    for c in registry.CATEGORIES:
        L.append(u"- **%s** - %s" % (c.name, c.tagline))
        for t in registry.tools_in(c.id):
            L.append(u"  - [%s](#%s) - %s" % (t.name, anchor(t), t.short))
    L.append(u"- **Actions rapides** (barre du haut)")
    for t in registry.QUICK_ACTIONS:
        L.append(u"  - %s - %s" % (t.name, t.short))
    L.append(u"- **Barre VUE** (bascules du viewport)")
    for t in registry.VIEW_ACTIONS:
        L.append(u"  - %s - %s" % (t.name, t.short))
    L.append(u"- **Barre MAYA** : raccourcis vers les fenêtres de Maya")
    L.append(u"")
    for c in registry.CATEGORIES:
        L.append(u"---\n\n## %s\n\n_%s_\n" % (c.name, c.tagline))
        for t in registry.tools_in(c.id):
            L.append(u'<a id="%s"></a>\n' % anchor(t))
            L.append(u"### <img src=\"../jerem_toolbox/resources/icons/%s.png\" width=\"22\"> %s\n"
                     % (t.icon, t.name))
            L.append(u"%s\n" % t.short)
            L.append(u"- **Niveau** : %s" % LEVEL[t.level])
            L.append(u"- **Quand l'utiliser** : %s" % t.when)
            L.append(u"- **Comment** :\n")
            for line in t.how.split("\n"):
                L.append(u"  %s  " % line)
            L.append(u"")
            if t.notes:
                L.append(u"> **À savoir** : %s\n" % t.notes)
            L.append(u"<sub>Module `%s` · origine : %s</sub>\n" % (t.dotted, t.origin or "-"))
    L.append(u"---\n\n## Actions rapides\n")
    L.append(u"Boutons de la barre du haut : un clic, sur la sélection, un seul Ctrl+Z.\n")
    L.append(u"| Action | Ce que ça fait | Quand |\n|---|---|---|")
    for t in registry.QUICK_ACTIONS:
        L.append(u"| **%s** | %s | %s |" % (t.name, t.short, t.when))
    L.append(u"")
    L.append(u"## Barre VUE\n")
    L.append(u"Bascules du viewport actif (ou de toutes les vues si aucune n'a le focus).\n")
    L.append(u"| Bouton | Ce que ça fait | Quand |\n|---|---|---|")
    for t in registry.VIEW_ACTIONS:
        L.append(u"| **%s** | %s | %s |" % (t.name, t.short, t.when))
    L.append(u"")
    L.append(u"## Barre MAYA\n")
    L.append(u"Ouvre directement les fenêtres de Maya les plus utilisées. Le bouton **Plus** "
             u"donne accès aux autres.\n")
    L.append(u"| Bouton | Fenêtre |\n|---|---|")
    import re as _re
    src = open(os.path.join(ROOT, "jerem_toolbox", "ui", "maya_windows.py"), encoding="utf-8").read()
    for m in _re.finditer(r'\("(\w+)", u"([^"]+)", "win_\w+", u"([^"]+)"', src):
        L.append(u"| **%s** | %s |" % (m.group(2), m.group(3)))
    for m in _re.finditer(r'\("(\w+)", u"([^"]+)", u"([^"]+)",\s*\n\s*\[', src):
        L.append(u"| Plus > %s | %s |" % (m.group(2), m.group(3)))
    L.append(u"")
    L.append(u"## Clic droit sur un outil\n")
    L.append(u"- **Ajouter à l'étagère JeremToolbox** : un bouton de shelf avec l'icône de l'outil.")
    L.append(u"- **Assigner un raccourci clavier** : ex. Ctrl+Alt+D. Le jeu de raccourcis de Maya "
             u"n'est jamais modifié : un jeu « JeremToolbox_Hotkeys » (copie du défaut) est créé.")
    L.append(u"- **Copier la commande Python** : `jerem_toolbox.run(\"id\")`, pour tes scripts.\n")
    return u"\n".join(L)


HTML_HEAD = u"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Jerem Toolbox - Documentation</title>
<style>
:root{--bg:#2b2b2b;--panel:#333;--card:#3a3a3a;--text:#e6e6e6;--dim:#a8a8a8;--line:#474747}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:14px/1.55 "Segoe UI",system-ui,-apple-system,sans-serif}
header{display:flex;gap:12px;align-items:center;padding:16px 24px;background:#232323;
border-bottom:1px solid #1a1a1a;position:sticky;top:0;z-index:2}
header img{width:34px}header h1{font-size:18px;margin:0;letter-spacing:1px}
header span{color:#7a7a7a}header input{margin-left:auto;background:#1e1e1e;border:1px solid var(--line);
color:var(--text);border-radius:14px;padding:7px 14px;width:280px;max-width:45vw}
main{max-width:980px;margin:0 auto;padding:20px 16px 60px}
nav{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 18px}
nav a{color:var(--text);text-decoration:none;background:var(--panel);border:1px solid var(--line);
border-radius:16px;padding:4px 12px;font-size:13px}
h2{margin:34px 0 4px;font-size:20px}.tag{color:var(--dim);margin:0 0 14px}
.card{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--c);
border-radius:10px;padding:14px 16px;margin:12px 0;display:grid;grid-template-columns:48px 1fr;gap:14px}
.card img{width:48px;height:48px}.card h3{margin:0;font-size:16px;display:flex;gap:10px;
align-items:center;flex-wrap:wrap}.badge{font-size:10px;font-weight:700;border:1px solid;
border-radius:9px;padding:1px 8px}.short{color:#cfcfcf;margin:4px 0 8px}
dl{margin:0}dt{color:var(--dim);font-size:12px;text-transform:uppercase;letter-spacing:.5px;margin-top:8px}
dd{margin:2px 0 0}.note{background:#2c2c2c;border-left:3px solid #E5A54B;padding:6px 10px;
margin-top:10px;border-radius:4px}.origin{color:#777;font-size:11px;margin-top:8px}
table{border-collapse:collapse;width:100%;margin-top:8px}td,th{border-bottom:1px solid var(--line);
padding:6px 8px;text-align:left;vertical-align:top}th{color:var(--dim);font-weight:600}
@media(max-width:600px){.card{grid-template-columns:1fr}header input{width:100%;max-width:none}
header{flex-wrap:wrap}}
</style></head><body>
"""


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def html():
    icons = "../jerem_toolbox/resources/icons/"
    H = [HTML_HEAD]
    H.append(u'<header><img src="%slogo.png" alt=""><h1>JEREM TOOLBOX</h1><span>v%s</span>'
             u'<input id="q" placeholder="Rechercher un outil..." oninput="filt(this.value)"></header><main>'
             % (icons, jerem_toolbox.__version__))
    H.append(u"<p>Survole, lis <b>quand l'utiliser</b>, clique. Pastilles : "
             u"<b style='color:#6CC17A'>SÛR</b> ne détruit rien · <b style='color:#E5A54B'>MODIFIE</b> "
             u"annulable par Ctrl+Z · <b style='color:#E06C75'>SAUVEGARDE AVANT</b> supprime ou fusionne.</p>")
    H.append(u"<nav>" + u"".join(u'<a href="#cat-%s" style="border-color:%s">%s</a>' % (c.id, c.color, c.name)
                                 for c in registry.CATEGORIES) + u'<a href="#quick">Actions rapides</a></nav>')
    for c in registry.CATEGORIES:
        H.append(u'<h2 id="cat-%s" style="color:%s">%s</h2><p class="tag">%s</p>' % (c.id, c.color, c.name, c.tagline))
        for t in registry.tools_in(c.id):
            col, lab = LEVEL_HTML[t.level]
            how = u"<br>".join(esc(x) for x in t.how.split("\n"))
            note = u'<div class="note"><b>À savoir :</b> %s</div>' % esc(t.notes) if t.notes else u""
            H.append(
                u'<div class="card" id="%s" style="--c:%s" data-s="%s"><img src="%s%s.png" alt="">'
                u'<div><h3>%s <span class="badge" style="color:%s;border-color:%s">%s</span></h3>'
                u'<div class="short">%s</div><dl><dt>Quand l\'utiliser</dt><dd>%s</dd>'
                u'<dt>Comment</dt><dd>%s</dd></dl>%s<div class="origin">Module %s · origine : %s</div>'
                u'</div></div>' % (anchor(t), c.color, esc((t.name + " " + t.short + " " + t.keywords).lower()),
                                   icons, t.icon, esc(t.name), col, col, lab, esc(t.short), esc(t.when),
                                   how, note, t.dotted, esc(t.origin or "-")))
    H.append(u'<h2 id="quick">Actions rapides</h2><p class="tag">Barre du haut de la toolbox : un clic, '
             u'sur la sélection, un seul Ctrl+Z.</p><table><tr><th></th><th>Action</th><th>Ce que ça fait</th>'
             u'<th>Quand</th></tr>')
    for t in registry.QUICK_ACTIONS:
        H.append(u'<tr><td><img src="%s%s.png" width="22" alt=""></td><td><b>%s</b></td><td>%s</td><td>%s</td></tr>'
                 % (icons, t.icon, esc(t.name), esc(t.short), esc(t.when)))
    H.append(u"</table></main><script>function filt(q){q=q.toLowerCase();document.querySelectorAll"
             u"('.card').forEach(function(c){c.style.display=c.dataset.s.indexOf(q)<0?'none':''})}</script>"
             u"</body></html>")
    return u"".join(H)


def main():
    docs = os.path.join(ROOT, "docs")
    if not os.path.isdir(docs):
        os.makedirs(docs)
    with io.open(os.path.join(docs, "TOOLS.md"), "w", encoding="utf-8") as f:
        f.write(markdown())
    with io.open(os.path.join(docs, "index.html"), "w", encoding="utf-8") as f:
        f.write(html())
    print("docs/TOOLS.md + docs/index.html : %d outils, %d actions rapides"
          % (len(registry.TOOLS), len(registry.QUICK_ACTIONS)))
    try:                                   # aperçu interactif (v0.17), toujours à jour du registre
        import gen_ui_mock
        gen_ui_mock.build(os.path.join(docs, "apercu_interface.html"), False)
    except Exception as e:  # noqa
        print("  ! aperçu interactif non régénéré : %s" % e)


if __name__ == "__main__":
    main()
