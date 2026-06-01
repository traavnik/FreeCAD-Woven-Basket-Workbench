"""Parametric SpokeLayout FeaturePython object."""

import FreeCAD as App

from WovenBasketWB.geometry import LayoutGeometryError, build_spoke_shape, empty_shape


PROPERTY_NAMES = [
    "HandleLayout",
    "SpokeOffset",
    "SpokeFlip",
    "SpokeCircleDiameter",
    "MinimumPerimeterDistance",
    "HandleClearance",
    "SpokeParity",
    "ShowCircles",
    "ShowHalfPaths",
    "ShowCircleCenters",
]


class SpokeLayoutProxy:
    """Proxy for the Part::FeaturePython spoke layout object."""

    Type = "WovenBasketWB::SpokeLayout"

    def __init__(self, obj=None):
        if obj is not None:
            self.attach_to_object(obj)

    def attach_to_object(self, obj):
        obj.Proxy = self
        self._add_properties(obj)

    def _add_properties(self, obj):
        created = {}
        created["HandleLayout"] = _add_property(
            obj,
            "App::PropertyLinkGlobal",
            "HandleLayout",
            "Layout",
            "HandleLayout object used to split the offset path.",
        )
        created["SpokeOffset"] = _add_property(
            obj,
            "App::PropertyLength",
            "SpokeOffset",
            "Layout",
            "Non-negative offset for the spoke circle path. Use Flip to reverse direction.",
        )
        created["SpokeFlip"] = _add_property(
            obj,
            "App::PropertyBool",
            "SpokeFlip",
            "Layout",
            "Flip the spoke offset direction.",
        )
        created["SpokeCircleDiameter"] = _add_property(
            obj,
            "App::PropertyLength",
            "SpokeCircleDiameter",
            "Layout",
            "Diameter of each generated spoke circle.",
        )
        created["MinimumPerimeterDistance"] = _add_property(
            obj,
            "App::PropertyLength",
            "MinimumPerimeterDistance",
            "Layout",
            "Minimum gap between generated circle perimeters.",
        )
        created["HandleClearance"] = _add_property(
            obj,
            "App::PropertyLength",
            "HandleClearance",
            "Layout",
            "Signed extra perimeter gap between handle circles and adjacent spoke circles.",
        )
        created["SpokeParity"] = _add_property(
            obj,
            "App::PropertyEnumeration",
            "SpokeParity",
            "Layout",
            "Required odd/even parity of generated spoke circles.",
        )
        created["ShowHalfPaths"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowHalfPaths",
            "Display",
            "Show dotted reference curves for the two split offset-path halves.",
        )
        created["ShowCircles"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCircles",
            "Display",
            "Show generated spoke circle outlines.",
        )
        created["ShowCircleCenters"] = _add_property(
            obj,
            "App::PropertyBool",
            "ShowCircleCenters",
            "Display",
            "Show small cross markers at spoke circle centers.",
        )
        _add_property(
            obj,
            "App::PropertyInteger",
            "HalfACount",
            "Results",
            "Computed spoke count on the first split half.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyInteger",
            "HalfBCount",
            "Results",
            "Computed spoke count on the second split half.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyInteger",
            "TotalSpokeCount",
            "Results",
            "Computed total generated spoke count.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "HalfALength",
            "Results",
            "Computed length of the first split offset-path half.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "HalfBLength",
            "Results",
            "Computed length of the second split offset-path half.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "HalfASpokePerimeterDistance",
            "Results",
            "Actual adjacent spoke-to-spoke perimeter gap on the first split half.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyLength",
            "HalfBSpokePerimeterDistance",
            "Results",
            "Actual adjacent spoke-to-spoke perimeter gap on the second split half.",
            read_only=True,
        )
        _add_property(
            obj,
            "App::PropertyString",
            "LastError",
            "Results",
            "Last spoke layout build error, if any.",
            read_only=True,
        )

        if created["SpokeParity"]:
            obj.SpokeParity = ["Odd", "Even"]

        _set_default(obj, "SpokeOffset", _linked_handle_offset(obj), created["SpokeOffset"])
        _set_default(obj, "SpokeFlip", _linked_handle_flip(obj), created["SpokeFlip"])
        _set_default(obj, "SpokeCircleDiameter", 5.0, created["SpokeCircleDiameter"])
        _set_default(obj, "MinimumPerimeterDistance", 5.0, created["MinimumPerimeterDistance"])
        _set_default(obj, "HandleClearance", 0.0, created["HandleClearance"])
        _set_default(obj, "SpokeParity", "Odd", created["SpokeParity"])
        _set_default(obj, "ShowCircles", True, created["ShowCircles"])
        _set_default(obj, "ShowHalfPaths", True, created["ShowHalfPaths"])
        _set_default(obj, "ShowCircleCenters", True, created["ShowCircleCenters"])

    def execute(self, obj):
        self._add_properties(obj)
        try:
            result = build_spoke_shape(
                obj.HandleLayout,
                _quantity_value(obj.SpokeOffset),
                bool(obj.SpokeFlip),
                _quantity_value(obj.SpokeCircleDiameter),
                _quantity_value(obj.MinimumPerimeterDistance),
                _quantity_value(obj.HandleClearance),
                str(obj.SpokeParity),
                bool(obj.ShowHalfPaths),
                bool(obj.ShowCircleCenters),
                bool(obj.ShowCircles),
            )
        except LayoutGeometryError as exc:
            obj.Shape = empty_shape()
            _clear_results(obj)
            obj.LastError = str(exc)
            App.Console.PrintWarning(f"WovenBasketWB: {exc}\n")
            return
        except Exception as exc:
            obj.Shape = empty_shape()
            _clear_results(obj)
            obj.LastError = f"Unexpected error: {exc}"
            App.Console.PrintError(f"WovenBasketWB: unexpected spoke layout error: {exc}\n")
            return

        obj.Shape = result["shape"]
        obj.HalfACount = result["half_a_count"]
        obj.HalfBCount = result["half_b_count"]
        obj.TotalSpokeCount = result["total_spoke_count"]
        obj.HalfALength = result["half_a_length"]
        obj.HalfBLength = result["half_b_length"]
        obj.HalfASpokePerimeterDistance = result["half_a_perimeter_distance"]
        obj.HalfBSpokePerimeterDistance = result["half_b_perimeter_distance"]
        obj.LastError = ""

    def onDocumentRestored(self, obj):
        self._add_properties(obj)

    def dumps(self):
        return {"version": 1}

    def loads(self, _state):
        return


