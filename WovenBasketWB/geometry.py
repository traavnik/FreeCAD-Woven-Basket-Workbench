"""Geometry helpers for OffsetCircleLayout.

The functions here are intentionally UI-free so they can be exercised from the
FreeCAD Python console or a future test runner.
"""

import math

import FreeCAD as App
import Part


TOLERANCE = 1e-7


class LayoutGeometryError(ValueError):
    """Raised when the selected sketch cannot produce the requested layout."""


def build_layout_shape(
    source_sketch,
    offset,
    flip,
    circle_diameter,
    count,
    phase,
    show_offset_path=True,
    show_circle_centers=False,
    show_center_of_mass=True,
    show_circles=True,
):
    """Build the output compound and metrics for an offset-circle layout."""

    if source_sketch is None:
        raise LayoutGeometryError("Choose one closed sketch as the source.")
    if int(count) < 1:
        raise LayoutGeometryError("Count must be at least 1.")
    if float(circle_diameter) <= 0:
        raise LayoutGeometryError("Circle diameter must be greater than zero.")
    validate_non_negative_offset(offset, "Offset")

    source_wire = source_wire_from_sketch(source_sketch)
    source_face = face_from_wire(source_wire)
    offset_wire = make_directional_offset_wire(source_wire, source_face, offset, flip)

    offset_length = float(offset_wire.Length)
    if offset_length <= TOLERANCE:
        raise LayoutGeometryError("The offset path has zero length.")

    normal, axis_x, axis_y = sketch_frame(source_sketch)
    radius = float(circle_diameter) / 2.0
    circle_perimeter_distance = offset_length / float(int(count)) - float(circle_diameter)
    centers = [
        point_at_wire_distance(
            offset_wire,
            (float(phase) + i * offset_length / int(count)) % offset_length,
        )
        for i in range(int(count))
    ]

    shapes = []
    if show_offset_path:
        shapes.extend(make_dotted_wire_segment(offset_wire, 0.0, offset_length))
    if show_circles:
        shapes.extend(Part.makeCircle(radius, center, normal) for center in centers)

    marker_size = _marker_size(offset_length, radius)
    if show_circle_centers:
        for center in centers:
            shapes.extend(make_cross(center, axis_x, axis_y, marker_size))

    center_of_mass = source_face.CenterOfMass
    if show_center_of_mass:
        shapes.append(Part.makeCircle(marker_size * 0.9, center_of_mass, normal))
        shapes.extend(make_cross(center_of_mass, axis_x, axis_y, marker_size * 0.65))

    return {
        "shape": make_compound(shapes),
        "offset_length": offset_length,
        "source_area": float(source_face.Area),
        "center_of_mass": center_of_mass,
        "circle_perimeter_distance": circle_perimeter_distance,
        "offset_wire": offset_wire,
        "source_wire": source_wire,
    }


def build_handle_shape(
    source_sketch,
    offset,
    flip,
    handle_angle,
    line_offset,
    handle_circle_diameter,
    show_handle_line=True,
    show_center_of_mass=True,
    show_offset_path=False,
    show_circle_centers=True,
    show_circles=True,
):
    """Build the output compound and metrics for a two-circle handle layout."""

    if source_sketch is None:
        raise LayoutGeometryError("Choose one closed sketch as the source.")
    if float(handle_circle_diameter) <= 0:
        raise LayoutGeometryError("Handle circle diameter must be greater than zero.")
    validate_non_negative_offset(offset, "Offset")

    source_wire = source_wire_from_sketch(source_sketch)
    source_face = face_from_wire(source_wire)
    offset_wire = make_directional_offset_wire(source_wire, source_face, offset, flip)

    offset_length = float(offset_wire.Length)
    if offset_length <= TOLERANCE:
        raise LayoutGeometryError("The offset path has zero length.")

    normal, axis_x, axis_y = sketch_frame(source_sketch)
    center_of_mass = source_face.CenterOfMass
    angle_radians = math.radians(float(handle_angle))
    direction = axis_x * math.cos(angle_radians) + axis_y * math.sin(angle_radians)
    direction.normalize()

    line_normal = normal.cross(direction)
    line_normal.normalize()
    line_origin = center_of_mass + line_normal * float(line_offset)
    intersections = line_wire_intersection_records_from_frame(
        offset_wire, line_origin, direction, line_normal
    )

    if len(intersections) < 2:
        raise LayoutGeometryError(
            "The handle line must intersect the offset path at least twice. "
            "Try a smaller line offset or a different angle."
        )

    intersection_a, intersection_b = furthest_records_along_direction(intersections)
    point_a = intersection_a["point"]
    point_b = intersection_b["point"]
    distance_a = intersection_a["distance"]
    distance_b = intersection_b["distance"]
    radius = float(handle_circle_diameter) / 2.0

    shapes = []
    if show_offset_path:
        shapes.extend(make_dotted_wire_segment(offset_wire, 0.0, offset_length))
    if show_handle_line:
        shapes.append(Part.makeLine(point_a, point_b))
    if show_circles:
        shapes.append(Part.makeCircle(radius, point_a, normal))
        shapes.append(Part.makeCircle(radius, point_b, normal))

    marker_size = _marker_size(offset_length, radius)
    if show_circle_centers:
        shapes.extend(make_x_cross(point_a, axis_x, axis_y, marker_size))
        shapes.extend(make_x_cross(point_b, axis_x, axis_y, marker_size))

    if show_center_of_mass:
        shapes.append(Part.makeCircle(marker_size * 0.9, center_of_mass, normal))
        shapes.extend(make_cross(center_of_mass, axis_x, axis_y, marker_size * 0.65))

    return {
        "shape": make_compound(shapes),
        "offset_length": offset_length,
        "source_area": float(source_face.Area),
        "center_of_mass": center_of_mass,
        "handle_point_a": point_a,
        "handle_point_b": point_b,
        "handle_path_distance_a": distance_a,
        "handle_path_distance_b": distance_b,
        "handle_direction": direction,
        "handle_normal": line_normal,
        "handle_line_origin": line_origin,
        "offset_wire": offset_wire,
        "source_wire": source_wire,
    }


