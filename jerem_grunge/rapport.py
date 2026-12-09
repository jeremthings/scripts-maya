# -*- coding: utf-8 -*-
"""
Grunge - rapport pour itérer avec Claude : UN dossier (+ son .zip) qui contient tout ce qu'il faut
pour corriger l'outil sans être devant ton Maya.

    rapport.md     à coller dans la conversation (aussi copié dans le presse-papiers)
    rapport.json   les mêmes données, complètes
    rendu.png      la vue rendue avec le grunge (et son temps de rendu)
    masque_*.png   option : le masque de chaque couche, en noir et blanc

Ce qu'il contient : versions (Maya, MtoA, toolbox), les nœuds et attributs Arnold que Grunge utilise
(présents ou non, et la vraie liste quand l'un manque), les shaders sélectionnés (entrées, couches,
réglages, branchements cassés), la préparation des meshes, le dernier tableau du labo de perfs,
les erreurs rencontrées, et TA note (« la rouille est trop orange », « rien sur les arêtes »).

Confidentialité : aucun chemin complet (seulement des noms de fichiers), aucun nom d'utilisateur.
Le rapport ne part nulle part tout seul : c'est toi qui l'envoies.
"""
from __future__ import print_function

import io
import json
import os
import time
import traceback

from jerem_grunge import spec

PERF_VAR = "jtbGrungePerf"            # optionVar écrite par labo/grunge_perf.py
SHADER_ENTREES = ("baseColor", "specularRoughness", "metalness", "normalCamera")
ENUMS = (("aiNoise", "coordSpace"), ("aiCurvature", "output"), ("aiStateVector", "variable"),
         ("bump2d", "bumpInterp"))


# =========================================================================== pur (testé hors Maya)
def attendus():
    """{type de nœud: set(attributs)} que Grunge écrit ou branche, toutes couches, préparé ou non."""
    out = {}

    def ajoute(t, a):
        out.setdefault(t, set()).add(a.split("[")[0])

    for couche in sorted(spec.COUCHES):
        for prep in (False, True):
            plan = spec.reseau_couche("S", couche, "u1", None, prep)
            types = {}
            for nm, (t, attrs) in list(plan["noeuds"].items()) + list(plan["partages"].items()):
                types[nm] = t
                for a in attrs:
                    ajoute(t, a)
            for s, d in plan["liens"]:
                for p in (s, d):
                    n, a = p.split(".", 1)
                    if n in types:
                        ajoute(types[n], a)
            if plan["relief"]:
                ajoute(types[plan["relief"][0]], "outNormal")
                ajoute(types[plan["relief"][0]], "normalCamera")
    for role, attr, sortie, couleur in spec.ENTREES:               # format v0.1, encore relu
        out.setdefault("blendColors", set()).update(["color2", sortie, "color2R" if not couleur else "color2",
                                                     "blender"])
    for role, attr, t, sorties, couleur in spec.PILES:              # v0.2 : piles (input1..8, mix1..8...)
        out.setdefault(t, set()).update(["input", "mix", "enable", sorties[0]] +
                                        (["operation"] if t == "aiLayerRgba" else []))
    out.setdefault("file", set()).update(["fileTextureName", "colorSpace", "ignoreColorSpaceFileRules", "outColor"])
    out.setdefault("aiTriplanar", set()).update(["input", "scale", "coordSpace", "outColor"])
    out.setdefault("aiFlat", set()).update(["colorR", "colorG", "colorB", "outColor"])
    return dict((t, sorted(v)) for t, v in out.items())


def anonyme(chemin):
    """Seulement le nom du fichier : jamais de dossier studio ni de nom d'utilisateur dans un rapport."""
    if not chemin:
        return u""
    return os.path.basename(u"%s" % chemin).split("?")[0]


def _fmt(v):
    if isinstance(v, float):
        return u"%.3g" % v
    if isinstance(v, (list, tuple)):
        return u"(" + u", ".join(_fmt(x) for x in v) + u")"
    return u"%s" % (v,)


