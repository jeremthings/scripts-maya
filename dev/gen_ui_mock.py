# -*- coding: utf-8 -*-
"""
Aperçu INTERACTIF de la toolbox dans un navigateur, hors Maya et hors ligne (v0.17).

    python dev/gen_ui_mock.py                 -> docs/apercu_interface.html (images en chemins relatifs)
    python dev/gen_ui_mock.py --standalone F  -> F, un seul fichier (images embarquées)

Tout vient du registre (outils, catégories, questions, jargon, épingles par défaut) et de style.C :
l'aperçu suit la toolbox à chaque version. Survol = aide en bas (avec l'aperçu animé), clic = la
fenêtre de l'outil (capture réelle, dev/capture_windows.py), clic droit / molette = épingler,
étoile = favori, menus Maya ▾ / Vue ▾ / Plus ▾, recherche métier (« canette », « reste gris »).
C'est une maquette : rien ne s'exécute, aucun réseau.
"""
from __future__ import print_function

import base64
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import fake_maya  # noqa: E402
fake_maya.install()

from jerem_toolbox import registry  # noqa: E402
from jerem_toolbox.ui import pins as P  # noqa: E402
from jerem_toolbox.ui import style  # noqa: E402

ICONS = os.path.join(ROOT, "jerem_toolbox", "resources", "icons")
PREVIEWS = os.path.join(ROOT, "jerem_toolbox", "resources", "previews")
WINDOWS = os.path.join(ROOT, "docs", "img", "fenetres")


def _src(path, embed, rel_from):
    if not path or not os.path.isfile(path):
        return ""
    if embed:
        ext = os.path.splitext(path)[1].lower().lstrip(".")
        mime = {"png": "image/png", "gif": "image/gif", "jpg": "image/jpeg"}.get(ext, "image/png")
        with open(path, "rb") as fh:
            return "data:%s;base64,%s" % (mime, base64.b64encode(fh.read()).decode("ascii"))
    return os.path.relpath(path, rel_from).replace("\\", "/")


def data(embed, rel_from):
    icons = {}

    def icon(name):
        if name and name not in icons:
            icons[name] = _src(os.path.join(ICONS, name + ".png"), embed, rel_from)
        return name

    quick = set(t.id for t in registry.QUICK_ACTIONS) | set(t.id for t in registry.VIEW_ACTIONS)
    main = set(t.id for t in registry.TOOLS)
    tools = []
    for t in registry.all_tools():
        gif = os.path.join(PREVIEWS, t.id + ".gif")
        tools.append({
            "id": t.id, "name": t.name, "cat": t.category, "short": t.short, "when": t.when,
            "how": getattr(t, "how", u""), "level": t.level, "icon": icon(t.icon),
            "q": registry.question(t.id) or u"", "quick": t.id in quick, "main": t.id in main,
            "inside": registry.INSIDE.get(t.id, ""),
            "hay": registry.fold(u" ".join([t.name, t.short, t.when, t.keywords, t.category, t.id,
                                            registry.JARGON.get(t.id, u""), registry.question(t.id) or u""])),
            "gif": _src(gif, embed, rel_from),
            "win": _src(os.path.join(WINDOWS, t.id + ".png"), embed, rel_from),
        })
    cats = [{"id": c.id, "name": c.name, "color": c.color, "tag": c.tagline, "icon": icon(c.icon)}
            for c in registry.CATEGORIES]
    wins = [{"id": e[0], "name": e[1], "icon": icon(e[2]), "tip": e[3]} for e in P.window_entries()]
    for n in ("logo", "settings_flat", "docs", "reload", "menu_maya", "menu_view", "win_more", "pin", "home",
              "health"):
        icon(n)
    return {
        "version": open(os.path.join(ROOT, "jerem_toolbox", "VERSION")).read().strip(),
        "tools": tools, "cats": cats, "wins": wins, "icons": icons,
        "pins": list(P.DEFAULT_PINS), "short": P.SHORT, "C": style.C,
        "level": style.LEVEL_LABEL, "hidden": ["labo"], "grad": list(style.BIG_GRADIENT),
        "view": ["qa_isolate"] + [t.id for t in registry.VIEW_ACTIONS],
        "plus": ["scene_doctor", "save_incremental"] + [t.id for t in registry.QUICK_ACTIONS
                                                          if t.id != "qa_isolate" and not t.id.startswith("qa_sel_")],
    }


