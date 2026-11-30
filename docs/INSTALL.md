# Installation

## Perso (recommandé) : glisser-déposer

1. Mets le dossier `scripts-maya` où tu veux, idéalement à un endroit qui ne bouge pas :
   ```bash
   git clone https://github.com/jeremthings/scripts-maya.git D:/tools/scripts-maya
   ```
2. Dans Maya 2022, **glisse `INSTALL_DRAG_DROP.py` dans le viewport**.
3. Une étagère **JeremToolbox** est créée avec deux boutons (logo = toolbox, cube vert =
   Modeling & UV). La toolbox s'ouvre.

Le bouton de l'étagère contient le chemin du dossier : si tu déplaces le dossier,
refais le glisser-déposer.

## Mise à jour

**Nouveau dossier (zip d'une nouvelle version)** : glisse l'`INSTALL_DRAG_DROP.py` du NOUVEAU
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

| Problème | Solution |
|---|---|
| `No module named jerem_toolbox` | Le dossier n'est pas dans `sys.path` : refais le glisser-déposer. |
| Un outil affiche « erreur » | Le détail complet est dans le Script Editor. Ctrl+Z annule ce qui a été fait. Note l'erreur dans une issue GitHub. |
| Les outils Arnold ne font rien | Charge `mtoa` : Windows > Settings/Preferences > Plug-in Manager. |
| Icônes absentes | Vérifie que `jerem_toolbox/resources/icons/` est bien présent (non filtré par un antivirus ou par la copie). |
| Après un `git pull`, rien ne change | Clique **⟳ Recharger** : Python garde l'ancienne version en mémoire. |
