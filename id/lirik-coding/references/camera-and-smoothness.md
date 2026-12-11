# Kamera dan kehalusan

## Cara kamera dibangun

  1. **Target.** Di setiap saat, renderer menghitung ke mana kamera mau pergi: titik di plate kode yang berada `lead` detik di depan kursor pada baris aktif, sebuah zoom, dan roll / yaw / pitch yang berganti tanda tiap baris.
  2. **Pemicu look-ahead.** Kamera pindah ke baris *i* pada `max(akhir baris i-1 + 0,04 detik, t0 baris i - lead_max)`, tidak pernah lebih lambat dari `t0`. Karena itu jeda antar baris memberi ruang bagi whip untuk selesai sebelum mengetik dimulai.
  3. **Dua spring berurutan.** Pre-filter cepat (`pre_omega`) menghilangkan lompatan keras dari target, lalu spring teredam kritis (`damping` sekitar 0,92) mengikutinya. Posisi memakai `pan_omega`, dan `whip_omega` selama jendela whip (`whip_time` detik setelah pindah). Zoom memakai `zoom_omega`, rotasi `rot_omega`. Spring diintegrasikan di 240 Hz (`sim_hz`) lalu disampel per frame, jadi kecepatan dan percepatan tetap kontinu. Rata-rata eksponensial biasa hanya menjaga posisi tetap kontinu.
  4. **Zoom mengikuti baris.** Kolom yang terlihat = `clip(grow * diketik + 5, macro_chars, wide_chars)`. Bagian pendek tetap di tampilan makro, baris panjang melebar bertahap. Cekungan singkat (`breath`) di awal tiap baris membuat kamera mundur sedikit sebelum maju lagi.
  5. **Kunci layar.** Kursor ditahan dekat `cursor_x` / `cursor_y` dari frame (default 60 % dari kiri, 52 % dari atas). Karena kamera ketinggalan, kursor melayang ke tepi saat whip lalu terkejar lagi.
  6. **Proyeksi.** Plate di-warp dengan homografi pinhole (panjang fokus `focal` kali lebar frame), jadi roll, yaw, dan pitch menghasilkan perspektif sungguhan, bukan rotasi datar.
  7. **Motion blur.** Tiap frame dirender di beberapa waktu sub-frame (sampai `motion_samples`, fraksi shutter `shutter`) dan smear searah mengisi celahnya. Jumlah sample menyesuaikan seberapa jauh plate bergeser di layar, jadi momen diam tetap tajam dan whip terblur.
  8. **Depth of field.** Tiap baris dapat tingkat blur dan redup dari jaraknya ke baris aktif, lalu masker lembut di ruang layar diterapkan. Saat pullback, DOF dikurangi supaya seluruh fungsi tetap terbaca.
  9. **Finishing.** Bloom, vignette, grain tipis, fade in dari hitam dan fade out ke hitam.

## Kunci tuning

Kirim dengan `--set kunci=nilai`, boleh berulang. Ubah satu per satu dan bandingkan draft-nya.

