# -*- coding: utf-8 -*-
"""Shared helpers for the poetry quiz video skill."""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import wave
from typing import Any, Dict, List, Tuple

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAULT_CONFIG: Dict[str, Any] = {
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "crf": 18,
    "preset": "medium",
    "countdown_seconds": 3.0,
    "lead_in": 0.35,
    "intro_advance_seconds": 0.6,
    "question_offset": 0.40,
    "question_tail": 0.30,
    "answer_offset": 0.18,
    "answer_gap": 0.15,
    "question_end_pause": 1.25,
    "tail": 1.20,
    "voice": "zh-CN-XiaoxiaoNeural",
    "rate": "+2%",
    "volume": "+0%",
    "pitch": "+0Hz",
    "tts_retries": 4,
    "tts_retry_delay": 2.0,
    "voice_lufs": -13.0,
    "voice_tp": -1.0,
    "voice_gain_db": 13.0,
    "bgm_path": "",  # 必填：你自己的 BGM mp3（绝对路径，或相对项目目录的路径）
    "bgm_lufs": -16.0,
    "bgm_tp": -2.0,
    "bgm_lra": 7.0,
    "bgm_fade_in": 0.8,
    "bgm_fade_out": 2.5,
    "bgm_duck": 0.45,
    "sfx_gain": 0.80,
    "limiter": 0.85,
    "font_path": "assets/fonts/NotoSansSC-Bold.ttf",
    "background": {
        "path": "assets/backgrounds/newyear_study_16x9.png",
        "brightness": 0.78,
        "contrast": 1.05,
        "color": 1.06,
        "red_gain": 1.04,
        "blue_gain": 0.95,
        "text_panel_opacity": 0.52,
        "answer_panel_opacity": 0.70,
        "top_gradient_opacity": 0.30,
        "bottom_gradient_opacity": 0.55,
    },
    "title_template": "第{n}题",
    "question_template": "请问“{first}”的下一句是？",
    "answer_label_template": "正确答案{letter}",
    "colors": {
        "gold": "#FFC400",
        "white": "#FFFFFF",
        "red": "#D40000",
        "black": "#000000",
        "check_green": "#00E214",
    },
    "ffmpeg": "",
    "ffprobe": "",
}


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(project_dir: str) -> Dict[str, Any]:
    path = os.path.join(project_dir, "config.json")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing config.json in {project_dir}. Copy assets/examples/config.example.json first."
        )
    with open(path, "r", encoding="utf-8") as f:
        user = json.load(f)
    cfg = deep_merge(DEFAULT_CONFIG, user)
    cfg["_project_dir"] = os.path.abspath(project_dir)
    cfg["_skill_root"] = SKILL_ROOT
    return cfg


def resolve_path(project_dir: str, value: str, prefer_skill: bool = False) -> str:
    """Resolve project-relative paths, then skill-relative asset paths."""
    if not value:
        return ""
    value = os.path.expandvars(os.path.expanduser(str(value)))
    if os.path.isabs(value):
        return os.path.normpath(value)
    candidates = []
    if prefer_skill:
        candidates += [os.path.join(SKILL_ROOT, value), os.path.join(project_dir, value)]
    else:
        candidates += [os.path.join(project_dir, value), os.path.join(SKILL_ROOT, value)]
    for path in candidates:
        if os.path.exists(path):
            return os.path.normpath(path)
    return os.path.normpath(candidates[0])


def resolve_asset(project_dir: str, value: str) -> str:
    return resolve_path(project_dir, value, prefer_skill=True)


def load_questions(project_dir: str) -> List[Dict[str, Any]]:
    path = os.path.join(project_dir, "questions.json")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing questions.json in {project_dir}. Copy assets/examples/questions.example.json first."
        )
    with open(path, "r", encoding="utf-8") as f:
        questions = json.load(f)
    if not isinstance(questions, list) or not questions:
        raise ValueError("questions.json must be a non-empty JSON array.")
    if len(questions) > 20:
        raise ValueError("questions.json supports at most 20 questions per video.")
    seen_first = set()
    prev_difficulty = 0
    for idx, q in enumerate(questions, 1):
        for key in ("n", "first", "ans", "letter", "full", "opts"):
            if key not in q:
                raise ValueError(f"Question {idx} is missing field: {key}")
        if int(q["n"]) != idx:
            raise ValueError(f"Question {idx} has n={q['n']}; n must run 1..{len(questions)} in order.")
        if "difficulty" in q:
            try:
                difficulty = int(q["difficulty"])
            except (TypeError, ValueError):
                raise ValueError(f"Question {idx} difficulty must be 1, 2 or 3.")
            if difficulty not in (1, 2, 3):
                raise ValueError(f"Question {idx} difficulty must be 1, 2 or 3.")
            if idx > 1 and difficulty < prev_difficulty:
                raise ValueError(
                    f"Question {idx} difficulty {difficulty} breaks the easy-to-hard order "
                    f"(previous was {prev_difficulty})."
                )
            if idx == 1 and difficulty > 1:
                print("[warn] Question 1 is not difficulty 1; the first question should be starter-level.", file=sys.stderr)
            prev_difficulty = difficulty
        if q["letter"] not in "ABCD":
            raise ValueError(f"Question {idx} letter must be A/B/C/D.")
        opts = q["opts"]
        if not isinstance(opts, list) or len(opts) != 4:
            raise ValueError(f"Question {idx} must have exactly 4 options.")
        if len(set(opts)) != 4:
            raise ValueError(f"Question {idx} options must be unique.")
        if q["ans"] not in opts:
            raise ValueError(f"Question {idx} ans must be one of opts.")
        if opts["ABCD".index(q["letter"])] != q["ans"]:
            raise ValueError(f"Question {idx} letter does not point at ans.")
        if not str(q["full"]).strip():
            raise ValueError(f"Question {idx} full text is empty.")
        if q["first"] in seen_first:
            raise ValueError(f"Duplicate first line: {q['first']}")
        seen_first.add(q["first"])
    if len(questions) != 10:
        print(f"[warn] {len(questions)} questions; the reference format uses 10.", file=sys.stderr)
    return questions


