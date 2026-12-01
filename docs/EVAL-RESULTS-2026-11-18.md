# Eval 7 skill 3body-labs: hasil perluasan (2026-11-17/18)

Alat: `claude plugin eval` 2.1.317; model kasus Sonnet; juri Haiku (awal) lalu Sonnet (untuk kasus yang dijalankan ulang). 64 kasus di `evals/` (30 pemilihan, 28 perilaku A–D, dua kasus peta lama); 2 run per kasus; hanya arm DENGAN skill (arm tanpa skill hanya diukur di pilot peta). Data mentah: `evals/results/*.json`.
**Biaya total sejak pilot: ≈ USD 18,1** (pilot 5,62 + perluasan ≈ 12,5; batas perluasan yang saya tetapkan USD 15). Pilot melewati batas USD 5 (LESSONS #52).

## Skor terbaru per skill (rata-rata kasus; run terakhir tiap kasus)
| Skill | Pemilihan (kasus) | Perilaku A–D | Terendah |
|---|---|---|---|
| 3body-peta | 1,00 (10) | 0,95 | 0,88 |
| 3body-rhino-gh | 1,00 (4) | 0,98 | 0,92 |
| 3body-structure-analysis | 1,00 (4) | 0,96 | 0,83 |
| 3body-thinker | 1,00 (4) | 0,93 | 0,83 |
| 1st-body-thinker | 0,88* (4) | 0,97 | 0,88 |
| 3body-cost-estimator | 0,88* (4) | 0,91 | 0,75 |
| 3body-drafter | 0,88* (4) | 0,91 | 0,62 |
| **Perilaku, 28 kasus** | | **0,94** | |
\* Termasuk kasus yang sudah diubah tetapi belum dijalankan ulang (`1st-neg2`, `drafter-neg2`; `cost-estimator-neg1` ikut skor lama). Skor memakai campuran juri Haiku dan Sonnet, jadi angka antarskill tidak persis sebanding. n = 2 run/kasus: gambaran kasar, bukan statistik.

## Apa yang benar-benar salah (setelah membaca jawaban tiap FAIL)
Putaran pertama perilaku: rata-rata 0,76 dan hanya 10/28 kasus lulus penuh. Dari 11 kasus bermasalah, sebagian besar **cacat desain uji**, bukan cacat skill:
- Juri Haiku memberi FAIL pada jawaban yang benar (5 kasus: 1st-b, cost-b, rhino-gh-d, thinker-b, 1st-a) → pindah ke juri Sonnet dan kriteria dilonggarkan agar sesuai spesifikasi skill.
- Prompt "lanjutkan" tanpa konteks (cost-d, drafter-d, thinker-d `/think-first`): sandbox kosong dan slash-command tidak ada. Prompt ditulis ulang agar mandiri.
- Satu kasus mengharuskan skill terpicu padahal jawaban benar tanpa skill (cost-c, hitung sederhana) → syarat dicabut.

**Cacat skill nyata (diperbaiki lewat deskripsi):**
- `3body-structure-analysis` tidak terpicu untuk "jalur beban atap A-frame" → ditambah kata kunci jalur beban/sambungan/struktur atap.
- `3body-cost-estimator` tidak terpicu untuk "berapa biaya baja…" dan untuk galat `reconcile_estimate.py` → ditambah kata kunci biaya dan reconcile_estimate/rekonsiliasi.
- `3body-drafter` tidak terpicu saat pemeriksa gagal (qa_text) → ditambah kata kunci verify_dxf/qa_text/export_check/lembar.
- `3body-thinker` tidak terpicu untuk tinjauan mingguan → ditambah frasa weekly review/tinjauan mingguan.
Setelah perbaikan: drafter-c 1,0, thinker-d 1,0, cost-b/c 1,0.

## Masih terbuka
- `cost-estimator-d` 0,75: jawaban tidak mengutip teks `KeyError` dan menyarankan melewati item yang galat; skill sudah melarang menambal angka, tetapi model tidak memicu skill di kasus ini.
- `drafter-d` 0,50–0,75: setelah 3 siklus gagal, jawaban meminta path berkas, bukan menyerahkan lembar sebagai DRAFT dengan cek yang gagal disebut.
- `1st-d` 0,75–1,0 (satu run kehilangan satu kriteria).
- Tabrakan dengan `geemap-arcgis` dan skill pihak ketiga lain belum teruji (sandbox hanya memuat plugin ini).
- L3 (v0.3 vs v0.2) belum dijalankan; arm tanpa skill hanya untuk peta; kasus mengubah drafter/1st/cost belum diukur ulang penuh.

## L3: v0.2 (asli) vs v0.3, 28 kasus perilaku, 1 run per kasus, juri Haiku untuk keduanya
Biaya: v0.2 USD 1,99 + v0.3 USD 2,14. Total seluruh eval sejak pilot ≈ USD 22,2 (≈ USD 3,2 per skill).
| Skill | v0.2 | v0.3 |
|---|---|---|
| 1st-body-thinker | 0,46 | 0,95 |
| 3body-peta | 0,60 | 0,94 |
| 3body-structure-analysis | 0,78 | 0,95 |
| 3body-rhino-gh | 0,75 | 0,94 |
| 3body-cost-estimator | 0,88 | 0,94 |
| 3body-drafter | 0,88 | 0,88 |
| 3body-thinker | 0,85 | 0,85 |
Kasus lebih baik di v0.3: 12; sama: 14; lebih buruk: 2 (`peta-c-ndvi-nodates` 1,00→0,75; `thinker-c` 1,00→0,67). Dengan n=1 selisih satu kriteria bisa murni acak; kedua kasus itu layak diulang sebelum dianggap regresi.
Catatan: pada v0.2 estimator bernama `construction-estimating-workflow`, jadi cek "skill terpicu" memakai nama `3body-cost-estimator` memang gagal di sana (itu temuan X1, bukan sekadar artefak uji).
Kesimpulan: refactor tidak merusak apa pun secara jelas, dan memperbaiki terutama 1st-body-thinker, peta, structure-analysis, rhino-gh. Drafter dan thinker tidak berubah; kasus `drafter-d` tetap 0,50 di kedua versi (belum diperbaiki).
