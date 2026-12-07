# Prompting: from a short request to a spec

`scripts/tune.py` turns the user's words into a card and a spec draft. It reads `data/lexicon.json` (words in English and Indonesian), the purpose preset in `data/framing.json`, the project profile and probe (`project.resolve`), and a reference image (`look.py`). It never parses language beyond lexicon words; you read the request and pass the words.

## Call
```
py -3 scripts/tune.py "<the user's words>" --model <project>/_render-3body/site.glb [--ref <image>] [--set FIELD=VALUE] -o spec.json
```
- Fields: `mood`, `purpose`, `quality`, `view` (eye or aerial), `lens`, `look.exposure_ev`, `look.kelvin`, `look.sun_elevation_deg`, `look.haze`. The `look.*` fields set the chosen mood preset through spec `project.data.moods`.
- Order, later wins: `[default]` purpose preset, `[project]` profile, `[reference]` image, `[user]` words, `[user]` `--set` values. A `--set` value beats a reference value.
- Mood from two words: the weather word wins over the time of day (`mood_rank` in the lexicon).
- Show the card `summary` to the user. The user accepts it with one word, or changes a field with `--set`.
- `questions` (at most 3) block the spec: ask them before the first render. Never invent site facts (location, north, context layers).

## Examples
1. Words only: `tune.py "senja mendung"` → `mood overcast [user]`, `look.kelvin 3300 [user]`, `purpose presentation [default]`; a question asks for the model.
2. With a model: `tune.py "senja, eye level, warm" --model site.glb -o spec.json` → spec passes `render_spec.py check`; the camera frames the subject box from the probe.
3. With a reference: `tune.py "" --model site.glb --ref ref.jpg` → `mood` and `look.kelvin` from the image, tagged `[reference]`.
4. User value over the reference: `tune.py "" --ref ref.jpg --set mood=overcast` → `mood overcast [user]`.

## Approval
Before the final, show `py -3 scripts/gate.py card spec.json` (mood, camera, sun, north, materials). The user approves it; then set `"approved_card": "<id>"`. A change of any of these gives a new id.

## Rounds
After each preview: `py -3 scripts/look.py compare <round>.png <ref>`. Each change names a field and a signed delta (exposure EV, kelvin, sun elevation, haze) or a new mood. Apply it with `--set`, render again. Stop when no change is left, or after 2 rounds without gain (at most 4 previews).
