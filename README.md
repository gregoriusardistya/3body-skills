# 3BODY LABS skills (v0.4)

Seven interconnected skills plus a usage tracker. This file is the single home of the network map, the run chain, shared rules and the learning loop; each SKILL.md carries only one `Hands off to:` line and one `Close every run:` line.

| Skill | Role | Typical input → output (owned contract) |
|---|---|---|
| `3body-thinker` | Judgment: frame, challenge, choose, decision log | question → decision + log line |
| `3body-peta` | Site and GIS evidence: GEE/geemap + QGIS/PyQGIS (19 on-demand guides) | location/DEM → slope, contours, land cover, site layers for Rhino |
| `3body-rhino-gh` | Intent → 3D in live Rhino/GH; GSB/KDB tests; GH canvas tidy (`references/gh-tidy.md`) | spec → model, captures, margins; messy canvas → grouped, readable canvas |
| `3body-structure-analysis` | Structure and construction logic | massing → members, joints, `structure_brief.json` |
| `3body-drafter` | ISO drawing sets (style work on hold, see `docs/REWORK-2026-12.md`) | brief + model → PDF/DXF sheets |
| `3body-cost-estimator` | WBS/QTO/BOQ/AHSP cost | model + spec → BOQ, RAB (`estimate.json`) |
| `3body-faraday` | Bambu Lab print optimisation via Faraday | goal + filament + model → preset, measured time/grams |
| `3body-photomontage` | Hero photomontage on the 3body-render engine: people, site photo, layered composite | render passes + site photo → hero PNG, layers, licences |

Spatial programming (adjacency, zoning, room lists) is outside this plugin; the former `1st-body-thinker` is archived in `3BODY LABS/_arsip/skills-1st-body-thinker-2026-12-01/`.

## Run chain
```
3body-thinker ⇄ (every load-bearing choice)
3body-peta → 3body-rhino-gh ⇄ 3body-structure-analysis → 3body-drafter → 3body-cost-estimator
                    └→ 3body-faraday (physical study model)
```
Each hop follows the same four steps:
1. Read the upstream contract read-only.
2. Produce your own contract.
3. Run that skill's check and pass it before handing on.
4. Close the run with `scripts/usage.mjs outcome`.

Contracts: `structure_brief.json` (schema in 3body-structure-analysis/SKILL.md), drafter `spec.json` (references/spec-schema.md), estimator snapshot (references/data-contract.md), terrain hand-off (3body-peta/references/qgis/INDEX.md "3BODY site recipe").
A chain of 2–3 light skills runs in one session. A chain of 4 or more skills, or any heavy MCP stage, runs one subagent per stage, and each subagent returns only its contract path, check status and next step.

## Shared rules (every skill states these in one line; full form here)
- Precedence: the owner's explicit instruction > project AGENTS.md > the skill.
- Language: plugin text is English; answer in the language of the owner's last message (default Indonesian).
- Never claim a tool run, capture, image or file that was not produced in this session; on failure, report the exact error and mark the result unverified/DRAFT.
- Tools first: use the skill's bundled scripts; if a needed tool is missing, build a reusable one (CLI with `--help`, JSON on stdout, exit 0/1/2) before doing the request with it. See `docs/REWORK-2026-12.md` §2b.
- Clean outputs:
  - Deliverables go only where the owner names, or to `<project>/_3body/<skill>/`.
  - Scratch, previews and debug files go to a temp folder.
  - Never overwrite the owner's files.
  - Every deliverable is declared in the run's outcome; any other file the session wrote is reported as an orphan.

## Usage tracker (audit + learning loop)
`hooks/hooks.json` logs every Skill call, every Write/Edit and every tool call (MCP included, with ok or error), plus the tokens of each request, to the usage log. `skills/3body-render/scripts/metrics.py` adds one `render` event per image (engine, seconds, samples, size, drift, check scores, spec hash, scene counts). The log is `$THREEBODY_USAGE_LOG`, else `<3BODY root>/state/skill-usage.jsonl`, else `~/.3body/`. The agent closes each run with:
```
node scripts/usage.mjs outcome --skill <name> --status ok|partial|failed --outputs a,b [--note "..."]
node scripts/usage.mjs report [--since 7] [--skill <name>]   # invocations, outcomes, tokens and USD per skill, open runs, orphans, per session: tool calls, error rate, USD
node scripts/usage.mjs report --since 7 --skill 3body-render   # adds renders: count, median and p90 seconds, pass rate, drift, rounds, trend
```
Hooks never block a session.

## Learning loop
1. Before a task: run `node scripts/usage.mjs report --since 7` (failed runs, orphans, cost, tool errors) and read only the LESSONS.md rows (`P:/3°BODY/LESSONS.md`) whose trigger matches.
2. Each failed check (`py -3 skills/3body-render/scripts/render_check.py <png>`) or owner correction gets one LESSONS.md row in the same turn: cause → rule → automatic check → file changed.
3. Fix the data first (`data/moods.json`, `materials.json`, `trees.json`, lenses in the spec), then the code. A script or test comes before text; put text in a reference file, not in SKILL.md.
4. Render the same view again. Every render logs itself, so the new run is compared with the old one.
5. Compare: `node scripts/usage.mjs report --since 7 --skill 3body-render`. Read `rounds_to_pass`, `check_pass_rate`, `median_drift_px`, `seconds.median` and `trend`.
6. Close the row only when its check fails on the original case and passes after the fix, and `trend` does not get worse.
7. A rule that comes back is unclear: make its check stronger, not its wording.

## Checks
- `py -3 -B tests/check_skills.py`:
  - name = folder, and every description has a negative trigger;
  - strict YAML frontmatter;
  - ≤900 words per SKILL.md and ≤5,100 in total;
  - no copied footer and no runtime junk (`.pyc`, audit dumps);
  - every relative path, hand-off and `openai.yaml` handle resolves;
  - the QGIS router matches its guides;
  - every `scripts/` folder has an `INDEX.json` (`name`, `kind` cli|library, `purpose`, `example`) that lists every script and no missing file; each CLI answers `--help` with a usage text and exit 0; no library runs calls or loops on import.
- `node --test tests/usage.test.mjs`: the tracker.
- Budgets may only go down.

Rework plan and task chain: `docs/REWORK-2026-12.md`. Audit behind v0.3: `docs/AUDIT-2026-11-17.md`.

## Credits
QGIS guides: Impertio-Studio/QGIS-Claude-Skill-Package (MIT, © 2026 OpenAEC Foundation), see `skills/3body-peta/references/qgis/LICENSE`.
Agents (`agents/`): scout (search), analyst (read), architect (plan), builder (build), verifier (check), rhino-gh (live Rhino slice).
