# Camera and composition

Set the camera with numbers in the spec (`views[].camera`). Never guess a camera: use a Rhino named view or an explicit eye and target.

## 1. Lens
Lenses are full-frame equivalents in `data/lenses.json`. Pick by the subject:
- `wide-18`: tight interiors only. Distortion at the frame edges is strong; keep vertical correction on.
- `wide-24`: the standard architectural lens (24 mm tilt-shift). Interiors and full facades.
- `natural-35`: street-level exteriors, approach views, a view in a forest. Feels like the human eye.
- `normal-50`: a building seen at a distance, calm compression.
- `tele-85` and longer: material, joint and facade details.
If the building does not fit, move the camera back before you choose a wider lens. A wider lens makes near objects large and far objects small.

## 2. Eye height
- Standing person: `eye_height_m` 1.6–1.7. This is the default for approach and street views.
- Seated or child view: 1.1–1.3.
- First floor or balcony: 4–6. Aerial or drone view: 20–50.
`eye_height_m` puts the eye above the ground layers (`scene.ground_layers`), so the eye follows the terrain. Read the ground layer bounds before you set `eye` x and y; the backend stops with "no ground under the eye" when the eye is outside the terrain.

## 3. Vertical correction (shift lens)
`vertical_correction: true` (default) aims the camera level and moves the frame up or down with lens shift, as a tilt-shift lens does. Vertical edges stay vertical. The trace records the residual drift in px; `render_check.py` fails a frame with drift above 0.5 px.
Set it to false only for a deliberate worm's-eye or bird's-eye view.

## 4. Framing
- Put the target on the part of the building that carries the idea (entrance, corner, main volume), not on the bounding-box centre.
- Leave air: about 10–20 % of the frame free on the side the building faces or moves toward.
- Show the ground plane and a little sky. A horizon at the frame centre is static; a low horizon makes the building tall, a high horizon shows the site.
- Foreground objects (a trunk, a path, a person) give depth and scale. They are extras: add them only when the spec lists them.
- Two-point perspective (view to a corner) shows volume; one-point (view square to a facade) shows order and symmetry.

## 5. Rule of thirds
Divide the frame into three by three. Put the main vertical edge or the entrance on a vertical third line and the horizon on a horizontal third line. Put a person or a tree at a crossing point, not at the centre.

## 6. Check after the render
The rules of sections 1–5 that a machine can measure are a gate on the final render: references/gate.md.
`py -3 scripts/render_check.py <view>.png` reads luminance, clipped pixels and drift. Then look at the image: the entrance is visible, no object cuts the main volume, the people are to scale.
