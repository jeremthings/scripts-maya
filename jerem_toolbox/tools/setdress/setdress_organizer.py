# -*- coding: utf-8 -*-
# -----------------------------------------------------------------------------
# Jerem Toolbox | SetDress Organizer
# Categorie : setdress    Lancement : show()   (ou via la fenetre Toolbox)
# Origine   : SetDress & Lighting Toolbox v2.3 (hello3.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#setdress-organizer
# -----------------------------------------------------------------------------
"""
SetDress & Lighting Toolbox v2.3
- Onglet SetDress : AUTO (vides, historique, noms, hiérarchie, meshes isolés, tri) + actions manuelles.
- Onglet Lighting : AUTO Lighting, Grouper & Renommer (_grp), détection Area / Point / Dome /
  Photometric / Spot / Dir / aiLightBlocker (sans altérer les shapes/connexions aiLightBlocker).

CIBLE (le dossier sur lequel on travaille) - JAMAIS renommée :
  - 1 groupe sélectionné            -> cible = ce groupe, on agit sur tous ses enfants
  - des objets sélectionnés         -> cible = leur groupe parent, on agit seulement sur eux
  - "Verrouiller la cible" coché    -> la cible reste fixe, on sélectionne ce qu'on veut dedans
                                       (rien de sélectionné = tous les enfants)
"""
import re
import maya.cmds as cmds

WIN = "setDressToolboxWin"
CAT_ATTR = "setDressCategory"
ETAT = {"verrou": None}
UI = {}
# v0.23 : fenêtre Qt. Quand elle est ouverte, ces crochets remplacent les contrôles cmds (le moteur ne bouge pas)
QT = {"opts": None, "log": None, "label": None, "lock_off": None}

# Mapping des types de shapes Lighting -> (suffixe, nom_par_defaut, ordre_tri)
LIGHT_TYPES = {
    "aiSkyDomeLight":     ("domeLgt",    "Dome",    1),
    "aiAreaLight":        ("areaLgt",    "Area",    2),
    "areaLight":          ("areaLgt",    "Area",    2),
    "aiPhotometricLight": ("photoLgt",   "Photo",   3),
    "spotLight":          ("spotLgt",    "Spot",    4),
    "pointLight":         ("pointLgt",   "Point",   5),
    "directionalLight":   ("dirLgt",     "Dir",     6),
    "aiMeshLight":        ("meshLgt",    "MeshLgt", 7),
    "aiLightBlocker":     ("lgtBlocker", "Blocker", 8),
}

RX_LIGHT_GENERIC = re.compile(
    r"^(aiAreaLight|areaLight|pointLight|aiSkyDomeLight|aiPhotometricLight|"
    r"spotLight|directionalLight|aiMeshLight|aiLightBlocker|transform|group)\d*$",
    re.IGNORECASE,
)

RX_LIGHT_SUF = re.compile(
    r"(_\d+)?_(domeLgt|areaLgt|photoLgt|spotLgt|pointLgt|dirLgt|meshLgt|lgtBlocker|lgt|light)\d*$",
    re.IGNORECASE,
)


# =====================================================================  utilitaires

def _existe(n):
    try:
        return bool(n) and bool(cmds.ls(n, long=True, dag=True))
    except Exception:
        return False

def _est_ref(p):
    try:
        return bool(cmds.referenceQuery(p, isNodeReferenced=True))
    except Exception:
        return False

def _uuid(n):
    r = cmds.ls(n, uuid=True)
    return r[0] if r else None

def _path(u):
    try:
        r = cmds.ls(u, long=True)
    except Exception:
        return None
    return r[0] if r else None

def _short(p):
    return p.split("|")[-1]

def _sans_ns(nom):
    return nom.split(":")[-1]

def _nom_cible(c):
    return _short(c) if c else "(racine de la scène)"

def _parent(p):
    r = cmds.listRelatives(p, parent=True, fullPath=True)
    return r[0] if r else None

def _est_transform(p):
    return _existe(p) and cmds.nodeType(p) == "transform"

def _est_mesh(p):
    return _est_transform(p) and bool(
        cmds.listRelatives(p, shapes=True, type="mesh", noIntermediate=True))

def _est_groupe(p):
    return _est_transform(p) and not cmds.listRelatives(p, shapes=True)

def _type(p):
    if _est_mesh(p):
        return "mesh"
    if _est_groupe(p):
        return "grp"
    return None

def _type_light_node(p):
    """Renvoie le nodeType de la shape light/blocker (ex: 'aiAreaLight', 'aiLightBlocker'), ou None."""
    if not _est_transform(p):
        return None
    shapes = cmds.listRelatives(p, shapes=True, fullPath=True, noIntermediate=True) or []
    for sh in shapes:
        nt = cmds.nodeType(sh)
        if nt in LIGHT_TYPES:
            return nt
    return None

def _est_light_ou_blocker(p):
    return _type_light_node(p) is not None

def _est_cache(p):
    """Vrai si le transform ou sa shape est caché (visibility / lodVisibility = False)."""
    try:
        if not cmds.getAttr(p + ".visibility") or not cmds.getAttr(p + ".lodVisibility"):
            return True
        shapes = cmds.listRelatives(p, shapes=True, fullPath=True, noIntermediate=True) or []
        if shapes and all(not cmds.getAttr(s + ".visibility") for s in shapes):
            return True
    except Exception:
        pass
    return False

def _est_categorie(p):
    return cmds.attributeQuery(CAT_ATTR, node=p, exists=True)

def _marquer(g):
    if not _est_categorie(g):
        cmds.addAttr(g, longName=CAT_ATTR, attributeType="bool", defaultValue=True)

def _enfants(cible):
    if cible is None:
        kids = cmds.ls(assemblies=True, long=True) or []
    else:
        kids = cmds.listRelatives(cible, children=True, type="transform", fullPath=True) or []
    return [k for k in kids if cmds.nodeType(k) == "transform"
            and not cmds.listRelatives(k, shapes=True, type="camera")]

def _avec_descendants(items):
    out = []
    for p in items:
        out.append(p)
        if _est_groupe(p):
            desc = cmds.listRelatives(p, allDescendents=True, type="transform", fullPath=True) or []
            out.extend(d for d in reversed(desc) if cmds.nodeType(d) == "transform")
    return list(dict.fromkeys(out))

def _hauts(paths):
    return [p for p in paths if not any(p.startswith(q + "|") for q in paths)]

def _cle_naturelle(nom):
    nom = re.sub(r"FBXASC(\d{3})", lambda m: chr(int(m.group(1))), nom)
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", nom)]

def _tri_nat(paths):
    return sorted(paths, key=lambda p: _cle_naturelle(_short(p)))

def _nettoyer(nom):
    nom = _sans_ns(nom.strip())
    nom = re.sub(r"[^A-Za-z0-9_]", "_", nom)
    nom = re.sub(r"(_\d+)?_(mesh|msh|geo|grp|group|m)\d*$", "", nom, flags=re.IGNORECASE)
    nom = RX_LIGHT_SUF.sub("", nom)
    nom = re.sub(r"_+", "_", nom).strip("_")
    if nom and nom[0].isdigit():
        nom = "_" + nom
    return nom

def _log(lignes):
    txt = "\n".join(lignes)
    print(txt)
    if QT["log"]:
        QT["log"](txt)
        return
    if UI.get("log") and cmds.scrollField(UI["log"], exists=True):
        cmds.scrollField(UI["log"], edit=True, text=txt)

def _demander(titre, message, texte=""):
    rep = cmds.promptDialog(title=titre, message=message, text=texte,
                            button=["OK", "Annuler"], defaultButton="OK",
                            cancelButton="Annuler", dismissString="Annuler")
    return cmds.promptDialog(query=True, text=True) if rep == "OK" else None

def _confirmer(message):
    return cmds.confirmDialog(title="SetDress & Lighting Toolbox", message=message,
                              button=["Oui", "Non"], defaultButton="Oui",
                              cancelButton="Non", dismissString="Non") == "Oui"

def _undo(f):
    def wrapper(*_):
        cmds.undoInfo(openChunk=True)
        try:
            return f()
        finally:
            cmds.undoInfo(closeChunk=True)
            _maj_label()
    return wrapper


# =====================================================================  analyse des noms