HTML = u"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Aperçu Jerem Toolbox</title>
<meta name="color-scheme" content="dark">
<style>
:root{--bg:%(bg)s;--panel:%(panel)s;--card:%(card)s;--hover:%(card_hover)s;--line:%(line)s;--text:%(text)s;
--dim:%(text_dim)s;--faint:%(text_faint)s;--accent:%(accent)s;--safe:%(safe)s;--edit:%(edit)s;--danger:%(danger)s;
--g1:%(g1)s;--g2:%(g2)s}
*{box-sizing:border-box}
html,body{margin:0;background:#1d1d1d;color:var(--text);font:13px/1.35 "Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
.page{display:flex;gap:24px;padding:20px 16px;justify-content:center;align-items:flex-start;flex-wrap:wrap}
.intro{max-width:300px;color:var(--dim)}
.intro h1{color:var(--text);font-size:18px;margin:0 0 8px}
.intro li{margin:4px 0}
.intro kbd{background:#333;border:1px solid #555;border-radius:3px;padding:0 4px;font-size:11px;color:var(--text)}
.win{width:600px;max-width:100%%;height:780px;background:var(--bg);border:1px solid #111;border-radius:8px;
 box-shadow:0 10px 40px #000a;display:flex;flex-direction:column;overflow:hidden;position:relative}
.head{display:flex;align-items:center;gap:8px;padding:10px 12px;border-bottom:1px solid var(--line)}
.head .logo{width:26px;height:26px}
.head .title{font-weight:800;letter-spacing:.5px;white-space:nowrap}
.head .ver{color:var(--faint);font-size:11px}
.search{flex:1;min-width:80px;display:flex;align-items:center;background:#232323;border:1px solid var(--accent);
 border-radius:14px;padding:3px 10px;gap:6px}
.search input{flex:1;min-width:0;background:none;border:0;color:var(--text);font:inherit;outline:none}
.pill{border-radius:12px;padding:3px 9px;font-weight:700;cursor:pointer;white-space:nowrap;border:1px solid}
.hicon{width:28px;height:28px;display:grid;place-items:center;border-radius:5px;cursor:pointer}
.hicon:hover{background:#3a3a3a}.hicon img{width:18px;height:18px}
.bar{display:flex;align-items:flex-end;gap:2px;padding:6px 8px;border-bottom:1px solid var(--line);min-height:62px;
 overflow-x:auto;scrollbar-width:thin}
.qbtn{display:flex;flex-direction:column;align-items:center;gap:3px;min-width:40px;padding:5px 4px;border-radius:5px;
 cursor:pointer;font-size:11px;color:var(--text);border:1px solid transparent;user-select:none;white-space:nowrap;flex-shrink:0}
.qbtn img{width:22px;height:22px}.qbtn:hover{background:#3b3b3b;border-color:#4a4a4a}
.qbtn.menu{border-color:#454545;background:#303030}.qbtn.menu img{width:18px;height:18px}
.spacer{flex:1}
.body{display:flex;flex:1;min-height:0}
.side{width:150px;border-right:1px solid var(--line);padding:6px;overflow:auto;flex-shrink:0}
.cat{display:flex;align-items:center;gap:8px;padding:8px 9px;border-radius:5px;cursor:pointer;color:var(--text)}
.cat img{width:16px;height:16px}.cat:hover{background:#353535}.cat.on{background:#3d3d3d;font-weight:600}
.main{flex:1;overflow:auto;padding:12px 14px 14px;min-width:0}
.ptitle{font-size:15px;font-weight:700}.psub{color:var(--dim);margin:2px 0 8px}
.sec{color:var(--faint);font-size:11px;font-weight:700;letter-spacing:.8px;margin:12px 0 4px}
.hint{color:var(--faint);font-size:12px;margin-bottom:4px}
.card{display:flex;align-items:center;gap:10px;background:var(--card);border-radius:6px;padding:9px 10px;margin:6px 0;
 border-left:3px solid;cursor:pointer;transition:background .12s,transform .12s;user-select:none}
.card:hover{background:var(--hover);transform:translateX(2px)}
.card img.ic{width:26px;height:26px;flex-shrink:0}
.card.compact{padding:6px 10px}.card.compact img.ic{width:20px;height:20px}
.card .nm{font-weight:700;white-space:nowrap}
.card .sh{color:var(--dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;min-width:0}
.star{color:#777;font-size:15px;padding:0 2px}.star.on{color:#E5C07B}.star:hover{color:#E5C07B}
.pinmark{font-size:11px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:6px}
.gbtn{background:#3a3a3a;border:1px solid #4a4a4a;border-left:3px solid;border-radius:5px;padding:7px 10px;cursor:pointer;
 display:flex;gap:8px;align-items:center;color:var(--text);font:inherit;text-align:left}
.gbtn:hover{background:#444}.gbtn img{width:16px;height:16px}
.sleepy{background:none;border:1px solid #4a4a4a;color:#cfcfcf;border-radius:5px;padding:6px 10px;cursor:pointer;
 width:100%%;text-align:left;margin-top:8px;font:inherit}
.sugg{display:flex;align-items:center;gap:8px;margin:4px 0}
.sugg .f{flex:1}.btn{border-radius:5px;padding:5px 10px;border:1px solid #555;background:#4a4a4a;color:var(--text);
 cursor:pointer;font:inherit}.btn:hover{background:#575757}.btn.primary{background:#2F6F60;border-color:#3E8C7A;font-weight:600}
.btn.flat{background:none;border-color:#4a4a4a}
.help{border-top:1px solid var(--line);padding:9px 12px;min-height:96px;display:flex;gap:10px;color:var(--text)}
.help .txt{flex:1}.help img.gif{height:78px;border-radius:4px}
.badge{font-size:10px;font-weight:700;border:1px solid;border-radius:9px;padding:1px 7px;white-space:nowrap}
.menu-pop{position:fixed;background:#2f2f2f;border:1px solid #555;border-radius:6px;padding:4px;min-width:220px;
 box-shadow:0 8px 24px #000b;z-index:50;max-height:70vh;overflow:auto}
.mi{display:flex;align-items:center;gap:8px;padding:6px 10px;border-radius:4px;cursor:pointer;white-space:nowrap}
.mi:hover{background:#3d6e63}.mi img{width:16px;height:16px}.msep{height:1px;background:#4a4a4a;margin:4px 2px}
.mhead{color:var(--faint);font-size:11px;padding:4px 10px}
.tip{position:fixed;z-index:60;background:#1f1f1f;border:1px solid #555;border-radius:5px;padding:6px 9px;max-width:300px;
 pointer-events:none;font-size:12px;box-shadow:0 4px 14px #000a}
.toast{position:absolute;left:50%%;bottom:112px;transform:translateX(-50%%);background:#1f1f1fe0;border:1px solid var(--accent);
 border-radius:16px;padding:5px 14px;z-index:40;font-size:12px;transition:opacity .3s}
.dlg-back{position:fixed;inset:0;background:#0008;display:flex;align-items:center;justify-content:center;z-index:30;padding:16px}
.dlg{background:var(--bg);border:1px solid #111;border-radius:8px;max-width:min(860px,100%%);max-height:92vh;overflow:auto;
 box-shadow:0 12px 50px #000;position:relative}
.dlg img{display:block;max-width:100%%}
.dlg .x{position:absolute;right:8px;top:6px;z-index:2;background:#000a;border-radius:12px;width:24px;height:24px;
 display:grid;place-items:center;cursor:pointer}
.tpl{padding:12px 14px;width:520px;max-width:100%%}
.tpl .h{display:flex;gap:10px;align-items:flex-start}.tpl .h img{width:30px;height:30px}
.tpl .q{color:var(--dim)}.when{border-left:3px solid var(--accent);background:#333;padding:6px 9px;border-radius:3px;margin:10px 0}
.big{background:linear-gradient(90deg,var(--g1),var(--g2));color:#fff;font-weight:800;letter-spacing:1px;text-align:center;
 padding:13px;border-radius:7px;margin:12px 0;cursor:pointer}
.note{color:var(--faint);font-size:12px}
@media (max-width:640px){.side{width:52px}.cat span{display:none}.head .title,.head .ver{display:none}.win{height:86vh}}
</style></head><body>
<div class="page">
 <div class="win" id="win">
  <div class="head">
   <img class="logo" id="logo"><span class="title">JEREM TOOLBOX</span><span class="ver" id="ver"></span>
   <div class="search"><span>🔍</span><input id="q" placeholder="Rechercher (même « canette », « reste gris »)..."></div>
   <span class="pill" id="pill">Santé ✖ 2</span>
   <span class="hicon" data-tip="Paramètres : nomenclature, colorspaces, hiérarchie..." id="hset"><img id="iset"></span>
   <span class="hicon" data-tip="Documentation complète (dans Maya, hors ligne)"><img id="idoc"></span>
   <span class="hicon" data-tip="Recharger la toolbox (après une mise à jour)"><img id="irel"></span>
  </div>
  <div class="bar" id="bar"></div>
  <div class="body"><div class="side" id="side"></div><div class="main" id="main"></div></div>
  <div class="help" id="help"></div>
 </div>
 <div class="intro">
  <h1>Aperçu interactif</h1>
  <p>Maquette de la toolbox v<span id="ver2"></span>, générée depuis le registre. Rien ne s'exécute.</p>
  <ul>
   <li><b>Survole</b> une carte : l'aide en bas dit <i>quand</i> l'utiliser (avec l'aperçu animé).</li>
   <li><b>Clique</b> une carte : la vraie fenêtre de l'outil (capture).</li>
   <li><b>Clic droit</b> ou <b>clic molette</b> sur une carte : l'épingler dans la barre.</li>
   <li><b>Clic droit</b> sur un bouton de la barre : retirer, déplacer.</li>
   <li><b>Maya ▾ / Vue ▾ / Plus ▾</b> : tout le reste, et « Épingler dans la barre ».</li>
   <li><b>Recherche</b> : tape un mot de métier, <kbd>Entrée</kbd> ouvre le premier.</li>
   <li><b>☆</b> : favori, retrouvé dans l'Accueil.</li>
   <li>Ouvre souvent un outil : l'Accueil te propose de l'épingler (phase 4).</li>
  </ul>
  <p><button class="btn flat" id="reset">Remettre l'aperçu à zéro</button></p>
 </div>
</div>
<script>
const D = %(data)s;
const $ = s => document.querySelector(s);
const T = Object.fromEntries(D.tools.map(t => [t.id, t]));
const CAT = Object.fromEntries(D.cats.map(c => [c.id, c]));
const LV = {safe: "var(--safe)", edit: "var(--edit)", danger: "var(--danger)"};
const store = {get(k, d) { try { const v = localStorage.getItem("jtb_" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
               set(k, v) { try { localStorage.setItem("jtb_" + k, JSON.stringify(v)); } catch (e) {} }};
let S = {pins: store.get("pins", D.pins.slice()), favs: store.get("favs", ["wetness", "assign_plus", "qa_combine", "model_check"]),
         recent: store.get("recent", []), uses: store.get("uses", {}), dismissed: store.get("dismissed", []), page: "home"};
const save = () => ["pins", "favs", "recent", "uses", "dismissed"].forEach(k => store.set(k, S[k]));
const ic = n => D.icons[n] || "";
const esc = s => String(s || "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const fold = s => String(s || "").normalize("NFKD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();

function resolve(pid) {
  if (pid.startsWith("win:")) { const w = D.wins.find(x => "win:" + x.id === pid); return w && {text: w.name, icon: w.icon, tip: "<b>" + esc(w.tip) + "</b><br>Fenêtre de Maya", tool: null}; }
  const t = T[pid]; if (!t) return null;
  return {text: D.short[pid] || t.name, icon: t.icon, tip: "<b>" + esc(t.name) + "</b><br>" + esc(t.short) + "<br><i>" + esc(t.when) + "</i>", tool: t};
}
let toastT;
function toast(msg) { let el = $("#toast"); if (!el) { el = document.createElement("div"); el.id = "toast"; el.className = "toast"; $("#win").appendChild(el); }
  el.textContent = msg; el.style.opacity = 1; clearTimeout(toastT); toastT = setTimeout(() => el.style.opacity = 0, 1600); }
function togglePin(pid) {
  const i = S.pins.indexOf(pid); const name = (T[pid] && T[pid].name) || (resolve(pid) || {}).text || pid;
  if (i >= 0) { S.pins.splice(i, 1); toast(name + " : retiré de la barre"); }
  else if (S.pins.length >= 10) { toast("Barre pleine (10) : retire d'abord un bouton (clic droit)"); return; }
  else { S.pins.push(pid); toast(name + " : épinglé dans la barre"); }
  save(); renderBar(); renderPage();
}
function movePin(pid, d) { const i = S.pins.indexOf(pid), j = Math.max(0, Math.min(S.pins.length - 1, i + d));
  S.pins.splice(j, 0, S.pins.splice(i, 1)[0]); save(); renderBar(); }

/* ---------- infobulle ---------- */
const tip = document.createElement("div"); tip.className = "tip"; tip.style.display = "none"; document.body.appendChild(tip);
document.addEventListener("mouseover", e => { const el = e.target.closest("[data-tip]"); if (!el) { tip.style.display = "none"; return; }
  tip.innerHTML = el.dataset.tip; tip.style.display = "block"; });
document.addEventListener("mousemove", e => { if (tip.style.display === "block") {
  tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + "px"; tip.style.top = (e.clientY + 18) + "px"; } });

/* ---------- menus ---------- */
let pop;
function closeMenu() { if (pop) { pop.remove(); pop = null; } }
document.addEventListener("click", e => { if (pop && !pop.contains(e.target)) closeMenu(); });
document.addEventListener("keydown", e => { if (e.key === "Escape") { closeMenu(); closeDlg(); } });
function menu(x, y, items) {
  closeMenu(); pop = document.createElement("div"); pop.className = "menu-pop";
  for (const it of items) {
    if (it === "-") { pop.insertAdjacentHTML("beforeend", '<div class="msep"></div>'); continue; }
    if (it.head) { pop.insertAdjacentHTML("beforeend", '<div class="mhead">' + esc(it.head) + "</div>"); continue; }
    const d = document.createElement("div"); d.className = "mi";
    d.innerHTML = (it.icon ? '<img src="' + ic(it.icon) + '">' : '<span style="width:16px"></span>') + "<span>" + esc(it.text) + "</span>";
    if (it.tip) d.dataset.tip = it.tip;
    d.onclick = ev => { ev.stopPropagation(); closeMenu(); it.fn && it.fn(); }; pop.appendChild(d);
  }
  document.body.appendChild(pop);
  pop.style.left = Math.max(4, Math.min(x, innerWidth - pop.offsetWidth - 6)) + "px";
  pop.style.top = Math.max(4, Math.min(y, innerHeight - pop.offsetHeight - 6)) + "px";
}
function entryMenu(ids, btn, extra) {
  const r = btn.getBoundingClientRect(), items = [];
  for (const pid of ids) { const x = resolve(pid); if (!x) continue;
    items.push({text: ((x.tool && x.tool.name) || x.text) + (S.pins.includes(pid) ? "   📌" : ""), icon: x.icon, tip: x.tip, fn: () => x.tool ? openTool(x.tool) : toast("Ouvre la fenêtre Maya : " + x.text)}); }
  items.push("-", {head: "📌 Épingler dans la barre (clic = basculer)"});
  for (const pid of ids) { const x = resolve(pid); if (x) items.push({text: (S.pins.includes(pid) ? "☑ " : "☐ ") + ((x.tool && x.tool.name) || x.text), fn: () => togglePin(pid)}); }
  if (extra) items.push("-", ...extra);
  menu(r.left, r.bottom + 2, items);
}

/* ---------- barre ---------- */
function renderBar() {
  const bar = $("#bar"); bar.innerHTML = "";
  for (const pid of S.pins) { const x = resolve(pid); if (!x) continue;
    const b = document.createElement("div"); b.className = "qbtn";
    b.innerHTML = '<img src="' + ic(x.icon) + '">' + (S.pins.length > 8 ? "" : "<span>" + esc(x.text) + "</span>");
    b.dataset.tip = x.tip + '<br><span style="color:#888">Clic droit : retirer, déplacer</span>';
    b.onclick = () => x.tool ? runTool(x.tool) : toast("Ouvre : " + x.text);
    b.oncontextmenu = e => { e.preventDefault(); menu(e.clientX, e.clientY, [
      {text: "Retirer de la barre", fn: () => togglePin(pid)}, {text: "◀  Déplacer à gauche", fn: () => movePin(pid, -1)},
      {text: "Déplacer à droite  ▶", fn: () => movePin(pid, 1)}, "-",
      {text: "Réinitialiser la barre (boutons par défaut)", fn: resetPins}]); };
    bar.appendChild(b); }
  if (!S.pins.length) bar.insertAdjacentHTML("beforeend", '<span class="hint">Barre vide : épingle tes gestes depuis Maya ▾ / Vue ▾ / Plus ▾</span>');
  bar.insertAdjacentHTML("beforeend", '<span class="spacer"></span>');
  const mk = (label, icon, tip, fn) => { const b = document.createElement("div"); b.className = "qbtn menu";
    b.innerHTML = '<img src="' + ic(icon) + '"><span>' + label + " ▾</span>"; b.dataset.tip = tip;
    b.onclick = e => { e.stopPropagation(); fn(b); }; bar.appendChild(b); };
  mk("Maya", "menu_maya", "Fenêtres de Maya (Hypershade, Outliner...)", b => entryMenu(D.wins.map(w => "win:" + w.id), b));
  mk("Vue", "menu_view", "Bascules du viewport (textures, wire, isoler...)", b => entryMenu(D.view, b));
  mk("Plus", "win_more", "Toutes les autres actions rapides", b => entryMenu(D.plus, b, [{text: "Réinitialiser la barre (boutons par défaut)", fn: resetPins}]));
}
function resetPins() { S.pins = D.pins.slice(); save(); renderBar(); renderPage(); toast("Barre d'actions : boutons par défaut"); }

/* ---------- pages ---------- */
function renderSide() {
  const side = $("#side"); side.innerHTML = "";
  const add = (id, name, icon) => { const d = document.createElement("div"); d.className = "cat" + (S.page === id ? " on" : "");
    d.innerHTML = '<img src="' + ic(icon) + '"><span>' + esc(name) + "</span>"; d.dataset.tip = id === "home" ? "Favoris, récents, suggestions" : esc(CAT[id].tag);
    d.onclick = () => { S.page = id; $("#q").value = ""; renderSide(); renderPage(); }; side.appendChild(d); };
  add("home", "Accueil", "home");
  D.cats.filter(c => !D.hidden.includes(c.id)).forEach(c => add(c.id, c.name, c.icon));
}
function card(t, compact) {
  const c = CAT[t.cat] || {color: "#888"}, d = document.createElement("div");
  d.className = "card" + (compact ? " compact" : ""); d.style.borderLeftColor = c.color;
  d.innerHTML = '<img class="ic" src="' + ic(t.icon) + '"><span class="nm">' + esc(t.name) + '</span><span class="sh">' + esc(t.short) + "</span>" +
    (S.pins.includes(t.id) ? '<span class="pinmark" data-tip="Dans la barre d\\'actions">📌</span>' : "") +
    '<span class="star' + (S.favs.includes(t.id) ? " on" : "") + '" data-tip="Favori (Accueil)">' + (S.favs.includes(t.id) ? "★" : "☆") + "</span>";
  d.onmouseenter = () => showHelp(t);
  d.onclick = e => { if (e.target.classList.contains("star")) { toggleFav(t.id); return; } runTool(t); };
  d.onauxclick = e => { if (e.button === 1) { e.preventDefault(); togglePin(t.id); } };
  d.onmousedown = e => { if (e.button === 1) e.preventDefault(); };
  d.oncontextmenu = e => { e.preventDefault(); menu(e.clientX, e.clientY, [
    {text: S.pins.includes(t.id) ? "Retirer de la barre d'actions" : "Épingler dans la barre d'actions", icon: "pin", fn: () => togglePin(t.id)},
    {text: S.favs.includes(t.id) ? "Retirer des favoris" : "Ajouter aux favoris", fn: () => toggleFav(t.id)},
    {text: "Aide complète (?)", fn: () => openTool(t)}, {text: "Ajouter à l'étagère / raccourci clavier", fn: () => toast("Dans Maya : bouton d'étagère créé")}]); };
  return d;
}
function toggleFav(id) { const i = S.favs.indexOf(id); i >= 0 ? S.favs.splice(i, 1) : S.favs.push(id); save(); renderPage(); }
function section(m, title, hint) { m.insertAdjacentHTML("beforeend", '<div class="sec">' + esc(title) + "</div>" + (hint ? '<div class="hint">' + esc(hint) + "</div>" : "")); }
function head(m, title, sub, color) { m.innerHTML = '<div class="ptitle" style="color:' + color + '">' + esc(title) + '</div><div class="psub">' + esc(sub) + "</div>"; }
function renderPage() {
  const m = $("#main"); const q = $("#q").value.trim();
  if (q) return renderSearch(q);
  if (S.page === "home") {
    head(m, "Accueil", "Tes favoris et tes derniers outils. En haut : tes gestes épinglés (clic droit sur un bouton ou une carte, ou clic molette sur une carte, pour changer la barre).", "var(--accent)");
    const favs = S.favs.map(i => T[i]).filter(Boolean), rec = S.recent.map(i => T[i]).filter(t => t && !S.favs.includes(t.id));
    section(m, "FAVORIS", favs.length ? "" : "Clique l'étoile d'un outil pour le retrouver ici."); favs.forEach(t => m.appendChild(card(t, true)));
    section(m, "RÉCENTS", rec.length ? "" : "Les outils que tu ouvres apparaîtront ici."); rec.forEach(t => m.appendChild(card(t, true)));
    const sug = Object.entries(S.uses).filter(([id, n]) => n >= 5 && !S.pins.includes(id) && !S.dismissed.includes(id) && T[id]).sort((a, b) => b[1] - a[1]).slice(0, 3);
    if (sug.length) { section(m, "À ÉPINGLER ?", "Tu les ouvres souvent : un clic de moins à chaque fois.");
      for (const [id, n] of sug) { const r = document.createElement("div"); r.className = "sugg";
        r.innerHTML = '<span class="f"><b>' + esc(T[id].name) + '</b> <span style="color:var(--faint)">· ouvert ' + n + " fois</span></span>";
        const p = document.createElement("button"); p.className = "btn primary"; p.textContent = "📌 Épingler"; p.onclick = () => togglePin(id);
        const x = document.createElement("button"); x.className = "btn flat"; x.textContent = "✕"; x.dataset.tip = "Ne plus proposer";
        x.onclick = () => { S.dismissed.push(id); save(); renderPage(); }; r.append(p, x); m.appendChild(r); } }
    section(m, "PAR CATÉGORIE", "");
    const g = document.createElement("div"); g.className = "grid";
    D.cats.filter(c => !D.hidden.includes(c.id)).forEach(c => { const b = document.createElement("button"); b.className = "gbtn"; b.style.borderLeftColor = c.color;
      b.innerHTML = '<img src="' + ic(c.icon) + '">' + esc(c.name) + " (" + D.tools.filter(t => t.cat === c.id && t.main).length + ")"; b.dataset.tip = esc(c.tag);
      b.onclick = () => { S.page = c.id; renderSide(); renderPage(); }; g.appendChild(b); });
    m.appendChild(g); return;
  }
  const c = CAT[S.page]; head(m, c.name, c.tag, c.color);
  D.tools.filter(t => t.cat === c.id && t.main && !t.inside).forEach(t => m.appendChild(card(t, t.quick)));
  if (c.id === "pipeline") { const l = CAT.labo; section(m, l.name.toUpperCase(), l.tag); D.tools.filter(t => t.cat === "labo" && t.main).forEach(t => m.appendChild(card(t, t.quick))); }
  const b = document.createElement("button"); b.className = "sleepy"; b.textContent = "▸  Rarement utilisés (après 30 jours sans les ouvrir)";
  b.dataset.tip = "Phase 4 : les outils que tu n'ouvres pas depuis 30 jours se rangent ici, repliés. Rien n'est supprimé ; favoris et épingles jamais.";
  b.onclick = () => toast("Rien de rangé le premier mois : ici, tout reste visible"); m.appendChild(b);
}
function search(q) {
  const words = fold(q).split(/\\s+/).filter(Boolean), qq = words.join(" ");
  return D.tools.map((t, i) => ({t, i})).filter(x => words.every(w => x.t.hay.includes(w)))
    .map(x => { const nm = fold(x.t.name); return {t: x.t, k: [nm.startsWith(qq) ? 0 : nm.includes(qq) ? 1 : 2, -(S.uses[x.t.id] || 0), x.i]}; })
    .sort((a, b) => a.k[0] - b.k[0] || a.k[1] - b.k[1] || a.k[2] - b.k[2]).map(x => x.t);
}
function renderSearch(q) {
  const m = $("#main"), f = search(q);
  head(m, "Recherche : " + q, f.length + " outil(s)" + (f.length ? "  ·  Entrée = ouvrir le premier" : ""), "var(--accent)");
  if (!f.length) m.insertAdjacentHTML("beforeend", '<div class="hint" style="text-align:center;margin-top:30px">Aucun outil ne correspond.</div>');
  f.forEach(t => m.appendChild(card(t, t.quick)));
}
function showHelp(t) {
  const c = CAT[t.cat] || {color: "#fff"};
  $("#help").innerHTML = '<div class="txt"><b style="color:' + c.color + '">' + esc(t.name) + '</b> &nbsp;<span class="badge" style="color:' + LV[t.level] + ";border-color:" + LV[t.level] + '">' + esc(D.level[t.level]) +
    '</span><br><span style="color:var(--dim)">' + esc(t.q || t.short) + '</span><br><span style="color:var(--faint)">Quand :</span> ' + esc(t.when) + "</div>" +
    (t.gif ? '<img class="gif" src="' + t.gif + '">' : "");
}
function idleHelp() {
  $("#help").innerHTML = '<div class="txt" style="color:var(--faint)">Survole un outil pour savoir <b>quand</b> l\\'utiliser. Clique pour l\\'ouvrir. <b>?</b> = aide complète. Pastilles : <span style="color:var(--safe)">SÛR</span> ne détruit rien, <span style="color:var(--edit)">MODIFIE</span> annulable par Ctrl+Z, <span style="color:var(--danger)">SAUVEGARDE AVANT</span> supprime ou fusionne.</div>';
}

/* ---------- ouvrir un outil ---------- */
function runTool(t) {
  S.uses[t.id] = (S.uses[t.id] || 0) + 1; S.recent = [t.id, ...S.recent.filter(i => i !== t.id)].slice(0, 8); save();
  if (t.quick) { toast(t.name + " : fait (un seul Ctrl+Z)"); if (S.page === "home") renderPage(); return; }
  openTool(t);
}
function closeDlg() { const d = $("#dlg"); if (d) { d.remove(); if (S.page === "home" && !$("#q").value) renderPage(); } }
function openTool(t) {
  closeDlg(); const back = document.createElement("div"); back.className = "dlg-back"; back.id = "dlg";
  back.onclick = e => { if (e.target === back) closeDlg(); };
  const lv = LV[t.level];
  let inner;
  if (t.win) inner = '<img src="' + t.win + '" alt="' + esc(t.name) + '">';
  else inner = '<div class="tpl"><div class="h"><img src="' + ic(t.icon) + '"><div style="flex:1"><div style="font-size:15px;font-weight:700">' + esc(t.name) + '</div><div class="q">' + esc(t.q || t.short) +
    '</div></div><span class="badge" style="color:' + lv + ";border-color:" + lv + '">' + esc(D.level[t.level]) + '</span></div><div class="when"><b>Quand :</b> ' + esc(t.when) +
    '</div><div style="white-space:pre-wrap;color:var(--dim)">' + esc(t.how) + '</div><div class="big">' + (t.quick ? "UN CLIC" : "OUVRIR") +
    '</div><div class="note">Outil en fenêtre Maya (habillée du même en-tête) : pas de capture hors Maya.</div></div>';
  back.innerHTML = '<div class="dlg"><span class="x" data-tip="Fermer (Échap)">✕</span>' + inner + "</div>";
  back.querySelector(".x").onclick = closeDlg; document.body.appendChild(back);
}

/* ---------- démarrage ---------- */
$("#logo").src = ic("logo"); $("#iset").src = ic("settings_flat"); $("#idoc").src = ic("docs"); $("#irel").src = ic("reload");
$("#ver").textContent = "v" + D.version; $("#ver2").textContent = D.version;
$("#hset").onclick = () => T.settings && openTool(T.settings);
const pill = $("#pill"), PS = [["Santé  ✖ 2", "var(--danger)", "2 problèmes graves (texture manquante, pasted__). Clic : fenêtre Santé"],
  ["Santé  ● 3", "var(--edit)", "3 points à vérifier. Clic : fenêtre Santé"], ["Santé  ✔", "var(--safe)", "Scène propre (contrôles rapides)"]];
let ps = 0; function paintPill() { const [t, c, tp] = PS[ps]; pill.textContent = t; pill.style.color = c; pill.style.borderColor = c; pill.dataset.tip = tp + "<br><i>Aperçu : double-clic pour changer d'état</i>"; }
pill.onclick = () => T.health && openTool(T.health); pill.ondblclick = () => { ps = (ps + 1) %% 3; paintPill(); }; paintPill();
$("#q").addEventListener("input", renderPage);
$("#q").addEventListener("keydown", e => { if (e.key === "Enter") { const f = search($("#q").value); if (f.length) runTool(f[0]); } });
$("#main").addEventListener("mouseleave", idleHelp);
$("#reset").onclick = () => { ["pins", "favs", "recent", "uses", "dismissed"].forEach(k => { try { localStorage.removeItem("jtb_" + k); } catch (e) {} }); location.reload(); };
renderBar(); renderSide(); renderPage(); idleHelp();
</script></body></html>
"""


def build(out, embed):
    rel = os.path.dirname(os.path.abspath(out))
    d = data(embed, rel)
    css = dict(style.C)
    css.update({"g1": style.BIG_GRADIENT[0], "g2": style.BIG_GRADIENT[1],
                "data": json.dumps(d, ensure_ascii=False).replace("</", "<\\/")})
    with io.open(out, "w", encoding="utf-8") as fh:
        fh.write(HTML % css)
    print("Aperçu : %s (%.0f Ko)" % (out, os.path.getsize(out) / 1024.0))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--standalone":
        build(sys.argv[2], True)
    else:
        build(os.path.join(ROOT, "docs", "apercu_interface.html"), False)
