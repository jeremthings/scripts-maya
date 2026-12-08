# -*- coding: utf-8 -*-
"""
Extraire une bibliothèque Blender (.blend) en fichiers lisibles : JSON + textures + vignettes.

Pour quoi : transposer une bibliothèque de matériaux / masques Blender (par exemple un add-on de
grunge que TU as acheté) vers Maya / Arnold. Ce script NE MODIFIE PAS le .blend : il lit, il écrit
dans le dossier de sortie, c'est tout.

Il te DEMANDE où écrire (aucun dossier par défaut, exprès) :

  A. En ligne de commande (conseillé : rien à ouvrir, marche avec un gros fichier) :
       blender -b "C:/chemin/ma_bibliotheque.blend" --python extraire_bibliotheque.py -- --sortie "D:/export_blend"
     Options après « -- » :
       --sortie DOSSIER   obligatoire ; créé s'il n'existe pas ; doit être VIDE (ou --ecraser)
       --textures         copie / dépaque les images utilisées (sinon : seulement leur liste)
       --vignettes        écrit la vignette de chaque asset (PNG)
       --ecraser          autorise un dossier de sortie déjà rempli
       --tout             exporte aussi ce qui n'est pas marqué « asset » (par défaut : TOUT est
                          exporté quand le fichier n'a aucun asset)

  B. Dans Blender (le plus simple) : onglet Scripting > Open > ce fichier > Run Script.
     Un navigateur de dossiers s'ouvre : choisis un dossier vide, coche les options à droite
     (textures, vignettes...), clique « Exporter ici ». Rien n'est écrit si tu annules.
     Sans --sortie en ligne de commande, le script demande aussi le dossier (fenêtre ou console).

Ce qui sort (pensé pour être lu par morceaux, par toi ou par Claude) :
  LISEZ_MOI.md         le résumé : combien de quoi, par catalogue, nœuds les plus utilisés, où regarder
  index.json           une ligne par élément : type, nom, fichier, catalogue, tags, nb de nœuds, dépendances
  materiaux/*.json     un fichier par matériau (arbre de nœuds complet)
  groupes/*.json       un fichier par groupe de nœuds (shader, geometry nodes...) avec son interface
  objets/*.json        objets portant des modificateurs Geometry Nodes ou des matériaux (réglages compris)
  mondes/*.json        les World
  images.json          toutes les images : chemin d'origine, empaquetée ou non, taille, espace couleur
  catalogues.json      l'arborescence des catalogues d'assets (blender_assets.cats.txt)
  textures/, vignettes/  si demandés
  erreurs.txt          ce qui n'a pas pu être lu (le reste continue)

Compatible Blender 2.93 à 5.x (interface des groupes ancienne et nouvelle).
"""
import json
import os
import re
import shutil
import sys
import traceback

import bpy

DOSSIER_SORTIE = r""          # facultatif : si rempli, pas de question (ex. r"D:/export_blend")
COPIER_TEXTURES = True        # mode B
VIGNETTES = True              # mode B

VERSION_FORMAT = 1
ERREURS = []


# =========================================================================== utilitaires
def _err(ou, e):
    ERREURS.append(u"%s : %s" % (ou, e))
    print(u"[extraire] ERREUR %s : %s" % (ou, e))


def nom_fichier(nom):
    """Un nom de fichier sûr et stable (pas d'accents perdus, pas de caractères interdits)."""
    s = re.sub(r'[\\/:*?"<>|\s]+', "_", nom).strip("._") or "sans_nom"
    return s[:120]


def valeur(v, profondeur=0):
    """N'importe quelle valeur Blender -> JSON (vecteurs, couleurs, ID, tableaux...)."""
    if profondeur > 4:
        return repr(v)
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return v if v == v and abs(v) != float("inf") else repr(v)
    if isinstance(v, bpy.types.ID):
        return {"id": v.name, "type": type(v).__name__}
    if hasattr(v, "to_list"):
        try:
            return [valeur(x, profondeur + 1) for x in v.to_list()]
        except Exception:
            pass
    if hasattr(v, "__len__") and hasattr(v, "__getitem__") and not isinstance(v, dict):
        try:
            return [valeur(x, profondeur + 1) for x in v]
        except Exception:
            pass
    if hasattr(v, "bl_rna"):
        return {"rna": v.bl_rna.identifier}
    return repr(v)


