# Design (3D Mechanical) Agent — Spec v1

Second node in the engineering department (coder → **design** →
manufacturing engineering). Per this project's sequencing discipline,
this doesn't start until the coder agent has a real, re-verified
track record — it now does (sessions 8 and 10, both re-run and
confirmed on 2026-12-19).

## Resolved: script, not an LLM agent (2026-12-19)
`docs/design-agent-first-task.md` left this explicitly open. Decision:
**a plain, deterministic parametric script, not an Agent-SDK/LLM-based
agent** — same "does this need to be an agent, or just a script"
question the coder agent asked and answered, here answered the other
way.

Reasoning: every real design task to date (the SG90 bracket, built in
session 7 and scripted/verified in session 10) fits one deterministic
pattern — known component footprint + generic flat-panel mount →
plate sized to footprint + margin, N clearance holes at known
spacing, extrude to thickness. That's a formula, not something
needing an LLM's judgment. A script also makes the pre-flight checks
below possible as hard, provable constraints rather than an LLM's
best guess — strictly stronger verification for less complexity.

**Revisit this if a future part doesn't fit the template** — the
still-blocked moisture sensor bracket may turn out to need genuinely
different geometry (a housing shape, not a flat plate), in which case
this decision gets re-opened for that case specifically. Don't build
LLM-based flexibility speculatively ahead of a proven need for it.

## Role (one line)
Generates a 3D mechanical part's `.f3d` from a structured design-spec
JSON, grounded in real component reference data, with every
dimensional constraint checked offline before the live Fusion session
ever opens.

## Scope — hard boundaries
**In scope:**
- Consume `design_specs/*.json` (the intake-form output format,
  `docs/design-intake-form-spec.md`).
- Ground every component dimension in `component_reference/*.md` —
  never from model memory, same non-negotiable rule as the coder
  agent's `hardware_reference/*.md`.
- Compute geometry via the plate-and-holes template (or whatever
  template a future part-type adds) and validate it offline — see
  "Pre-flight checks" below — before touching Fusion.
- Drive the live Fusion MCP connector (`fusion_mcp_execute`) to
  actually build, export `.f3d`, and read back real dimensions via
  the sidecar-JSON method proven in session 10.

**Explicitly out of scope:**
- Deciding what to build, or interpreting vague/conversational
  intent — that's the intake form's job, upstream of this script.
- 3D printing, purchasing, or any physical action — human-gated,
  same non-negotiable rule as the rest of this project.
- Code/firmware generation — the coder agent's job.
- Self-certifying its own output as correct — the pre-flight check
  and the post-build dimensional verification are both mandatory, not
  optional confirmations.

## Inputs (contract)
- A `design_specs/*.json` file matching the intake form's schema.
- The grounded component envelope from `component_reference/*.md` for
  every named component — a referenced component with no doc is a
  data problem (escalate), not something to estimate.
- The stated (or defaulted, per the 2026-12-19 FDM tolerance policy in
  `docs/design-agent-first-task.md`) tolerance value.

## Outputs (contract)
- `.f3d` file.
- A dims sidecar JSON (expected vs. measured, mismatches, pass/fail) —
  read back from disk independently, never trusted from the execute
  call's return message alone (session 7 showed that channel can
  silently return empty).
- A manifest: which component_reference docs were used, which
  pre-flight checks ran and their results, any assumption made because
  the spec left something unspecified.

## New: schema validator (first thing that runs, before any geometry)
Mirrors `agent/spec_schema.py` for the coder agent. Checks, before
anything else:
- Every required intake-form field is present.
- Every named component has a `component_reference/*.md` doc — if not,
  STATUS: ESCALATE naming the missing doc, don't estimate the
  component's envelope.
- A tolerance policy is present or the 2026-12-19 default applies
  (and is stated explicitly in the manifest, not silently assumed).

## New: known-component shortcut
Once a component has a `component_reference/*.md` doc, later designs
reusing it only need to name it — never re-specify its dimensions.
This is the direct answer to "what do I have to remember for every
design": you hand-measure a given real-world part exactly once.
First use of a new/unmeasured component still requires full
dimensions in the intake JSON, same as today.

