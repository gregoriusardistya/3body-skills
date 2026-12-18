# 3BODY LABS — Skills & Agent Suite (v0.5)

`3body-labs` is maintained by **3BODY LABS** · Status: **Active**

Ten interconnected architectural skills, eight specialised agents, and a usage tracker. This file is the single home of the network map, the run chain, shared rules, the learning loop, and brand/legal attribution; each `SKILL.md` carries only one `Hands off to:` line and one `Close every run:` line.

| Skill | Role | Typical input → output (owned contract) |
|---|---|---|
| `3body-thinker` | Judgment: frame, challenge, choose, decision log | question → decision + log line |
| `3body-peta` | Site and GIS evidence: GEE/geemap + QGIS/PyQGIS (19 on-demand guides) | location/DEM → slope, contours, land cover, site layers for Rhino |
| `3body-rhino-gh` | Intent → 3D in live Rhino/GH; GSB/KDB tests; GH canvas tidy (`references/gh-tidy.md`) | spec → model, captures, margins; messy canvas → grouped, readable canvas |
| `3body-structure-analysis` | Structure and construction logic | massing → members, joints, `structure_brief.json` |
| `3body-drafter` | ISO drawing sets (DXF polylines, Rhino 8 Model Space + Layout Tabs, layered PDF/SVG) | brief + model → PDF/DXF sheets, `handoff.json` |
| `3body-affinity` | Sheet layout & finishing in Affinity from a checked drafter handoff | `handoff.json` → template frame, callout column, PNG/PDF export |
| `3body-render` | Engine-free architectural rendering via Blender Cycles or Rhino Cycles on GPU | model + `render_spec.json` → GPU render, exposure/vertical check |
| `3body-photomontage` | Hero photomontage on the `3body-render` engine: people, site photo, layered composite | render passes + site photo → hero PNG, layers, asset licences |
| `3body-cost-estimator` | Quantity surveying, WBS/QTO/BOQ/AHSP and time–cost comparisons | model + spec → BOQ, RAB (`estimate.json`), optional crew and access scenarios |
| `3body-faraday` | Bambu Lab print optimisation via 3BODY Faraday | goal + filament + model → preset, measured time/grams |

Spatial programming (adjacency, zoning, room lists) is outside this plugin and handled by **3BODY Euler**.

## Installation & Updates (Claude Code & OpenAI / Codex)

### Claude Code (Private Marketplace)
Requires GitHub access to the private repository (`gh auth login` + `gh auth setup-git`, or `GITHUB_TOKEN`).

```text
/plugin install 3body-labs --marketplace gregoriusardistya/3body-skills
```

To sync updates manually at any time, run `/plugin marketplace update`. For offline resilience on private remotes, set `CLAUDE_CODE_PLUGIN_KEEP_MARKETPLACE_ON_FAILURE=1`.

### OpenAI / Codex Compatibility
This suite ships with `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, and `skills/<skill>/agents/openai.yaml` metadata for all 10 skills so it can be loaded directly by Codex and OpenAI-compatible Agent Skills hosts.

## Visual Workflow, Tools & Usage Architecture

### 1. End-to-End Architectural Workflow

```mermaid
flowchart LR
  subgraph Decision["Decision Layer"]
    thinker["3body-thinker (frame, challenge, log)"]
  end

  subgraph Upstream["1. Site and Program"]
    euler["3BODY Euler (spatial program)"]
    peta["3body-peta (GEE, QGIS, DEM, contours)"]
  end

  subgraph Model["2. 3D Model and Structure"]
    rhino["3body-rhino-gh (Rhino 8 / GH via 3BODY Monge)"]
    struct["3body-structure-analysis (load paths, joints)"]
  end

  subgraph Outputs["3. Parallel Delivery Tracks"]
    drafter["3body-drafter (DXF, Rhino sheets, PDF)"]
    affinity["3body-affinity (sheet layout and export)"]
    render["3body-render (Blender / Rhino Cycles GPU)"]
    photo["3body-photomontage (hero composite + licences)"]
    cost["3body-cost-estimator (WBS, QTO, BOQ, RAB)"]
    faraday["3body-faraday (Bambu Lab slicing and .3mf)"]
  end

  euler -->|"program brief"| rhino
  peta -->|"site layers"| rhino
  rhino <-->|"massing and brief"| struct
  thinker -.->|"load-bearing choices"| Model

  rhino -->|"spec.json"| drafter
  struct -->|"structure_brief.json"| drafter
  drafter -->|"handoff.json"| affinity

  rhino -->|"render_spec.json"| render
  render -->|"render passes"| photo

  rhino -->|"model + spec"| cost
  struct -->|"members + specs"| cost

  rhino -->|"STL / 3MF"| faraday
