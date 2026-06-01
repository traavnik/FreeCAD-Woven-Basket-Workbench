"""Tiled vector PDF export helpers for WovenBasketWB."""

import math
import os


MM_TO_PT = 72.0 / 25.4
TOLERANCE = 1e-7

PAPER_SIZES_MM = {
    "A4": (210.0, 297.0),
    "A3": (297.0, 420.0),
    "A2": (420.0, 594.0),
    "Letter": (215.9, 279.4),
    "Tabloid": (279.4, 431.8),
}


class TiledPdfExportError(ValueError):
    """Raised when a tiled PDF cannot be exported."""


def export_tiled_pdf(
    objects,
    output_path,
    paper_name="A4",
    orientation="Portrait",
    margins=None,
    overlap=10.0,
):
    """Export selected layout/sketch objects' current shapes as a true-scale tiled PDF."""

    objects = list(objects or [])
    if not objects:
        raise TiledPdfExportError("Select at least one layout object or sketch to export.")
    if not output_path:
        raise TiledPdfExportError("Choose an output PDF path.")

    output_path = os.path.abspath(output_path)
    if not output_path.lower().endswith(".pdf"):
        output_path += ".pdf"

    paper_width, paper_height = paper_size_mm(paper_name, orientation)
    margins = normalize_margins(margins)
    overlap = float(overlap)
    if overlap < 0.0:
        raise TiledPdfExportError("Overlap must not be negative.")

    printable_width = paper_width - margins["left"] - margins["right"]
    printable_height = paper_height - margins["top"] - margins["bottom"]
    if printable_width <= TOLERANCE or printable_height <= TOLERANCE:
        raise TiledPdfExportError("Margins leave no printable area.")
    if overlap >= min(printable_width, printable_height):
        raise TiledPdfExportError("Overlap must be smaller than the printable area.")

    polylines = collect_shape_polylines(objects)
    bbox = polylines_bbox(polylines)
    tiles = compute_tiles(
        bbox,
        printable_width,
        printable_height,
        overlap,
    )

    pages = [
        build_page_content(
            polylines,
            tile,
            tiles,
            paper_width,
            paper_height,
            printable_width,
            printable_height,
            margins,
        )
        for tile in tiles
    ]
    write_pdf(output_path, paper_width, paper_height, pages)
    return {
        "path": output_path,
        "page_count": len(pages),
        "columns": max(tile["col"] for tile in tiles) + 1,
        "rows": max(tile["row"] for tile in tiles) + 1,
        "bbox": bbox,
    }


def paper_size_mm(paper_name, orientation):
    try:
        width, height = PAPER_SIZES_MM[str(paper_name)]
    except KeyError as exc:
        raise TiledPdfExportError(f"Unknown paper size: {paper_name}") from exc

    if str(orientation).lower().startswith("land"):
        return max(width, height), min(width, height)
    return min(width, height), max(width, height)


def normalize_margins(margins):
    if margins is None:
        margins = {}
    if isinstance(margins, (int, float)):
        value = float(margins)
        margins = {"left": value, "right": value, "top": value, "bottom": value}
    result = {
        "left": float(margins.get("left", 10.0)),
        "right": float(margins.get("right", 10.0)),
        "top": float(margins.get("top", 10.0)),
        "bottom": float(margins.get("bottom", 10.0)),
    }
    if any(value < 0.0 for value in result.values()):
        raise TiledPdfExportError("Margins must not be negative.")
    return result


def collect_shape_polylines(objects):
    polylines = []
    for obj in objects:
        shape = getattr(obj, "Shape", None)
        if shape is None or _shape_is_null(shape):
            continue
        for edge in getattr(shape, "Edges", []):
            points = sample_edge_xy(edge)
            if len(points) >= 2:
                polylines.append(points)
    if not polylines:
        raise TiledPdfExportError("Selected objects do not contain drawable edge geometry.")
    return polylines


def sample_edge_xy(edge):
    length = max(float(getattr(edge, "Length", 0.0)), 0.0)
    if length <= TOLERANCE:
        return []
    sample_count = max(2, min(720, int(math.ceil(length / 1.0)) + 8))
    points = []
    for index in range(sample_count + 1):
        distance = length * float(index) / float(sample_count)
        try:
            parameter = edge_parameter_at_length(edge, distance)
            point = edge.valueAt(parameter)
        except Exception:
            continue
        points.append((float(point.x), float(point.y)))
    return dedupe_adjacent_points(points)


