"""
geometry_template.py
The "plate-and-holes" parametric template: the one deterministic
pattern every real design task has fit so far (see
docs/design-agent-spec.md's 2026-12-19 resolution). Computes plate +
hole geometry from a grounded component envelope, and runs the
offline pre-flight checks before any live Fusion session is ever
opened.

Nothing in this file calls fusion_mcp_execute or touches a live
session -- that's intentionally a separate step
(agent/design_agent.py), so this logic is fully unit-testable without
Fusion open.
"""
from dataclasses import dataclass, field
import os

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


# ---- Stated template defaults (grounded where possible, flagged where
# they are genuinely new conservative defaults rather than measurements) ----

# Panel-mount margin: generic flat-panel mount target has no stated margin
# rule anywhere in this project's docs -- the one existing build (SG90
# bracket v1) picked 44x24mm ad hoc against a 31.8x12.5mm footprint, which
# works out to asymmetric, non-round margins (6.1mm / 5.75mm), not a
# formula. This is a NEW stated default, not a reverse-engineered match to
# that build -- same "commonly-cited conservative default, flag as
# adjustable" discipline used for the FDM tolerance policy.
DEFAULT_MARGIN_MM = 6.0

# Corner panel-mount hole inset from each plate edge. This one IS carried
# forward from the proven build_and_verify.py script (4mm inset), not a
# new invention.
DEFAULT_CORNER_INSET_MM = 4.0

# Clearance hole diameter for M3, per the FDM hole-tolerance policy
# resolved 2026-12-19 (docs/design-agent-first-task.md).
M3_CLEARANCE_HOLE_MM = 3.4

# Default plate thickness. Carried forward from the proven build
# (build_and_verify.py / sg90_bracket_v1.f3d both used 3mm). Flagged as a
# default, not validated against any stated minimum-thickness rule for
# FDM structural parts -- that would need its own grounded policy if a
# future part needs to bear real load.
DEFAULT_PLATE_THICKNESS_MM = 3.0

# Minimum wall thickness (edge of hole to edge of plate, or hole to hole)
# for FDM. Conservative default consistent with general FDM design
# guidance cited for the hole-tolerance policy (sources discussed holes in
# the 0.2-0.5mm oversize range and general wall-thickness guidance in the
# ~1-2mm range for small parts) -- not a measurement, a stated default,
# same as the margin above. Flag for review once a specific
# printer/filament is tested, same caveat as the hole-tolerance policy.
MIN_WALL_THICKNESS_MM = 1.2


class ComponentNotGroundedError(Exception):
    """Raised when a named component has no component_reference/*.yaml --
    this is an ESCALATE condition (missing reference is a data problem,
    not an improvise opportunity), never a silent fallback."""


@dataclass
class ComponentEnvelope:
    name: str
    reference_doc: str
    footprint_length_mm: float
    footprint_width_mm: float
    hole_spacing_mm: float
    screw_size: str


def load_component_envelope(component_dir: str, component_name: str) -> ComponentEnvelope:
    """Looks up a component's grounded numeric envelope from its
    component_reference/*.yaml sidecar. Matches by the yaml's own
    'component' field containing component_name as a substring (case
    insensitive) -- exact filename matching would be more rigid than the
    intake form's free-text electronics_components[].name field allows.

    Raises ComponentNotGroundedError if no matching .yaml is found --
    this is the "escalate, don't improvise" path. It does NOT fall back
    to the .md prose or to model knowledge of the part.
    """
    if yaml is None:
        raise RuntimeError("pyyaml is required to load component_reference/*.yaml")

    if not os.path.isdir(component_dir):
        raise ComponentNotGroundedError(
            f"component_reference directory not found: {component_dir}"
        )

    candidates = []
    needle = component_name.lower()
    for fname in sorted(os.listdir(component_dir)):
        if not fname.endswith(".yaml"):
            continue
        path = os.path.join(component_dir, fname)
        with open(path) as f:
            data = yaml.safe_load(f)
        if not data:
            continue
        # Match against explicit match_keys (stable identifying phrases
        # the registry itself states), falling back to the full
        # 'component' string for registry entries that don't have
        # match_keys yet. Checks both directions (key-in-name and
        # name-in-key) since intake-form free text and the registry's
        # own wording don't always nest the same way -- found necessary
        # after a real test against actual (not synthetic) intake data.
        keys = data.get("match_keys") or [data.get("component", "")]
        if any(
            k and (k.lower() in needle or needle in k.lower())
            for k in keys
        ):
            candidates.append((path, data))

    if not candidates:
        raise ComponentNotGroundedError(
            f"No component_reference/*.yaml found matching '{component_name}'. "
            f"A referenced component with no grounded envelope is a data "
            f"problem -- write the .yaml (and its backing .md) before "
            f"retrying, don't estimate the envelope."
        )
    if len(candidates) > 1:
        raise ComponentNotGroundedError(
            f"'{component_name}' matched more than one component_reference "
            f"entry ({[c[0] for c in candidates]}) -- ambiguous, needs a "
            f"human to disambiguate rather than the script guessing."
        )

    path, data = candidates[0]
    env = data["envelope_mm"]
    mount = data["mounting"]
    return ComponentEnvelope(
        name=data["component"],
        reference_doc=data.get("reference_doc", path),
        footprint_length_mm=float(env["footprint_length"]),
        footprint_width_mm=float(env["footprint_width"]),
        hole_spacing_mm=float(mount["hole_spacing_mm"]),
        screw_size=str(mount.get("screw_size", "")),
    )


