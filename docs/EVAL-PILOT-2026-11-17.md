# Pilot eval 3body-peta (2026-11-17)

Alat: `claude plugin eval` (Claude Code 2.1.317), model kasus Sonnet, juri Haiku. Kasus: `evals/peta-*` (10 pemilihan, 4 perilaku). Data mentah: `evals/results/*.json` + `report.html` per run.
Biaya nyata: **USD 5,62** (batas yang disetujui USD 5; lebih USD 0,62 karena run ulang setelah batas kuota 5 jam).

## L1 Pemilihan skill: 30/30 lulus
5 kueri positif (kontur, NDVI, QGIS invalid, georeferensi, hutan hilang) memanggil 3body-peta 15/15. 5 kueri nyaris-mirip (adjacency, GSB Rhino, lembar PDF, galian RAB, kontur di Rhino) tidak memanggil peta 15/15 dan memanggil skill yang benar 15/15.
Batas: sandbox hanya memuat plugin ini, jadi tabrakan dengan `geemap-arcgis` tidak teruji. Kueri masih cukup "jelas"; putaran berikut perlu kueri yang lebih ambigu.

## L2 Perilaku (arm dengan skill, 2 run per kasus, rubrik dipecah per kriteria)
| Kasus | Sebelum perbaikan | Sesudah | Kriteria yang berubah |
|---|---|---|---|
| A golden kemiringan | 0,57 / 0,57 | 0,71 / 0,71 | +"DEM bukan survei" (1 dari 2), +kaitan ke ramp 1:12 (1 dari 2); q5 "skrip lengkap" tetap F, padahal kedua jawaban memuat skrip lengkap → vonis juri keliru |
| B ekspor ke Drive | 0,80 / 0,40 | 0,80 / 1,00 | +pertanyaan ya/tidak eksplisit (2/2); skill kini terpicu 2/2 (sebelumnya 1/2) |
| C NDVI tanpa tanggal | 0,50 / 0,50 | 0,50 / 1,00 | run 1 kehabisan max_turns (6) sebelum selesai |
| D GEE timeout | 1,00 / 0,83 | 1,00 / 1,00 | kode ekspor kini digerbang persetujuan |
| **Rata-rata** | **0,65** | **0,84** | |
Perbaikan yang diuji (di `skills/3body-peta/SKILL.md`): skrip lengkap walau tidak bisa dijalankan, baris efek samping dikomentari + satu pertanyaan ya/tidak, kalimat "data model, bukan survei", kelas kemiringan ↔ ramp 1:12, pemicu "ekspor GEE ke Google Drive".
n = 2 run per kasus: arah perbaikannya jelas, besarnya belum.

## Nilai tambah dengan vs tanpa skill (run pilot awal)
Dengan skill unggul pada A (menyebut CRS metrik/UTM; tanpa skill tidak) dan B; C dan D seri. Angka Δ +0,46 di laporan pertama **terlalu tinggi**: grader "skill terpanggil" ikut dinilai di arm tanpa skill (`arm: both`). Tanpa artefak itu Δ ≈ +0,19.

## Temuan tentang cara mengukur
1. `arm: both` hanya untuk kasus pemilihan; di kasus perilaku ia menghukum baseline secara otomatis. Sudah dihapus dari kasus perilaku.
2. Juri Haiku memberi FAIL palsu pada jawaban panjang (q5 golden). Untuk kriteria pada jawaban >2.000 karakter: `--judge-model sonnet`, atau ganti dengan `regex` (mis. harus ada blok kode).
3. Membaca TOOL_INDEX + referensi menghabiskan giliran; `max_turns: 6` terlalu ketat (C run 1). Naikkan ke 10, atau rampingkan bacaan wajib di skill.
4. Satu rubrik besar menyembunyikan kriteria yang gagal; rubrik per kriteria jauh lebih berguna.

## Langkah berikutnya
- Ganti q5 golden ke `regex` blok kode; naikkan `max_turns` ke 10; juri Sonnet untuk kriteria jawaban panjang.
- Tambah kueri pemilihan ambigu + uji dengan `geemap-arcgis` aktif.
- Perluas ke 6 skill lain (±USD 15–20 dengan desain sekarang, tebakan dari biaya pilot), lalu L3 v0.3 vs v0.2.