RX_NOM = re.compile(r"^(?P<pre>.+)_(?P<suf>mesh|msh|geo|grp|group|m)(?P<dig>\d*)$", re.IGNORECASE)
RX_KB3D_DUP = re.compile(r"^(?P<a>.+?)_KB3D_[A-Za-z0-9]+_(?P=a)(?P<dig>\d*)$", re.IGNORECASE)

def analyser(nom):
    nom = _sans_ns(nom)
    m = RX_NOM.match(nom)
    if not m:
        return None
    pre, dig = m.group("pre"), m.group("dig")
    if len(dig) >= 2:
        return {"pre": pre, "base": pre, "num": int(dig), "ancien": True}
    m2 = re.match(r"^(.+)_(\d+)$", pre)
    if m2:
        return {"pre": pre, "base": m2.group(1), "num": int(m2.group(2)), "ancien": False}
    return {"pre": pre, "base": pre, "num": None, "ancien": False}

def analyser_intelligent(nom):
    brut = _sans_ns(nom).strip()
    brut = re.sub(r"FBXASC(\d{3})", lambda m: chr(int(m.group(1))), brut)
    brut = re.sub(r"[^A-Za-z0-9_]", "_", brut)
    brut = re.sub(r"_+", "_", brut).strip("_")

    num = None
    suf_dig = None

    m = RX_NOM.match(brut)
    if m:
        brut = m.group("pre")
        if m.group("dig"):
            suf_dig = int(m.group("dig"))

    mk = RX_KB3D_DUP.match(brut)
    if mk:
        brut = mk.group("a")
        if mk.group("dig"):
            num = int(mk.group("dig"))

    if num is None:
        m_sep = re.match(r"^(.+?)_(\d+)$", brut)
        if m_sep:
            brut, num = m_sep.group(1), int(m_sep.group(2))
        else:
            m_col = re.match(r"^(.+?[A-Za-z])(\d+)$", brut)
            if m_col:
                brut, num = m_col.group(1), int(m_col.group(2))

    if num is None and suf_dig is not None:
        num = suf_dig

    brut = re.sub(r"_+", "_", brut).strip("_")
    if brut and brut[0].isdigit():
        brut = "_" + brut
    return {"base": brut or "Asset", "num": num}

def analyser_lot(paths):
    infos = dict((p, analyser(_short(p))) for p in paths)
    anciens = set(i["pre"] for i in infos.values() if i and i["ancien"])
    for i in infos.values():
        if i and not i["ancien"] and i["pre"] in anciens:
            i["base"], i["num"] = i["pre"], None
    return infos

def famille(base):
    toks = [t for t in base.split("_")
            if t and not re.match(r"^[A-Za-z]?\d+$", t) and not re.match(r"^[A-Za-z]$", t)]
    return "_".join(toks) or base

def _format_ok(p):
    t = _type(p)
    s = _short(p)
    if ":" in s:
        return False
    m = re.match(r"^.+_\d{2,}_(mesh|grp)$", s)
    if m and m.group(1) == t:
        return True
    if t == "grp" and re.match(r"^[A-Za-z0-9]+(_[A-Za-z0-9]+)*_grp$", s):
        inf = analyser(s)
        return bool(inf and inf["num"] is None)
    return False


# =====================================================================  numérotation / renommage

def _numeros_pris(base, typ, exclure):
    rx = re.compile(r"^{}_(\d+)_{}$".format(re.escape(base), typ))
    pris = set()
    for n in cmds.ls("{}_*_{}".format(base, typ), long=True) or []:
        if cmds.nodeType(n) != "transform" or _uuid(n) in exclure:
            continue
        m = rx.match(_short(n))
        if m:
            pris.add(int(m.group(1)))
    return pris

def _numeroter(lot, renumeroter):
    exclure = set(it[0] for it in lot)
    groupes = {}
    for it in lot:
        groupes.setdefault((it[1], it[2]), []).append(it)
    plan = []
    for (base, typ), items in groupes.items():
        pris = _numeros_pris(base, typ, exclure)
        attrib = {}
        if not renumeroter:
            for u, _, _, num in items:
                if num is not None and num > 0 and num not in pris:
                    attrib[u] = num
                    pris.add(num)
        n = 1
        for u, _, _, _ in items:
            if u in attrib:
                continue
            while n in pris:
                n += 1
            attrib[u] = n
            pris.add(n)
        plan.extend((u, "{}_{:02d}_{}".format(base, attrib[u], typ)) for u, _, _, _ in items)
    return plan

def _renommer_shapes(u):
    """Renomme les shapes en <Transform>Shape, SAUF les aiLightBlocker (laissés intacts)."""
    p = _path(u)
    if not p or _est_ref(p):
        return
    for sh in cmds.listRelatives(p, shapes=True, fullPath=True, noIntermediate=True) or []:
        if _est_ref(sh):
            continue
        if cmds.nodeType(sh) == "aiLightBlocker":
            continue
        if len(cmds.listRelatives(sh, allParents=True) or []) > 1:
            continue
        voulu = _short(p) + "Shape"
        if _short(sh) != voulu:
            cmds.rename(sh, voulu)

def _appliquer(plan):
    a_faire = []
    for u, n in plan:
        p = _path(u)
        if not p or _est_ref(p):
            continue
        if _short(p) != n:
            a_faire.append((u, n, _short(p)))
    for i, (u, _, _) in enumerate(a_faire):
        cmds.rename(_path(u), "tmpSDT_{}".format(i))
    faits = []
    for u, voulu, ancien in a_faire:
        nouveau = cmds.rename(_path(u), voulu)
        if nouveau != voulu:
            cmds.warning("Nom déjà pris ailleurs, Maya a mis : {}".format(nouveau))
        faits.append((ancien, nouveau))
    for u, _ in plan:
        _renommer_shapes(u)
    return faits


# =====================================================================  cible / portée

def _selection():
    out = []
    for s in cmds.ls(orderedSelection=True, long=True) or []:
        if "." in s or not s.startswith("|") or not _existe(s):
            continue
        if cmds.nodeType(s) != "transform":
            s = _parent(s)
        if s and _est_transform(s) and s not in out:
            out.append(s)
    return out

def _contexte(besoin_selection=False, silencieux=False):
    def avert(msg):
        if not silencieux:
            cmds.warning(msg)
        return None

    sel = _selection()
    v = ETAT["verrou"]
    if v is not None:
        cible = None if v == "WORLD" else _path(v)
        if v != "WORLD" and cible is None:
            ETAT["verrou"] = None
            _lock_off()
            return avert("La cible verrouillée n'existe plus, verrou retiré")
        prefix = (cible + "|") if cible else "|"
        items = [s for s in sel if s.startswith(prefix) and s != cible]
        hors = [s for s in sel if s != cible and not s.startswith(prefix)]
        if hors:
            return avert("Sélection hors de la cible verrouillée ({})".format(_nom_cible(cible)))
    else:
        if not sel:
            return avert("Sélectionnez un dossier ou des objets")
        if len(sel) == 1 and _est_groupe(sel[0]):
            cible, items = sel[0], []
        else:
            parents = set(_parent(s) for s in sel)
            if len(parents) > 1:
                return avert("Les objets doivent être dans le même dossier (ou verrouillez la cible)")
            cible, items = parents.pop(), sel
    explicite = bool(items)
    if besoin_selection and not explicite:
        return avert("Sélectionnez des objets dans la cible")
    if not explicite:
        items = _enfants(cible)
    return cible, items, explicite

def _lock_off():
    if QT["lock_off"]:
        QT["lock_off"]()
    elif UI.get("lock") and cmds.checkBox(UI["lock"], exists=True):
        cmds.checkBox(UI["lock"], edit=True, value=False)


def _opt(cle):
    if QT["opts"]:
        return QT["opts"](cle)
    c = UI.get(cle)
    if not c:
        return None
    if cle in ("rec", "renum", "lgt_rec", "lgt_renum", "lgt_grp_rename"):
        return cmds.checkBox(c, q=True, value=True)
    if cle == "min":
        return cmds.intField(c, q=True, value=True)
    return cmds.optionMenu(c, q=True, value=True)

def _maj_label(*_):
    try:
        _maj_label_impl()
    except Exception:
        pass

