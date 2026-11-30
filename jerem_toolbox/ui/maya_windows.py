# -*- coding: utf-8 -*-
"""
Raccourcis vers les fenetres Maya les plus utilisees (barre "Fenetres Maya").

Chaque entree : (id, libelle court, icone, aide, [commandes a essayer dans l'ordre]).
Une commande est du MEL, ou du Python si elle commence par "py:". On essaie les
commandes une par une : la premiere qui marche gagne (les noms changent selon la
version de Maya / MtoA).

Ajouter un raccourci : une ligne dans MAIN (barre) ou MORE (menu "...").
"""
from __future__ import print_function

import maya.cmds as cmds
import maya.mel as mel

MAIN = [
    ("hypershade", u"Hypershade", "win_hypershade", u"Hypershade : shaders et textures",
     ["HypershadeWindow;"]),
    ("outliner", u"Outliner", "win_outliner", u"Outliner : hiérarchie de la scène",
     ["OutlinerWindow;"]),
    ("attributes", u"Attr.", "win_attributes", u"Attribute Editor (Ctrl+A)",
     ["AttributeEditor;", "openAEWindow;"]),
    ("render_settings", u"Render", "win_render_settings", u"Render Settings",
     ["unifiedRenderGlobalsWindow;"]),
    ("render_setup", u"Layers", "win_render_setup", u"Render Setup : render layers, collections, overrides",
     ["RenderSetupWindow;",
      "py:import maya.app.renderSetup.views.renderSetupWindow as w; w.createUI(restore=False)"]),
    ("arnold_rv", u"Arnold RV", "win_arnold_rv", u"Arnold RenderView (IPR)",
     ["py:import mtoa.ui.arnoldmenu as m; m.arnoldMtoARenderView()",
      "arnoldMtoARenderView;", "arnoldRenderView -mode \"open\";"]),
    ("references", u"Réfs", "win_references", u"Reference Editor",
     ["ReferenceEditor;"]),
    ("uv_editor", u"UV", "win_uv_editor", u"UV Editor",
     ["TextureViewWindow;"]),
    ("node_editor", u"Nodes", "win_node_editor", u"Node Editor",
     ["NodeEditorWindow;"]),
    ("script_editor", u"Script", "win_script_editor", u"Script Editor",
     ["ScriptEditor;"]),
]

MORE = [
    ("light_editor", u"Light Editor", u"Light Editor (toutes les lights de la scène)",
     ["LightEditorWindow;",
      "py:import maya.app.renderSetup.views.lightEditor.editor as e; e.openEditorUI()"]),
    ("namespace", u"Namespace Editor", u"Namespaces : renommer, fusionner, supprimer",
     ["NamespaceEditor;"]),
    ("plugins", u"Plug-in Manager", u"Charger mtoa, fbxmaya, AbcImport...",
     ["PluginManager;"]),
    ("color_mgmt", u"Color Management", u"Préférences de Color Management (OCIO)",
     ["PreferencesWindow; preferencesWnd \"colorManagement\";", "PreferencesWindow;"]),
    ("preferences", u"Préférences", u"Préférences de Maya",
     ["PreferencesWindow;"]),
    ("hotkeys", u"Hotkey Editor", u"Raccourcis clavier de Maya",
     ["HotkeyPreferencesWindow;"]),
]


def open_window(commands, label=""):
    """Essaie chaque commande jusqu'a ce qu'une marche. True si ouvert."""
    for c in commands:
        try:
            if c.startswith("py:"):
                exec(c[3:], {})
            else:
                mel.eval(c)
            return True
        except Exception:  # la commande n'existe pas dans cette version : suivante
            continue
    cmds.warning(u"[Toolbox] Impossible d'ouvrir %s dans cette version de Maya." % label)
    return False
