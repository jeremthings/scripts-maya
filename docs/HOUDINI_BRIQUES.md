# Briques : de Maya à Houdini

> Brick Wall (Modeling & UV) pose le **calepinage** dans Maya : où va chaque brique, sa taille, son
> orientation, sa teinte, si elle est abîmée. Houdini s'occupe du **détail** : vraies briques sculptées,
> casse (RBD), arêtes usées, mousse. Statut : 🧪, rien n'a encore tourné dans Maya ni dans Houdini.

## 1. Dans Maya

1. Sélectionne le blocking : des objets (boîte = mur plein, l'objet est caché) ou des faces (façade,
   pignon, tour de fenêtre : les briques sont posées 4 mm devant la face, l'objet reste visible et sert
   de mortier).
2. Brick Wall : brique, appareil, usure, part de briques **abîmées**, puis **CONSTRUIRE LE MUR**.
3. **Exporter pour Houdini...** : un `bricks.json` (à côté de la scène, par défaut).
4. **Copier le code Houdini** : le code du Python SOP ci-dessous est dans le presse-papier.

## 2. Ce que contient le .json

Une entrée par brique, en unités de la scène Maya, et `unit_to_meters` pour convertir :

| attribut | type | sens |
|---|---|---|
| `P` | vecteur | centre de la brique |
| `orient` | quaternion (x, y, z, w) | rotation (axes de la brique : X longueur, Y hauteur, Z profondeur, Z+ = face vue) |
| `size` | vecteur | longueur, hauteur, profondeur (→ `v@scale` dans Houdini) |
| `variant` | entier | quelle variante de brique sculptée (0..N-1) |
| `tint` | 0..1 | teinte au hasard (variation de couleur par brique) |
| `damaged` | 0 / 1 | à casser (RBD) |
| `header` | 0 / 1 | boutisse (vue de bout) |
| `panel` | entier | quel panneau (face ou objet) |

## 3. Dans Houdini

Réseau dans un Geometry :

```
Python SOP (code copié)  ──►  Copy to Points  ◄──  Box 1x1x1 centrée   (ou tes briques sculptées)
                                   │
                          Split @damaged==1
                           │               │
                RBD Material Fracture    (intactes)
                           │               │
                     Labs Edge Damage      │
                           └──── Merge ────┘
```

- **Copy to Points** lit `orient` et `v@scale` tout seul. Avec une box de 1 × 1 × 1 centrée, on retrouve
  exactement les blocs de Maya.
- **Briques sculptées** : mets-les dans un Merge, avec un attribut primitive `variant` (0, 1, 2…), et dans
  Copy to Points coche *Piece Attribute* = `variant`. Elles doivent être modélisées comme dans Maya :
  couchées sur X, hauteur Y, face vue Z+, taille 1 × 1 × 1 (ou fais un Match Size).
- **Teinte** : `tint` reste sur les copies. Dans le shader, un *Bind* (ou *Attribute VOP*) sur `tint`
  pilote une rampe de couleurs de brique.
- **Mortier** : exporte aussi le mesh `<objet>_mortar` de Maya (Alembic ou FBX), ou refais une plaque
  en retrait de 5 à 8 mm derrière les briques.

Le code du Python SOP est aussi dans `jerem_toolbox/tools/modeling/brick_wall.py` (`HOUDINI_SOP`).
Pour qu'il lise un autre fichier que `$HIP/bricks.json`, ajoute au Python SOP un paramètre chaîne `file`
(Edit Parameter Interface).

## 4. Sans Houdini

Le mesh de briques est déjà prêt pour un rendu Arnold :
- **UV** : décalés au hasard par brique. Une texture de brique ne se répète donc pas.
- **Color set `brickData`** :
  - R = teinte ;
  - G = variante ;
  - B = abîmée.

  Pour la variation de couleur par brique, branche un `aiUserDataColor` (attribut `brickData`) dans une
  rampe. L'export des couleurs est activé sur la shape quand MtoA est chargé.

## Limites connues

- **Coins (v0.19) :** harpés tout seuls quand deux murs (ou deux faces) se touchent par un bout. Un rang
  sur deux, un mur passe devant l'autre, et les rangs des deux murs sont au même niveau. Pour des murs
  pleins, il faut la même hauteur et le même pied ; sinon les coins restent libres (option ⋯ « Harpage
  des coins » pour couper le harpage).
- **Arcs, linteaux, rangs de chant :** pas encore faits, ils sont au backlog.
- **Mur géant :** au-delà de 150 000 briques (4 000 avec des briques sculptées), Brick Wall demande
  confirmation et affiche le nombre estimé. Vérifie l'unité de la scène : un mur de 400 m au lieu de 4 m
  est le cas classique.
- **Grandes façades :** des dizaines de milliers de briques en instances sculptées alourdissent Maya.
  Garde les blocs dans Maya et fais les variantes dans Houdini.