def find_ffmpeg(cfg: Dict[str, Any]) -> str:
    candidates = [
        cfg.get("ffmpeg", ""),
        shutil.which("ffmpeg") or "",
        r"C:\ffmpeg\bin\ffmpeg.exe",
        "/usr/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/opt/homebrew/bin/ffmpeg",
    ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    raise FileNotFoundError("ffmpeg not found. Set config.ffmpeg to the ffmpeg executable.")


def find_ffprobe(cfg: Dict[str, Any]) -> str:
    candidates = [
        cfg.get("ffprobe", ""),
        shutil.which("ffprobe") or "",
        os.path.join(os.path.dirname(find_ffmpeg(cfg)), "ffprobe.exe"),
        os.path.join(os.path.dirname(find_ffmpeg(cfg)), "ffprobe"),
    ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    raise FileNotFoundError("ffprobe not found. Set config.ffprobe to the ffprobe executable.")


def wav_duration(path: str) -> float:
    with wave.open(path, "rb") as f:
        return f.getnframes() / float(f.getframerate())


def media_duration(ffprobe: str, path: str) -> float:
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
        text=True,
    ).strip()
    return float(out)


def build_timeline(questions: List[Dict[str, Any]], durations: Dict[int, Dict[str, float]], cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    timeline: List[Dict[str, Any]] = []
    t = float(cfg["lead_in"]) - float(cfg.get("intro_advance_seconds", 0.0))
    for q in questions:
        n = int(q["n"])
        d = durations[n]
        s = t
        qa = s + float(cfg["question_offset"])
        cs = qa + d["q"] + float(cfg["question_tail"])
        ce = cs + float(cfg["countdown_seconds"])
        a1 = ce + float(cfg["answer_offset"])
        a2 = a1 + d["a1"] + float(cfg["answer_gap"])
        e = a2 + d["a2"] + float(cfg["question_end_pause"])
        timeline.append(
            {
                "q": q,
                "s": round(s, 6),
                "qa": round(qa, 6),
                "cs": round(cs, 6),
                "ce": round(ce, 6),
                "a1": round(a1, 6),
                "a2": round(a2, 6),
                "e": round(e, 6),
                "dq": round(d["q"], 6),
                "d1": round(d["a1"], 6),
                "d2": round(d["a2"], 6),
            }
        )
        t = e
    return timeline


def timeline_total(timeline: List[Dict[str, Any]], cfg: Dict[str, Any]) -> float:
    return float(timeline[-1]["e"]) + float(cfg["tail"])


def write_timeline(project_dir: str, timeline: List[Dict[str, Any]]) -> str:
    work = os.path.join(project_dir, "work")
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "timeline.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=1)
    return path


def read_timeline(project_dir: str) -> List[Dict[str, Any]]:
    path = os.path.join(project_dir, "work", "timeline.json")
    if not os.path.exists(path):
        raise FileNotFoundError("work/timeline.json not found. Run build_audio.py first.")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def hex_rgba(value: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(c * 2 for c in value)
    if len(value) != 6:
        raise ValueError(f"Invalid color: {value}")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)


def fmt_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m}:{s:05.2f}"


def ensure_project_dirs(project_dir: str) -> Dict[str, str]:
    dirs = {
        "work": os.path.join(project_dir, "work"),
        "tts": os.path.join(project_dir, "work", "tts"),
        "wav": os.path.join(project_dir, "work", "wav"),
        "wav_norm": os.path.join(project_dir, "work", "wav_norm"),
        "output": os.path.join(project_dir, "output"),
    }
    for path in dirs.values():
        os.makedirs(path, exist_ok=True)
    return dirs


def print_timeline(timeline: List[Dict[str, Any]], total: float) -> None:
    print(f"timeline: {len(timeline)} questions, total {total:.3f}s ({fmt_time(total)})")
    for it in timeline:
        q = it["q"]
        print(
            f"  Q{q['n']:>2}: {it['s']:7.2f}-{it['e']:7.2f}s  "
            f"question {it['qa']:.2f}  countdown {it['cs']:.2f}-{it['ce']:.2f}  "
            f"answer {it['a1']:.2f}/{it['a2']:.2f}"
        )
