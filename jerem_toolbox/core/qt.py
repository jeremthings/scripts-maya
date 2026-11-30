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
