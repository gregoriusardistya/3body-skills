---
name: 3body-rhino-gh
description: "Rhino 7/8 and Grasshopper work: RhinoCommon geometry, modelling workflow, Python 3 / C# scripts, GH graphs and data trees, panelization/attractor/structural-grid patterns, debugging, and live Rhino MCP modelling with verification (massing, GSB/KDB tests, frames, roofs). Use when the user mentions Rhino, Grasshopper, GH, RhinoCommon, BRep, mesh, SubD, loft, sweep, data trees, Rhino MCP, a broken GH/Rhino result, or a messy GH canvas to tidy (rapikan canvas). Do NOT use for drawing sheets (3body-drafter), site/GIS analysis (3body-peta), or deciding the spatial program."
---

# 3BODY Rhino + Grasshopper

Precedence: user instruction > project `AGENTS.md` > `references/live-mcp-practice.md` > this file.

## Core rules
- Generate ready-to-run code. When live Rhino MCP is connected, execute, read returned metrics, and capture a view; never claim unrun execution.
- Constraints first: GSB, KDB, contours, and clashes before form; never cross GSB or shrink margins silently. Surface program misfits as decisions.
- State measurable rules (span, capacity -> m², angle, overhang, hierarchy) first. New masses follow contours on the site/main datum and axis.
- Non-destructive: use archive layers (`hide`, never delete); never save or overwrite `.3dm` without explicit owner approval.
- Layer, group, and object names: 1–3 words naming the object; no dates, versions, numbers, or project prefixes.

## Live MCP protocol (`references/live-mcp-practice.md` FIRST)
- Single **Monge MCP** gateway (`rhino_context`, `rhino_model`, `rhino_run`, `rhino_view`, `rhino_doc`, `rhino_gh`, `monge_command`, `monge_loop`, `monge_trace`).
- Pre-check: run `list_slots` + `get_context` + ping to verify active slot and RhinoCommon runtime (`System`, `Grasshopper`) before heavy scripts.
- One verified call = one step (check counts, bboxes, tolerances). Keep scripts idempotent (find-or-create layer, tag objects).
- On timeout/error: re-read doc state first; never blindly re-run. Stop after two failures of the same call.
- Before Make2D or 3D export: turn on required structural and ground-contour layers and report exported counts. Offload heavy search/optimization loops to external Python (JSON out -> solve -> geometry back) so Rhino's UI thread never freezes.
- Strict typed JSON schemas (`references/mcp-tool-schemas.md`); `doc` is `sc.doc` in GHPython/Editor and `__rhino_doc__` in live MCP.
- Drawing models use one `.3dm`: `doc_setup(doc, spec)` -> `doc_check(doc)` via [docstd](scripts/docstd.py); views via [drawkit](scripts/drawkit.py), [pdf_dash](scripts/pdf_dash.py), and [notate](scripts/notate.py) (ask when `assets.root` or `sheet.frame` is missing).

## Task routing (debug > teach > design > codegen > mcp-tool)
Detect level silently; default Rhino 8 / CPython 3 (`#! python3`) offline, Rhino 7 (IronPython 2.7) when noted.
- **debug:** symptom -> root cause (<=3 Whys) -> code fix -> prevention; inspect component name + input types first.
- **teach:** beginner = concept -> thinking -> when -> how; advanced = API class/method first, then code.
- **design:** state Rhino-direct vs Grasshopper route -> strategy -> core code. Tidy canvases via `references/gh-tidy.md` (inputs left, grouped roles, orange outputs right, verify preview).
- **codegen:** `Where to run / Python runtime / Inputs / code / Output`.
- **mcp-tool:** strict typed schema + verification step.

## Code & References
- Tolerance from `doc.ModelAbsoluteTolerance`; null-check geometry; `Vector3d.Unitize()` mutates in place and returns `bool`. Verify API members in `references/tool-schema-rhino.md`.
- Load on demand: `live-mcp-practice.md`, `rhino-foundations.md`, `rhino-advanced.md`, `gh-foundations.md`, `gh-advanced.md`, `troubleshooting.md`, `tool-schema-rhino.md`, `tool-schema-gh.md`, `patterns/`, `command-catalog.md`, `mcp-tool-schemas.md`, `openusd-rhino-interop.md`, `gh-tidy.md`.

## Failure & logging
- Offline MCP: provide script + "Where to run" (unverified). Check BRep validity and tolerances on Boolean failures. Append live gotchas to `references/live-mcp-practice.md`.
- Using **Monge MCP**: log every bug, error, mistake, suggestion, or opinion in the same turn to `LESSONS.md` and `monge_loop(action="learn")` (plus `state/state.mjs` for suggestions/opinions).
Hands off to: `3body-structure-analysis`, `3body-drafter`, `3body-cost-estimator`, `3body-peta`, `3body-thinker`. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-rhino-gh --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder.