def edge_parameter_at_length(edge, length):
    edge_length = float(edge.Length)
    if length <= TOLERANCE:
        return edge.FirstParameter
    if length >= edge_length - TOLERANCE:
        return edge.LastParameter

    if hasattr(edge, "getParameterByLength"):
        try:
            return edge.getParameterByLength(float(length))
        except Exception:
            pass

    first = float(edge.FirstParameter)
    last = float(edge.LastParameter)
    low = min(first, last)
    high = max(first, last)
    forward = last >= first
    for _ in range(48):
        mid = (low + high) / 2.0
        partial = _curve_length(edge, first, mid, edge_length)
        if partial < float(length):
            if forward:
                low = mid
            else:
                high = mid
        else:
            if forward:
                high = mid
            else:
                low = mid
    return (low + high) / 2.0


def dedupe_adjacent_points(points):
    deduped = []
    for point in points:
        if not deduped or _distance_2d(point, deduped[-1]) > TOLERANCE:
            deduped.append(point)
    return deduped


def polylines_bbox(polylines):
    xs = [point[0] for polyline in polylines for point in polyline]
    ys = [point[1] for polyline in polylines for point in polyline]
    if not xs or not ys:
        raise TiledPdfExportError("Selected geometry has no XY extent.")
    return {
        "min_x": min(xs),
        "max_x": max(xs),
        "min_y": min(ys),
        "max_y": max(ys),
    }


def compute_tiles(bbox, printable_width, printable_height, overlap):
    x_starts = _tile_starts(bbox["min_x"], bbox["max_x"], printable_width, overlap)
    y_starts_bottom_up = _tile_starts(bbox["min_y"], bbox["max_y"], printable_height, overlap)
    y_starts = list(reversed(y_starts_bottom_up))
    rows = len(y_starts)
    cols = len(x_starts)

    tiles = []
    for row, y_min in enumerate(y_starts):
        for col, x_min in enumerate(x_starts):
            tiles.append(
                {
                    "row": row,
                    "col": col,
                    "rows": rows,
                    "cols": cols,
                    "x_min": x_min,
                    "y_min": y_min,
                    "width": printable_width,
                    "height": printable_height,
                    "overlap": float(overlap),
                }
            )
    return tiles


def build_page_content(
    polylines,
    tile,
    tiles,
    paper_width,
    paper_height,
    printable_width,
    printable_height,
    margins,
):
    commands = []
    commands.extend(
        _geometry_commands(
            polylines,
            tile["x_min"],
            tile["y_min"],
            printable_width,
            printable_height,
            margins,
        )
    )
    commands.extend(_marker_commands(tile, tiles, margins))
    commands.extend(_label_commands(tile, margins, printable_height))
    return "\n".join(commands) + "\n"


