# Faraday: commands and how to read the output

Repo: profile key `faraday_root`. Tests: `npm test` (real-slice tests: `FARADAY_LIVE_SLICE=1 npm test`, with Bambu Studio closed).

| Command | Function |
|---|---|
| `node cli.mjs cetak <folder|stl ...> [--proyek <3mf>] [--tebal 1.2] [--isi 10%] [--lapis 0.2] [--dinding 2] [--filamen <preset>] [--json]` | STL parts become slice-ready plates: use the owner's calibration presets, split oversized files per group of objects, flag RAWAN (fragile: overhanging, could topple), thicken thin skins, choose orientation, lay out multiple plates, choose supports, slice, check for floating parts; output Pelat-N.3mf, denah.png, laporan.txt. The project template is remembered once given. With Studio open: plates are still written, marked BELUM DIIRIS (not yet sliced) |
| `node cli.mjs gabung <folder cetak ...> --keluar <file.3mf>` | all plates become one project |
| `node cli.mjs goals` | 7 goals (fastest-rough, fine-detail, strong, TPU, material-saving, slim-tall, dimensional accuracy) |
| `node cli.mjs find <word>` | search filaments, goal cards, preparations, materials, makers |
| `node cli.mjs show goal\|prep\|material\|maker\|filament <id>` | one full card |
| `node cli.mjs recommend --goal --filament [--nozzle] [--printer] [--json]` | base profile + deltas + preparation + calibration |
| `node cli.mjs optimize --goal --filament --model <file> [--maks 12]` | real slice per candidate, the winner, preset in `_export/` |
| add `--posisi` (STL) | slice 6 positions + the original with supports, pick the one without floating parts, chosen model in `_export/`; a meter-unit STL is copied to mm |
| result of `optimize --model` | `_export/<printer>/<name>-<goal>-siap.3mf` (siap = ready): open in Bambu Studio, the printer's default plate and settings are already applied |
| `node cli.mjs show filament-settings <family>` | official filament setting values across printers and nozzles |
| `node cli.mjs optimize --project <3mf> --goal <id> [--maks 12]` | PROJECT optimization: all plates are sliced with the owner's project settings as the starting point, candidates are compared (total time and grams), plate checks (slicer warnings, bed vs glass transition, problem meshes); the winning .3mf is written to `_export/<printer>/`, the original project is not changed. Bambu Studio must be closed |
| `node cli.mjs export --goal --filament [--pasang] [--timpa]` | JSON preset; `--pasang` (install) into the Bambu Studio folder with a backup in `_cadangan/`; `--timpa` overwrites |
| `node cli.mjs local` | the owner's Bambu Studio data version, presets and calibration |
| `node cli.mjs import-project <3mf\|folder> [--iris]` | import a Bambu Studio project: saved estimate, owner choices vs system profile, mesh health; `--iris` re-slices with Studio installed (close it first) |
| `node cli.mjs projects` | imported projects: saved estimate, local slice, real result, time and gram calibration factors per printer |
| `node cli.mjs log-real --proyek <name> --pelat 1 --waktu 2j31m --gram 79.8` | record the REAL time and grams from the printer (print history is in the owner's cloud/phone, not on the laptop) |
| `node cli.mjs log --goal --filament --nozzle --outcome ok\|sebagian\|gagal [--notes]` | record a real print outcome (ok / sebagian = partial / gagal = failed) |

## Reading the output
- Each delta: up/down arrow, value, label, source, reason, trade-off. A delta without a definite value is reported as "atur manual" (set manually).
- `optimize`: a star marks the winner. `MELANGGAR ALIRAN` (violates flow) means line width x layer height x speed exceeds the filament and base profile limit. Quality goals have no automatic winner: present the table and let the owner judge.
- A row whose time and grams equal `dasar` (baseline) means that delta has no effect alone on that model.

## Common errors
- "Bambu Studio sedang berjalan" (Bambu Studio is running): ask the owner to close it, do not kill it by command.
- "Printer tidak dikenal" (unknown printer): the printer list is in `databank/printers.json` (15 Bambu printers, only the A2L verified).
- "tidak ditemukan di profil" (not found in profile): use `find`; some printers lack certain filaments (e.g. the P1P has no Bambu PLA Basic).
- Profile data is built from upstream: `npm run sync` then `node build/build.mjs <printer>`.

Deliver only the file from `gabung` (also for one plate): it slices the final file and checks every plate. A `.BELUM-LOLOS.3mf` name means not verified; do not deliver it.
