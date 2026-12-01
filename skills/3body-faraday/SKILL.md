---
name: 3body-faraday
description: "Optimise Bambu Lab 3D printing (A2L and 14 other Bambu printers) through the Faraday CLI: slicer settings, 3D file preparation, calibration, and print time and grams measured by real Bambu Studio slicing. Use when the owner mentions Faraday, Bambu Studio, A2L, filament (filamen), slicer settings, print time (waktu cetak), presets or calibration (kalibrasi). Do NOT use for repairing meshes or modelling in Rhino (3body-rhino-gh), or for controlling the printer."
---

# Faraday: Bambu print optimisation

Run `node cli.mjs ...` from the Faraday folder (`P:/3°BODY/3BODY LABS/Faraday`). Precedence: the owner > AGENTS.md > this file.

## Workflow
0. Printing a 3D part: ask what has already been printed, then run calibration with `cetak --filamen` (references/commands.md); do not write a layout script.
1. `recommend --goal <id> --filament "<name>" [--nozzle 0.4] [--printer a2l]`: goals come from `goals`; find the filament name with `find`. Output: base profile, reasoned deltas, 3D file preparation, calibration plan.
2. With a model: `optimize --goal ... --filament ... --model <stl|3mf>` slices candidates with bambu-studio.exe and picks the fastest or most economical. Bambu Studio must be closed; ask the owner to close it, never kill it.
3. Install a preset only with the owner's approval: `export ... --pasang` (automatic backup). Without `--pasang` results go only to `_export/`.
4. After a real print: `log --outcome ok|sebagian|gagal` (ok / partial / failed). Only this marks a setting "tested".

## Honesty rules
- Label every claim (measured / inferred / guess) and report untested or tested status as it is.
- Printers other than the A2L are unverified: their cards are guidance only.
- Slice time and grams are slicer numbers, not print guarantees; deltas without measured effect are reported as they are.
- Handover: compare mesh and G-code paths with the default; if there is no meaningful difference, say they are the same. RAWAN (at risk): change orientation or split.
- Never open BambuStudio.conf, change the owner's presets, or write numbers that did not come from a command.

Commands, reading output, errors: references/commands.md.
Hands off to: 3body-rhino-gh (mesh repair and orientation in Rhino), 3body-thinker (costly or irreversible choice). Learning loop: README.md.
Close every run: `node ../../scripts/usage.mjs outcome --skill 3body-faraday --status ok|partial|failed --outputs <every deliverable>`; scratch goes to a temp folder, never beside deliverables.
