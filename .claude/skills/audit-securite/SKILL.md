---
name: audit-securite
description: Auditer la Jerem Toolbox pour trouver de VRAIS bugs avant Jérémie (perte de scène, Ctrl+Z cassé, sélection vide qui part sur toute la scène, original modifié, recette qui bloque, crash à l'annulation) - méthode en passes récursives jusqu'à zéro, dev/audit_code.py et son auto-test, comment transformer chaque bug trouvé en règle. À lire quand Jérémie demande un audit / ré-audit / « reclean tout », avant une version, ou après un retour de bug de sa part.
---

# Audit de sécurité : trouver les vrais bugs, pas faire du bruit

Le but n'est pas de « faire passer check.py » : c'est que Jérémie ne perde **jamais** une scène,
un Ctrl+Z ou dix minutes. Un audit est **constructif** : chaque point signalé est un vrai bug, avec
le scénario qui le déclenche, le correctif et le test à faire dans Maya. Pas de liste de style.

## 1. La boucle (récursive, jusqu'à zéro)

```
passe 1  automatique   python dev/check.py   (inclut audit_code + son auto-test, audit UI, singe, sims)
passe 2  familles      relire le code touché ET ses appelants avec la grille du §2
passe 3  corriger      chaque bug -> correctif + règle (§3) + ligne TESTS + entrée CHANGELOG « Corrigé »
passe 4  recommencer   reprendre en passe 1 sur ce qui vient d'être modifié
```

On s'arrête quand **une passe complète ne trouve plus rien**, pas avant. Un correctif crée souvent un
bug (exemple réel : protéger `scene()` d'un labo l'a fait renvoyer `None` -> `sh, objs, cam = scene()`
plantait à l'annulation ; trouvé à la passe suivante, devenu la règle PY2). D'où le « récursif » :
**relire chaque correctif comme du code neuf, avec ses appelants.**

Commandes :
```
python dev/check.py                 # tout (doit afficher OK)
python dev/audit_code.py            # audit du code seul, avec le remède de chaque défaut
python dev/audit_code.py --regles   # les règles
python dev/audit_ui.py              # fenêtres : avertissements compris
python dev/monkey_ui.py             # clique tout
python dev/sim_extract.py           # Asset propre sur une scène simulée (modèle pour d'autres outils)
grep -rn "openChunk\|force=True\|os.remove\|scriptJob(" jerem_toolbox jerem_grunge labo
```

## 2. La grille (familles de bugs déjà payés)

| Famille | Question à se poser | Vrai cas rencontré |
|---|---|---|
| Perte de scène | Un `file(new/open, force=True)` peut-il jeter une scène modifiée ? « Enregistrer sous » annulé ? | Crash Test ouvrait une scène neuve après un Enregistrer sous annulé ; 2 labos Grunge sans question |
| Ctrl+Z | Un clic = un Ctrl+Z ? Un `openChunk` est-il fermé même sur erreur / fenêtre fermée en plein glissé ? | Grunge : bloc laissé ouvert à la fermeture ; Shader Preview : centaines de pas d'annulation |
| Sélection vide | Rien de sélectionné : l'outil part-il sur TOUTE la scène sans le dire ? Une case « seulement la sélection » est-elle respectée à vide ? | Smart Assign (recette) assignait toute la scène ; recettes à vide |
| Original intact | Un export / une analyse modifie-t-il la scène « le temps de » ? Est-ce remis dans un `finally` et vérifié ? | Export par Asset lançait Optimize Scene Size sur toute la scène |
| État global | Un réglage de module (portée, cache) survit-il au clic et contamine-t-il un autre outil ? | Portée « sélection » du Scene Doctor qui fuyait vers la Checklist |
| Bloquer au lieu de proposer | Un message « fais d'abord X » alors qu'on peut ouvrir le sélecteur / charger le plugin / poser la question ? | Recette Asset propre « aucun dossier d'export » ; Texture Builder ; Anti-tiling |
| Annulation | Chaque `return` anticipé : l'appelant supporte-t-il `None` ? | Labo Grunge perfs |
| Fichiers | Suppression / écriture hors `try` (fichier verrouillé, lecteur réseau en lecture seule) ? | Checklists, StandIn Tools |
| Écrasement | Un export peut-il ÉCRASER un fichier existant sans le dire (deux assets de même nom, d'une fois sur l'autre) ? Le nom est-il choisissable ? | Asset propre écrasait Rock_grp.ma : maintenant Rock_grp_2.ma, nom modifiable, écraser = option |
| scriptJob | Créé avec `parent=` ou tué dans `closeEvent` ? | (règle préventive) |
| Références / namespaces | Node référencé : Maya refuse de le renommer / modifier -> message clair ? | Asset propre : homonyme référencé |
| Batch / sans interface | Une boîte de dialogue en `mayapy` ou en rendu ferme ? `cmds.about(batch=True)` | Asset propre, recettes |

Pour la logique Maya (pas seulement le style), **simuler** : une mini-scène en Python (modèle
`dev/sim_extract.py`) qui vérifie que la scène est identique avant / après et qu'un élément en échec
n'arrête pas les autres. Ce qui n'a pas tourné dans Maya reste 🧪.

## 3. Chaque bug devient une règle (il ne revient jamais)

Dans `dev/audit_code.py` :
1. ajouter la règle dans `REGLES` (id FAMILLE+n, phrase courte) et son remède dans `REMEDE` ;
2. coder la détection dans `audit_file` (AST de préférence, texte si besoin) ;
3. ajouter un cas dans `CAS` (ou `CAS_CHAINS`) : le **mauvais** code (doit être détecté) et le **même code
   réparé** (doit passer). L'auto-test fait échouer check.py si une règle devient aveugle ou bavarde ;
4. lancer `python dev/audit_code.py` sur tout le dépôt : 0 faux positif. Un faux positif justifié se
   marque sur la ligne : `# audit-ok: <raison>` (jamais pour faire taire un vrai bug).

Une règle qui crie souvent pour rien sera ignorée : mieux vaut une règle étroite et juste.

**Prouver qu'un test voit le bug** : saboter le code (remettre l'ancien comportement), relancer le test : il
DOIT échouer, puis remettre le code. Toujours avec `python -B` et après `find . -name __pycache__ -exec rm -rf {} +` :
un fichier saboté de même taille, écrit dans la même seconde, est servi depuis le cache périmé (vu le 2026-12-09 :
le test semblait échouer sur le BON code).

## 4. Ce qu'on rend à Jérémie

En français, court, du plus grave au moins grave :
- **le bug** en une phrase d'artiste (« ta scène pouvait être perdue si... ») ;
- **corrigé** ou **question** (si c'est un choix de comportement, on demande, on ne change pas seul) ;
- **à tester dans Maya** : numéro de la ligne TESTS ajoutée.

Puis : CHANGELOG (Corrigé), AMELIORATIONS (itération + risques), JOURNAL, `python dev/check.py` OK, push.