```

### 2. Tools, Agents & Usage Loop

```mermaid
flowchart TD
  user["User Prompt (Claude Code / OpenAI Codex / Agent Host)"]
  router["3body-labs Plugin Router (10 Skills + 8 Agents)"]

  subgraph Agents["Specialized Agents (agents/)"]
    plan["scout / analyst / architect (research and plan)"]
    exec["builder / verifier (implement and check)"]
    domain["rhino-gh / render / affinity (live tool slices)"]
  end

  subgraph Tools["Deterministic Tools and External Hosts"]
    cli["Bundled Python and Node CLIs (scripts/)"]
    mcp["MCP Servers (3BODY Monge, 3body-blender)"]
    apps["External Apps (Rhino 8, Blender, QGIS, Affinity, Bambu Studio)"]
  end

  subgraph Loop["Verification and Learning Loop"]
    check["Automated Checkers (verify_dxf, render_check, reconcile_estimate)"]
    track["Usage Tracker (hooks/track.mjs + scripts/usage.mjs)"]
    lessons["Metrics and LESSONS.md (continuous improvement)"]
  end

  user --> router
  router --> Agents
  Agents --> Tools
  cli --> apps
  mcp --> apps
  Tools --> check
  check --> track
  track --> lessons
  lessons -.->|"next session"| router
```

### Run Chain Rules & Contracts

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
1. Before a task: run `node scripts/usage.mjs report --since 7` (failed runs, orphans, cost, tool errors) and read only the `LESSONS.md` rows (`<workspace root>/LESSONS.md`) whose trigger matches.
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

## Agents (`agents/`)

| Agent | Model tier | Role |
|---|---|---|
| `scout` | Haiku | Read-only locator: fast file inventories, searches, counts, and fact extraction |
| `analyst` | Sonnet | Read-only deep reader: root-cause analysis, spec/diff review, and documentation audits |
| `architect` | Opus | Planner for hard design decisions, module boundaries, and cross-system contracts |
| `builder` | Sonnet | Implements one specified slice (≤400 diff lines) test-first and runs checks |
| `verifier` | Sonnet | Adversarial checker: independently re-runs checks before any claim of completion |
| `rhino-gh` | Sonnet | Executes one specified Rhino 8 / Grasshopper slice via 3BODY Monge MCP |
| `render` | Sonnet | Renders one checked render spec via Blender Cycles (GPU) and returns trace/check results |
| `affinity` | Sonnet | Arranges one checked drafter sheet in Affinity from `handoff.json` |

---

## Brand Architecture & Lifecycle

This repository follows the **3BODY** masterbrand hierarchy:

- **L1 Masterbrand:** `3BODY`
- **L2 Division:** `3BODY LABS` (research and computational design software)
- **L3c Tool / Plugin Suite:** `3body-labs` (containing `3body-*` skills)
- **Lifecycle Status:** `Active`

Related **3BODY LABS** systems: **3BODY Euler** (architectural programming), **3BODY Monge** (Rhino 8 / Grasshopper MCP gateway), **3BODY Faraday** (3D-print optimisation), and **Maxwell** (internal studio workbench).

---

## Credits & Attribution

Operational credit and legal ownership are kept separate:

- **Maintained by (Credit):** 3BODY LABS (a division of 3BODY).
- **Copyright & Ownership (Legal):** © 2026 Gregorius Ardistya. All rights reserved.
- **Trademarks:** `3BODY` and `3BODY LABS` are trademarks of the copyright holder.
- **Licence:** Proprietary (`LicenseRef-3BODY-Proprietary`). See [`LICENSE`](LICENSE) for full terms.
- **Contributors:** Gregorius Ardistya (Founder & Lead Architect) — see [`CONTRIBUTORS.md`](CONTRIBUTORS.md) and Git history. Software tools, language models, and AI assistants are not credited as authors.

### Third-Party Notices

Third-party components retain their own copyright and licence and are never presented as 3BODY work. See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) for the complete list, including:

- **QGIS Claude Skill Package** (`skills/3body-peta/references/qgis/`) — `Impertio-Studio/QGIS-Claude-Skill-Package`, MIT License, Copyright (c) 2026 OpenAEC Foundation. Full licence text: [`skills/3body-peta/references/qgis/LICENSE`](skills/3body-peta/references/qgis/LICENSE).
