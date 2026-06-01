"""Parametric OffsetCircleLayout FeaturePython object."""

import FreeCAD as App

from WovenBasketWB.geometry import LayoutGeometryError, build_layout_shape, empty_shape


PROPERTY_NAMES = [
    "SourceSketch",
    "Offset",
    "Flip",
    "CircleDiameter",
    "Count",
    "Phase",
    "ShowCircles",
    "ShowOffsetPath",
    "ShowCircleCenters",
    "ShowCenterOfMass",
]


class OffsetCircleLayoutProxy:
    """Proxy for the Part::FeaturePython layout object."""

    Type = "WovenBasketWB::OffsetCircleLayout"

    def __init__(self, obj=None):
        if obj is not None:
            self.attach_to_object(obj)

    def attach_to_object(self, obj):
        obj.Proxy = self
        self._add_properties(obj)

    def _add_properties(self, obj):
        created = {}
        created["SourceSketch"] = _add_property(
            obj,
            "App::PropertyLinkGlobal",
            "SourceSketch",
            "Layout",
            "Closed Sketcher sketch used as the source outline.",
        )
        created["Offset"] = _add_property(
            obj,
            "App::PropertyLength",
            "Offset",
            "Layout",
            "Non-negative source wire offset. Use Flip to reverse direction.",
        )
        created["Flip"] = _add_property(
            obj, "App::PropertyBool", "Flip", "Layout", "Flip the offset direction."
        )
        created["CircleDiameter"] = _add_property(
            obj,
            "App::PropertyLength",
            "CircleDiameter",
            "Layout",
            "Diameter of each generated layout circle.",
        )
        created["Count"] = _add_property(
            obj, "App::PropertyInteger", "Count", "Layout", "Number of circles."
        )
        created["Phase"] = _add_property(
            obj, "App::PropertyLength", "Phase", "Layout", "Arc length shift around the offset path."
        )
        created["ShowOffsetPath"] = _add_property(
            obj, "App::PropertyBool", "ShowOffsetPath", "Display", "Show the dotted offset path."
        )
        created["ShowCircles"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCircles",
            "Display",
            "Show generated circle outlines.",
        )
        created["ShowCircleCenters"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCircleCenters",
            "Display",
            "Show small cross markers at circle centers.",
        )
        created["ShowCenterOfMass"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCenterOfMass",
            "Display",
            "Show the source face center of mass marker.",
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "OffsetPathLength",
            "Results",
            "Computed length of the offset path.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "CirclePerimeterDistance",
            "Results",
            "Actual adjacent circle-to-circle perimeter gap along the offset path.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyArea",
            "SourceArea",
            "Results",
            "Computed area of the source sketch face.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyVector",
            "SourceCenterOfMass",
            "Results",
            "Computed center of mass of the source sketch face.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyString",
            "LastError",
            "Results",
            "Last layout build error, if any.",
            read_only=True,
        )

        _set_default(obj, "Offset", 0.0, created["Offset"])
        _set_default(obj, "Flip", False, created["Flip"])
        _set_default(obj, "CircleDiameter", 5.0, created["CircleDiameter"])
        _set_default(obj, "Count", 8, created["Count"])
        _set_default(obj, "Phase", 0.0, created["Phase"])
        _set_default(obj, "ShowCircles", True, created["ShowCircles"])
        _set_default(obj, "ShowOffsetPath", True, created["ShowOffsetPath"])
        _set_default(obj, "ShowCircleCenters", False, created["ShowCircleCenters"])
        _set_default(obj, "ShowCenterOfMass", True, created["ShowCenterOfMass"])

    def execute(self, obj):
        self._add_properties(obj)
        try:
            result = build_layout_shape(
                obj.SourceSketch,
                _quantity_value(obj.Offset),
                bool(obj.Flip),
                _quantity_value(obj.CircleDiameter),
                int(obj.Count),
                _quantity_value(obj.Phase),
                bool(obj.ShowOffsetPath),
                bool(obj.ShowCircleCenters),
                bool(obj.ShowCenterOfMass),
                bool(obj.ShowCircles),
            )
        except LayoutGeometryError as exc:
            obj.Shape = empty_shape()
            obj.CirclePerimeterDistance = 0.0
            obj.LastError = str(exc)
            App.Console.PrintWarning(f"WovenBasketWB: {exc}\n")
            return
        except Exception as exc:
            obj.Shape = empty_shape()
            obj.CirclePerimeterDistance = 0.0
            obj.LastError = f"Unexpected error: {exc}"
            App.Console.PrintError(f"WovenBasketWB: unexpected layout error: {exc}\n")
            return

        obj.Shape = result["shape"]
        obj.OffsetPathLength = result["offset_length"]
        obj.CirclePerimeterDistance = result["circle_perimeter_distance"]
        obj.SourceArea = result["source_area"]
        obj.SourceCenterOfMass = result["center_of_mass"]
        obj.LastError = ""

    def onDocumentRestored(self, obj):
        self._add_properties(obj)

    def dumps(self):
        return {"version": 1}

    def loads(self, _state):
        return


class ViewProviderOffsetCircleLayout:
    """View provider that reopens the editor on double-click."""

    def __init__(self, vobj=None):
        if vobj is not None:
            vobj.Proxy = self

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def getIcon(self):
        from WovenBasketWB.icons import WORKBENCH_ICON

        return WORKBENCH_ICON

    def doubleClicked(self, vobj):
        try:
            from WovenBasketWB.task_panel import show_editor

            show_editor(vobj.Object, is_new=False)
            return True
        except Exception as exc:
            App.Console.PrintError(f"WovenBasketWB: could not open editor: {exc}\n")
            return False

    def claimChildren(self):
        try:
            return [self.Object.SourceSketch] if self.Object.SourceSketch else []
        except Exception:
            return []

    def dumps(self):
        return {"version": 1}

    def loads(self, _state):
        return


def create_offset_circle_layout(doc=None, source_sketch=None, name="OffsetCircleLayout"):
    """Create a new Part::FeaturePython object and attach proxies."""

    doc = doc or App.ActiveDocument
    if doc is None:
        raise RuntimeError("No active FreeCAD document.")

    obj = doc.addObject("Part::FeaturePython", name)
    OffsetCircleLayoutProxy(obj)
    if source_sketch is not None:
        obj.SourceSketch = source_sketch

    if App.GuiUp:
        try:
            ViewProviderOffsetCircleLayout(obj.ViewObject)
        except Exception as exc:
            App.Console.PrintWarning(f"WovenBasketWB: view provider was not attached: {exc}\n")
    return obj


def ensure_proxy(obj):
    """Restore the Python proxy on objects loaded from documents."""

    if getattr(obj, "Proxy", None) is None or not isinstance(obj.Proxy, OffsetCircleLayoutProxy):
        OffsetCircleLayoutProxy(obj)
    if App.GuiUp and hasattr(obj, "ViewObject"):
        try:
            if getattr(obj.ViewObject, "Proxy", None) is None:
                ViewProviderOffsetCircleLayout(obj.ViewObject)
        except Exception:
            pass
    return obj


def _add_property(obj, prop_type, name, group, doc, read_only=False):
    created = name not in obj.PropertiesList
    if name not in obj.PropertiesList:
        obj.addProperty(prop_type, name, group, doc)
    if read_only:
        try:
            obj.setEditorMode(name, 1)
        except Exception:
            pass
    return created


def _set_default(obj, name, value, created):
    if created:
        setattr(obj, name, value)


def _quantity_value(value):
    try:
        return float(value.Value)
    except Exception:
        return float(value)
