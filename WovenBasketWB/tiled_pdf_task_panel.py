"""Task panel for tiled PDF export."""

import os

import FreeCAD as App
import FreeCADGui as Gui
import Part

try:
    from PySide import QtCore, QtGui

    QtWidgets = QtGui
except ImportError:
    from PySide2 import QtCore, QtWidgets
    from PySide2 import QtGui

from WovenBasketWB.task_panel import NoWheelDoubleSpinBox, _connect_changed
from WovenBasketWB.tiled_pdf_export import PAPER_SIZES_MM, TiledPdfExportError, export_tiled_pdf


class TiledPdfExportTaskPanel:
    """Non-persistent export panel for selected layout/sketch geometry."""

    def __init__(self, objects):
        self.objects = list(objects or [])
        self._closed = False
        self._exported = False
        self._preview_page_object = None
        self._preview_page_name = None
        self._preview_margin_object = None
        self._preview_margin_name = None

        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle("Export Tiled PDF")
        self.form.destroyed.connect(self._form_destroyed)
        self._build_ui()
        self._update_summary()
        self._update_estimate()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self.form)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        self.summary_label = QtWidgets.QLabel()
        self.summary_label.setWordWrap(True)
        self.summary_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        layout.addWidget(self.summary_label)

        form = QtWidgets.QFormLayout()
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        layout.addLayout(form)

        self.paper_combo = QtWidgets.QComboBox()
        self.paper_combo.addItems(list(PAPER_SIZES_MM.keys()))
        form.addRow("Paper", self.paper_combo)

        self.orientation_combo = QtWidgets.QComboBox()
        self.orientation_combo.addItems(["Portrait", "Landscape"])
        form.addRow("Orientation", self.orientation_combo)

        self.margin_left_spin = _double_spin(0.0, 1000.0, 1.0, 2)
        self.margin_right_spin = _double_spin(0.0, 1000.0, 1.0, 2)
        self.margin_top_spin = _double_spin(0.0, 1000.0, 1.0, 2)
        self.margin_bottom_spin = _double_spin(0.0, 1000.0, 1.0, 2)
        for spin in (
            self.margin_left_spin,
            self.margin_right_spin,
            self.margin_top_spin,
            self.margin_bottom_spin,
        ):
            spin.setValue(10.0)
        form.addRow("Left margin", self.margin_left_spin)
        form.addRow("Right margin", self.margin_right_spin)
        form.addRow("Top margin", self.margin_top_spin)
        form.addRow("Bottom margin", self.margin_bottom_spin)

        self.overlap_spin = _double_spin(0.0, 1000.0, 1.0, 2)
        self.overlap_spin.setValue(10.0)
        form.addRow("Overlap", self.overlap_spin)

        output_row = QtWidgets.QHBoxLayout()
        self.output_edit = QtWidgets.QLineEdit()
        self.output_edit.setText(self._default_output_path())
        browse_button = QtWidgets.QPushButton("Browse...")
        browse_button.clicked.connect(self._browse_output)
        output_row.addWidget(self.output_edit, 1)
        output_row.addWidget(browse_button)
        form.addRow("Output PDF", output_row)

        self.estimate_label = QtWidgets.QLabel()
        self.estimate_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        layout.addWidget(self.estimate_label)

        self.error_label = QtWidgets.QLabel()
        self.error_label.setWordWrap(True)
        palette = self.error_label.palette()
        palette.setColor(QtGui.QPalette.WindowText, QtGui.QColor(180, 40, 40))
        self.error_label.setPalette(palette)
        layout.addWidget(self.error_label)

        self.preview_check = QtWidgets.QCheckBox("Show page preview in document")
        self.preview_check.setChecked(True)
        layout.addWidget(self.preview_check)

        export_button = QtWidgets.QPushButton("Export PDF")
        export_button.clicked.connect(self._export_and_close)
        layout.addWidget(export_button)

        for widget in (
            self.paper_combo,
            self.orientation_combo,
            self.margin_left_spin,
            self.margin_right_spin,
            self.margin_top_spin,
            self.margin_bottom_spin,
            self.overlap_spin,
            self.preview_check,
        ):
            _connect_changed(widget, self._update_estimate)

    def _update_summary(self):
        if not self.objects:
            self.summary_label.setText("No selected WovenBasketWB layout objects or Sketcher sketches.")
            return

        names = [getattr(obj, "Label", getattr(obj, "Name", "Unnamed")) for obj in self.objects]
        self.summary_label.setText(
            "Exporting {} selected object(s):\n{}".format(len(names), "\n".join(names))
        )

    def _update_estimate(self, *_args):
        try:
            from WovenBasketWB.tiled_pdf_export import collect_shape_polylines, compute_tiles, paper_size_mm, polylines_bbox

            paper_width, paper_height = paper_size_mm(
                self.paper_combo.currentText(), self.orientation_combo.currentText()
            )
            margins = self._margins()
            printable_width = paper_width - margins["left"] - margins["right"]
            printable_height = paper_height - margins["top"] - margins["bottom"]
            if printable_width <= 0.0 or printable_height <= 0.0:
                self.estimate_label.setText("Margins leave no printable area.")
                self._remove_preview()
                return

            polylines = collect_shape_polylines(self.objects)
            bbox = polylines_bbox(polylines)
            tiles = compute_tiles(bbox, printable_width, printable_height, self.overlap_spin.value())
            rows = max(tile["row"] for tile in tiles) + 1
            cols = max(tile["col"] for tile in tiles) + 1
            self.estimate_label.setText(
                "Estimated pages: {} ({} rows x {} columns)\nGeometry size: {:.2f} x {:.2f} mm".format(
                    len(tiles),
                    rows,
                    cols,
                    bbox["max_x"] - bbox["min_x"],
                    bbox["max_y"] - bbox["min_y"],
                )
            )
            self.error_label.setText("")
            self._update_preview(tiles, paper_width, paper_height, margins)
        except Exception as exc:
            self.estimate_label.setText("Estimated pages: unavailable")
            self.error_label.setText(str(exc))
            self._remove_preview()

    def _browse_output(self):
        selected = QtWidgets.QFileDialog.getSaveFileName(
            self.form,
            "Export Tiled PDF",
            self.output_edit.text() or self._default_output_path(),
            "PDF Files (*.pdf)",
        )
        if isinstance(selected, tuple):
            selected = selected[0]
        if selected:
            self.output_edit.setText(selected)

    def _export_and_close(self):
        if self._export():
            try:
                Gui.Control.closeDialog()
            except Exception:
                self._closed = True

    def _export(self):
        try:
            result = export_tiled_pdf(
                self.objects,
                self.output_edit.text(),
                self.paper_combo.currentText(),
                self.orientation_combo.currentText(),
                self._margins(),
                self.overlap_spin.value(),
            )
        except TiledPdfExportError as exc:
            self.error_label.setText(str(exc))
            App.Console.PrintWarning(f"WovenBasketWB: {exc}\n")
            return False
        except Exception as exc:
            self.error_label.setText(f"Unexpected export error: {exc}")
            App.Console.PrintError(f"WovenBasketWB: unexpected tiled PDF export error: {exc}\n")
            return False

        self._exported = True
        self.error_label.setText("")
        App.Console.PrintMessage(
            "WovenBasketWB: exported tiled PDF with {} page(s) to {}\n".format(
                result["page_count"], result["path"]
            )
        )
        return True

    def _margins(self):
        return {
            "left": self.margin_left_spin.value(),
            "right": self.margin_right_spin.value(),
            "top": self.margin_top_spin.value(),
            "bottom": self.margin_bottom_spin.value(),
        }

    def _default_output_path(self):
        doc = App.ActiveDocument
        if doc is not None and getattr(doc, "FileName", ""):
            base = os.path.splitext(doc.FileName)[0]
            return base + "_tiled.pdf"
        return os.path.join(os.path.expanduser("~"), "woven_basket_tiled.pdf")

    def accept(self):
        ok = self._export()
        if ok:
            self._remove_preview()
        return ok

    def reject(self):
        self._remove_preview()
        self._closed = True
        return True

    def _form_destroyed(self, *_args):
        self._remove_preview()
        self._closed = True

    def _update_preview(self, tiles, paper_width, paper_height, margins):
        if not self.preview_check.isChecked():
            self._remove_preview()
            return

        doc = App.ActiveDocument
        if doc is None:
            return

        page_shapes = []
        margin_shapes = []
        for tile in tiles:
            page_x = tile["x_min"] - margins["left"]
            page_y = tile["y_min"] - margins["bottom"]
            page_shapes.extend(_rectangle_edges(page_x, page_y, paper_width, paper_height, 0.0))
            margin_shapes.extend(
                _rectangle_edges(
                    tile["x_min"],
                    tile["y_min"],
                    tile["width"],
                    tile["height"],
                    0.0,
                )
            )

        if not page_shapes and not margin_shapes:
            self._remove_preview()
            return

        page_preview = self._ensure_preview_object(doc, "page")
        margin_preview = self._ensure_preview_object(doc, "margin")
        _set_compound_shape(page_preview, page_shapes)
        _set_compound_shape(margin_preview, margin_shapes)

        _style_page_preview(page_preview)
        _style_margin_preview(margin_preview)
        try:
            doc.recompute()
        except Exception:
            pass

    def _ensure_preview_object(self, doc, kind):
        current = self._preview_page_object if kind == "page" else self._preview_margin_object
        if current is not None:
            try:
                if current.Document is doc:
                    return current
            except Exception:
                if kind == "page":
                    self._preview_page_object = None
                else:
                    self._preview_margin_object = None

        if kind == "page":
            obj = doc.addObject("Part::Feature", "WovenBasket_TiledPdfPagePreview")
            obj.Label = "WovenBasket Tiled PDF Page Preview"
            self._preview_page_object = obj
            self._preview_page_name = obj.Name
        else:
            obj = doc.addObject("Part::Feature", "WovenBasket_TiledPdfMarginPreview")
            obj.Label = "WovenBasket Tiled PDF Margin Preview"
            self._preview_margin_object = obj
            self._preview_margin_name = obj.Name
        return obj

    def _remove_preview(self):
        objects = [
            (self._preview_page_object, self._preview_page_name),
            (self._preview_margin_object, self._preview_margin_name),
        ]
        self._preview_page_object = None
        self._preview_page_name = None
        self._preview_margin_object = None
        self._preview_margin_name = None

        doc = App.ActiveDocument
        for obj, name in objects:
            try:
                doc = obj.Document if obj is not None else doc
            except Exception:
                pass
            if doc is None:
                continue
            try:
                if obj is not None and any(candidate.Name == obj.Name for candidate in doc.Objects):
                    doc.removeObject(obj.Name)
                elif name and any(candidate.Name == name for candidate in doc.Objects):
                    doc.removeObject(name)
            except Exception:
                pass
        try:
            if doc is not None:
                doc.recompute()
        except Exception:
            pass


