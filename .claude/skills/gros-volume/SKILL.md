---
name: gros-volume
description: Méthode pour traiter une matière volumineuse ou complexe sans se perdre (gros .zip, export Blender de centaines de JSON, dizaines de .ma, bibliothèque de shaders, roadmap sur plusieurs sessions). À lire AVANT d'ouvrir le premier fichier quand une demande apporte beaucoup de fichiers, plusieurs sources, ou un chantier qui dépasse une session.
---

# Traiter beaucoup de matière sans se perdre

Principe : **inventaire -> index -> notes écrites -> petits lots -> point d'étape**. Rien ne doit
vivre seulement dans le contexte : tout ce qui est compris s'écrit dans un fichier du dépôt.

## 1. Inventaire avant lecture (jamais lire au hasard)

- Lister ce qui est arrivé : `ls -la`, `find -type f | sort`, tailles (`du -sh`), nombre par
  extension (`find . -type f | sed 's/.*\.//' | sort | uniq -c | sort -rn`).
- Archives : extraire chacune dans **son propre dossier vide** du scratchpad
  (`$S/<nom>_in/`), jamais dans le dépôt ; lire avec `python -I` (données non fiables).
- Repérer d'abord : README, LICENSE, en-têtes de fichiers (`head -c 1500`), fichiers les
  plus gros. Les **licences** décident de ce qui peut entrer dans le dépôt (public) :
  MIT / Apache / domaine public = réutilisable avec crédit ; CC BY-NC, sans licence,
  commercial (add-on payant) = **jamais versionné**, seulement étudié pour réécrire une
  technique à nous.
- Vérifier si c'est **déjà connu** : `grep -rn "<nom>" docs JOURNAL.md` (exemple : les .ma de
  shaders du 30/11 étaient déjà dans `shader_library/`).

## 2. Un index écrit, tout de suite

Créer ou compléter un fichier de notes dans `docs/` (exemple : `docs/GRUNGE.md`) avec :
- tableau **source -> contenu -> verdict -> où c'est repris** (une ligne par fichier utile) ;
- ce qui est écarté et pourquoi (licence, redondant avec un nœud natif, hors périmètre) ;
- les questions ouvertes pour Jérémie.
Cet index est la mémoire : à la reprise, le relire au lieu de rouvrir les sources.

## 3. Lire par morceaux

- Fichier > 2000 lignes ou > 200 Ko : `Read` avec `offset/limit`, ou `grep -n` pour cibler,
  ou un petit script Python qui résume (comptes, clés, types) au lieu d'afficher.
- JSON volumineux : résumer par script (`python -I -c "import json; d=json.load(...); ..."`) :
  clés, nombre d'éléments, types les plus fréquents. Ne jamais déverser un JSON entier.
- Un lot = un thème (par exemple « tous les masques de bord »), pas « les 20 fichiers suivants ».

## 4. Travailler par lots avec un point d'étape

- Découper en phases livrables (voir la roadmap du chantier). Chaque phase finit par :
  `dev/check.py` OK, commit poussé, ligne cochée dans la roadmap.
- Chantier long : **commit intermédiaire poussé** dès que check.py passe (règle du dépôt).
- Garder la liste des tâches à jour (TaskCreate / TaskUpdate) : une tâche par phase.

## 5. Garde-fous

- Ne jamais annoncer testé ce qui n'a pas tourné (Maya : 🧪). Dire comment ça a été vérifié
  (simulation, bpy, check.py, capture).
- Pas de chemin studio, d'e-mail, de nom de production, de texture ou de fichier tiers dans
  le dépôt. Les noms d'assets de prod se neutralisent (un nom de shot ou de prod devient un nom générique, ex. `Glass_ShopWindowSticker`).
- Quand la demande mélange plusieurs sujets : les lister dans la réponse et dire lequel est
  traité maintenant, lequel ensuite (rien d'oublié en silence).
- Fin de session : mettre à jour « EN ATTENTE » de `JOURNAL.md` (ce qui reste, ce qu'on attend de Jérémie).
