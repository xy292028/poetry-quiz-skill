# -*- coding: utf-8 -*-
"""Generate Edge TTS stems for every question.

Outputs:
  work/tts/qN_q.mp3, qN_a1.mp3, qN_a2.mp3
  work/wav/qN_q.wav, qN_a1.wav, qN_a2.wav  (48 kHz mono)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time

from quiz_common import (
    ensure_project_dirs,
    find_ffmpeg,
    load_config,
    load_questions,
    resolve_asset,
)

try:
    import edge_tts
except ImportError:
    print("Missing edge-tts. Install with: pip install edge-tts", file=sys.stderr)
    raise

# 可选：Qwen3-TTS 声音克隆引擎（tts_engine = "qwen_clone"）。默认用免费的 edge-tts，无需配置。
# 这几个路径全部由你自己的 config.json 提供，这里一律留空。
QWEN_DEFAULTS = {
    "qwen_python": "",
    "qwen_clone_script": "",
    "qwen_model_dir": "",
    "qwen_ref_audio": "",
}


def run_clone(project_dir: str, cfg, dirs) -> None:
    """用 Qwen3-TTS Base 克隆音色生成全部 q/a1/a2 片段（子进程走独立 venv）。"""
    py = str(cfg.get("qwen_python") or QWEN_DEFAULTS["qwen_python"] or "")
    script = str(cfg.get("qwen_clone_script") or QWEN_DEFAULTS["qwen_clone_script"] or "")
    model = str(cfg.get("qwen_model_dir") or QWEN_DEFAULTS["qwen_model_dir"] or "")
    ref = str(cfg.get("qwen_ref_audio") or QWEN_DEFAULTS["qwen_ref_audio"] or "")
    for label, key, path in (("python", "qwen_python", py), ("script", "qwen_clone_script", script),
                             ("model", "qwen_model_dir", model), ("ref", "qwen_ref_audio", ref)):
        if not path or not os.path.exists(path):
            raise SystemExit(
                f"克隆 TTS 缺少 {key}：{path or '（未配置）'}。"
                "请在 config.json 填写 qwen_python / qwen_clone_script / qwen_model_dir / qwen_ref_audio，"
                "或把 tts_engine 改回 edge 使用免费的 Edge TTS。"
            )
    cmd = [
        py, script,
        "--project", project_dir,
        "--ref", ref,
        "--outdir", dirs["wav"],
        "--model-dir", model,
        "--no-preview",
    ]
    print("clone TTS:", " ".join(cmd))
    subprocess.run(cmd, check=True)


def build_segments(q, cfg):
    q_text = cfg.get(
        "tts_question_template",
        "第{n}题，请问，{first}的下一句是？",
    ).format(n=q["n"], first=q["first"])
    a1_text = cfg.get(
        "tts_answer_template",
        "正确答案{letter}。",
    ).format(letter=q["letter"])
    return [("q", q_text), ("a1", a1_text), ("a2", q["full"])]


async def synth_one(text: str, out_mp3: str, cfg) -> None:
    last_error = None
    for attempt in range(1, int(cfg["tts_retries"]) + 1):
        try:
            communicate = edge_tts.Communicate(
                text,
                cfg["voice"],
                rate=cfg["rate"],
                volume=cfg["volume"],
                pitch=cfg["pitch"],
            )
            await communicate.save(out_mp3)
            if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000:
                return
            raise RuntimeError(f"TTS output too small: {out_mp3}")
        except Exception as exc:  # network/rate-limit errors are common
            last_error = exc
            wait = float(cfg["tts_retry_delay"]) * attempt
            print(f"  retry {attempt}/{cfg['tts_retries']} in {wait:.1f}s: {exc}", file=sys.stderr)
            await asyncio.sleep(wait)
    raise RuntimeError(f"Edge TTS failed after {cfg['tts_retries']} attempts: {last_error}")


async def generate(project_dir: str, force: bool = False) -> None:
    cfg = load_config(project_dir)
    questions = load_questions(project_dir)
    dirs = ensure_project_dirs(project_dir)
    ffmpeg = find_ffmpeg(cfg)

    engine = str(cfg.get("tts_engine", "edge")).lower()
    if engine in ("qwen_clone", "qwen", "clone"):
        run_clone(project_dir, cfg, dirs)
        print("Clone TTS done.")
        return

    manifest_path = os.path.join(project_dir, "work", "tts_manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except (OSError, ValueError):
            manifest = {}

    for q in questions:
        n = int(q["n"])
        for suffix, text in build_segments(q, cfg):
            key = f"q{n}_{suffix}"
            mp3 = os.path.join(dirs["tts"], f"{key}.mp3")
            wav = os.path.join(dirs["wav"], f"{key}.wav")
            cached = (
                manifest.get(key) == text
                and os.path.exists(mp3)
                and os.path.getsize(mp3) > 1000
                and os.path.exists(wav)
                and os.path.getsize(wav) > 1000
            )
            if not force and cached:
                print(f"Q{n} {suffix}: skip (unchanged)")
                continue
            print(f"Q{n} {suffix}: {text}")
            await synth_one(text, mp3, cfg)
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", mp3, "-ar", "48000", "-ac", "1", wav],
                check=True,
            )
            manifest[key] = text
            time.sleep(0.25)

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    print("TTS done.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Edge TTS stems for the poetry quiz.")
    parser.add_argument("--project", required=True, help="Project directory containing config.json and questions.json")
    parser.add_argument("--force", action="store_true", help="Regenerate existing clips")
    args = parser.parse_args()
    asyncio.run(generate(os.path.abspath(args.project), args.force))


if __name__ == "__main__":
    main()
