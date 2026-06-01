"""Task panel editor for HandleLayout objects."""

import FreeCAD as App
import FreeCADGui as Gui

try:
    from PySide import QtCore, QtGui

    QtWidgets = QtGui
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

from WovenBasketWB.handle_layout import PROPERTY_NAMES, ensure_handle_proxy
from WovenBasketWB.task_panel import (
    PREVIEW_DEBOUNCE_MS,
    NoWheelDoubleSpinBox,
    _connect_changed,
    _double_spin,
    _quantity_value,
)


class HandleLayoutTaskPanel:
    """Live editor with cancel snapshots for handle layout objects."""

    def __init__(self, obj, is_new=False):
        self.obj = ensure_handle_proxy(obj)
        self.doc = obj.Document
        self.is_new = bool(is_new)
        self._updating = False
        self._closed = False
        self._snapshot = self._take_snapshot()
        self._sketches = []

        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle("Handle Layout")
        self.form.destroyed.connect(self._form_destroyed)
        self._timer = QtCore.QTimer(self.form)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._apply_from_ui)
        self._build_ui()
        self._load_sketches()
        self._read_object()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self.form)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        layout.addLayout(form)

        self.source_combo = QtWidgets.QComboBox()
        form.addRow("Source sketch", self.source_combo)

        self.offset_spin = _double_spin(0.0, 1000000.0, 0.1, 3)
        form.addRow("Offset", self.offset_spin)

        self.flip_check = QtWidgets.QCheckBox("Flip offset direction")
        form.addRow("", self.flip_check)

        self.angle_spin = _angle_spin(-360000.0, 360000.0, 1.0, 3)
        form.addRow("Handle angle", self.angle_spin)

        self.line_offset_spin = _double_spin(-1000000.0, 1000000.0, 0.1, 3)
        form.addRow("Line offset", self.line_offset_spin)

        self.diameter_spin = _double_spin(0.001, 1000000.0, 0.1, 3)
        form.addRow("Handle circle diameter", self.diameter_spin)

        self.show_line_check = QtWidgets.QCheckBox("Show handle line")
        self.show_circles_check = QtWidgets.QCheckBox("Show circles")
        self.show_centers_check = QtWidgets.QCheckBox("Show circle centers")
        self.show_com_check = QtWidgets.QCheckBox("Show center of mass")
        self.show_offset_check = QtWidgets.QCheckBox("Show offset path")
        self.live_preview_check = QtWidgets.QCheckBox("Live preview")
        self.live_preview_check.setChecked(True)
        layout.addWidget(self.show_line_check)
        layout.addWidget(self.show_circles_check)
        layout.addWidget(self.show_centers_check)
        layout.addWidget(self.show_com_check)
        layout.addWidget(self.show_offset_check)
        layout.addWidget(self.live_preview_check)

        self.info_label = QtWidgets.QLabel()
        self.info_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        layout.addWidget(self.info_label)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        palette = self.error_label.palette()
        palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor(180, 40, 40))
        self.error_label.setPalette(palette)
        layout.addWidget(self.error_label)

        for widget in (
            self.source_combo,
            self.offset_spin,
            self.flip_check,
            self.angle_spin,
            self.line_offset_spin,
            self.diameter_spin,
            self.show_line_check,
            self.show_circles_check,
            self.show_centers_check,
            self.show_com_check,
            self.show_offset_check,
        ):
            _connect_changed(widget, self._schedule_preview)

    def _load_sketches(self):
        self._sketches = []
        self.source_combo.clear()
        if self.doc is None:
            return

        for candidate in self.doc.Objects:
            try:
                is_sketch = candidate.isDerivedFrom("Sketcher::SketchObject")
            except Exception:
                is_sketch = getattr(candidate, "TypeId", "") == "Sketcher::SketchObject"
            if is_sketch:
                self._sketches.append(candidate)
                self.source_combo.addItem(candidate.Label)

        if not self._sketches:
            self.source_combo.addItem("No sketches in active document")
            self.source_combo.setEnabled(False)

    def _read_object(self):
        self._updating = True
        try:
            source = getattr(self.obj, "SourceSketch", None)
            if source in self._sketches:
                self.source_combo.setCurrentIndex(self._sketches.index(source))
            elif self._sketches and source is None:
                self.source_combo.setCurrentIndex(0)
                self.obj.SourceSketch = self._sketches[0]

            self.offset_spin.setValue(_quantity_value(self.obj.Offset))
            self.flip_check.setChecked(bool(self.obj.Flip))
            self.angle_spin.setValue(_quantity_value(self.obj.HandleAngle))
            self.line_offset_spin.setValue(_quantity_value(self.obj.LineOffset))
            self.diameter_spin.setValue(max(0.001, _quantity_value(self.obj.HandleCircleDiameter)))
            self.show_line_check.setChecked(bool(self.obj.ShowHandleLine))
            self.show_circles_check.setChecked(bool(getattr(self.obj, "ShowCircles", True)))
            self.show_centers_check.setChecked(bool(getattr(self.obj, "ShowCircleCenters", True)))
            self.show_com_check.setChecked(bool(self.obj.ShowCenterOfMass))
            self.show_offset_check.setChecked(bool(self.obj.ShowOffsetPath))
        finally:
            self._updating = False

        self._apply_from_ui()

    def _schedule_preview(self, *_args):
        if self._closed or self._updating:
            return
        if self.live_preview_check.isChecked() and self._timer is not None:
            self._timer.start(PREVIEW_DEBOUNCE_MS)

    def _apply_from_ui(self, *_args):
        if self._closed or self._updating:
            return

        self._updating = True
        try:
            index = self.source_combo.currentIndex()
            self.obj.SourceSketch = self._sketches[index] if 0 <= index < len(self._sketches) else None
            self.obj.Offset = self.offset_spin.value()
            self.obj.Flip = self.flip_check.isChecked()
            self.obj.HandleAngle = self.angle_spin.value()
            self.obj.LineOffset = self.line_offset_spin.value()
            self.obj.HandleCircleDiameter = self.diameter_spin.value()
            self.obj.ShowHandleLine = self.show_line_check.isChecked()
            self.obj.ShowCircles = self.show_circles_check.isChecked()
            self.obj.ShowCircleCenters = self.show_centers_check.isChecked()
            self.obj.ShowCenterOfMass = self.show_com_check.isChecked()
            self.obj.ShowOffsetPath = self.show_offset_check.isChecked()
        finally:
            self._updating = False

        self.doc.recompute()
        self._update_status()

    def _update_status(self):
        error = getattr(self.obj, "LastError", "")
        self.error_label.setText(error)
        length = _quantity_value(getattr(self.obj, "OffsetPathLength", 0.0))
        area = _quantity_value(getattr(self.obj, "SourceArea", 0.0))
        center = getattr(self.obj, "SourceCenterOfMass", App.Vector())
        point_a = getattr(self.obj, "HandlePointA", App.Vector())
        point_b = getattr(self.obj, "HandlePointB", App.Vector())
        distance_a = _quantity_value(getattr(self.obj, "HandlePathDistanceA", 0.0))
        distance_b = _quantity_value(getattr(self.obj, "HandlePathDistanceB", 0.0))
        self.info_label.setText(
            "Offset path length: {:.3f}\nSource area: {:.3f}\nCenter of mass: {:.3f}, {:.3f}, {:.3f}\nHandle A: {:.3f}, {:.3f}, {:.3f} at {:.3f}\nHandle B: {:.3f}, {:.3f}, {:.3f} at {:.3f}".format(
                length,
                area,
                float(center.x),
                float(center.y),
                float(center.z),
                float(point_a.x),
                float(point_a.y),
                float(point_a.z),
                distance_a,
                float(point_b.x),
                float(point_b.y),
                float(point_b.z),
                distance_b,
            )
        )

    def accept(self):
        self._stop_timer()
        self._apply_from_ui()
        if getattr(self.obj, "LastError", ""):
            return False
        self._closed = True
        return True

    def reject(self):
        self._stop_timer()
        if self.is_new and self.obj.Document is not None:
            name = self.obj.Name
            self.doc.removeObject(name)
        else:
            self._restore_snapshot()
            self.doc.recompute()
        self._closed = True
        return True

    def _form_destroyed(self, *_args):
        self._closed = True
        self._stop_timer()

    def _stop_timer(self):
        try:
            if self._timer is not None and self._timer.isActive():
                self._timer.stop()
        except RuntimeError:
            pass

    def _take_snapshot(self):
        snapshot = {}
        for name in PROPERTY_NAMES:
            try:
                snapshot[name] = getattr(self.obj, name)
            except Exception:
                pass
        return snapshot

    def _restore_snapshot(self):
        for name, value in self._snapshot.items():
            try:
                setattr(self.obj, name, value)
            except Exception:
                pass


def show_handle_editor(obj, is_new=False):
    """Open the task panel editor for a HandleLayout object."""

    Gui.Control.showDialog(HandleLayoutTaskPanel(obj, is_new=is_new))


def _angle_spin(minimum, maximum, step, decimals):
    spin = NoWheelDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setSingleStep(step)
    spin.setDecimals(decimals)
    spin.setSuffix(" deg")
    spin.setKeyboardTracking(False)
    return spin
