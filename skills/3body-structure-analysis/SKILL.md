---
name: 3body-structure-analysis
description: "Break a structure or construction detail down from first principles (foundation, frame, slab, wall, roof, envelope, services, joints), grounded in the owner's books via a Principle Ledger, then write structure_brief.json for 3body-drafter. Use for 'how does this stand / connect / get built' on load-bearing work, and for jalur beban, sambungan, kestabilan, struktur atap/rangka, urutan konstruksi, detail konstruksi. Do NOT use for space/program planning, drawing sheets (3body-drafter), cost (3body-cost-estimator), or a quick lookup of a standard dimension (answer directly)."
---

# 3body-structure-analysis

Scope: structural systems and construction details. Precedence: user constraints > project `AGENTS.md` > this skill. Check structure against stated constraints, never looks alone, and never invent unchosen systems.

## Triage & Protocol
Quick lookup or reversible question -> answer directly (label known/inferred/guessed). Load-bearing work:
1. Ask goal + user's hypothesis with confidence (one line); offer 2–3 candidates if blank without picking.
2. Separate intent from proposed method; state whether the method fits.
3. **Ground:** grep `references/principles-ledger.md` first. If missing, extract ONCE from a named book (title + chapter; <=2-line principle, source + page, design implication, <15-word quote). Never cite unopened books; mark unread/scanned claims `GUESS`.
4. **Model in order:** load path -> continuity -> movement/tolerance -> envelope/weatherline -> services -> construction sequence (formwork/pour/strip or erection).
5. **Communicate detail:** see `references/detail-communication.md` (90/10 rule: tested assemblies for 90%).
6. Probe the cheapest uncertainty (hand calc, precedent, mock-up). If no image tool exists, return source URLs without describing unseen images.
7. Hand off to `3body-drafter` (principle section first, then technical detail).
8. **Close:** one-sentence principle, key uncertainty, `"If [cue], then I [action]"`, and <=1 owner question.

## Handoff contract (`structure_brief.json`) & Sheet Boundary
`3body-drafter` reads only `structure_brief.json` (`basis` mandatory on every member/joint):
```json
{
  "members": [{"id": "str", "kind": "str", "section": "str", "mat": "str", "basis": "SOURCE:<book p.|URL> | GUESS | USER"}],
  "joints":  [{"id": "str", "type": "str", "dims": "str", "basis": "SOURCE:... | GUESS | USER"}],
  "load_path": ["line 1", "line 2", "line 3"],
  "principle_ids": ["ledger ids used"],
  "open_questions": ["str"]
}
```
- Unknown size -> `"section": "UNSET"`, `"basis": "GUESS"`. Do not ask about OBJ/3D here.
- **Architectural-sheet boundary:** keep raw engineering forces (`kN`, `kPa`, formulas, FE results) inside `structure_brief.json` and reports. Architectural sheets present exploded/layered anatomy, model-measured sizes, plain-language load-path arrows, and open questions for the structural engineer (unless the user asks for engineering values on sheets).

## Calculation & Failure Handling
- Hand calc first (weights, tributary, thrust); accept Karamba/FE only when each load-case sum matches hand calcs (`references/karamba.md` for trial limits, A-frame thrust, live MCP).
- Unreadable ledger/book -> continue with `GUESS` labels and list missing sources in `open_questions`. Karamba timeout -> use hand calc and mark FE `not run`.
Hands off to: `3body-drafter`, `3body-rhino-gh`, `3body-cost-estimator`, `3body-thinker`. Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-structure-analysis --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder.
