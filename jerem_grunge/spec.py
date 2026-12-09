# -*- coding: utf-8 -*-
"""
Grunge - la partie PURE : couches, masques, matériaux intelligents, et le plan de réseau.

Aucun import Maya ici : tout se teste hors Maya (dev/check.py -> jerem_grunge.autotest).
Règles suivies : docs/GRUNGE.md §5 (P / C / I / S / E / A).

Vocabulaire
    famille   d'où vient le masque : arêtes, creux, dessus, coulures, sol, partout
    couche    ce qu'on pose : rouille, saleté, poussière, mousse, coulures, terre, usure
    SMT       matériau intelligent = plusieurs couches réglées ensemble (préréglage)
    chaîne    chaque couche mélange couleur / rugosité / métal avec son masque, par-dessus ce qu'il
              y avait dessous ; tout en bas : l'original de l'artiste (7 couches au plus)
    préparé   l'asset porte le colorSet jtbGrunge (calculé une fois, voir preparer.py) : les masques
              le lisent au lieu de lancer des rayons -> quasi gratuit au rendu
"""
from __future__ import division

TAG = "jtbGrunge"                 # sur chaque noeud créé : le shader servi
PREFIXE = "_GRG_"
COLORSET = "jtbGrunge"            # R = dist. arête (cm), G = dist. du haut (cm), B = dist. du bas (cm), A = hasard d'îlot
MAX_COUCHES = 7                   # aiLayerRgba : 8 entrées, la 1re garde l'original

# --------------------------------------------------------------------------- familles de masques
FAMILLES = {
    "aretes": u"Arêtes : l'usure mord depuis les angles vifs",
    "creux": u"Creux : la crasse s'accumule dans les recoins",
    "dessus": u"Dessus : ce qui se dépose par le haut (poussière, mousse)",
    "coulures": u"Coulures : traînées qui descendent depuis le haut des pièces",
    "sol": u"Pied : remonte depuis le bas (terre, humidité)",
    "partout": u"Partout : taches réparties par le bruit seul",
    "occlusion": u"Occlusion : le noir s'accumule là où la lumière passe mal (recoins, dessous, jointures)",
    "hauteur": u"Hauteur : un matériau qui se dépose d'abord dans les creux de celui du dessous (enduit, boue)",
}
HAUTEUR_POIDS = 0.45                 # part de la carte de hauteur dans le masque « hauteur » (le reste : les bruits)

# --------------------------------------------------------------------------- réglages artiste
# clé: (libellé, min, max, décimales, infobulle)
REGLAGES = {
    "quantite": (u"Quantité", 0.0, 1.0, 2, u"0 = rien, 1 = partout. Le reste du réseau suit."),
    "echelle": (u"Taille des taches (cm)", 0.5, 500.0, 1, u"Taille du bruit qui casse le masque, en cm de scène."),
    "douceur": (u"Douceur", 0.01, 1.0, 2, u"Bord net (bas) ou fondu (haut)."),
    "portee": (u"Portée (cm)", 0.1, 500.0, 1, u"Jusqu'où la couche mord depuis l'arête / le haut / le bas."),
    "relief": (u"Relief", 0.0, 1.0, 2, u"Petit relief (bump) dans la couche. 0 = plat."),
    "pente": (u"Pente (dépôts)", 0.0, 1.0, 2, u"Couches posées par le dessus (poussière, mousse) : 0 = seulement le "
                                              u"plat du dessus, 1 = descend loin sur les côtés. Lit la normale."),
    "grand": (u"Variation : grandes taches", 0.0, 1.0, 2, u"Poids du bruit 4x plus grand que la taille des taches."),
    "moyen": (u"Variation : moyennes", 0.0, 1.0, 2, u"Poids du bruit à la taille des taches."),
    "petit": (u"Variation : petits détails", 0.0, 1.0, 2, u"Poids du bruit 4x plus fin : grain, piqûres."),
}
ORDRE_REGLAGES = ("quantite", "echelle", "douceur", "portee", "pente", "relief", "grand", "moyen", "petit")
VARIATIONS_DEFAUT = dict(grand=0.5, moyen=1.0, petit=0.35, pente=0.4)


def seuils_pente(pente):
    """(min, max) de la normale Y (-1 dessous .. 1 dessus) pour les dépôts : pente 0.4 = l'ancien 0.39..0.94. Pur."""
    lo = 0.75 - 0.9 * max(0.0, min(1.0, float(pente)))
    return lo, lo + 0.55


