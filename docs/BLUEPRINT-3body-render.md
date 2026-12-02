# Blueprint skill 3body-render (draf untuk ditinjau pemilik, 2 Des 2026)

Status: **rencana, belum ada kode.** Ditulis setelah membaca acuan blender-skills (arjun988/blender-skills, MIT, 94 skill) dan memeriksa mesin ini.

## 1. Tujuan (kata pemilik)
"Membangun render realistis, atau sesuai keinginan pengguna, dari file 3D yang dimiliki." Ranahnya arsitektur: fotografi kamera, suasana (mood), komposisi, cahaya, bahan.

## 2. Fakta mesin saat ini [terukur]
- Blender **belum terpasang** (tidak ada di Program Files, PATH, AppData).
- MCP Blender **belum terhubung** di sesi ini (tidak ada tool `mcp__blender__*`).
- `uvx` 0.11 sudah ada, jadi server BlenderMCP (ahujasid/blender-mcp) bisa dijalankan setelah Blender + addon-nya terpasang.

## 3. Pelajaran dari acuan blender-skills [disimpulkan]
Yang diambil: satu skill orkestrator merutekan ke pengetahuan spesialis; SKILL.md pendek + `references/` yang dimuat hanya bila perlu; penamaan objek tetap (`CAM_`, `LGT_`, `MAT_`, koleksi `COL_`); aturan MUST/MUST NOT.
Yang ditinggalkan: 94 skill terpisah (terlalu lebar, kebanyakan game/karakter); tidak ada skrip, jadi hasilnya bergantung LLM. Ini bertentangan dengan preferensi "alur berulang harus bisa jalan tanpa Claude".

## 4. Bentuk yang diusulkan
Satu skill, satu spesifikasi, satu mesin:

```
skills/3body-render/
  SKILL.md                    ≤50 baris: kapan dipakai, alur, batas
  references/
    camera-photography.md     lensa arsitektur, tinggi mata 1,6 m, garis vertikal lurus (shift lens), 2-titik vs 1-titik
    light-mood.md             matahari dari lintang+tanggal+jam (data dari 3body-peta bila ada), HDRI, mendung, golden hour, malam
    composition.md            sepertiga, garis arah, skala manusia, ruang negatif, crop per format
    materials.md              peta layer Rhino → bahan PBR, nilai kasar/pantul per bahan
    render-settings.md        Cycles/Eevee, sampel, denoise, AgX, eksposur
  data/
    moods.json                preset suasana (data, bukan kode): siang cerah, mendung, senja, malam, studio putih
    lenses.json, materials.json
  scripts/
    render_spec.py            skema + pemeriksa render_spec.json (tolak kamera tanpa sumber, bahan asing, extras tak diminta)
    render_job.py             blender -b -P render_job.py -- spec.json : impor → kamera → cahaya → bahan → render
    render_check.py           cek hasil: resolusi, histogram (tidak gosong/hitam), vertikal lurus, nama objek, jejak spec
```

Alur: **file 3D → render_spec.json → render_job (Blender, tanpa LLM) → render_check → PNG/EXR + jejak.json.** Claude dan MCP dipakai untuk menyusun spec, melihat pratinjau viewport, dan iterasi suasana; render akhir selalu lewat skrip, jadi bisa diulang persis.

**Dua mesin, satu spec (keputusan pemilik 2 Des 2026: "dua-duanya").** `render_spec.json` tidak tahu mesinnya; `engine: "rhino" | "blender"` memilih backend:
- `backend_rhino.py`: Rhino 8 Cycles lewat Rhino MCP / `rhinocode` (sudah jalan hari ini, tanpa pasang). Untuk pratinjau cepat dan render langsung dari .3dm.
- `backend_blender.py`: Blender Cycles (`blender -b`). Untuk render akhir dengan kontrol suasana, bahan, dan kompositor penuh.
Kamera, suasana, dan bahan ditulis sekali di data; tiap backend hanya menerjemahkan. Uji diferensial: view + suasana yang sama di dua mesin harus serupa (framing identik, eksposur dalam toleransi).

Agen baru `render` di `3BODY LABS/agents/src/render.md` (Sonnet, tools Read/Bash + `mcp__blender__*`, maxTurns 20), pola sama dengan agen `affinity`: menjalankan satu spec, tidak mendesain.

## 5. Aturan yang ikut preferensi pemilik
- Geometri hanya dari file pemilik. Entourage, pohon, orang, konteks hanya bila `extras` di spec menyebutnya.
- Kamera berasal dari named view Rhino atau ditulis eksplisit di spec; tidak ada kamera tebakan.
- Render adalah raster yang memang raster; tidak dipakai menggantikan line drawing di lembar.
- Tiap render menyimpan jejak (spec, versi Blender, hash model, waktu) agar bisa diulang.

## 6. Slice (masing-masing ≤400 baris, uji dulu)
| # | Isi | Bukti selesai |
|---|---|---|
| R0 | Pemilik pasang Blender + addon BlenderMCP, tambah server ke konfigurasi (boleh paralel dengan R1–R2) | `get_scene_info` menjawab di sesi |
| R1 | Skema `render_spec.json` + pemeriksa + uji | uji tolak/terima lulus |
| R2 | Backend Rhino: kamera dari named view, vertikal dikoreksi, render clay Cycles | render abu 1 view, cek vertikal lulus |
| R2b | Backend Blender: impor .3dm + kamera yang sama | render clay identik framing dengan R2 |
| R3 | Suasana: matahari/HDRI/mendung/malam dari `moods.json` | 4 render clay suasana berbeda, sebelum/sesudah |
| R4 | Bahan: peta layer → PBR dari `materials.json` | render bahan 1 proyek nyata |
| R5 | `render_check.py` + jejak + SKILL.md, references, agen, eval | eval pemicu skill + 1 render ujung-ke-ujung |

## 7. Keputusan untuk pemilik
1. ~~Mesin render~~ **Diputuskan 2 Des 2026: dua-duanya** (Rhino Cycles + Blender, satu spec).
2. **Jalur file dari Rhino**: (a) addon `import_3dm` McNeel membaca .3dm langsung (layer + bahan terbawa), atau (b) ekspor glTF/FBX dari Rhino. Rekomendasi: (a), cadangan (b).
3. **Lingkup v1**: eksterior + interior diam (still). Animasi/walkthrough ditunda.
4. **Proyek uji pertama**: model mana yang dipakai untuk R2–R4?
