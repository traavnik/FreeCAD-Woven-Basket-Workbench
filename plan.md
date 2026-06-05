# WovenBasketWB Current Plan

## Summary

`WovenBasketWB` is a FreeCAD 1.1.1 workbench for parametric 2D woven basket
layout geometry. It provides persistent `Part::FeaturePython` layout objects
for offset circles, handle references, and spokes, plus a non-persistent tiled
PDF exporter for printing full-scale templates.

The workbench is intentionally 2D. It outputs layout/reference wires only and
does not create pads, pockets, cuts, holes, or solids.

## Package Structure

- `Init.py` and `InitGui.py` register the FreeCAD workbench.
- `commands.py` registers toolbar/menu commands:
  - `Create Offset Circle Layout`
  - `Create Handle Layout`
  - `Create Spoke Layout`
  - `Export Tiled PDF`
- `geometry.py` contains shared sketch, offset, intersection, sampling, marker,
  and spacing helpers.
- `offset_circle_layout.py`, `handle_layout.py`, and `spoke_layout.py` contain
  the persistent FeaturePython object proxies and view providers.
- `task_panel.py`, `handle_task_panel.py`, `spoke_task_panel.py`, and
  `tiled_pdf_task_panel.py` contain the task panel UIs.
- `tiled_pdf_export.py` contains the vector tiled PDF writer.
- `resources/icons/` contains command and object SVG icons.
- `scripts/install-wovenbasketwb.ps1` updates the manually cloned repository
  from `origin`, restarts itself if the script changed, and installs only the
  `WovenBasketWB` folder into FreeCAD's user `Mod` directory.

## Shared Geometry Rules

- Source sketches must be Sketcher sketches with exactly one closed normal
  non-construction wire.
- The source wire is converted to a face for area, center of mass, and inside
  offset direction detection.
- Positive layout offsets always mean toward the source sketch interior.
- Flip checkboxes reverse the offset direction.
- Negative layout offsets are rejected because the same result is available
  through Flip.
- Offset paths and spoke half paths are displayed as dotted geometry.
- Circle center markers are optional. Handle and spoke center markers are
  x-shaped; center-of-mass markers remain plus-shaped.

## Offset Circle Layout

Persistent object type: `WovenBasketWB::OffsetCircleLayout`

Main properties:

- `SourceSketch`
- `Offset`
- `Flip`
- `CircleDiameter`
- `Count`
- `Phase`
- `ShowCircles`
- `ShowOffsetPath`
- `ShowCircleCenters`
- `ShowCenterOfMass`

Read-only results:

- `OffsetPathLength`
- `CirclePerimeterDistance`
- `SourceArea`
- `SourceCenterOfMass`
- `LastError`

Behavior:

- Builds one directional offset path from the source sketch.
- Places `Count` equal-diameter circle outlines at equal arc-length intervals.
- Applies `Phase` as an arc-length shift around the closed offset path.
- Reports actual adjacent circle perimeter distance as:
  `OffsetPathLength / Count - CircleDiameter`.
- The perimeter distance is signed: positive gap, zero touching, negative
  overlap.

## Handle Layout

Persistent object type: `WovenBasketWB::HandleLayout`

Main properties:

- `SourceSketch`
- `Offset`
- `Flip`
- `HandleAngle`
- `LineOffset`
- `HandleCircleDiameter`
- `ShowHandleLine`
- `ShowCircles`
- `ShowCircleCenters`
- `ShowCenterOfMass`
- `ShowOffsetPath`

Read-only results:

- `OffsetPathLength`
- `SourceArea`
- `SourceCenterOfMass`
- `HandlePointA`
- `HandlePointB`
- `HandlePathDistanceA`
- `HandlePathDistanceB`
- `HandleDirection`
- `HandleNormal`
- `HandleLineOrigin`
- `LastError`

Behavior:

- Builds the same kind of source face and directional offset path as Offset
  Circle Layout.
- Defines a handle line from `HandleAngle` and signed `LineOffset` relative to
  the source center of mass.
- Intersects the handle line with the offset path.
- Chooses the two furthest intersections along the handle direction.
- Draws two handle circle outlines, an optional connecting handle line, optional
  x-shaped centers, optional center-of-mass marker, and optional dotted offset
  path.

## Spoke Layout

Persistent object type: `WovenBasketWB::SpokeLayout`

Main properties:

- `HandleLayout`
- `SpokeOffset`
- `SpokeFlip`
- `SpokeCircleDiameter`
- `MinimumPerimeterDistance`
- `HandleClearance`
- `SpokeParity`
- `ShowCircles`
- `ShowHalfPaths`
- `ShowCircleCenters`

