"""
design_spec_schema.py
Validates a design_specs/*.json file (the intake-form output format,
see docs/design-intake-form-spec.md) before design_agent.py does
anything with it. Same role as agent/spec_schema.py for the coder
agent: a strict contract so everything downstream gets clean input.

This does NOT compute geometry or touch component_reference/*.yaml --
that's geometry_template.py. This only checks the spec document
itself is well-formed and complete enough to proceed.
"""
from dataclasses import dataclass, field


@dataclass
class DimensionEntry:
    label: str
    value: str
    unit: str
    tolerance: str = ""


@dataclass
class ElectronicsComponent:
    name: str
    note: str = ""


@dataclass
class DesignSpec:
    project_name: str
    description: str
    application: str
    manufacturing_method: str
    dimensions: list[DimensionEntry] = field(default_factory=list)
    tolerance_policy: str = ""
    budget: str = ""
    electronics_components: list[ElectronicsComponent] = field(default_factory=list)
    reference_image_data: str | None = None
    notes: str = ""
    status: str = "awaiting_confirmation_sketch"

    @staticmethod
    def from_dict(d: dict) -> "DesignSpec":
        dims = [
            DimensionEntry(
                label=x.get("label", ""),
                value=x.get("value", ""),
                unit=x.get("unit", ""),
                tolerance=x.get("tolerance", ""),
            )
            for x in d.get("dimensions", [])
        ]
        comps = [
            ElectronicsComponent(name=x.get("name", ""), note=x.get("note", ""))
            for x in d.get("electronics_components", [])
        ]
        return DesignSpec(
            project_name=d.get("project_name", ""),
            description=d.get("description", ""),
            application=d.get("application", ""),
            manufacturing_method=d.get("manufacturing_method", ""),
            dimensions=dims,
            tolerance_policy=d.get("tolerance_policy", ""),
            budget=d.get("budget", ""),
            electronics_components=comps,
            reference_image_data=d.get("reference_image_data"),
            notes=d.get("notes", ""),
            status=d.get("status", "awaiting_confirmation_sketch"),
        )

    def validate(self) -> list[str]:
        """Returns a list of problems; empty list means the spec is valid
        enough to attempt component resolution. This does NOT check that
        named components actually have a component_reference/*.yaml --
        that's a separate, escalation-worthy failure handled in
        geometry_template.py, not a schema problem."""
        problems = []
        if not self.project_name.strip():
            problems.append("project_name must not be empty")
        if not self.description.strip():
            problems.append("description must not be empty")
        if not self.application.strip():
            problems.append("application must not be empty")
        if not self.manufacturing_method.strip():
            problems.append(
                "manufacturing_method must not be empty (required per "
                "docs/design-intake-form-spec.md -- it materially changes "
                "the design)"
            )
        if not self.dimensions:
            problems.append(
                "at least one hard dimension is required -- a design spec "
                "with zero stated dimensions is exactly the 'agent invents "
                "facts from memory' failure mode this project exists to "
                "prevent"
            )
        if not self.electronics_components:
            # Not an error by itself (a pure structural bracket might have
            # none, per docs/design-intake-form-spec.md), but the
            # plate-and-holes template below requires exactly one named
            # component to mount. Caller decides whether that's fatal for
            # the specific template being used.
            pass
        return problems
