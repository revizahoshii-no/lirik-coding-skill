---
name: lirik-coding
description: Bikin video lirik coding 9:16 gaya VS Code / TypeScript dalam format MP4 (H.264 + AAC) untuk lagu apa pun. Teks diketik huruf per huruf mengikuti vokal, kamera makro bergerak halus pakai spring (whip pan + motion blur), depth of field berdasarkan jarak baris, glow neon di kata aktif, popup autocomplete, diagnostik inline, dan terminal di klimaks, lengkap dengan QC otomatis. Pakai setiap kali user minta video lirik coding, VS Code lyric edit, video kinetic typography ala programmer, atau menyebut "lirik coding" (coding lyric video).
---

# lirik-coding

Bikin video lirik coding vertikal 9:16 (1080x1920) bergaya VS Code / TypeScript untuk lagu apa pun yang dibawa user. Agent menulis **score** kecil (baris kode + waktunya) dari audio user, lalu renderer bawaan mengubahnya jadi **MP4** yang halus (Python: Pillow, OpenCV, NumPy, SciPy, dipipa ke FFmpeg) dan langsung mengujinya lewat QC.

Tidak ada satu pun isi skill ini yang milik satu lagu. Lirik, judul, dan waktu selalu datang dari audio dan permintaan user.

## Kapan Dipakai

  - User minta video lirik bertema coding, VS Code lyric edit, kinetic typography ala TypeScript / IDE, atau bilang "lirik coding".
  - User kasih audio atau potongan lagu dan mau kata-katanya diketik sebagai kode yang punya syntax highlighting, lengkap dengan diagnostik dan log terminal.

## Aturan Wajib

  1. Hasil akhir selalu `.mp4` (H.264, `yuv420p`, audio AAC, `+faststart`). `scripts/render.py` menolak ekstensi lain. Jangan pernah menyerahkan webm, html, gif, atau urutan gambar.
  2. Jangan taruh lirik, timestamp, atau judul lagu di file skill. Semuanya hanya ada di `work/score.json` milik job itu sendiri. `assets/score.example.json` cuma contoh format dengan kode netral; isi dan waktunya jangan dipakai ulang.
  3. Jangan tampilkan video ke user sebelum QC lolos (Langkah 4).

## Persiapan (sekali per sesi)

Butuh `python3`, `ffmpeg`, dan `ffprobe` (dengan libx264 dan aac), plus paket di `scripts/requirements.txt`.

```
pip install -r scripts/requirements.txt
python3 scripts/selftest.py
```

`selftest.py` membuat nada sintetis dan score berisi kode netral, merender draft pendek, lalu mencetak `selftest lolos` hanya kalau semua cek MP4 dan QC lolos (sekitar 25 detik di 2 CPU). Kalau gagal, beresin lingkungannya dulu. Penyebab yang paling sering: font tidak ada (arahkan `LIRIK_FONT_MONO_BOLD`, `LIRIK_FONT_MONO_ITALIC`, `LIRIK_FONT_UI_BOLD`, `LIRIK_FONT_UI_REGULAR` ke file `.ttf`) atau ffmpeg tanpa libx264.

## Langkah

### 1. Ekstrak Audio dan Timing Vokal Tengah

  - Cek audio yang diupload dengan `ffprobe`, lalu potong segmen yang diminta ke AAC. Semua waktu di score dihitung dari awal segmen ini.

```
mkdir -p work output
ffprobe -v error -show_entries format=duration:stream=codec_name,sample_rate,channels -of default=nw=1 AUDIO_MASUKAN
ffmpeg -y -ss MULAI -t PANJANG -i AUDIO_MASUKAN -vn -c:a aac -b:a 192k work/segment.m4a
python3 scripts/analyze_audio.py work/segment.m4a --out work/analysis.json
```

  - `analyze_audio.py` memisahkan vokal tengah (bandpass 350-3200 Hz pada `(L+R)/2` dikurangi `0.5 * |(L-R)/2|`) supaya drum dan synth stereo lebar tidak menggeser cue. JSON di stdout berisi `onsets` (kandidat awal kata), `phrases` (rentang vokal `[mulai, selesai]`), dan `climax.t` (bagian paling keras). Klimaks cuma saran: salin ke score sendiri kalau cocok, renderer tidak pernah memakainya otomatis.
  - Onset-nya level suku kata dan sifatnya perkiraan. Anggap sebagai petunjuk kuat, lalu cek di draft.

