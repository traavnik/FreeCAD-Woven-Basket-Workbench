"""FreeCAD GUI commands for WovenBasketWB."""

import FreeCAD as App
import FreeCADGui as Gui

from WovenBasketWB.icons import EXPORT_PDF_ICON, HANDLE_LAYOUT_ICON, SPOKE_LAYOUT_ICON, WORKBENCH_ICON
from WovenBasketWB.handle_layout import create_handle_layout
from WovenBasketWB.offset_circle_layout import create_offset_circle_layout
from WovenBasketWB.spoke_layout import create_spoke_layout


COMMAND_NAME = "WovenBasketWB_CreateOffsetCircleLayout"
HANDLE_COMMAND_NAME = "WovenBasketWB_CreateHandleLayout"
SPOKE_COMMAND_NAME = "WovenBasketWB_CreateSpokeLayout"
EXPORT_PDF_COMMAND_NAME = "WovenBasketWB_ExportTiledPdf"


class CreateOffsetCircleLayoutCommand:
    """Create and edit a new offset-circle layout object."""

    def GetResources(self):
        return {
            "Pixmap": WORKBENCH_ICON,
            "MenuText": "Create Offset Circle Layout",
            "ToolTip": "Create a parametric circle layout from one closed sketch wire.",
            "Accel": "W, O",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        if doc is None:
            App.Console.PrintError("WovenBasketWB: create or open a document first.\n")
            return

        source_sketch = _selected_sketch()
        obj = create_offset_circle_layout(doc, source_sketch)
        doc.recompute()

        from WovenBasketWB.task_panel import show_editor

        show_editor(obj, is_new=True)


class CreateHandleLayoutCommand:
    """Create and edit a new handle layout object."""

    def GetResources(self):
        return {
            "Pixmap": HANDLE_LAYOUT_ICON,
            "MenuText": "Create Handle Layout",
            "ToolTip": "Create a two-circle handle reference from one closed sketch wire.",
            "Accel": "W, H",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        if doc is None:
            App.Console.PrintError("WovenBasketWB: create or open a document first.\n")
            return

        source_sketch = _selected_sketch()
        obj = create_handle_layout(doc, source_sketch)
        doc.recompute()

        from WovenBasketWB.handle_task_panel import show_handle_editor

        show_handle_editor(obj, is_new=True)


class CreateSpokeLayoutCommand:
    """Create and edit a new spoke layout object."""

    def GetResources(self):
        return {
            "Pixmap": SPOKE_LAYOUT_ICON,
            "MenuText": "Create Spoke Layout",
            "ToolTip": "Create automatically counted spoke circles from a HandleLayout.",
            "Accel": "W, S",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        if doc is None:
            App.Console.PrintError("WovenBasketWB: create or open a document first.\n")
            return

        handle_layout = _selected_handle_layout()
        obj = create_spoke_layout(doc, handle_layout)
        doc.recompute()

        from WovenBasketWB.spoke_task_panel import show_spoke_editor

        show_spoke_editor(obj, is_new=True)


class ExportTiledPdfCommand:
    """Export selected layout or sketch objects to a tiled true-scale PDF."""

    def GetResources(self):
        return {
            "Pixmap": EXPORT_PDF_ICON,
            "MenuText": "Export Tiled PDF",
            "ToolTip": "Export selected WovenBasketWB layout or sketch geometry as a true-scale tiled PDF.",
            "Accel": "W, P",
        }

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        objects = _selected_export_objects()
        if not objects:
            App.Console.PrintError(
                "WovenBasketWB: select one or more WovenBasketWB layout objects or Sketcher sketches to export.\n"
            )
            return

        from WovenBasketWB.tiled_pdf_task_panel import show_tiled_pdf_export_panel

        show_tiled_pdf_export_panel(objects)


def register():
    """Register workbench commands, idempotently."""

    try:
        Gui.addCommand(COMMAND_NAME, CreateOffsetCircleLayoutCommand())
    except Exception:
        pass
    try:
        Gui.addCommand(HANDLE_COMMAND_NAME, CreateHandleLayoutCommand())
    except Exception:
        pass
    try:
        Gui.addCommand(SPOKE_COMMAND_NAME, CreateSpokeLayoutCommand())
    except Exception:
        pass
    try:
        Gui.addCommand(EXPORT_PDF_COMMAND_NAME, ExportTiledPdfCommand())
    except Exception:
        pass


def _selected_sketch():
    for selected in Gui.Selection.getSelection():
        try:
            if selected.isDerivedFrom("Sketcher::SketchObject"):
                return selected
        except Exception:
            if getattr(selected, "TypeId", "") == "Sketcher::SketchObject":
                return selected
    return None


def _selected_handle_layout():
    for selected in Gui.Selection.getSelection():
        proxy_type = getattr(getattr(selected, "Proxy", None), "Type", "")
        if proxy_type == "WovenBasketWB::HandleLayout":
            return selected
    return None


def _selected_export_objects():
    objects = []
    seen = set()
    for selected in Gui.Selection.getSelection():
        if _is_exportable_object(selected):
            key = _object_key(selected)
            if key in seen:
                continue
            seen.add(key)
            objects.append(selected)
    return objects


def _is_exportable_object(obj):
    proxy_type = getattr(getattr(obj, "Proxy", None), "Type", "")
    if proxy_type in (
        "WovenBasketWB::OffsetCircleLayout",
        "WovenBasketWB::HandleLayout",
        "WovenBasketWB::SpokeLayout",
    ):
        return True

    try:
        return bool(obj.isDerivedFrom("Sketcher::SketchObject"))
    except Exception:
        return getattr(obj, "TypeId", "") == "Sketcher::SketchObject"


def _object_key(obj):
    name = getattr(obj, "Name", None)
    if name:
        return (getattr(getattr(obj, "Document", None), "Name", None), name)
    return ("object", id(obj))