def reglage_utile(couche, k):
    """Ce curseur agit-il sur cette couche ? (la fenêtre grise les autres). Pur."""
    c = COUCHES.get(couche)
    if not c:
        return True
    if k == "relief":
        return bool(c["relief"])
    if k == "pente":
        return c["famille"] == "dessus"
    if k == "portee":
        return c["famille"] not in ("dessus", "partout", "hauteur")
    return True

# --------------------------------------------------------------------------- couches
# famille, couleur, rugosité, métal, relief possible, valeurs par défaut, texte
COUCHES = {
    "usure": dict(nom=u"Arêtes usées", famille="aretes", couleur=(0.55, 0.54, 0.52), rough=0.32, metal=1.0,
                  relief=True, defauts=dict(quantite=0.35, echelle=4.0, douceur=0.25, portee=1.5, relief=0.2),
                  texte=u"Le métal ou la matière nue apparaît sur les angles (peinture écaillée)."),
    "rouille": dict(nom=u"Rouille", famille="creux", couleur=(0.20, 0.075, 0.03), rough=0.8, metal=0.0,
                    relief=True, defauts=dict(quantite=0.45, echelle=12.0, douceur=0.3, portee=6.0, relief=0.35),
                    texte=u"Oxyde orangé dans les creux et les jointures, rugueux, non métallique."),
    "salete": dict(nom=u"Saleté", famille="creux", couleur=(0.45, 0.39, 0.32), rough=0.92, metal=0.0, teinte=True,
                   relief=False, defauts=dict(quantite=0.4, echelle=20.0, douceur=0.45, portee=8.0, relief=0.0),
                   texte=u"Crasse dans les recoins : salit TA texture (la couleur la teinte) et rend mat."),
    "poussiere": dict(nom=u"Poussière", famille="dessus", couleur=(0.42, 0.40, 0.36), rough=0.96, metal=0.0,
                      relief=False, defauts=dict(quantite=0.35, echelle=15.0, douceur=0.5, portee=10.0, relief=0.0),
                      texte=u"Voile clair et mat sur les faces tournées vers le haut."),
    "mousse": dict(nom=u"Mousse", famille="dessus", couleur=(0.06, 0.11, 0.03), rough=0.9, metal=0.0,
                   relief=True, couvre=True, defauts=dict(quantite=0.25, echelle=25.0, douceur=0.35, portee=10.0, relief=0.5),
                   texte=u"Végétation sur le dessus, par plaques, avec du volume."),
    "coulures": dict(nom=u"Coulures", famille="coulures", couleur=(0.05, 0.045, 0.04), rough=0.6, metal=0.0,
                     relief=False, defauts=dict(quantite=0.4, echelle=6.0, douceur=0.4, portee=60.0, relief=0.0),
                     texte=u"Traînées sombres qui descendent depuis le haut des pièces."),
    "terre": dict(nom=u"Terre au pied", famille="sol", couleur=(0.11, 0.085, 0.06), rough=0.88, metal=0.0,
                  relief=False, defauts=dict(quantite=0.4, echelle=18.0, douceur=0.5, portee=40.0, relief=0.0),
                  texte=u"Boue et humidité qui remontent depuis le bas."),
    "crasse": dict(nom=u"Crasse (occlusion)", famille="occlusion", couleur=(0.30, 0.26, 0.22), rough=0.85,
                   metal=0.0, relief=False, teinte=True,
                   defauts=dict(quantite=0.45, echelle=12.0, douceur=0.6, portee=10.0, relief=0.0),
                   texte=u"Noir sali : occlusion ambiante + creux, cassé par 3 bruits. Salit TA texture (la couleur "
                         u"la teinte, elle ne la remplace pas). Portée = jusqu'où l'occlusion cherche (cm)."),
    "enduit": dict(nom=u"Enduit (par-dessus)", famille="hauteur", couleur=(0.66, 0.64, 0.60), rough=0.88, metal=0.0,
                   relief=True, bord=True, couvre=True, deplace=0.95,
                   defauts=dict(quantite=0.45, echelle=80.0, douceur=0.06, portee=10.0, relief=0.5,
                                grand=1.0, moyen=0.5, petit=0.3),
                   texte=u"Un enduit / plâtre posé PAR-DESSUS : il remplit d'abord les creux (joints, briques en "
                         u"retrait) avec la carte de hauteur du dessous, bord net et un peu épais. Cartes ▾ : "
                         u"texture de l'enduit, carte de hauteur de tes briques."),
    "taches": dict(nom=u"Taches", famille="partout", couleur=(0.13, 0.11, 0.09), rough=0.75, metal=0.0,
                   relief=False, defauts=dict(quantite=0.3, echelle=30.0, douceur=0.4, portee=10.0, relief=0.0),
                   texte=u"Taches réparties partout par le bruit : casse l'aspect neuf."),
}
ORDRE_COUCHES = ("usure", "rouille", "salete", "crasse", "enduit", "poussiere", "mousse", "coulures", "terre", "taches")