def _maj_label_impl():
    if not QT["label"] and (not UI.get("cible") or not cmds.text(UI["cible"], exists=True)):
        return
    ctx = _contexte(silencieux=True)
    if not ctx:
        t1, t2 = "Cible : -", "Portée : -"
    else:
        cible, items, expl = ctx
        t1 = "Cible : {}{}".format(_nom_cible(cible), "   [verrouillée]" if ETAT["verrou"] else "")
        t2 = "Portée : {} objet(s) sélectionné(s)".format(len(items)) if expl \
            else "Portée : tous les enfants ({})".format(len(items))
    if QT["label"]:
        QT["label"](t1, t2)
        return
    cmds.text(UI["cible"], edit=True, label=t1)
    cmds.text(UI["portee"], edit=True, label=t2)

def _toggle_lock(valeur):
    if not valeur:
        ETAT["verrou"] = None
    else:
        ETAT["verrou"] = None
        ctx = _contexte()
        if ctx:
            ETAT["verrou"] = "WORLD" if ctx[0] is None else _uuid(ctx[0])
            if ETAT["verrou"] is None:
                _lock_off()
        else:
            _lock_off()
    _maj_label()


# =====================================================================  SETDRESS : AUTO & ACTIONS

def _supprimer_vides_rec(items):
    uu = [_uuid(p) for p in _avec_descendants(items) if not _est_ref(p)]
    noms = []
    while True:
        vides = [u for u in uu if _path(u) and _est_groupe(_path(u))
                 and not cmds.listRelatives(_path(u), children=True)]
        if not vides:
            break
        noms += [_short(_path(u)) for u in vides]
        cmds.delete([_path(u) for u in vides])
    return noms

def _supprimer_historique(items):
    meshes = [p for p in items if _est_mesh(p) and not _est_ref(p)]
    if not meshes:
        return 0
    try:
        cmds.delete(meshes, constructionHistory=True)
        return len(meshes)
    except Exception:
        count = 0
        for m in meshes:
            try:
                cmds.delete(m, constructionHistory=True)
                count += 1
            except Exception:
                pass
        return count

def _auto_regrouper_dossier(dossier_u, mini, mode, est_cible=False):
    dossier = None if dossier_u is None else _path(dossier_u)
    if dossier_u is not None and not dossier:
        return []

    enfants = [k for k in _enfants(dossier) if _type(k) and not _est_ref(k)]
    if not enfants:
        return []

    a_des_groupes = any(_est_groupe(k) for k in enfants)
    encapsuler_isoles = est_cible or a_des_groupes

    fam_parent = None
    if dossier:
        fam_parent = famille(analyser_intelligent(_short(dossier))["base"]).lower()

    groupes = {}
    for p in enfants:
        t = _type(p)
        inf = analyser_intelligent(_short(p))
        if t == "grp" and inf["num"] is None:
            continue
        cle = famille(inf["base"]) if mode == "Famille" else inf["base"]
        groupes.setdefault(cle, []).append((_uuid(p), t))

    crees = []
    for cle in sorted(groupes, key=_cle_naturelle):
        paire_lst = groupes[cle]
        uu = [u for u, _ in paire_lst]
        est_mesh_isole = (len(uu) == 1 and paire_lst[0][1] == "mesh" and encapsuler_isoles)

        if len(uu) < mini and not est_mesh_isole:
            continue
        if fam_parent and cle.lower() == fam_parent:
            continue

        nom_grp = cle + "_grp"
        dpath = None if dossier_u is None else _path(dossier_u)
        existant = [k for k in _enfants(dpath)
                    if _short(k) == nom_grp and _est_groupe(k) and _uuid(k) not in uu]
        if existant:
            g = existant[0]
        else:
            g = cmds.group(empty=True, name=nom_grp, parent=dpath) if dpath \
                else cmds.group(empty=True, name=nom_grp, world=True)
            g = cmds.ls(g, long=True)[0]
            _marquer(g)
        gu = _uuid(g)
        a_bouger = [_path(u) for u in uu if _path(u) and _parent(_path(u)) != _path(gu)]
        if a_bouger:
            cmds.parent(a_bouger, _path(gu))
            crees.append((_short(_path(gu)), len(a_bouger)))
    return crees

@_undo
def act_auto():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    cible_u = None if cible is None else _uuid(cible)
    mini = _opt("min") or 2
    mode = _opt("mode") or "Famille"
    renum = _opt("renum")

    vides = _supprimer_vides_rec(items)

    cible_p = None if cible_u is None else _path(cible_u)
    tous = _avec_descendants(_enfants(cible_p))
    refs = [p for p in tous if _est_ref(p)]
    editables = _tri_nat([p for p in tous if _type(p) and not _est_ref(p)])

    nb_hist = _supprimer_historique(editables)

    par_parent_base = {}
    infos = {}
    for p in editables:
        inf = analyser_intelligent(_short(p))
        infos[p] = inf
        if _type(p) == "grp":
            par_parent_base.setdefault((_parent(p), inf["base"].lower()), []).append(p)

    lot_num = []
    plan_conteneurs = []
    for p in editables:
        t = _type(p)
        inf = infos[p]
        u = _uuid(p)
        if t == "mesh":
            lot_num.append((u, inf["base"], "mesh", inf["num"]))
        elif t == "grp":
            freres = par_parent_base.get((_parent(p), inf["base"].lower()), [])
            if inf["num"] is not None or len(freres) > 1:
                lot_num.append((u, inf["base"], "grp", inf["num"]))
            else:
                plan_conteneurs.append((u, "{}_grp".format(inf["base"])))

    plan_total = _numeroter(lot_num, renum) + plan_conteneurs
    faits = _appliquer(plan_total)

    cible_p = None if cible_u is None else _path(cible_u)
    dossiers = [cible_u] + [_uuid(p) for p in _avec_descendants(_enfants(cible_p))
                            if _est_groupe(p) and not _est_ref(p)]
    groupes_crees = []
    for du in dossiers:
        groupes_crees.extend(_auto_regrouper_dossier(du, mini, mode, est_cible=(du == cible_u)))

    cible_p = None if cible_u is None else _path(cible_u)
    tous_dossiers = [cible_u] + [_uuid(p) for p in _avec_descendants(_enfants(cible_p))
                                 if _est_groupe(p) and not _est_ref(p)]
    for du in tous_dossiers:
        _trier_enfants(None if du is None else _path(du), forcer_ordre="Groupes d'abord")

    L = [
        "=== AUTO TERMINÉ : {} ===".format(_nom_cible(cible_p)),
        "Renommés : {}  |  Groupes : {}  |  History : {} mesh(es)  |  Vides : {}".format(
            len(faits), len(groupes_crees), nb_hist, len(vides)),
    ]
    if refs:
        L.append("Références Maya ignorées (verrouillées) : {}".format(len(refs)))
    if groupes_crees:
        L += ["", "Hiérarchie créée :"] + ["    {}  <- {} objet(s)".format(g, n) for g, n in groupes_crees]
    if faits:
        L += ["", "Renommages ({}) :".format(len(faits))] + ["    {}  ->  {}".format(a, n) for a, n in faits[:80]]
        if len(faits) > 80:
            L.append("    ... (+{} autres)".format(len(faits) - 80))
    _log(L)

def act_lister(*_):
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    if _opt("rec"):
        items = _avec_descendants(items)
    items = [p for p in items if _type(p)]
    infos = analyser_lot(items)
    familles, non_conf = {}, []
    a_norm = doublons = vides = 0
    for p in items:
        i = infos[p]
        if i is None:
            non_conf.append(p)
        else:
            familles.setdefault(famille(i["base"]), []).append(p)

    def ligne(p):
        nonlocal a_norm, doublons, vides
        notes = []
        if not _format_ok(p):
            notes.append("à normaliser"); a_norm += 1
        if len(cmds.ls(_short(p))) > 1:
            notes.append("DOUBLON"); doublons += 1
        if _est_groupe(p) and not cmds.listRelatives(p, children=True):
            notes.append("vide"); vides += 1
        if _est_cache(p):
            notes.append("caché")
        prof = p.count("|") - (cible.count("|") if cible else 0) - 1
        return "    {}{} [{}]{}".format("  " * prof, _short(p), _type(p),
                                       ("   <- " + ", ".join(notes)) if notes else "")

    nm = sum(1 for p in items if _type(p) == "mesh")
    L = ["CIBLE : {}".format(_nom_cible(cible)),
         "{} objet(s) : {} mesh(es), {} groupe(s){}".format(len(items), nm, len(items) - nm,
                                                          "  (récursif)" if _opt("rec") else ""),
         ""]
    for f in sorted(familles, key=_cle_naturelle):
        lst = _tri_nat(familles[f])
        n = sum(1 for p in lst if _type(p) == "mesh")
        L.append("{}  ->  {} mesh(es), {} groupe(s)".format(f, n, len(lst) - n))
        L.extend(ligne(p) for p in lst)
    if non_conf:
        L.append("NON CONFORMES (utilisez AUTO ou Renommer) :")
        L.extend(ligne(p) for p in _tri_nat(non_conf))
    L += ["", "À normaliser : {}   Doublons : {}   Groupes vides : {}".format(a_norm, doublons, vides)]
    _log(L)