class ViewProviderSpokeLayout:
    """View provider that reopens the spokes editor on double-click."""

    def __init__(self, vobj=None):
        if vobj is not None:
            vobj.Proxy = self

    def attach(self, vobj):
        self.ViewObject = vobj
        self.Object = vobj.Object

    def getIcon(self):
        from WovenBasketWB.icons import SPOKE_LAYOUT_ICON

        return SPOKE_LAYOUT_ICON

    def doubleClicked(self, vobj):
        try:
            from WovenBasketWB.spoke_task_panel import show_spoke_editor

            show_spoke_editor(vobj.Object, is_new=False)
            return True
        except Exception as exc:
            App.Console.PrintError(f"WovenBasketWB: could not open spokes editor: {exc}\n")
            return False

    def claimChildren(self):
        try:
            return [self.Object.HandleLayout] if self.Object.HandleLayout else []
        except Exception:
            return []

    def dumps(self):
        return {"version": 1}

    def loads(self, _state):
        return


def create_spoke_layout(doc=None, handle_layout=None, name="SpokeLayout"):
    """Create a new Part::FeaturePython spoke object and attach proxies."""

    doc = doc or App.ActiveDocument
    if doc is None:
        raise RuntimeError("No active FreeCAD document.")

    obj = doc.addObject("Part::FeaturePython", name)
    SpokeLayoutProxy(obj)
    if handle_layout is not None:
        obj.HandleLayout = handle_layout
        obj.SpokeOffset = _handle_offset(handle_layout)
        obj.SpokeFlip = bool(getattr(handle_layout, "Flip", False))

    if App.GuiUp:
        try:
            ViewProviderSpokeLayout(obj.ViewObject)
        except Exception as exc:
            App.Console.PrintWarning(f"WovenBasketWB: spoke view provider was not attached: {exc}\n")
    return obj


def ensure_spoke_proxy(obj):
    """Restore the Python proxy on spoke objects loaded from documents."""

    if getattr(obj, "Proxy", None) is None or not isinstance(obj.Proxy, SpokeLayoutProxy):
        SpokeLayoutProxy(obj)
    if App.GuiUp and hasattr(obj, "ViewObject"):
        try:
            if getattr(obj.ViewObject, "Proxy", None) is None:
                ViewProviderSpokeLayout(obj.ViewObject)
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


def _clear_results(obj):
    obj.HalfACount = 0
    obj.HalfBCount = 0
    obj.TotalSpokeCount = 0
    obj.HalfALength = 0.0
    obj.HalfBLength = 0.0
    obj.HalfASpokePerimeterDistance = 0.0
    obj.HalfBSpokePerimeterDistance = 0.0


def _linked_handle_offset(obj):
    return _handle_offset(getattr(obj, "HandleLayout", None))


def _linked_handle_flip(obj):
    handle_layout = getattr(obj, "HandleLayout", None)
    return bool(getattr(handle_layout, "Flip", False)) if handle_layout is not None else False


def _handle_offset(handle_layout):
    if handle_layout is None:
        return 0.0
    return _quantity_value(getattr(handle_layout, "Offset", 0.0))
