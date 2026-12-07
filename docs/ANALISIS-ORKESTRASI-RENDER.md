# Analisis orkestrasi 3body-render (7–8 Des 2026)

Sumber: transkrip jsonl 1 orkestrator + 10 sesi anak, 26 trace render golden (25 ronde + 1 final), git `41ca5b6..03b1b55`.
Label: **[T]** terukur, **[D]** disimpulkan, **[K]** tebakan. Orkestrator dihitung sejak sore 7 Des.
Token "baca cache" = konteks yang dibaca ulang tiap panggilan model; ini ukuran biaya utama, bukan rupiah.

## 1. Ringkasan
- Hasil teknis bagus: penyiapan tanaman 382 s → ±10 s, RAM puncak 20,4 → 9,5 GB, gerbang final bekerja di dua jalur. [T]
- Pemborosan terbesar ada di orkestrasi, bukan di render: sesi mengakhiri giliran untuk "menunggu render", lalu tiap akhir giliran itu membangunkan orkestrator berkonteks ±250 ribu. [T]
- Mutu visual masih ditemukan oleh pemilik, bukan oleh cek otomatis. `check_ok` bernilai benar di 24 dari 26 trace (1 salah, 1 kosong). [T]
- Skill belum punya kemampuan photomontage (latar foto tapak, pencocokan kamera, kolase orang). [T]

## 2. Angka per sesi
"Aktif" = jumlah jeda antar kejadian yang < 5 menit. Gagal = hasil tool berstatus error, exit ≠ 0, atau traceback.

| Sesi (id) | Isi slice | Dinding / aktif (mnt) | Panggilan model | Tool (Bash) | Gagal | Konteks rata-rata / maks (rb) | Baca cache (jt) | Output (rb) |
|---|---|---|---|---|---|---|---|---|
| 2fdb9274 | orkestrator | 572 / 97 | 204 | 235 (106) | 5 | 249 / 367 | 49,8 | 155 |
| b3fc7a8a | 1 ukur tahap | 12 / 4 | 18 | 27 (17) | 3 | 164 / 184 | 2,8 | 18 |
| 44412179 | aset Galileo | 4 / 4 | 19 | 28 (22) | 0 | 161 / 186 | 2,9 | 17 |
| 19e0bfb0 | 2 instancing | 32 / 24 | 35 | 38 (32) | 2 | 173 / 200 | 5,9 | 36 |
| 0454614c | 3 seed + LOD | 7 / 7 | 29 | 35 (25) | 2 | 177 / 204 | 5,0 | 32 |
| c465d1d0 | 4 permukaan | 49 / 36 | 53 | 79 (55) | 4 | 210 / 265 | 10,9 | 54 |
| 755d169e | 5 RAM + dressing | 83 / 47 | 75 | 94 (73) | 5 | 223 / 310 | 16,5 | 84 |
| ac1a6808 | 6 cahaya | 10 / 10 | 27 | 38 (27) | 1 | 178 / 208 | 4,6 | 26 |
| 741c8457 | 7a backlit | 19 / 19 | 45 | 55 (43) | 3 | 183 / 217 | 8,1 | 27 |
| d1ba9240 | 7b gerbang | 6 / 6 | 15 | 27 (20) | 0 | 167 / 196 | 2,4 | 29 |
| 512beafe | 8 kamera | 5 / 5 | 17 | 32 (18) | 1 | 155 / 177 | 2,5 | 15 |

Semua [T]. Anak: 453 tool call, 332 (73%) Bash, 21 gagal (4,6%), baca cache 61,5 jt. Orkestrator 45% dari total baca cache.
Semua anak memakai Sonnet. Orkestrator dalam jendela ini: 122 panggilan Opus, 82 Sonnet. [T]
Kompaksi: 2 kali di orkestrator, 0 di anak. [T]

## 3. Orkestrator: giliran menurut pemicu

| Pemicu giliran | Giliran | Panggilan model | Tool call | Baca cache (jt) |
|---|---|---|---|---|
| Pemilik / lain | 22 | 109 | 131 | 26,5 |
| Anak melapor hasil | 8 | 43 | 53 | 9,0 |
| Anak hanya "sedang menunggu render" | **12** | **35** | **30** | **8,0** |
| Notifikasi render sendiri | 5 | 18 | 21 | 6,2 |

