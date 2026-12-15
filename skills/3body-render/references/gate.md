# Final gate and grade

`quality: final` renders only when every rule passes. `blender_render` and the Blender backend run the gate; a refused final gives one line for each rule. For a different engine, run `py -3 scripts/gate.py final spec.json` first (exit 1: do not render).

The first preview round of a view folder runs the spec rules before the render: lens, eye_height (`eye_height_m`), north_source (with `sun`) and reference. The Blender backend refuses a spec that fails.

## Spec keys
| Key | Rule |
|---|---|
| reference | Path of the reference image. Required for a final. |
| approved_card | The id from `gate.py card`, set only after the user approves the card. |
| gate_override | Reason text. A first preview renders with failed spec rules; the trace keeps the spec. No effect on a final. |
| views[].kind | `eye` (default), `interior`, `aerial`, `detail`. Picks the lens and eye rules. |

## Rules
The gate reads the newest `round<N>` of each view in `output.dir`. Its card must equal the card of the final spec.

| Rule | Pass |
|---|---|
| lens | eye 24 or 35 mm; interior 18 or 24; aerial 24, 35 or 50; detail 50, 85 or 135. |
| eye_height | eye views: 1.6–1.7 m above the ground layers, measured in the trace. Set `eye_height_m`. |
| horizon_third | eye views: horizon within 0.08 of a third line of the frame height. Move `target` z. |
| vertical_drift | 0.5 px or less. |
| uniform_area | The largest even surface (sky not counted) is less than 25 % of the frame. |
| north_source | With a sun: north from `project.north_deg` or the model, not an assumption. |
| black, white, saturation | After the grade: 5th percentile 0.07–0.25, 95th 0.72–0.95, saturation 0.06–0.35. |
| reference | The image exists; the report gives the changes toward it. |

## Regression
Each preview round is compared with the earlier round of the same view and lens. The rule `regression` fails when a number rule moved toward its target and the subject luminance (middle of the frame above the horizon) fell by more than 30 %. The trace keeps `gate.regression`. A gate number is a fence, not a target: go back and change something else.

## Broken picture
`render_check` sets `check_ok` false and lists `check.broken`: magenta over 0.1 %, NaN or black pixels, plant instances on a road or paving layer (trace `plants_on`), and an object larger than 3 times the median of its category (trace `bbox_by_category`). The Blender engine writes `plants_on` for plants of 0.15 m or more that stand 0.5 m or more inside the paving and `bbox_by_category` for people only: look at the image for other objects.

Not measured: the position of the main vertical edge. Trees give false edges. Look at the image: put that edge or the entrance near a vertical third line.

## Grade
`grade.py` writes `<name>-graded.png` (soft curve, warm highlights, cool shadows, lifted blacks, fine grain). The render file stays. `blender_render` grades each final.

## Scene & material sanity
- **Grounded scene:** Confirm ground and terrain-contour layers were visible in Rhino before `.glb` export and verify non-zero ground counts in the exported file; a building floating over empty void fails review.
- **Fresh material rebuild:** Custom or hook shader scripts must delete or recreate target materials per round rather than reusing `bpy.data.materials.get(name)` silently, so updated emission, roughness, or texture mapping actually render.
- **Emissive & fine-texture scale:** Moderate emissive strength on glazing/translucent materials to avoid tone-mapped whiteout, and verify surface grooves/board lines exceed the pixel footprint at camera distance.
- **Single-bridge & batch checkpoints:** When a Blender MCP plugin server is active, do not call `blender_client.py` (opening a second Blender breaks the MCP port). Chunk heavy batches to <=4 large views per run with `save_as_mainfile` checkpoints.
