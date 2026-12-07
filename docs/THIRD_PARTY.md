# Code et idées tiers

La toolbox est publique : tout ce qui vient d'ailleurs est listé ici, avec sa licence.
Rien n'est intégré sans licence qui l'autorise (règle vérifiée à chaque itération).
La toolbox elle-même est sous licence MIT (`LICENSE` à la racine) ; le code ci-dessous garde la sienne.

## modelChecker - Jakob Kousholt (licence MIT)

- Source : dépôt public « modelChecker » de Jakob Kousholt (fourni par Jérémie, v0.6.0).
- Utilisé par : **Model Check** (`jerem_toolbox/tools/modeling/model_check.py`).
- Ce qui est repris : la liste des contrôles de modélisation et leurs critères (lamina, aire
  nulle, longueur nulle, non-manifold, pôles, faces non étoilées, UV hors plage, à cheval,
  sur la bordure, chevauchement...). Le moteur (une seule passe par mesh), les profils, les
  réparations et l'interface sont réécrits pour la toolbox.

```
Copyright (c) 2024, Jakob Kousholt. All rights reserved.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Inspirations sans code repris

| Idée | Source | Outil |
|---|---|---|
| Fonctions de redressement d'UV | « Straight UVs Maya » (outil commercial) | UV Straighten : **code original**, aucune ligne reprise |
| Maya Clipboard | script reçu (LeDamsss) | Maya Clipboard |
