# The user's asset library

`scripts/asset_library.py` reads any user's library. It never writes, moves or packs a file there.

## Where the library is
First found wins:
1. Spec `assets.library.root`.
2. Env `BODY3_ASSETS`.
3. User config `<LOCALAPPDATA>/3body/assets.json`: `{"root": "<folder>", "ids": {"<role>": "<asset id>"}}`.

With none, every role keeps its procedural asset and the trace lists it in `asset_fallback`.
Chosen ids: spec `assets.library.ids` wins over the user config `ids`; the query picks the rest.
Never put a path or an asset id in the plugin. Check: `tests/test_render_asset_library.py`.

## Catalogue format
File `<root>/_katalog/catalog.jsonl`: one JSON object per line.

| Key | Use |
|---|---|
| `id` | Unique asset id. Spec and config `ids` name it. |
| `name` | Display name. Role `name_any` words match it (any case). |
| `category` | Slash path, for example `vegetation/trees`, `materials/paving_ground`, `people/realistic_3d`, `hdri/overcast`. Role `category` matches its start. |
| `tags` | List of words. Role `tags_any` words match them (any case). |
| `license` | Licence text. Goes into the trace `assets_used`. |
| `sha256` | Hash of the asset file. Goes into the trace. |
| `blend_path` | `.blend` path under root. Trees and people: one collection, linked. Materials: its images are appended (names end in `_diff`/`_diffuse`, `_rough`, `_nor_gl`). |
| `rel_path` | Main file under root. An HDRI role reads this file (`.hdr` or `.exr`). |

## Roles
`data/assets.json` `roles`: `category`, `name_any` (best first, scores more), `tags_any` (one point each), optional `tint`.
`bind` names the role for each tree species, material preset, the people extra and the mood's sky (`hdri_<mood>`, `-` becomes `_`).
`py -3 scripts/asset_library.py resolve spec.json` prints the role-to-id choice and the source of the root, before a render.
