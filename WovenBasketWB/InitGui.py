"""GUI registration for the WovenBasketWB FreeCAD workbench."""

import os
import sys

import FreeCADGui as Gui


def _ensure_package_import_path():
    module_name = "WovenBasketWB"
    for path in list(sys.path):
        normalized = os.path.normpath(path)
        if os.path.basename(normalized) == module_name:
            parent = os.path.dirname(normalized)
            if parent and parent not in sys.path:
                sys.path.insert(0, parent)
            return


_ensure_package_import_path()

from WovenBasketWB.icons import WORKBENCH_ICON

try:
    _WorkbenchBase = Gui.Workbench
except AttributeError:
    _WorkbenchBase = Workbench


class WovenBasketWorkbench(_WorkbenchBase):
    """Workbench shell with a single offset-circle layout command."""

    MenuText = "Woven Basket"
    ToolTip = "Tools for woven basket layout geometry"

    def Initialize(self):
        from WovenBasketWB import commands

        commands.register()
        offset_commands = ["WovenBasketWB_CreateOffsetCircleLayout"]
        layout_commands = [
            "WovenBasketWB_CreateHandleLayout",
            "WovenBasketWB_CreateSpokeLayout",
        ]
        export_commands = ["WovenBasketWB_ExportTiledPdf"]
        all_commands = offset_commands + layout_commands + export_commands

        self.appendToolbar("Woven Basket Offset", offset_commands)
        self.appendToolbar("Woven Basket Layout", layout_commands)
        self.appendToolbar("Woven Basket Export", export_commands)
        self.appendMenu("Woven Basket", all_commands)

    def Activated(self):
        return

    def Deactivated(self):
        return

    def GetClassName(self):
        return "Gui::PythonWorkbench"


WovenBasketWorkbench.Icon = WORKBENCH_ICON
Gui.addWorkbench(WovenBasketWorkbench())