def _trier_enfants(parent, forcer_ordre=None):
    ordre = forcer_ordre or _opt("ordre") or "Nom"
    def cle(p):
        t = _type(p)
        rang = 0
        if ordre == "Groupes d'abord":
            rang = 0 if t == "grp" else 1
        elif ordre == "Meshes d'abord":
            rang = 0 if t == "mesh" else 1
        return (rang, _cle_naturelle(_short(p)))
    uu = [_uuid(k) for k in sorted(_enfants(parent), key=cle) if not _est_ref(k)]
    for u in reversed(uu):
        p = _path(u)
        if p:
            cmds.reorder(p, front=True)

@_undo
def act_trier():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    parents = [cible]
    if _opt("rec"):
        parents += [p for p in _avec_descendants(items) if _est_groupe(p)]
    uu = [None if p is None else _uuid(p) for p in parents]
    for u in uu:
        _trier_enfants(None if u is None else _path(u))
    _log(["Trié : {} dossier(s) dans {}".format(len(uu), _nom_cible(cible))])

@_undo
def act_normaliser():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    if _opt("rec"):
        items = _avec_descendants(items)
    items = _tri_nat([p for p in items if _type(p) and not _est_ref(p)])
    infos = analyser_lot(items)
    lot, ignores = [], []
    for p in items:
        i, t = infos[p], _type(p)
        if i is None:
            ignores.append(_short(p))
        elif t == "grp" and (i["num"] is None or _est_categorie(p)):
            continue
        else:
            lot.append((_uuid(p), i["base"], t, i["num"]))
    faits = _appliquer(_numeroter(lot, _opt("renum")))
    L = ["Normalisé dans {} : {} renommé(s)".format(_nom_cible(cible), len(faits))]
    L += ["    {}  ->  {}".format(a, n) for a, n in faits]
    if ignores:
        L += ["", "Ignorés (non conformes -> utilisez AUTO ou Renommer) :"] + ["    " + n for n in ignores]
    _log(L)

@_undo
def act_renommer():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, expl = ctx
    items = [p for p in items if _type(p) and not _est_ref(p)]
    if not items:
        return cmds.warning("Aucun mesh ni groupe à renommer")
    if not expl and not _confirmer("Rien de sélectionné dans {} :\nrenommer ses {} enfants ?"
                                   .format(_nom_cible(cible), len(items))):
        return
    i = analyser_intelligent(_short(items[0]))
    proposition = cmds.optionVar(q="sdt_dernierNom") if cmds.optionVar(exists="sdt_dernierNom") \
        else (i["base"] if i else "")
    rep = _demander("Renommer", "Nom ({} objet(s)) -> Nom_01_mesh / Nom_01_grp :".format(len(items)),
                    proposition)
    if rep is None:
        return
    base = _nettoyer(rep)
    if not base:
        return cmds.warning("Nom vide")
    cmds.optionVar(stringValue=("sdt_dernierNom", base))
    lot = [(_uuid(p), base, _type(p), None) for p in items]
    faits = _appliquer(_numeroter(lot, True))
    _log(["Renommé : {}".format(len(faits))] + ["    {}  ->  {}".format(a, n) for a, n in faits])

@_undo
def act_regrouper():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    directs = [p for p in items if _parent(p) == cible and not _est_ref(p)]
    mode, mini = _opt("mode"), _opt("min")
    familles = {}
    for p in directs:
        t = _type(p)
        if not t or _est_categorie(p):
            continue
        i = analyser_intelligent(_short(p))
        if t == "grp" and i["num"] is None:
            continue
        cle = famille(i["base"]) if mode == "Famille" else i["base"]
        familles.setdefault(cle, []).append(_uuid(p))

    L = ["Regroupé dans {} ({}, min {}) :".format(_nom_cible(cible), mode, mini)]
    for cle in sorted(familles, key=_cle_naturelle):
        uu = familles[cle]
        if len(uu) < mini:
            continue
        nom = cle + "_grp"
        existant = [k for k in _enfants(cible) if _short(k) == nom and _est_groupe(k) and _uuid(k) not in uu]
        if existant:
            g = existant[0]
        else:
            g = cmds.group(empty=True, name=nom, parent=cible) if cible else cmds.group(empty=True, name=nom, world=True)
            g = cmds.ls(g, long=True)[0]
            _marquer(g)
        gu = _uuid(g)
        a_bouger = [_path(u) for u in uu if _parent(_path(u)) != _path(gu)]
        if a_bouger:
            cmds.parent(a_bouger, _path(gu))
        _trier_enfants(_path(gu))
        L.append("    {}  <- {} objet(s)".format(_short(_path(gu)), len(uu)))
    _trier_enfants(cible)
    _log(L)

@_undo
def act_degrouper():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, expl = ctx
    groupes = [p for p in items if _est_groupe(p) and not _est_ref(p) and (expl or _est_categorie(p))]
    if not groupes:
        return cmds.warning("Aucun groupe à défaire (sans sélection : seulement ceux créés par 'Regrouper')")
    pas_outil = [p for p in groupes if not _est_categorie(p)]
    if pas_outil and not _confirmer("{} groupe(s) n'ont pas été créés par l'outil (ex: {}).\nLes défaire quand même ?"
                                    .format(len(pas_outil), _short(pas_outil[0]))):
        return
    parents = set()
    for u in [_uuid(g) for g in groupes]:
        g = _path(u)
        par = _parent(g)
        kids = cmds.listRelatives(g, children=True, fullPath=True) or []
        if kids:
            cmds.parent(kids, par) if par else cmds.parent(kids, world=True)
        parents.add(None if par is None else _uuid(par))
        cmds.delete(_path(u))
    for pu in parents:
        _trier_enfants(None if pu is None else _path(pu))
    _log(["Dégroupé : {} groupe(s)".format(len(groupes))])

@_undo
def act_parent():
    ctx = _contexte(besoin_selection=True)
    if not ctx:
        return
    cible, items, _ = ctx
    hauts = _hauts(items)
    i = analyser_intelligent(_short(hauts[0]))
    rep = _demander("Groupe parent", "Nom du groupe parent (_grp ajouté auto) :",
                    famille(i["base"]) + "_grp")
    if rep is None:
        return
    nom = re.sub(r"[^A-Za-z0-9_]", "_", rep.strip())
    nom = re.sub(r"_grp$", "", re.sub(r"_+", "_", nom).strip("_"), flags=re.IGNORECASE)
    if not nom:
        return cmds.warning("Nom vide")
    nom = ("_" + nom if nom[0].isdigit() else nom) + "_grp"

    parents = set(_parent(p) for p in hauts)
    dest = parents.pop() if len(parents) == 1 else cible
    hu = [_uuid(p) for p in hauts]
    existant = [k for k in _enfants(dest) if _short(k) == nom and _est_groupe(k) and _uuid(k) not in hu]
    if existant:
        g = existant[0]
    else:
        g = cmds.group(empty=True, name=nom, parent=dest) if dest else cmds.group(empty=True, name=nom, world=True)
        g = cmds.ls(g, long=True)[0]
    gu = _uuid(g)
    a_bouger = [_path(u) for u in hu if _parent(_path(u)) != _path(gu)]
    if a_bouger:
        cmds.parent(a_bouger, _path(gu))
    _trier_enfants(_path(gu))
    cmds.select(_path(gu))
    _log(["{} objet(s) mis dans {}".format(len(hu), _short(_path(gu)))])

def _prochain(base, typ, cache):
    cle = (base, typ)
    if cle not in cache:
        cache[cle] = _numeros_pris(base, typ, set())
    n = max(cache[cle] | {0}) + 1
    cache[cle].add(n)
    return "{}_{:02d}_{}".format(base, n, typ)