# propriétés communes à tous les nœuds : on ne les répète pas dans « reglages »
_BASE_NOEUD = set(p.identifier for p in bpy.types.Node.bl_rna.properties) | {
    "rna_type", "inputs", "outputs", "internal_links", "dimensions", "interface"}


def reglages_noeud(n):
    """Les réglages propres à un nœud (opération d'un Math, type de bruit, image, rampe...)."""
    out = {}
    for p in n.bl_rna.properties:
        k = p.identifier
        if k in _BASE_NOEUD:
            continue
        try:
            v = getattr(n, k)
        except Exception:
            continue
        if p.type == "POINTER":
            if v is None:
                continue
            if isinstance(v, bpy.types.ID):
                out[k] = {"id": v.name, "type": type(v).__name__}
            elif k == "color_ramp":
                out[k] = rampe(v)
            elif k in ("mapping", "curve_mapping"):
                out[k] = courbes(v)
            elif k == "texture_mapping" or k == "color_mapping":
                continue                             # réglages d'interface de l'ancien système
            else:
                out[k] = {"rna": v.bl_rna.identifier}
        elif p.type == "COLLECTION":
            continue
        else:
            out[k] = valeur(v)
    if getattr(n, "type", "") == "TEX_IMAGE" and getattr(n, "image", None):
        out["image_info"] = info_image(n.image)
    return out


def rampe(r):
    try:
        return {"interpolation": r.interpolation, "color_mode": r.color_mode,
                "points": [{"position": e.position, "couleur": list(e.color)} for e in r.elements]}
    except Exception as e:
        return {"erreur": str(e)}


def courbes(m):
    try:
        return {"courbes": [[list(p.location) for p in c.points] for c in m.curves]}
    except Exception as e:
        return {"erreur": str(e)}


def prise(s):
    d = {"nom": s.name, "id": s.identifier, "type": getattr(s, "type", ""), "relie": s.is_linked}
    if not getattr(s, "enabled", True):
        d["desactivee"] = True
    if hasattr(s, "default_value") and not s.is_linked:
        try:
            d["valeur"] = valeur(s.default_value)
        except Exception:
            pass
    return d


def arbre(nt):
    """Un arbre de nœuds complet -> dict."""
    noeuds, liens, groupes, images = [], [], set(), set()
    for n in nt.nodes:
        try:
            d = {"nom": n.name, "type": n.bl_idname, "etiquette": n.label,
                 "position": [round(n.location.x), round(n.location.y)]}
            if n.parent:
                d["cadre"] = n.parent.name
            if n.mute:
                d["coupe"] = True
            if getattr(n, "node_tree", None) is not None:
                d["groupe"] = n.node_tree.name
                groupes.add(n.node_tree.name)
            if getattr(n, "image", None) is not None:
                images.add(n.image.name)
            r = reglages_noeud(n)
            if r:
                d["reglages"] = r
            d["entrees"] = [prise(s) for s in n.inputs if s.is_linked or hasattr(s, "default_value")]
            d["sorties"] = [s.name for s in n.outputs if s.is_linked] or None
            if n.bl_idname == "NodeFrame":
                d.pop("entrees", None)
            noeuds.append(d)
        except Exception as e:
            _err(u"%s / noeud %s" % (nt.name, n.name), e)
    for l in nt.links:
        try:
            liens.append({"de": l.from_node.name, "sortie": l.from_socket.name, "sortie_id": l.from_socket.identifier,
                          "vers": l.to_node.name, "entree": l.to_socket.name, "entree_id": l.to_socket.identifier,
                          "muet": bool(getattr(l, "is_muted", False))})
        except Exception as e:
            _err(u"%s / lien" % nt.name, e)
    return {"noeuds": noeuds, "liens": liens}, sorted(groupes), sorted(images)


def interface_groupe(ng):
    """Les entrées / sorties d'un groupe : nouvelle API (Blender 4+) ou ancienne."""
    entrees, sorties = [], []
    try:
        if hasattr(ng, "interface"):
            for it in ng.interface.items_tree:
                if getattr(it, "item_type", "") != "SOCKET":
                    continue
                d = {"nom": it.name, "type": getattr(it, "socket_type", "")}
                for k in ("default_value", "min_value", "max_value", "description", "subtype"):
                    if hasattr(it, k):
                        d[k] = valeur(getattr(it, k))
                (entrees if it.in_out == "INPUT" else sorties).append(d)
        else:
            for lst, out in ((ng.inputs, entrees), (ng.outputs, sorties)):
                for s in lst:
                    d = {"nom": s.name, "type": s.bl_socket_idname}
                    for k in ("default_value", "min_value", "max_value", "description"):
                        if hasattr(s, k):
                            d[k] = valeur(getattr(s, k))
                    out.append(d)
    except Exception as e:
        _err(u"interface %s" % ng.name, e)
    return entrees, sorties


