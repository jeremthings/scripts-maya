# -----------------------------------------------------------------------------
# Jerem Toolbox | Maya Clipboard
# Categorie : pipeline    Lancement : show_dialog()   (ou via la fenetre Toolbox)
# Origine   : Maya Clipboard by LeDamsss (hello1.txt)
# Integration : auto-lancement retire, chemins/prefixes studio neutralises,
#               logique d'origine conservee. Doc : docs/TOOLS.md#maya-clipboard
# -----------------------------------------------------------------------------
"""
Maya Clipboard
--------------
A clean copy/paste utility for Maya that uses a .mb file as a clipboard.
This avoids the usual artifacts of Maya's internal copy/paste like
"pasted__objectname" prefixes, leftover attributes, or namespace pollution.

Usage:
    Run this script in Maya's Python script editor (or assign it to a shelf button).
    A dialog appears with two options:
        - Export: writes selected objects to the clipboard file (overwrites existing)
        - Import: imports the clipboard file into the current scene

Author: LeDamsss
"""

import os
import maya.cmds as cmds


# ---------------------------------------------------------------------------
# USER CONFIG -- edit this path to wherever you want the clipboard file kept.
# Use forward slashes or raw strings on Windows.
# ---------------------------------------------------------------------------
CLIPBOARD_DIR = os.path.join(cmds.internalVar(userAppDir=True), "jerem_toolbox", "clipboard")
CLIPBOARD_NAME = "maya_clipboard"  # no extension; .mb is appended automatically
# ---------------------------------------------------------------------------


def _clipboard_path():
    """Return the full path to the clipboard .mb file."""
    return os.path.join(CLIPBOARD_DIR, CLIPBOARD_NAME + ".mb").replace("\\", "/")


def export_clipboard():
    """Export current selection to the clipboard file, overwriting any existing one."""
    selection = cmds.ls(selection=True, long=True)
    if not selection:
        cmds.warning("Maya Clipboard: nothing selected to export.")
        cmds.confirmDialog(
            title="Maya Clipboard",
            message="No objects selected.\nSelect something to export first.",
            button=["OK"],
            defaultButton="OK",
        )
        return

    # Make sure the target directory exists.
    if not os.path.isdir(CLIPBOARD_DIR):
        try:
            os.makedirs(CLIPBOARD_DIR)
        except OSError as err:
            cmds.error("Maya Clipboard: could not create directory '{0}': {1}".format(
                CLIPBOARD_DIR, err))
            return

    path = _clipboard_path()

    # cmds.file with force=True overwrites any existing file at that path,
    # so the clipboard always has exactly one entry.
    try:
        cmds.file(
            path,
            force=True,
            options="v=0;",
            type="mayaBinary",
            preserveReferences=True,
            exportSelected=True,
        )
    except RuntimeError as err:
        cmds.error("Maya Clipboard: export failed: {0}".format(err))
        return

    count = len(selection)
    msg = "Exported {0} object{1} to clipboard.".format(count, "" if count == 1 else "s")
    print("[Maya Clipboard] {0} -> {1}".format(msg, path))
    cmds.inViewMessage(amg=msg, pos="midCenter", fade=True, fadeStayTime=1500)


def import_clipboard():
    """Import the clipboard file into the current scene."""
    path = _clipboard_path()

    if not os.path.isfile(path):
        cmds.warning("Maya Clipboard: no clipboard file found at '{0}'.".format(path))
        cmds.confirmDialog(
            title="Maya Clipboard",
            message="No clipboard file found at:\n{0}\n\nExport something first.".format(path),
            button=["OK"],
            defaultButton="OK",
        )
        return

    try:
        # Import without creating a namespace so pasted nodes appear at the
        # root, and use mergeNamespacesOnClash to keep things tidy if names
        # collide. removeDuplicateNetworks helps strip redundant shading nets.
        new_nodes = cmds.file(
            path,
            i=True,
            type="mayaBinary",
            ignoreVersion=True,
            mergeNamespacesOnClash=True,
            namespace=":",
            preserveReferences=True,
            removeDuplicateNetworks=True,
            returnNewNodes=True,
        )
    except RuntimeError as err:
        cmds.error("Maya Clipboard: import failed: {0}".format(err))
        return

    # Select only the top-level transforms from the imported nodes so the
    # user can immediately move/place them.
    if new_nodes:
        transforms = cmds.ls(new_nodes, assemblies=True, long=True) or []
        if not transforms:
            transforms = cmds.ls(new_nodes, type="transform", long=True) or []
        if transforms:
            cmds.select(transforms, replace=True)

    msg = "Imported clipboard ({0} new node{1}).".format(
        len(new_nodes or []), "" if len(new_nodes or []) == 1 else "s")
    print("[Maya Clipboard] {0} from {1}".format(msg, path))
    cmds.inViewMessage(amg=msg, pos="midCenter", fade=True, fadeStayTime=1500)


def show_dialog():
    """Pop the Export/Import chooser and dispatch to the right action."""
    result = cmds.confirmDialog(
        title="Maya Clipboard",
        message="Choose an action:",
        button=["Export", "Import"],
        defaultButton="Export",
        dismissString="dismiss",
    )

    if result == "Export":
        export_clipboard()
    elif result == "Import":
        import_clipboard()
    # Dialog closed via X -> do nothing.




# (Toolbox) actions en un clic depuis la barre : sans dialogue
def copy_to_clipboard():
    """Copie la selection vers le presse-papier inter-scenes (aucune fenetre)."""
    export_clipboard()


def paste_from_clipboard():
    """Colle le presse-papier inter-scenes dans la scene courante (aucune fenetre)."""
    import_clipboard()
