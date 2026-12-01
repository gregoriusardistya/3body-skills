# spec.json - what a small model fills in (it never writes geometry code from scratch)
```json
{
 "project": "SPA 5 UNPAR (ref. Meru Sanur)", "status": "DRAFT", "lang": "ID", "mono": true,
 "outputs": {"pdf_set": true, "dxf": true, "obj": false},
 "grid": {"x": [0,3000,6000,9000], "y": [0,3000,6000]},
 "members": [{"id":"COL","kind":"col","section":[250,250],"mat":"ironwood","basis":"GUESS"}],
 "joints": [{"id":"D1","type":"mortise_tenon_drawbore","tenon":[150,70,120],"dowel_d":20,"offset":3,"basis":"GUESS"}],
 "sheets": [{"no":"S-02","type":"detail","size":"A0","scale":5,"details":["D1","D2","D3"]},
            {"no":"S-03","type":"iso","size":"A2","scale":"NTS"}],
 "notes": {"D1": ["PURLIN 150 X 70 X 120", "PASAK IRONWOOD O20"]}
}
```
Rules: every number has `basis` = SOURCE:<ref> | GUESS | USER. Scripts read this file; the model only edits values and note text. If a value is missing, mark GUESS and continue; ask at most one question.
