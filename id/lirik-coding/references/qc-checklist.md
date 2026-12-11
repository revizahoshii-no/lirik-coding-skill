# Checklist QC

Jalankan di draft dulu, lalu ulangi di final. `render.py` keluar dengan 0 kalau semua cek otomatis lolos, 1 kalau QC gagal, 2 untuk input bermasalah (bukan `.mp4`, score tidak valid, audio tidak ada), 3 kalau ffmpeg tidak ada, dan 4 kalau ffmpeg gagal.

## Cek otomatis (`<out>_qc/qc_report.json`)

| Cek | Aturan lolos | Kalau gagal |
| --- | --- | --- |
| File: container, codec, pixel format | `mp4`, `h264`, `yuv420p` | Jangan ubah perintah encoder. Jalankan ulang di mesin yang ffmpeg-nya punya libx264. |
| File: ukuran, fps, durasi | Sesuai preset, durasi dalam toleransi | Cek `--window` dan panjang audio. |
| File: audio | Ada stream AAC kalau `--audio` diberikan | Cek path audio dan pastikan file-nya punya stream audio. |
| File: faststart | Atom `moov` sebelum data media | Flag encoder sudah diubah. |
| File: ekstensi | `.mp4` | Pakai nama output berakhiran `.mp4`. |
| `cursor_visible_ratio` | Minimal 0,97 dari frame mengetik punya kursor di dalam 4 % sampai 96 % lebar dan 8 % sampai 92 % tinggi | Kasih jeda sebelum baris itu (pendekkan `t1` baris sebelumnya), pendekkan barisnya, atau turunkan `whip_omega` / `lead`. |
| `min_glyph_px` | Minimal 34 px tinggi di lebar 1080 (diskalakan untuk lebar lain) | Turunkan `wide_chars` atau `grow`, atau pendekkan baris yang sangat panjang. |
| Frame hitam | Tidak ada di luar jendela fade | Ada yang zoom atau pan keluar dari plate. Cek `camera.cues`. |
| `camera` | Hanya dilaporkan: kecepatan, percepatan, dan jerk jalur pan | Bandingkan antar run saat tuning. |

Laporan juga memuat `cursor_y_std_px` (seberapa stabil kursor menahan ketinggiannya, makin kecil makin stabil) dan `motion_blur_samples_max`.

## Checklist visual (contact sheet, lewat `view_file`)

  - [ ] Teks di dalam glow tajam dan terbaca pada baris aktif
  - [ ] Baris tetangga blur dan redup bertahap, bukan satu pita keras
  - [ ] Tilt bergantian dari baris ke baris, ada perspektif tapi tidak ada teks terbalik atau terpotong
  - [ ] Frame saat whip menunjukkan blur searah, tidak pernah dua salinan teks yang sama-sama tajam
  - [ ] Popup autocomplete dan badge tidak menutupi karakter yang sedang diketik
  - [ ] Squiggle ada di bawah karakter yang benar
  - [ ] Frame-frame awal fade in dari hitam dan frame-frame akhir fade out ke hitam
  - [ ] Frame pullback memperlihatkan seluruh fungsi dan terminal, cukup tajam untuk dibaca
  - [ ] Teks terminal terbaca dan urutannya benar
  - [ ] Tidak ada frame berisi plate kosong atau chrome jendela yang terpotong

## Masalah yang sering muncul

| Gejala | Kemungkinan penyebab | Perbaikan |
| --- | --- | --- |
| Kursor keluar frame di awal baris | Baris berikutnya mulai tepat setelah baris sebelumnya selesai | Tambah jeda 0,3 detik atau lebih, atau naikkan `lead_max` sedikit |
| Teks terasa kecil | Baris panjang membuat kamera melebar | Pendekkan baris, turunkan `wide_chars` |
| Kamera terasa lambat atau melayang | `pan_omega` rendah | Naikkan `pan_omega` ke 6,5 atau 7 |
| Whip terasa kasar | `whip_omega` tinggi atau `pre_omega` rendah | Turunkan `whip_omega` ke 8, atau `pre_omega` ke 14 |
| Gambar dobel saat whip | Sample motion blur terlalu sedikit | Pakai preset `final`, atau naikkan `motion_samples` |
| File sangat besar | Grain tinggi atau crf rendah | Jaga `grain` di 0,003 atau lebih kecil, `crf` di 20 atau lebih tinggi |
| Ketikan terlihat loncat | `t1 - t0` terlalu pendek untuk baris itu | Lebarkan jendelanya atau pendekkan kodenya (validator memperingatkan di atas 30 karakter/detik) |
| Error font atau glyph di awal | Font yang cocok tidak ketemu | Set `LIRIK_FONT_MONO_BOLD`, `LIRIK_FONT_MONO_ITALIC`, `LIRIK_FONT_UI_BOLD`, `LIRIK_FONT_UI_REGULAR` ke path `.ttf` / `.otf` |