def _renum_copie(u, info, cache):
    p = _path(u)
    t = _type(p)
    if not t or not info or (t == "grp" and info["num"] is None):
        return False
    voulu = _prochain(info["base"], t, cache)
    if cmds.rename(p, voulu) != voulu:
        cmds.warning("Nom déjà pris, Maya a mis autre chose que {}".format(voulu))
    _renommer_shapes(u)
    return True

@_undo
def act_dupliquer():
    ctx = _contexte(besoin_selection=True)
    if not ctx:
        return
    sources = [_uuid(p) for p in _hauts(ctx[1])]
    copies = 1
    if cmds.getModifiers() & 1:
        rep = _demander("Dupliquer", "Nombre de copies :", "1")
        if rep is None:
            return
        try:
            copies = max(1, int(rep))
        except ValueError:
            return cmds.warning("Nombre invalide")
    cache, nouveaux, L = {}, [], []
    for su in sources:
        src = _path(su)
        info_src = analyser_intelligent(_short(src))
        for _ in range(copies):
            cmds.duplicate(src, returnRootsOnly=True)
            du = _uuid(cmds.ls(selection=True, long=True)[0])
            enfants = [_uuid(c) for c in reversed(cmds.listRelatives(_path(du), allDescendents=True,
                                                                     type="transform", fullPath=True) or [])]
            _renum_copie(du, info_src, cache)
            for c in enfants:
                _renum_copie(c, analyser_intelligent(_short(_path(c))), cache)
            nouveaux.append(du)
            L.append("    {}  ->  {}".format(_short(src), _short(_path(du))))
    cmds.select([_path(u) for u in nouveaux])
    _log(["Dupliqué : {}".format(len(nouveaux))] + L)

@_undo
def act_vides():
    ctx = _contexte()
    if not ctx:
        return
    _, items, _ = ctx
    noms = _supprimer_vides_rec(items)
    _log(["Groupes vides supprimés : {}".format(len(noms))] + ["    " + n for n in noms])

@_undo
def act_historique():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    if _opt("rec"):
        items = _avec_descendants(items)
    nb = _supprimer_historique(items)
    _log(["Historique supprimé dans {} : {} mesh(es) traité(s)".format(_nom_cible(cible), nb)])

def act_selectionner_famille(*_):
    ctx = _contexte(besoin_selection=True)
    if not ctx:
        return
    cible, items, _ = ctx
    f = famille(analyser_intelligent(_short(items[0]))["base"])
    tous = _avec_descendants(_enfants(cible))
    lot = [p for p in tous if _type(p) and famille(analyser_intelligent(_short(p))["base"]) == f]
    cmds.select(_tri_nat(lot))
    _log(["Famille '{}' : {} objet(s) sélectionné(s)".format(f, len(lot))])

def act_selectionner_caches(*_):
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    if _opt("rec"):
        items = _avec_descendants(items)
    caches = [p for p in items if _type(p) and _est_cache(p)]
    caches = _tri_nat(_hauts(caches))

    if not caches:
        cmds.select(clear=True)
        return _log(["Aucun objet caché trouvé dans {}.".format(_nom_cible(cible))])

    cmds.select(caches, replace=True)
    nm = sum(1 for p in caches if _type(p) == "mesh")
    L = [
        "Cachés sélectionnés dans {} : {} ({} mesh(es), {} groupe(s))".format(
            _nom_cible(cible), len(caches), nm, len(caches) - nm)
    ]
    L += ["    {} [{}]".format(_short(p), _type(p)) for p in caches]
    _log(L)


# =====================================================================  LIGHTING : ANALYSE & ACTIONS

def _base_light_propre(p, cible):
    """
    Détermine une base de nom propre pour une light ou un aiLightBlocker :
      - Retire le namespace et les préfixes parasites du parent (ex: LIGHTING_VALIDE_, group2_)
      - Retire les suffixes existants (_areaLgt, _lgtBlocker, etc.)
      - Si le nom restant est générique (aiAreaLight12, transform15, pointLight50...),
        utilise le nom du sous-groupe parent (si non générique) ou le nom par défaut du type.
      - Conserve les noms custom utiles (DOMELIGHT, SOL, CHOCOLATERIE, etc.).
    """
    nt = _type_light_node(p)
    _, defaut, _ = LIGHT_TYPES[nt]
    brut = _sans_ns(_short(p))

    # Retire le préfixe du parent direct ou de la cible si collé au début (ex: LIGHTING_VALIDE_aiAreaLight1)
    for anc in (_parent(p), cible):
        if anc:
            anc_s = _sans_ns(_short(anc))
            if brut.lower().startswith(anc_s.lower() + "_"):
                brut = brut[len(anc_s) + 1:]

    # Retire d'éventuels suffixes déjà présents
    brut = RX_LIGHT_SUF.sub("", brut)

    # Si c'est un nom générique Maya/Arnold (aiAreaLight12, transform15, aiAreaLight24_jsp3 -> on teste aussi le 1er token)
    if RX_LIGHT_GENERIC.match(brut):
        par = _parent(p)
        if par and par != cible:
            par_nom = _nettoyer(_short(par))
            if par_nom and not RX_LIGHT_GENERIC.match(par_nom):
                return par_nom, None
        return defaut, None

    # Sinon c'est un nom custom (ex: SOL, CHOCOLATERIE, DOMELIGHT, Rue_02)
    inf = analyser_intelligent(brut)
    base = inf["base"]
    if RX_LIGHT_GENERIC.match(base):
        return defaut, inf["num"]
    return base, inf["num"]

def _trier_lights_dossier(parent):
    """Trie un dossier Lighting : Groupes d'abord, puis par type de light (Dome, Area, Photo, Spot, Point, Blocker)."""
    def cle(p):
        if _est_groupe(p):
            return (0, _cle_naturelle(_short(p)))
        nt = _type_light_node(p)
        if nt:
            return (LIGHT_TYPES[nt][2], _cle_naturelle(_short(p)))
        return (99, _cle_naturelle(_short(p)))

    uu = [_uuid(k) for k in sorted(_enfants(parent), key=cle) if not _est_ref(k)]
    for u in reversed(uu):
        p = _path(u)
        if p:
            cmds.reorder(p, front=True)

@_undo
def act_lgt_auto():
    """
    AUTO Lighting :
      1. Supprime les groupes vides dans la cible
      2. Renomme toutes les lights & aiLightBlocker avec suffixe adapté (_areaLgt, _pointLgt, _domeLgt, _photoLgt, _lgtBlocker...)
         sans jamais toucher aux shapes ni aux connexions des aiLightBlocker
      3. Normalise les sous-groupes en <Nom>_grp
      4. Trie tout l'Outliner par type
    """
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    cible_u = None if cible is None else _uuid(cible)
    renum = _opt("lgt_renum")

    vides = _supprimer_vides_rec(items)

    cible_p = None if cible_u is None else _path(cible_u)
    tous = _avec_descendants(_enfants(cible_p))
    editables = _tri_nat([p for p in tous if not _est_ref(p)])

    lot_num = []
    plan_grps = []

    for p in editables:
        nt = _type_light_node(p)
        if nt:
            suf = LIGHT_TYPES[nt][0]
            base, num = _base_light_propre(p, cible_p)
            lot_num.append((_uuid(p), base, suf, num))
        elif _est_groupe(p):
            inf = analyser_intelligent(_short(p))
            if inf["num"] is not None:
                lot_num.append((_uuid(p), inf["base"], "grp", inf["num"]))
            else:
                plan_grps.append((_uuid(p), "{}_grp".format(inf["base"])))

    plan_total = _numeroter(lot_num, renum) + plan_grps
    faits = _appliquer(plan_total)

    cible_p = None if cible_u is None else _path(cible_u)
    dossiers = [cible_u] + [_uuid(p) for p in _avec_descendants(_enfants(cible_p))
                            if _est_groupe(p) and not _est_ref(p)]
    for du in dossiers:
        _trier_lights_dossier(None if du is None else _path(du))

    L = [
        "=== AUTO LIGHTING TERMINÉ : {} ===".format(_nom_cible(cible_p)),
        "Renommés : {}  |  Groupes vides supprimés : {}".format(len(faits), len(vides)),
    ]
    if faits:
        L += ["", "Renommages ({}) :".format(len(faits))] + ["    {}  ->  {}".format(a, n) for a, n in faits[:80]]
        if len(faits) > 80:
            L.append("    ... (+{} autres)".format(len(faits) - 80))
    _log(L)

