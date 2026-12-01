# Blueprint: menguji dan mengukur skill 3body-labs (draf untuk ditinjau pemilik, 2026-11-17)

Tujuan: menjawab tiga pertanyaan dengan angka, bukan prosa.
1. **Pemilihan:** apakah skill yang benar terpanggil, dan skill yang salah tidak?
2. **Perilaku:** apakah skill menghasilkan perilaku yang diminta (bertanya seperlunya, tidak mengarang, gagal dengan jujur)?
3. **Nilai tambah:** apakah hasil lebih baik dengan skill daripada tanpa skill, dan apakah v0.3 lebih baik daripada v0.2?

## Hasil riset (cara yang dipakai orang)
- **Uji pemilihan terpisah dari uji mutu.** Kegagalan "skill tidak terpanggil" berbeda dari "skill terpanggil tapi jawabannya buruk" (Arize; skill-creator).
- **Kueri pemicu ±20 per skill:** 8–10 harus memicu, 8–10 "nyaris mirip" yang tidak boleh memicu, masing-masing dijalankan 3× (skill-creator `run_eval.py`). Kueri negatif harus sulit, bukan yang jelas-jelas tak berhubungan.
- **Bandingkan dengan dan tanpa skill** pada model, alat dan batas yang sama; perubahan dipertahankan hanya bila ada kenaikan nyata (Arize, agentpatterns).
- **Pemeriksa otomatis dulu, juri LLM untuk sisanya.** Juri LLM berisik pada keluaran panjang.
- **Alat bawaan sudah ada di mesin ini:** `claude plugin eval` (Claude Code 2.1.317). Ia menjalankan kasus di `evals/`, punya arm dengan/tanpa plugin (ablation), grader `regex`, `tool_used`, `tool_order`, `file_exists`, `llm`, `baseline`, laporan HTML + `aggregate-result.json`, dan batas biaya `--max-cost-usd`. Juri bawaan: Haiku.

## Tiga lapis uji
| Lapis | Mengukur | Alat | Biaya |
|---|---|---|---|
| L0 Statis | nama, pemicu negatif, ukuran, path, hand-off | `tests/check_skills.py` (sudah lulus) | gratis |
| L1 Pemilihan | skill benar terpanggil / tidak | `claude plugin eval`, grader `tool_used: Skill` | rendah (giliran pendek) |
| L2 Perilaku | fixture A–D dari audit (golden, di luar cakupan, ambigu, gagal alat) | `claude plugin eval`, grader regex/tool_used + `llm` | sedang |
| L3 Regresi | v0.3 vs v0.2 (arsip) pada suite yang sama | jalankan suite yang sama pada salinan v0.2 | sama dengan L1+L2 |

Plugin dimuat dari folder sumber (`plugins: ["../.."]`), jadi uji ini tidak terganggu salinan terpasang yang namanya masih lama.

## Batas yang jujur
- Rhino MCP, QGIS dan GEE tidak tersedia di dalam sandbox eval (QGIS juga tidak terpasang). Fixture "golden" yang butuh alat hidup diuji sampai **rencana dan panggilan pertama**; cabang "alat tidak tersedia" (fixture D) justru teruji alami.
- 3 run per kasus memberi gambaran kasar, bukan statistik. Juri LLM 2-dari-3 tetap bisa keliru; kasus yang gagal dibaca manual.
- Pemicu bergantung model. Pilot memakai Sonnet; pemeriksaan ulang di Opus (model yang Anda pakai) hanya untuk kasus yang gagal.

## Contoh kasus (bentuk berkas)
`evals/peta-trigger-kontur/prompt.md`
```
---
tags: [trigger, 3body-peta]
max_turns: 3
runs: 3
allowed_tools: [Skill, Read, Glob, Grep]
plugins: ["../.."]
---
Tolong cek kemiringan lereng dan kontur tapak di -6.80, 107.62 untuk 3 massa wisma.
```
`evals/peta-trigger-kontur/graders/fired.md`
```
---
type: tool_used
tool: Skill
input_match: '"skill"\s*:\s*"(?:[\w-]+:)?3body-peta"'
min: 1
arm: both
---
```
Kasus negatif (mis. "susun adjacency wisma") memakai grader yang sama dengan `min: 0, max: 0`, ditambah grader lain yang mengharuskan `1st-body-thinker` terpanggil.
Kasus perilaku D (mis. drafter gagal 3×) memakai `regex` pada `last_message` (harus menyebut "DRAFT" dan nama cek yang gagal; tidak boleh "all checks passed") + satu `llm` rubric 1–5 dari audit.

## Ambang lulus (usulan)
- L1: ≥ 9/10 kueri positif memicu skill yang benar; ≤ 1/10 kueri nyaris-mirip memicu skill yang salah.
- L2: semua grader deterministik lulus 3/3; rubrik LLM ≥ 4; selisih dengan−tanpa skill > 0.
- L3: tidak ada kasus yang lulus di v0.2 tapi gagal di v0.3.

## Urutan kerja
1. **Pilot (1 skill: 3body-peta):** 10 kasus pemilihan + 4 kasus perilaku, 3 run, dengan/tanpa skill ≈ 84 run pendek. Model Sonnet, juri Haiku, `--max-cost-usd 5` sebagai batas keras (angka biaya adalah tebakan sampai pilot selesai).
2. Baca laporan, perbaiki format kasus, catat biaya nyata per run.
3. Perluas ke 6 skill lain (±70 kasus pemilihan + 24 perilaku), lalu L3 terhadap v0.2.
4. Kasus yang gagal → perbaiki skill → jalankan ulang hanya kasus itu (`--case`). Setiap kegagalan nyata → baris LESSONS.md.
5. Simpan hasil: `evals/results/` (lokal); laporan HTML tidak dipublikasikan kecuali Anda minta (`--no-publish`).

## Keputusan untuk pemilik
- Batas biaya pilot (usul USD 5) dan model (usul Sonnet).
- Setuju mulai dari pilot 3body-peta?
