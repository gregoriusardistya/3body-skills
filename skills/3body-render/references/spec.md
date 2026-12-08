# render_spec.json keys

One spec describes one render job for any engine. `scripts/render_spec.py check` reads it and lists each fault; `normalize` fills the defaults. `tests/test_render_docs.py` makes sure this file and the checker agree: the example passes `check`, and the table names every key the checker reads.

## Example (passes `check` when `model` is a real file)
```json
{
  "version": 1,
  "engine": "blender",
  "model": "<project>/_render-3body/site.glb",
  "output": {"dir": "<project>/_render-3body/blender-preview", "width": 1400, "height": 1000, "format": "png", "round": 1, "samples": 128, "passes": ["beauty", "alpha"]},
  "views": [
    {"name": "approach-south",
     "camera": {"source": "explicit", "eye": [-55, -38.5, 0], "target": [27, 3, 12], "lens": "natural-35", "eye_height_m": 1.7},
     "vertical_correction": true},
    {"name": "plaza", "camera": {"source": "named_view", "name": "Eks 01"}}
  ],
  "people": [{"asset": "<people>/walking-back.png", "kind": "cutout", "at": [-20, -22], "height_m": 1.68, "face": "camera", "activity": "walks", "license": "<licence text>"}],
  "mood": "forest-sun",
  "purpose": "presentation",
  "project": {"context": ["Neighborhood::*"], "ignore": ["Tmp*"], "north_deg": 0,
              "location": {"lat": -6.9, "lon": 107.6, "elevation_m": 700}},
  "sun": {"lat": -6.9, "lon": 107.6, "datetime": "2026-12-02T16:30", "tz": 7},
  "materials": {"MASSA": "concrete-exposed", "KONTUR": "forest-floor"},
  "extras": ["trees", "vegetation", "people", "path", "ground-texture"],
  "quality": "preview",
  "site": {"north_deg": 0, "plate": {"path": "<project>/_render-3body/site-360.jpg", "rotation_deg": 300}},
  "planting": {"placements": "<project>/_render-3body/site.plants.json", "layers": {"Land::Trees*": {"ids": ["<asset id>"], "per": 1}}},
  "scene": {
    "ground_layers": ["KONTUR"],
    "trees": {"species": ["birch", "eucalyptus"], "area": [-66, -42, 95, 95], "spacing_m": 6, "at": [[-50.2, -32.5]], "seed": 11},
    "ground_cover": {"area": [-66, -42, 30, 2], "per_m2": 60, "height_m": [0.06, 0.25], "seed": 11},
    "people": [[-12.5, -19.0]],
    "path": {"points": [[-57.7, -39.9], [26.5, -2]], "width_m": 1.1},
    "ground_smooth": {"area": [-66, -42, 32, -3], "cell_m": 1.0, "radius_m": 2.5}
  },
  "assets": {"hdri": "misty_pines", "res": "2k", "textures": {"forest-floor": "forest_leaves_02"},
             "library": {"root": "<assets>/3D", "ids": {"tree_pale_trunk": "<asset id>"}}}
}
```

