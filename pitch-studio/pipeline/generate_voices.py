#!/usr/bin/env python3
"""Local Apple Silicon AI Voice Synthesis, Forced Alignment & Mastering Pipeline.

Synthesizes all 6-act narration beats, 7 interactive Q&A detours, and 3 calculator
threshold reactions defined in `config/story_script.json` (v3.0.0) using local neural TTS
(Kokoro-82M via `mlx-audio` on Apple Silicon Metal, with a `--engine macos-say`
fallback), aligns exact word-level timestamps via `mlx-whisper`, masters every clip
to -16 LUFS via 2-pass FFmpeg loudnorm, computes 30 Hz RMS envelopes, stitches the
main 6-act `master_narration.wav` + subtle procedural `ambient_bed.wav`, and emits:
  - pitch-studio/public/audio/clips/<id>.m4a  (AAC 128 kbps, 48 kHz mono, -16 LUFS)
  - pitch-studio/public/audio/master_narration.wav
  - pitch-studio/public/audio/ambient_bed.wav
  - pitch-studio/public/audio/audio_manifest.json
  - pitch-studio/public/audio/captions.vtt
  - video/captions.srt

Usage:
  cd pitch-studio/pipeline
  uv run --python 3.12 python generate_voices.py
  uv run --python 3.12 python generate_voices.py --verify
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

# Paths relative to .../hexcell-structural-battery/pitch-studio/pipeline/generate_voices.py
PIPELINE_DIR = Path(__file__).resolve().parent
PITCH_STUDIO_DIR = PIPELINE_DIR.parent
REPO_ROOT = PITCH_STUDIO_DIR.parent

DEFAULT_SCRIPT_PATH = REPO_ROOT / "config" / "story_script.json"
DEFAULT_SCENES_DIR = REPO_ROOT / "scenes"
COMPILE_SCENES_SCRIPT = REPO_ROOT / "scripts" / "compile_scenes.py"
AUDIO_OUT_DIR = PITCH_STUDIO_DIR / "public" / "audio"
CLIPS_OUT_DIR = AUDIO_OUT_DIR / "clips"
MANIFEST_OUT_PATH = AUDIO_OUT_DIR / "audio_manifest.json"
MASTER_WAV_PATH = AUDIO_OUT_DIR / "master_narration.wav"
AMBIENT_M4A_PATH = AUDIO_OUT_DIR / "ambient_bed.m4a"
VTT_OUT_PATH = AUDIO_OUT_DIR / "captions.vtt"
SRT_OUT_PATH = REPO_ROOT / "video" / "captions.srt"
CACHE_DIR = PIPELINE_DIR / ".voice_cache"

DEFAULT_KOKORO_MODEL = "mlx-community/Kokoro-82M-bf16"
DEFAULT_WHISPER_MODEL = "mlx-community/whisper-base.en-mlx"

TARGET_SR = 48000
RMS_FPS = 30
TARGET_LUFS = -16.0
TARGET_TP = -1.5
TARGET_LRA = 11.0

DEFAULT_PRONUNCIATION_LEXICON: dict[str, str] = {
    "AFCI/GFCI": "A F C I and G F C I",
    "AC/DC": "A C and D C",
    "ec³": "e c cubed",
    "ec3": "e c cubed",
    "3DCP": "3D concrete printing",
    "kWh_th": "kilowatt hours thermal",
    "kWh_e": "kilowatt hours electric",
    "kW_th": "kilowatts thermal",
    "kWh": "kilowatt hours",
    "kW": "kilowatts",
    "Wh/L": "watt hours per liter",
    "Wh/m²": "watt hours per square meter",
    "Wh": "watt hours",
    "MPa": "megapascals",
    "Ni-Fe": "nickel iron",
    "Ni–Fe": "nickel iron",
    "EPDM": "E P D M",
    "BMS": "B M S",
    "NEMA": "neema",
    "GFCI": "G F C I",
    "AFCI": "A F C I",
    "USB-C": "U S B C",
    "PD": "P D",
    "SELV": "S E L V",
    "DHW": "D H W",
    "TMV": "T M V",
    "ECM": "E C M",
    "R-40+": "R 40 plus",
    "R-40": "R 40",
    "R-42": "R 42",
    "120 V": "120 volt",
    "120V": "120 volt",
    "100 W": "100 watt",
    "100W": "100 watt",
    "48 V": "48 volt",
    "48V": "48 volt",
    "15 A": "15 amp",
    "15A": "15 amp",
    "AC": "A C",
    "DC": "D C",
    "IP67": "I P 67",
    "FDM": "F D M",
    "PETG": "P E T G",
    "TPU": "T P U",
    "LED": "L E D",
    "PV": "P V",
    "HVAC": "H V A C",
    "CF": "carbon fiber",
    "QC": "quality control",
    "LEGOs": "Legos",
    "LEGO": "Lego",
    "°C": "degrees Celsius",
    "°F": "degrees Fahrenheit",
    "%": " percent",
    "m²": "square meters",
    "m³": "cubic meters",
    "316L": "3 16 L",
    "OpenSCAD": "Open SCAD",
    "CAD": "C A D",
    "STL": "S T L",
}

MACOS_SAY_VOICE_MAP: dict[str, str] = {
    "narrator": "Alex",
    "engineer": "Samantha",
    "skeptic": "Daniel",
}


# ---------------------------------------------------------------------------
# Text normalization & token helpers
# ---------------------------------------------------------------------------

def build_lexicon(story: dict[str, Any]) -> dict[str, str]:
    lex = dict(DEFAULT_PRONUNCIATION_LEXICON)
    for k, v in story.get("pronunciation_lexicon", {}).items():
        lex[str(k)] = str(v)
    return lex


def _apply_lexicon_to_text(text: str, lexicon: dict[str, str]) -> str:
    """Normalize engineering units and symbols into crisp spoken English."""
    out = text
    # Em-dash and en-dash pauses (preserve Ni–Fe before dash replacement!)
    keys_sorted = sorted(lexicon.keys(), key=len, reverse=True)
    for term in keys_sorted:
        replacement = lexicon[term]
        # Use strict boundaries when term starts/ends with ASCII word chars
        starts_word = bool(re.match(r"^[A-Za-z0-9]", term))
        ends_word = bool(re.search(r"[A-Za-z0-9]$", term))
        pattern = re.escape(term)
        if starts_word:
            pattern = r"(?<![A-Za-z0-9])" + pattern
        if ends_word:
            pattern = pattern + r"(?![A-Za-z0-9])"
        out = re.sub(pattern, replacement, out)

    out = out.replace("—", ", ").replace("–", " to ")
    out = re.sub(r"\s+", " ", out).strip()
    return out


def _clean_alnum(token: str) -> str:
    return re.sub(r"[^a-z0-9]", "", token.lower())


def _tokenize_display_words(text: str) -> list[str]:
    """Split display script text into display words (breaking em-dash compounds cleanly)."""
    spaced = text.replace("—", " — ")
    raw_tokens = [tok for tok in spaced.split() if tok.strip()]
    words: list[str] = []
    for tok in raw_tokens:
        if tok in ("—", "–", "-"):
            continue
        words.append(tok)
    return words


def _spoken_tokens_for_display_word(word: str, lexicon: dict[str, str]) -> list[str]:
    spoken = _apply_lexicon_to_text(word, lexicon)
    # Split hyphens/slashes into individual words for matching Whisper tokens
    parts = re.split(r"[\s/\-–—]+", spoken)
    cleaned = [_clean_alnum(p) for p in parts if _clean_alnum(p)]
    return cleaned if cleaned else ([_clean_alnum(word)] if _clean_alnum(word) else [""])


# ---------------------------------------------------------------------------
# Subprocess / FFmpeg utilities
# ---------------------------------------------------------------------------

def run_cmd(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def ffprobe_duration(path: Path) -> float:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {proc.stderr.strip()}")
    return float(proc.stdout.strip())


def measure_loudness(path: Path) -> dict[str, float | None]:
    """Measure integrated LUFS, true peak dBFS, and mean/max volume via FFmpeg."""
    proc = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-vn",
            "-af",
            "ebur128=peak=true,volumedetect",
            "-f",
            "null",
            "-",
        ],
        timeout=300,
    )
    stderr = proc.stderr
    summary_idx = stderr.rfind("Summary:")
    summary = stderr[summary_idx:] if summary_idx != -1 else stderr

    res: dict[str, float | None] = {
        "lufs": None,
        "true_peak_dbfs": None,
        "mean_volume_db": None,
        "max_volume_db": None,
    }
    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.inf]+)\s*LUFS", summary)
    if m_i and "inf" not in m_i.group(1).lower():
        res["lufs"] = float(m_i.group(1))
    m_tp = re.search(r"True peak:\s*\n\s*Peak:\s*([-\d.inf]+)\s*dBFS", summary)
    if m_tp and "inf" not in m_tp.group(1).lower():
        res["true_peak_dbfs"] = float(m_tp.group(1))
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    if m_mean:
        res["mean_volume_db"] = float(m_mean.group(1))
    m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr)
    if m_max:
        res["max_volume_db"] = float(m_max.group(1))
    return res


def trim_and_pad_audio(audio: np.ndarray, sr: int, lead_s: float = 0.04, tail_s: float = 0.08) -> np.ndarray:
    """Trim dead leading/trailing silence, add natural breath padding, and apply 10 ms edge fades."""
    x = np.asarray(audio, dtype=np.float32).reshape(-1)
    if len(x) == 0:
        return x
    peak = float(np.max(np.abs(x)))
    if peak > 1e-5:
        thresh = max(peak * 0.008, 1e-4)
        idx = np.where(np.abs(x) > thresh)[0]
        if len(idx) > 0:
            s0 = max(0, int(idx[0]) - int(0.015 * sr))
            s1 = min(len(x), int(idx[-1]) + int(0.025 * sr))
            x = x[s0:s1]

    fade = min(int(0.010 * sr), len(x) // 4)
    if fade > 1:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        x = x.copy()
        x[:fade] *= ramp
        x[-fade:] *= ramp[::-1]

    lead = np.zeros(int(lead_s * sr), dtype=np.float32)
    tail = np.zeros(int(tail_s * sr), dtype=np.float32)
    return np.concatenate([lead, x, tail])


def master_audio_2pass(
    src_wav: Path,
    dst_wav: Path,
    dst_m4a: Path | None = None,
    apply_voice_eq: bool = True,
) -> dict[str, float | None]:
    """2-pass FFmpeg loudnorm mastering targeting -16.0 LUFS / -1.5 dBTP with trim guard."""
    pre_chain = "highpass=f=80,equalizer=f=3200:t=q:w=1.2:g=1.4" if apply_voice_eq else "highpass=f=80"

    # Pass 1: measure loudness stats
    p1 = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-i",
            str(src_wav),
            "-af",
            f"{pre_chain},loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA={TARGET_LRA}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        timeout=300,
    )
    if p1.returncode != 0:
        raise RuntimeError(f"FFmpeg pass 1 failed on {src_wav}: {p1.stderr[-500:]}")

    m = re.search(r"\{\s*\"input_i\".*?\}", p1.stderr, re.DOTALL)
    if m:
        stats = json.loads(m.group(0))
        ln_filter = (
            f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA={TARGET_LRA}:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        ln_filter = f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA={TARGET_LRA}"

    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    p2 = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-i",
            str(src_wav),
            "-af",
            f"{pre_chain},{ln_filter}",
            "-ar",
            str(TARGET_SR),
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        timeout=300,
    )
    if p2.returncode != 0:
        raise RuntimeError(f"FFmpeg pass 2 WAV failed on {src_wav}: {p2.stderr[-500:]}")

    # Pinpoint loudness guard (short clips can drift slightly in dynamic loudnorm)
    loud = measure_loudness(dst_wav)
    if loud["lufs"] is not None and abs(loud["lufs"] - TARGET_LUFS) > 0.7:
        gain_db = TARGET_LUFS - loud["lufs"]
        tmp_trim = dst_wav.with_suffix(".trim.wav")
        p3 = run_cmd(
            [
                "ffmpeg",
                "-hide_banner",
                "-y",
                "-i",
                str(dst_wav),
                "-af",
                f"volume={gain_db:.2f}dB,alimiter=limit=0.84:attack=5:release=50:level=false",
                "-ar",
                str(TARGET_SR),
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(tmp_trim),
            ],
            timeout=300,
        )
        if p3.returncode == 0:
            shutil.move(str(tmp_trim), str(dst_wav))
            loud = measure_loudness(dst_wav)
        elif tmp_trim.exists():
            tmp_trim.unlink()

    if dst_m4a is not None:
        dst_m4a.parent.mkdir(parents=True, exist_ok=True)
        pm = run_cmd(
            [
                "ffmpeg",
                "-hide_banner",
                "-y",
                "-i",
                str(dst_wav),
                "-ar",
                str(TARGET_SR),
                "-ac",
                "1",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-movflags",
                "+faststart",
                str(dst_m4a),
            ],
            timeout=300,
        )
        if pm.returncode != 0:
            raise RuntimeError(f"FFmpeg AAC encode failed on {dst_m4a}: {pm.stderr[-500:]}")
        loud = measure_loudness(dst_m4a)

    return loud


def compute_rms_envelope(wav_path: Path, fps: int = RMS_FPS) -> list[float]:
    """Compute a normalized 30 Hz RMS envelope in [0.0, 1.0] from mastered PCM WAV."""
    data, sr = sf.read(str(wav_path), dtype="float32")
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    hop = max(1, int(round(sr / float(fps))))
    n_frames = max(6, int(math.ceil(len(data) / hop)))
    raw_rms = np.zeros(n_frames, dtype=np.float32)
    for i in range(n_frames):
        seg = data[i * hop : min(len(data), (i + 1) * hop)]
        if len(seg) > 0:
            raw_rms[i] = float(np.sqrt(np.mean(seg * seg)))

    peak = float(np.max(raw_rms))
    if peak < 1e-6:
        return [0.0] * n_frames

    # Gentle perceptual curve so speech pops visually while silence drops near 0
    norm = np.clip(raw_rms / peak, 0.0, 1.0) ** 0.75
    return [round(float(v), 3) for v in norm]


# ---------------------------------------------------------------------------
# Local AI TTS Engines (Kokoro-82M MLX primary + macOS say fallback)
# ---------------------------------------------------------------------------

class KokoroSynthesizer:
    def __init__(self, model_id: str = DEFAULT_KOKORO_MODEL):
        from mlx_audio.tts.utils import load_model

        self.model_id = model_id
        t0 = time.time()
        print(f"[kokoro] Loading {model_id} on Apple Silicon MLX...", flush=True)
        self.model = load_model(model_id)
        self.sample_rate = int(getattr(self.model, "sample_rate", 24000))
        print(f"[kokoro] Loaded in {time.time() - t0:.2f}s (sr={self.sample_rate} Hz)", flush=True)

    @staticmethod
    def lang_code_for_voice(voice: str) -> str:
        # Kokoro convention: a* = US English, b* = British English
        prefix = voice[:1].lower()
        return prefix if prefix in ("a", "b") else "a"

    def synthesize(self, text: str, voice: str, speed: float) -> tuple[np.ndarray, int]:
        lc = self.lang_code_for_voice(voice)
        chunks: list[np.ndarray] = []
        for res in self.model.generate(
            text=text,
            voice=voice,
            speed=float(speed),
            lang_code=lc,
            split_pattern=r"\n+",
        ):
            arr = np.asarray(res.audio, dtype=np.float32).reshape(-1)
            if len(arr) > 0:
                chunks.append(arr)
        if not chunks:
            raise RuntimeError(f"Kokoro returned empty audio for voice={voice!r}, text={text[:60]!r}")
        audio = np.concatenate(chunks)
        audio = trim_and_pad_audio(audio, self.sample_rate)
        return audio, self.sample_rate


class MacOSSaySynthesizer:
    def __init__(self) -> None:
        self.model_id = "macos-say"
        self.sample_rate = 24000

    def synthesize(self, text: str, voice: str, speed: float, speaker: str = "narrator") -> tuple[np.ndarray, int]:
        say_voice = MACOS_SAY_VOICE_MAP.get(speaker, "Alex")
        rate_wpm = int(round(180 * float(speed)))
        with tempfile.TemporaryDirectory() as td:
            aiff = Path(td) / "out.aiff"
            wav = Path(td) / "out.wav"
            p = run_cmd(["say", "-v", say_voice, "-r", str(rate_wpm), "-o", str(aiff), text], timeout=60)
            if p.returncode != 0:
                raise RuntimeError(f"macOS say failed: {p.stderr}")
            p2 = run_cmd(
                ["ffmpeg", "-hide_banner", "-y", "-i", str(aiff), "-ar", str(self.sample_rate), "-ac", "1", str(wav)],
                timeout=60,
            )
            if p2.returncode != 0:
                raise RuntimeError(f"FFmpeg say conversion failed: {p2.stderr}")
            audio, sr = sf.read(str(wav), dtype="float32")
            audio = trim_and_pad_audio(audio, sr)
            return audio, sr


# ---------------------------------------------------------------------------
# Word-level forced alignment (mlx-whisper + script-exact SequenceMatcher)
# ---------------------------------------------------------------------------

def whisper_extract_words(wav_path: Path, whisper_model: str) -> list[dict[str, Any]]:
    import mlx_whisper

    result = mlx_whisper.transcribe(
        str(wav_path),
        path_or_hf_repo=whisper_model,
        word_timestamps=True,
        condition_on_previous_text=False,
        verbose=False,
    )
    words: list[dict[str, Any]] = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            tok = str(w.get("word", "")).strip()
            if not tok:
                continue
            words.append(
                {
                    "word": tok,
                    "start": float(w.get("start", 0.0)),
                    "end": float(w.get("end", w.get("start", 0.0))),
                }
            )
    return words


def align_script_words_to_whisper(
    display_text: str,
    lexicon: dict[str, str],
    whisper_words: list[dict[str, Any]],
    duration_s: float,
) -> list[dict[str, Any]]:
    """Map real Whisper acoustic word timings back onto exact display script words.

    Guarantees:
      - 100% display-word coverage (exact punctuation/units like `ec³`, `Ni-Fe`, `3DCP`)
      - 100% `word_triggers` match fidelity
      - Real acoustic Whisper anchor timestamps with smooth interpolation across any
        split/merged compound tokens
      - Strict monotonicity and clamping within `[0.0, duration_s]`
    """
    display_words = _tokenize_display_words(display_text)
    if not display_words:
        return []

    # Expand each display word into expected spoken tokens and track span indices
    expected_tokens: list[str] = []
    word_token_spans: list[tuple[int, int]] = []
    for dw in display_words:
        toks = _spoken_tokens_for_display_word(dw, lexicon)
        start_idx = len(expected_tokens)
        expected_tokens.extend(toks)
        word_token_spans.append((start_idx, len(expected_tokens)))

    # Clean Whisper tokens
    w_tokens: list[str] = []
    w_clean_entries: list[dict[str, float]] = []
    for ww in whisper_words:
        parts = re.split(r"[\s/\-–—]+", ww["word"])
        clean_parts = [_clean_alnum(p) for p in parts if _clean_alnum(p)]
        if not clean_parts:
            continue
        span = max(0.02, ww["end"] - ww["start"])
        for k, cp in enumerate(clean_parts):
            t0 = ww["start"] + span * (k / len(clean_parts))
            t1 = ww["start"] + span * ((k + 1) / len(clean_parts))
            w_tokens.append(cp)
            w_clean_entries.append({"start": t0, "end": t1})

    n_exp = len(expected_tokens)
    exp_starts: list[float | None] = [None] * n_exp
    exp_ends: list[float | None] = [None] * n_exp

    if w_tokens:
        sm = difflib.SequenceMatcher(None, expected_tokens, w_tokens, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for k in range(i2 - i1):
                    exp_starts[i1 + k] = w_clean_entries[j1 + k]["start"]
                    exp_ends[i1 + k] = w_clean_entries[j1 + k]["end"]
            elif tag == "replace" and (i2 - i1) > 0 and (j2 - j1) > 0:
                # Proportionally distribute Whisper span across replaced expected tokens
                seg_start = w_clean_entries[j1]["start"]
                seg_end = max(seg_start + 0.03, w_clean_entries[j2 - 1]["end"])
                weights = [max(1, len(t)) for t in expected_tokens[i1:i2]]
                total_w = float(sum(weights))
                cur = seg_start
                for k, wt in enumerate(weights):
                    dt = (seg_end - seg_start) * (wt / total_w)
                    exp_starts[i1 + k] = cur
                    exp_ends[i1 + k] = cur + dt
                    cur += dt

    # Interpolate any remaining unmatched expected tokens (insertions/deletions)
    speech_start = min(0.05, duration_s * 0.02)
    speech_end = max(speech_start + 0.1, duration_s - min(0.06, duration_s * 0.02))
    if w_clean_entries:
        speech_start = max(0.0, min(speech_start, w_clean_entries[0]["start"]))
        speech_end = min(duration_s, max(speech_end, w_clean_entries[-1]["end"]))

    i = 0
    while i < n_exp:
        if exp_starts[i] is not None:
            i += 1
            continue
        j = i
        while j < n_exp and exp_starts[j] is None:
            j += 1
        t_left = exp_ends[i - 1] if i > 0 and exp_ends[i - 1] is not None else speech_start
        t_right = exp_starts[j] if j < n_exp and exp_starts[j] is not None else speech_end
        if t_right <= t_left:
            t_right = min(duration_s, t_left + 0.04 * (j - i))
        weights = [max(1, len(t)) for t in expected_tokens[i:j]]
        total_w = float(sum(weights))
        cur = t_left
        for k, wt in enumerate(weights):
            dt = (t_right - t_left) * (wt / total_w)
            exp_starts[i + k] = cur
            exp_ends[i + k] = cur + dt
            cur += dt
        i = j

    # Collapse back to display words and enforce strict monotonicity & bounds
    aligned: list[dict[str, Any]] = []
    prev_start = 0.0
    for idx, (dw, (s_idx, e_idx)) in enumerate(zip(display_words, word_token_spans)):
        raw_s = float(exp_starts[s_idx] if exp_starts[s_idx] is not None else prev_start)
        raw_e = float(exp_ends[e_idx - 1] if exp_ends[e_idx - 1] is not None else raw_s + 0.08)

        s = max(prev_start, min(raw_s, max(0.0, duration_s - 0.02)))
        e = max(s + 0.02, min(raw_e, duration_s))
        if e > duration_s:
            e = duration_s
            s = min(s, e)
        aligned.append({"word": dw, "start": round(s, 3), "end": round(e, 3)})
        prev_start = s

    # Final pass to ensure no word starts after next word starts and end <= duration_s
    for idx in range(len(aligned)):
        if idx > 0 and aligned[idx]["start"] < aligned[idx - 1]["start"]:
            aligned[idx]["start"] = aligned[idx - 1]["start"]
        if aligned[idx]["end"] < aligned[idx]["start"]:
            aligned[idx]["end"] = min(round(duration_s, 3), aligned[idx]["start"])

    return aligned


# ---------------------------------------------------------------------------
# Procedural subtle ambient synth bed (for optional MP4 background bed)
# ---------------------------------------------------------------------------

def generate_ambient_bed(duration_s: float, out_path: Path, sr: int = TARGET_SR) -> None:
    """Synthesize a clean, calm, warm architectural ambient harmonic pad (.m4a or .wav)."""
    n_samples = max(sr, int(round(duration_s * sr)))
    t = np.arange(n_samples, dtype=np.float64) / float(sr)

    # Warm, open Dsus2 / A9 architectural chord progression (slow breathing LFOs)
    freqs_l = [73.42, 110.00, 146.83, 220.00, 329.63]  # D2, A2, D3, A3, E4
    freqs_r = [73.42, 110.25, 146.83, 220.35, 293.66]  # subtle stereo chorus detune + D4
    amps = [0.28, 0.24, 0.22, 0.14, 0.09]
    lfo_hz = [0.045, 0.062, 0.038, 0.081, 0.053]

    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)
    for fl, fr, amp, lf in zip(freqs_l, freqs_r, amps, lfo_hz):
        env_l = 0.65 + 0.35 * np.sin(2.0 * math.pi * lf * t)
        env_r = 0.65 + 0.35 * np.cos(2.0 * math.pi * lf * t + 0.7)
        left += amp * env_l * np.sin(2.0 * math.pi * fl * t)
        right += amp * env_r * np.sin(2.0 * math.pi * fr * t)

    # Subtle pulsing sub-harmonic shimmer
    shimmer = 0.04 * (0.5 + 0.5 * np.sin(2.0 * math.pi * 0.12 * t)) * np.sin(2.0 * math.pi * 440.0 * t)
    left += shimmer
    right += shimmer * 0.85

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo)))
    if peak > 0:
        # Target subtle -24 dBFS peak so it mixes cleanly under -16 LUFS narration
        stereo = stereo * (0.063 / peak)

    # Smooth 2.5s fade-in and 3.5s fade-out
    fi = min(int(2.5 * sr), n_samples // 4)
    fo = min(int(3.5 * sr), n_samples // 4)
    if fi > 1:
        stereo[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 1:
        stereo[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() == ".m4a":
        tmp_wav = CACHE_DIR / "ambient_bed.raw.wav"
        sf.write(str(tmp_wav), stereo.astype(np.float32), sr, subtype="PCM_16")
        p = run_cmd(
            [
                "ffmpeg",
                "-hide_banner",
                "-y",
                "-i",
                str(tmp_wav),
                "-ar",
                str(sr),
                "-ac",
                "2",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-movflags",
                "+faststart",
                str(out_path),
            ],
            timeout=300,
        )
        if p.returncode != 0:
            raise RuntimeError(f"FFmpeg ambient_bed encode failed: {p.stderr[-400:]}")
    else:
        sf.write(str(out_path), stereo.astype(np.float32), sr, subtype="PCM_16")


# ---------------------------------------------------------------------------
# Caption generation (WebVTT + SubRip SRT)
# ---------------------------------------------------------------------------

def _fmt_vtt_ts(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h = ms // 3600000
    m = (ms % 3600000) // 60000
    s = (ms % 60000) // 1000
    rem = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d}.{rem:03d}"


def _fmt_srt_ts(seconds: float) -> str:
    return _fmt_vtt_ts(seconds).replace(".", ",")


def build_caption_cues(manifest: dict[str, Any], max_chars: int = 74) -> list[dict[str, Any]]:
    """Split each main-timeline beat into crisp broadcast-readable caption cues."""
    cues: list[dict[str, Any]] = []
    clips = manifest["clips"]
    for act in manifest["acts"]:
        for beat in act["beats"]:
            cid = beat["id"]
            centry = clips[cid]
            offset = float(beat["start_s"])
            wt = centry.get("word_timings", [])
            if not wt:
                cues.append(
                    {
                        "start": offset,
                        "end": float(beat["end_s"]),
                        "speaker": beat["speaker"],
                        "text": beat["text"],
                    }
                )
                continue

            cur_words: list[dict[str, Any]] = []
            cur_len = 0

            def _flush() -> None:
                nonlocal cur_words, cur_len
                if not cur_words:
                    return
                c_start = offset + float(cur_words[0]["start"])
                c_end = offset + float(cur_words[-1]["end"])
                if c_end <= c_start + 0.15:
                    c_end = c_start + 0.25
                text_str = " ".join(w["word"] for w in cur_words)
                cues.append(
                    {
                        "start": c_start,
                        "end": c_end,
                        "speaker": beat["speaker"],
                        "text": text_str,
                    }
                )
                cur_words = []
                cur_len = 0

            for w in wt:
                wtxt = str(w["word"])
                projected = cur_len + (1 if cur_words else 0) + len(wtxt)
                if cur_words and projected > max_chars:
                    _flush()
                cur_words.append(w)
                cur_len += (1 if len(cur_words) > 1 else 0) + len(wtxt)
                # Natural phrase break on sentence endings if cue already substantial
                if cur_len >= 34 and wtxt.endswith((".", "?", "!")):
                    _flush()
            _flush()

    # Enforce strict monotonic non-overlapping cue boundaries
    for idx in range(len(cues)):
        if idx > 0:
            if cues[idx]["start"] < cues[idx - 1]["end"]:
                cues[idx - 1]["end"] = max(cues[idx - 1]["start"] + 0.08, cues[idx]["start"] - 0.01)
            if cues[idx]["start"] < cues[idx - 1]["start"]:
                cues[idx]["start"] = cues[idx - 1]["end"]
        if cues[idx]["end"] <= cues[idx]["start"]:
            cues[idx]["end"] = cues[idx]["start"] + 0.25

    return cues


def write_vtt_and_srt(cues: list[dict[str, Any]], vtt_path: Path, srt_path: Path) -> None:
    vtt_lines = ["WEBVTT", ""]
    srt_lines: list[str] = []
    for idx, cue in enumerate(cues, start=1):
        vtt_lines.append(f"{idx}")
        vtt_lines.append(f"{_fmt_vtt_ts(cue['start'])} --> {_fmt_vtt_ts(cue['end'])}")
        vtt_lines.append(cue["text"])
        vtt_lines.append("")

        srt_lines.append(f"{idx}")
        srt_lines.append(f"{_fmt_srt_ts(cue['start'])} --> {_fmt_srt_ts(cue['end'])}")
        srt_lines.append(cue["text"])
        srt_lines.append("")

    vtt_path.parent.mkdir(parents=True, exist_ok=True)
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    vtt_path.write_text("\n".join(vtt_lines), encoding="utf-8")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# Main synthesis pipeline
# ---------------------------------------------------------------------------

def collect_all_items(story: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    beats: list[dict[str, Any]] = []
    for act in story.get("acts", []):
        for beat in act.get("beats", []):
            item = dict(beat)
            item["kind"] = "beat"
            item["act_id"] = act["id"]
            beats.append(item)

    detours: list[dict[str, Any]] = []
    for det in story.get("detours", []):
        item = dict(det)
        item["kind"] = "detour"
        detours.append(item)

    reactions: list[dict[str, Any]] = []
    for rx in story.get("calculator_reactions", []):
        item = dict(rx)
        item["kind"] = "calculator_reaction"
        reactions.append(item)

    return beats, detours, reactions


def run_generation(args: argparse.Namespace) -> int:
    script_path = Path(args.script).resolve()
    scenes_dir = Path(args.scenes_dir).resolve()
    if (
        not args.no_compile_scenes
        and scenes_dir.exists()
        and (scenes_dir / "_meta.md").exists()
        and COMPILE_SCENES_SCRIPT.exists()
        and script_path == DEFAULT_SCRIPT_PATH.resolve()
    ):
        cmd = [
            sys.executable,
            str(COMPILE_SCENES_SCRIPT),
            "--scenes-dir",
            str(scenes_dir),
            "--json-path",
            str(script_path),
        ]
        if getattr(args, "strict_scenes", False):
            cmd.append("--strict")
        print(f"[voice-pipeline] Compiling Markdown scenes from {scenes_dir}...", flush=True)
        rc = subprocess.call(cmd)
        if rc != 0:
            print(f"ERROR: compile_scenes.py failed with exit code {rc}", file=sys.stderr)
            return rc

    if not script_path.exists():
        print(f"ERROR: story script not found: {script_path}", file=sys.stderr)
        return 1

    story = json.loads(script_path.read_text(encoding="utf-8"))
    lexicon = build_lexicon(story)
    voices_cfg = story.get("voices", {})
    beats, detours, reactions = collect_all_items(story)
    all_items = beats + detours + reactions

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CLIPS_OUT_DIR.mkdir(parents=True, exist_ok=True)
    SRT_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    synth: KokoroSynthesizer | MacOSSaySynthesizer | None = None
    engine_name = args.engine
    model_id = args.kokoro_model if engine_name == "kokoro" else "macos-say"

    def _get_synth() -> KokoroSynthesizer | MacOSSaySynthesizer:
        nonlocal synth
        if synth is None:
            if engine_name == "kokoro":
                synth = KokoroSynthesizer(model_id=args.kokoro_model)
            else:
                synth = MacOSSaySynthesizer()
        return synth

    t_pipeline_start = time.time()
    clips_manifest: dict[str, dict[str, Any]] = {}
    mastered_wavs: dict[str, Path] = {}

    print(
        f"[voice-pipeline] Processing {len(all_items)} clips "
        f"({len(beats)} beats, {len(detours)} detours, {len(reactions)} calc reactions) "
        f"using engine={engine_name}",
        flush=True,
    )

    for idx, item in enumerate(all_items, start=1):
        cid = item["id"]
        speaker = item.get("speaker", "narrator")
        vcfg = voices_cfg.get(speaker, {"voice": "am_michael", "speed": 1.04})
        voice_name = str(vcfg.get("voice", "am_michael"))
        speed = float(item.get("speed", vcfg.get("speed", 1.04)))
        display_text = str(item["text"]).strip()
        spoken_text = _apply_lexicon_to_text(display_text, lexicon)

        cache_payload = f"{engine_name}|{model_id}|{voice_name}|{speed:.4f}|{spoken_text}"
        cache_key = hashlib.sha256(cache_payload.encode("utf-8")).hexdigest()[:24]
        raw_wav = CACHE_DIR / f"{cache_key}.raw.wav"
        mastered_wav = CACHE_DIR / f"{cache_key}.master48k.wav"
        whisper_json = CACHE_DIR / f"{cache_key}.whisper.json"
        out_m4a = CLIPS_OUT_DIR / f"{cid}.m4a"

        # 1. Synthesize raw audio (cached by sha256)
        if args.force or not raw_wav.exists():
            t0 = time.time()
            s_eng = _get_synth()
            if isinstance(s_eng, KokoroSynthesizer):
                audio, sr = s_eng.synthesize(spoken_text, voice=voice_name, speed=speed)
            else:
                audio, sr = s_eng.synthesize(spoken_text, voice=voice_name, speed=speed, speaker=speaker)
            sf.write(str(raw_wav), audio, sr, subtype="PCM_16")
            gen_note = f"synth {time.time() - t0:.2f}s"
        else:
            gen_note = "cache hit"

        # 2. Master via 2-pass FFmpeg loudnorm (-16 LUFS) -> mastered 48k WAV + 128k AAC .m4a
        if args.force or not mastered_wav.exists() or not out_m4a.exists():
            loud = master_audio_2pass(raw_wav, mastered_wav, out_m4a, apply_voice_eq=True)
        else:
            loud = measure_loudness(out_m4a)

        duration_s = ffprobe_duration(out_m4a)
        mastered_wavs[cid] = mastered_wav

        # 3. Extract Whisper word timestamps (cached) & align to exact display script
        if args.force or not whisper_json.exists():
            whisper_words = whisper_extract_words(mastered_wav, args.whisper_model)
            whisper_json.write_text(json.dumps(whisper_words, indent=2), encoding="utf-8")
        else:
            whisper_words = json.loads(whisper_json.read_text(encoding="utf-8"))

        word_timings = align_script_words_to_whisper(
            display_text=display_text,
            lexicon=lexicon,
            whisper_words=whisper_words,
            duration_s=duration_s,
        )

        # 4. Compute normalized 30 Hz RMS envelope
        rms_envelope = compute_rms_envelope(mastered_wav, fps=RMS_FPS)

        clips_manifest[cid] = {
            "id": cid,
            "kind": item["kind"],
            "act_id": item.get("act_id"),
            "speaker": speaker,
            "voice": voice_name,
            "engine": engine_name,
            "text": display_text,
            "spoken_text": spoken_text,
            "url": f"/audio/clips/{cid}.m4a",
            "file": f"clips/{cid}.m4a",
            "duration_s": round(duration_s, 3),
            "lufs": round(loud["lufs"], 2) if loud.get("lufs") is not None else None,
            "true_peak_dbfs": round(loud["true_peak_dbfs"], 2) if loud.get("true_peak_dbfs") is not None else None,
            "rms_fps": RMS_FPS,
            "rms_envelope": rms_envelope,
            "word_timings": word_timings,
        }

        print(
            f"  [{idx:02d}/{len(all_items):02d}] {cid:<20s} ({speaker:<8s}/{voice_name:<10s}) "
            f"{duration_s:5.2f}s | {loud.get('lufs') or 0:6.2f} LUFS | {len(word_timings):2d} words | {gen_note}",
            flush=True,
        )

    # 5. Stitch main 6-act narration into master_narration.wav with clean pauses
    inter_beat_pause = float(story.get("inter_beat_pause_s", 0.35))
    inter_act_pause = float(story.get("inter_act_pause_s", 0.70))
    intro_pad_s = 0.25
    outro_pad_s = 0.60

    stitched_segments: list[np.ndarray] = [np.zeros(int(round(intro_pad_s * TARGET_SR)), dtype=np.float32)]
    cursor_s = intro_pad_s
    acts_manifest: list[dict[str, Any]] = []

    raw_acts = story.get("acts", [])
    for a_idx, act in enumerate(raw_acts):
        act_id = act["id"]
        act_start_s = cursor_s
        act_beats_summary: list[dict[str, Any]] = []
        act_beat_list = act.get("beats", [])

        for b_idx, beat in enumerate(act_beat_list):
            cid = beat["id"]
            wav_data, sr = sf.read(str(mastered_wavs[cid]), dtype="float32")
            if wav_data.ndim > 1:
                wav_data = np.mean(wav_data, axis=1)
            if sr != TARGET_SR:
                raise RuntimeError(f"Expected {TARGET_SR} Hz mastered wav for {cid}, got {sr}")

            beat_dur_wav = len(wav_data) / float(TARGET_SR)
            beat_start_s = cursor_s
            beat_end_s = cursor_s + beat_dur_wav

            stitched_segments.append(wav_data)
            cursor_s = beat_end_s

            # Update clip manifest with exact main-timeline position
            clips_manifest[cid]["start_s"] = round(beat_start_s, 3)
            clips_manifest[cid]["end_s"] = round(beat_end_s, 3)

            act_beats_summary.append(
                {
                    "id": cid,
                    "speaker": beat.get("speaker", "narrator"),
                    "start_s": round(beat_start_s, 3),
                    "end_s": round(beat_end_s, 3),
                    "duration_s": round(beat_dur_wav, 3),
                    "url": f"/audio/clips/{cid}.m4a",
                    "text": beat["text"],
                }
            )

            # Insert inter-beat pause (not after final beat of act)
            if b_idx < len(act_beat_list) - 1:
                stitched_segments.append(np.zeros(int(round(inter_beat_pause * TARGET_SR)), dtype=np.float32))
                cursor_s += inter_beat_pause

        act_end_s = cursor_s
        acts_manifest.append(
            {
                "id": act_id,
                "title": act.get("title", act_id),
                "subtitle": act.get("subtitle", ""),
                "start_s": round(act_start_s, 3),
                "end_s": round(act_end_s, 3),
                "duration_s": round(act_end_s - act_start_s, 3),
                "beat_ids": [b["id"] for b in act_beat_list],
                "beats": act_beats_summary,
                "hotspots": act.get("hotspots", []),
            }
        )

        # Insert inter-act pause (not after final act)
        if a_idx < len(raw_acts) - 1:
            stitched_segments.append(np.zeros(int(round(inter_act_pause * TARGET_SR)), dtype=np.float32))
            cursor_s += inter_act_pause

    stitched_segments.append(np.zeros(int(round(outro_pad_s * TARGET_SR)), dtype=np.float32))
    cursor_s += outro_pad_s

    timeline_sig_payload = json.dumps(
        {
            "inter_beat_pause": inter_beat_pause,
            "inter_act_pause": inter_act_pause,
            "intro_pad_s": intro_pad_s,
            "outro_pad_s": outro_pad_s,
            "beats": [
                {
                    "id": b["id"],
                    "file": str(mastered_wavs[b["id"]].name),
                }
                for a in raw_acts
                for b in a.get("beats", [])
            ],
        },
        sort_keys=True,
    )
    timeline_sig = hashlib.sha256(timeline_sig_payload.encode("utf-8")).hexdigest()
    master_sig_path = CACHE_DIR / "master_narration.sig"
    prev_sig = master_sig_path.read_text(encoding="utf-8").strip() if master_sig_path.exists() else ""

    if not args.force and MASTER_WAV_PATH.exists() and prev_sig == timeline_sig:
        master_loud = measure_loudness(MASTER_WAV_PATH)
        master_dur = ffprobe_duration(MASTER_WAV_PATH)
    else:
        full_audio = np.concatenate(stitched_segments)
        raw_master_path = CACHE_DIR / "master_narration.raw.wav"
        sf.write(str(raw_master_path), full_audio, TARGET_SR, subtype="PCM_16")
        master_loud = master_audio_2pass(raw_master_path, MASTER_WAV_PATH, dst_m4a=None, apply_voice_eq=False)
        master_dur = ffprobe_duration(MASTER_WAV_PATH)
        master_sig_path.write_text(timeline_sig, encoding="utf-8")

    # 6. Optional subtle procedural ambient synth bed (.m4a, ~1.9 MB)
    if not args.no_ambient and (args.force or not AMBIENT_M4A_PATH.exists() or prev_sig != timeline_sig):
        generate_ambient_bed(master_dur, AMBIENT_M4A_PATH, sr=TARGET_SR)

    # 7. Build detour & calculator summaries
    detours_manifest = [
        {
            "id": d["id"],
            "title": d.get("title", d["id"]),
            "badge": d.get("badge", "Deep Dive"),
            "speaker": d.get("speaker", "engineer"),
            "anchor_node": d.get("anchor_node", "tile_wear_cap"),
            "duration_s": clips_manifest[d["id"]]["duration_s"],
            "url": clips_manifest[d["id"]]["url"],
            "text": d["text"],
        }
        for d in detours
    ]

    reactions_manifest = [
        {
            "id": r["id"],
            "title": r.get("title", r["id"]),
            "speaker": r.get("speaker", "narrator"),
            "threshold": r.get("threshold", {}),
            "duration_s": clips_manifest[r["id"]]["duration_s"],
            "url": clips_manifest[r["id"]]["url"],
            "text": r["text"],
        }
        for r in reactions
    ]

    manifest: dict[str, Any] = {
        "project": story.get("project", "HexCell — Structural Cement Battery Tiles"),
        "version": story.get("version", "1.0.0"),
        "engine": engine_name,
        "model": model_id,
        "aligner": args.whisper_model,
        "sample_rate_hz": TARGET_SR,
        "rms_fps": RMS_FPS,
        "total_duration_s": round(master_dur, 3),
        "master_narration_lufs": round(master_loud["lufs"], 2) if master_loud.get("lufs") is not None else None,
        "master_narration_url": "/audio/master_narration.wav",
        "ambient_bed_url": "/audio/ambient_bed.m4a" if not args.no_ambient else None,
        "captions_vtt_url": "/audio/captions.vtt",
        "voices": voices_cfg,
        "acts": acts_manifest,
        "clips": clips_manifest,
        "detours": detours_manifest,
        "calculator_reactions": reactions_manifest,
    }

    MANIFEST_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_OUT_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Clean out any stale .m4a clips from earlier script versions not present in active script
    active_clip_names = {f"{item['id']}.m4a" for item in all_items}
    stale_removed: list[str] = []
    for existing in sorted(CLIPS_OUT_DIR.glob("*.m4a")):
        if existing.name not in active_clip_names:
            existing.unlink()
            stale_removed.append(existing.name)
    if stale_removed:
        print(f"[voice-pipeline] Removed {len(stale_removed)} stale .m4a clip(s): {stale_removed}", flush=True)

    # 8. Emit captions.vtt & video/captions.srt
    cues = build_caption_cues(manifest)
    write_vtt_and_srt(cues, VTT_OUT_PATH, SRT_OUT_PATH)

    elapsed = time.time() - t_pipeline_start
    print(
        f"\n[voice-pipeline] COMPLETE in {elapsed:.1f}s\n"
        f"  Engine:            {engine_name} ({model_id})\n"
        f"  Main timeline:     {master_dur:.2f}s across {len(acts_manifest)} acts ({len(beats)} beats)\n"
        f"  Master loudness:   {master_loud.get('lufs')} LUFS (TP {master_loud.get('true_peak_dbfs')} dBFS)\n"
        f"  Total clips:       {len(clips_manifest)} (.m4a in {CLIPS_OUT_DIR})\n"
        f"  Caption cues:      {len(cues)} ({VTT_OUT_PATH.name} & video/{SRT_OUT_PATH.name})\n"
        f"  Manifest:          {MANIFEST_OUT_PATH}",
        flush=True,
    )
    return 0


# ---------------------------------------------------------------------------
# Verification Suite (`--verify`)
# ---------------------------------------------------------------------------

def run_verify(
    script_path: Path,
    strict_duration: bool = False,
    no_strict_v4_claims: bool = False,
) -> int:
    print("[voice-pipeline --verify] Auditing generated voice assets...", flush=True)
    errors: list[str] = []

    if not script_path.exists():
        print(f"FAIL: Missing story script {script_path}")
        return 1
    if not MANIFEST_OUT_PATH.exists():
        print(f"FAIL: Missing manifest {MANIFEST_OUT_PATH}")
        return 1

    story = json.loads(script_path.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST_OUT_PATH.read_text(encoding="utf-8"))
    beats, detours, reactions = collect_all_items(story)
    all_items = beats + detours + reactions

    clips_map = manifest.get("clips", {})
    lufs_vals: list[float] = []
    dur_vals: list[float] = []
    total_words = 0
    total_triggers = 0
    matched_triggers = 0

    for item in all_items:
        cid = item["id"]
        m4a = CLIPS_OUT_DIR / f"{cid}.m4a"
        if not m4a.exists():
            errors.append(f"{cid}: missing {m4a}")
            continue

        dur = ffprobe_duration(m4a)
        dur_vals.append(dur)
        if dur <= 0.8:
            errors.append(f"{cid}: duration {dur:.2f}s <= 0.8s")

        loud = measure_loudness(m4a)
        lufs = loud.get("lufs")
        mean_db = loud.get("mean_volume_db")
        if mean_db is None or mean_db <= -35.0:
            errors.append(f"{cid}: silent/too quiet (mean_volume={mean_db} dB)")
        if lufs is None:
            errors.append(f"{cid}: unmeasurable LUFS")
        else:
            lufs_vals.append(lufs)
            if not (-18.0 <= lufs <= -14.0):
                errors.append(f"{cid}: loudness {lufs:.2f} LUFS outside [-18.0, -14.0]")

        centry = clips_map.get(cid)
        if not isinstance(centry, dict):
            errors.append(f"{cid}: missing from audio_manifest.json['clips']")
            continue

        mdur = centry.get("duration_s", 0.0)
        if abs(float(mdur) - dur) > 0.25:
            errors.append(f"{cid}: manifest duration {mdur:.2f}s != m4a {dur:.2f}s")

        wt = centry.get("word_timings", [])
        if not isinstance(wt, list) or len(wt) == 0:
            errors.append(f"{cid}: empty word_timings")
        else:
            total_words += len(wt)
            prev_s = -1.0
            for i, w in enumerate(wt):
                s = float(w["start"])
                e = float(w["end"])
                if s < 0.0 or e < s or s < prev_s - 1e-6 or e > dur + 0.5:
                    errors.append(f"{cid}: invalid/non-monotonic word_timings[{i}]={w}")
                    break
                prev_s = s

            cleaned = {_clean_alnum(str(w["word"])) for w in wt}
            for trig in item.get("word_triggers", []):
                total_triggers += 1
                tw = _clean_alnum(str(trig.get("word", "")))
                if tw in cleaned or any(tw in cw or cw in tw for cw in cleaned if cw):
                    matched_triggers += 1
                else:
                    errors.append(f"{cid}: word_trigger '{trig.get('word')}' not found in word_timings")

        rms = centry.get("rms_envelope", [])
        if not isinstance(rms, list) or len(rms) < 5 or max(rms) <= 0.0 or (max(rms) - min(rms)) < 1e-4:
            errors.append(f"{cid}: invalid/flat rms_envelope")

    # Master narration check
    if not MASTER_WAV_PATH.exists():
        errors.append(f"Missing {MASTER_WAV_PATH}")
        master_dur = 0.0
        master_lufs = None
    else:
        master_dur = ffprobe_duration(MASTER_WAV_PATH)
        mloud = measure_loudness(MASTER_WAV_PATH)
        master_lufs = mloud.get("lufs")
        if master_lufs is None or not (-18.0 <= master_lufs <= -14.0):
            errors.append(f"master_narration.wav loudness {master_lufs} LUFS outside [-18.0, -14.0]")
        if strict_duration:
            if not (170.0 <= master_dur <= 220.0):
                errors.append(
                    f"master_narration.wav duration {master_dur:.2f}s outside target 185-205s window (tolerance 170-220s)"
                )
        elif not (30.0 <= master_dur <= 600.0):
            errors.append(
                f"master_narration.wav duration {master_dur:.2f}s outside relaxed 30-600s window"
            )

    # Forbidden floor label & V3-error checks (must use Basement / Ground Floor / Second Floor only)
    if not no_strict_v4_claims:
        forbidden_patterns: list[tuple[str, re.Pattern[str]]] = [
            ("Level -1/0/+1", re.compile(r"\blevel\s*(?:-1|0|\+1)\b", re.IGNORECASE)),
            ("First Floor", re.compile(r"\bfirst\s+floor\b", re.IGNORECASE)),
            ("98 W standby", re.compile(r"\b98\s*(?:w|watts?)\b", re.IGNORECASE)),
            ("8.4 kW roof PV", re.compile(r"\b8\.4\s*(?:kw|kilowatts?)\b", re.IGNORECASE)),
            ("2.5 kW roof wind", re.compile(r"\b2\.5\s*(?:kw|kilowatts?)\b", re.IGNORECASE)),
            ("1,800/1,920 semi", re.compile(r"\b1,?800\b|\b1,?920\b|\beighteen\s+hundred\b", re.IGNORECASE)),
            ("135 F DHW", re.compile(r"\b135\s*(?:°\s*f|degrees\s*f)", re.IGNORECASE)),
        ]
        for item in all_items:
            for field in ("title", "text"):
                val = item.get(field, "")
                if not isinstance(val, str):
                    continue
                for label, pat in forbidden_patterns:
                    if pat.search(val):
                        errors.append(f"{item['id']}.{field}: contains forbidden V3 pattern '{label}'")
        for act in story.get("acts", []):
            for field in ("title", "subtitle"):
                val = act.get(field, "")
                if not isinstance(val, str):
                    continue
                for label, pat in forbidden_patterns:
                    if pat.search(val):
                        errors.append(f"{act['id']}.{field}: contains forbidden V3 pattern '{label}'")

    # Verify zero stale unused .m4a clips remain in CLIPS_OUT_DIR
    expected_m4a = {f"{item['id']}.m4a" for item in all_items}
    actual_m4a = {p.name for p in CLIPS_OUT_DIR.glob("*.m4a")}
    stale_m4a = sorted(actual_m4a - expected_m4a)
    if stale_m4a:
        errors.append(f"Stale unused .m4a clips found in {CLIPS_OUT_DIR}: {stale_m4a}")

    # Captions check
    for cap_path, label in [(VTT_OUT_PATH, "captions.vtt"), (SRT_OUT_PATH, "video/captions.srt")]:
        if not cap_path.exists() or cap_path.stat().st_size < 200:
            errors.append(f"Missing or empty {label} ({cap_path})")

    print(
        f"\n================ VOICE PIPELINE VERIFICATION ================\n"
        f"  Engine:           {manifest.get('engine')} ({manifest.get('model')})\n"
        f"  Clips verified:   {len(dur_vals)}/{len(all_items)} "
        f"(dur {min(dur_vals) if dur_vals else 0:.2f}s–{max(dur_vals) if dur_vals else 0:.2f}s)\n"
        f"  Clip LUFS range:  {min(lufs_vals) if lufs_vals else 0:.2f} to {max(lufs_vals) if lufs_vals else 0:.2f} LUFS\n"
        f"  Master narration: {master_dur:.2f}s | {master_lufs} LUFS\n"
        f"  Aligned words:    {total_words} (word_triggers matched: {matched_triggers}/{total_triggers})\n"
        f"  Acts in manifest: {len(manifest.get('acts', []))}\n"
        f"  Detours:          {len(manifest.get('detours', []))}\n"
        f"  Calc reactions:   {len(manifest.get('calculator_reactions', []))}\n"
        f"  Errors:           {len(errors)}\n"
        f"=============================================================",
        flush=True,
    )

    if errors:
        for err in errors:
            print(f"  [ERROR] {err}", file=sys.stderr)
        return 1

    print("PASS: All local AI voice assets, loudness, word timings, envelopes, and captions verified!")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="HexCell Local AI Voice & Timing Pipeline")
    parser.add_argument("--script", type=str, default=str(DEFAULT_SCRIPT_PATH), help="Path to story_script.json")
    parser.add_argument("--scenes-dir", type=str, default=str(DEFAULT_SCENES_DIR), help="Path to root scenes/ Markdown directory")
    parser.add_argument("--no-compile-scenes", action="store_true", help="Skip auto-compiling scenes/ before voice generation")
    parser.add_argument("--strict-scenes", action="store_true", help="Fail non-zero if compile_scenes detects stale cues")
    parser.add_argument("--strict-duration", action="store_true", help="Enforce strict 170-220s master duration window in --verify")
    parser.add_argument("--no-strict-v4-claims", action="store_true", help="Skip forbidden V3 claim checks in --verify")
    parser.add_argument(
        "--engine",
        choices=["kokoro", "macos-say"],
        default="kokoro",
        help="TTS engine (default: kokoro via mlx-audio)",
    )
    parser.add_argument("--kokoro-model", type=str, default=DEFAULT_KOKORO_MODEL)
    parser.add_argument("--whisper-model", type=str, default=DEFAULT_WHISPER_MODEL)
    parser.add_argument("--force", action="store_true", help="Ignore .voice_cache and regenerate all clips")
    parser.add_argument("--no-ambient", action="store_true", help="Skip generating subtle ambient_bed.wav")
    parser.add_argument("--verify", action="store_true", help="Verify generated audio, timings, and captions only")
    args = parser.parse_args()

    if args.verify:
        return run_verify(
            Path(args.script).resolve(),
            strict_duration=args.strict_duration,
            no_strict_v4_claims=args.no_strict_v4_claims,
        )
    return run_generation(args)


if __name__ == "__main__":
    raise SystemExit(main())