def show_tiled_pdf_export_panel(objects):
    """Open the tiled PDF export panel for selected objects."""

    Gui.Control.showDialog(TiledPdfExportTaskPanel(objects))


def _double_spin(minimum, maximum, step, decimals):
    spin = NoWheelDoubleSpinBox()
    spin.setRange(minimum, maximum)
    spin.setSingleStep(step)
    spin.setDecimals(decimals)
    spin.setSuffix(" mm")
    spin.setKeyboardTracking(False)
    return spin


def _rectangle_edges(x, y, width, height, z=0.0):
    p1 = App.Vector(float(x), float(y), float(z))
    p2 = App.Vector(float(x) + float(width), float(y), float(z))
    p3 = App.Vector(float(x) + float(width), float(y) + float(height), float(z))
    p4 = App.Vector(float(x), float(y) + float(height), float(z))
    return [
        Part.makeLine(p1, p2),
        Part.makeLine(p2, p3),
        Part.makeLine(p3, p4),
        Part.makeLine(p4, p1),
    ]


def _set_compound_shape(obj, shapes):
    try:
        obj.Shape = Part.makeCompound(shapes)
    except Exception:
        obj.Shape = Part.Compound(shapes)


def _style_page_preview(obj):
    try:
        obj.ViewObject.LineColor = (0.1, 0.55, 1.0)
        obj.ViewObject.ShapeColor = (0.1, 0.55, 1.0)
        obj.ViewObject.LineWidth = 1.5
        obj.ViewObject.Transparency = 70
        obj.ViewObject.DrawStyle = "Solid"
        obj.ViewObject.Selectable = False
    except Exception:
        pass


def _style_margin_preview(obj):
    try:
        obj.ViewObject.LineColor = (0.1, 0.55, 1.0)
        obj.ViewObject.ShapeColor = (0.1, 0.55, 1.0)
        obj.ViewObject.LineWidth = 1.0
        obj.ViewObject.Transparency = 70
        try:
            obj.ViewObject.DrawStyle = "Dotted"
        except Exception:
            obj.ViewObject.DrawStyle = "Dashed"
        obj.ViewObject.Selectable = False
    except Exception:
        pass