def build_spoke_shape(
    handle_layout,
    spoke_offset,
    spoke_flip,
    spoke_circle_diameter,
    minimum_perimeter_distance,
    handle_clearance,
    spoke_parity,
    show_half_paths=True,
    show_circle_centers=False,
    show_circles=True,
):
    """Build automatically counted spoke circles from a HandleLayout object."""

    if handle_layout is None:
        raise LayoutGeometryError("Choose a HandleLayout object.")
    if getattr(handle_layout, "LastError", ""):
        raise LayoutGeometryError(f"Linked handle layout is invalid: {handle_layout.LastError}")
    if float(spoke_circle_diameter) <= 0:
        raise LayoutGeometryError("Spoke circle diameter must be greater than zero.")
    if float(minimum_perimeter_distance) < 0:
        raise LayoutGeometryError("Minimum perimeter distance must not be negative.")
    validate_non_negative_offset(spoke_offset, "Spoke offset")

    source_sketch = getattr(handle_layout, "SourceSketch", None)
    if source_sketch is None:
        raise LayoutGeometryError("Linked handle layout has no source sketch.")

    handle_diameter = _quantity_value(getattr(handle_layout, "HandleCircleDiameter", 0.0))
    if handle_diameter <= 0:
        raise LayoutGeometryError("Linked handle circle diameter must be greater than zero.")

    source_wire = source_wire_from_sketch(source_sketch)
    source_face = face_from_wire(source_wire)
    offset_wire = make_directional_offset_wire(source_wire, source_face, spoke_offset, spoke_flip)
    offset_length = float(offset_wire.Length)
    if offset_length <= TOLERANCE:
        raise LayoutGeometryError("The spoke offset path has zero length.")

    normal, axis_x, axis_y = sketch_frame(source_sketch)
    angle_radians = math.radians(_quantity_value(getattr(handle_layout, "HandleAngle", 0.0)))
    handle_direction = axis_x * math.cos(angle_radians) + axis_y * math.sin(angle_radians)
    handle_direction.normalize()
    handle_normal = normal.cross(handle_direction)
    handle_normal.normalize()
    line_origin = source_face.CenterOfMass + handle_normal * _quantity_value(
        getattr(handle_layout, "LineOffset", 0.0)
    )
    intersections = line_wire_intersection_records_from_frame(
        offset_wire, line_origin, handle_direction, handle_normal
    )
    if len(intersections) < 2:
        raise LayoutGeometryError(
            "The handle line must intersect the spoke offset path at least twice. "
            "Try a different spoke offset, handle angle, or line offset."
        )

    distance_a, distance_b = handle_split_distances_on_spoke_path(
        intersections,
        offset_wire,
        line_origin,
        handle_direction,
        getattr(handle_layout, "HandlePointA", None),
        getattr(handle_layout, "HandlePointB", None),
        _quantity_value(getattr(handle_layout, "HandlePathDistanceA", 0.0)),
        _quantity_value(getattr(handle_layout, "HandlePathDistanceB", 0.0)),
        _quantity_value(getattr(handle_layout, "OffsetPathLength", 0.0)),
    )
    if math.isclose(distance_a, distance_b, abs_tol=TOLERANCE):
        raise LayoutGeometryError("Handle points are too close together on the offset path.")

    half_a_length = (distance_b - distance_a) % offset_length
    half_b_length = (distance_a - distance_b) % offset_length
    if half_a_length <= TOLERANCE or half_b_length <= TOLERANCE:
        raise LayoutGeometryError("Handle points must split the offset path into two non-zero halves.")

    spoke_radius = float(spoke_circle_diameter) / 2.0
    handle_radius = handle_diameter / 2.0

    endpoint_clearance = (
        handle_radius
        + spoke_radius
        + float(minimum_perimeter_distance)
        + float(handle_clearance)
    )
    spoke_spacing = float(spoke_circle_diameter) + float(minimum_perimeter_distance)
    half_a = spoke_half_layout(half_a_length, endpoint_clearance, spoke_spacing)
    half_b = spoke_half_layout(half_b_length, endpoint_clearance, spoke_spacing)

    parity = str(spoke_parity or "Odd")
    desired_mod = 0 if parity.lower().startswith("even") else 1
    total_count = half_a["count"] + half_b["count"]
    if total_count % 2 != desired_mod:
        _reduce_for_parity(half_a, half_b)

    total_count = half_a["count"] + half_b["count"]
    if total_count % 2 != desired_mod:
        raise LayoutGeometryError(
            f"Cannot satisfy {parity.lower()} spoke parity while keeping at least one spoke on each half."
        )

    half_a_perimeter_distance = spoke_perimeter_distance(half_a, spoke_circle_diameter)
    half_b_perimeter_distance = spoke_perimeter_distance(half_b, spoke_circle_diameter)

    half_a_distances = [distance_a + local for local in half_a["positions"]]
    half_b_distances = [distance_b + local for local in half_b["positions"]]
    centers = [
        point_at_wire_distance(offset_wire, distance)
        for distance in half_a_distances + half_b_distances
    ]

    shapes = []
    if show_half_paths:
        shapes.extend(make_dotted_wire_segment(offset_wire, distance_a, half_a_length))
        shapes.extend(make_dotted_wire_segment(offset_wire, distance_b, half_b_length))
    if show_circles:
        shapes.extend(Part.makeCircle(spoke_radius, center, normal) for center in centers)

    marker_size = _marker_size(offset_length, spoke_radius)
    if show_circle_centers:
        for center in centers:
            shapes.extend(make_x_cross(center, axis_x, axis_y, marker_size))

    return {
        "shape": make_compound(shapes),
        "source_area": float(source_face.Area),
        "center_of_mass": source_face.CenterOfMass,
        "offset_length": offset_length,
        "half_a_length": half_a_length,
        "half_b_length": half_b_length,
        "half_a_count": int(half_a["count"]),
        "half_b_count": int(half_b["count"]),
        "total_spoke_count": int(total_count),
        "half_a_perimeter_distance": half_a_perimeter_distance,
        "half_b_perimeter_distance": half_b_perimeter_distance,
        "spoke_centers": centers,
        "offset_wire": offset_wire,
    }


