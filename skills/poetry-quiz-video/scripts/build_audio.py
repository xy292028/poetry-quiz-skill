# -*- coding: utf-8 -*-
"""Build the final audio track: voice + countdown SFX + fixed BGM.

Rules:
- Every voice stem is normalized to about -13 LUFS.
- The BGM is always the configured track. If it is shorter than the video it is
  looped; if it is longer it is trimmed. The result is normalized to -16 LUFS
  (the "+7 dB" version relative to the original -22 LUFS mix; +3 dB over the
  previous -19 LUFS mix).
- The BGM is ducked under the voice, faded in/out, and the final mix is limited.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import wave

import numpy as np

from quiz_common import (
    build_timeline,
    ensure_project_dirs,
    find_ffmpeg,
    find_ffprobe,
    load_config,
    load_questions,
    media_duration,
    print_timeline,
    resolve_asset,
    timeline_total,
    wav_duration,
    write_timeline,
)

SR = 48000


def readw(path: str) -> np.ndarray:
    with wave.open(path, "rb") as f:
        channels = f.getnchannels()
        width = f.getsampwidth()
        raw = f.readframes(f.getnframes())
    if width == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif width == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV sample width {width}: {path}")
    if channels == 2:
        data = data.reshape(-1, 2)
    return data


def place(buf: np.ndarray, x: np.ndarray, at: float, gain: float = 1.0) -> None:
    i = int(round(at * SR))
    if i >= len(buf) or i < 0:
        return
    n = min(len(x), len(buf) - i)
    if n > 0:
        buf[i : i + n] += x[:n] * gain


def smooth(x: np.ndarray, win: int) -> np.ndarray:
    win = max(1, int(win))
    pad = win // 2
    xp = np.pad(x, (pad, pad), mode="edge")
    c = np.cumsum(np.concatenate([[0.0], xp]))
    y = (c[win:] - c[:-win]) / win
    return y[: len(y)]


def measure_loudnorm(ffmpeg: str, path: str, target_i: float, target_tp: float, target_lra: float) -> dict:
    p = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-i",
            path,
            "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
    )
    blocks = re.findall(r"\{[\s\S]*?\}", p.stderr)
    if not blocks:
        raise RuntimeError(f"Could not measure loudness for {path}:\n{p.stderr[-2000:]}")
    return json.loads(blocks[-1])


def normalize_stem(ffmpeg: str, src: str, dst: str, cfg: dict) -> None:
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            src,
            "-af",
            f"loudnorm=I={cfg['voice_lufs']}:TP={cfg['voice_tp']}:LRA=7",
            "-ar",
            str(SR),
            "-ac",
            "1",
            dst,
        ],
        check=True,
    )


def build_bgm(ffmpeg: str, bgm_src: str, total: float, work: str, cfg: dict) -> tuple[str, dict]:
    fit = os.path.join(work, "bgm_fit.wav")
    # -stream_loop -1 handles short tracks; -t handles long tracks.
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-stream_loop",
            "-1",
            "-i",
            bgm_src,
            "-t",
            f"{total:.3f}",
            "-ar",
            str(SR),
            "-ac",
            "2",
            fit,
        ],
        check=True,
    )
    measured = measure_loudnorm(ffmpeg, fit, cfg["bgm_lufs"], cfg["bgm_tp"], cfg["bgm_lra"])
    print(
        "BGM measured:",
        measured.get("input_i"),
        "LUFS, TP",
        measured.get("input_tp"),
        "dBTP, LRA",
        measured.get("input_lra"),
    )
    norm = os.path.join(work, "bgm_fit_norm.wav")
    af = (
        f"loudnorm=I={cfg['bgm_lufs']}:TP={cfg['bgm_tp']}:LRA={cfg['bgm_lra']}"
        f":measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
    )
    subprocess.run(
        [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", fit, "-af", af, "-ar", str(SR), norm],
        check=True,
    )
    return norm, measured


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the quiz audio track.")
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    project = os.path.abspath(args.project)
    cfg = load_config(project)
    questions = load_questions(project)
    dirs = ensure_project_dirs(project)
    ffmpeg = find_ffmpeg(cfg)

    durations = {}
    for q in questions:
        n = int(q["n"])
        durations[n] = {}
        for suffix in ("q", "a1", "a2"):
            wav = os.path.join(dirs["wav"], f"q{n}_{suffix}.wav")
            if not os.path.exists(wav):
                raise FileNotFoundError(f"Missing {wav}. Run generate_tts.py first.")
            durations[n][suffix] = wav_duration(wav)

    timeline = build_timeline(questions, durations, cfg)
    total = timeline_total(timeline, cfg)
    write_timeline(project, timeline)
    print_timeline(timeline, total)

    # 1) normalize every voice stem
    for q in questions:
        n = int(q["n"])
        for suffix in ("q", "a1", "a2"):
            src = os.path.join(dirs["wav"], f"q{n}_{suffix}.wav")
            dst = os.path.join(dirs["wav_norm"], f"q{n}_{suffix}.wav")
            normalize_stem(ffmpeg, src, dst, cfg)
    print("voice stems normalized to", cfg["voice_lufs"], "LUFS")

    # 2) fit and normalize BGM
    bgm_src = resolve_asset(project, cfg["bgm_path"])
    if not os.path.exists(bgm_src):
        raise FileNotFoundError(
            f"BGM not found: {bgm_src}\n"
            "Set config.json -> bgm_path to the fixed background music file. "
            "Do not replace it with another track unless the user asks."
        )
    print("BGM source:", bgm_src)
    print("BGM source duration:", round(media_duration(find_ffprobe(cfg), bgm_src), 3), "s")
    bgm_norm, bgm_measured = build_bgm(ffmpeg, bgm_src, total, dirs["work"], cfg)
    bgm = readw(bgm_norm)
    if bgm.ndim == 1:
        bgm = np.stack([bgm, bgm], axis=1)

    n_samples = int(round(total * SR))
    if len(bgm) < n_samples:
        bgm = np.tile(bgm, (int(np.ceil(n_samples / len(bgm))), 1))
    bgm = bgm[:n_samples].copy()

    # fades
    fade_in = min(int(float(cfg["bgm_fade_in"]) * SR), len(bgm))
    if fade_in > 1:
        bgm[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    fade_out = min(int(float(cfg["bgm_fade_out"]) * SR), len(bgm))
    if fade_out > 1:
        bgm[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)[:, None]

    # 3) place voice and SFX
    voice_raw = np.zeros(n_samples, dtype=np.float32)
    for it in timeline:
        n = int(it["q"]["n"])
        place(voice_raw, readw(os.path.join(dirs["wav_norm"], f"q{n}_q.wav")), it["qa"])
        place(voice_raw, readw(os.path.join(dirs["wav_norm"], f"q{n}_a1.wav")), it["a1"])
        place(voice_raw, readw(os.path.join(dirs["wav_norm"], f"q{n}_a2.wav")), it["a2"])
    voice_gain_db = float(cfg.get("voice_gain_db", 0.0))
    voice_gain = 10.0 ** (voice_gain_db / 20.0)
    voice = (voice_raw * voice_gain).astype(np.float32)
    print(f"voice bus gain: {voice_gain_db:+.1f} dB ({voice_gain:.3f}x)")

    tick = readw(resolve_asset(project, cfg.get("tick_path", "assets/sfx/tick.wav")))
    ding = readw(resolve_asset(project, cfg.get("ding_path", "assets/sfx/ding.wav")))
    if tick.ndim == 2:
        tick = tick.mean(axis=1)
    if ding.ndim == 2:
        ding = ding.mean(axis=1)
    sfx = np.zeros(n_samples, dtype=np.float32)
    for it in timeline:
        for k in range(3):
            place(sfx, tick, it["cs"] + k, 0.30)
        place(sfx, ding, it["ce"], 0.38)

    # 4) duck BGM under voice and mix
    env = smooth(np.abs(voice_raw), int(0.06 * SR))
    env = np.clip(env / 0.35, 0.0, 1.0)
    env = smooth(env, int(0.30 * SR))
    duck = 1.0 - float(cfg["bgm_duck"]) * np.clip(env, 0.0, 1.0)
    bgm *= duck[: len(bgm), None]

    left = voice + sfx * float(cfg["sfx_gain"]) + bgm[:, 0]
    right = voice + sfx * float(cfg["sfx_gain"]) + bgm[:, 1]
    stereo = np.stack([left, right], axis=1).astype(np.float32)
    peak = float(np.max(np.abs(stereo))) if stereo.size else 0.0
    print(f"mix peak before limiter: {peak:.4f}")

    raw = os.path.join(dirs["work"], "mix.f32")
    stereo.tofile(raw)
    out = os.path.join(dirs["work"], "audio.wav")
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "f32le",
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-i",
            raw,
            "-af",
            f"alimiter=limit={cfg['limiter']}:level=false",
            "-ar",
            str(SR),
            out,
        ],
        check=True,
    )

    final_measured = measure_loudnorm(ffmpeg, out, -14, -1, 11)
    print(
        "final audio:",
        final_measured.get("input_i"),
        "LUFS, TP",
        final_measured.get("input_tp"),
        "dBTP, duration",
        round(total, 3),
        "s",
    )
    meta = {
        "total_seconds": round(total, 3),
        "voice_lufs": cfg["voice_lufs"],
        "voice_gain_db": voice_gain_db,
        "bgm_lufs_target": cfg["bgm_lufs"],
        "bgm_measured": bgm_measured,
        "final_lufs": final_measured.get("input_i"),
        "final_tp": final_measured.get("input_tp"),
        "peak_before_limiter": round(peak, 4),
        "bgm_source": bgm_src,
        "bgm_source_duration": round(media_duration(find_ffprobe(cfg), bgm_src), 3),
    }
    with open(os.path.join(dirs["work"], "audio_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print("saved", out)


if __name__ == "__main__":
    main()
