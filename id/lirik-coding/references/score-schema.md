# Skema score

Score adalah satu file JSON yang ditulis agent untuk tiap job. Semua waktu dalam detik, dihitung dari awal segmen audio yang diberikan ke `--audio`. Contoh format yang jalan (kode netral, bukan template untuk disalin) ada di `assets/score.example.json`.

## Level atas

| Field | Tipe | Wajib | Arti |
| --- | --- | --- | --- |
| `duration` | angka | ya | Panjang video dalam detik. Tidak boleh ada baris yang selesai setelahnya. |
| `lines` | array | ya | Baris kode sesuai urutan diketik. |
| `meta` | objek | tidak | Teks yang tampil di chrome jendela. |
| `terminal` | objek | tidak | Panel terminal yang muncul dekat klimaks. |
| `climax` | objek | tidak | `{ "t": detik }`, saat kamera mulai mundur. |
| `camera` | objek | tidak | `{ "cues": [...] }` penyesuaian zoom manual. |

## meta

| Field | Default | Tampil sebagai |
| --- | --- | --- |
| `file` | `lyrics.ts` | Nama tab pertama dan file di breadcrumb |
| `project` | nama file tanpa ekstensi | Nama project di sidebar |
| `folder` | `src` | Folder di breadcrumb |
| `title` | kosong | Teks di bar jendela, tampil sebelum nama file dan project |
| `symbol` | nama `function`/`class` pertama yang ketemu di kode | Item terakhir breadcrumb |
| `branch` | `main` | Branch di status bar |
| `tabs` | tidak ada | Nama tab tambahan yang tidak aktif (array string) |

Pakai apa yang diminta user. Jangan mengarang judul.

## lines[]

| Field | Tipe | Wajib | Arti |
| --- | --- | --- | --- |
| `code` | string | ya | Satu baris kode. Tab jadi dua spasi. Spasi di depan dianggap indentasi dan muncul seketika. |
| `t0` | angka | ya | Saat mengetik mulai (onset vokal frasa). |
| `t1` | angka | ya | Saat mengetik selesai (akhir kata terakhir). Harus lebih besar dari `t0`. |
| `anchors` | array | tidak | `[[indeks karakter, detik], ...]`. Karakter di indeks itu muncul pada waktu itu. Indeks harus naik dan waktu tidak boleh mundur, semuanya di dalam `t0..t1`. |
| `types` | array | tidak | `[[awal, akhir, label], ...]` menimpa highlighter untuk rentang karakter (`akhir` tidak ikut). |
| `squiggles` | array | tidak | `{ "from": c0, "to": c1, "severity": "error" atau "warning" atau "info" atau "ok", "t": detik }`. `t` default-nya akhir baris + 0,12 detik. |
| `badge` | objek | tidak | `{ "text": "...", "kind": "ok" atau "warn" atau "err" atau "info", "t": detik }`. Chip kecil di ujung baris. `t` default-nya akhir baris + 0,15 detik. |
| `popup` | objek | tidak | `{ "at": indeks karakter, "items": [maksimal 6 string], "select": 0, "t0": detik, "t1": detik }`. Daftar autocomplete di bawah kursor. `t0`/`t1` default-nya awal dan akhir baris. |
| `lyric` | string | tidak | Catatan pribadimu tentang frasa mana yang dibawa baris ini. Tidak pernah digambar. |

Label token untuk `types`: `keyword`, `function`, `property`, `string`, `param`, `variable`, `number`, `constant`, `value`, `comment`, `operator`, `plain`, `bracket0`, `bracket1`, `bracket2`.

Cara waktu ketik dihitung: karakter disebar antara `t0` dan `t1` menurut bobot (spasi 0,5, tanda baca 0,75, sisanya 1) dengan jitter kecil yang deterministik (`typing_jitter`). Tiap anchor mengunci karakternya ke waktunya, dan penyebaran dimulai lagi dari situ.

## terminal

| Field | Default | Arti |
| --- | --- | --- |
| `t` | wajib | Saat panel muncul. Tidak boleh lewat dari `duration`. |
| `title` | `TERMINAL` | Judul panel. |
| `cps` | 26 | Kecepatan ketik untuk entri `cmd` (karakter per detik). |
| `out_cps` | 150 | Kecepatan munculnya entri output. |
| `gap` | 0.22 | Jeda antar entri (detik). |
| `entries` | wajib | `{ "text": "...", "kind": "cmd" atau "ok" atau "warn" atau "err" atau "dim", "t": detik }`. `t` boleh dikosongkan. Tanpa `t`, entri mulai tepat setelah entri sebelumnya. |

## climax

Kalau `climax.t` tidak ada, pullback mulai di `terminal.t - 0.9`, atau di `t1 + 0.5` baris terakhir kalau tidak ada terminal. Nilainya selalu ditahan minimal 0,8 detik sebelum `duration` supaya pullback sempat mengendap. Analisis audio memberi saran waktu (`analysis.json` -> `climax.t`) tapi tidak pernah menerapkannya sendiri.

## camera.cues

`{ "t0": detik, "t1": detik, "zoom": faktor }`. Selama `t0 <= t <= t1`, zoom dikali `faktor` (di bawah 1 mundur sedikit, di atas 1 maju). Spring menghaluskan perubahannya, jadi cue boleh tiba-tiba di score tapi tetap terlihat lembut.

## Yang dicek validator

Error (exit code 1, render menolak mulai):

  - tidak ada `lines`, atau tidak ada `duration`
  - baris tanpa `code`, `t0`, atau `t1`
  - `t1` tidak lebih besar dari `t0`, atau `t1` melewati `duration`
  - baris yang mulai lebih dari 0,05 detik sebelum baris sebelumnya selesai
  - anchor di luar kode, urutannya salah, atau di luar `t0..t1`
  - terminal tanpa `t` atau `entries`, atau mulai setelah video selesai

Peringatan:

  - mengetik lebih cepat dari 30 karakter per detik
  - kurung yang tidak seimbang di seluruh kode
  - dengan `--analysis`: awal baris atau anchor yang berjarak lebih dari `--far` detik (default 0,35) dari onset vokal terdekat
