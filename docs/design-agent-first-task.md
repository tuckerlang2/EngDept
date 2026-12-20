# Design/3D agent — first task scoping (not yet a spec)

Step 3 of the original plan: before writing the design/3D agent's
code or system prompt, figure out its first real task and what data
it needs. This doc is that scoping work. It is explicitly NOT yet a
buildable spec — see "Status" below. Compare
`docs/primary-coder-agent-spec.md` for what a completed spec for this
agent should eventually look like once this doc's blocker clears.

## Status: first draft actually built live in Fusion (2026-10-31,
session 7) — output format resolved, verification gate still open
A first bracket (44x24x3mm plate, 2 servo holes at 22.4mm spacing + 4
corner panel-mount holes, all M3-clearance) was built live and
exported as `.f3d` — now organized at
`library/projects/sg90-servo-bracket/` (see `docs/library-spec.md`),
containing the output file, `PROVENANCE.md` (full detail, dimensions,
what was/wasn't verified) and `metadata.yaml`. This resolves the output-format
question (below) but this is **one interactive build, not a
repeatable agent** — see "Architecture conclusion" and "Still open"
below before treating step 3 as proven the way steps 1-2 are.

## Chosen first task
A mounting bracket for an SG90 micro servo (the specific part in
`component_reference/sg90_servo.md` — "Beffkkip 10Pcs SG90", Amazon
ASIN B08KY49SFX). Chosen because:
- It's cheap, common, and the kind of part this project's eventual
  drone/robotics work will use repeatedly — a reasonable first case,
  not a one-off.
- It's small and simple enough to prove the architecture
  (grounded-design + some verification step, mirroring the coder
  agent's grounded-codegen + compile-check) without also requiring
  solving a hard mechanical problem.
- Unlike a drone frame or a multi-component assembly, it has exactly
  one part to ground against, which keeps the first test case as
  simple as the coder agent's PIR+LED case was.

## Decisions made so far (defaults chosen when the user had no
preference — stated as defaults, not requirements; revisit if that
turns out wrong)
- **Manufacturing method: 3D printed (FDM).** Determines the design
  agent's output format (STL or STEP, not a 2D cut file) and its
  tolerance/wall-thickness rules (FDM needs different minimums than
  laser-cut acrylic).
- **Mount target: generic flat panel.** The bracket's servo-side
  (holes/clearance matching the servo) is the part that needs real
  measurement; the panel-side (how the bracket itself attaches —
  screw holes, a slot, etc.) can be a simple, generic flat-panel
  mount for this first case, since no specific frame/chassis exists
  yet to mount to instead.

## What this task needs before a spec can be written (the actual
scoping output of this doc)
1. **The servo's measured mounting envelope** —
   `component_reference/sg90_servo.md`'s missing fields (tab hole
   diameter, hole spacing, tab thickness, horn height). This is the
   hard blocker; nothing else below matters until this exists.
2. **Output format — RESOLVED (session 7), with a structural caveat.**
   The user does Fusion 360 CAD work and explicitly wanted a `.f3d`
   file, not a parametric script requiring manual execution. Confirmed
   Fusion 360 has no headless/batch mode (checked, not assumed) — the
   only true-headless Autodesk option is the separate, billed
   Forge/APS Design Automation cloud API. So `.f3d` output means the
   design agent (whatever it ends up being) must run as a **live
   session with Fusion open and its MCP connector connected**, driving
   the real Fusion Python API via `fusion_mcp_execute` — never a
   cloud-headless component like the coder agent. This is now a fixed
   architectural fact for this whole department, not an open question.