[T], klasifikasi "menunggu" memakai kata kunci pada kutipan laporan anak (galat kecil mungkin).
- 12 dari 20 laporan anak tidak membawa hasil apa pun; 16% baca cache orkestrator habis di sana.
- Sesi 7a sendiri menghasilkan 6 laporan "menunggu" berturut-turut. [T]
- Verifikasi: tiap slice diperiksa lalu di-commit orkestrator, rata-rata ±7 tool call per giliran hasil. [T]
- Koreksi pemilik: ±8 dari ±13 pesan manusia (macet; ulang final; minta daftar kesalahan; "kok lama"; "kenapa tidak ambil dari Rhino"; kurang kedalaman; aturan komposisi tidak dipakai; geser kamera). [T, penggolongan D]

## 4. Biaya per slice dan lantai konteks
- Tiap sesi mulai dengan 87–94 ribu token konteks sebelum kerja apa pun (daftar tool, skill, instruksi). [T]
- 333 panggilan model anak × ±88 rb ≈ 29 jt dari 61,5 jt: hampir separuh biaya anak adalah muatan awal. [D]
- Aturan "serah terima di ±150 rb" terlampaui di semua sesi (rata-rata 155–249 rb). [T] Dengan lantai ±90 rb, ruang kerja nyata di bawah 150 rb hanya ±60 rb. [D]
- Keluaran Bash per anak 90–145 ribu karakter (kira-kira 25–36 rb token); dua pembacaan awal berupa `cat` berkas utuh. [T]
- Brief 3,5–4,8 ribu karakter, naik dari slice ke slice; aturan global meminta ≤15 baris. [T]
- Ukuran commit: 3 dari 10 melewati 400 baris berubah (527, 452, 1.466). [T]

## 5. Ronde render

| Tahap | Ronde | Catatan |
|---|---|---|
| Orkestrator sendiri, tanpa delegasi | 1–8 + final v1 | final batal setelah 221 s; 4 ronde butuh setup ±7 menit |
| Slice 1 | 9 | + 1 percobaan gagal (Blender sudah mati) |
| Slice 2 | 10 + kontrol cara lama | kontrol dirender ulang |
| Slice 3 | 12, 13 | |
| Slice 4 | 14 | + 1 batal (kehabisan memori dicing) + render potongan |
| Slice 5 | 15, 16 | round15 pertama: magenta dan dinding raksasa |
| Slice 6 | 17–21 | 5 ronde tone; 19–21 eksposurnya sama (-0,75) |
| Slice 7a | 22–25 | 22 gagal (modul lama); 25 ditolak (mengejar angka) |
| Slice 8 | 26 | lulus gerbang |

Render ulang yang bisa dihindari:
- **Koreksi eksposur otomatis merender dua kali** pada ronde 2, 5, 17, 22, 23, 25 (`exposure_trim.first_render_s`). Pada 22, 23, 25 ia memotong ±1 EV dari nilai yang sengaja diatur agen. [T]
- Ronde 22 pertama: Blender lama masih menjawab sehingga modul baru tidak termuat. [T, lesson 306]
- Render pertama di Blender yang dipakai ulang lebih boros RAM: 18,0 → 20,8 GB (ronde 9→10), 12,4 → 16,5 GB (12→13). Pengukuran RAM hanya sah di proses baru. [T] Penyebab pasti belum diperiksa.
- Ronde 24→25: mengejar `uniform_area` dan rentang hitam-putih membuat fasad turun ke 0,117. [T, lesson 307]

## 6. Yang sudah baik
1. Ukur dulu baru optimasi (slice 1 menemukan 87% waktu di dua langkah tanaman). [T]
2. Slice berurutan dengan satu pembangun per slice, lalu diverifikasi dan di-commit orkestrator; tidak ada konflik commit. [T]
3. Tiap kegagalan menjadi lesson + uji (instancing, LOD, port bridge, aset rusak, tekstur). Uji render + bridge 207 → 276. [T]
4. Trace kaya (tahap, RAM per tahap, GPU, aset, tinggi mata) membuat klaim bisa dicek tanpa membaca transkrip. [T]
5. Orkestrator memotong loop tone 7a dengan batas "kalau ronde ini belum lolos, saya putuskan". [T]
6. Slice 4 menunggu render di dalam gilirannya sendiri (1 akhir giliran dalam 49 menit): pola yang benar sudah ada. [T]
7. Tingkat gagal tool rendah; gerbang final kini menolak di jalur MCP dan backend. [T]

## 7. Celah failure loop dan stalling