@dataclass
class HoleSpec:
    label: str
    x_mm: float  # relative to plate center
    y_mm: float
    diameter_mm: float


@dataclass
class PlateGeometry:
    plate_x_mm: float
    plate_y_mm: float
    plate_z_mm: float
    holes: list[HoleSpec] = field(default_factory=list)


def compute_plate_and_holes(
    envelope: ComponentEnvelope,
    margin_mm: float = DEFAULT_MARGIN_MM,
    corner_inset_mm: float = DEFAULT_CORNER_INSET_MM,
    hole_diameter_mm: float = M3_CLEARANCE_HOLE_MM,
    plate_thickness_mm: float = DEFAULT_PLATE_THICKNESS_MM,
) -> PlateGeometry:
    """The deterministic formula: plate sized to component footprint +
    margin on all sides, 2 component mounting holes at the component's
    grounded spacing (centered), 4 corner panel-mount holes inset from
    each edge. This is the ONE template every real design task has fit
    so far -- see docs/design-agent-spec.md."""
    plate_x = envelope.footprint_length_mm + 2 * margin_mm
    plate_y = envelope.footprint_width_mm + 2 * margin_mm

    half_spacing = envelope.hole_spacing_mm / 2.0
    holes = [
        HoleSpec("servo_hole_left", -half_spacing, 0.0, hole_diameter_mm),
        HoleSpec("servo_hole_right", half_spacing, 0.0, hole_diameter_mm),
    ]

    half_x = plate_x / 2.0
    half_y = plate_y / 2.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx = sx * (half_x - corner_inset_mm)
            cy = sy * (half_y - corner_inset_mm)
            label = f"corner_{'l' if sx < 0 else 'r'}{'b' if sy < 0 else 't'}"
            holes.append(HoleSpec(label, cx, cy, hole_diameter_mm))

    return PlateGeometry(
        plate_x_mm=plate_x, plate_y_mm=plate_y, plate_z_mm=plate_thickness_mm, holes=holes
    )


@dataclass
class PreflightResult:
    passed: bool
    failures: list[str] = field(default_factory=list)


def preflight_check(
    geom: PlateGeometry, min_wall_mm: float = MIN_WALL_THICKNESS_MM
) -> PreflightResult:
    """Hard, deterministic checks -- no Fusion, no LLM. Every failure
    names the specific constraint and a concrete fix, per
    docs/design-agent-spec.md's 'one correction round, not a restart'
    requirement."""
    failures: list[str] = []
    half_x = geom.plate_x_mm / 2.0
    half_y = geom.plate_y_mm / 2.0

    # 1. Every hole fully within the plate, with at least min_wall_mm of
    #    material between the hole edge and the plate edge.
    for h in geom.holes:
        r = h.diameter_mm / 2.0
        edge_x = half_x - abs(h.x_mm) - r
        edge_y = half_y - abs(h.y_mm) - r
        if edge_x < min_wall_mm:
            failures.append(
                f"{h.label}: only {edge_x:.2f}mm of wall to the X edge "
                f"(need >= {min_wall_mm}mm) -- increase plate_x_mm by at "
                f"least {2 * (min_wall_mm - edge_x):.2f}mm, or move this "
                f"hole toward center."
            )
        if edge_y < min_wall_mm:
            failures.append(
                f"{h.label}: only {edge_y:.2f}mm of wall to the Y edge "
                f"(need >= {min_wall_mm}mm) -- increase plate_y_mm by at "
                f"least {2 * (min_wall_mm - edge_y):.2f}mm, or move this "
                f"hole toward center."
            )

    # 2. No two holes overlap, and at least min_wall_mm of material between
    #    any two holes.
    for i in range(len(geom.holes)):
        for j in range(i + 1, len(geom.holes)):
            a, b = geom.holes[i], geom.holes[j]
            dist = ((a.x_mm - b.x_mm) ** 2 + (a.y_mm - b.y_mm) ** 2) ** 0.5
            min_dist = (a.diameter_mm / 2.0) + (b.diameter_mm / 2.0) + min_wall_mm
            if dist < min_dist:
                failures.append(
                    f"{a.label} and {b.label}: centers are {dist:.2f}mm apart, "
                    f"need >= {min_dist:.2f}mm (hole radii + {min_wall_mm}mm "
                    f"wall) -- move one hole or reduce hole diameter."
                )

    return PreflightResult(passed=(len(failures) == 0), failures=failures)
