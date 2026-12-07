# -*- coding: utf-8 -*-
"""
Compteur d'usage LOCAL (v0.17, feuille de route UX phase 4). Jamais de réseau.

Une ligne par outil, pas une ligne par clic : le fichier reste minuscule (~4 Ko pour toute la toolbox),
quelle que soit la durée d'utilisation.

    Documents/maya/jerem_toolbox/usage.json
    {"since": "2026-12-07", "tools": {"assign_plus": {"count": 214, "last": "2026-12-07"}, ...}}

Ce qu'on en tire (fonctions pures, testées hors Maya) :
    - dormant()  : outils pas ouverts depuis N jours -> rangés en bas de leur catégorie (jamais supprimés) ;
    - suggest_pins() : les plus utilisés pas encore épinglés -> proposés à l'épinglage (rien sans clic) ;
    - rank()     : la recherche classe d'abord ce que tu utilises le plus.
Rien n'est rangé tant que le compteur n'a pas au moins N jours (sinon, à l'installation, tout dormirait).
"""
from __future__ import print_function

import datetime
import io
import json
import os

FILE_NAME = "usage.json"
DORMANT_DAYS = 30
SUGGEST_MIN = 5          # lancements avant de proposer une épingle
_CACHE = {"data": None}


def today():
    return datetime.date.today().isoformat()


def _days_between(a, b):
    try:
        da = datetime.datetime.strptime(a, "%Y-%m-%d").date()
        db = datetime.datetime.strptime(b, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return 0
    return (db - da).days


# --------------------------------------------------------------------------- pur
def empty(day=None):
    return {"since": day or today(), "tools": {}}


def bump(data, tool_id, day=None):
    """Ajoute un lancement (retourne data, modifié sur place)."""
    day = day or today()
    data = data if isinstance(data, dict) and isinstance(data.get("tools"), dict) else empty(day)
    data.setdefault("since", day)
    row = data["tools"].setdefault(tool_id, {"count": 0, "last": day})
    row["count"] = int(row.get("count", 0)) + 1
    row["last"] = day
    return data


def prune(data, known):
    """Retire les outils qui n'existent plus (pas de ligne fantôme)."""
    tools = data.get("tools", {})
    for tid in [t for t in tools if t not in known]:
        tools.pop(tid, None)
    return data


def dormant(data, ids, day=None, days=DORMANT_DAYS, keep=()):
    """Ids pas lancés depuis `days` jours. Vide tant que le compteur a moins de `days` jours.
    keep = ids jamais rangés (favoris, épingles)."""
    day = day or today()
    if not data or _days_between(data.get("since"), day) < days:
        return set()
    tools = data.get("tools", {})
    out = set()
    for tid in ids:
        if tid in keep:
            continue
        row = tools.get(tid)
        if row is None or _days_between(row.get("last"), day) >= days:
            out.add(tid)
    return out


def suggest_pins(data, pinned, known=None, n=3, minimum=SUGGEST_MIN, dismissed=()):
    """Les plus utilisés, pas encore épinglés, au moins `minimum` lancements."""
    rows = [(tid, r.get("count", 0)) for tid, r in (data or {}).get("tools", {}).items()
            if tid not in pinned and tid not in dismissed and (known is None or tid in known)
            and r.get("count", 0) >= minimum]
    rows.sort(key=lambda x: (-x[1], x[0]))
    return [tid for tid, _c in rows[:n]]


def count(data, tool_id):
    return int((data or {}).get("tools", {}).get(tool_id, {}).get("count", 0))


def rank(data, tools):
    """Trie des outils (objets avec .id) : les plus lancés d'abord, ordre d'origine sinon (stable)."""
    return sorted(tools, key=lambda t: -count(data, t.id))


# --------------------------------------------------------------------------- disque
def path():
    from jerem_toolbox.core import prefs
    return os.path.join(prefs.user_dir(), FILE_NAME)


def load():
    if _CACHE["data"] is not None:
        return _CACHE["data"]
    data = None
    try:
        with io.open(path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception:
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("tools"), dict):
        data = empty()
    _CACHE["data"] = data
    return data


def save(data):
    _CACHE["data"] = data
    try:
        with io.open(path(), "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False, indent=0, sort_keys=True))
    except Exception as e:  # jamais bloquant : un compteur ne doit pas empêcher un outil de s'ouvrir
        print("[Toolbox] usage.json non écrit : %s" % e)


def record(tool_id):
    """Appelé par le lanceur à chaque ouverture d'outil. Muet en cas d'erreur."""
    try:
        from jerem_toolbox.core import settings
        if not settings.get("usage_count"):
            return
        from jerem_toolbox import registry
        data = bump(load(), tool_id)
        prune(data, set(t.id for t in registry.all_tools()))
        save(data)
    except Exception:
        pass


def reset():
    save(empty())