### 2. Tulis Score

Petakan tiap frasa lirik ke satu statement TypeScript/JS yang realistis, lalu tulis `work/score.json` (daftar field lengkap di `references/score-schema.md`, contoh format di `assets/score.example.json`).

  - Bentuk statement yang enak dibaca: deklarasi function, method chaining, `const x = call("string")`, callback arrow, komentar, `return`. Kata yang dinyanyikan harus tetap terbaca sebagai identifier, isi string, atau komentar.
  - `t0` adalah onset vokal frasa, `t1` adalah saat kata terakhirnya selesai. Kecepatan ketik ditentukan `t1 - t0`, jadi baris yang kependekan waktunya kelihatan loncat, bukan mengetik (validator memberi peringatan di atas 30 karakter/detik).
  - Jaga tiap baris sekitar 36 kolom atau kurang. Kamera maksimal menampilkan 44 kolom walau lagi zoom out, dan pengujian cuma mencakup baris sampai 35 kolom.
  - Kalau vokalnya memungkinkan, kasih jeda sekitar 0,3 detik atau lebih antara `t1` satu baris dan `t0` baris berikutnya. Kamera melakukan whip ke baris baru selama jeda itu. Tanpa jeda, whip terjadi saat huruf pertama sedang diketik dan kursor bisa keluar frame beberapa frame. Kalau frasanya nyambung terus, akhiri baris sebelumnya sedikit lebih awal dari akhir frasanya.
  - Pakai `anchors` (`[indeks karakter, detik]`) hanya untuk kata yang harus pas jatuh di ketukan.
  - Tambah detail seperlunya dan hanya kalau lagunya mendukung: `squiggles` dan `badge` di baris yang "gagal", `popup` untuk autocomplete di pemanggilan fungsi, blok `terminal` dekat klimaks, dan `climax.t` di titik kamera harus mundur.
  - Jalankan validator, dan kalau mau, rapatkan waktu ke onset yang terdeteksi:

```
python3 scripts/validate_score.py work/score.json --analysis work/analysis.json
python3 scripts/validate_score.py work/score.json --analysis work/analysis.json --snap 0.15 --write work/score.snapped.json
```

Error (exit code 1) wajib diperbaiki. Peringatan sifatnya saran.

### 3. Render: Draft Dulu, Baru Final

```
python3 scripts/render.py --score work/score.json --audio work/segment.m4a --analysis work/analysis.json --out work/draft.mp4 --preset draft
python3 scripts/render.py --score work/score.json --audio work/segment.m4a --analysis work/analysis.json --out output/video.mp4 --preset final
```

  - `draft` itu 540x960 di 24 fps dan renderingnya hampir real time. `final` itu 1080x1920 di 30 fps dan butuh kira-kira 8 sampai 10 detik waktu nyata untuk tiap 1 detik video di 2 CPU (klip 40 detik sekitar 5 sampai 7 menit). Jalankan di latar belakang (`nohup ... > work/final.log 2>&1 &`) lalu pantau lognya.
  - Pratinjau sebagian timeline dengan kualitas final lewat `--window DARI SAMPAI`, atau satu frame lewat `--stills 3.2,7.5`.
  - Atur tampilan dengan `--set kunci=nilai` (contoh `--set pan_omega=5`). Daftar kunci dan efeknya ada di `references/camera-and-smoothness.md`.
  - Renderer menulis `<out>_qc/contact_sheet.png` dan `<out>_qc/qc_report.json` di samping videonya.

### 4. Self-QC Wajib Sebelum Diserahkan

  - Buka `<out>_qc/contact_sheet.png` (16 keyframe berlabel dalam sheet 4x4) dengan `view_file`. Ikuti checklist visual di `references/qc-checklist.md`: teks di dalam glow terbaca, falloff depth of field kelihatan, tilt bergantian, blur whip tanpa gambar dobel, popup tidak menutupi teks aktif, fade in dan fade out, dan pullback akhir yang bersih memperlihatkan seluruh fungsi dan terminal.
  - Baca `qc_report.json`. `passed` harus `true`. Kegagalan ditulis dengan kalimat biasa, dan `references/qc-checklist.md` memetakan tiap kegagalan ke perbaikannya.
  - Perbaiki, render ulang draft, baru render ulang final. Tampilkan `.mp4` final dengan `google:show_file`.