@_undo
def act_lgt_grouper_renommer():
    """
    Sélectionnez plusieurs lights / blockers -> crée <Nom>_grp, les met dedans,
    et (si l'option est cochée) les renomme proprement : <Nom>_01_areaLgt, <Nom>_01_lgtBlocker, etc.
    """
    ctx = _contexte(besoin_selection=True)
    if not ctx:
        return
    cible, items, _ = ctx
    hauts = _hauts([p for p in items if not _est_ref(p)])
    if not hauts:
        return cmds.warning("Aucun objet éditable sélectionné")

    prop = cmds.optionVar(q="sdt_lgt_dernierGrp") if cmds.optionVar(exists="sdt_lgt_dernierGrp") else "Key"
    rep = _demander(
        "Grouper & Renommer Lights",
        "Nom du groupe (_grp ajouté auto) pour {} objet(s) :".format(len(hauts)),
        prop,
    )
    if rep is None:
        return
    base = _nettoyer(rep)
    if not base:
        return cmds.warning("Nom vide")
    cmds.optionVar(stringValue=("sdt_lgt_dernierGrp", base))
    nom_grp = base + "_grp"

    parents = set(_parent(p) for p in hauts)
    dest = parents.pop() if len(parents) == 1 else cible
    hu = [_uuid(p) for p in hauts]

    existant = [k for k in _enfants(dest) if _short(k) == nom_grp and _est_groupe(k) and _uuid(k) not in hu]
    if existant:
        g = existant[0]
    else:
        g = cmds.group(empty=True, name=nom_grp, parent=dest) if dest else cmds.group(empty=True, name=nom_grp, world=True)
        g = cmds.ls(g, long=True)[0]
        _marquer(g)
    gu = _uuid(g)

    a_bouger = [_path(u) for u in hu if _path(u) and _parent(_path(u)) != _path(gu)]
    if a_bouger:
        cmds.parent(a_bouger, _path(gu))

    faits = []
    if _opt("lgt_grp_rename"):
        enfants_g = _tri_nat(_avec_descendants(_enfants(_path(gu))))
        lot = []
        for p in enfants_g:
            if _est_ref(p):
                continue
            nt = _type_light_node(p)
            if nt:
                lot.append((_uuid(p), base, LIGHT_TYPES[nt][0], None))
        faits = _appliquer(_numeroter(lot, True))

    _trier_lights_dossier(_path(gu))
    if dest:
        _trier_lights_dossier(dest)
    cmds.select(_path(gu))

    L = ["Groupe '{}' : {} objet(s) regroupé(s)".format(_short(_path(gu)), len(hu))]
    if faits:
        L += ["Renommés ({}) :".format(len(faits))] + ["    {}  ->  {}".format(a, n) for a, n in faits]
    _log(L)

@_undo
def act_lgt_renommer():
    """Renomme les lights/blockers sélectionnés avec un nom custom + suffixe auto selon leur type."""
    ctx = _contexte(besoin_selection=True)
    if not ctx:
        return
    _, items, _ = ctx
    if _opt("lgt_rec"):
        items = _avec_descendants(items)
    lights = _tri_nat([p for p in items if _est_light_ou_blocker(p) and not _est_ref(p)])
    if not lights:
        return cmds.warning("Aucune light ni aiLightBlocker dans la sélection")

    prop = cmds.optionVar(q="sdt_lgt_dernierNom") if cmds.optionVar(exists="sdt_lgt_dernierNom") else "Key"
    rep = _demander(
        "Renommer Lights",
        "Nom de base ({} light(s)/blocker(s)) -> Nom_01_<type> :".format(len(lights)),
        prop,
    )
    if rep is None:
        return
    base = _nettoyer(rep)
    if not base:
        return cmds.warning("Nom vide")
    cmds.optionVar(stringValue=("sdt_lgt_dernierNom", base))

    lot = [(_uuid(p), base, LIGHT_TYPES[_type_light_node(p)][0], None) for p in lights]
    faits = _appliquer(_numeroter(lot, True))
    _log(["Lights renommées : {}".format(len(faits))] + ["    {}  ->  {}".format(a, n) for a, n in faits])

def act_lgt_lister(*_):
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    if _opt("lgt_rec"):
        items = _avec_descendants(items)

    par_type = {}
    caches = 0
    for p in items:
        nt = _type_light_node(p)
        if nt:
            par_type.setdefault(nt, []).append(p)
            if _est_cache(p):
                caches += 1

    total = sum(len(v) for v in par_type.values())
    L = [
        "LIGHTING CIBLE : {}".format(_nom_cible(cible)),
        "Total : {} light(s) / blocker(s)   (cachés : {})".format(total, caches),
        "",
    ]
    for nt in sorted(par_type, key=lambda k: LIGHT_TYPES[k][2]):
        lst = _tri_nat(par_type[nt])
        suf = LIGHT_TYPES[nt][0]
        L.append("{} [_{}]  ->  {}".format(nt, suf, len(lst)))
        for p in lst:
            tag = "   <- caché" if _est_cache(p) else ""
            L.append("    {}{}".format(_short(p), tag))
    _log(L)

@_undo
def act_lgt_trier():
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    parents = [cible]
    if _opt("lgt_rec"):
        parents += [p for p in _avec_descendants(items) if _est_groupe(p)]
    uu = [None if p is None else _uuid(p) for p in parents]
    for u in uu:
        _trier_lights_dossier(None if u is None else _path(u))
    _log(["Trié par type : {} dossier(s) dans {}".format(len(uu), _nom_cible(cible))])

def act_lgt_select_type(*_):
    """Sélectionne toutes les lights/blockers du même type que le 1er objet sélectionné."""
    ctx = _contexte(besoin_selection=True)
    if not ctx:
        return
    cible, items, _ = ctx
    nt = _type_light_node(items[0])
    if not nt:
        return cmds.warning("Sélectionnez une light ou un aiLightBlocker comme référence")
    tous = _avec_descendants(_enfants(cible))
    lot = _tri_nat([p for p in tous if _type_light_node(p) == nt])
    cmds.select(lot, replace=True)
    _log(["Type '{}' : {} objet(s) sélectionné(s)".format(nt, len(lot))])

def act_lgt_select_caches(*_):
    ctx = _contexte()
    if not ctx:
        return
    cible, items, _ = ctx
    if _opt("lgt_rec"):
        items = _avec_descendants(items)
    caches = _tri_nat([p for p in items if (_est_light_ou_blocker(p) or _est_groupe(p)) and _est_cache(p)])
    if not caches:
        cmds.select(clear=True)
        return _log(["Aucune light/blocker caché dans {}.".format(_nom_cible(cible))])
    cmds.select(caches, replace=True)
    L = ["Lights/Blockers cachés sélectionnés : {}".format(len(caches))]
    L += ["    {}".format(_short(p)) for p in caches]
    _log(L)


# =====================================================================  fenêtre

