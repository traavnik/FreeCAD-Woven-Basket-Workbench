"""Task panel editor for SpokeLayout objects."""

import FreeCADGui as Gui

try:
    from PySide import QtCore, QtGui

    QtWidgets = QtGui
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

from WovenBasketWB.spoke_layout import PROPERTY_NAMES, ensure_spoke_proxy
from WovenBasketWB.task_panel import PREVIEW_DEBOUNCE_MS, _connect_changed, _double_spin, _quantity_value


class SpokeLayoutTaskPanel:
    """Live editor with cancel snapshots for spoke layout objects."""

    def __init__(self, obj, is_new=False):
        self.obj = ensure_spoke_proxy(obj)
        self.doc = obj.Document
        self.is_new = bool(is_new)
        self._updating = False
        self._closed = False
        self._snapshot = self._take_snapshot()
        self._handles = []

        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle("Spoke Layout")
        self.form.destroyed.connect(self._form_destroyed)
        self._timer = QtCore.QTimer(self.form)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._apply_from_ui)
        self._build_ui()
        self._load_handles()
        self._read_object()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self.form)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        layout.addLayout(form)

        self.handle_combo = QtWidgets.QComboBox()
        form.addRow("Handle layout", self.handle_combo)

        self.spoke_offset_spin = _double_spin(0.0, 1000000.0, 0.1, 3)
        form.addRow("Spoke offset", self.spoke_offset_spin)

        self.spoke_flip_check = QtWidgets.QCheckBox("Flip spoke offset direction")
        form.addRow("", self.spoke_flip_check)

        self.diameter_spin = _double_spin(0.001, 1000000.0, 0.1, 3)
        form.addRow("Spoke circle diameter", self.diameter_spin)

        self.min_distance_spin = _double_spin(0.0, 1000000.0, 0.1, 3)
        form.addRow("Minimum perimeter distance", self.min_distance_spin)

        self.handle_clearance_spin = _double_spin(-1000000.0, 1000000.0, 0.1, 3)
        form.addRow("Handle clearance", self.handle_clearance_spin)

        self.parity_combo = QtWidgets.QComboBox()
        self.parity_combo.addItems(["Odd", "Even"])
        form.addRow("Spoke parity", self.parity_combo)

        self.show_circles_check = QtWidgets.QCheckBox("Show circles")
        self.show_paths_check = QtWidgets.QCheckBox("Show half paths")
        self.show_centers_check = QtWidgets.QCheckBox("Show circle centers")
        self.live_preview_check = QtWidgets.QCheckBox("Live preview")
        self.live_preview_check.setChecked(True)
        layout.addWidget(self.show_circles_check)
        layout.addWidget(self.show_paths_check)
        layout.addWidget(self.show_centers_check)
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
            self.handle_combo,
            self.spoke_offset_spin,
            self.spoke_flip_check,
            self.diameter_spin,
            self.min_distance_spin,
            self.handle_clearance_spin,
            self.parity_combo,
            self.show_circles_check,
            self.show_paths_check,
            self.show_centers_check,
        ):
            _connect_changed(widget, self._schedule_preview)

        self._set_tab_order()

    def _load_handles(self):
        self._handles = []
        self.handle_combo.clear()
        if self.doc is None:
            return

        for candidate in self.doc.Objects:
            proxy_type = getattr(getattr(candidate, "Proxy", None), "Type", "")
            if proxy_type == "WovenBasketWB::HandleLayout":
                self._handles.append(candidate)
                self.handle_combo.addItem(candidate.Label)

        if not self._handles:
            self.handle_combo.addItem("No HandleLayout objects in active document")
            self.handle_combo.setEnabled(False)

    def _set_tab_order(self):
        widgets = [
            self.handle_combo,
            self.spoke_offset_spin,
            self.spoke_flip_check,
            self.diameter_spin,
            self.min_distance_spin,
            self.handle_clearance_spin,
            self.parity_combo,
            self.show_circles_check,
            self.show_paths_check,
            self.show_centers_check,
            self.live_preview_check,
        ]
        for first, second in zip(widgets, widgets[1:]):
            self.form.setTabOrder(first, second)

    def _read_object(self):
        self._updating = True
        try:
            handle = getattr(self.obj, "HandleLayout", None)
            if handle in self._handles:
                self.handle_combo.setCurrentIndex(self._handles.index(handle))
            elif self._handles and handle is None:
                self.handle_combo.setCurrentIndex(0)
                self.obj.HandleLayout = self._handles[0]
                if self.is_new:
                    self.obj.SpokeOffset = _handle_offset(self.obj.HandleLayout)
                    self.obj.SpokeFlip = bool(getattr(self.obj.HandleLayout, "Flip", False))

            self.spoke_offset_spin.setValue(_quantity_value(self.obj.SpokeOffset))
            self.spoke_flip_check.setChecked(bool(getattr(self.obj, "SpokeFlip", False)))
            self.diameter_spin.setValue(max(0.001, _quantity_value(self.obj.SpokeCircleDiameter)))
            self.min_distance_spin.setValue(max(0.0, _quantity_value(self.obj.MinimumPerimeterDistance)))
            self.handle_clearance_spin.setValue(_quantity_value(self.obj.HandleClearance))
            parity = str(getattr(self.obj, "SpokeParity", "Odd"))
            self.parity_combo.setCurrentIndex(1 if parity == "Even" else 0)
            self.show_circles_check.setChecked(bool(getattr(self.obj, "ShowCircles", True)))
            self.show_paths_check.setChecked(bool(self.obj.ShowHalfPaths))
            self.show_centers_check.setChecked(bool(self.obj.ShowCircleCenters))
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
            index = self.handle_combo.currentIndex()
            self.obj.HandleLayout = self._handles[index] if 0 <= index < len(self._handles) else None
            self.obj.SpokeOffset = self.spoke_offset_spin.value()
            self.obj.SpokeFlip = self.spoke_flip_check.isChecked()
            self.obj.SpokeCircleDiameter = self.diameter_spin.value()
            self.obj.MinimumPerimeterDistance = self.min_distance_spin.value()
            self.obj.HandleClearance = self.handle_clearance_spin.value()
            self.obj.SpokeParity = self.parity_combo.currentText()
            self.obj.ShowCircles = self.show_circles_check.isChecked()
            self.obj.ShowHalfPaths = self.show_paths_check.isChecked()
            self.obj.ShowCircleCenters = self.show_centers_check.isChecked()
        finally:
            self._updating = False

        self.doc.recompute()
        self._update_status()

    def _update_status(self):
        self.error_label.setText(getattr(self.obj, "LastError", ""))
        half_a_count = int(getattr(self.obj, "HalfACount", 0))
        half_b_count = int(getattr(self.obj, "HalfBCount", 0))
        self.info_label.setText(
            "Half A count: {}\nHalf B count: {}\nTotal spokes: {}\nHalf A length: {:.3f}\nHalf B length: {:.3f}\nHalf A spoke perimeter distance: {}\nHalf B spoke perimeter distance: {}".format(
                half_a_count,
                half_b_count,
                int(getattr(self.obj, "TotalSpokeCount", 0)),
                _quantity_value(getattr(self.obj, "HalfALength", 0.0)),
                _quantity_value(getattr(self.obj, "HalfBLength", 0.0)),
                _perimeter_distance_text(
                    getattr(self.obj, "HalfASpokePerimeterDistance", 0.0), half_a_count
                ),
                _perimeter_distance_text(
                    getattr(self.obj, "HalfBSpokePerimeterDistance", 0.0), half_b_count
                ),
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
            self.doc.removeObject(self.obj.Name)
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


def show_spoke_editor(obj, is_new=False):
    """Open the task panel editor for a SpokeLayout object."""

    Gui.Control.showDialog(SpokeLayoutTaskPanel(obj, is_new=is_new))


def _handle_offset(handle_layout):
    if handle_layout is None:
        return 0.0
    return _quantity_value(getattr(handle_layout, "Offset", 0.0))


def _perimeter_distance_text(value, count):
    if int(count) < 2:
        return "n/a"
    return "{:.3f} mm".format(_quantity_value(value))