def source_wire_from_sketch(sketch):
    """Return exactly one closed wire from normal, non-construction sketch geometry."""

    if not _is_sketch(sketch):
        raise LayoutGeometryError("Source must be a Sketcher sketch.")

    edges = []
    placement = _global_placement(sketch)
    for index, geom in enumerate(getattr(sketch, "Geometry", [])):
        if geom is None or _is_construction(sketch, index):
            continue
        try:
            shape = geom.toShape()
        except Exception as exc:
            raise LayoutGeometryError(
                "One sketch geometry item could not be converted to an edge."
            ) from exc

        for edge in getattr(shape, "Edges", []):
            edge = edge.copy()
            _apply_placement(edge, placement)
            edges.append(edge)

    if not edges:
        raise LayoutGeometryError("The source sketch has no normal geometry.")

    groups = Part.sortEdges(edges)
    if len(groups) != 1:
        raise LayoutGeometryError(
            "The source sketch must contain exactly one closed wire, without holes or extra loops."
        )

    try:
        wire = Part.Wire(groups[0])
    except Exception as exc:
        raise LayoutGeometryError("The source geometry could not be joined into one wire.") from exc

    if not wire.isClosed():
        raise LayoutGeometryError("The source sketch wire is open.")
    return wire


def face_from_wire(wire):
    """Build a valid planar face from a single closed wire."""

    try:
        face = Part.Face(wire)
    except Exception as exc:
        raise LayoutGeometryError("The source wire could not form a planar face.") from exc

    try:
        is_valid = face.isValid()
    except Exception:
        is_valid = True
    if face.isNull() or not is_valid or float(face.Area) <= TOLERANCE:
        raise LayoutGeometryError("The source wire does not form a valid area.")
    return face


def make_offset_wire(wire, offset):
    """Create and validate a single closed 2D offset wire."""

    if abs(float(offset)) <= TOLERANCE:
        return Part.Wire(wire.Edges)

    result = None
    errors = []
    for call in (
        lambda: wire.makeOffset2D(float(offset), join=0, fill=False, openResult=False),
        lambda: wire.makeOffset2D(float(offset), 0, False, False, False),
        lambda: wire.makeOffset(float(offset)),
    ):
        try:
            result = call()
            break
        except Exception as exc:
            errors.append(exc)

    if result is None:
        raise LayoutGeometryError("FreeCAD could not create the requested offset.") from errors[-1]

    wires = [
        candidate
        for candidate in wires_from_shape(result)
        if candidate.Length > TOLERANCE and candidate.isClosed()
    ]
    if len(wires) != 1:
        raise LayoutGeometryError(
            "The offset is invalid or produced more than one closed path. Try a smaller offset."
        )
    return wires[0]


def validate_non_negative_offset(value, name="Offset"):
    """Reject negative layout offsets; use Flip to reverse direction instead."""

    if float(value) < 0.0:
        raise LayoutGeometryError(f"{name} must be zero or greater. Use Flip to reverse direction.")