def parametres_modificateur(md):
    """Les réglages d'un modificateur Geometry Nodes, par NOM d'entrée : Blender 2.9-4.x (propriétés ID
    « Socket_N ») ou 5.x (md.properties.inputs)."""
    noms = {}
    try:
        if hasattr(md.node_group, "interface"):
            for it in md.node_group.interface.items_tree:
                if getattr(it, "item_type", "") == "SOCKET" and it.in_out == "INPUT":
                    noms[it.identifier] = it.name
        else:
            for s in md.node_group.inputs:
                noms[s.identifier] = s.name
    except Exception as e:
        _err(u"interface modificateur %s" % md.name, e)
    out = {}
    props = getattr(getattr(md, "properties", None), "inputs", None)
    for ident, nom in noms.items():
        try:
            if props is not None:                    # Blender 5
                x = getattr(props, ident, None)
                if x is None:
                    continue
                d = {"valeur": valeur(getattr(x, "value", None))}
                if getattr(x, "type", "VALUE") != "VALUE":
                    d["mode"] = x.type
                    d["attribut"] = getattr(x, "attribute_name", "")
                out[nom] = d
            else:                                    # Blender 2.9 - 4.x
                if ident in md.keys():
                    d = {"valeur": valeur(md[ident])}
                    if md.get(ident + "_use_attribute"):
                        d["mode"] = "ATTRIBUTE"
                        d["attribut"] = md.get(ident + "_attribute_name", "")
                    out[nom] = d
        except Exception as e:
            _err(u"réglage %s / %s" % (md.name, nom), e)
    return out


def info_asset(idb):
    a = getattr(idb, "asset_data", None)
    if a is None:
        return None
    d = {"catalogue_id": getattr(a, "catalog_id", ""), "catalogue": getattr(a, "catalog_simple_name", ""),
         "tags": [t.name for t in getattr(a, "tags", [])], "description": getattr(a, "description", ""),
         "auteur": getattr(a, "author", "")}
    return d


def info_image(img):
    d = {"nom": img.name, "source": img.source, "chemin": img.filepath,
         "chemin_absolu": bpy.path.abspath(img.filepath) if img.filepath else "",
         "empaquetee": img.packed_file is not None, "taille": list(img.size)}
    try:
        d["espace_couleur"] = img.colorspace_settings.name
        d["alpha"] = img.alpha_mode
    except Exception:
        pass
    return d


def ecrire(chemin, data):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return os.path.getsize(chemin)


# =========================================================================== catalogues
def catalogues():
    """blender_assets.cats.txt à côté du .blend (ou au-dessus) : uuid -> chemin."""
    out = {}
    d = os.path.dirname(bpy.data.filepath or "")
    for _ in range(4):
        f = os.path.join(d, "blender_assets.cats.txt")
        if os.path.isfile(f):
            try:
                for ligne in open(f, encoding="utf-8"):
                    ligne = ligne.strip()
                    if not ligne or ligne.startswith(("#", "VERSION")):
                        continue
                    parts = ligne.split(":")
                    if len(parts) >= 2:
                        out[parts[0]] = parts[1]
            except Exception as e:
                _err("catalogues", e)
            break
        d = os.path.dirname(d)
    return out


# =========================================================================== textures et vignettes
def copier_images(sortie, noms):
    faits = {}
    dossier = os.path.join(sortie, "textures")
    for img in bpy.data.images:
        if noms is not None and img.name not in noms:
            continue
        try:
            if img.source not in ("FILE", "TILED", "SEQUENCE") and img.packed_file is None:
                continue
            base = os.path.basename(bpy.path.abspath(img.filepath)) if img.filepath else nom_fichier(img.name)
            if not os.path.splitext(base)[1]:
                base += "." + (img.file_format or "png").lower()
            cible = os.path.join(dossier, base)
            i = 1
            while os.path.exists(cible):
                r, e = os.path.splitext(base)
                cible = os.path.join(dossier, "%s_%d%s" % (r, i, e))
                i += 1
            os.makedirs(dossier, exist_ok=True)
            if img.packed_file is not None:
                with open(cible, "wb") as f:
                    f.write(img.packed_file.data)
            else:
                src = bpy.path.abspath(img.filepath)
                if not os.path.isfile(src):
                    _err(u"texture %s" % img.name, u"introuvable : %s" % src)
                    continue
                shutil.copy2(src, cible)
            faits[img.name] = os.path.relpath(cible, sortie).replace("\\", "/")
        except Exception as e:
            _err(u"texture %s" % img.name, e)
    return faits


