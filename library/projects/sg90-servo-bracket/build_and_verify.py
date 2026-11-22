"""
SG90 bracket — reusable build script, with a real numeric self-check.

Status: DESIGNED, NOT YET RUN. This turns session 7's ad-hoc
interactive build into a saved, repeatable script, and fixes the one
open gap from that session (PROVENANCE.md: "NOT confirmed" dimension
self-check).

## Why this exists
Session 7 wrote the bounding-box check into a `global result` string
inside the SAME execute call that built the geometry, and the
Fusion MCP connector's response message came back empty for that
value twice in a row (build run and cleanup/export run). The working
hypothesis in docs/design-agent-first-task.md item 3 was "find a
different way to read dimensions back out ... rather than trusting
the same mechanism that already failed."

This script does that by not trusting the message-capture channel at
all for verification. It writes the measured bounding box to a small
JSON sidecar file next to the exported .f3d, using plain file I/O --
the same "file existence/size" channel that DID work reliably in
session 7 (confirmed via direct filesystem check after export). If
the execute call's message field happens to surface the dict too,
that's a bonus, not the proof -- the sidecar file is.

## How to actually run this (requires a live session)
1. User opens Fusion 360 on their own machine and connects the
   Autodesk Fusion MCP connector (Settings -> Connectors -> Desktop,
   local port 27182) -- same connector used in session 7.
2. In a session with that connector live, call fusion_mcp_execute
   with featureType "script" and this file's body as the script,
   entry point `run(context)` per the real API facts recorded in
   PROVENANCE.md (context is None, coordinates to Point3D.create are
   in cm, Component.name on the root component can't be renamed,
   etc.).
3. After it returns, read back
   <export_dir>/sg90_bracket_v1_dims.json from the user's filesystem
   (via the device bridge, or ask the user to share it) and compare
   against EXPECTED below. That comparison is the actual self-check --
   do not treat a clean script return as success by itself; read the
   file.
4. Record the outcome (matched / mismatched / file never appeared) in
   PROVENANCE.md before updating this project's status anywhere else.
   A script existing is not the same as it having been run.

## What this does NOT fix
This is a verification-channel fix (how a result gets read back), not
an FDM-tolerance fix -- hole diameters below are still the
un-adjusted 3.4mm M3-clearance size from the original build (see
docs/design-agent-first-task.md item 4, still open). Don't read a
passing dimension check here as "tolerance is handled" -- it isn't.
"""

import json
import os

EXPECTED = {
    "plate_x_mm": 44.0,
    "plate_y_mm": 24.0,
    "plate_z_mm": 3.0,
}

# Where the .f3d and the sidecar JSON get written. Adjust to match
# wherever the user keeps this project locally -- session 7 exported
# to the path that was later `git mv`'d into
# library/projects/sg90-servo-bracket/. This script does not assume a
# path; set it explicitly before running.
EXPORT_DIR = None  # e.g. r"C:\Users\<you>\...\EngDept\library\projects\sg90-servo-bracket"
F3D_NAME = "sg90_bracket_v1_rebuild.f3d"  # deliberately not overwriting the original
DIMS_NAME = "sg90_bracket_v1_rebuild_dims.json"


def run(context):
    import adsk.core
    import adsk.fusion

    if not EXPORT_DIR:
        print("EXPORT_DIR not set -- aborting before touching Fusion. "
              "Set it to a real local directory and re-run.")
        return

    app = adsk.core.Application.get()
    design = app.activeProduct
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    doc.name = "sg90_bracket_rebuild"

    design = adsk.fusion.Design.cast(app.activeProduct)
    root = design.rootComponent

    sketches = root.sketches
    xy_plane = root.xYConstructionPlane
    sketch = sketches.add(xy_plane)

    # Outer rectangle: 44 x 24 mm, centered on origin.
    lines = sketch.sketchCurves.sketchLines
    hw = adsk.core.ValueInput.createByString("22 mm")  # half-width, informational
    p0 = adsk.core.Point3D.create(-2.2, -1.2, 0)
    p1 = adsk.core.Point3D.create(2.2, 1.2, 0)
    lines.addTwoPointRectangle(p0, p1)

    circles = sketch.sketchCurves.sketchCircles
    r_clearance_cm = 0.17  # 3.4mm diameter -> 1.7mm radius -> 0.17cm

    # 2 servo mounting holes, 22.4mm spacing, centered on origin.
    circles.addByCenterRadius(adsk.core.Point3D.create(-1.12, 0, 0), r_clearance_cm)
    circles.addByCenterRadius(adsk.core.Point3D.create(1.12, 0, 0), r_clearance_cm)

    # 4 corner panel-mount holes, inset 4mm from each edge.
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * (2.2 - 0.4)
            cy = sy * (1.2 - 0.4)
            circles.addByCenterRadius(adsk.core.Point3D.create(cx, cy, 0), r_clearance_cm)

    # Find the compound profile (rectangle minus all 6 holes): the one
    # with profileLoops.count == 7 (1 outer + 6 hole loops), per the
    # real API fact recorded in PROVENANCE.md for the N-hole case.
    target_profile = None
    for i in range(sketch.profiles.count):
        prof = sketch.profiles.item(i)
        if prof.profileLoops.count == 7:
            target_profile = prof
            break
    if target_profile is None:
        print("Could not find the 7-loop compound profile -- aborting.")
        return

    extrudes = root.features.extrudeFeatures
    ext_input = extrudes.createInput(target_profile, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
    distance = adsk.core.ValueInput.createByString("3 mm")
    ext_input.setDistanceExtent(False, distance)
    extrude = extrudes.add(ext_input)

    body = extrude.bodies.item(0)
    bbox = body.boundingBox
    # Fusion internal units are cm; convert to mm.
    measured = {
        "plate_x_mm": round((bbox.maxPoint.x - bbox.minPoint.x) * 10, 3),
        "plate_y_mm": round((bbox.maxPoint.y - bbox.minPoint.y) * 10, 3),
        "plate_z_mm": round((bbox.maxPoint.z - bbox.minPoint.z) * 10, 3),
    }

    export_mgr = design.exportManager
    f3d_path = os.path.join(EXPORT_DIR, F3D_NAME)
    f3d_options = export_mgr.createFusionArchiveExportOptions(f3d_path)
    export_mgr.execute(f3d_options)

    tol_mm = 0.05
    mismatches = {
        k: {"expected": EXPECTED[k], "measured": measured[k]}
        for k in EXPECTED
        if abs(EXPECTED[k] - measured[k]) > tol_mm
    }

    result_record = {
        "expected_mm": EXPECTED,
        "measured_mm": measured,
        "mismatches": mismatches,
        "pass": len(mismatches) == 0,
        "f3d_path": f3d_path,
    }

    dims_path = os.path.join(EXPORT_DIR, DIMS_NAME)
    # This file write is the actual self-check channel -- not the
    # `result` string below, which session 7 showed is unreliable.
    with open(dims_path, "w") as f:
        json.dump(result_record, f, indent=2)

    doc.close(False)

    print(f"Wrote dims sidecar to {dims_path}: {result_record}")
    global result
    result = json.dumps(result_record)
