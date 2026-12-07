# Installation

## Perso (recommandé) : glisser-déposer

1. Mets le dossier `scripts-maya` où tu veux, idéalement à un endroit qui ne bouge pas :
   ```bash
   git clone https://github.com/jeremthings/scripts-maya.git D:/tools/scripts-maya
   ```
2. Dans Maya 2022, **glisse `INSTALL_JeremToolbox_<version>.py` dans le viewport**.
3. Une étagère **JeremToolbox** est créée avec 7 boutons (logo = toolbox, puis Assign+, Santé, Save +1, Ingest, Brick Wall ; cube vert =
   Modeling & UV). La toolbox s'ouvre.

Le bouton de l'étagère contient le chemin du dossier : si tu déplaces le dossier,
refais le glisser-déposer.

## Mise à jour

**Copier la nouvelle version PAR-DESSUS l'ancienne (même dossier)** : c'est prévu. Copie le
contenu du zip dans ton dossier, puis glisse `INSTALL_JeremToolbox_<version>.py`. L'installeur
oublie la version en mémoire et supprime les installeurs des anciennes versions restés dans le
dossier. Les boutons d'étagère rechargent tout seuls si la version sur le disque a changé.

**Nouveau dossier (zip d'une nouvelle version)** : glisse l'`INSTALL_JeremToolbox_<version>.py` du NOUVEAU
dossier. Pas besoin de relancer Maya : l'installeur ferme l'ancienne version, l'oublie et charge
la nouvelle ; les boutons de l'étagère pointent ensuite sur le nouveau dossier.
Vérification : survole le numéro de version en haut de la toolbox, il affiche le dossier chargé.
Si un message « Plusieurs dossiers de toolbox » apparaît dans le Script Editor, un ancien
`userSetup.py` ou fichier `.mod` ajoute encore l'ancien dossier : retire-le (ou supprime
l'ancien dossier).

**Même dossier (git pull)** :

```bash
git -C D:/tools/scripts-maya pull
```
Puis, dans la toolbox, clique **⟳ Recharger** (en haut à droite). Inutile de relancer Maya.

## Sans étagère (Script Editor, onglet Python)

```python
import sys
sys.path.insert(0, r"D:/tools/scripts-maya")
import jerem_toolbox
jerem_toolbox.show()
```

Lancer un outil directement (raccourci clavier, bouton de shelf perso) :

```python
import jerem_toolbox
jerem_toolbox.run("scene_doctor")      # les ids sont dans jerem_toolbox/registry.py
```

## Installation studio (pour toute une équipe)

1. Mets le dossier sur un partage réseau en lecture seule, par exemple `//serveur/tools/scripts-maya`.
2. Ajoute-le au `PYTHONPATH` de Maya (fichier `Maya.env` ou wrapper de lancement) :
   ```
   PYTHONPATH = //serveur/tools/scripts-maya
   ```
3. Bouton de shelf commun : `import jerem_toolbox; jerem_toolbox.show()`.

Les préférences (favoris, dernière catégorie, presets perso) restent propres à chaque
utilisateur : elles sont dans les `optionVar` Maya et dans `Documents/maya/jerem_toolbox/`.

## Où sont mes données ?

| Quoi | Où |
|---|---|
| Favoris, dernière catégorie | optionVar Maya `jeremToolbox_*` |
| Presets Scene Setup perso | `Documents/maya/jerem_toolbox/scene_setup/*.json` |
| Checklists perso | `Documents/maya/jerem_toolbox/checklists/*.json` |
| Checklists de scène | dans le fichier Maya lui-même (fileInfo `jeremToolboxChecklists`) |
| Presse-papier Maya Clipboard | `Documents/maya/jerem_toolbox/clipboard/maya_clipboard.mb` |

## Dépannage

### La toolbox affiche une ANCIENNE version après une réinstallation

Cause (corrigée en 0.8.2) : jusqu'à la 0.8.1, l'installeur s'appelait toujours
`INSTALL_DRAG_DROP.py`. Maya garde en mémoire le dernier fichier glissé SOUS CE NOM : en
glissant celui d'une nouvelle version dans la même session, c'est l'ANCIEN qui s'exécutait.
Depuis la 0.8.2, le nom change à chaque version (`INSTALL_JeremToolbox_0_8_2.py`...).

Si tu es coincé (ou pour être sûr) : relance Maya, OU colle ceci une fois dans le Script Editor :

```python
# Jerem Toolbox : forcer le bon dossier (copie dans le Script Editor, onglet Python, Ctrl+Entrée)
import os, sys, runpy
import maya.cmds as cmds
d = cmds.fileDialog2(fileMode=3, caption="Choisis le dossier de la NOUVELLE toolbox (scripts-maya-x.y.z)")[0]
for n in [n for n in list(sys.modules) if n.startswith(("jerem_toolbox", "INSTALL_"))]:
    del sys.modules[n]
sys.path[:] = [p for p in sys.path if not os.path.isfile(os.path.join(p or ".", "jerem_toolbox", "__init__.py"))]
inst = [f for f in os.listdir(d) if f.startswith("INSTALL_") and f.endswith(".py")][0]
runpy.run_path(os.path.join(d, inst))["install"](d)
```

Vérifie ensuite : survol du numéro de version en haut de la toolbox = dossier chargé.


| Problème | Solution |
|---|---|
| `No module named jerem_toolbox` | Le dossier n'est pas dans `sys.path` : refais le glisser-déposer. |
| Un outil affiche « erreur » | Le détail complet est dans le Script Editor. Ctrl+Z annule ce qui a été fait. Note l'erreur dans une issue GitHub. |
| Les outils Arnold ne font rien | Charge `mtoa` : Windows > Settings/Preferences > Plug-in Manager. |
| Icônes absentes | Vérifie que `jerem_toolbox/resources/icons/` est bien présent (non filtré par un antivirus ou par la copie). |
| Après un `git pull`, rien ne change | Clique **⟳ Recharger** : Python garde l'ancienne version en mémoire. |
