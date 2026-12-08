# Règles du dépôt (pour Claude et pour tout contributeur)

Toolbox Maya **Jerem Toolbox** : set dress, nettoyage de scène, shaders Arnold.
Cible : **Maya 2022, Python 3.7, PySide2** (compatible PySide6). Dépôt **public**.

## À CHAQUE itération (commit de fond ou version), obligatoire

1. **`docs/AMELIORATIONS.md`** : ajouter une section « Itération X.Y.Z » en haut, avec
   les améliorations classées par domaine (**UI**, **OUT**ils, **CODE**, **INST**allation,
   **DOC**) et les **problèmes potentiels repérés**, chacun avec son risque et sa
   prévention. Mettre à jour le backlog.
2. **`CHANGELOG.md`** : entrée de version (Ajouté / Modifié / Corrigé / Retiré).
3. **`JOURNAL.md`** : décisions, ce qui a été testé et comment, ce qui ne l'a pas été.
4. **`jerem_toolbox/VERSION`** selon SemVer (voir `docs/CONVENTIONS.md`), et **renommer
   l'installeur** en `INSTALL_JeremToolbox_X_Y_Z.py` (`git mv`) : Maya garde en mémoire un
   installeur glissé sous le même nom (bug 0.8.1). `dev/check.py` le vérifie.
5. `python dev/gen_docs.py`, puis **`python dev/check.py` doit afficher OK** avant le commit
   (il construit aussi toutes les fenêtres Qt : installer PySide6 hors Maya ; il lance aussi
   `dev/audit_code.py`, l'audit de sécurité du code et son auto-test).
6. Audit demandé, version, ou bug remonté par Jérémie : skill **audit-securite** (passes récursives jusqu'à
   zéro ; chaque bug trouvé devient une règle de `dev/audit_code.py`).

## Mémoire entre sessions
- **Au début de chaque session**, relire la section « EN ATTENTE » en haut de `JOURNAL.md`
  (idées en attente de validation, entonnoir des anciens scripts) et la mettre à jour.
- Pendant une longue itération : **commit intermédiaire poussé** dès que `dev/check.py` est OK,
  pour ne rien perdre si la session est coupée.

## Philosophie : faire gagner du temps
Le but de la toolbox est de faire gagner du temps à l'artiste à chaque instant. À chaque
itération, proposer aussi des **micro-gains** (un clic qui en évite cinq, un menu en moins,
un nom deviné automatiquement) et les noter dans la section « Idées de micro-gains » de
`docs/AMELIORATIONS.md`.

## Règles de code
- Un outil = une entrée dans `jerem_toolbox/registry.py` (doc écrite pour un **artiste** :
  quand avant comment, français clair).
- Toute modification de scène dans `undo_chunk` : un clic = un Ctrl+Z.
- Jamais de chemin studio, d'e-mail ni d'outil tiers sans licence (dépôt public ;
  `dev/check.py` le vérifie).
- Python 3.7 strict : `vermin -t=3.7- jerem_toolbox`.
- Ne jamais annoncer un outil comme testé s'il n'a pas tourné dans Maya : statut 🧪.

## Releases
La session Claude pousse les commits sur `main`, mais ne peut pas pousser de tags.
Les releases sont créées par Jérémie sur GitHub (Releases > Draft a new release > tag `vX.Y.Z`).