## Keys
| Key | Rule |
|---|---|
| `version` | Spec format version. Default 1. |
| `engine` | `blender` (reads .3dm .glb .gltf .fbx .obj .blend) or `rhino` (reads .3dm). |
| `model` | Path to an existing model file. Make a .glb from Rhino with `rhino_export.py`. |
| `output` | Object. Required. |
| `output.dir` | Folder for the PNG and its `.trace.json`. A preview writes `round<N>.png` (`preview-<view>.png` without `round`); a final writes `final-<tag>.png` (`final-<view>.png` without `tag`). With more views, `-<view>` follows. A final is never written over: the render stops. |
| `output.round` | Integer ≥ 0, previews only: the round number in the file name. |
| `output.samples` | Integer 1..4096. Default: 64 for `preview`, 600 for `final`. |
| `output.width` | Integer 256..16000 px. |
| `output.height` | Integer 256..16000 px. |
| `output.format` | `png` (default), `exr` or `jpg`. |
| `output.passes` | List of `beauty`, `alpha`, `depth`, `mist` (Blender). Files `<image stem>.<pass>.png` (`depth` is `.exr`, metres); the trace lists them in `passes`. `alpha`, `depth` and `mist` come from a short second render with a transparent film and no fog. |
| `people` | List of figures, one object each, feet on the surface; a cutout gets a contact shadow disc. `{asset, kind, at or along, height_m, face, activity, license}`. `kind` `3d`: `asset` is a library id; each 3D variant stands once. `cutout`: `asset` is a PNG path (absolute or below the library root); the plane turns to the camera. `license` is necessary. `at` [x, y], or `along` {`layer`, `count`, `spacing_m`, `side` left or right of the view, `offset_m` inside the edge}. `face` `camera` or heading in degrees from +X (3D only). A figure closer than 2 m or over the entrance is a fault. Trace: `people`, `bbox_by_category`. |
| `views` | List with one or more views. Each name is unique. |
| `views[].name` | File name of the view. |
| `views[].camera` | `source` is `named_view` (+ `name` of a Rhino named view) or `explicit` (+ `eye`, `target`, `lens` or `lens_mm`). The checker refuses a camera without a source. |
| `views[].camera.eye` | [x, y, z] in model metres. With `eye_height_m`, z is replaced by ground + height. |
| `views[].camera.target` | [x, y, z]; not equal to `eye`. |
| `views[].camera.lens` | A name in `data/lenses.json`; `normalize` adds `lens_mm`. Or give `lens_mm` 10..200 directly. |
| `views[].camera.eye_height_m` | 0.3..50 m above the ground layers. 1.6–1.7 m is a standing person. |
| `views[].vertical_correction` | Shift-lens correction, default true: vertical edges stay vertical. |
| `mood` | A name in `data/moods.json` (sky, sun, exposure, mist). |
| `purpose` | `presentation` (default) or `design-check`: a preset in `data/framing.json` (shots, light, context style, preview size). Wins over the project profile. |
| `project` | Optional. Overrides the project profile `_render-3body/project.json` (same keys) for this spec. `project.resolve` reads profile, probe and spec. |
| `project.context` | Layer globs that are context: out of the subject box, styled by `context_style`. No context in the profile and the spec: all layers are subject, and one layer with a footprint > 4x the rest gives a suggestion and `framing_warning`. |
| `project.ignore` | Layer globs that are left out of framing. |
| `project.north_deg` | Degrees from model +Y to north, counter-clockwise. Default: the probe (Rhino EarthAnchorPoint). |
| `project.location` | {lat, lon, elevation_m} of the site. Default: the probe; the owner confirms it in project.json. |
| `sun` | Optional. Real sun position for the place and time. |
| `sun.lat` | -90..90. |
| `sun.lon` | -180..180. |
| `sun.datetime` | ISO local time, for example `2026-12-02T16:30`. |
| `sun.tz` | Hour offset -12..14 (WIB = 7). |
| `materials` | {layer path: preset in `data/materials.json`}. A layer that is not listed renders as `clay`. |
| `extras` | Words from `data/extras.json`. Nothing that is not in the model is added unless its word is here. |
| `planting` | Optional. Replaces proxy planting with library assets: `placements` (the .plants.json of `rhino_export.export_live`) and `layers` {layer glob: `ids`, `per`, `spread_m`, `height_scale`, `max_height_m`}; `scatter` [{`on`, `ids`, `per_m2`, `height_m`, `area`, `sink_m`}] for grass on the lawn or a tree line on the hills. Site dressing in `scatter`: `faces` + `slope_deg` + `lean_deg` put plants on banks and risers; `near` {`layers`, `within_m`} makes a verge along a road edge; `points` sets a framing tree. A `faces` or `near` rule that puts no plant is a fault; `seed`, `clear_eye_m`. |
| `quality` | `preview` (default, low samples) or `final`. |
| `scene` | Optional geometry that is not in the model. Each part needs its word in `extras`. |
| `scene.ground_layers` | Terrain layers that the scene parts stand on. Required when a scene part is present. |
| `scene.trees` | Extra `trees`. `species` from `data/trees.json`, `area` [x0, y0, x1, y1], `spacing_m` ≥ 1, `at` [[x, y]] fixed trees; optional `keep_clear` layers, `clear_boxes`, `seed`. |
| `scene.ground_cover` | Extra `vegetation`. `area`, `per_m2`, `height_m` [low, high] with 0 < low < high ≤ 2, `seed`. |
| `scene.people` | Extra `people`. List of [x, y] points. |
| `scene.path` | Extra `path`. `points` (two or more [x, y]) and `width_m` > 0. |
| `scene.ground_smooth` | Extra `ground-texture`. Smooths 1 m contour terraces in `area`; `cell_m` 0.25..5, `radius_m` 0..10. |
| `assets` | Optional Poly Haven CC0 ids (`polyhaven.py` downloads and caches them). |
| `assets.hdri` | HDRI sky id. |
| `assets.res` | `1k`, `2k` (default) or `4k`. |
| `assets.textures` | {material preset: texture id}. |
| `assets.library` | The user's own asset library first (`asset_library.py`, read only, catalogue format in references/asset-library.md); Poly Haven fills only the gaps. Roles and queries: `data/assets.json`. A role without an asset keeps the procedural asset; the trace lists it in `asset_fallback`, and the used ids and licences in `assets_used`. |
| `assets.library.root` | Library folder that holds `_katalog/catalog.jsonl`. Without it: env `BODY3_ASSETS`, then `<LOCALAPPDATA>/3body/assets.json` `root`; with none, every role keeps its procedural asset. |
| `assets.library.ids` | {role: asset id}; roles are the keys of `roles` in `data/assets.json`. Wins over the user config ids and the query. |
| `site` | `{north_deg?, plate?}`. `north_deg`: degrees from model +Y to true north, counter-clockwise. |
| `site.plate` | `{path, rotation_deg?, strength?}`: a 360° equirectangular site photo behind the model. Only the camera sees it; the light stays from the sky and the sun. The photo sky is cut and the land is graded warm. `rotation_deg` is the compass bearing of the image centre column. Use a photo with 20 px per degree or more (7200 px wide); a smaller one looks soft in a final. |