# --------------------------------------------------------------------------- matériaux intelligents
# Préréglages À NOUS (aucune valeur reprise d'un add-on) : (id, nom, texte, [(couche, {réglages})])
SMART = [
    ("SMT_Sali_Occlusion", u"Sali (occlusion)", u"Juste du noir sali dans les recoins et sous les pièces.",
     [("crasse", {})]),
    ("SMT_Mur_Enduit", u"Mur enduit", u"Enduit par-dessus (carte de hauteur dans Cartes ▾), un peu de crasse.",
     [("enduit", {}), ("crasse", {"quantite": 0.3})]),
    ("SMT_Metal_Rouille", u"Métal rouillé", u"Arêtes nues, rouille dans les creux, un peu de crasse.",
     [("usure", {"quantite": 0.3}), ("rouille", {"quantite": 0.5}), ("salete", {"quantite": 0.25})]),
    ("SMT_Metal_Peint_Use", u"Métal peint usé", u"Peinture écaillée sur les angles, coulures sombres.",
     [("usure", {"quantite": 0.55, "portee": 2.5}), ("coulures", {"quantite": 0.3}), ("salete", {"quantite": 0.2})]),
    ("SMT_Beton_Sale", u"Béton sale", u"Coulures, pied humide, un peu de mousse.",
     [("salete", {"quantite": 0.35}), ("coulures", {"quantite": 0.45, "portee": 120.0}),
      ("terre", {"quantite": 0.3}), ("mousse", {"quantite": 0.12})]),
    ("SMT_Brique_Ancienne", u"Brique ancienne", u"Joints encrassés, mousse en haut, terre en bas.",
     [("salete", {"quantite": 0.4, "echelle": 10.0}), ("mousse", {"quantite": 0.22}), ("terre", {"quantite": 0.35})]),
    ("SMT_Bois_Abime", u"Bois abîmé", u"Angles éclaircis, crasse, un soupçon de mousse.",
     [("usure", {"quantite": 0.25, "portee": 1.0}), ("salete", {"quantite": 0.35}), ("mousse", {"quantite": 0.15})]),
    ("SMT_Platre_Vieux", u"Plâtre vieilli", u"Longues coulures, crasse, poussière.",
     [("coulures", {"quantite": 0.5, "portee": 150.0}), ("salete", {"quantite": 0.3}), ("poussiere", {"quantite": 0.2})]),
    ("SMT_Intemperies", u"Intempéries (weathering)",
     u"Asset resté dehors : poussière sur tout ce qui regarde le ciel (normale), coulures sur les côtés, crasse "
     u"d'occlusion, arêtes un peu usées, terre au pied. Règle « Pente » pour que la poussière descende.",
     [("usure", {"quantite": 0.2, "portee": 1.2}), ("crasse", {"quantite": 0.35}),
      ("coulures", {"quantite": 0.35, "portee": 90.0}), ("terre", {"quantite": 0.25, "portee": 25.0}),
      ("poussiere", {"quantite": 0.5, "pente": 0.45, "echelle": 20.0})]),
    ("SMT_Entrepot_Poussiere", u"Entrepôt poussiéreux", u"Poussière épaisse sur le dessus, crasse légère.",
     [("poussiere", {"quantite": 0.6}), ("salete", {"quantite": 0.2})]),
]
PRESETS_DOSAGE = [("leger", u"Léger", 0.6), ("moyen", u"Moyen", 1.0), ("abime", u"Abîmé", 1.45)]


def borne(cle, v):
    lo, hi = REGLAGES[cle][1], REGLAGES[cle][2]
    try:
        v = float(v)
    except (TypeError, ValueError):
        return lo
    return max(lo, min(hi, v))


