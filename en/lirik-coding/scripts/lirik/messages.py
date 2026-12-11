import os

TEXT = {
    "en": {
        "score.no_lines": "The score has no lines. Add a non-empty \"lines\" list.",
        "score.no_duration": "The score has no \"duration\" (seconds). Add it at the top level.",
        "score.line_missing": "Line {line}: field \"{field}\" is missing.",
        "score.line_time_order": "Line {line}: t1 ({t1}) must be greater than t0 ({t0}).",
        "score.beyond_duration": "Line {line}: t1 ({t1}) is past the video duration ({duration}).",
        "score.overlap": "Line {line} starts at {t0}s but the previous line only ends at {prev}s.",
        "score.anchor_range": "Line {line}: anchor char index {c} is outside the code (length {n}).",
        "score.anchor_order": "Line {line}: anchors must have strictly rising char index and non-decreasing time (problem at char {c}).",
        "score.anchor_window": "Line {line}: anchor time {t}s is outside the line window {t0}s to {t1}s.",
        "score.cps_high": "Line {line}: typing speed is {cps:.1f} chars/s, which looks like a jump instead of typing. Widen t0..t1.",
        "score.brackets": "Brackets are unbalanced across the whole code (net depth {depth}).",
        "score.terminal_shape": "The terminal block needs \"t\" and a non-empty \"entries\" list.",
        "score.terminal_late": "The terminal starts at {t}s, after the video ends ({duration}s).",
        "qc.fail_cursor": "The cursor stays inside the safe area only {ratio:.1%} of the typing time (need 97%).",
        "qc.fail_text": "The active text drops to {px:.0f}px tall (need at least {need:.0f}px). Lower wide_chars or the zoom-out amount.",
        "qc.fail_black": "{count} frames are black outside the fade windows.",
        "qc.fail_file": "File check failed: {name}.",
        "render.bad_ext": "The output must be an .mp4 file, got: {out}",
        "render.no_ffmpeg": "ffmpeg and ffprobe must be installed and on PATH.",
        "render.audio_missing": "Audio file not found: {path}",
        "render.no_audio": "No audio given, the MP4 will be silent.",
        "render.ffmpeg_failed": "ffmpeg failed:\n{err}",
        "render.progress": "render {pct:3d}%  t={t:6.2f}s  elapsed={elapsed:6.1f}s",
        "render.done": "done: {out}\ncontact sheet: {sheet}\nqc report: {report}\nqc passed: {passed}",
        "analyze.no_file": "Audio file not found: {path}",
        "analyze.no_ffmpeg": "ffmpeg is required to decode the audio.",
        "analyze.done": "analysis written: {out}  (duration {duration:.2f}s, {onsets} onsets, {phrases} phrases, climax at {climax:.2f}s)",
        "validate.ok": "score is valid: {lines} lines, {warnings} warnings",
        "validate.failed": "score has {errors} errors",
        "validate.snap": "snapped {count} times to vocal onsets (tolerance {tol}s) -> {out}",
        "validate.far": "Line {line}: {what} at {t:.2f}s is {gap:.2f}s from the nearest vocal onset.",
        "validate.need_analysis": "--snap needs --analysis and --write.",
        "validate.read_failed": "Could not read {path}: {why}",
        "analyze.short": "The audio is shorter than one second.",
        "analyze.decode_failed": "ffmpeg could not decode the audio:\n{err}",
        "selftest.pass": "selftest passed",
        "selftest.kept": "files kept in: {out}",
        "selftest.fail": "selftest failed: {why}",
    },
    "id": {
        "score.no_lines": "Score belum punya baris. Isi daftar \"lines\" dulu.",
        "score.no_duration": "Score belum punya \"duration\" (detik). Tambahkan di level paling atas.",
        "score.line_missing": "Baris {line}: field \"{field}\" belum ada.",
        "score.line_time_order": "Baris {line}: t1 ({t1}) harus lebih besar dari t0 ({t0}).",
        "score.beyond_duration": "Baris {line}: t1 ({t1}) melewati durasi video ({duration}).",
        "score.overlap": "Baris {line} mulai di {t0} detik padahal baris sebelumnya baru selesai di {prev} detik.",
        "score.anchor_range": "Baris {line}: indeks karakter anchor {c} di luar kode (panjang {n}).",
        "score.anchor_order": "Baris {line}: anchor harus naik indeks karakternya dan waktunya tidak mundur (masalah di karakter {c}).",
        "score.anchor_window": "Baris {line}: waktu anchor {t} detik di luar jendela baris {t0} sampai {t1} detik.",
        "score.cps_high": "Baris {line}: kecepatan ketik {cps:.1f} karakter/detik, kelihatan loncat bukan mengetik. Lebarkan t0..t1.",
        "score.brackets": "Kurung di seluruh kode tidak seimbang (selisih {depth}).",
        "score.terminal_shape": "Blok terminal butuh \"t\" dan daftar \"entries\" yang tidak kosong.",
        "score.terminal_late": "Terminal mulai di {t} detik, setelah video selesai ({duration} detik).",
        "qc.fail_cursor": "Kursor cuma ada di area aman {ratio:.1%} dari waktu mengetik (harus 97%).",
        "qc.fail_text": "Teks aktif mengecil jadi {px:.0f}px (minimal {need:.0f}px). Turunkan wide_chars atau seberapa jauh kamera mundur.",
        "qc.fail_black": "{count} frame hitam di luar jendela fade.",
        "qc.fail_file": "Cek file gagal: {name}.",
        "render.bad_ext": "Output harus file .mp4, yang diberikan: {out}",
        "render.no_ffmpeg": "ffmpeg dan ffprobe harus terpasang dan ada di PATH.",
        "render.audio_missing": "File audio tidak ketemu: {path}",
        "render.no_audio": "Audio tidak diberikan, MP4 jadi tanpa suara.",
        "render.ffmpeg_failed": "ffmpeg gagal:\n{err}",
        "render.progress": "render {pct:3d}%  t={t:6.2f}s  berjalan={elapsed:6.1f}s",
        "render.done": "selesai: {out}\ncontact sheet: {sheet}\nlaporan qc: {report}\nqc lolos: {passed}",
        "analyze.no_file": "File audio tidak ketemu: {path}",
        "analyze.no_ffmpeg": "ffmpeg dibutuhkan untuk men-decode audio.",
        "analyze.done": "analisis tersimpan: {out}  (durasi {duration:.2f} detik, {onsets} onset, {phrases} frasa, klimaks di {climax:.2f} detik)",
        "validate.ok": "score valid: {lines} baris, {warnings} peringatan",
        "validate.failed": "score punya {errors} error",
        "validate.snap": "{count} waktu dirapatkan ke onset vokal (toleransi {tol} detik) -> {out}",
        "validate.far": "Baris {line}: {what} di {t:.2f} detik berjarak {gap:.2f} detik dari onset vokal terdekat.",
        "validate.need_analysis": "--snap butuh --analysis dan --write.",
        "validate.read_failed": "Gagal membaca {path}: {why}",
        "analyze.short": "Audio lebih pendek dari satu detik.",
        "analyze.decode_failed": "ffmpeg gagal men-decode audio:\n{err}",
        "selftest.pass": "selftest lolos",
        "selftest.kept": "file disimpan di: {out}",
        "selftest.fail": "selftest gagal: {why}",
    },
}

LANGUAGE = None


def language():
    global LANGUAGE
    if LANGUAGE:
        return LANGUAGE
    chosen = os.environ.get("LIRIK_LANG", "").strip().lower()
    if chosen not in TEXT:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang.txt")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                chosen = handle.read().strip().lower()
        except OSError:
            chosen = ""
    LANGUAGE = chosen if chosen in TEXT else "en"
    return LANGUAGE


def msg(key, **values):
    template = TEXT[language()].get(key) or TEXT["en"].get(key) or key
    try:
        return template.format(**values)
    except (KeyError, IndexError, ValueError):
        return template
