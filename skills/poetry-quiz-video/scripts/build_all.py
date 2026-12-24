# -*- coding: utf-8 -*-
"""One-command pipeline: TTS -> audio -> video -> mux -> verification."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

from quiz_common import (
    ensure_project_dirs,
    find_ffmpeg,
    find_ffprobe,
    load_config,
    load_questions,
    read_timeline,
)

HERE = os.path.dirname(os.path.abspath(__file__))


def run(script: str, project: str, extra_args: list[str] | None = None) -> None:
    cmd = [sys.executable, os.path.join(HERE, script), "--project", project]
    if extra_args:
        cmd.extend(extra_args)
    print("\n$", " ".join(cmd))
    subprocess.run(cmd, check=True)


def probe(ffprobe: str, path: str) -> dict:
    out = subprocess.check_output(
        [
            ffprobe,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_streams",
            "-show_format",
            path,
        ],
        text=True,
    )
    data = json.loads(out)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), {})
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), {})
    fps = video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"
    num, den = fps.split("/")
    fps_value = float(num) / float(den) if float(den) else 0.0
    return {
        "width": video.get("width"),
        "height": video.get("height"),
        "fps": round(fps_value, 3),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "audio_rate": audio.get("sample_rate"),
        "duration": round(float(data["format"]["duration"]), 3),
        "size_bytes": int(data["format"]["size"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a complete poetry quiz video.")
    parser.add_argument("--project", required=True)
    parser.add_argument("--skip-tts", action="store_true")
    parser.add_argument("--skip-audio", action="store_true")
    parser.add_argument("--skip-video", action="store_true")
    parser.add_argument("--force-tts", action="store_true", help="Regenerate all TTS clips even if cached.")
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    project = os.path.abspath(args.project)
    cfg = load_config(project)
    questions = load_questions(project)
    dirs = ensure_project_dirs(project)
    ffmpeg = find_ffmpeg(cfg)
    ffprobe = find_ffprobe(cfg)
    print(f"project: {project}")
    print(f"questions: {len(questions)}")

    if not args.skip_tts:
        run("generate_tts.py", project, ["--force"] if args.force_tts else None)
    if not args.skip_audio:
        run("build_audio.py", project)
    if not args.skip_video:
        run("render_video.py", project)

    video = os.path.join(dirs["work"], "video_noaudio.mp4")
    audio = os.path.join(dirs["work"], "audio.wav")
    for path in (video, audio):
        if not os.path.exists(path):
            raise FileNotFoundError(f"Missing {path}; cannot mux.")
    output = args.output or os.path.join(dirs["output"], "poetry_quiz.mp4")
    os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)
    print("\nMuxing:", output)
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-loglevel",
            "error",
            "-i",
            video,
            "-i",
            audio,
            "-af",
            "volume=-0.10dB,aresample=192000,alimiter=limit=0.81:level=false,aresample=48000",
            "-c:v",
            "copy",
            "-c:a",
            # aac_mf avoids native AAC true-peak overshoot on the hot mix.
            "aac_mf",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            output,
        ],
        check=True,
    )

    info = probe(ffprobe, output)
    print("final:", json.dumps(info, ensure_ascii=False))

    # Three stills for quick visual QA.
    timeline = read_timeline(project)
    first_ts = max(0.2, float(timeline[0]["qa"]) - 0.2)
    countdown_ts = float(timeline[0]["cs"]) + 1.0
    reveal_ts = float(timeline[0]["a2"]) + 0.5
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{first_ts:.3f}", "-i", output, "-frames:v", "1", os.path.join(dirs["work"], "check_question.png")],
        check=True,
    )
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{countdown_ts:.3f}", "-i", output, "-frames:v", "1", os.path.join(dirs["work"], "check_countdown.png")],
        check=True,
    )
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{reveal_ts:.3f}", "-i", output, "-frames:v", "1", os.path.join(dirs["work"], "check_answer.png")],
        check=True,
    )
    print(
        "check stills:",
        os.path.join(dirs["work"], "check_question.png"),
        os.path.join(dirs["work"], "check_countdown.png"),
        os.path.join(dirs["work"], "check_answer.png"),
    )
    print("done.")


if __name__ == "__main__":
    main()