def ouvrir():
    if cmds.window(WIN, exists=True):
        cmds.deleteUI(WIN)
    cmds.window(WIN, title="SetDress & Lighting Toolbox v2.3", widthHeight=(420, 780), sizeable=True)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=4, columnAttach=("both", 6))

    # --- Cible commune aux deux onglets ---
    cmds.frameLayout(label="Cible (jamais renommée)", marginWidth=6, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
    UI["cible"] = cmds.text(label="", align="left", font="boldLabelFont")
    UI["portee"] = cmds.text(label="", align="left")
    UI["lock"] = cmds.checkBox(label="Verrouiller la cible", value=bool(ETAT["verrou"]),
                               changeCommand=_toggle_lock)
    cmds.setParent("..")
    cmds.setParent("..")

    # --- Onglets ---
    tabs = cmds.tabLayout(innerMarginWidth=4, innerMarginHeight=4)

    # ===================== ONGLET 1 : SETDRESS =====================
    tab_sd = cmds.columnLayout(adjustableColumn=True, rowSpacing=4)

    cmds.button(
        label="AUTO : Analyser, Renommer & Organiser (Récursif)",
        height=36,
        backgroundColor=(0.22, 0.48, 0.36),
        command=act_auto,
        annotation="Nettoie tout le dossier : vides, Delete History, namespaces, noms, hiérarchie par famille, meshes isolés et tri",
    )

    cmds.frameLayout(label="Options", marginWidth=6, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
    UI["rec"] = cmds.checkBox(label="Récursif (sous-groupes aussi)", value=True)
    UI["renum"] = cmds.checkBox(label="Renuméroter 01, 02... sans trous", value=True)
    UI["mode"] = cmds.optionMenu(label="Regrouper par  ")
    cmds.menuItem(label="Famille")
    cmds.menuItem(label="Nom de base")
    cmds.rowLayout(numberOfColumns=2)
    cmds.text(label="Min. par groupe  ")
    UI["min"] = cmds.intField(value=2, minValue=1, width=50)
    cmds.setParent("..")
    UI["ordre"] = cmds.optionMenu(label="Ordre de tri    ")
    for o in ("Groupes d'abord", "Nom", "Meshes d'abord"):
        cmds.menuItem(label=o)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout(label="Actions manuelles", marginWidth=6, marginHeight=4)
    cmds.gridLayout(numberOfColumns=3, cellWidthHeight=(126, 28))
    for label, cmd, ann in [
        ("Lister", act_lister, "Liste par famille + problèmes (format, doublons, vides, cachés)"),
        ("Trier", act_trier, "Ordre naturel dans l'Outliner"),
        ("Normaliser noms", act_normaliser, "X_mesh06 / X_mesh1 / X_grp2 -> Nom_NN_mesh / Nom_NN_grp"),
        ("Renommer...", act_renommer, "Un nom -> Nom_01_mesh, Nom_02_mesh... / Nom_01_grp..."),
        ("Regrouper", act_regrouper, "Crée Famille_grp et met les objets dedans"),
        ("Dégrouper", act_degrouper, "Sans sélection : défait les groupes créés par Regrouper"),
        ("Mettre dans parent...", act_parent, "Met la sélection dans un groupe parent"),
        ("Dupliquer", act_dupliquer, "Copie avec le numéro suivant (Shift+clic : plusieurs)"),
        ("Suppr. groupes vides", act_vides, "Supprime les groupes vides"),
        ("Suppr. historique", act_historique, "Delete by Type > History sur les meshes"),
        ("Sélect. famille", act_selectionner_famille, "Sélectionne toute la famille du 1er objet"),
        ("Sélect. cachés", act_selectionner_caches, "Sélectionne les meshes et groupes cachés"),
    ]:
        cmds.button(label=label, command=cmd, annotation=ann)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.setParent("..")  # fin tab_sd

    # ===================== ONGLET 2 : LIGHTING =====================
    tab_lgt = cmds.columnLayout(adjustableColumn=True, rowSpacing=5)

    cmds.button(
        label="AUTO LIGHTING : Clean Noms, Blockers & Tri",
        height=36,
        backgroundColor=(0.52, 0.42, 0.20),
        command=act_lgt_auto,
        annotation="Renomme toutes les lights & aiLightBlocker selon leur type, nettoie les préfixes, supprime les vides et trie",
    )

    cmds.button(
        label="Grouper la sélection & Renommer (_grp)...",
        height=34,
        backgroundColor=(0.26, 0.40, 0.56),
        command=act_lgt_grouper_renommer,
        annotation="Met les lights/blockers sélectionnés dans <Nom>_grp et les renomme proprement selon leur type",
    )

    cmds.frameLayout(label="Options Lighting", marginWidth=6, marginHeight=4)
    cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
    UI["lgt_rec"] = cmds.checkBox(label="Récursif (sous-groupes aussi)", value=True)
    UI["lgt_renum"] = cmds.checkBox(label="Renuméroter 01, 02... sans trous", value=True)
    UI["lgt_grp_rename"] = cmds.checkBox(
        label="Renommer les lights dedans lors du 'Grouper & Renommer'", value=True
    )
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.frameLayout(label="Actions Lighting", marginWidth=6, marginHeight=4)
    cmds.gridLayout(numberOfColumns=3, cellWidthHeight=(126, 28))
    for label, cmd, ann in [
        ("Lister Lights", act_lgt_lister, "Bilan par type (Area, Point, Dome, Photo, Spot, Blocker)"),
        ("Renommer...", act_lgt_renommer, "Renomme les lights/blockers sélectionnés avec suffixe auto"),
        ("Trier par type", act_lgt_trier, "Groupes > Dome > Area > Photo > Spot > Point > Blockers"),
        ("Sélect. même type", act_lgt_select_type, "Sélectionne toutes les lights du même type dans la cible"),
        ("Sélect. cachées", act_lgt_select_caches, "Sélectionne les lights/blockers cachés"),
        ("Suppr. vides", act_vides, "Supprime les groupes vides"),
    ]:
        cmds.button(label=label, command=cmd, annotation=ann)
    cmds.setParent("..")
    cmds.setParent("..")

    cmds.setParent("..")  # fin tab_lgt

    cmds.tabLayout(tabs, edit=True, tabLabel=((tab_sd, "  SetDress  "), (tab_lgt, "  Lighting  ")))
    cmds.setParent("..")  # fin tabs

    # --- Log commun ---
    UI["log"] = cmds.scrollField(
        editable=False, wordWrap=False, height=250,
        text="Sélectionnez un dossier (ex: LIGHTING_VALIDE) puis utilisez l'onglet SetDress ou Lighting."
    )
    cmds.scriptJob(event=["SelectionChanged", _maj_label], parent=WIN)
    cmds.showWindow(WIN)
    _maj_label()


def show_cmds():
    """Ancienne fenêtre cmds (secours)."""
    return ouvrir()


SD_ACTIONS = [
    (u"Lister", "act_lister", u"Liste par famille + problèmes (format, doublons, vides, cachés)"),
    (u"Trier", "act_trier", u"Ordre naturel dans l'Outliner"),
    (u"Normaliser noms", "act_normaliser", u"X_mesh06 / X_mesh1 / X_grp2 -> Nom_NN_mesh / Nom_NN_grp"),
    (u"Renommer...", "act_renommer", u"Un nom -> Nom_01_mesh, Nom_02_mesh... / Nom_01_grp..."),
    (u"Regrouper", "act_regrouper", u"Crée Famille_grp et met les objets dedans"),
    (u"Dégrouper", "act_degrouper", u"Sans sélection : défait les groupes créés par Regrouper"),
    (u"Mettre dans parent...", "act_parent", u"Met la sélection dans un groupe parent"),
    (u"Dupliquer", "act_dupliquer", u"Copie avec le numéro suivant"),
    (u"Suppr. groupes vides", "act_vides", u"Supprime les groupes vides"),
    (u"Suppr. historique", "act_historique", u"Delete by Type > History sur les meshes"),
    (u"Sélect. famille", "act_selectionner_famille", u"Sélectionne toute la famille du 1er objet"),
    (u"Sélect. cachés", "act_selectionner_caches", u"Sélectionne les meshes et groupes cachés"),
]
LGT_ACTIONS = [
    (u"Lister lights", "act_lgt_lister", u"Bilan par type (Area, Point, Dome, Photo, Spot, Blocker)"),
    (u"Renommer...", "act_lgt_renommer", u"Renomme les lights / blockers sélectionnés avec suffixe auto"),
    (u"Trier par type", "act_lgt_trier", u"Groupes > Dome > Area > Photo > Spot > Point > Blockers"),
    (u"Sélect. même type", "act_lgt_select_type", u"Sélectionne toutes les lights du même type dans la cible"),
    (u"Sélect. cachées", "act_lgt_select_caches", u"Sélectionne les lights / blockers cachés"),
    (u"Suppr. vides", "act_vides", u"Supprime les groupes vides"),
]
MODES = [u"Famille", u"Nom de base"]
ORDRES = [u"Groupes d'abord", u"Nom", u"Meshes d'abord"]


def show():
    """Point d'entrée Toolbox : fenêtre Qt au gabarit (v0.23). L'ancienne fenêtre reste : show_cmds()."""
    from jerem_toolbox.core import prefs
    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets
    from jerem_toolbox.ui import style
    from jerem_toolbox.ui.widgets import ToolDialog, big_button, button, label

    class Organizer(ToolDialog):
        TOOL_ID = "setdress_organizer"
        DEFAULT_SIZE = (460, 760)

        def build(self, layout):
            # ---- la cible, commune aux deux onglets
            card = QtWidgets.QFrame()
            card.setObjectName("orgTarget")
            card.setStyleSheet("#orgTarget{background:%s;border:1px solid %s;border-left:4px solid %s;"
                               "border-radius:8px;}" % (style.C["card"], style.C["line"], style.C["accent"]))
            cl = QtWidgets.QVBoxLayout(card)
            cl.setContentsMargins(12, 8, 12, 8)
            cl.setSpacing(2)
            self.cible = label(u"Cible : -", "h2", wrap=False)
            self.portee = label(u"Portée : -", "dim", wrap=False)
            self.lock = QtWidgets.QCheckBox(u"Verrouiller la cible (puis sélectionner dedans)")
            self.lock.setChecked(bool(ETAT["verrou"]))
            self.lock.setToolTip(u"La cible reste fixe : sélectionne ce que tu veux dedans (rien = tous ses enfants). "
                                 u"La cible n'est JAMAIS renommée.")
            self.lock.toggled.connect(self._lock)
            cl.addWidget(self.cible)
            cl.addWidget(self.portee)
            cl.addWidget(self.lock)
            layout.addWidget(card)

            self.tabs = QtWidgets.QTabWidget()
            self.tabs.addTab(self._tab_setdress(), u"SetDress")
            self.tabs.addTab(self._tab_lighting(), u"Lighting")
            self.tabs.setCurrentIndex(int(prefs.get("organizer_tab", 0) or 0))
            self.tabs.currentChanged.connect(lambda i: prefs.set("organizer_tab", int(i)))
            layout.addWidget(self.tabs)

            layout.addWidget(label(u"Journal", "h2", wrap=False))
            self.log = QtWidgets.QPlainTextEdit()
            self.log.setReadOnly(True)
            self.log.setLineWrapMode(QtWidgets.QPlainTextEdit.NoWrap)
            f = QtGui.QFont("Consolas")
            f.setStyleHint(QtGui.QFont.Monospace)
            self.log.setFont(f)
            self.log.setPlaceholderText(u"Sélectionne un dossier (ex : LIGHTING_VALIDE), puis un bouton.")
            self.log.setMinimumHeight(140)
            layout.addWidget(self.log, 1)
            self.add_more(u"Ancienne fenêtre (cmds)", show_cmds, separator=True)

            QT.update({"opts": self._opt, "log": self._log, "label": self._label,
                       "lock_off": lambda: self._set_lock(False)})
            self._timer = QtCore.QTimer(self)
            self._timer.timeout.connect(_maj_label)
            self._timer.start(600)
            _maj_label()

        # ---------------------------------------------------------------- onglets
        def _grid(self, actions):
            g = QtWidgets.QGridLayout()
            g.setSpacing(6)
            for i, (txt, fn, tip) in enumerate(actions):
                g.addWidget(button(txt, lambda *_a, n=fn: self._run(n), kind="flat", tip=tip), i // 3, i % 3)
            return g

        def _tab_setdress(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(8, 10, 8, 8)
            v.setSpacing(8)
            v.addWidget(big_button(u"AUTO : ANALYSER, RENOMMER, RANGER", lambda: self._run("act_auto"),
                                   tip=u"Tout le dossier : vides, historique, namespaces, noms, hiérarchie par "
                                       u"famille, meshes isolés, tri. Un clic = un Ctrl+Z."))
            form = QtWidgets.QFormLayout()
            form.setHorizontalSpacing(10)
            self.rec = QtWidgets.QCheckBox(u"Récursif (sous-groupes aussi)")
            self.renum = QtWidgets.QCheckBox(u"Renuméroter 01, 02... sans trous")
            for cb, key in ((self.rec, "organizer_rec"), (self.renum, "organizer_renum")):
                cb.setChecked(bool(prefs.get(key, True)))
                cb.toggled.connect(lambda on, k=key: prefs.set(k, bool(on)))
            self.mode = QtWidgets.QComboBox()
            self.mode.addItems(MODES)
            self.mini = QtWidgets.QSpinBox()
            self.mini.setRange(1, 99)
            self.mini.setMinimumHeight(30)
            self.mini.setValue(int(prefs.get("organizer_min", 2) or 2))
            self.mini.valueChanged.connect(lambda n: prefs.set("organizer_min", int(n)))
            self.ordre = QtWidgets.QComboBox()
            self.ordre.addItems(ORDRES)
            for cb, key in ((self.mode, "organizer_mode"), (self.ordre, "organizer_ordre")):
                cb.setMinimumHeight(30)
                cb.setCurrentIndex(int(prefs.get(key, 0) or 0))
                cb.currentIndexChanged.connect(lambda i, k=key: prefs.set(k, int(i)))
            form.addRow(self.rec)
            form.addRow(self.renum)
            form.addRow(u"Regrouper par", self.mode)
            form.addRow(u"Min. par groupe", self.mini)
            form.addRow(u"Ordre de tri", self.ordre)
            v.addLayout(form)
            v.addWidget(label(u"Actions une par une", "h2", wrap=False))
            v.addLayout(self._grid(SD_ACTIONS))
            v.addStretch(1)
            return w

        def _tab_lighting(self):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(8, 10, 8, 8)
            v.setSpacing(8)
            v.addWidget(big_button(u"AUTO LIGHTING : NOMS, BLOCKERS, TRI", lambda: self._run("act_lgt_auto"),
                                   tip=u"Renomme toutes les lights et aiLightBlocker selon leur type, nettoie les "
                                       u"préfixes, supprime les vides et trie. Un clic = un Ctrl+Z."))
            v.addWidget(button(u"Grouper la sélection et renommer (_grp)...", lambda: self._run("act_lgt_grouper_renommer"),
                               kind="primary", tip=u"Met les lights / blockers sélectionnés dans <Nom>_grp et les "
                                                   u"renomme selon leur type."))
            self.lgt_rec = QtWidgets.QCheckBox(u"Récursif (sous-groupes aussi)")
            self.lgt_renum = QtWidgets.QCheckBox(u"Renuméroter 01, 02... sans trous")
            self.lgt_grp = QtWidgets.QCheckBox(u"Renommer les lights dedans lors du « Grouper et renommer »")
            for cb, key in ((self.lgt_rec, "organizer_lgt_rec"), (self.lgt_renum, "organizer_lgt_renum"),
                            (self.lgt_grp, "organizer_lgt_grp")):
                cb.setChecked(bool(prefs.get(key, True)))
                cb.toggled.connect(lambda on, k=key: prefs.set(k, bool(on)))
                v.addWidget(cb)
            v.addWidget(label(u"Actions une par une", "h2", wrap=False))
            v.addLayout(self._grid(LGT_ACTIONS))
            v.addStretch(1)
            return w

        # ---------------------------------------------------------------- crochets du moteur
        def _opt(self, cle):
            return {"rec": self.rec.isChecked(), "renum": self.renum.isChecked(),
                    "lgt_rec": self.lgt_rec.isChecked(), "lgt_renum": self.lgt_renum.isChecked(),
                    "lgt_grp_rename": self.lgt_grp.isChecked(), "min": self.mini.value(),
                    "mode": self.mode.currentText(), "ordre": self.ordre.currentText()}.get(cle)

        def _log(self, txt):
            self.log.setPlainText(txt)

        def _label(self, t1, t2):
            self.cible.setText(t1)
            self.portee.setText(t2)

        def _set_lock(self, on):
            self.lock.blockSignals(True)
            self.lock.setChecked(on)
            self.lock.blockSignals(False)

        def _lock(self, on):
            _toggle_lock(on)

        def _run(self, name):
            try:
                r = globals()[name]()
            except Exception as e:  # noqa : jamais d'erreur Python brute pour l'artiste
                import traceback
                traceback.print_exc()
                self.status(u"Échec : %s (détail dans le Script Editor). Ctrl+Z annule." % e, "error")
                return
            self.status(u"Fait. Détail dans le journal ; Ctrl+Z annule." if r is not False else u"Rien à faire.",
                        "ok" if r is not False else "info")

        def closeEvent(self, e):
            self._timer.stop()
            QT.update({"opts": None, "log": None, "label": None, "lock_off": None})
            super(Organizer, self).closeEvent(e)

    return Organizer.launch()
