"""
Import Qt unique pour toute la toolbox.

Maya 2022-2024 embarque PySide2, Maya 2025+ PySide6. Tous les outils font :

    from jerem_toolbox.core.qt import QtCore, QtGui, QtWidgets, maya_main_window
"""
try:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance, isValid
    QT_BINDING = "PySide2"
except ImportError:  # Maya 2025+
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance, isValid
    QT_BINDING = "PySide6"


# Classes deplacees entre Qt5 (PySide2) et Qt6 (PySide6)
QActionGroup = getattr(QtWidgets, "QActionGroup", None) or getattr(QtGui, "QActionGroup")
QAction = getattr(QtWidgets, "QAction", None) or getattr(QtGui, "QAction")
QShortcut = getattr(QtWidgets, "QShortcut", None) or getattr(QtGui, "QShortcut")


def qexec(obj, *args):
    """menu.exec_() (PySide2) / menu.exec() (PySide6)."""
    fn = getattr(obj, "exec_", None) or getattr(obj, "exec")
    return fn(*args)


def maya_main_window():
    """La fenetre principale de Maya en QWidget (parent des dialogues)."""
    try:
        import maya.OpenMayaUI as omui
    except ImportError:
        return None
    ptr = omui.MQtUtil.mainWindow()
    if ptr is None:
        return None
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def widget_from_maya(name):
    """QWidget correspondant a un controle Maya (workspaceControl, layout...)."""
    import maya.OpenMayaUI as omui
    ptr = omui.MQtUtil.findControl(name)
    if ptr is None:
        ptr = omui.MQtUtil.findLayout(name)
    if ptr is None:
        return None
    return wrapInstance(int(ptr), QtWidgets.QWidget)


def close_existing(object_name):
    """Ferme toute fenetre Qt deja ouverte avec ce objectName (relance propre)."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        return
    for w in app.topLevelWidgets():
        try:
            if w.objectName() == object_name:
                w.close()
                w.deleteLater()
        except RuntimeError:
            pass


def maya_ui_pointer(window_name):
    """Pointeur (int) d'une fenetre Maya cmds, ou None."""
    try:
        import maya.OpenMayaUI as omui
    except ImportError:
        return None
    ptr = omui.MQtUtil.findWindow(window_name)
    return int(ptr) if ptr is not None else None


def wrap(ptr, cls):
    """wrapInstance protege (None si le pointeur n'est plus valide)."""
    try:
        return wrapInstance(int(ptr), cls) if ptr else None
    except (TypeError, RuntimeError, OverflowError):
        return None
