"""
Helpers Maya partages : undo, selection, messages, plugins.

Regle de la toolbox : chaque action qui modifie la scene est faite dans UN
seul undo chunk, pour qu'un Ctrl+Z annule tout le clic.
"""
from __future__ import print_function

import contextlib
import functools

import maya.cmds as cmds
import maya.mel as mel

DEFAULT_CAMERAS = ("|persp", "|top", "|front", "|side")
PROTECTED_NODES = {
    "lambert1", "particleCloud1", "standardSurface1", "shaderGlow1",
    "initialShadingGroup", "initialParticleSE", "initialMaterialInfo",
    "defaultLayer", "defaultRenderLayer",
}


# ---------------------------------------------------------------- undo
@contextlib.contextmanager
def undo_chunk(name="jeremToolbox"):
    """with undo_chunk("monAction"): ...  -> un seul Ctrl+Z."""
    cmds.undoInfo(openChunk=True, chunkName=name)
    try:
        yield
    finally:
        cmds.undoInfo(closeChunk=True)


def undoable(func):
    """Decorateur : la fonction entiere tient dans un seul undo."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with undo_chunk(func.__name__):
            return func(*args, **kwargs)
    return wrapper


@contextlib.contextmanager
def keep_selection():
    """Restaure la selection a la sortie du bloc."""
    sel = cmds.ls(selection=True, long=True) or []
    try:
        yield
    finally:
        sel = [s for s in sel if cmds.objExists(s)]
        if sel:
            cmds.select(sel, replace=True)
        else:
            cmds.select(clear=True)


# ---------------------------------------------------------------- noms
def short_name(node):
    """'|grp|ns:obj' -> 'ns:obj'."""
    return node.split("|")[-1]


def bare_name(node):
    """'|grp|ns:obj' -> 'obj' (sans chemin ni namespace)."""
    return node.split("|")[-1].split(":")[-1]


# ---------------------------------------------------------------- selection
def selected_transforms(allow_empty=False, message="Selectionne au moins un objet."):
    """Transforms selectionnes (chemins longs, ordre de selection garde)."""
    sel = cmds.ls(orderedSelection=True, long=True) or []
    out = []
    for s in sel:
        s = s.split(".")[0]
        if not cmds.objExists(s):
            continue
        if cmds.nodeType(s) != "transform" and cmds.objectType(s, isAType="shape"):
            parent = cmds.listRelatives(s, parent=True, fullPath=True)
            if not parent:
                continue
            s = parent[0]
        if cmds.objectType(s, isAType="transform") and s not in out:
            out.append(s)
    if not out and not allow_empty:
        warn(message)
    return out


def mesh_shapes(node):
    """Shapes mesh non intermediaires sous un node (lui compris)."""
    shapes = cmds.listRelatives(node, allDescendents=True, fullPath=True,
                                type="mesh", noIntermediate=True) or []
    if cmds.nodeType(node) == "mesh":
        shapes.append(node)
    return shapes


def is_referenced(node):
    try:
        return cmds.referenceQuery(node, isNodeReferenced=True)
    except RuntimeError:
        return False


# ---------------------------------------------------------------- messages
_QUIET = {"on": 0}


@contextlib.contextmanager
def quiet():
    """Pas de message dans le viewport pendant le bloc (Enchainements : une etape = une ligne
    dans le journal, pas une pluie de bulles). Le Script Editor garde tout."""
    _QUIET["on"] += 1
    try:
        yield
    finally:
        _QUIET["on"] -= 1


def _bubbles():
    """Paramètres > Interface > Messages dans le viewport."""
    if _QUIET["on"]:
        return False
    try:
        from jerem_toolbox.core import settings
        return bool(settings.get("viewport_messages"))
    except Exception:
        return True


def info(msg, tool="Toolbox", popup=True):
    """Message vert dans le viewport + Script Editor."""
    print("[{}] {}".format(tool, msg))
    if popup and _bubbles():
        try:
            cmds.inViewMessage(
                amg='<span style="color:#9be29b">{}</span>'.format(msg),
                pos="topCenter", fade=True, fadeStayTime=1800)
        except RuntimeError:
            pass


def warn(msg, tool="Toolbox", popup=True):
    """Warning jaune dans la ligne de commande + viewport."""
    cmds.warning("[{}] {}".format(tool, msg))
    if popup and _bubbles():
        try:
            cmds.inViewMessage(
                amg='<span style="color:#f0c060">{}</span>'.format(msg),
                pos="topCenter", fade=True, fadeStayTime=2500)
        except RuntimeError:
            pass


def confirm(title, message, ok="OK", cancel="Annuler"):
    """Dialogue oui/non. Retourne True si l'utilisateur valide."""
    r = cmds.confirmDialog(title=title, message=message, button=[ok, cancel],
                           defaultButton=ok, cancelButton=cancel,
                           dismissString=cancel)
    return r == ok


def new_scene_safely(title=u"Jerem Toolbox", what=u"ouvrir une scène neuve"):
    """Scène neuve SANS jamais perdre de travail : si la scène a des changements, Sauver / Ne pas sauver /
    Annuler ; un « Enregistrer sous » annulé = on ne fait rien. Retourne True si la scène neuve est ouverte."""
    try:
        dirty = cmds.file(query=True, modified=True)
    except RuntimeError:
        dirty = False
    if dirty and not cmds.about(batch=True):
        r = cmds.confirmDialog(title=title, message=u"Pour %s, ta scène actuelle va être fermée.\n"
                               u"Elle a des changements non enregistrés." % what,
                               button=[u"Sauver", u"Ne pas sauver", u"Annuler"], defaultButton=u"Sauver",
                               cancelButton=u"Annuler", dismissString=u"Annuler")
        if r == u"Annuler":
            return False
        if r == u"Sauver":
            if cmds.file(query=True, sceneName=True):
                cmds.file(save=True)
            else:
                cmds.SaveSceneAs()
            if cmds.file(query=True, modified=True):
                cmds.warning(u"[%s] Scène pas enregistrée : rien n'est fait." % title)
                return False
    cmds.file(new=True, force=True)  # audit-ok: question posée juste au-dessus
    return True


# ---------------------------------------------------------------- plugins
def ensure_plugin(name):
    """Charge un plugin (mtoa, fbxmaya...). Retourne True si dispo."""
    try:
        if not cmds.pluginInfo(name, query=True, loaded=True):
            cmds.loadPlugin(name, quiet=True)
        return True
    except RuntimeError:
        return False


def ensure_arnold():
    if not ensure_plugin("mtoa"):
        warn("Arnold (mtoa) n'est pas charge : Window > Settings > Plug-in Manager.")
        return False
    return True


def refresh_outliners():
    try:
        mel.eval("AEdagNodeCommonRefreshOutliners();")
    except RuntimeError:
        pass


def set_outliner_color(node, rgb):
    """rgb=None enleve la couleur."""
    try:
        if rgb is None:
            cmds.setAttr(node + ".useOutlinerColor", 0)
        else:
            cmds.setAttr(node + ".useOutlinerColor", 1)
            cmds.setAttr(node + ".outlinerColor", rgb[0], rgb[1], rgb[2])
    except RuntimeError:
        pass
