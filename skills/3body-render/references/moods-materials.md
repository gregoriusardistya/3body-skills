# Moods, materials and other presets

All design knowledge for a render is data in `skills/3body-render/data/`. The scripts hold no colours, sun angles or tree sizes. To change a look, change the data first, then the code.

## 1. Pick a mood (`data/moods.json`)
| Mood | Use |
|---|---|
| `clear-noon` | Hard shadows, clear form. Facade studies. |
| `overcast` | Soft light, no hard shadows. Materials read true. |
| `golden-hour` | Low warm sun, long shadows. Presentation views. |
| `blue-hour` | Dusk sky with the interior lights on. |
| `night` | Dark uniform sky, interior lights on. |
| `white-studio` | Uniform light, every material set to one model colour. Massing views. |
| `forest-mist` | Uniform sky, dense mist, no direct sun, depth of field. |
| `forest-sun` | Sun at 30°, light haze that glows toward the sun, depth of field. |
A mood gives sky type, sun elevation, azimuth (from north, clockwise), strength and colour temperature, exposure in EV, haze and background. A `sun` block in the spec (lat, lon, datetime, tz) replaces the default sun angles with the real position.
`site.north_deg` (degrees from model +Y to true north, counter-clockwise) turns the sun into the model frame. Read it from the CAD model or ask the user. Without it, model +Y is north and the trace marks this as an assumption. Do not choose an azimuth to make a picture.
`hdri_align` turns the HDRI so that its sun meets the sun lamp: choose a sky with its sun near the same elevation. `interior` puts a warm light behind each wall opening whose material preset is in `presets`.
When `site.plate` supplies a 360° terrain panorama, pair it only with a pure-sky HDRI (no horizon hills or foreign trees in the HDRI) and set `site.plate.warm` and `site.plate.haze` to match the local climate (`[1.0, 1.0, 1.0]` neutral/cool for humid tropical or overcast sites). Interior cameras start at a higher baseline (`+1.3..1.8 EV`) with soft bounce fills near openings; do not reuse exterior exposure.

## 2. Map materials (`data/materials.json`)
`materials` in the spec maps a Rhino layer path to a preset: `{"MASSA": "concrete-exposed"}`. A layer that is not mapped renders as `clay`. Read the layer names from the model (Blender: object names start with the layer path) before you write the map.
Each preset has `base_color` (sRGB hex), `roughness` and `metallic` 0..1, optional `specular` (`Specular IOR Level`, keep raw concrete `<= 0.20` with `roughness >= 0.80` even in wet moods by darkening albedo, and grass `<= 0.10`), and optional `transmission` and `ior` for glass and water. Every created material carries `mat["3body_preset"]` so post-passes match presets reliably instead of guessing `mat.name`.
Textures: `assets.textures` maps a preset to a Poly Haven CC0 texture id (`polyhaven.py` downloads and checks it).
Surface fields of a textured preset: `tile_m` is the real size of one tile. `relief_m` is the depth of the height map; with `displace` true the meshes near the camera get true displacement, else bump. Keep `relief_m` of grass and soil at 0.02 m or less: a deeper value turns the colour dark. `macro` breaks the repeat, `wear` adds dirt, `grain` adds fine bump.
Dicing limits are in `data/framing.json` (`dicing`). A mesh larger than `max_area_m2` keeps bump only.

## 3. Trees, planting and extras
- `data/trees.json`: tree types for `scene.trees` (height, trunk radius, lean, crown_fraction, branches, leaf_size_m, bark preset).
- `data/extras.json`: the words a spec may list in `extras`. Nothing that is not in the model is added unless its word is in `extras`.
- Model placements (`planting.plan`) carry `"source": "model"`. Keep them separate from procedural scatter collision buffers (`1.6–3.0 m`), set `planting.reach_m` above `1.0` when smoothed terrain shifts elevation, and set `keep_model_view: true` to keep intentional framing trees.

## 4. Add or change a preset
1. Copy the closest entry and give it a new lower-case name with hyphens (`concrete-board-formed`).
2. Change only the values. Use measured values where you have them (a photo, a sample, a manufacturer sheet) and say so in the run notes; else mark the value as a guess.
3. Run `py -3 -B -m pytest -q tests/test_render_spec.py`. It checks the ranges of every preset.
4. Render a preview of the same view and compare with `node scripts/usage.mjs report --since 7 --skill 3body-render`.
5. A preset that an owner correction changed gets one LESSONS.md row (README.md, learning loop).
Keys that start with `_` are notes and are not read.
