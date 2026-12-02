# spec.json - what a small model fills in (it never writes geometry code from scratch)
```json
{
 "project": "Example Project (ref. Example Precedent)", "status": "DRAFT", "lang": "ID", "mono": true,
 "outputs": {"pdf_set": true, "dxf": true, "obj": false},
 "sheet": {"frame": "<the user's answer>"}, "style": {"font": "LiberationSans"},
 "grid": {"x": [0,3000,6000,9000], "y": [0,3000,6000]},
 "members": [{"id":"COL","kind":"col","section":[250,250],"mat":"ironwood","basis":"GUESS"}],
 "joints": [{"id":"D1","type":"mortise_tenon_drawbore","tenon":[150,70,120],"dowel_d":20,"offset":3,"basis":"GUESS"}],
 "sheets": [{"no":"S-02","type":"detail","size":"A0","scale":5,"details":["D1","D2","D3"]},
            {"no":"S-03","type":"iso","size":"A2","scale":"NTS"}],
 "notes": {"D1": ["PURLIN 150 X 70 X 120", "PASAK IRONWOOD O20"]}
}
```
- `sheet.frame` (required): `iso5457` | `office` | `none` | `kop:<path.dxf>`. Always ask; never default or copy it from another job. Missing → the build exits 2 with the question.
- `style.font` (optional): installed TrueType family or `.ttf` path, used by every text style, dimension, PDF and SVG. Missing → `LiberationSans` (ISO 3098 type B-like), and the build says so.
- `assets.root` (presentation builds, and the default font): the user's absolute asset folder, or `builtin`. Ask; `scripts/assets_intake.py --spec spec.json` exits 2 with the question, else prints the template path and asset index (Affinity placement reads this). Optional `assets.template`, `assets.folders`.
- Build scripts take the file as `--spec spec.json` (`stylekit.from_argv`).

Rules: every number has `basis` = SOURCE:<ref> | GUESS | USER. Scripts read this file; the model only edits values and note text. If a value is missing, mark GUESS and continue; ask at most one question.
