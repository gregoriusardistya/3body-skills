# Spec keys, passes, layers and checks

## Spec keys (added to a 3body-render spec)
| Key | Value |
|---|---|
| people[] | `asset`, `kind` `3d` or `cutout`, `at` [x, y] or `along` {layer, count, spacing_m, side, offset_m}, `height_m`, `face` `camera` or degrees, `activity`, `license` |
| output.passes | `["beauty", "alpha", "depth", "mist"]` |
| site.plate | `path`, `rotation_deg` (compass bearing of the centre column) |

A 3D asset stands one time. A cutout is a PNG with a transparent background. The engine puts the people in the render with a contact shadow.

Place people with intent. Each figure stands on a walkable surface (paving, road, plaza) and walks along that surface toward a real destination (the entrance, a path, a seat). A figure never stands in water, in planting, or on a stair edge, and never walks toward water, planting or a wall.

## Passes
The engine writes `<tag>.<pass>.png|exr` and lists them in the trace `passes`. Depth is a float EXR in metres (a 16-bit PNG is read as millimetres). Mist is 0 at the camera and 1 far away.

## Layers (back to front, all normal blend)
| File | Content |
|---|---|
| sky | The beauty render, complete. |
| plate | Land of the site photo where the render alpha is empty. The photo sky of a 360 photo is cut away. A flat photo fills all of the empty area. |
| render | Beauty with the alpha pass. |
| haze | Overcast haze colour with strength from mist or depth. `--haze 0..1` scales it. |

`<tag>-hero.png` is the flat stack with the grade of 3body-render. The layers are not graded: apply the grade or your own on top. `manifest.json` lists the order and the round. `licenses.json` lists each asset and the `unrecorded` ones (the site photo has no licence key).

## Checks (exit 1, FAULT)
| Check | Rule |
|---|---|
| passes | Each listed pass is in the trace, the file is there, and the size equals beauty. |
| licence | Each person in the spec has a `license`. |
| people | The trace has the people, with feet [x, y, z] and height. |
| horizon | Standing adult: eye line (0.935 x height above the feet) is near the camera eye. Limit = 0.30 m + the camera height above 1.65 m (either side). Children and seated people are not checked. |
| camera | The camera is level. |
| rounds | 3 composite rounds for one render. Then `--override "<reason>"`. |

Not checked: surface under the feet and walking direction (look at each figure), cutout light and style, floating figures on stairs, the match of the photo perspective. Look at the image.