def valeurs(couche, v=None):
    """Réglages complets et bornés d'une couche (manquants = défauts de la couche). Pur, testé."""
    c = COUCHES.get(couche) or COUCHES["taches"]
    out = dict(VARIATIONS_DEFAUT)
    out.update(c["defauts"])
    out["couleur"] = tuple(c["couleur"])
    for k, x in (v or {}).items():
        if k in REGLAGES:
            out[k] = borne(k, x)
        elif k == "couleur":
            try:
                out[k] = tuple(max(0.0, min(1.0, float(a))) for a in x)[:3]
            except (TypeError, ValueError):
                pass
    for k in ("carte", "texture", "hauteur"):   # chemins : carte N&B (masque), texture couleur, carte de hauteur
        if isinstance((v or {}).get(k), str):
            out[k] = v[k].strip()
        else:
            out.setdefault(k, u"")
    pr = (v or {}).get("projection", out.get("projection", "auto"))
    out["projection"] = pr if pr in dict(PROJECTIONS) else "auto"
    try:                                        # taille d'une répétition de la carte de hauteur (cm), comme ta texture
        out["hauteur_taille"] = max(1.0, float((v or {}).get("hauteur_taille", 100.0)))
    except (TypeError, ValueError):
        out["hauteur_taille"] = 100.0
    if not c["relief"]:
        out["relief"] = 0.0
    return out


def smart(smt_id, dosage=1.0):
    """Couches d'un matériau intelligent, quantités multipliées par le dosage (léger / moyen / abîmé)."""
    for sid, _n, _t, couches in SMART:
        if sid == smt_id:
            out = []
            for couche, v in couches:
                v = dict(v)
                v["quantite"] = borne("quantite", v.get("quantite", COUCHES[couche]["defauts"]["quantite"]) * dosage)
                out.append((couche, valeurs(couche, v)))
            return out
    return []


def seuils(quantite, douceur):
    """Bornes d'entrée de l'aiRange : quantité 0 -> rien, 1 -> tout ; douceur = largeur du fondu."""
    q = max(0.0, min(1.0, quantite))
    d = max(0.01, min(1.0, douceur))
    centre = 1.0 - q
    lo, hi = centre - d / 2.0, centre + d / 2.0
    if q <= 0.0:                     # rien : la rampe sort de la plage du masque
        lo, hi = 1.0, 1.0 + d
    elif q >= 1.0:
        lo, hi = -1.0 - d, -1.0
    return lo, hi


def masque_attendu(valeur_famille, bruit, quantite, douceur):
    """Ce que calcule le réseau d'une couche, en Python (doc + tests) : famille x bruit -> rampe."""
    x = max(0.0, valeur_famille) * max(0.0, bruit)
    lo, hi = seuils(quantite, douceur)
    t = (x - lo) / max(hi - lo, 1e-6)
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)          # smoothstep, comme aiRange


# --------------------------------------------------------------------------- noms
def base(shader):
    return shader.split(":")[-1].split("|")[-1]


def nom(shader, role, uid=None, couche=None):
    """<shader>_GRG_<couche>_<uid>_<role> ; nœuds partagés : <shader>_GRG_<role>."""
    b = base(shader) + PREFIXE
    if uid:
        return "%s%s_%s_%s" % (b, couche or "c", uid, role)
    return b + role


# Chaque couche mélange 3 entrées du shader avec SON masque (blendColors : color1 = la couche,
# color2 = ce qu'il y avait dessous, blender = masque). Les couches s'empilent en chaîne :
# shader.baseColor <- couche N <- ... <- couche 1 <- original de l'artiste (texture ou valeur).
# Nœud natif Maya traduit par MtoA, déjà éprouvé par Wetness. Un seul shader, un seul BSDF (P1).
ENTREES = (("mixC", "baseColor", "output", True),          # format v0.1 (blendColors), gardé pour relire / retirer
           ("mixR", "specularRoughness", "outputR", False),
           ("mixM", "metalness", "outputR", False))

# v0.2 (demandé par Jérémie) : par shader, UNE pile par entrée. Emplacement 1 = l'original de l'artiste,
# emplacements 2 à 8 = les couches dans l'ordre (2 = la plus basse). Le masque d'une couche pilote mix<k>.
# (rôle, entrée du shader, type de nœud, sorties possibles, couleur ?)
PILES = (("pileC", "baseColor", "aiLayerRgba", ("outColor",), True),
         ("pileR", "specularRoughness", "aiLayerFloat", ("outValue", "outFloat", "outColorR"), False),
         ("pileM", "metalness", "aiLayerFloat", ("outValue", "outFloat", "outColorR"), False))
EMPLACEMENTS = 8                 # aiLayerRgba / aiLayerFloat : input1 à input8
# Displacement (v0.37.1) : pile « pileD » (aiLayerFloat) entre la source du displacementShader et lui, créée si le
# shading group a un displacement. Une couche « deplace » (enduit) y pose SON niveau (unités de la carte de hauteur,
# 0.95 = au-dessus des briques), avec LE MÊME masque que la couleur et la normale : tout coïncide.
# Couches « couvre » (enduit, mousse) : la normale d'origine s'efface sous le masque (normale lisse Ns), puis le
# relief de la couche s'ajoute : la normal map des briques ne se voit plus SOUS l'enduit.
PROJECTIONS = (("auto", u"Auto : comme ta texture (ses UV), sinon triplanaire"), ("uv", u"UV de l'asset"),
               ("triplanaire", u"Triplanaire (sans UV)"))