Read-only results:

- `HalfACount`
- `HalfBCount`
- `TotalSpokeCount`
- `HalfALength`
- `HalfBLength`
- `HalfASpokePerimeterDistance`
- `HalfBSpokePerimeterDistance`
- `LastError`

Behavior:

- Links to an existing `HandleLayout`.
- Reuses the linked handle source sketch and handle line parameters.
- Builds an independently offset spoke path using `SpokeOffset` and
  `SpokeFlip`.
- Intersects the handle line with the spoke offset path, then splits the closed
  path into two arc-length halves.
- Computes the maximum valid spoke count for each half while respecting:
  - spoke-to-spoke center distance >=
    `SpokeCircleDiameter + MinimumPerimeterDistance`
  - handle-to-spoke endpoint clearance based on handle radius, spoke radius,
    minimum perimeter distance, and signed `HandleClearance`
- Applies odd/even `SpokeParity` across generated spokes only, excluding the two
  handle circles.
- Never reduces a half below one spoke for parity adjustment.
- Allows negative `HandleClearance`; effective endpoint clearance is clamped at
  zero so generated spokes stay on their half path.
- Reports actual spoke-to-spoke perimeter distance for each half. If a half has
  fewer than two spokes, the UI shows `n/a`.

## Tiled PDF Export

Command: `Export Tiled PDF`

Behavior:

- Exports currently selected WovenBasket layout objects and/or Sketcher
  sketches.
- Uses selected objects' current `Shape`; display toggles therefore determine
  what geometry is included.
- Uses true scale: `1 FreeCAD mm = 1 PDF mm`.
- Flattens sampled edge geometry to document XY coordinates.
- Supports paper presets `A4`, `A3`, `A2`, `Letter`, and `Tabloid`.
- Supports portrait/landscape orientation, per-side margins, and uniform
  overlap.
- Tiles large geometry using printable area minus margins.
- Adds page labels and crosshair alignment markers in actual overlap zones.
- Merges corner markers when adjacent horizontal and vertical overlaps meet.
- Does not draw a page-border rectangle in the PDF output.
- Shows temporary page and dotted margin preview objects in FreeCAD while the
  export task panel is open.

Current exporter limitation:

- Arbitrary non-XY sketch planes are out of scope. Exported geometry is flattened
  to document XY.

## UI Behavior

- Task panels support live preview with debounced updates.
- Spin boxes are focus-aware for wheel input.
- New-object Cancel removes the preview object.
- Existing-object Cancel restores a property snapshot.
- Double-clicking `OffsetCircleLayout`, `HandleLayout`, or `SpokeLayout`
  reopens its editor.
- The workbench toolbar uses separate icons for offset circles, handle layout,
  spoke layout, and PDF export.
- Toolbar/menu separators group commands as:
  `Offset Circle | Handle, Spoke | Export PDF`.

## Test Plan

- Offset Circle Layout:
  - rectangle and circle sketches
  - phase movement
  - flip direction
  - dotted offset path
  - circle visibility and center marker toggles
  - signed circle perimeter distance reporting

- Handle Layout:
  - rectangle and slot sketches
  - angle and line offset changes
  - positive/negative line offset
  - offset flip behavior
  - two furthest handle intersections
  - handle circle, center, center-of-mass, and dotted path toggles

- Spoke Layout:
  - linked handle changes update spokes
  - independent spoke offset and flip
  - odd/even parity
  - minimum perimeter distance changes count and spacing
  - positive and negative handle clearance
  - per-half count, length, and perimeter distance reporting
  - multi-edge slot sketches avoid wrong-node snapping

- PDF Export:
  - one-page and multi-page exports
  - selected source sketch included when selected
  - margins and overlap change tile count
  - alignment markers appear only where actual overlaps exist
  - no page outline is drawn inside PDF pages
  - printed or measured PDF output is 1:1 scale

- Persistence:
  - save/reopen `.FCStd`
  - recompute restored objects
  - double-click restored objects to reopen editors
  - existing objects pick up newly added properties after recompute

## Assumptions

- Target FreeCAD version is 1.1.1.
- Source sketches are planar and contain one simple closed outer loop.
- Generated circles are 2D layout wires only.
- Units follow the active FreeCAD document units.
- The workbench folder can be copied into FreeCAD's user `Mod` directory.
- The installer script treats the newest Git tag as the latest release by
  default, falls back to the remote default branch if no tags exist, and also
  supports installing the current branch or an explicit ref.