## New: offline geometry pre-flight check (mandatory, before Fusion opens)
The actual fix for "minor issue discovered → rebuild the whole
project in a live session." Before `fusion_mcp_execute` is ever
called, the script checks, in plain code, with the real numbers:
- Do all holes fit entirely within the plate, with real margin (no
  computed hole intersecting an edge)?
- Do any holes overlap each other?
- Is the wall thickness around every hole at least the project's
  stated FDM minimum (grounded, not guessed, same as hole-diameter
  tolerance)?
- Does the plate footprint actually clear the named component's
  grounded envelope?

On failure: report exactly which check failed and the specific
field/value that would fix it (e.g. "hole at (22.4, 0) overlaps plate
edge by 1.2mm — increase plate_x_mm by at least 2.4mm or move the
hole"), then stop. **One correction round, not a restart**: the human
fixes the named field(s) in the JSON, the pre-flight check re-runs
(still fully offline), and only a clean pass proceeds to Fusion.

## Verification gate (mandatory, post-build)
Same discipline as `compile_check` for the coder agent: the script
cannot mark itself PASS from its own execute-call return message.
After build + export, independently read the dims sidecar JSON off
disk (via the device bridge or directly, whichever the live session
has) and compare against the spec's expected values. Only a confirmed
on-disk match is PASS.

## Escalation triggers — stop and ask, don't guess
- A named component has no `component_reference/*.md` doc.
- The intake JSON is missing a required field the schema validator
  checks for.
- The design doesn't fit the plate-and-holes template at all (a
  genuinely different shape) — this is the signal to revisit the
  script-vs-LLM decision above for that specific case, not to force
  the template.
- Pre-flight check fails after one correction round and still fails —
  escalate rather than looping; this mirrors the coder agent's
  retry-cap-then-escalate rule.

## Relationship to other agents / the orchestrator
Same pattern as the coder agent: doesn't talk to manufacturing
engineering or any other role directly. Routes through the
orchestrator once one exists — not yet, per this project's
sequencing discipline (don't build the orchestrator before the
components under it are proven).

## Success criteria
Given a new, previously-unseen design-spec JSON for a part that fits
the plate-and-holes template, the script produces a `.f3d` whose
independently-verified dimensions match the spec within the stated
tolerance, with zero live-session back-and-forth caused by a
pre-flight-catchable mistake (overlap, out-of-bounds hole, insufficient
wall thickness). Re-run periodically on new parts, same "one past
success isn't an ongoing guarantee" discipline as the rest of this
project.

## Sequencing note
Build the schema validator and offline pre-flight check first — they
need no live Fusion session to develop or test, unlike everything
else this agent does. Only wire up the actual `fusion_mcp_execute`
build step once those are solid, reusing `build_and_verify.py`'s
proven sidecar-JSON verification pattern rather than re-inventing it.

## Implementation status (this repo)
Schema validator, component-envelope registry, plate-and-holes
geometry template, and offline pre-flight check are implemented and
tested (`agent/design_spec_schema.py`, `agent/geometry_template.py`,
`agent/design_agent.py`, `component_reference/sg90_servo.yaml`) --
see PROGRESS.md's "Session 11 (2026-12-19)" entry for what was
actually run, including a deliberately-broken case, a
missing-component case, and a real matching bug found and fixed
against the real promoted intake file (not just a synthetic test).

**Not yet done:** the live-Fusion build step. On `STATUS: PASS`,
`design_agent.py` writes a ready-to-run Fusion script to
`generated/<slug>_build.py` -- this has NOT yet been executed via
`fusion_mcp_execute` in a live session, and its sidecar-JSON output
has NOT yet been independently verified off disk. That's the actual
next step, reusing `library/projects/sg90-servo-bracket/
build_and_verify.py`'s proven verification pattern (which the
generated script already embeds).

Only one component (`sg90_servo`) has a registry `.yaml` entry so
far; any other component will correctly `STATUS: ESCALATE` until it
gets one too. Multi-component mounts are out of scope for the
current template and also `STATUS: ESCALATE`.