## Kenapa Hasilnya Halus

  - Kamera adalah spring teredam kritis dua tahap, bukan rata-rata eksponensial, jadi kecepatan dan percepatannya sama-sama kontinu. Kamera melihat sekitar 0,26 detik ke depan dari kursor dan memulai whip ke baris baru selama jeda.
  - Tiap baris baru dapat whip cepat dengan motion blur yang menyesuaikan kecepatan, lalu mengendap. Zoom sedikit "bernapas" mundur di awal baris dan mengikuti seberapa banyak baris sudah diketik.
  - Depth of field dihitung dari jarak ke baris aktif, jadi baris tetangga makin buram dan redup secara bertahap, bukan satu pita tetap.
  - Huruf muncul dengan fade sekitar dua frame, huruf pertama tiap token melakukan pop, dan kata aktif punya glow neon serta halo kursor berwarna.
  - Video fade in dari hitam dan fade out ke hitam. Di `climax.t` kamera mundur memperlihatkan seluruh fungsi, lalu terminal dan status bar muncul.

Terukur pada score uji netral, khusus jalur pan (lihat `references/camera-and-smoothness.md`): jerk RMS kamera spring sekitar 7,6x lebih rendah daripada kamera rata-rata eksponensial dengan inersia 0,89, dan percepatan p99-nya sekitar 2,2x lebih rendah.

## Gotchas

  - Jangan menebak timing kata dari energi RMS mono. Pakai hasil vokal band tengah, kalau tidak drum akan menggeser cue.
  - Selalu jalankan `validate_score.py` sebelum render. Score yang punya error ditolak `render.py` dengan exit code 2.
  - Jaga teks tetap di atas batas ukuran glyph QC (sekitar 34 px tinggi di lebar 1080). Menurunkan `macro_chars` atau menaikkan `wide_chars` terlalu jauh bikin teks mengecil dan QC gagal.
  - Grain itu mahal di bitrate. Defaultnya `grain=0.003` dengan `crf=20` (sekitar 4 Mbps di 1080x1920). Dengan `grain=0.012`, klip yang sama keluar sekitar 15 Mbps walau crf 22.
  - Kalau mengubah kode plate atau efek, gabungkan layer transparan dengan premultiplied alpha (`lirik/blend.py`) dan jangan gambar fill semi-transparan langsung ke plate RGBA.
  - Biarkan `--audio-start 0` untuk segmen yang sudah dipotong. Pakai `--audio-start` hanya kalau kamu memasukkan lagu utuh.
  - Yang di-highlight cuma sintaks TypeScript / JavaScript. Bahasa lain tampil sebagai teks polos kecuali kamu mengisi rentang `types` (lihat `references/score-schema.md`).

## Batasan yang Sudah Diketahui

  - Diverifikasi di sandbox Linux (Python 3.13, ffmpeg 6.1) dengan konten sintetis netral saja. Penyusun paket ini belum menjalankannya di Termux atau dengan lagu sungguhan, jadi periksa draft pertama dengan teliti.
  - Onset audio sifatnya perkiraan dan paling bagus untuk lagu dengan vokal utama yang jelas.
  - Angka 7,6x dan 2,2x dibandingkan dengan rekonstruksi kamera rata-rata eksponensial, bukan dengan renderer sebelumnya yang spesifik.

## Isi Folder

| Path | Fungsi |
| --- | --- |
| `scripts/render.py` | Score + audio jadi MP4, contact sheet, dan laporan QC |
| `scripts/analyze_audio.py` | Onset vokal tengah, frasa, klimaks, envelope |
| `scripts/validate_score.py` | Cek score, peringatan jarak ke onset, `--snap` |
| `scripts/selftest.py` | Uji menyeluruh dengan data sintetis |
| `scripts/bench_camera.py` | Metrik kehalusan kamera dibanding baseline rata-rata eksponensial |
| `scripts/lirik/` | Modul renderer (config, camera, plate, effects, lens, qc, ...) |
| `references/score-schema.md` | Semua field score |
| `references/camera-and-smoothness.md` | Model kamera, kunci tuning, angka hasil ukur |
| `references/qc-checklist.md` | Cek otomatis, checklist visual, cara memperbaiki |
| `assets/theme.default.json` | Warna bawaan, salin lalu pakai dengan `--theme` |
| `assets/score.example.json` | Contoh format dengan kode netral |