def vignette(idb, chemin):
    """La vignette d'un asset -> PNG (rien si Blender n'en a pas)."""
    try:
        p = idb.preview
        if p is None or not p.image_size[0]:
            return False
        w, h = p.image_size
        im = bpy.data.images.new("__jtb_vignette", w, h, alpha=True)
        im.pixels[:] = p.image_pixels_float[:]
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        im.filepath_raw = chemin
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        return True
    except Exception as e:
        _err(u"vignette %s" % idb.name, e)
        return False


# =========================================================================== extraction
def extraire(sortie, textures=False, vignettes=False, tout=False, ecraser=False):
    del ERREURS[:]
    sortie = os.path.abspath(os.path.expanduser(sortie))
    if os.path.isdir(sortie) and os.listdir(sortie) and not ecraser:
        raise SystemExit(u"[extraire] %s n'est pas vide. Prends un dossier vide, ou ajoute --ecraser." % sortie)
    os.makedirs(sortie, exist_ok=True)
    cats = catalogues()
    a_des_assets = any(getattr(x, "asset_data", None) for coll in (bpy.data.materials, bpy.data.node_groups,
                                                                    bpy.data.objects, bpy.data.worlds) for x in coll)
    garder = (lambda idb: True) if (tout or not a_des_assets) else (
        lambda idb: getattr(idb, "asset_data", None) is not None)
    index, stats_noeuds, images_utilisees = [], {}, set()

    def entree(genre, idb, dossier, data, nb, groupes, images):
        fichier = "%s/%s.json" % (dossier, nom_fichier(idb.name))
        asset = info_asset(idb)
        data.update({"format": VERSION_FORMAT, "genre": genre, "nom": idb.name, "asset": asset})
        taille = ecrire(os.path.join(sortie, fichier), data)
        ligne = {"genre": genre, "nom": idb.name, "fichier": fichier, "noeuds": nb, "groupes": groupes,
                 "images": images, "octets": taille}
        if asset:
            ligne["catalogue"] = cats.get(asset["catalogue_id"], asset["catalogue"])
            ligne["tags"] = asset["tags"]
        if vignettes and asset is not None:
            v = "vignettes/%s_%s.png" % (genre, nom_fichier(idb.name))
            if vignette(idb, os.path.join(sortie, v)):
                ligne["vignette"] = v
        index.append(ligne)

    def compter(a):
        for n in a["noeuds"]:
            stats_noeuds[n["type"]] = stats_noeuds.get(n["type"], 0) + 1

    # groupes : TOUS ceux utilisés par ce qu'on garde (sinon un matériau serait illisible)
    for m in bpy.data.materials:
        if not garder(m):
            continue
        try:
            if m.node_tree is None or not getattr(m, "use_nodes", True):
                entree("materiau", m, "materiaux", {"noeuds_actifs": False,
                                                     "couleur": valeur(m.diffuse_color)}, 0, [], [])
                continue
            a, grp, imgs = arbre(m.node_tree)
            compter(a)
            images_utilisees.update(imgs)
            entree("materiau", m, "materiaux", {"arbre": a, "reglages_rendu": {
                k: valeur(getattr(m, k)) for k in ("blend_method", "shadow_method", "use_backface_culling",
                                                   "pass_index") if hasattr(m, k)}}, len(a["noeuds"]), grp, imgs)
        except Exception as e:
            _err(u"materiau %s" % m.name, e)
    for ng in bpy.data.node_groups:
        utilise = any(ng.name in l["groupes"] for l in index)
        if not (garder(ng) or utilise):
            continue
        try:
            a, grp, imgs = arbre(ng)
            compter(a)
            images_utilisees.update(imgs)
            ent, sor = interface_groupe(ng)
            entree("groupe", ng, "groupes", {"sorte": ng.bl_idname, "entrees": ent, "sorties": sor,
                                             "arbre": a}, len(a["noeuds"]), grp, imgs)
        except Exception as e:
            _err(u"groupe %s" % ng.name, e)
    for ob in bpy.data.objects:
        if not garder(ob):
            continue
        try:
            mods = []
            for md in ob.modifiers:
                d = {"nom": md.name, "type": md.type}
                if md.type == "NODES" and md.node_group:
                    d["groupe"] = md.node_group.name
                    d["parametres"] = parametres_modificateur(md)
                mods.append(d)
            mats = [s.material.name for s in ob.material_slots if s.material]
            if not mods and not mats:
                continue
            entree("objet", ob, "objets", {"type_objet": ob.type, "modificateurs": mods, "materiaux": mats,
                                           "dimensions": valeur(ob.dimensions)}, 0,
                   [m["groupe"] for m in mods if "groupe" in m], [])
        except Exception as e:
            _err(u"objet %s" % ob.name, e)
    for w in bpy.data.worlds:
        if not garder(w) or not w.use_nodes or w.node_tree is None:
            continue
        try:
            a, grp, imgs = arbre(w.node_tree)
            compter(a)
            images_utilisees.update(imgs)
            entree("monde", w, "mondes", {"arbre": a}, len(a["noeuds"]), grp, imgs)
        except Exception as e:
            _err(u"monde %s" % w.name, e)

    # images : la liste complète, copiées si demandé
    copiees = copier_images(sortie, images_utilisees if not tout else None) if textures else {}
    ecrire(os.path.join(sortie, "images.json"),
           [dict(info_image(i), utilisee=i.name in images_utilisees, copie=copiees.get(i.name))
            for i in bpy.data.images if i.name != "Render Result"])
    ecrire(os.path.join(sortie, "catalogues.json"), cats)
    ecrire(os.path.join(sortie, "index.json"), {"format": VERSION_FORMAT, "blend": os.path.basename(
        bpy.data.filepath), "blender": bpy.app.version_string, "elements": index})
    with open(os.path.join(sortie, "erreurs.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(ERREURS) or u"Aucune erreur.")
    lisez_moi(sortie, index, stats_noeuds, cats, len(copiees), images_utilisees)
    print(u"[extraire] Fini : %d éléments, %d images copiées, %d erreurs -> %s" % (
        len(index), len(copiees), len(ERREURS), sortie))
    return index


def lisez_moi(sortie, index, stats, cats, nb_copiees, images):
    par_genre = {}
    for l in index:
        par_genre.setdefault(l["genre"], []).append(l)
    L = [u"# Extraction de %s" % os.path.basename(bpy.data.filepath or u"(fichier non enregistré)"), u"",
         u"Blender %s · format %d · %d éléments · %d images utilisées (%d copiées) · %d erreurs" % (
             bpy.app.version_string, VERSION_FORMAT, len(index), len(images), nb_copiees, len(ERREURS)), u"",
         u"## Comment lire", u"",
         u"1. Ce fichier d'abord, puis `index.json` (une ligne par élément, avec son fichier).",
         u"2. Un élément = un JSON : `arbre.noeuds` (type Blender, réglages, entrées) et `arbre.liens`.",
         u"3. Un nœud de groupe porte `groupe` : son contenu est dans `groupes/<nom>.json`.",
         u"4. Les gros fichiers (colonne octets) se lisent par morceaux.", u""]
    for genre, lignes in sorted(par_genre.items()):
        L += [u"## %s (%d)" % (genre.capitalize(), len(lignes)), u"",
              u"| Nom | Catalogue | Nœuds | Groupes utilisés | Fichier | Octets |", u"|---|---|---|---|---|---|"]
        for l in sorted(lignes, key=lambda x: (x.get("catalogue") or "", x["nom"])):
            L.append(u"| %s | %s | %d | %s | `%s` | %d |" % (
                l["nom"], l.get("catalogue") or u"", l["noeuds"], u", ".join(l["groupes"][:6]) +
                (u"…" if len(l["groupes"]) > 6 else u""), l["fichier"], l["octets"]))
        L.append(u"")
    L += [u"## Nœuds les plus utilisés", u"", u"| Type Blender | Nombre |", u"|---|---|"]
    for t, n in sorted(stats.items(), key=lambda x: -x[1])[:40]:
        L.append(u"| `%s` | %d |" % (t, n))
    if cats:
        L += [u"", u"## Catalogues", u""] + [u"- %s" % c for c in sorted(set(cats.values()))]
    with open(os.path.join(sortie, "LISEZ_MOI.md"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(L) + u"\n")


# =========================================================================== lancement
def _args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"sortie": DOSSIER_SORTIE, "textures": False, "vignettes": False, "tout": False, "ecraser": False}
    if not argv and DOSSIER_SORTIE:                  # mode B (dans Blender)
        a.update(textures=COPIER_TEXTURES, vignettes=VIGNETTES)
    i = 0
    while i < len(argv):
        k = argv[i]
        if k == "--sortie" and i + 1 < len(argv):
            a["sortie"] = argv[i + 1]
            i += 1
        elif k.lstrip("-") in ("textures", "vignettes", "tout", "ecraser"):
            a[k.lstrip("-")] = True
        i += 1
    return a


def _lancer(A):
    try:
        extraire(A["sortie"], A["textures"], A["vignettes"], A["tout"], A["ecraser"])
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        raise SystemExit(1)


def _demander_en_console():
    """Mode -b sans --sortie : fenêtre de choix si possible, sinon question dans la console."""
    try:
        import tkinter
        from tkinter import filedialog
        racine = tkinter.Tk()
        racine.withdraw()
        racine.attributes("-topmost", True)
        d = filedialog.askdirectory(title=u"Où exporter la bibliothèque ? (dossier vide)")
        racine.destroy()
        if d:
            return d
    except Exception:
        pass                                          # Blender n'embarque souvent pas tkinter
    try:
        return input(u"[extraire] Dossier où exporter (vide = annuler) : ").strip().strip('"')
    except (EOFError, KeyboardInterrupt):
        return ""


class EXTRAIRE_OT_choisir_dossier(bpy.types.Operator):
    """Choisir le dossier d'export, puis extraire la bibliothèque"""
    bl_idname = "jtb.extraire_bibliotheque"
    bl_label = u"Exporter ici"
    bl_options = {"REGISTER"}

    directory: bpy.props.StringProperty(subtype="DIR_PATH")
    textures: bpy.props.BoolProperty(name=u"Copier les textures", default=COPIER_TEXTURES)
    vignettes: bpy.props.BoolProperty(name=u"Vignettes des assets", default=VIGNETTES)
    tout: bpy.props.BoolProperty(name=u"Aussi ce qui n'est pas un asset", default=False)
    ecraser: bpy.props.BoolProperty(name=u"Autoriser un dossier déjà rempli", default=False)

    def draw(self, context):
        col = self.layout.column()
        col.label(text=u"Choisis un dossier VIDE, hors du dépôt")
        for k in ("textures", "vignettes", "tout", "ecraser"):
            col.prop(self, k)

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not self.directory:
            self.report({"WARNING"}, u"Aucun dossier choisi : rien n'a été écrit.")
            return {"CANCELLED"}
        try:
            _lancer({"sortie": self.directory, "textures": self.textures, "vignettes": self.vignettes,
                     "tout": self.tout, "ecraser": self.ecraser})
        except SystemExit as e:
            if e.code not in (None, 0):
                self.report({"ERROR"}, u"%s" % e)
                return {"CANCELLED"}
        self.report({"INFO"}, u"Export fini : %s (ouvre LISEZ_MOI.md)" % self.directory)
        return {"FINISHED"}


def _ouvrir_le_choix():
    try:
        bpy.utils.unregister_class(EXTRAIRE_OT_choisir_dossier)   # relancer le script = pas de doublon
    except Exception:
        pass
    bpy.utils.register_class(EXTRAIRE_OT_choisir_dossier)
    bpy.ops.jtb.extraire_bibliotheque("INVOKE_DEFAULT")


if __name__ == "__main__":
    A = _args()
    if not A["sortie"] and not bpy.app.background:
        _ouvrir_le_choix()                            # dans Blender : le navigateur de dossiers s'ouvre
    else:
        if not A["sortie"]:
            A["sortie"] = _demander_en_console()
            A["textures"] = A["textures"] or COPIER_TEXTURES
            A["vignettes"] = A["vignettes"] or VIGNETTES
        if not A["sortie"]:
            raise SystemExit(u"[extraire] Aucun dossier choisi : rien n'a été écrit.")
        _lancer(A)