def write_pdf(output_path, page_width_mm, page_height_mm, page_contents):
    if not page_contents:
        raise TiledPdfExportError("No PDF pages were generated.")

    writer = _PdfWriter()
    pages_id = writer.reserve()
    font_id = writer.add("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    for content in page_contents:
        content_id = writer.add_stream(content)
        page_id = writer.reserve()
        page_ids.append(page_id)
        writer.set(
            page_id,
            "<< /Type /Page /Parent {parent} 0 R /MediaBox [0 0 {width:.6f} {height:.6f}] "
            "/Resources << /Font << /F1 {font} 0 R >> >> /Contents {content} 0 R >>".format(
                parent=pages_id,
                width=page_width_mm * MM_TO_PT,
                height=page_height_mm * MM_TO_PT,
                font=font_id,
                content=content_id,
            ),
        )
    writer.set(
        pages_id,
        "<< /Type /Pages /Count {count} /Kids [{kids}] >>".format(
            count=len(page_ids),
            kids=" ".join(f"{page_id} 0 R" for page_id in page_ids),
        ),
    )
    catalog_id = writer.add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
    writer.write(output_path, catalog_id)


def _tile_starts(min_value, max_value, span, overlap):
    length = max(float(max_value) - float(min_value), 0.0)
    span = float(span)
    if length <= span + TOLERANCE:
        return [float(min_value) - (span - length) / 2.0]

    step = span - float(overlap)
    if step <= TOLERANCE:
        raise TiledPdfExportError("Overlap leaves no tile advance.")

    count = int(math.ceil((length - span) / step)) + 1
    starts = [float(min_value) + index * step for index in range(count)]
    starts[-1] = float(max_value) - span
    return _dedupe_values(starts)


def _geometry_commands(polylines, tile_x_min, tile_y_min, printable_width, printable_height, margins):
    commands = [
        "q",
        _rect_command(margins["left"], margins["bottom"], printable_width, printable_height),
        "W n",
        "0 0 0 RG",
        "{:.6f} w".format(_mm(0.18)),
        "1 J 1 j",
    ]
    for polyline in polylines:
        path = []
        for index, point in enumerate(polyline):
            x = margins["left"] + point[0] - tile_x_min
            y = margins["bottom"] + point[1] - tile_y_min
            operator = "m" if index == 0 else "l"
            path.append("{:.6f} {:.6f} {}".format(_mm(x), _mm(y), operator))
        if len(path) >= 2:
            commands.extend(path)
            commands.append("S")
    commands.append("Q")
    return commands


def _label_commands(tile, margins, printable_height):
    label = "Row {} Col {} of {} x {}".format(
        int(tile["row"]) + 1,
        int(tile["col"]) + 1,
        int(tile["rows"]),
        int(tile["cols"]),
    )
    x = margins["left"] + 2.0
    y = margins["bottom"] + printable_height - 5.0
    return [
        "q",
        "0 0 0 rg",
        "BT",
        "/F1 9 Tf",
        "{:.6f} {:.6f} Td".format(_mm(x), _mm(y)),
        "({}) Tj".format(_escape_pdf_text(label)),
        "ET",
        "Q",
    ]


def _marker_commands(tile, tiles, margins):
    overlaps = {
        side: _tile_overlap_rect(tile, neighbor)
        for side in ("left", "right", "top", "bottom")
        for neighbor in [_neighbor_tile(tile, tiles, side)]
        if neighbor is not None
    }
    overlaps = {side: overlap for side, overlap in overlaps.items() if overlap is not None}
    marker_points = _corner_marker_points(tile, overlaps, margins)
    marker_points.extend(_side_marker_points(tile, overlaps, margins))
    marker_points = _dedupe_marker_points(marker_points)
    if not marker_points:
        return []

    commands = [
        "q",
        "0 0 0 RG",
        "{:.6f} w".format(_mm(0.18)),
    ]
    for x, y in marker_points:
        commands.extend(_crosshair_commands(x, y))
    commands.append("Q")
    return commands


def _neighbor_tile(tile, tiles, side):
    row = int(tile["row"])
    col = int(tile["col"])
    target = {
        "left": (row, col - 1),
        "right": (row, col + 1),
        "top": (row - 1, col),
        "bottom": (row + 1, col),
    }[side]
    for candidate in tiles:
        if int(candidate["row"]) == target[0] and int(candidate["col"]) == target[1]:
            return candidate
    return None


def _tile_overlap_rect(tile, neighbor):
    left = max(float(tile["x_min"]), float(neighbor["x_min"]))
    right = min(
        float(tile["x_min"]) + float(tile["width"]),
        float(neighbor["x_min"]) + float(neighbor["width"]),
    )
    bottom = max(float(tile["y_min"]), float(neighbor["y_min"]))
    top = min(
        float(tile["y_min"]) + float(tile["height"]),
        float(neighbor["y_min"]) + float(neighbor["height"]),
    )
    if right - left <= TOLERANCE or top - bottom <= TOLERANCE:
        return None
    return {"left": left, "right": right, "bottom": bottom, "top": top}


def _corner_marker_points(tile, overlaps, margins):
    points = []
    for horizontal_side, vertical_side in (
        ("left", "top"),
        ("right", "top"),
        ("left", "bottom"),
        ("right", "bottom"),
    ):
        horizontal_overlap = overlaps.get(horizontal_side)
        vertical_overlap = overlaps.get(vertical_side)
        if horizontal_overlap is None or vertical_overlap is None:
            continue
        x = _rect_center(horizontal_overlap, "x")
        y = _rect_center(vertical_overlap, "y")
        points.append(_world_to_page(tile, margins, x, y))
    return points


def _side_marker_points(tile, overlaps, margins):
    points = []
    for side in ("left", "right"):
        overlap = overlaps.get(side)
        if overlap is None:
            continue
        has_bottom_corner = "bottom" in overlaps
        has_top_corner = "top" in overlaps
        y_values = _edge_biased_marker_values(
            float(tile["y_min"]),
            float(tile["y_min"]) + float(tile["height"]),
            overlap["bottom"],
            overlap["top"],
            has_bottom_corner,
            has_top_corner,
        )
        x = _rect_center(overlap, "x")
        points.extend(_world_to_page(tile, margins, x, y) for y in y_values)

    for side in ("top", "bottom"):
        overlap = overlaps.get(side)
        if overlap is None:
            continue
        has_left_corner = "left" in overlaps
        has_right_corner = "right" in overlaps
        x_values = _edge_biased_marker_values(
            float(tile["x_min"]),
            float(tile["x_min"]) + float(tile["width"]),
            overlap["left"],
            overlap["right"],
            has_left_corner,
            has_right_corner,
        )
        y = _rect_center(overlap, "y")
        points.extend(_world_to_page(tile, margins, x, y) for x in x_values)
    return points


def _rect_center(rect, axis):
    if axis == "x":
        return (float(rect["left"]) + float(rect["right"])) / 2.0
    return (float(rect["bottom"]) + float(rect["top"])) / 2.0


def _world_to_page(tile, margins, x, y):
    return (
        margins["left"] + float(x) - float(tile["x_min"]),
        margins["bottom"] + float(y) - float(tile["y_min"]),
    )


def _edge_biased_marker_values(tile_start, tile_end, overlap_start, overlap_end, low_corner, high_corner):
    if bool(low_corner) and bool(high_corner):
        return []

    candidates = []
    if not low_corner:
        candidates.append(float(tile_start) + (float(tile_end) - float(tile_start)) * 0.22)
    if not high_corner:
        candidates.append(float(tile_start) + (float(tile_end) - float(tile_start)) * 0.78)
    return _dedupe_values(
        _clamp(value, float(overlap_start), float(overlap_end)) for value in candidates
    )


def _dedupe_marker_points(points):
    result = []
    for point in points:
        if not any(_distance_2d(point, existing) <= TOLERANCE for existing in result):
            result.append(point)
    return result


def _clamp(value, minimum, maximum):
    return max(float(minimum), min(float(maximum), float(value)))


def _crosshair_commands(x, y, size=8.0):
    half = size / 2.0
    return [
        "{:.6f} {:.6f} m {:.6f} {:.6f} l S".format(_mm(x - half), _mm(y), _mm(x + half), _mm(y)),
        "{:.6f} {:.6f} m {:.6f} {:.6f} l S".format(_mm(x), _mm(y - half), _mm(x), _mm(y + half)),
    ]


def _rect_command(x, y, width, height):
    return "{:.6f} {:.6f} {:.6f} {:.6f} re".format(_mm(x), _mm(y), _mm(width), _mm(height))


def _mm(value):
    return float(value) * MM_TO_PT


def _curve_length(edge, first, parameter, fallback_total):
    try:
        return abs(float(edge.Curve.length(first, parameter)))
    except Exception:
        span = float(edge.LastParameter) - float(edge.FirstParameter)
        if math.isclose(span, 0.0, abs_tol=TOLERANCE):
            return 0.0
        return abs((float(parameter) - float(first)) / span) * float(fallback_total)


def _shape_is_null(shape):
    try:
        return bool(shape.isNull())
    except Exception:
        return False


def _distance_2d(a, b):
    return math.hypot(float(a[0]) - float(b[0]), float(a[1]) - float(b[1]))


def _dedupe_values(values):
    result = []
    for value in values:
        if not result or abs(float(value) - result[-1]) > TOLERANCE:
            result.append(float(value))
    return result


def _escape_pdf_text(text):
    return str(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class _PdfWriter:
    def __init__(self):
        self._objects = []

    def reserve(self):
        self._objects.append(None)
        return len(self._objects)

    def add(self, content):
        object_id = self.reserve()
        self.set(object_id, content)
        return object_id

    def add_stream(self, content):
        data = content.encode("utf-8")
        stream = b"<< /Length " + str(len(data)).encode("ascii") + b" >>\nstream\n" + data + b"endstream"
        object_id = self.reserve()
        self._objects[object_id - 1] = stream
        return object_id

    def set(self, object_id, content):
        if isinstance(content, str):
            content = content.encode("utf-8")
        self._objects[int(object_id) - 1] = content

    def write(self, output_path, catalog_id):
        for index, content in enumerate(self._objects, start=1):
            if content is None:
                raise TiledPdfExportError(f"Internal PDF object {index} was not written.")

        directory = os.path.dirname(os.path.abspath(output_path))
        if directory and not os.path.isdir(directory):
            raise TiledPdfExportError("Output directory does not exist.")

        offsets = []
        with open(output_path, "wb") as handle:
            handle.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
            for index, content in enumerate(self._objects, start=1):
                offsets.append(handle.tell())
                handle.write(f"{index} 0 obj\n".encode("ascii"))
                handle.write(content)
                handle.write(b"\nendobj\n")
            xref_position = handle.tell()
            handle.write(f"xref\n0 {len(self._objects) + 1}\n".encode("ascii"))
            handle.write(b"0000000000 65535 f \n")
            for offset in offsets:
                handle.write(f"{offset:010d} 00000 n \n".encode("ascii"))
            handle.write(
                (
                    "trailer\n"
                    f"<< /Size {len(self._objects) + 1} /Root {int(catalog_id)} 0 R >>\n"
                    "startxref\n"
                    f"{xref_position}\n"
                    "%%EOF\n"
                ).encode("ascii")
            )