def make_directional_offset_wire(wire, source_face, offset, flip=False):
    """Create an offset wire where positive distance means toward the source interior."""

    requested = float(offset)
    if bool(flip):
        requested *= -1.0
    magnitude = abs(requested)
    if magnitude <= TOLERANCE:
        return Part.Wire(wire.Edges)

    candidates = []
    errors = []
    for raw_offset in (magnitude, -magnitude):
        try:
            candidate = make_offset_wire(wire, raw_offset)
            candidate_face = face_from_wire(candidate)
        except Exception as exc:
            errors.append(exc)
            continue
        candidates.append((candidate, float(candidate_face.Area)))

    if not candidates:
        message = "FreeCAD could not create the requested offset."
        if errors:
            raise LayoutGeometryError(message) from errors[-1]
        raise LayoutGeometryError(message)

    source_area = float(source_face.Area)
    if requested > 0:
        inward = [
            (candidate, area)
            for candidate, area in candidates
            if area < source_area - TOLERANCE
        ]
        if not inward:
            raise LayoutGeometryError(
                "The requested inside offset is invalid. Try a smaller positive offset."
            )
        return max(inward, key=lambda item: item[1])[0]

    outward = [
        (candidate, area)
        for candidate, area in candidates
        if area > source_area + TOLERANCE
    ]
    if not outward:
        raise LayoutGeometryError(
            "The requested outside offset is invalid. Try a smaller negative offset or flip direction."
        )
    return min(outward, key=lambda item: item[1])[0]


def wires_from_shape(shape):
    """Extract wires from common Part offset return shapes."""

    if shape is None or shape.isNull():
        return []
    if getattr(shape, "ShapeType", "") == "Wire":
        return [shape]

    wires = list(getattr(shape, "Wires", []))
    if wires:
        return wires

    edges = list(getattr(shape, "Edges", []))
    if not edges:
        return []

    groups = Part.sortEdges(edges)
    return [Part.Wire(group) for group in groups if group]


def make_long_line(reference_shape, origin, direction, circle_diameter=0.0):
    """Create a line edge long enough to cross a reference shape."""

    bbox = reference_shape.BoundBox
    extent = max(
        float(getattr(bbox, "XLength", 0.0)) + float(getattr(bbox, "YLength", 0.0)),
        float(getattr(bbox, "ZLength", 0.0)),
        float(getattr(reference_shape, "Length", 0.0)),
        abs(float(circle_diameter)) * 4.0,
        10.0,
    )
    extent *= 2.0
    return Part.makeLine(origin - direction * extent, origin + direction * extent)


def line_wire_intersections(line_edge, wire):
    """Return unique points where a line edge intersects a wire."""

    points = []
    for shape in _intersection_shapes(line_edge, wire):
        _collect_shape_points(shape, points)
    return _unique_points(points, _shape_tolerance(wire, line_edge))


def line_wire_intersection_records_from_frame(wire, origin, direction, line_normal):
    """Return wire crossings with point and arc-distance, avoiding topology nodes."""

    try:
        direction.normalize()
        line_normal.normalize()
    except Exception:
        pass

    tolerance = _line_solver_tolerance(wire)
    records = []
    samples = []
    for edge, start_distance in ordered_wire_edges_with_distances(wire):
        edge_samples = _edge_line_samples(edge, start_distance, origin, line_normal)
        samples.extend(edge_samples)
        records.extend(
            _edge_line_sign_change_records(
                edge, start_distance, origin, direction, line_normal, edge_samples, tolerance
            )
        )

    records.extend(_zero_sample_crossing_records(samples, origin, direction, tolerance))

    return _unique_intersection_records(records, tolerance)


def line_wire_intersections_from_frame(wire, origin, direction, line_normal):
    """Return actual wire crossing points with a line frame."""

    return [
        record["point"]
        for record in line_wire_intersection_records_from_frame(wire, origin, direction, line_normal)
    ]


def furthest_points_along_direction(points, origin, direction):
    """Return the two points with the largest separation along a direction."""

    ordered = sorted(points, key=lambda point: (point - origin).dot(direction))
    return ordered[0], ordered[-1]


def furthest_records_along_direction(records):
    """Return the two intersection records with the largest projection spread."""

    ordered = sorted(records, key=lambda record: record["projection"])
    return ordered[0], ordered[-1]