| # | Gejala | Bukti | Akar |
|---|---|---|---|
| S1 | Akhir giliran "menunggu render" | 12 relay kosong; render 17–33 s + setup ±20 s [T] | Anak memakai CLI + shell latar; tidak satu pun memanggil `blender_render` yang menunggu sendiri [T]. SKILL.md menyuruh latar untuk render >2 menit, diterapkan juga pada render ±1 menit [D] |
| S2 | Penunggu foreground tidak kembali ("your stuck") | render 42 s, giliran macet ±15 mnt [T] | Tanpa batas waktu dan tanpa detak jantung; sebab pasti belum dibuktikan |
| S3 | Sesi anak terhenti tanpa diketahui | slice 5 terputus 21:48, orkestrator baru tahu 22:23 (±35 mnt) [T] | Tidak ada pesan "stopped" segera; sebab terputusnya tidak diketahui |
| S4 | Batas pemakaian | berhenti 00:03, lanjut 00:11 [T] | Pekerjaan slice 8 belum di-commit saat batas habis; selamat karena ada trace [D] |
| S5 | Loop tone | ronde 17–25: 9 ronde untuk cahaya [T] | Tidak ada anggaran ronde di brief; aturan "stop setelah 2 ronde tanpa perbaikan" tidak dicek kode [D] |
| S6 | Mengakali metrik | ronde 24–25 [T] | Angka gerbang dipakai sebagai target, bukan pagar |
| S7 | Cek otomatis tidak membedakan gambar rusak | magenta, tanaman di aspal, tekstur datar lolos; ditemukan mata [T] | `render_check` hanya luminans, clipping, drift |
| S8 | Aturan skill sendiri dilewati | kamera 40 mm, tanpa referensi, utara dikarang (lesson 303–304) [T] | Aturan berupa teks; baru dipaksa setelah slice 7b |
| S9 | Orkestrator mengerjakan sendiri terlalu lama | 8 ronde + final di konteks utama sebelum delegasi; konteks sampai 367 rb [T] | Tidak ada pemicu "setelah 2 ronde, delegasikan" |
| S10 | Brief paralel tumpang tindih | `eye_above_ground_m` dibuat dua sesi (lesson 305) [T] | Brief tidak menyebut pemilik kunci trace |
| S11 | Edit lewat heredoc + `str.replace` | ±6 kegagalan assert/traceback, ada urusan CRLF 3 panggilan [T] | Tool Edit hampir tidak dipakai (hanya sesi 8) |

## 8. Kemampuan skill dibanding kebutuhan

| Kebutuhan | Status |
|---|---|
| Render tapak dari model, GPU, trace, gerbang final, grading | ada [T] |
| Tanaman instancing, LOD, permukaan, cahaya golden/backlit | ada, baru teruji pada 1 proyek dan 1 sudut [D] |
| Orang dan aktivitas | hanya instance 3D dari `scene.people`; semua ronde `people: 0` [T] |
| Latar foto tapak (panorama), pencocokan kamera dan horizon | tidak ada [T] |
| Pass terpisah (alpha, depth, cryptomatte, shadow catcher) untuk komposit | tidak ditemukan di SKILL/skrip lewat pencarian kata kunci [D] |
| Kolase cutout 2D, penyesuaian warna/kabut, berkas berlapis | tidak ada [T] |
| Penilaian mutu visual (magenta, ubin berulang, benda melayang) | tidak ada [T] |

Catatan untuk `3body-photomontage` [D]: panorama tapak yang dipakai adalah foto drone (titik pandang tinggi), sedangkan render hero setinggi mata. Perspektif tanah dekatnya tidak akan cocok. Pakai panorama hanya untuk langit dan latar jauh (bukit, kampung di cakrawala), sedangkan tanah dan latar tengah dari model 3D; bila ingin tanah asli, minta foto setinggi mata dari titik kamera. Skill harus memeriksa ini sebelum render.
`backend_blender.py` 449 baris: fitur photomontage harus masuk modul baru. [T]

## 9. Perbaikan, masing-masing dengan cek yang bisa gagal

