---
name: labo-maya
description: Construire un labo (script autonome dans labo/) pour tester un outil ou mesurer des perfs dans Maya avant de l'intégrer à la toolbox - format, garde-fous, ce que check.py vérifie, comment récupérer les résultats de Jérémie. À lire avant d'écrire ou modifier un fichier labo/*.py.
---

# Labo Maya : tester pour de vrai, sans casser la scène de l'artiste

Un labo = un `.py` dans `labo/` que Jérémie lance dans Maya (menu Labo de la toolbox ou
glisser-déposer). Il sert à **montrer** (vitrine) ou à **mesurer** (perfs) ce qui ne peut pas
l'être hors Maya. Exemples : `labo/grunge_perf.py`, `labo/grunge_couches.py`, `labo/brume_3d_osl.py`.

## Format

1. Docstring en tête, écrite pour l'artiste : une phrase de ce qu'il fait, puis **Quand**,
   **Comment** (ce qu'il faut ouvrir avant, combien de temps ça prend), ce qui s'affiche à la fin,
   et la phrase « Rien n'est testé tant que tu ne l'as pas lancé dans Maya (🧪) ».
2. **Scène neuve** créée par le labo (`cmds.file(new=True, force=True)` seulement après avoir
   demandé / si la scène est vide) : ne jamais modifier la scène de travail.
3. Chaque étape dans un `try` (`_ok(fn, ...)`) : une étape qui échoue (attribut MtoA différent,
   plugin absent) est **imprimée** et le reste continue. Un labo ne doit jamais crasher Maya.
4. Charger les plugins nécessaires (`mtoa`) avec un message clair s'ils manquent.
5. Résultats imprimés en **tableau lisible** dans le Script Editor, prêt à être copié-collé à
   Claude (temps en secondes, ratio par rapport à la référence).
6. Python 3.7, pas de chemin studio, pas d'internet (Jérémie n'a pas le web au studio).

## Ce que `dev/check.py` vérifie

- Le nom du fichier doit être dans la liste autorisée de `check.py` (chercher `exemple_labo.py`) :
  **ajouter le nouveau labo à cette liste**, sinon check échoue.
- Mots interdits, chemins studio, syntaxe 3.7 (vermin).
- `labo/README.md` liste chaque labo avec une ligne « à quoi il sert ».

## Récupérer les résultats

Quand Jérémie renvoie un tableau : le noter dans `JOURNAL.md` (date, machine si donnée),
décider (garder / changer la construction), mettre à jour la règle concernée dans
`docs/GRUNGE.md` ou `docs/OSL.md`, et seulement alors passer l'outil de 🧪 à ✅ pour la
partie mesurée.