def handle_split_distances_on_spoke_path(
    intersections,
    offset_wire,
    origin,
    direction,
    handle_point_a=None,
    handle_point_b=None,
    handle_path_distance_a=0.0,
    handle_path_distance_b=0.0,
    handle_path_length=0.0,
):
    """Match spoke-path line intersections to the linked handle circle centers."""

    if len(intersections) < 2:
        raise LayoutGeometryError("The handle line must intersect the spoke offset path at least twice.")

    candidates = list(intersections)
    if len(candidates) == 2:
        candidate_a, candidate_b = furthest_records_along_direction(candidates)
        return candidate_a["distance"], candidate_b["distance"]

    offset_length = float(offset_wire.Length)
    if float(handle_path_length) > TOLERANCE and offset_length > TOLERANCE:
        target_a = (float(handle_path_distance_a) / float(handle_path_length)) * offset_length
        target_b = (float(handle_path_distance_b) / float(handle_path_length)) * offset_length
        candidate_a = min(
            candidates,
            key=lambda candidate: _circular_distance(candidate["distance"], target_a, offset_length),
        )
        remaining = _remaining_candidates(candidates, candidate_a)
        if remaining:
            candidate_b = min(
                remaining,
                key=lambda candidate: _circular_distance(
                    candidate["distance"], target_b, offset_length
                ),
            )
            return candidate_a["distance"], candidate_b["distance"]

    if handle_point_a is None or handle_point_b is None:
        candidate_a, candidate_b = furthest_records_along_direction(candidates)
        return candidate_a["distance"], candidate_b["distance"]

    try:
        target_a = (handle_point_a - origin).dot(direction)
        target_b = (handle_point_b - origin).dot(direction)
    except Exception:
        candidate_a, candidate_b = furthest_records_along_direction(candidates)
        return candidate_a["distance"], candidate_b["distance"]

    if math.isclose(target_a, target_b, abs_tol=TOLERANCE):
        candidate_a, candidate_b = furthest_records_along_direction(candidates)
        return candidate_a["distance"], candidate_b["distance"]

    candidate_a = min(candidates, key=lambda candidate: abs(candidate["projection"] - target_a))
    remaining = _remaining_candidates(candidates, candidate_a)
    if not remaining:
        candidate_a, candidate_b = furthest_records_along_direction(candidates)
        return candidate_a["distance"], candidate_b["distance"]

    candidate_b = min(remaining, key=lambda candidate: abs(candidate["projection"] - target_b))
    return candidate_a["distance"], candidate_b["distance"]


def nearest_wire_distance(wire, point):
    """Return the nearest arc length position on a wire to a point."""

    best_distance = None
    best_error = None
    for edge, start_distance in ordered_wire_edges_with_distances(wire):
        parameter = _nearest_edge_parameter(edge, point)
        candidate = edge.valueAt(parameter)
        error = (candidate - point).Length
        local_distance = _edge_length_between(edge, edge.FirstParameter, parameter)
        distance = start_distance + max(0.0, min(float(edge.Length), local_distance))
        if best_error is None or error < best_error:
            best_error = error
            best_distance = distance
    if best_distance is None:
        raise LayoutGeometryError("Could not locate a point on the offset path.")
    return best_distance % float(wire.Length)


def spoke_half_layout(length, endpoint_clearance, spoke_spacing):
    """Return maximum count, positions, and spare spacing for one split half."""

    length = float(length)
    endpoint_clearance = max(0.0, float(endpoint_clearance))
    spoke_spacing = float(spoke_spacing)
    if spoke_spacing <= TOLERANCE:
        raise LayoutGeometryError("Spoke spacing must be greater than zero.")
    if length + TOLERANCE < 2.0 * endpoint_clearance:
        raise LayoutGeometryError("One offset half is too short to fit a spoke.")

    count = int(math.floor((length - 2.0 * endpoint_clearance) / spoke_spacing)) + 1
    if count < 1:
        raise LayoutGeometryError("One offset half is too short to fit a spoke.")
    return _spoke_half_layout_for_count(length, endpoint_clearance, spoke_spacing, count)


def spoke_perimeter_distance(half, spoke_circle_diameter):
    """Return the actual adjacent spoke perimeter gap for one half."""

    positions = list(half.get("positions", []))
    if int(half.get("count", 0)) < 2 or len(positions) < 2:
        return 0.0
    center_spacing = float(positions[1]) - float(positions[0])
    return max(0.0, center_spacing - float(spoke_circle_diameter))


def make_wire_segment_polyline(wire, start_distance, length, sample_count=64):
    """Create a polyline approximation of a wire segment for reference display."""

    count = max(2, int(sample_count))
    step = float(length) / float(count)
    points = [point_at_wire_distance(wire, float(start_distance) + i * step) for i in range(count + 1)]
    return Part.makePolygon(points)


def make_dotted_wire_segment(wire, start_distance, length, dot_length=0.8, gap_length=2.4):
    """Create dotted line segments approximating a wire section."""

    return make_patterned_wire_segment(wire, start_distance, length, dot_length, gap_length)


def make_dashed_wire_segment(wire, start_distance, length, dash_length=6.0, gap_length=4.0):
    """Create dashed line segments approximating a wire section."""

    return make_patterned_wire_segment(wire, start_distance, length, dash_length, gap_length)


def make_patterned_wire_segment(wire, start_distance, length, mark_length, gap_length):
    """Create repeated visible line segments approximating a wire section."""

    length = float(length)
    if length <= TOLERANCE:
        return []

    mark_length = max(float(mark_length), TOLERANCE)
    gap_length = max(float(gap_length), 0.0)
    pattern_length = mark_length + gap_length
    if pattern_length <= TOLERANCE:
        return [make_wire_segment_polyline(wire, start_distance, length)]

    shapes = []
    cursor = 0.0
    while cursor < length - TOLERANCE:
        mark_end = min(cursor + mark_length, length)
        if mark_end - cursor > TOLERANCE:
            sample_count = max(2, int(math.ceil((mark_end - cursor) / 2.0)))
            shapes.append(
                make_wire_segment_polyline(
                    wire,
                    float(start_distance) + cursor,
                    mark_end - cursor,
                    sample_count,
                )
            )
        cursor += pattern_length
    return shapes


