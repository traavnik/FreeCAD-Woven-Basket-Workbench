**Please note, this project is 100% AI generated. No code was touched by human (yet).**

# WovenBasketWB

FreeCAD 1.1.1 workbench package for parametric 2D woven basket layout helpers.

## Features

**Create Offset Circle Layout**

Creates a persistent `Part::FeaturePython` object from one closed Sketcher
wire. It offsets the source outline, samples equal arc-length positions, and
draws equal-diameter circle outlines. The panel reports offset path length,
source area, center of mass, and actual adjacent circle perimeter distance.

**Create Handle Layout**

Creates a separate handle reference object from the same kind of sketch. It
draws two adjustable handle circles at the furthest intersections between an
offset path and an adjustable handle line. The line angle, line offset, handle
circle diameter, circle visibility, center markers, center of mass marker, and
offset path visibility are editable.

**Create Spoke Layout**

Links to a `HandleLayout` and generates automatically counted spoke circles on
each split half of an independently offset spoke path. The layout supports
spoke diameter, minimum perimeter distance, signed handle clearance, odd/even
spoke parity, circle visibility, dotted half-path display, and x-shaped center
markers. The panel reports per-half counts, total count, half lengths, and
actual spoke perimeter distances for each half.

**Export Tiled PDF**

Exports selected layout objects and/or Sketcher sketches as true-scale vector
PDF pages. Large layouts are split across multiple pages with configurable
margins and overlap, page labels, and crosshair alignment markers. The export
task panel can preview page and margin outlines in the FreeCAD document while
the panel is open.

Positive offset values point toward the source sketch interior in all layout
tools. Use each tool's flip checkbox to reverse offset direction. Negative
layout offsets are intentionally rejected; signed handle clearance and signed
handle line offset are allowed.

## Install for FreeCAD

Copy the `WovenBasketWB` folder into your FreeCAD user `Mod` directory. Restart
FreeCAD after adding the workbench.

Typical Windows target:

```text
%APPDATA%\FreeCAD\v1-1\Mod\WovenBasketWB
```

## Install or Update from Git

Clone this repository manually, then run
[scripts/install-wovenbasketwb.ps1](scripts/install-wovenbasketwb.ps1) from the
clone. The script updates that cloned repository from `origin`, restarts itself
once if the script changed during the update, then copies only the
`WovenBasketWB` folder into FreeCAD's user `Mod` directory.

```powershell
git clone https://gitlab.com/group/project.git
cd project
.\scripts\install-wovenbasketwb.ps1
```

By default the script installs the newest Git tag as the latest release. If the
repository has no tags, it falls back to the remote default branch.

Update and install the currently checked-out branch instead:

```powershell
.\scripts\install-wovenbasketwb.ps1 -Ref current
```

Install a specific branch, tag, or commit:

```powershell
.\scripts\install-wovenbasketwb.ps1 -Ref "main"
.\scripts\install-wovenbasketwb.ps1 -Ref "v1.0.0"
```

The default FreeCAD target is:

```text
%APPDATA%\FreeCAD\v1-1\Mod\WovenBasketWB
```

Restart FreeCAD after installing or updating.

For a double-click launcher, copy or edit
[scripts/run-installer.cmd](scripts/run-installer.cmd) and set its `INSTALLER`
variable to the absolute path of `install-wovenbasketwb.ps1`.

## Use

1. Create a Sketcher sketch with exactly one closed normal wire.
2. Select the sketch.
3. Switch to the **Woven Basket** workbench.
4. Run **Create Offset Circle Layout** or **Create Handle Layout**.
5. To create spokes, select a `HandleLayout` object and run **Create Spoke
   Layout**.
6. Edit object parameters in the task panels. Existing layout objects can be
   reopened by double-clicking them in the tree.
7. Select one or more layout objects and optionally the source sketch, then run
   **Export Tiled PDF** to create a printable 1:1 tiled template.

## Toolbar

The toolbar contains separate icons for offset circles, handle layout, spoke
layout, and PDF export. Separators group the commands as:

```text
Offset Circle | Handle, Spoke | Export PDF
```

## Current Scope

This workbench outputs 2D layout/reference geometry only. It does not create
pads, pockets, cutouts, or solids.

PDF export flattens selected object shapes to document XY coordinates and uses
1 FreeCAD mm = 1 PDF mm. Arbitrary non-XY sketch planes are out of scope for the
current exporter.