MOTS_VITRE = ("glass", "glas", "verre", "vitre", "vitrage", "window", "windshield", "windscreen", "fenetre",
              "parebrise", "pare_brise", "lens", "lentille")
MOTS_PAS_VITRE = ("frame", "cadre", "chassis", "sill", "handle", "poignee")   # « WindowFrame » : le cadre se salit


def est_vitre(nom_shader, transmission=0.0):
    """Shader de vitre (glass, window, verre...) ou transparent : le grunge le saute par défaut. Pur."""
    import unicodedata
    n = unicodedata.normalize("NFKD", u"%s" % base(nom_shader)).encode("ascii", "ignore").decode("ascii").lower()
    try:
        if float(transmission) >= 0.5:
            return True
    except (TypeError, ValueError):
        pass
    return any(m in n for m in MOTS_VITRE) and not any(m in n for m in MOTS_PAS_VITRE)


def accepte(n_couches):
    """Encore de la place ? (au-delà de MAX_COUCHES : le shader devient lourd et illisible)."""
    return n_couches < MAX_COUCHES


def reseau_couche(shader, couche, uid, v, prepare=False):
    """Plan d'une couche : {"noeuds": {nom: (type, {attr: valeur})}, "liens": [(src, dst)],
    "masque": plug, "partages": {nom: (type, attrs)}, "relief": (bump, entree_normale) ou None}.

    Les nœuds partagés (courbure, normale, colorSet) ne servent qu'une fois par shader (P2).
    Pur : testé sans Maya. La réalisation est dans maya_grunge.construire()."""
    c = COUCHES[couche]
    v = valeurs(couche, v)
    fam = c["famille"]
    N = lambda role: nom(shader, role, uid, couche)  # noqa: E731
    partages, noeuds, liens = {}, {}, []
    ech = 1.0 / max(v["echelle"], 1e-3)

    # --- 1. la famille -> un plug 0..1 (1 = la couche est là)
    fam_plug = None
    if prepare and fam in ("aretes", "coulures", "sol"):
        prep = nom(shader, "prep")
        partages[prep] = ("aiUserDataColor", {"attribute": COLORSET, "default": (1000.0, 1000.0, 1000.0)})
        canal = {"aretes": "R", "coulures": "G", "sol": "B"}[fam]
        noeuds[N("famille")] = ("aiRange", {"inputMin": 0.0, "inputMax": float(v["portee"]),
                                            "outputMin": 1.0, "outputMax": 0.0, "smoothstep": True})
        liens.append((prep + ".outColor" + canal, N("famille") + ".inputR"))
        fam_plug = N("famille") + ".outColorR"
    elif fam == "aretes":
        curv = nom(shader, "curv")
        partages[curv] = ("aiCurvature", {"output": 0, "samples": 3, "radius": float(v["portee"])})
        fam_plug = curv + ".outColorR"
    elif fam == "creux":
        creux = nom(shader, "creux")
        partages[creux] = ("aiCurvature", {"output": 1, "samples": 3, "radius": float(v["portee"])})
        fam_plug = creux + ".outColorR"
    elif fam in ("dessus", "coulures"):
        haut = nom(shader, "normale")
        partages[haut] = ("aiStateVector", {"variable": "N"})
        if fam == "dessus":
            lo_p, hi_p = seuils_pente(v["pente"])
            noeuds[N("famille")] = ("aiRange", {"inputMin": lo_p, "inputMax": hi_p, "outputMin": 0.0,
                                                "outputMax": 1.0, "smoothstep": True})
        else:                       # sans préparation : faces verticales seulement (|Ny| petit)
            noeuds[N("famille")] = ("aiRange", {"inputMin": 0.0, "inputMax": 0.6, "outputMin": 1.0,
                                                "outputMax": 0.0, "smoothstep": True})
        liens.append((haut + ".outValueY", N("famille") + ".inputR"))
        fam_plug = N("famille") + ".outColorR"
    elif fam == "sol":
        pos = nom(shader, "position")
        partages[pos] = ("aiStateVector", {"variable": "P"})
        noeuds[N("famille")] = ("aiRange", {"inputMin": 0.0, "inputMax": float(v["portee"]), "outputMin": 1.0,
                                            "outputMax": 0.0, "smoothstep": True})
        liens.append((pos + ".outValueY", N("famille") + ".inputR"))
        fam_plug = N("famille") + ".outColorR"
    elif fam == "occlusion":
        # occlusion ambiante inversée (1 = coincé, à l'ombre) + courbure des creux : UNE de chaque par asset,
        # partagées (règle P2) ; la portée de la crasse règle la distance de l'occlusion
        ao = nom(shader, "ao")
        partages[ao] = ("aiAmbientOcclusion", {"samples": 3, "spread": 1.0, "falloff": 0.0, "nearClip": 0.0,
                                               "farClip": float(v["portee"]), "white": (0.0, 0.0, 0.0),
                                               "black": (1.0, 1.0, 1.0)})
        creux = nom(shader, "creux")
        partages[creux] = ("aiCurvature", {"output": 1, "samples": 3, "radius": 8.0})
        noeuds[N("somme")] = ("aiAdd", {})
        liens.append((ao + ".outColor", N("somme") + ".input1"))
        liens.append((creux + ".outColor", N("somme") + ".input2"))
        fam_plug = N("somme") + ".outColorR"
    elif fam == "hauteur":
        # creux du matériau du dessous : (1 - hauteur) ; sans carte, input = 0.5 (uniforme). La carte de hauteur
        # se branche sur haut.inputR (Cartes ▾), à la même taille que la texture qu'elle accompagne
        noeuds[N("haut")] = ("aiRange", {"input": (0.5, 0.5, 0.5), "inputMin": 0.0, "inputMax": 1.0,
                                         "outputMin": HAUTEUR_POIDS, "outputMax": 0.0, "smoothstep": False})
        fam_plug = N("haut") + ".outColorR"
    # "partout" : pas de famille, le bruit seul

    # --- 2. le bruit qui casse (espace objet : ne glisse pas quand l'asset bouge, E1)
    sy = ech * (0.12 if fam == "coulures" else 1.0)          # coulures : bruit étiré en hauteur
    #     trois tailles (grandes taches, moyennes, petits détails), dosées par l'artiste, moyenne normalisée
    noeuds[N("bruit")] = ("aiNoise", {"octaves": 4, "distortion": 0.6, "coordSpace": 1,
                                      "scale": (ech, sy, ech)})
    noeuds[N("bruitG")] = ("aiNoise", {"octaves": 2, "distortion": 0.4, "coordSpace": 1,
                                       "scale": (ech / 4.0, sy / 4.0, ech / 4.0)})
    noeuds[N("bruitP")] = ("aiNoise", {"octaves": 3, "distortion": 0.8, "coordSpace": 1,
                                       "scale": (ech * 4.0, sy * 4.0, ech * 4.0)})
    for role, src, k in (("poidsG", N("bruitG"), "grand"), ("poidsM", N("bruit"), "moyen"),
                         ("poidsP", N("bruitP"), "petit")):
        noeuds[N(role)] = ("aiMultiply", {"input2R": float(v[k])})
        liens.append((src + ".outColorR", N(role) + ".input1R"))
    noeuds[N("addA")] = ("aiAdd", {})
    noeuds[N("addB")] = ("aiAdd", {})
    liens += [(N("poidsG") + ".outColorR", N("addA") + ".input1R"), (N("poidsM") + ".outColorR", N("addA") + ".input2R"),
              (N("addA") + ".outColorR", N("addB") + ".input1R"), (N("poidsP") + ".outColorR", N("addB") + ".input2R")]
    noeuds[N("norme")] = ("aiRange", {"inputMin": 0.0, "inputMax": somme_poids(v), "outputMin": 0.0,
                                      "outputMax": 1.0, "smoothstep": False})
    liens.append((N("addB") + ".outColorR", N("norme") + ".inputR"))
    variation = N("norme") + ".outColorR"
    if fam == "hauteur":            # mélange par hauteur : bruits ET creux s'additionnent (0..1)
        noeuds[N("varP")] = ("aiMultiply", {"input2R": 1.0 - HAUTEUR_POIDS})
        liens.append((variation, N("varP") + ".input1R"))
        noeuds[N("mul")] = ("aiAdd", {})
        liens.append((N("varP") + ".outColorR", N("mul") + ".input1R"))
        liens.append((fam_plug, N("mul") + ".input2R"))
        x = N("mul") + ".outColorR"
    elif fam_plug:
        noeuds[N("mul")] = ("aiMultiply", {})
        liens.append((fam_plug, N("mul") + ".input1R"))
        liens.append((variation, N("mul") + ".input2R"))
        x = N("mul") + ".outColorR"
    else:
        x = variation
    # carte perso (n'importe quelle texture N&B, grunge map) : multiplie le masque. Le nœud existe toujours
    # (input2R = 1 tant qu'aucune carte n'est branchée) : brancher une carte = une connexion, pas une structure
    noeuds[N("carte")] = ("aiMultiply", {"input2R": 1.0})
    liens.append((x, N("carte") + ".input1R"))
    x = N("carte") + ".outColorR"

    # --- 3. la rampe : quantité + douceur (un seul nœud, curseurs = setAttr seulement, S2)
    lo, hi = seuils(v["quantite"], v["douceur"])
    noeuds[N("masque")] = ("aiRange", {"inputMin": lo, "inputMax": hi, "outputMin": 0.0, "outputMax": 1.0,
                                       "smoothstep": True})
    liens.append((x, N("masque") + ".inputR"))
    masque = N("masque") + ".outColorR"

    # --- 4. relief : bump sur le BRUIT seul, le masque ne fait que doser la profondeur (P3)
    relief = None
    if c.get("couvre"):             # la normale d'origine s'efface sous la couche (lisse = sans bump ni normal map)
        lisse = nom(shader, "lisse")
        partages[lisse] = ("aiStateVector", {"variable": "Ns"})
        noeuds[N("nrmMix")] = ("blendColors", {})
        liens.append((lisse + ".outValue", N("nrmMix") + ".color1"))
        liens.append((masque, N("nrmMix") + ".blender"))
    if c["relief"] and c.get("bord"):
        # épaisseur au BORD du matériau posé : le bump lit le masque lui-même. Permis ici (P3) : ce masque n'a
        # ni courbure ni occlusion en amont, seulement des bruits et des textures
        noeuds[N("dose")] = ("aiMultiply", {"input1R": 1.0, "input2R": float(v["relief"]) * facteur_relief(couche)})
        noeuds[N("relief")] = ("bump2d", {"bumpInterp": 0})
        liens.append((N("dose") + ".outColorR", N("relief") + ".bumpDepth"))
        liens.append((masque, N("relief") + ".bumpValue"))
        relief = (N("relief"), N("relief") + ".normalCamera")
    elif c["relief"]:
        noeuds[N("dose")] = ("aiMultiply", {"input2R": float(v["relief"]) * facteur_relief(couche)})
        noeuds[N("relief")] = ("bump2d", {"bumpInterp": 0})
        liens.append((masque, N("dose") + ".input1R"))
        liens.append((N("dose") + ".outColorR", N("relief") + ".bumpDepth"))
        liens.append((variation, N("relief") + ".bumpValue"))     # bruit seul (P3), 3 tailles
        relief = (N("relief"), N("relief") + ".normalCamera")
    # --- 5. ce que la couche pose dans les piles (maya_grunge choisit l'emplacement). Couches « teinte »
    #        (salissures) : mode multiply du layer = TOUT ce qu'il y a dessous x la couleur
    entrees = {"C": tuple(v["couleur"]), "R": float(c["rough"]), "M": float(c["metal"]),
               "operation": "multiply" if c.get("teinte") else "over", "D": c.get("deplace")}
    # le segment de normale de la couche : (entrée = ce qu'il y a dessous, sortie = ce que lit le shader)
    normale = None
    if c.get("couvre") and relief:
        liens.append((N("nrmMix") + ".output", relief[1]))
        normale = (N("nrmMix") + ".color2", relief[0] + ".outNormal")
    elif c.get("couvre"):
        normale = (N("nrmMix") + ".color2", N("nrmMix") + ".output")
    elif relief:
        normale = (relief[1], relief[0] + ".outNormal")
    return {"noeuds": noeuds, "liens": liens, "masque": masque, "partages": partages, "relief": relief,
            "valeurs": v, "entrees": entrees, "teinte": bool(c.get("teinte")), "normale": normale}