def markdown(d):
    """Le rapport lisible (à coller dans la conversation). d = dict de collecter()."""
    L = [u"# Rapport Grunge %s" % d.get("date", u""), u""]
    if d.get("note"):
        L += [u"## Ce que je vois", u"", d["note"].strip(), u""]
    env = d.get("env", {})
    L += [u"## Environnement", u""]
    L += [u"- %s : %s" % (k, env[k]) for k in sorted(env)]
    L.append(u"")
    comp = d.get("compat", {})
    L += [u"## Nœuds et attributs Arnold", u""]
    if comp.get("types_absents"):
        L.append(u"- **Types absents** : %s" % u", ".join(comp["types_absents"]))
    manq = comp.get("attributs_absents", {})
    if manq:
        for t in sorted(manq):
            L.append(u"- **%s** : manque %s" % (t, u", ".join(manq[t])))
            if comp.get("attributs_reels", {}).get(t):
                L.append(u"  - attributs réels : %s" % u", ".join(comp["attributs_reels"][t]))
    if not comp.get("types_absents") and not manq and comp:
        L.append(u"- Tout est présent (%d types vérifiés)." % len(comp.get("types", [])))
    for k, v in sorted(comp.get("enums", {}).items()):
        L.append(u"- %s : %s" % (k, v))
    L.append(u"")
    shaders = d.get("shaders", [])
    L += [u"## Shaders sélectionnés (%d)" % len(shaders), u""]
    for s in shaders:
        L.append(u"### %s (%s)" % (s["nom"], s.get("type", u"?")))
        L.append(u"- utilisé par %d objet(s), préparé : %s, colorSet sur %s mesh(es)"
                 % (s.get("utilisateurs", 0), s.get("prepare"), s.get("meshes_prepares", u"?")))
        for e, src in sorted(s.get("entrees_origine", {}).items()):
            L.append(u"- origine %s : %s" % (e, src))
        for c in s.get("couches", []):
            casse = c.get("liens_casses", [])
            L.append(u"- couche **%s** (%s%s) %s" % (
                c["couche"], c["uid"], u", préparée" if c.get("prepare") else u"",
                u"OK" if not casse and not c.get("roles_absents") else u"**À VOIR**"))
            L.append(u"  - réglages : " + u", ".join(u"%s=%s" % (k, _fmt(v))
                                                       for k, v in sorted(c.get("valeurs", {}).items())))
            if c.get("roles_absents"):
                L.append(u"  - nœuds absents : %s" % u", ".join(c["roles_absents"]))
            for l in casse:
                L.append(u"  - lien cassé : %s" % l)
        if not s.get("couches"):
            L.append(u"- (aucune couche Grunge)")
        L.append(u"")
    rendus = d.get("rendus", [])
    if rendus:
        L += [u"## Rendus", u""]
        for r in rendus:
            L.append(u"- %s : %s%s" % (r["fichier"] or u"(pas d'image)", u"%.1f s" % r["temps"] if r.get("temps")
                                        is not None else u"?", (u" - " + r["erreur"]) if r.get("erreur") else u""))
        L.append(u"")
    if d.get("perf"):
        L += [u"## Dernier labo de perfs", u"", u"```", d["perf"].rstrip(), u"```", u""]
    if d.get("erreurs"):
        L += [u"## Erreurs pendant le rapport", u"", u"```"] + d["erreurs"] + [u"```", u""]
    L.append(u"_Généré par Grunge %s. Aucun chemin complet n'est inclus._" % d.get("env", {}).get("grunge", u""))
    return u"\n".join(L)


# =========================================================================== Maya
def _cmds():
    import maya.cmds as cmds
    return cmds