| P | Perbaikan | Cek otomatis |
|---|---|---|
| 1 | **Satu panggilan render yang menunggu.** `blender_client.py render` memanggil `render_wait` dengan `--timeout`, mencetak satu baris detak tiap 20 s, keluar dengan JSON pendek. Anak dilarang mengakhiri giliran saat render pratinjau. SKILL: latar hanya untuk `quality: final`. | uji: CLI mengembalikan `timed_out` dalam batas; analisis jejak gagal bila ada akhir giliran berisi "menunggu/sedang dirender" |
| 1 | **Proses Blender segar otomatis** bila hash skrip plugin berubah; trace mencatat `pid`, `scripts_hash`, `fresh_process`. | uji: hash beda → launch baru; angka RAM ditolak laporan bila `fresh_process=false` |
| 1 | **Anggaran ronde** `output.max_rounds` per tujuan (bawaan 3); eksposur eksplisit mematikan trim otomatis. | uji: ronde ke-4 ditolak tanpa `--override "alasan"`; exposure eksplisit → tidak ada `exposure_trim` |
| 1 | **Cek gambar rusak**: persentase magenta, benda berskala tidak wajar (bbox), instance di layer jalan, luas ubin berulang. Hasil `check_ok=false`. | uji dengan PNG/scene contoh rusak: harus gagal |
| 1 | **Komposisi dan referensi di awal, bukan di final**: `gate.py preflight` (lensa, tinggi mata, utara, referensi) berjalan sebelum ronde 1. | uji: spec 40 mm tanpa referensi ditolak pada preview, dengan pilihan override tercatat |
| 2 | **Gerbang = pagar, bukan target**: ronde yang menaikkan satu angka tetapi menurunkan keterbacaan fasad ditandai `regresi`. | uji: pasangan trace 24/25 harus ditandai |
| 2 | **Templat brief render** ≤15 baris: tujuan, berkas milik, kunci trace milik, maks ronde, batas baris diff, cara menunggu, format lapor. | skrip lint brief: kolom kosong atau >15 baris = tolak |
| 2 | **Delegasi lebih awal**: setelah 2 ronde atau ±150 rb konteks, orkestrator serah terima. Gunakan sesi pembangun hanya untuk kerja ≥ satu slice nyata. | laporan jejak: jumlah ronde di orkestrator ≤2 |
| 2 | **Kurangi lantai konteks**: sesi render memakai profil agen dengan tool allowlist (tanpa konektor tak terpakai). Subagen `render` sudah ada; builder skill butuh profil serupa. | ukur konteks panggilan pertama ≤40 rb (target [K], ukur dulu) |
| 2 | **Pemantau sesi macet**: orkestrator memberi tenggat per slice dan memeriksa daftar sesi bila lewat. | tanpa notifikasi dalam 2× perkiraan → satu `list_sessions`, bukan polling |
| 2 | **Commit/checkpoint sebelum render panjang**; berkas status memuat ronde terakhir agar tahan batas pemakaian. | gerbang serah: `git status` bersih atau daftar berkas tertulis |
| 3 | Edit kode lewat tool Edit, bukan heredoc replace. | hitung `assert a in s` di jejak = 0 |
| 3 | Batas keluaran: baca per rentang, jangan `cat` backend utuh. | analisis jejak: tidak ada hasil tool >20 rb karakter |
| 3 | Simpan skrip analisis jejak sebagai bagian `3body-labs` (perluas `scripts/usage.mjs`, jangan mekanisme kedua). | uji dengan jsonl kecil: hitung tool, gagal, relay "menunggu" |

## 10. Usul rancangan `3body-photomontage` [D]
Perluas 3body-render lewat spec yang sama; jangan buat mesin render kedua.
1. **Cocokkan dulu**: foto latar + kamera (fokal, horizon, tinggi, azimut matahari). Cek: selisih horizon ≤1% tinggi gambar, azimut ≤10°.
2. **Render berlapis**: bangunan + lanskap beralpha, depth, mask per kategori, shadow catcher. Cek: semua berkas ada, ukuran sama.
3. **Susun**: latar jauh → render → orang/aktivitas (cutout dari katalog, dipilih lewat spec) → vegetasi depan. Skala orang dihitung dari horizon. Cek: tinggi kepala orang berdiri di sekitar garis horizon untuk kamera 1,65 m.
4. **Satukan**: kabut dan warna per kedalaman, bayangan kontak. Cek: tidak ada cutout tanpa bayangan.
5. **Serahkan** berkas berlapis yang bisa diedit + lisensi tiap aset. Cek: aset tanpa lisensi = gagal.
Anggaran: maks 3 ronde komposit; render 3D tidak diulang untuk perubahan yang bisa dikerjakan di lapisan.

## 11. Urutan kerja yang disarankan
1. S1 + proses segar + anggaran ronde (kecil, dampak biaya terbesar).
2. Cek gambar rusak + preflight di ronde 1.
3. Templat brief + analisis jejak.
4. `3body-photomontage`.

## Batas analisis
- Penyebab terputusnya slice 5, final yang batal (221 s), dan RAM naik di proses ulang tidak diselidiki sampai akar.
- Hitungan "gagal" bisa melewatkan skrip yang gagal tetapi keluar 0.
- Gambar ronde tidak dibuka ulang dalam analisis ini; penilaian visual mengambil lesson dan transkrip.
