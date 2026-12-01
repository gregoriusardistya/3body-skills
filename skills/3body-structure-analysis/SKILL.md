---
name: 3body-structure-analysis
description: "Break a structure or construction detail down from first principles (foundation, frame, slab, wall, roof, envelope, services, joints), grounded in the owner's books via a Principle Ledger, then write structure_brief.json for 3body-drafter. Use for 'how does this stand / connect / get built' on load-bearing work, and for jalur beban, sambungan, kestabilan, struktur atap/rangka, urutan konstruksi, detail konstruksi. Do NOT use for space/program planning, drawing sheets (3body-drafter), cost (3body-cost-estimator), or a quick lookup of a standard dimension (answer directly)."
---

# 3body-structure-analysis

Scope: all structure and construction detail. Precedence: the owner's stated constraints > project AGENTS.md > this skill. Check structure against stated constraints, not looks. Never add systems the owner did not choose.

## Triage
Quick lookup or reversible small question → answer directly, label known/inferred/guessed. Load-bearing work → protocol below.

## Protocol
1. Ask goal + the owner's first hypothesis with confidence (one line). If blank, offer 2–3 candidates; do not pick.
2. Separate intent from proposed method; say whether the method fits the goal.
3. Ground: grep `references/principles-ledger.md` by topic first. If the principle is missing, extract it ONCE from a book the owner names (title + chapter) and add an entry: principle in own words (≤2 lines), source + page/line, implication for this design, quote <15 words. Never cite a book you did not open. Do not scan Galileo/. If the text is not extracted or scanned (needs OCR) and cannot be read now, mark the claim GUESS and say so.
4. Model in order: load path → continuity → movement/tolerance → envelope/weatherline → services → construction sequence (formwork/pour/strip, or erection).
5. Detail communication: references/detail-communication.md (90/10 rule: standard tested assemblies for 90%).
6. Probe the cheapest uncertainty (hand calc, precedent, mock-up). Label every claim known / inferred / guessed. Precedents: use an image/web tool if present; otherwise give source URLs and say no images were fetched.
7. Hand to 3body-drafter (principle section first, then technical detail).
8. Close: principle in one sentence; what is uncertain; "If [cue], then I [action]"; at most one question the owner must answer.

## Handoff contract: structure_brief.json
3body-drafter reads only this file. Strict: no extra properties; `basis` is mandatory on every member and joint.
```json
{
  "members": [{"id": "str", "kind": "str", "section": "str", "mat": "str", "basis": "SOURCE:<book p.|URL> | GUESS | USER"}],
  "joints":  [{"id": "str", "type": "str", "dims": "str", "basis": "SOURCE:... | GUESS | USER"}],
  "load_path": ["line 1", "line 2", "line 3"],
  "principle_ids": ["ledger ids used"],
  "open_questions": ["str"]
}
```
Missing size → emit the member with `"section": "UNSET"` and `"basis": "GUESS"`; never invent a number. Do not ask about OBJ/3D here; 3body-drafter's intake owns that question.

## Calculation step
Hand calc first (weights, tributary, thrust); a Karamba/FE result is used only when it matches each load-case sum, reporting % difference per member. Karamba licence limits, A-frame thrust and live-MCP rules: references/karamba.md.

## Failure handling
Ledger or book unreadable → continue with GUESS labels, list the missing source under open_questions. Karamba/Rhino timeout → use the hand-calc result, mark FE "not run".
Hands off to: 3body-drafter, 3body-rhino-gh, 3body-cost-estimator, 3body-thinker. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-structure-analysis --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder, never beside deliverables.