def point_at_wire_distance(wire, distance):
    """Return a point on a wire at arc length distance from the wire start."""

    total = float(wire.Length)
    if total <= TOLERANCE:
        raise LayoutGeometryError("Cannot sample a zero-length wire.")

    remaining = float(distance) % total
    edges = ordered_wire_edges(wire)
    for edge in edges:
        edge_length = float(edge.Length)
        if remaining <= edge_length or math.isclose(remaining, edge_length, abs_tol=TOLERANCE):
            parameter = edge_parameter_at_length(edge, max(0.0, min(remaining, edge_length)))
            return edge.valueAt(parameter)
        remaining -= edge_length

    last_edge = edges[-1]
    return last_edge.valueAt(last_edge.LastParameter)


def edge_parameter_at_length(edge, length):
    """Return an edge parameter at an arc length from the edge start."""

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
    if math.isclose(first, last, abs_tol=TOLERANCE):
        return first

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


def sketch_frame(sketch):
    """Return the source sketch normal and two in-plane axes."""

    placement = _global_placement(sketch)
    normal = placement.Rotation.multVec(App.Vector(0, 0, 1))
    axis_x = placement.Rotation.multVec(App.Vector(1, 0, 0))
    axis_y = placement.Rotation.multVec(App.Vector(0, 1, 0))
    try:
        normal.normalize()
        axis_x.normalize()
        axis_y.normalize()
    except Exception:
        pass
    return normal, axis_x, axis_y


def make_cross(center, axis_x, axis_y, size):
    """Create two small layout lines centered at a point."""

    return [
        Part.makeLine(center - axis_x * size, center + axis_x * size),
        Part.makeLine(center - axis_y * size, center + axis_y * size),
    ]


def make_x_cross(center, axis_x, axis_y, size):
    """Create a small diagonal x marker centered at a point."""

    diagonal_a = axis_x + axis_y
    diagonal_b = axis_y - axis_x
    try:
        diagonal_a.normalize()
        diagonal_b.normalize()
    except Exception:
        pass
    return [
        Part.makeLine(center - diagonal_a * size, center + diagonal_a * size),
        Part.makeLine(center - diagonal_b * size, center + diagonal_b * size),
    ]


def make_compound(shapes):
    """Create a Part compound from any non-null shapes."""

    clean = [shape for shape in shapes if shape is not None and not shape.isNull()]
    try:
        return Part.makeCompound(clean)
    except Exception:
        return Part.Compound(clean)


def empty_shape():
    """Return an empty shape suitable for assigning to Part::FeaturePython.Shape."""

    try:
        return Part.Compound([])
    except Exception:
        return Part.Shape()


def _is_sketch(obj):
    try:
        return obj.isDerivedFrom("Sketcher::SketchObject")
    except Exception:
        return getattr(obj, "TypeId", "") == "Sketcher::SketchObject"


def _is_construction(sketch, index):
    try:
        return bool(sketch.getConstruction(index))
    except Exception:
        return False


def _global_placement(obj):
    try:
        return obj.getGlobalPlacement()
    except Exception:
        return getattr(obj, "Placement", App.Placement())


def _apply_placement(shape, placement):
    try:
        shape.transformShape(placement.toMatrix())
    except Exception:
        shape.Placement = placement


def _curve_length(edge, first, parameter, fallback_total):
    try:
        return abs(float(edge.Curve.length(first, parameter)))
    except Exception:
        span = float(edge.LastParameter) - float(edge.FirstParameter)
        if math.isclose(span, 0.0, abs_tol=TOLERANCE):
            return 0.0
        return abs((float(parameter) - float(first)) / span) * float(fallback_total)


def _marker_size(offset_length, circle_radius):
    return max(min(float(circle_radius) * 0.35, float(offset_length) * 0.015), 0.25)


def _quantity_value(value):
    try:
        return float(value.Value)
    except Exception:
        return float(value)


def _reduce_for_parity(half_a, half_b):
    candidates = []
    if half_a["count"] > 1:
        candidates.append(("a", half_a["spare"]))
    if half_b["count"] > 1:
        candidates.append(("b", half_b["spare"]))
    if not candidates:
        return

    side = min(candidates, key=lambda item: item[1])[0]
    half = half_a if side == "a" else half_b
    updated = _spoke_half_layout_for_count(
        half["length"],
        half["endpoint_clearance"],
        half["spoke_spacing"],
        half["count"] - 1,
    )
    half.update(updated)


def ordered_wire_edges(wire):
    """Return wire edges in a connected order with best-effort orientation."""

    edges = list(getattr(wire, "OrderedEdges", None) or [])
    if edges and _edges_are_ordered(edges):
        return edges

    groups = Part.sortEdges(list(getattr(wire, "Edges", [])))
    if not groups:
        return []
    longest = max(groups, key=lambda group: sum(float(edge.Length) for edge in group))
    return _orient_connected_edges(longest)


def ordered_wire_edges_with_distances(wire):
    distance = 0.0
    result = []
    for edge in ordered_wire_edges(wire):
        result.append((edge, distance))
        distance += float(edge.Length)
    return result


def _edges_are_ordered(edges):
    if len(edges) < 2:
        return bool(edges)
    tolerance = _point_list_tolerance([_edge_start(edge) for edge in edges] + [_edge_end(edges[-1])])
    for previous, current in zip(edges, edges[1:]):
        if (_edge_end(previous) - _edge_start(current)).Length > tolerance:
            return False
    return True


