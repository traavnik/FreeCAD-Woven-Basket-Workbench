"""Parametric HandleLayout FeaturePython object."""

import FreeCAD as App

from WovenBasketWB.geometry import LayoutGeometryError, build_handle_shape, empty_shape


PROPERTY_NAMES = [
    "SourceSketch",
    "Offset",
    "Flip",
    "HandleAngle",
    "LineOffset",
    "HandleCircleDiameter",
    "ShowHandleLine",
    "ShowCircles",
    "ShowCircleCenters",
    "ShowCenterOfMass",
    "ShowOffsetPath",
]


class HandleLayoutProxy:
    """Proxy for the Part::FeaturePython handle layout object."""

    Type = "WovenBasketWB::HandleLayout"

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
        created["HandleAngle"] = _add_property(
            obj,
            "App::PropertyFloat",
            "HandleAngle",
            "Layout",
            "Handle line angle in degrees from the source sketch local X axis.",
        )
        created["LineOffset"] = _add_property(
            obj,
            "App::PropertyLength",
            "LineOffset",
            "Layout",
            "Signed perpendicular distance from source center of mass to the handle line.",
        )
        created["HandleCircleDiameter"] = _add_property(
            obj,
            "App::PropertyLength",
            "HandleCircleDiameter",
            "Layout",
            "Diameter of each generated handle circle.",
        )
        created["ShowHandleLine"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowHandleLine",
            "Display",
            "Show the handle line segment between the chosen intersections.",
        )
        created["ShowCircles"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCircles",
            "Display",
            "Show handle circle outlines.",
        )
        created["ShowCircleCenters"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCircleCenters",
            "Display",
            "Show small x markers at handle circle centers.",
        )
        created["ShowCenterOfMass"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCenterOfMass",
            "Display",
            "Show the source face center of mass marker.",
        )
        created["ShowOffsetPath"] = _add_property(
            obj, "App::PropertyBool", "ShowOffsetPath", "Display", "Show the dotted offset path."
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
            "App::PropertyVector",
            "HandlePointA",
            "Results",
            "First chosen handle intersection point.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyVector",
            "HandlePointB",
            "Results",
            "Second chosen handle intersection point.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "HandlePathDistanceA",
            "Results",
            "Arc-length position of HandlePointA on the handle offset path.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "HandlePathDistanceB",
            "Results",
            "Arc-length position of HandlePointB on the handle offset path.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyVector",
            "HandleDirection",
            "Results",
            "Unit direction vector of the handle line.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyVector",
            "HandleLineOrigin",
            "Results",
            "Point on the computed handle line after applying LineOffset.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyVector",
            "HandleNormal",
            "Results",
            "Unit sketch-plane normal vector used by positive LineOffset.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyString",
            "LastError",
            "Results",
            "Last handle layout build error, if any.",
            read_only=True,
        )

        _set_default(obj, "Offset", 0.0, created["Offset"])
        _set_default(obj, "Flip", False, created["Flip"])
        _set_default(obj, "HandleAngle", 0.0, created["HandleAngle"])
        _set_default(obj, "LineOffset", 0.0, created["LineOffset"])
        _set_default(obj, "HandleCircleDiameter", 5.0, created["HandleCircleDiameter"])
        _set_default(obj, "ShowHandleLine", True, created["ShowHandleLine"])
        _set_default(obj, "ShowCircles", True, created["ShowCircles"])
        _set_default(obj, "ShowCircleCenters", True, created["ShowCircleCenters"])
        _set_default(obj, "ShowCenterOfMass", True, created["ShowCenterOfMass"])
        _set_default(obj, "ShowOffsetPath", True, created["ShowOffsetPath"])

    def execute(self, obj):
        try:
            result = build_handle_shape(
                obj.SourceSketch,
                _quantity_value(obj.Offset),
                bool(obj.Flip),
                _quantity_value(obj.HandleAngle),
                _quantity_value(obj.LineOffset),
                _quantity_value(obj.HandleCircleDiameter),
                bool(obj.ShowHandleLine),
                bool(obj.ShowCenterOfMass),
                bool(obj.ShowOffsetPath),
                bool(obj.ShowCircleCenters),
                bool(obj.ShowCircles),
            )
        except LayoutGeometryError as exc:
            obj.Shape = empty_shape()
            obj.LastError = str(exc)
            App.Console.PrintWarning(f"WovenBasketWB: {exc}\n")
            return
        except Exception as exc:
            obj.Shape = empty_shape()
            obj.LastError = f"Unexpected error: {exc}"
            App.Console.PrintError(f"WovenBasketWB: unexpected handle layout error: {exc}\n")
            return

        obj.Shape = result["shape"]
        obj.OffsetPathLength = result["offset_length"]
        obj.SourceArea = result["source_area"]
        obj.SourceCenterOfMass = result["center_of_mass"]
        obj.HandlePointA = result["handle_point_a"]
        obj.HandlePointB = result["handle_point_b"]
        obj.HandlePathDistanceA = result["handle_path_distance_a"]
        obj.HandlePathDistanceB = result["handle_path_distance_b"]
        obj.HandleDirection = result["handle_direction"]
        obj.HandleLineOrigin = result["handle_line_origin"]
        obj.HandleNormal = result["handle_normal"]
        obj.LastError = ""

    def onDocumentRestored(self, obj):
        self._add_properties(obj)

    def dumps(self):
        return {"version": 1}

    def loads(self, _state):
        return


class ViewProviderHandleLayout:
    """View provider that reopens the handle editor on double-click."""

    def __init__(self, vobj=None):
        if vobj is not None:
            vobj.Proxy = self

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def getIcon(self):
        from WovenBasketWB.icons import HANDLE_LAYOUT_ICON

        return HANDLE_LAYOUT_ICON

    def doubleClicked(self, vobj):
        try:
            from WovenBasketWB.handle_task_panel import show_handle_editor

            show_handle_editor(vobj.Object, is_new=False)
            return True
        except Exception as exc:
            App.Console.PrintError(f"WovenBasketWB: could not open handle editor: {exc}\n")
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


def create_handle_layout(doc=None, source_sketch=None, name="HandleLayout"):
    """Create a new Part::FeaturePython handle object and attach proxies."""

    doc = doc or App.ActiveDocument
    if doc is None:
        raise RuntimeError("No active FreeCAD document.")

    obj = doc.addObject("Part::FeaturePython", name)
    HandleLayoutProxy(obj)
    if source_sketch is not None:
        obj.SourceSketch = source_sketch

    if App.GuiUp:
        try:
            ViewProviderHandleLayout(obj.ViewObject)
        except Exception as exc:
            App.Console.PrintWarning(f"WovenBasketWB: handle view provider was not attached: {exc}\n")
    return obj


def ensure_handle_proxy(obj):
    """Restore the Python proxy on handle objects loaded from documents."""

    if getattr(obj, "Proxy", None) is None or not isinstance(obj.Proxy, HandleLayoutProxy):
        HandleLayoutProxy(obj)
    if App.GuiUp and hasattr(obj, "ViewObject"):
        try:
            if getattr(obj.ViewObject, "Proxy", None) is None:
                ViewProviderHandleLayout(obj.ViewObject)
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