class _Journal(object):
    def __init__(self):
        self.erreurs = []

    def essai(self, quoi, fn, *a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            self.erreurs.append(u"%s :\n%s" % (quoi, traceback.format_exc().rstrip()))
            return None


def _env():
    cmds = _cmds()
    import jerem_grunge
    from jerem_toolbox import __version__ as tb
    env = {"maya": cmds.about(version=True), "os": cmds.about(operatingSystem=True),
           "grunge": jerem_grunge.__version__, "toolbox": tb, "scene": anonyme(cmds.file(q=True, sn=True)) or u"(sans nom)"}
    try:
        env["mtoa"] = cmds.pluginInfo("mtoa", q=True, version=True)
    except Exception:
        env["mtoa"] = u"non chargé"
    try:
        env["moteur"] = cmds.getAttr("defaultRenderGlobals.currentRenderer")
        env["resolution"] = u"%sx%s" % (cmds.getAttr("defaultResolution.width"), cmds.getAttr("defaultResolution.height"))
    except Exception:
        pass
    return env


def _compat():
    """Crée un nœud de chaque type (puis le supprime) et vérifie chaque attribut utilisé."""
    cmds = _cmds()
    dispo = set(cmds.allNodeTypes() or [])
    res = {"types": [], "types_absents": [], "attributs_absents": {}, "attributs_reels": {}, "enums": {}}
    for t, attrs in sorted(attendus().items()):
        res["types"].append(t)
        if t not in dispo:
            res["types_absents"].append(t)
            continue
        n = None
        try:
            n = cmds.createNode(t, skipSelect=True)
            manque = [a for a in attrs if not cmds.attributeQuery(a, node=n, exists=True)]
            if manque:
                res["attributs_absents"][t] = manque
                res["attributs_reels"][t] = sorted(set(cmds.listAttr(n, connectable=True) or []))[:120]
            for tt, a in ENUMS:
                if tt == t and cmds.attributeQuery(a, node=n, exists=True):
                    try:
                        res["enums"]["%s.%s" % (t, a)] = (cmds.attributeQuery(a, node=n, listEnum=True) or [u""])[0]
                    except Exception:
                        pass
        finally:
            if n and cmds.objExists(n):
                cmds.delete(n)
    return res


def _shader(sh, j):
    from jerem_grunge import maya_grunge as mg, preparer
    cmds = _cmds()
    info = {"nom": sh, "type": cmds.nodeType(sh), "couches": [], "entrees_origine": {}}
    meshes = j.essai("meshes " + sh, mg.meshes_du_shader, sh) or []
    info["utilisateurs"] = len(j.essai("utilisateurs", mg.utilisateurs, sh) or [])
    info["prepare"] = j.essai("préparé", mg.shader_prepare, sh)
    info["meshes_prepares"] = u"%d / %d" % (sum(1 for m in meshes if j.essai("colorSet", preparer.est_prepare, m)),
                                            len(meshes))
    # ce qui est vraiment sous les couches (texture, valeur) : la source d'origine (emplacement 1 des piles,
    # ou color2 de la couche v0.1 la plus basse)
    ps = j.essai("piles", mg.piles, sh) or {}
    v1 = j.essai("chaîne v0.1", mg.chaine_v1, sh) or []
    bas = v1[0] if v1 else None
    for (role, attr, sortie, couleur), (prole, _pa, _t, _so, _c) in zip(spec.ENTREES, spec.PILES):
        node = None
        if bas:
            nds = j.essai("noeuds", mg.noeuds_couche, sh, bas) or {}
            node = nds.get(role)
        if node:
            plug = node + ".color2"
        elif ps.get(prole):
            plug = ps[prole] + ".input1"
        else:
            plug = "%s.%s" % (sh, attr)
        src = mg._source(plug) or (mg._source(plug + "R") if node else None)
        if src:
            n = src.split(".")[0]
            ftn = u""
            if cmds.nodeType(n) == "file":
                ftn = u" [%s]" % anonyme(cmds.getAttr(n + ".fileTextureName"))
            info["entrees_origine"][attr] = u"%s (%s)%s" % (src, cmds.nodeType(n), ftn)
        else:
            try:
                info["entrees_origine"][attr] = u"valeur %s" % _fmt(cmds.getAttr(plug))
            except Exception:
                pass
    src = mg._source(sh + ".normalCamera")
    info["entrees_origine"]["normalCamera"] = src or u"(rien)"
    for c in j.essai("lire " + sh, mg.lire, sh) or []:
        nds = mg.noeuds_couche(sh, c["noeud"])
        plan = spec.reseau_couche(sh, c["couche"], c["uid"], c["valeurs"], c["prepare"])
        par_nom = {}
        absents = []
        # nœuds de la couche qui ne remontent plus au shader (lien coupé) : retrouvés par uid + tag (C3), pour
        # dire QUEL lien manque au lieu de « nœud absent »
        orphelins = {}
        for n in cmds.ls("*%s*" % c["uid"]) or []:
            if mg._attr(n, "jtbUid") == c["uid"] and mg._attr(n, mg.TAG) == sh:
                orphelins.setdefault(mg._attr(n, "jtbRole"), n)
        for nm in list(plan["noeuds"]) + list(plan["partages"]):
            role = nm.split(spec.PREFIXE)[-1].split("_")[-1]
            if role in nds:
                par_nom[nm] = nds[role]
            elif role in orphelins:
                par_nom[nm] = orphelins[role]
            else:
                absents.append(role)
        casses = []
        for s, d in plan["liens"]:
            sn, sa = s.split(".", 1)
            dn, da = d.split(".", 1)
            if sn in par_nom and dn in par_nom:
                a, b = "%s.%s" % (par_nom[sn], sa), "%s.%s" % (par_nom[dn], da)
                try:
                    if not cmds.isConnected(a, b):
                        casses.append(u"%s -> %s" % (a, b))
                except Exception as e:
                    casses.append(u"%s -> %s (%s)" % (a, b, e))
        info["couches"].append({"couche": c["couche"], "uid": c["uid"], "prepare": c["prepare"],
                                "valeurs": c["valeurs"], "noeuds": nds, "roles_absents": absents,
                                "liens_casses": casses})
    return info


def _camera():
    cmds = _cmds()
    for p in cmds.getPanel(visiblePanels=True) or []:
        if cmds.getPanel(typeOf=p) == "modelPanel":
            return cmds.modelEditor(p, q=True, camera=True)
    return "persp"


def _rendre(cam, dossier, nom, w, h):
    """Rend dans la Render View, enregistre le PNG. Retour {fichier, temps, erreur}."""
    cmds = _cmds()
    out = {"fichier": u"", "temps": None, "erreur": u""}
    t = time.time()
    try:
        cmds.arnoldRender(width=w, height=h, camera=cam)
    except Exception as e:
        out["erreur"] = u"rendu : %s" % e
        return out
    out["temps"] = time.time() - t
    fmt = None
    try:
        fmt = cmds.getAttr("defaultRenderGlobals.imageFormat")
        cmds.setAttr("defaultRenderGlobals.imageFormat", 32)          # PNG
        path = os.path.join(dossier, nom + ".png").replace("\\", "/")
        cmds.renderWindowEditor("renderView", e=True, writeImage=path)
        if os.path.exists(path):
            out["fichier"] = nom + ".png"
    except Exception as e:
        out["erreur"] = u"image : %s" % e
    finally:
        if fmt is not None:
            try:
                cmds.setAttr("defaultRenderGlobals.imageFormat", fmt)
            except Exception:
                pass
    return out


def collecter(dossier, note=u"", rendu=True, masques=False, taille=(640, 360), on_step=None):
    """Écrit le rapport dans `dossier` (créé). Retour (chemin du .md, chemin du .zip, dict)."""
    from jerem_grunge import maya_grunge as mg
    cmds = _cmds()
    j = _Journal()
    pas = lambda i, txt: on_step and on_step(i, 5, txt)  # noqa: E731
    if not os.path.isdir(dossier):
        os.makedirs(dossier)
    d = {"date": time.strftime("%Y-%m-%d %H:%M"), "note": note}
    pas(0, u"versions")
    d["env"] = j.essai("environnement", _env) or {}
    pas(1, u"nœuds Arnold")
    undo = cmds.undoInfo(q=True, state=True)
    cmds.undoInfo(stateWithoutFlush=False)          # nœuds de test créés / supprimés : hors de l'historique
    try:
        d["compat"] = j.essai("compatibilité", _compat) or {}
    finally:
        cmds.undoInfo(stateWithoutFlush=undo)
    pas(2, u"shaders")
    shaders, _bare = j.essai("sélection", mg.shaders_selection) or ([], [])
    d["shaders"] = [x for x in (j.essai("shader " + s, _shader, s, j) for s in shaders) if x]
    d["rendus"] = []
    if rendu:
        pas(3, u"rendu")
        cam = j.essai("caméra", _camera) or "persp"
        d["rendus"].append(dict(_rendre(cam, dossier, "rendu", *taille), nom=u"vue %s" % cam))
        if masques:
            cmds.undoInfo(openChunk=True, chunkName="grungeRapport")
            try:
                for s in d["shaders"]:
                    for c in s["couches"]:
                        nom = "masque_%s_%s" % (spec.base(s["nom"]), c["couche"])
                        if j.essai("aperçu", mg.apercu_on, s["nom"], c["uid"]):
                            r = _rendre(cam, dossier, nom, taille[0] // 2, taille[1] // 2)
                            r["nom"] = nom
                            d["rendus"].append(r)
                        j.essai("fin aperçu", mg.apercu_off, s["nom"])
            finally:
                cmds.undoInfo(closeChunk=True)
    pas(4, u"écriture")
    try:
        if cmds.optionVar(exists=PERF_VAR):
            d["perf"] = cmds.optionVar(q=PERF_VAR)
    except Exception:
        pass
    d["erreurs"] = j.erreurs
    md = markdown(d)
    p_md = os.path.join(dossier, "rapport.md")
    with io.open(p_md, "w", encoding="utf-8") as f:
        f.write(md)
    with io.open(os.path.join(dossier, "rapport.json"), "w", encoding="utf-8") as f:
        f.write(u"%s" % json.dumps(d, indent=1, ensure_ascii=False, default=lambda o: u"%s" % (o,)))
    p_zip = None
    try:
        import zipfile
        p_zip = dossier.rstrip("/\\") + ".zip"
        with zipfile.ZipFile(p_zip, "w", zipfile.ZIP_DEFLATED) as z:
            for n in sorted(os.listdir(dossier)):
                z.write(os.path.join(dossier, n), os.path.join(os.path.basename(dossier.rstrip("/\\")), n))
    except Exception:
        j.erreurs.append(u"zip : %s" % traceback.format_exc().rstrip())
    pas(5, u"")
    return p_md, p_zip, d


def dossier_defaut():
    base = os.path.join(os.path.expanduser("~"), "JeremGrunge_rapports")
    return os.path.join(base, time.strftime("rapport_%Y%m%d_%H%M%S")).replace("\\", "/")