| Kunci | Default | Fungsi |
| --- | --- | --- |
| `macro_chars` | 15 | Jumlah kolom selebar frame pada zoom terdekat. Makin besar, teks makin kecil dan konteks makin banyak. |
| `wide_chars` | 44 | Kolom terbanyak yang ditampilkan kamera saat mengikuti baris panjang. |
| `grow` | 0.7 | Tambahan kolom terlihat per karakter yang diketik. |
| `cursor_x`, `cursor_y` | 0.60, 0.52 | Posisi kursor di layar (pecahan). |
| `roll_deg`, `yaw_deg`, `pitch_deg` | 4.5, 7, 2 | Besar tilt. Roll dan yaw bertukar tanda tiap baris. |
| `focal` | 1.15 | Kekuatan perspektif. Makin kecil makin dramatis. |
| `pan_omega` | 6.0 | Kekakuan pan. Makin kecil makin melayang, makin besar makin rapat. |
| `whip_omega`, `whip_time` | 9.0, 0.38 | Kekakuan dan lama whip ke baris baru. |
| `zoom_omega`, `rot_omega`, `pull_omega` | 3.4, 3.0, 2.1 | Kecepatan zoom, tilt, dan pullback. |
| `pre_omega` | 18 | Pre-filter. Makin kecil, awal whip makin membulat. |
| `lead`, `lead_max` | 0.26, 0.6 | Look-ahead ke kursor, dan paling awal whip boleh mulai sebelum `t0`. |
| `damping` | 0.92 | Rasio redaman spring (1 = kritis). |
| `breath` | 0.16 | Kedalaman cekungan zoom di awal baris. |
| `sway` | 1 | Gerak melayang pelan pada tilt. 0 untuk mematikan. |
| `dof`, `bloom`, `vignette`, `grain` | 1, 0.55, 0.35, 0.003 | Kekuatan tampilan. Jaga grain tetap kecil: itu penyumbang bitrate terbesar. |
| `pulse` | 0.35 | Seberapa jauh glow dan kecerahan kursor mengikuti energi audio. |
| `particles` | 1 | Kepadatan partikel yang melayang. 0 untuk mematikan. |
| `pop_scale`, `char_fade` | 1.55, 0.075 | Ukuran pop huruf pertama dan lama fade-in huruf (detik). |
| `typing_jitter` | 0.16 | Acaknya ritme mengetik di antara anchor. |
| `motion_samples`, `shutter` | 9 (5 di draft), 0.5 | Kualitas dan kekuatan motion blur. |
| `fade_in`, `fade_out` | 0.6, 1.0 | Lama fade (detik). |
| `crf`, `x264_preset`, `fps`, `width`, `height` | sesuai preset | Encoder dan ukuran. `final`: crf 20, `medium`, 30 fps, 1080x1920. `draft`: crf 27, `veryfast`, 24 fps, 540x960. |
| `seed` | 7 | Seed untuk jitter dan partikel. Score dan seed yang sama menghasilkan video yang sama. |

Resep (masing-masing dirender sebagai draft pada score uji netral 18 detik dan lolos QC):

| Tujuan | Pengaturan | Kursor terlihat | Jerk RMS pan (preset draft) |
| --- | --- | --- | --- |
| Default | tanpa pengaturan | 100 % | 684 |
| Lebih dreamy, lagu pelan | `--set pan_omega=4.5 --set whip_omega=7 --set breath=0.2` | 98,6 % | 467 |
| Lebih nendang, lagu cepat | `--set pan_omega=7 --set whip_omega=11` | 100 % | 916 |
| Whip lebih lembut | `--set whip_omega=8 --set pre_omega=14` | 98,6 % | 454 |
| Tilt lebih sedikit | `--set roll_deg=3 --set yaw_deg=4` | 100 % | 684 |

Pengaturan yang lebih lembut membuat kursor melayang lebih jauh di awal baris, jadi rasio kursor terlihat turun mendekati batas 97 %. Pada score dengan jeda antar baris yang lebih sempit, resep dreamy dan whip lembut bisa gagal QC; lebarkan jedanya atau kembali mendekati default.

## Mengukur kehalusan

```
python3 scripts/bench_camera.py --score work/score.json --preset final
```

Script ini mencetak kecepatan, percepatan, dan jerk dari jalur pan kamera (dalam satuan ukuran font per detik, jadi tidak tergantung resolusi) untuk kamera spring dan untuk kamera rata-rata eksponensial dengan inersia 0,89 (`--inertia`). Baseline-nya adalah rekonstruksi kamera jenis itu, bukan renderer sebelumnya yang spesifik.

Pada score uji netral 18 detik dengan preset final:

| Metrik | Spring | Rata-rata eksponensial | Rasio |
| --- | --- | --- | --- |
| Kecepatan p99 | 42,3 | 47,6 | 1,13x |
| Percepatan p99 | 380 | 828 | 2,18x |
| Jerk RMS | 712 | 5404 | 7,59x |

Angka ini hanya mencakup jalur pan. Zoom, tilt, dan motion blur tidak ikut terukur, dan semuanya berasal dari satu score sintetis.