3. **A verification-gate equivalent to `compile_check` — STILL OPEN,
   and now a known real gap, not a hypothetical one.** Session 7's
   build script wrote a numeric self-check (expected vs. actual
   bounding box, read back via `boundingBox` on the created body) into
   a `global result` variable, the same capture convention used
   earlier for text output — but the MCP tool's response message came
   back empty both times this was tried (once on the original build,
   once on the cleanup/export run). The bracket's dimensions are only
   confirmed **visually** (an isometric screenshot showing the right
   shape and hole count) and by **file existence/size** (the exported
   `.f3d` is non-zero), not by an actual re-read numeric check. See
   `design/sg90_bracket_v1_PROVENANCE.md` for full detail. This is
   exactly the "no agent self-certifies" rule being violated in
   practice right now, not just unaddressed in theory — fixing the
   result-capture path (or finding a different way to read dimensions
   back out, e.g. a separate read-only script/query rather than
   trusting the same execute call's message field) is the concrete
   next step for this item, not abstract design work.
4. **Tolerance policy for FDM printing** — hole diameters typically
   need to be printed slightly larger than the nominal screw/pin size
   to actually fit (a well-known FDM-specific issue, not something to
   solve by precision alone). Needs a stated tolerance value (e.g.
   "+0.2mm on hole diameters") once a specific printer/filament isn't
   yet known — can start with a commonly-cited conservative default
   and flag it as adjustable, rather than blocking on this alone.
## FDM hole-tolerance policy — RESOLVED, printer-independent default (2026-12-19)
Item 4 above is now a stated policy, not an open parameter.

**Decision: +0.3 to +0.4mm oversize on clearance holes for FDM, until
a specific printer/filament is tested.** For M3 (nominal 3mm): a
3.3-3.4mm hole diameter. Grounded in multiple independent sources
(not model memory), since this is exactly the kind of fact this
project's rules require grounding, not invention:
- University of York Digital Fabrication Lab's published FDM/laser-cut
  hole-tolerance table recommends 3.3mm for M3
  (https://uoy.atlassian.net/wiki/x/OYDcAg).
- Multiple other sources (Bambu Lab community forum, MakerWorld M3
  tolerance-test models, FTC's own 3D-printing tolerancing docs)
  independently confirm the same pattern: FDM clearance holes need to
  be oversized relative to nominal screw diameter, with values in this
  same +0.2 to +0.5mm range depending on printer/filament, and that
  the right way to pin down an exact value for a specific setup is a
  physical tolerance-test print, not calculation alone.

**This confirms, not changes, the existing build.** `build_and_verify.py`
and the original `sg90_bracket_v1.f3d` both already use a 3.4mm hole
diameter (`r_clearance_cm = 0.17`) — within this range, on the generous
side, which is the safer direction for FDM (a hole that's too big can
be shimmed or fitted with a longer screw; a hole that's too small may
not print cleanly in the first place or needs post-print drilling).
This was previously an unexamined default; it's now a grounded,
stated policy that the existing value happens to already satisfy.

**Still a default, not a tested calibration**: this value has not been
printer/filament-validated by an actual test print on hardware this
project will use. Once a specific printer and filament are chosen,
run a tolerance-test print (e.g. the MakerWorld M3 tolerance-test
model, or an equivalent) before trusting this number for a
production part. Flag this explicitly to a human before the first
real (not prototype) part relying on this tolerance ships.
## Explicitly not decided yet
- ~~Whether the design agent is Agent-SDK-based like the coder agent,
  or a simpler script-based tool~~ — **RESOLVED 2026-12-19: plain
  parametric script, not an LLM agent.** Full reasoning and the actual
  scope (schema validator, known-component shortcut, offline geometry
  pre-flight check before Fusion ever opens, verification gate) is in
  `docs/design-agent-spec.md`. Revisit only if a future part doesn't
  fit the plate-and-holes template (the moisture sensor bracket may or
  may not, still unknown pending its measurement blocker).
- The actual verification tool/library (OpenSCAD's own render,
  a Python CAD library's validity checks, etc.) — needs research once
  the output-format decision above is made.

## Intake side — RESOLVED in a separate doc (session 7, same day)
How a design request even gets specified (required fields, optional
reference image, JSON output) is now its own doc:
`docs/design-intake-form-spec.md`, with a working form artifact and a
worked example (`design_specs/sg90_bracket_request.json`, back-filled
from this bracket). That doc also defines a two-phase workflow —
a cheap, no-Fusion-connector "confirmation sketch" step before any
live CAD session — which is the right place for the self-check idea
below to eventually live, once it's real.

## Next action
Output format is resolved (session 7). What's left before a real spec:
1. **Close the verification-gate gap above — DESIGNED (session 9,
   2026-11-22), NOT YET RUN.** Wrote
   `library/projects/sg90-servo-bracket/build_and_verify.py`: a saved,
   reusable version of session 7's build script that reads the
   extruded body's `boundingBox` back and writes it to a JSON sidecar
   file next to the `.f3d` export, instead of relying on the `global
   result` message-capture path that came back empty twice in session
   7. The fix deliberately reuses the one channel that *did* work
   last time (file existence/size, checked directly on disk) rather
   than trying the same unreliable message-surfacing mechanism again.
   **This cannot be tested without a live session**: it requires the
   user's own Fusion 360 open with the Autodesk Fusion MCP connector
   connected (Desktop type, local port 27182) — not available from a
   cloud session. Until it's actually run once and the sidecar file
   is read back and compared against `EXPECTED`, treat this as a
   design fix, not a closed gap — same distinction PROGRESS.md already
   drew for the rule-7 license-escalation fix in the coder agent.
2. Decide the FDM hole-tolerance policy (item 4 above).
3. Decide whether this is an LLM-based agent or a plain repeatable
   script — session 7's build was neither: it was ad-hoc interactive
   scripting against the live Fusion MCP connector, iterating through
   3 real API errors by hand. Turning that into either a saved,
   re-runnable script or an actual `agent/design_agent.py` (with a
   system prompt analogous to the coder agent's) is unstarted.
4. Phase-0 is now live inside the intake form itself (the form calls
   the artifact `sample` capability directly) — see the "Phase 0
   update" note in `docs/design-intake-form-spec.md`, including its
   real limitation (no access to this repo's `component_reference/`
   docs from inside the form).
Tab thickness (the one remaining physical gap, see
`component_reference/sg90_servo.md`) still doesn't block any of this.
