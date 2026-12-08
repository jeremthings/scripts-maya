# -*- coding: utf-8 -*-
"""
Barre d'actions épinglable (v0.15) : une seule barre au lieu de trois (MAYA / actions / VUE).

L'artiste garde dans la barre les gestes qu'il fait vraiment ; tout le reste est rangé dans les
menus Maya ▾, Vue ▾ et Plus ▾. Épingler / retirer : clic droit sur un bouton, sur une carte, ou
« Épingler dans la barre » en bas de chaque menu. Stocké dans les préférences du poste (local).

Un id d'épingle = l'id d'un outil du registry (action rapide, bascule de vue, ou outil),
"win:<id>" pour une fenêtre de Maya (ui/maya_windows.py), ou "chain:<nom>" pour une recette
d'Enchaînements (un clic = la recette lancée sur la sélection, sans fenêtre).
"""
PREF_KEY = "action_bar_pins"
PIN_MAX = 10
# Les gestes de tous les jours d'un set dress / shading : sauver, sécuriser, nettoyer, poser, ranger.
DEFAULT_PINS = ["save_incremental", "qa_snapshot", "qa_delete_history", "qa_freeze", "qa_bottom_pivot",
                "qa_to_origin", "qa_group_smart", "qa_isolate"]
SHORT = {"scene_doctor": u"Doctor", "save_incremental": u"Save +1", "qa_center_pivot": u"Piv. centre",
         "qa_bottom_pivot": u"Piv. bas", "qa_to_origin": u"Origine", "qa_clean_names": u"Noms",
         "qa_delete_history": u"History", "qa_group_smart": u"Grouper", "qa_isolate": u"Isoler",
         "qa_copy_names": u"Noms ⧉", "qa_copy_scene_path": u"Chemin ⧉", "open_scene_folder": u"Dossier"}


def clean(pins, known=None):
    """Liste propre : sans doublon, sans id inconnu, au plus PIN_MAX. known = ids valides (ou None)."""
    out = []
    for p in pins or []:
        if p in out or (known is not None and p not in known):
            continue
        out.append(p)
    return out[:PIN_MAX]


def toggle(pins, pid):
    """Épingle ou retire. Retourne (nouvelle liste, message)."""
    pins = list(pins)
    if pid in pins:
        pins.remove(pid)
        return pins, u"retiré de la barre"
    if len(pins) >= PIN_MAX:
        return pins, u"barre pleine (%d) : retire d'abord un bouton (clic droit)" % PIN_MAX
    pins.append(pid)
    return pins, u"épinglé dans la barre"


def move(pins, pid, delta):
    pins = list(pins)
    if pid not in pins:
        return pins
    i = pins.index(pid)
    j = max(0, min(len(pins) - 1, i + delta))
    pins.insert(j, pins.pop(i))
    return pins


# Boutons ajoutés UNE fois aux barres déjà enregistrées (sinon un nouveau bouton par défaut n'apparaît que
# pour les nouvelles installations). Retiré ensuite par l'artiste = il ne revient pas.
# (clé de préférence, bouton, placé après)
ADDED = [("pins_added_origin", "qa_to_origin", "qa_bottom_pivot")]


def add_new_defaults(pins, done):
    """(barre, clés faites) : ajoute chaque nouveau bouton pas encore proposé, après son voisin. Pur."""
    pins = list(pins)
    done = set(done)
    for key, pid, after in ADDED:
        if key in done:
            continue
        done.add(key)
        if pid in pins or len(pins) >= PIN_MAX:
            continue
        pins.insert(pins.index(after) + 1 if after in pins else len(pins), pid)
    return pins, done


def load():
    from jerem_toolbox.core import prefs
    stored = prefs.get(PREF_KEY, None)
    if stored is None:
        prefs.set("pins_added", [k for k, _p, _a in ADDED])      # installation neuve : déjà dans les défauts
        return clean(DEFAULT_PINS, known_ids())
    done = prefs.get("pins_added", []) or []
    new, done2 = add_new_defaults(stored, done)
    if done2 != set(done):
        prefs.set("pins_added", sorted(done2))
        prefs.set(PREF_KEY, new)
    return clean(new, known_ids())


def save(pins):
    from jerem_toolbox.core import prefs
    prefs.set(PREF_KEY, clean(pins))


# --------------------------------------------------------------------------- catalogue
def window_entries():
    """[(id "win:...", libellé, icône, aide, commandes)] : fenêtres de Maya (barre + menu)."""
    from jerem_toolbox.ui import maya_windows as mw
    out = [("win:" + w[0], w[1], w[2], w[3], w[4]) for w in mw.MAIN]
    out += [("win:" + w[0], w[1], "win_more", w[2], w[3]) for w in mw.MORE]
    return out


CHAIN = "chain:"


def chain_pid(name):
    return CHAIN + name


def chain_label(name, n=12):
    """Libellé court d'une recette dans la barre (▶ + début du nom). Pur."""
    name = (name or u"").strip()
    return u"▶ " + (name if len(name) <= n else name[:n - 1].rstrip() + u"…")


def chain_names():
    try:
        from jerem_toolbox.tools.pipeline import chains
        return [c["name"] for c in chains.load_all()]
    except Exception:
        return []


def known_ids():
    from jerem_toolbox import registry
    return set(t.id for t in registry.all_tools()) | set(e[0] for e in window_entries()) \
        | set(chain_pid(n) for n in chain_names())


def resolve(pid):
    """(libellé court, icône, infobulle HTML, fonction) ou None si l'id n'existe plus."""
    if pid.startswith("win:"):
        for wid, text, icon, tip, commands in window_entries():
            if wid == pid:
                from jerem_toolbox.ui import maya_windows as mw
                return text, icon, u"<b>%s</b><br>Fenêtre de Maya" % tip, \
                    (lambda c=commands, t=text: mw.open_window(c, t))
        return None
    if pid.startswith(CHAIN):
        name = pid[len(CHAIN):]
        if name not in chain_names():
            return None
        import jerem_toolbox
        return (chain_label(name), "chains",
                u"<b>Recette : %s</b><br>Lancée sur la sélection, sans fenêtre. Un Ctrl+Z.<br>"
                u"<i>La modifier : Enchaînements</i>" % name,
                (lambda n=name: jerem_toolbox.run_chain(n)))
    from jerem_toolbox import launcher, registry
    t = registry.get_tool(pid)
    if t is None:
        return None
    return (SHORT.get(pid, t.name), t.icon, u"<b>%s</b><br>%s<br><i>%s</i>" % (t.name, t.short, t.when),
            (lambda i=pid: launcher.run_tool(i)))
