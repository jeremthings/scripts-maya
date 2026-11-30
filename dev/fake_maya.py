# -*- coding: utf-8 -*-
"""
Faux module 'maya' pour tester l'interface HORS de Maya (captures d'ecran, CI).

    python dev/ui_preview.py      -> PNG des fenetres dans dev/screenshots/

Les appels cmds renvoient des valeurs neutres : ca permet d'afficher les
fenetres, pas de tester la logique Maya (a faire dans Maya).
"""
import sys
import types


class _Any(object):
    """Objet qui accepte tout : appel, attribut, iteration vide."""
    def __call__(self, *a, **k):
        return _ret(k)

    def __getattr__(self, name):
        return _Any()

    def __iter__(self):
        return iter([])

    def __bool__(self):
        return False

    __nonzero__ = __bool__


def _ret(kw):
    if kw.get("query") or kw.get("q"):
        if "inputSpaceNames" in kw:
            return ["sRGB", "Raw", "ACEScg", "Utility - Rec.709 - Display", "scene-linear Rec 709/sRGB"]
        if "renderingSpaceName" in kw:
            return "ACEScg"
        return None
    if "exists" in kw:
        return False
    return None


def install():
    maya = types.ModuleType("maya")
    cmds = types.ModuleType("maya.cmds")
    cmds.__getattr__ = lambda name: _Any()
    def ls(*a, **k):
        return []
    cmds.ls = ls
    cmds.colorManagementPrefs = lambda *a, **k: _ret(k)
    cmds.optionVar = lambda *a, **k: False
    cmds.internalVar = lambda *a, **k: "/tmp/fake_maya/"
    cmds.fileInfo = lambda *a, **k: []
    cmds.file = lambda *a, **k: ""
    mel = types.ModuleType("maya.mel")
    mel.eval = lambda *a, **k: None
    omui = types.ModuleType("maya.OpenMayaUI")
    omui.MQtUtil = _Any()
    api = types.ModuleType("maya.api")
    om = types.ModuleType("maya.api.OpenMaya")
    om.__getattr__ = lambda name: _Any()
    app = types.ModuleType("maya.app")
    general = types.ModuleType("maya.app.general")
    mixin = types.ModuleType("maya.app.general.mayaMixin")
    class MayaQWidgetDockableMixin(object):
        _FAKE = True
    mixin.MayaQWidgetDockableMixin = MayaQWidgetDockableMixin
    maya.cmds, maya.mel, maya.OpenMayaUI, maya.api, maya.app = cmds, mel, omui, api, app
    for name, mod in (("maya", maya), ("maya.cmds", cmds), ("maya.mel", mel),
                      ("maya.OpenMayaUI", omui), ("maya.api", api), ("maya.api.OpenMaya", om),
                      ("maya.app", app), ("maya.app.general", general),
                      ("maya.app.general.mayaMixin", mixin)):
        sys.modules[name] = mod