def _orient_connected_edges(edges):
    remaining = [_copy_edge(edge) for edge in edges]
    if not remaining:
        return []

    ordered = [remaining.pop(0)]
    while remaining:
        current_end = _edge_end(ordered[-1])
        best_index = None
        best_reverse = False
        best_distance = None
        for index, edge in enumerate(remaining):
            start_distance = (_edge_start(edge) - current_end).Length
            end_distance = (_edge_end(edge) - current_end).Length
            if best_distance is None or start_distance < best_distance:
                best_index = index
                best_reverse = False
                best_distance = start_distance
            if end_distance < best_distance:
                best_index = index
                best_reverse = True
                best_distance = end_distance

        edge = remaining.pop(best_index)
        if best_reverse:
            edge = _reversed_edge(edge)
        ordered.append(edge)
    return ordered


def _copy_edge(edge):
    try:
        return edge.copy()
    except Exception:
        return edge


def _reversed_edge(edge):
    edge = _copy_edge(edge)
    try:
        edge.reverse()
        return edge
    except Exception:
        return edge


def _edge_start(edge):
    return edge.valueAt(edge.FirstParameter)


def _edge_end(edge):
    return edge.valueAt(edge.LastParameter)


def _remaining_candidates(candidates, selected):
    tolerance = _point_list_tolerance([candidate["point"] for candidate in candidates])
    return [
        candidate
        for candidate in candidates
        if (candidate["point"] - selected["point"]).Length > tolerance
    ]


def _circular_distance(value, target, period):
    period = float(period)
    if period <= TOLERANCE:
        return abs(float(value) - float(target))
    delta = abs((float(value) - float(target)) % period)
    return min(delta, period - delta)


def _spoke_half_layout_for_count(length, endpoint_clearance, spoke_spacing, count):
    if count < 1:
        raise LayoutGeometryError("Each offset half must have at least one spoke.")
    if count == 1:
        positions = [float(length) / 2.0]
        spare = float(length) - 2.0 * float(endpoint_clearance)
    else:
        spacing = (float(length) - 2.0 * float(endpoint_clearance)) / float(count - 1)
        if spacing + TOLERANCE < float(spoke_spacing):
            raise LayoutGeometryError("Spoke spacing constraints cannot be satisfied.")
        positions = [float(endpoint_clearance) + i * spacing for i in range(count)]
        spare = spacing - float(spoke_spacing)
    return {
        "length": float(length),
        "endpoint_clearance": float(endpoint_clearance),
        "spoke_spacing": float(spoke_spacing),
        "count": int(count),
        "positions": positions,
        "spare": max(0.0, float(spare)),
    }


def _nearest_edge_parameter(edge, point):
    first = float(edge.FirstParameter)
    last = float(edge.LastParameter)
    for getter in (
        lambda: edge.Curve.parameter(point),
        lambda: edge.Curve.parameter(point, first, last),
    ):
        try:
            parameter = float(getter())
            return max(min(first, last), min(max(first, last), parameter))
        except Exception:
            pass

    best_parameter = first
    best_error = None
    samples = 64
    for index in range(samples + 1):
        parameter = first + (last - first) * float(index) / float(samples)
        try:
            error = (edge.valueAt(parameter) - point).Length
        except Exception:
            continue
        if best_error is None or error < best_error:
            best_error = error
            best_parameter = parameter
    return best_parameter


def _edge_length_between(edge, first, parameter):
    try:
        return abs(float(edge.Curve.length(first, parameter)))
    except Exception:
        span = float(edge.LastParameter) - float(edge.FirstParameter)
        if math.isclose(span, 0.0, abs_tol=TOLERANCE):
            return 0.0
        return abs((float(parameter) - float(first)) / span) * float(edge.Length)


def _edge_line_samples(edge, start_distance, origin, line_normal):
    first = float(edge.FirstParameter)
    last = float(edge.LastParameter)
    if math.isclose(first, last, abs_tol=TOLERANCE):
        return []

    sample_count = max(24, min(240, int(float(getattr(edge, "Length", 0.0)) / 1.0) + 32))
    samples = []
    for index in range(sample_count + 1):
        parameter = first + (last - first) * float(index) / float(sample_count)
        try:
            point = edge.valueAt(parameter)
            signed = (point - origin).dot(line_normal)
            local_distance = _edge_length_between(edge, edge.FirstParameter, parameter)
        except Exception:
            continue
        samples.append(
            {
                "edge": edge,
                "parameter": parameter,
                "signed": signed,
                "point": point,
                "distance": start_distance + max(0.0, min(float(edge.Length), local_distance)),
            }
        )
    return samples


def _edge_line_sign_change_records(
    edge, start_distance, origin, direction, line_normal, samples, tolerance
):
    records = []
    for previous, current in zip(samples, samples[1:]):
        previous_signed = previous["signed"]
        current_signed = current["signed"]
        if abs(previous_signed) <= tolerance or abs(current_signed) <= tolerance:
            continue
        if (previous_signed < 0.0 and current_signed < 0.0) or (
            previous_signed > 0.0 and current_signed > 0.0
        ):
            continue
        point, distance = _bisect_edge_line_intersection(
            edge,
            start_distance,
            origin,
            line_normal,
            previous["parameter"],
            current["parameter"],
        )
        records.append(
            {
                "point": point,
                "distance": distance,
                "projection": (point - origin).dot(direction),
            }
        )

    return _unique_intersection_records(records, tolerance)


