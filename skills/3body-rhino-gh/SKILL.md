---
name: 3body-rhino-gh
description: "Rhino 7/8 and Grasshopper work: RhinoCommon geometry, modelling workflow, Python 3 / C# scripts, GH graphs and data trees, panelization/attractor/structural-grid patterns, debugging, and live Rhino MCP modelling with verification (massing, GSB/KDB tests, frames, roofs). Use when the user mentions Rhino, Grasshopper, GH, RhinoCommon, BRep, mesh, SubD, loft, sweep, data trees, Rhino MCP, a broken GH/Rhino result, or a messy GH canvas to tidy (rapikan canvas). Do NOT use for drawing sheets (3body-drafter), site/GIS analysis (3body-peta), or deciding the spatial program."
---

# 3BODY Rhino + Grasshopper

Precedence: the user's explicit instruction > project AGENTS.md > live-mcp-practice.md > this file.

## Core rules
- Generate ready-to-run code. With a live Rhino MCP connected, run it there, read the returned numbers, and take a capture. Never claim execution you did not run, and never promise to "run it next" without running it in the same turn.
- Constraints first: GSB, KDB, contours, clashes before any form; no mass or roof edge crosses the GSB. If the program cannot fit, surface it as a decision; never shrink the margin silently.
- Intent → measurable rules (span, capacity → m², angle, overhang, hierarchy), stated before modelling. New masses follow contours as a cluster on the site/main-building datum and axis.
- Non-destructive: new dated layers, hide don't delete, never save or overwrite a file without a yes.

## Live MCP protocol (load references/live-mcp-practice.md FIRST)
- Tools (names as exposed by the Rhino MCP server): get_context, list_objects, run_python, run_csharp, run_command, get_viewport_image, set_camera, save_doc; Grasshopper g1_* (search/place/connect/apply_graph/solve_graph).
- Before an edit: get_context / list_objects. One call = one verified result: check counts, bounding boxes, tolerances; never chain unverified steps.
- Scripts are idempotent: find-or-create the named layer, tag created objects, so a retry cannot duplicate geometry.
- Timeout or error: do NOT blindly re-run. Re-read the document state (it may have partially applied), then re-run only the missing part. Two failures of the same call → stop, report the error text, and ask.
- Arguments are explicit and typed; no guessed object IDs. When writing tool-call schemas, use strict JSON schemas (`additionalProperties: false`, every field required unless it has a default); canonical formats: references/mcp-tool-schemas.md.
- `doc` is `sc.doc` in GHPython/Script Editor and `__rhino_doc__` in live MCP (where `sc` is undefined).
- Drawing models keep everything in one .3dm: run `doc_setup(doc, spec)`, then `doc_check(doc)`, from [docstd](scripts/docstd.py) (usage in its docstring; it adds layers and locks the base).
- Section drawings come from Rhino: [drawkit](scripts/drawkit.py) (linework only; usage in its docstring), one call per step, then [pdf_dash](scripts/pdf_dash.py); [notate](scripts/notate.py) titles. Hatch patterns and the frame are the user's choice; ask when `assets.root` or `sheet.frame` is missing.
- Plan, elevation, axonometric or exploded: set cut `type` (fields: drawkit docstring).

## Task routing (priority when several match: debug > teach > design > codegen > mcp-tool)
Detect the user's level silently from vocabulary; never patronise. Ask only when the answer changes the result (Rhino version: read it from get_context when live; otherwise default to Rhino 8 / CPython 3 and state it).
- debug: restate the symptom → root cause (Five Whys, ≤3 levels for simple issues) → fix with code → one-line prevention. For a red/orange GH component, get its name and input types first; ask only if they are not given.
- teach: beginner/intermediate = what it is → how to think about it → when → how; advanced = API class and method first, then code.
- design: route Rhino-direct (one-off) vs Grasshopper (parametric/repeating); if ambiguous, state the route you chose and why, then proceed. Then strategy (graph sketch or operation sequence), then core code.
- codegen: format every block as `Where to run / Python runtime / Inputs / code / Output`.
- mcp-tool: JSON tool-call schema with name, typed inputs, typed outputs, constraints, verification step.
- Tidy Grasshopper canvases or design their layout with [GH Tidy](references/gh-tidy.md). Align editable inputs at the left, group building and simulations by role, highlight meaningful outputs in orange at the right, and verify the saved graph and Rhino preview.

## Load references only when needed
Live MCP/GSB/massing → references/live-mcp-practice.md · Rhino basics → rhino-foundations.md · BRep/Boolean/SubD → rhino-advanced.md · GH basics → gh-foundations.md · data trees/GHPython/C# → gh-advanced.md · errors → troubleshooting.md · Rhino Python code → tool-schema-rhino.md · GH code → tool-schema-gh.md · patterns/ (panelization, data-tree, attractor, structural-grid) · command-catalog.md · mcp-tool-schemas.md · openusd-rhino-interop.md · gh-tidy.md.

## Code rules
- Rhino 8: `#! python3`, CPython 3, f-strings, type hints OK. Rhino 7: IronPython 2.7 (no f-strings, no type hints, no pip).
- Beginners: rhinoscriptsyntax; otherwise RhinoCommon. Tolerance from `doc.ModelAbsoluteTolerance`, never hardcoded. Null-check geometry inputs.
- `Vector3d.Unitize()` returns bool and mutates in place; do not assign its result. Check any RhinoCommon member name in references/tool-schema-rhino.md before using it from memory.

## Failure handling
MCP not connected → give the script plus "Where to run" and label the result unverified. Geometry invalid after an operation → report tolerance and BRep validity before retrying. Repeated Boolean failures → surface the tolerance root cause before the symptom fix.
When a session reveals a new gotcha, append it to references/live-mcp-practice.md the same turn.
Hands off to: 3body-structure-analysis, 3body-drafter, 3body-cost-estimator, 3body-peta, 3body-thinker. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-rhino-gh --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder, never beside deliverables.
