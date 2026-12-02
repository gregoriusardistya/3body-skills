# Blueprint: construction-detail kit (LOD 350-400) for skill 3body-rhino-gh

Status: proposal. No code exists. The owner reviews this blueprint first. Written in ASD-STE100 style.

## 1. Goal
The agent models construction detail inside one named region. It writes a spec of about 10 lines. It never writes geometry code.
One script call turns the spec and a build-up table into Rhino objects. The same call returns a verify JSON and a clash report.
All drawing lines still come from Rhino (LESSONS #198). Better drawings need better model data. This kit supplies that data.

## 2. Scope
- In scope: components in section 5, one region per call, one design alternative per call.
- Out of scope: member sizing (3body-structure-analysis), drawing sheets (3body-drafter), build-up choice (owner), whole-building LOD.
- The kit never writes outside the region. It never opens or changes the owner's Rhino window.

## 3. Owner decisions already made
| Source | Decision |
|---|---|
| LESSONS #198 | Data and lines come from Rhino. Extras only when the spec lists them. |
| LESSONS #200 | One design alternative per view. The owner chose `A Celah Cahaya`. |
| LESSONS #203, #205 | A metre model scales x1000 on `open_doc`. Set the document units first. |
| PREFERENSI | Plugin text in ASD-STE100. No owner paths in code. One profile file. Checker on every output. |
| Brief | Build-ups (materials, thicknesses) are the owner's decision. The agent asks. It does not invent. |

## 4. Facts: inventory of the pilot copy [measured, 2026-12-02]
Method: copy of `gereja4-pilot-v2.3dm` opened in own slot `axolotl`. Units set to Meters before `open_doc`. `get_context` before and after.
Scale check: 12,928 objects, same as an offline count. `dinding altar` is 0.15 x 9.4 x 3.0 in document units. That is metres, so no x1000 error.
Detail A region (from the stored cut spec, metres): centre (23.75, -48.05, 5.9), size 17 x 13, depth 14 behind the cut plane.

Alternative `A Celah Cahaya` (layer `ALT DINDING ALTAR 2026-11-30::A Celah Cahaya`), all objects:
| Type | Count | In region | What it is |
|---|---|---|---|
| Brep (closed solid) | 22 | 22 | 4 `dinding altar` (15 cm thick, 3.2 to 9.4 m wide, 3.0 m high), 3 `pintu kedap` (8 cm), 3 `ambang`, 2 `panel latar` (4 cm), 2 statues + 2 `alas`, 2 `mantel`, 2 `salib` |
| Mesh | 432 | 254 | 52 `sayap kisi kayu` (fins, about 0.19 x 0.28 section, 2 faces each) and 380 `kaca` (glass panes) |
| Curve (closed polyline) | 380 | 202 | one outline per glass pane, no name |
| TextDot | 2 | 2 | labels |
| Total | 836 | 480 | |
Other layers: `B Bilah Lipatan` 1,424 objects; `C Mawar Segitiga` 1,596; `Konteks` 59 (9 Brep and 10 Mesh in region). A, B and C are alternatives.
Detail A drawing layers (3BODY::2D::detail-a): 55 cut curves, 203 edge curves, 9 hatches.

Findings that shape the design [measured]:
1. Walls, doors and panels are single boxes. Every Brep has 6 faces or fewer. No layer, joint or fixing exists.
2. The fins hang on nothing. No rail, bracket or bolt exists. The fins have no names for their position.
3. Rhino materials in the file are generic (`Struktur`, `Kaca`, `Pintu dan kusen`, `Furnitur`, `Atap`). The layers of the alternative carry no material. Hatching works only from `section_styles` per layer.
4. Meshes cannot be cut to a clean outline. New parts must be closed Breps.
5. Fins also pierce the roof in places (LESSONS #211). The kit must report clashes and not hide them.

## 5. Components
Each component is a pure rule that turns parameters into primitives (box, extrusion, cylinder, sweep). All sizes come from the build-up table or the spec.
| Id | Component | Parts it makes | Parameters (all mm) |
|---|---|---|---|
| C1 | Layered wall | One closed Brep per build-up layer, stacked on a base line and height | base line, height, build-up id, layer order, side |
| C2 | Slat screen | Slats, top rail, bottom rail, brackets | pitch, slat section, count or span, rail section, bracket spacing and size |
| C3 | Fixing | Bolt (shank, head, nut, washer), plate, anchor | type, size id, position list or spacing, host part |
| C4 | Floor build-up | Slab, screed, finish, edge detail | outline, build-up id, upstand |
| C5 | Stair | Treads, risers, nosing, stringers | rise, going, width, count, nosing projection |
| C6 | Altar parts | Table top, legs or base, step, back panel | outline, heights, build-up id |
Rules:
- A part is one closed solid. Rhino `Brep.IsSolid` must be true.
- Layers of a wall touch face to face. The kit snaps them to the same plane. The gap must be 0.
- A fixing cuts nothing. It sits in a pocket the kit makes in the host (Boolean difference), only when the build-up marks `pocket: true`. Default: the fixing overlaps nothing and touches the host face.
- Fins from the old model stay. The kit hides the ones it replaces (section 8). It never deletes.

## 6. Build-up schema
File: `references/buildups.json`. Schema: `references/buildups.schema.json` (JSON Schema 2020-12, `additionalProperties: false`).
Shipped data starts empty. The owner fills it (section 13). Test fixtures use clearly marked test values in `tests/` only.
```json
{
  "version": 1,
  "units": "mm",
  "materials": { "<key>": { "hatch": "<standard.json section_hatches key>", "rhino_material": "<name>" } },
  "buildups": {
    "<id>": {
      "component": "wall | floor | screen | stair | altar",
      "layers": [
        { "name": "<layer name>", "material": "<key>", "thickness_mm": 0, "role": "structure|finish|insulation|membrane|air|fixing" }
      ]
    }
  },
  "sections": { "<id>": { "shape": "rect | round | tube", "w_mm": 0, "h_mm": 0, "material": "<key>" } },
  "fixings": { "<id>": { "type": "bolt | plate | anchor", "size": "<id>", "material": "<key>" } }
}
```
Checks run before any geometry: every `material` exists; every hatch key exists in `standard.json`; every thickness is above 0; unknown fields fail.
A missing build-up returns `{"ok":false,"missing_input":"buildup <id>","question":"..."}`. It never guesses.

## 7. Spec (the agent writes this)
```json
{
  "alt": "<alternative layer name>",
  "region": { "cut": "<cut name>" },
  "run": "<short id>",
  "items": [
    { "c": "wall",   "id": "W1", "buildup": "<id>", "from": [0,0], "to": [9400,0], "z0": 0, "h": 3000 },
    { "c": "screen", "id": "S1", "buildup": "<id>", "from": [0,0], "to": [9400,0], "z0": 3000, "h": 6000, "replaces": ["sayap kisi kayu"] },
    { "c": "fixing", "id": "F1", "host": "S1", "type": "<id>", "every": 600 }
  ]
}
```
- `region` is a cut name read from the document spec, or an explicit `box` [x0,y0,z0,x1,y1,z1] in mm.
- All numbers are mm. The port converts to document units from `doc.ModelUnitSystem` (LESSONS #200, #203).
- `replaces` names existing objects of the same alternative inside the region. The kit hides them.
- The agent never gives layer or material names. The kit derives them (section 9).

## 8. One-call script API
Files (new, in `skills/3body-rhino-gh/scripts/`, each at most 500 lines):
| File | Role | Calls RhinoCommon |
|---|---|---|
| `lodkit.py` | Load and check spec and build-ups. Route items. Merge results. | No |
| `lodkit_parts.py` | Components C1 to C6 as pure primitive generators | No |
| `lodkit_check.py` | Verify JSON and clash rules on primitives and on a port | No |
| `lodkit_rhino.py` | The only file with RhinoCommon: create Breps, layers, materials, tags, hide, Boolean, intersect | Yes |
Entry point: `run_kit(doc, spec, buildups, profile) -> dict`. It runs in `run_python` as one call. The agent pastes the spec and reads one JSON.
Steps inside the call:
1. Print the slot name, document units and object count. Stop if the slot is the owner's (needs `profile.slot`).
2. Check spec and build-ups. On error, return `missing_input` or `invalid` with the first error. No geometry yet.
3. Resolve the region box. Reject items outside it.
4. Generate primitives (pure). Count them. Stop if the count is above `profile.max_objects`.
5. Write objects. Skip an item when an object with the same `lod.key` and hash exists (idempotent).
6. Hide replaced objects. Move older objects of the same `lod.key` to `<alt>::Superseded` and hide them.
7. Run checks and the clash report.
8. Return verify JSON. The agent then takes one `get_viewport_image` capture.
Verify JSON (at most 2 KB):
```json
{ "ok": true, "slot": "...", "units": "Millimeters", "alt": "...", "region": {"min":[..],"max":[..]},
  "added": {"objects": 0, "by_layer": {}, "by_material": {}},
  "hidden": {"replaced": 0, "superseded": 0},
  "checks": {"open_breps": 0, "outside_region": 0, "wrong_alt": 0, "zero_gap_fail": 0, "volume_mm3": 0},
  "clashes": [], "errors": [] }
```
`ok` is false when any check is above 0. The checker, not the agent, decides.

## 9. Layer, material and tag names
Layer path: `<alt layer>::<component id>::<buildup layer name>`. Example shape: `<alt>::W1::<layer>`.
- The path starts with the alternative layer. The drafter already filters by that layer (#200). Layers of B and C stay untouched.
- Rhino material: the `rhino_material` of the build-up material. Its name must equal a `standard.json` `section_hatches` key (`concrete`, `timber`, `masonry`, `insulation`, `glass`, `steel`) or map to one in `materials`.
- The kit adds the new layer to `3body.spec` `section_styles` with the pattern from `standard.json`. It sets scale in paper terms (paper unit x drawing scale in document units, LESSONS #205). It calls the `drawkit` function. It does not copy the logic.
- Object name: `<item id>.<part>` (for example `W1.L2`). Names let R3 callouts and the explode rules find the part.
- Object tags (user text on the geometry, the same accessor as the writer, LESSONS #202):
  `lod.key` (run id + item id), `lod.hash` (spec hash), `lod.alt` (alternative layer name), `lod.region`, `lod.component`, `lod.layer`, `lod.replaces` (ids).
- `lod.alt` is the design-alternative tag. A check fails when an object has no tag or a tag that differs from its layer root.

## 10. Region limit
- Box in document units. Source: named cut, or explicit `box`.
- Every new object must lie inside the box (bounding box test with tolerance `doc.ModelAbsoluteTolerance`). Else `outside_region` counts it and `ok` is false.
- Only objects of the same alternative inside the box may be hidden by `replaces`.
- The kit adds no object outside the region, and it does not edit objects outside the region.

## 11. Model-clash report (LESSONS #211)
Purpose: show real model errors. A clash is not a drawing error. The report lets the owner decide.
- Pairs tested: kit objects against each other; kit objects against visible existing objects of the same alternative; kit objects against `Konteks` objects, all inside the region.
- Step 1: bounding-box overlap (cheap). Step 2: Brep intersection volume by Boolean intersection, only for overlapping pairs.
- Classes: `touch` (volume 0, allowed), `overlap` (volume above `profile.clash_min_mm3`, reported), `through` (a part crosses a part it should not, reported with both names).
- Pairs marked in the build-up as `fixing` host contact are `touch` by design.
- Output: at most 20 rows `{a, b, class, volume_mm3, at:[x,y,z]}` plus a total. Meshes use bounding-box only and are marked `approx`.
- Input of #211: fin tops pierce the roof mesh by 0.5 m. The report must find this case in the pilot (acceptance test, section 14).
- The drafter copies the rows into the handoff notes.

## 12. Cost target: at most USD 1 per region
Plan for one region [estimate, to measure]:
| Item | Size |
|---|---|
| Spec and read of build-ups | 1 call, about 1.5 k tokens out |
| Kit run | 1 `run_python` call, JSON of at most 2 KB back |
| Capture | 1 `get_viewport_image` |
| Fix round | 1 more call at most |
With Sonnet this is well under USD 1. Measure with `node scripts/usage.mjs report --skill 3body-rhino-gh` before and after the pilot. The pilot test fails if the measured cost is above USD 1.
Cost rules inside the kit: no per-object MCP call; one document write pass; Boolean only on overlapping pairs; at most `max_objects` per call (default 1,500).

## 13. Slice plan
Each slice has at most 350 changed lines (count with `git diff --numstat` after the first deliverable, LESSONS #201). Tests first. One Sonnet builder per slice, one at a time, brief of 15 lines or fewer. Write files with `newline="\n"` (#209). Compile Rhino scripts with Python 3.9 (#202).
| Slice | Deliverable | Tests first (fake document) |
|---|---|---|
| L1 | `buildups.schema.json`, `lodkit.py` loader and checks, `missing_input` path, region and spec parsing | schema accepts and rejects; missing build-up asks; unknown field fails; region outside box |
| L2 | `lodkit_parts.py` C1 wall and C4 floor, `lodkit_check.py` verify JSON | layers stack with gap 0; thickness sum equals total; every part inside region |
| L3 | `lodkit_rhino.py` and `run_kit`, layers, materials, tags, idempotency, hide and supersede. Live run in own slot | second run adds 0 objects; tags present; units check before write |
| L4 | C2 slat screen with rails and brackets, `replaces` | slat count from pitch and span; bracket spacing; replaced objects hidden, not deleted |
| L5 | C3 bolt, plate, anchor; clash report | touch vs overlap vs through; report cap 20; #211 case is found |
| L6 | C5 stair with nosing, C6 altar parts | going and rise sum to total; nosing projection |
| L7 | Pilot on Detail A, re-run R3b drawing, before/after captures, cost measure, SKILL.md and INDEX.json entries | live: object counts, no open Breps, hatch spacing in the PDF above 1 mm on paper |
Order: L1 to L3 give a working wall and floor. The owner sees the first change at L3. L4 is the main gain for Detail A.
Ratchet tests (added with L1): no owner path, person name or project name in `lodkit*.py` or `references/buildups*.json`; each `lodkit*.py` is at most 500 lines; the repo test for "no owner paths" covers the new files.

## 14. Acceptance on the pilot (Detail A, alternative A)
- Verify JSON `ok: true`. Open Breps 0. Outside region 0. Wrong alt 0.
- Count by layer matches the build-up. The wall of `dinding altar` has one object per layer.
- R1 hatches show one hatch family per material. R3 callouts find parts by name.
- The clash report lists the fin-through-roof case.
- B and C layers are unchanged (object count and hash).
- The owner's window is untouched. A pre-run and post-run `get_context` of the work slot shows the expected counts.
- Cost at most USD 1 (section 12).

## 15. Risks
| Risk | Effect | Control |
|---|---|---|
| Wrong document units | Parts x1000 or 1/1000 | Set units before open; print units and one known bounding box; stop on mismatch (#200, #203) |
| Slot default falls back to the owner's window | Writes in the wrong file | Every call names `slot`; `profile.slot` check; verify the slot name first (#199) |
| Object count explodes (many slats and bolts) | Slow, big file | `max_objects`; use block instances for repeated slats and bolts (one definition each) |
| Boolean fails on thin parts | Open Breps | Pockets only when marked; check `IsSolid`; report, do not retry blindly |
| Mesh fins and glass cannot be cut cleanly | Rough outline | Replace the fins with Breps (`replaces`); meshes stay for context |
| Hatch scale wrong | Solid black cut (#205) | Section styles set in paper terms; a test measures hatch spacing |
| Build-ups invented by the agent | Wrong drawings | Empty shipped data; `missing_input` question; schema forbids defaults |
| Another builder edits `drawkit` files | Merge conflict | New files only; one call into `drawkit.section_styles`; no change to drawkit |
| Instances are not hidden-line friendly | Missing lines | Test in L3: Make2D on instances; fall back to real Breps |
| Clash check is slow on 1,000 parts | Cost | Bounding-box prune first; cap rows; mesh pairs approximate |

## 16. Questions for the owner (build-ups; the agent does not invent)
Give materials and thicknesses in mm. "Same as before" is a valid answer.
1. Altar wall (`dinding altar`, today one 150 mm block): which layers from outside to inside, with material and thickness? Is there insulation or a service gap?
2. Doors (`pintu kedap`, today 80 mm) and the sill (`ambang`): door leaf layers, frame section and sill build-up?
3. Slat screen (fins): slat section (today about 190 x 280 mm), material, pitch, and rail section and material? Which bracket type and spacing?
4. Fixings: bolt diameter and length, plate size and thickness, anchor type, and material (for example steel) for the screen and rails?
5. Floor under the altar: layers from slab up (slab, screed, finish) with thicknesses? Is there a step or an upstand at the altar?
6. Stair: which stair (location)? Rise, going, width and nosing projection? Is the Detail A region without a stair?
7. Altar parts: table top and base build-up; which of statue bases (`alas`), mantles and back panels should get layers?
8. Which Rhino material name should map to each hatch key (`concrete`, `timber`, `masonry`, `insulation`, `glass`, `steel`)? Do you accept the keys as the material names?
9. Detail A first: do you want only wall, screen and fixings (L1 to L5), and stair and altar later?
