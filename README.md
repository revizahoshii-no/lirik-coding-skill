# lirik-coding skill v2.0.0

skill lirik coding ala vs code untuk gemini dan claude

Bahasa Indonesia di bawah. English first.

---

## English

A skill for building 9:16 VS Code / TypeScript **coding lyric videos** as **MP4** (H.264 + AAC) from any song. The agent writes a small score (code lines plus times) from the user's audio, and the bundled renderer produces the video, a contact sheet and a QC report. Nothing in the skill is tied to one song.

The two language versions are separate and self-contained. Use one of them:

| Folder | Language of SKILL.md and references | Messages printed by the scripts |
| --- | --- | --- |
| `en/lirik-coding/` | English | English |
| `id/lirik-coding/` | Bahasa Indonesia | Bahasa Indonesia |

The scripts are the same in both. Only the docs and the message language (`scripts/lirik/lang.txt`, or the `LIRIK_LANG` environment variable) differ. Keep the folder name `lirik-coding`, because it must match `name:` in `SKILL.md`.

### What is new in 2.0

  - Output stays MP4 (H.264 `yuv420p` + AAC, faststart), and `render.py` now refuses any other extension.
  - The camera is a two-stage critically damped spring with a look-ahead, instead of an exponential average. Whip pans into each new line, velocity-based motion blur, a short zoom "breath" at line starts, and a zoom that follows how much of the line is typed.
  - Depth of field from the distance to the active line, soft floor reflection, per-letter fade-in, first-letter pop, neon glow with a coloured cursor halo, fade in and out.
  - A tested renderer ships with the skill, driven by a generic score JSON. No lyrics, times or titles are stored in the skill.
  - Tools: `analyze_audio.py` (center-vocal onsets, phrases, climax), `validate_score.py` (with `--snap`), `selftest.py`, `bench_camera.py`, and an automatic QC report with a 4x4 contact sheet.
  - Kept from the previous version: the four steps (audio and vocal timing, plate, camera and DOF, mandatory self-QC), the `view_file` check and the `google:show_file` hand-off.

### Quick start

```
cd en/lirik-coding
pip install -r scripts/requirements.txt
python3 scripts/selftest.py
```

Then follow `SKILL.md`.

### Tested

Linux sandbox, Python 3.13, numpy 2.5.3, scipy 1.18.1, Pillow 13.0.0, opencv 5.0.0, ffmpeg 6.1, 2 CPUs, with synthetic neutral content: `selftest.py` passes, an 18 s draft passes QC, a 5 s window at 1080x1920 renders in about 41 s at about 4 Mbps. **Not tested** on Termux/Android or with real songs. Audio onsets are heuristic. Details are in each `SKILL.md` under Known Limits.

### Repository notes

No license file is included. Add one yourself, in the name of the actual contributors.

---

## Bahasa Indonesia

Skill untuk membuat **video lirik coding** 9:16 bergaya VS Code / TypeScript dalam format **MP4** (H.264 + AAC) dari lagu apa pun. Agent menulis score kecil (baris kode + waktunya) dari audio user, lalu renderer bawaan menghasilkan videonya, contact sheet, dan laporan QC. Tidak ada isi skill yang terikat ke satu lagu.

Dua versi bahasa dipisah dan masing-masing berdiri sendiri. Pakai salah satu:

| Folder | Bahasa SKILL.md dan references | Pesan yang dicetak script |
| --- | --- | --- |
| `en/lirik-coding/` | English | English |
| `id/lirik-coding/` | Bahasa Indonesia | Bahasa Indonesia |

Script-nya sama di kedua folder. Yang beda cuma dokumen dan bahasa pesan (`scripts/lirik/lang.txt`, atau variabel lingkungan `LIRIK_LANG`). Nama folder `lirik-coding` jangan diganti, karena harus sama dengan `name:` di `SKILL.md`.

### Yang baru di 2.0

  - Output tetap MP4 (H.264 `yuv420p` + AAC, faststart), dan sekarang `render.py` menolak ekstensi lain.
  - Kamera memakai spring teredam kritis dua tahap dengan look-ahead, bukan rata-rata eksponensial. Ada whip pan ke tiap baris baru, motion blur berbasis kecepatan, "napas" zoom singkat di awal baris, dan zoom yang mengikuti seberapa banyak baris sudah diketik.
  - Depth of field dari jarak ke baris aktif, pantulan lantai lembut, fade-in per huruf, pop huruf pertama, glow neon dengan halo kursor berwarna, serta fade in dan fade out.
  - Renderer yang sudah diuji ikut dalam skill, digerakkan oleh score JSON yang generik. Tidak ada lirik, waktu, atau judul yang disimpan di skill.
  - Alat bantu: `analyze_audio.py` (onset vokal tengah, frasa, klimaks), `validate_score.py` (dengan `--snap`), `selftest.py`, `bench_camera.py`, dan laporan QC otomatis dengan contact sheet 4x4.
  - Dipertahankan dari versi sebelumnya: empat langkah (audio dan timing vokal, plate, kamera dan DOF, self-QC wajib), pengecekan `view_file`, dan penyerahan lewat `google:show_file`.

### Mulai cepat

```
cd id/lirik-coding
pip install -r scripts/requirements.txt
python3 scripts/selftest.py
```

Lalu ikuti `SKILL.md`.

### Yang sudah diuji

Sandbox Linux, Python 3.13, numpy 2.5.3, scipy 1.18.1, Pillow 13.0.0, opencv 5.0.0, ffmpeg 6.1, 2 CPU, dengan konten sintetis netral: `selftest.py` lolos, draft 18 detik lolos QC, jendela 5 detik di 1080x1920 dirender sekitar 41 detik dengan bitrate sekitar 4 Mbps. **Belum diuji** di Termux/Android maupun dengan lagu sungguhan. Onset audio sifatnya perkiraan. Rinciannya ada di bagian Batasan yang Sudah Diketahui pada tiap `SKILL.md`.

### Catatan repo

File lisensi tidak disertakan. Tambahkan sendiri atas nama kontributor yang sebenarnya.