def _zero_sample_crossing_records(samples, origin, direction, tolerance):
    records = []
    if len(samples) < 3:
        return records

    for index, sample in enumerate(samples):
        if abs(sample["signed"]) > tolerance:
            continue

        previous = _nearest_nonzero_sample(samples, index, -1, tolerance)
        following = _nearest_nonzero_sample(samples, index, 1, tolerance)
        if previous is None or following is None:
            continue
        if (previous["signed"] < 0.0 and following["signed"] > 0.0) or (
            previous["signed"] > 0.0 and following["signed"] < 0.0
        ):
            records.append(
                {
                    "point": sample["point"],
                    "distance": sample["distance"],
                    "projection": (sample["point"] - origin).dot(direction),
                }
            )

    return _unique_intersection_records(records, tolerance)


def _nearest_nonzero_sample(samples, index, step, tolerance):
    count = len(samples)
    for offset in range(1, count):
        sample = samples[(index + step * offset) % count]
        if abs(sample["signed"]) > tolerance:
            return sample
    return None


def _bisect_edge_line_intersection(edge, start_distance, origin, line_normal, low, high):
    low = float(low)
    high = float(high)
    try:
        low_value = (edge.valueAt(low) - origin).dot(line_normal)
    except Exception:
        parameter = (low + high) / 2.0
        point = edge.valueAt(parameter)
        return point, start_distance + _edge_length_between(edge, edge.FirstParameter, parameter)

    for _ in range(48):
        mid = (low + high) / 2.0
        try:
            mid_value = (edge.valueAt(mid) - origin).dot(line_normal)
        except Exception:
            break
        if abs(mid_value) <= TOLERANCE:
            point = edge.valueAt(mid)
            return point, start_distance + _edge_length_between(edge, edge.FirstParameter, mid)
        if (low_value < 0.0 and mid_value < 0.0) or (
            low_value > 0.0 and mid_value > 0.0
        ):
            low = mid
            low_value = mid_value
        else:
            high = mid
    parameter = (low + high) / 2.0
    point = edge.valueAt(parameter)
    return point, start_distance + _edge_length_between(edge, edge.FirstParameter, parameter)


def _shape_tolerance(*shapes):
    scale = 0.0
    for shape in shapes:
        try:
            bbox = shape.BoundBox
            scale = max(
                scale,
                float(getattr(bbox, "XLength", 0.0)),
                float(getattr(bbox, "YLength", 0.0)),
                float(getattr(bbox, "ZLength", 0.0)),
                float(getattr(shape, "Length", 0.0)),
            )
        except Exception:
            pass
    return max(TOLERANCE * 100.0, scale * 1e-7, 1e-6)


def _line_solver_tolerance(shape):
    scale = 0.0
    try:
        bbox = shape.BoundBox
        scale = max(
            float(getattr(bbox, "XLength", 0.0)),
            float(getattr(bbox, "YLength", 0.0)),
            float(getattr(bbox, "ZLength", 0.0)),
            float(getattr(shape, "Length", 0.0)),
        )
    except Exception:
        pass
    return max(TOLERANCE * 10.0, scale * 1e-9, 1e-7)


def _point_list_tolerance(points):
    scale = 0.0
    for point in points:
        try:
            scale = max(scale, abs(float(point.x)), abs(float(point.y)), abs(float(point.z)))
        except Exception:
            pass
    return max(TOLERANCE * 100.0, scale * 1e-9, 1e-6)


def _intersection_shapes(shape_a, shape_b):
    shapes = []
    for maker in (
        lambda: shape_a.common(shape_b),
        lambda: shape_a.section(shape_b),
        lambda: shape_b.section(shape_a),
    ):
        try:
            shape = maker()
        except Exception:
            continue
        if shape is not None and not shape.isNull():
            shapes.append(shape)
    return shapes


def _collect_shape_points(shape, points):
    for vertex in getattr(shape, "Vertexes", []):
        try:
            points.append(vertex.Point)
        except Exception:
            pass
    for edge in getattr(shape, "Edges", []):
        try:
            points.append(edge.valueAt(edge.FirstParameter))
            points.append(edge.valueAt(edge.LastParameter))
        except Exception:
            pass


def _unique_points(points, tolerance=TOLERANCE):
    unique = []
    for point in points:
        if not any((point - existing).Length <= float(tolerance) for existing in unique):
            unique.append(point)
    return unique


def _unique_intersection_records(records, tolerance=TOLERANCE):
    unique = []
    total_length = None
    for record in records:
        duplicate = False
        for existing in unique:
            if (record["point"] - existing["point"]).Length <= float(tolerance):
                duplicate = True
                break
            if total_length is not None:
                distance = _circular_distance(record["distance"], existing["distance"], total_length)
                if distance <= float(tolerance):
                    duplicate = True
                    break
        if not duplicate:
            unique.append(record)
    return unique