def facteur_relief(couche):
    """Curseur Relief (0-1) -> bumpDepth : le bord net d'un enduit marque plus vite qu'un bruit. Pur."""
    return 0.02 if COUCHES.get(couche, {}).get("bord") else 0.05


def somme_poids(v):
    """Total des 3 variations (normalise leur mélange en 0..1). Jamais 0. Pur."""
    return max(1e-3, float(v.get("grand", 0)) + float(v.get("moyen", 0)) + float(v.get("petit", 0)))


def role_portee(famille, prepare):
    """Quel nœud porte le réglage « portée » : (role, attr, partagé ?). None = pas de portée."""
    if prepare and famille in ("aretes", "coulures", "sol"):
        return ("famille", "inputMax", False)
    if famille == "sol":
        return ("famille", "inputMax", False)
    if famille == "aretes":
        return ("curv", "radius", True)
    if famille == "creux":
        return ("creux", "radius", True)
    if famille == "occlusion":
        return ("ao", "farClip", True)
    return None


def reglages_noeuds(couche, v, prepare=False):
    """Ce qu'un curseur change (setAttr seulement, aucun nœud créé : S2/S4).
    Retour {(role, attr): valeur} ; role « curv » / « creux » = nœud partagé du shader. Pur, testé."""
    c = COUCHES[couche]
    v = valeurs(couche, v)
    lo, hi = seuils(v["quantite"], v["douceur"])
    ech = 1.0 / max(v["echelle"], 1e-3)
    sy = ech * (0.12 if c["famille"] == "coulures" else 1.0)
    out = {("masque", "inputMin"): lo, ("masque", "inputMax"): hi, ("bruit", "scale"): (ech, sy, ech),
           ("bruitG", "scale"): (ech / 4.0, sy / 4.0, ech / 4.0), ("bruitP", "scale"): (ech * 4.0, sy * 4.0, ech * 4.0),
           ("poidsG", "input2R"): float(v["grand"]), ("poidsM", "input2R"): float(v["moyen"]),
           ("poidsP", "input2R"): float(v["petit"]), ("norme", "inputMax"): somme_poids(v),
           ("@C", "input"): tuple(v["couleur"])}         # « @C » = l'emplacement de la couche dans la pile C
    rp = role_portee(c["famille"], prepare)
    if rp:
        out[(rp[0], rp[1])] = float(v["portee"])
    if c["famille"] == "dessus":
        lo_p, hi_p = seuils_pente(v["pente"])
        out[("famille", "inputMin")] = lo_p
        out[("famille", "inputMax")] = hi_p
    if c["relief"]:
        out[("dose", "input2R")] = float(v["relief"]) * facteur_relief(couche)
    return out


def valeurs_depuis_noeuds(couche, lus, prepare=False):
    """Inverse de reglages_noeuds : relit les curseurs depuis les attributs lus {"role.attr": valeur}."""
    v = valeurs(couche)
    try:
        coul = lus.get("@C.input", lus.get("teinte.input2", lus.get("mixC.color1")))
        v["couleur"] = tuple(max(0.0, min(1.0, float(x))) for x in coul)[:3]
    except (KeyError, TypeError, ValueError):
        pass
    for k, role in (("grand", "poidsG"), ("moyen", "poidsM"), ("petit", "poidsP")):
        try:
            v[k] = round(borne(k, float(lus[role + ".input2R"])), 4)
        except (KeyError, TypeError, ValueError):
            pass
    rp = role_portee(COUCHES.get(couche, COUCHES["taches"])["famille"], prepare)
    if rp and ("%s.%s" % rp[:2]) in lus:
        lus = dict(lus)
        lus["famille.inputMax"] = lus["%s.%s" % rp[:2]]
    try:
        lo, hi = float(lus["masque.inputMin"]), float(lus["masque.inputMax"])
        d = max(0.01, min(1.0, hi - lo))
        centre = (lo + hi) / 2.0
        v["douceur"] = round(d, 4)
        if lo >= 1.0:
            v["quantite"] = 0.0
        elif hi <= -1.0:
            v["quantite"] = 1.0
        else:
            v["quantite"] = round(max(0.0, min(1.0, 1.0 - centre)), 4)
    except (KeyError, TypeError, ValueError):
        pass
    try:
        sc = lus["bruit.scale"]
        sx = float(sc[0] if isinstance(sc, (list, tuple)) else sc)
        v["echelle"] = round(borne("echelle", 1.0 / max(sx, 1e-6)), 3)
    except (KeyError, TypeError, ValueError, IndexError):
        pass
    try:
        v["relief"] = round(borne("relief", float(lus["dose.input2R"]) / facteur_relief(couche)), 4)
    except (KeyError, TypeError, ValueError):
        pass
    fam = COUCHES.get(couche, COUCHES["taches"])["famille"]
    try:
        if fam == "dessus":
            v["pente"] = round(borne("pente", (0.75 - float(lus["famille.inputMin"])) / 0.9), 4)
        elif fam not in ("partout", "hauteur"):
            v["portee"] = round(borne("portee", float(lus["famille.inputMax"])), 3)
    except (KeyError, TypeError, ValueError):
        pass
    return v


def nouvel_uid(pris, graine=None):
    """uid court jamais réutilisé (S3 : jamais recréer un nœud sous le nom d'un nœud supprimé)."""
    import random
    r = random.Random(graine)
    while True:
        u = "u%05x" % r.randrange(16 ** 5)
        if u not in pris:
            return u
