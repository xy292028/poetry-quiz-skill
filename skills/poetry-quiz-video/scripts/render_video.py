# -*- coding: utf-8 -*-
"""Render the 16:9 quiz video (no audio).

The layout follows the reference video:
- gold "第X题" at the top
- gold question line
- four white options A-D
- a 3-second circular countdown on the left
- on reveal: correct option turns red with a green check, then the gold
  "正确答案X" label is replaced by the gold full answer
- gold gradient footer with three stars
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from quiz_common import (
    ensure_project_dirs,
    find_ffmpeg,
    hex_rgba,
    load_config,
    load_questions,
    read_timeline,
    resolve_asset,
)

CN = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九", 10: "十"}

CFG = {}
W = H = 0
S = 1.0
FONT_PATH = ""
GOLD = WHITE = RED = BLACK = CHECK = (0, 0, 0, 255)


def px(v: float) -> int:
    return int(round(float(v) * S))


@lru_cache(maxsize=64)
def F(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_PATH, px(size))


def text_w(txt: str, font: ImageFont.FreeTypeFont, stroke: float = 6) -> int:
    b = font.getbbox(txt, stroke_width=px(stroke))
    return b[2] - b[0]


def draw_txt(d, txt, xy, font, anchor, fill, stroke=6, shadow=True):
    if shadow:
        d.text(
            (xy[0], xy[1] + px(3)),
            txt,
            font=font,
            anchor=anchor,
            fill=(0, 0, 0, 95),
            stroke_width=px(stroke + 2),
            stroke_fill=(0, 0, 0, 95),
        )
    d.text(
        xy,
        txt,
        font=font,
        anchor=anchor,
        fill=fill,
        stroke_width=px(stroke),
        stroke_fill=BLACK,
    )


def star(d, cx, cy, r, fill, outline):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.42
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.polygon(pts, fill=fill, outline=outline)


def resolve_font(project: str, cfg: dict) -> str:
    candidates = []
    if cfg.get("font_path"):
        candidates.append(resolve_asset(project, cfg["font_path"]))
    candidates += [
        os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "fonts", "NotoSansSC-Bold.ttf"),
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    raise FileNotFoundError(
        "No usable CJK font found. Put NotoSansSC-Bold.ttf in assets/fonts/ "
        "or set config.json -> font_path."
    )


def process_background(project: str, cfg: dict, work: str) -> Image.Image:
    bg_cfg = cfg["background"]
    path = resolve_asset(project, bg_cfg["path"])
    if not os.path.exists(path):
        raise FileNotFoundError(f"Background not found: {path}")
    bg = Image.open(path).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    bg = ImageEnhance.Brightness(bg).enhance(float(bg_cfg["brightness"]))
    bg = ImageEnhance.Contrast(bg).enhance(float(bg_cfg["contrast"]))
    bg = ImageEnhance.Color(bg).enhance(float(bg_cfg["color"]))
    arr = np.array(bg).astype(np.float32)
    arr[:, :, 0] *= float(bg_cfg["red_gain"])
    arr[:, :, 2] *= float(bg_cfg["blue_gain"])

    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    v = np.clip(1.08 - 0.34 * np.clip(r - 0.32, 0, 1) / 0.68, 0.62, 1.0)
    arr *= v[:, :, None]

    # soft dark panel behind the title/question/options
    mask = np.zeros((H, W), dtype=np.float32)
    mask[px(240) : px(985), px(130) : px(1790)] = 1.0
    mask = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(px(110)))
    m = np.array(mask).astype(np.float32) / 255.0 * float(bg_cfg["text_panel_opacity"])
    arr *= 1 - m[:, :, None]

    # darker ellipse behind the answer line (the open book is very bright there)
    mask2 = Image.new("L", (W, H), 0)
    d2 = ImageDraw.Draw(mask2)
    d2.ellipse([px(440), px(880), px(1480), px(1030)], fill=255)
    mask2 = mask2.filter(ImageFilter.GaussianBlur(px(80)))
    m2 = np.array(mask2).astype(np.float32) / 255.0 * float(bg_cfg["answer_panel_opacity"])
    arr *= 1 - m2[:, :, None]

    top = (np.exp(-((yy / max(1, px(270))) ** 2)))[:, :, None] * float(bg_cfg["top_gradient_opacity"])
    arr *= 1 - top
    bot = (np.clip((yy - px(860)) / max(1, px(220)), 0, 1) ** 1.2)[:, :, None] * float(
        bg_cfg["bottom_gradient_opacity"]
    )
    arr *= 1 - bot

    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    out.save(os.path.join(work, "background_processed.png"))
    return out


def make_footer() -> Image.Image:
    footer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fd = ImageDraw.Draw(footer)
    line_w = max(1, px(3))
    for x in range(px(210), px(821)):
        t = (x - px(210)) / max(1, px(821) - px(210))
        alpha = int(235 * min(1, t * 1.8))
        fd.line([(x, px(1036)), (x, px(1039))], fill=(255, 198, 86, alpha), width=line_w)
    for x in range(px(1100), px(1711)):
        t = (px(1711) - x) / max(1, px(1711) - px(1100))
        alpha = int(235 * min(1, t * 1.8))
        fd.line([(x, px(1036)), (x, px(1039))], fill=(255, 198, 86, alpha), width=line_w)
    for sx in (870, 960, 1050):
        star(fd, px(sx), px(1035), px(30), (255, 201, 76, 255), (92, 40, 0, 255))
    return footer


def make_common(q: dict, footer: Image.Image) -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    n = int(q["n"])
    title = CFG["title_template"].format(n=CN.get(n, str(n)), num=n)
    draw_txt(d, title, (W // 2, px(105)), F(86), "mm", GOLD, 7)
    question = CFG["question_template"].format(first=q["first"], n=CN.get(n, str(n)), num=n)
    fs = 94
    while text_w(question, F(fs), 7) > px(1700) and fs > 62:
        fs -= 2
    draw_txt(d, question, (W // 2, px(245)), F(fs), "mm", GOLD, 7)
    im.alpha_composite(footer)
    return im


def make_opts(q: dict, reveal: bool = False) -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ys = [405, 545, 685, 825]
    for i, (letter, opt) in enumerate(zip("ABCD", q["opts"])):
        if reveal and letter == q["letter"]:
            continue
        txt = f"{letter}. {opt}"
        fs = 92
        while text_w(txt, F(fs), 7) > px(1320) and fs > 58:
            fs -= 2
        draw_txt(d, txt, (px(480), px(ys[i])), F(fs), "lm", WHITE, 7)
    if reveal:
        i = "ABCD".index(q["letter"])
        cy = px(ys[i])
        d.rounded_rectangle(
            [px(380), cy - px(38), px(455), cy + px(38)],
            radius=px(10),
            fill=CHECK,
            outline=(255, 255, 255, 255),
            width=max(1, px(3)),
        )
        d.line(
            [(px(396), cy - px(2)), (px(421), cy + px(20)), (px(449), cy - px(26))],
            fill=(255, 255, 255, 255),
            width=max(1, px(10)),
            joint="curve",
        )
        txt = f"{q['letter']}. {q['ans']}"
        fs = 92
        while text_w(txt, F(fs), 7) > px(1300) and fs > 56:
            fs -= 2
        draw_txt(d, txt, (px(480), cy), F(fs), "lm", RED, 7)
    return im


def make_ans1(q: dict) -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    label = CFG["answer_label_template"].format(letter=q["letter"], n=q["n"])
    draw_txt(d, label, (W // 2, px(955)), F(58), "mm", GOLD, 6, shadow=False)
    return im


def make_ans2(q: dict) -> Image.Image:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    txt = q["ans"]
    fs = 58
    while text_w(txt, F(fs), 6) > px(1600) and fs > 44:
        fs -= 2
    draw_txt(d, txt, (W // 2, px(955)), F(fs), "mm", GOLD, 6, shadow=False)
    return im


def make_countdown_frames() -> list:
    frames = []
    size = px(360)
    c = size // 2
    countdown = float(CFG["countdown_seconds"])
    fps = int(CFG["fps"])
    total = max(1, int(round(countdown * fps)))
    for fi in range(total):
        el = fi / float(fps)
        im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([c - px(150), c - px(150), c + px(150), c + px(150)], fill=(0, 0, 0, 30))
        d.ellipse(
            [c - px(150), c - px(150), c + px(150), c + px(150)],
            outline=(255, 255, 255, 235),
            width=max(1, px(4)),
        )
        d.ellipse(
            [c - px(124), c - px(124), c + px(124), c + px(124)],
            outline=(255, 255, 255, 160),
            width=max(1, px(3)),
        )
        d.line([(c - px(176), c), (c + px(176), c)], fill=(255, 255, 255, 140), width=max(1, px(3)))
        d.line([(c, c - px(176)), (c, c + px(174))], fill=(255, 255, 255, 120), width=max(1, px(3)))
        remain = max(0.0, 1.0 - el / max(0.01, countdown))
        d.arc(
            [c - px(137), c - px(137), c + px(137), c + px(137)],
            start=-90,
            end=-90 + 360 * remain,
            fill=(255, 255, 255, 255),
            width=max(1, px(12)),
        )
        num = str(max(1, int(math.ceil(countdown - el))))
        f = F(160)
        d.text(
            (c + px(3), c + px(10)),
            num,
            font=f,
            anchor="mm",
            fill=(0, 0, 0, 130),
            stroke_width=px(8),
            stroke_fill=(0, 0, 0, 130),
        )
        d.text(
            (c, c),
            num,
            font=f,
            anchor="mm",
            fill=(255, 255, 255, 255),
            stroke_width=px(5),
            stroke_fill=(20, 20, 20, 255),
        )
        frames.append(im)
    return frames


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the 16:9 poetry quiz video without audio.")
    parser.add_argument("--project", required=True)
    parser.add_argument("--output", default="")
    args = parser.parse_args()
    project = os.path.abspath(args.project)

    global CFG, W, H, S, FONT_PATH, GOLD, WHITE, RED, BLACK, CHECK
    CFG = load_config(project)
    W, H = int(CFG["width"]), int(CFG["height"])
    S = min(W / 1920.0, H / 1080.0)
    if abs(W / H - 16 / 9) > 0.01:
        print(f"[warn] {W}x{H} is not 16:9; the reference format is 1920x1080.", file=sys.stderr)
    FONT_PATH = resolve_font(project, CFG)
    print("font:", FONT_PATH)
    colors = CFG["colors"]
    GOLD = hex_rgba(colors["gold"])
    WHITE = hex_rgba(colors["white"])
    RED = hex_rgba(colors["red"])
    BLACK = hex_rgba(colors["black"])
    CHECK = hex_rgba(colors["check_green"])

    questions = load_questions(project)
    timeline = read_timeline(project)
    if len(timeline) != len(questions):
        raise ValueError("timeline.json does not match questions.json; rebuild the audio timeline.")
    dirs = ensure_project_dirs(project)
    ffmpeg = find_ffmpeg(CFG)

    bg = process_background(project, CFG, dirs["work"])
    bg_rgba = bg.convert("RGBA")
    footer = make_footer()

    states = []
    for it in timeline:
        q = it["q"]
        common = make_common(q, footer)
        normal = Image.alpha_composite(bg_rgba, common)
        normal = Image.alpha_composite(normal, make_opts(q, False))
        reveal1 = Image.alpha_composite(bg_rgba, common)
        reveal1 = Image.alpha_composite(reveal1, make_opts(q, True))
        reveal1 = Image.alpha_composite(reveal1, make_ans1(q))
        reveal2 = Image.alpha_composite(bg_rgba, common)
        reveal2 = Image.alpha_composite(reveal2, make_opts(q, True))
        reveal2 = Image.alpha_composite(reveal2, make_ans2(q))
        states.append((normal.convert("RGB"), reveal1.convert("RGB"), reveal2.convert("RGB")))

    countdown_frames = make_countdown_frames()
    fps = int(CFG["fps"])
    total = float(timeline[-1]["e"]) + float(CFG["tail"])
    nframes = int(round(total * fps))
    out = args.output or os.path.join(dirs["work"], "video_noaudio.mp4")
    cmd = [
        ffmpeg,
        "-y",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        str(CFG["preset"]),
        "-crf",
        str(CFG["crf"]),
        "-pix_fmt",
        "yuv420p",
        out,
    ]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    idx = 0
    try:
        for fi in range(nframes):
            tt = fi / float(fps)
            while idx < len(timeline) - 1 and tt >= timeline[idx]["e"]:
                idx += 1
            it = timeline[idx]
            normal, reveal1, reveal2 = states[idx]
            if tt < it["ce"]:
                canvas = normal
            elif tt < it["a2"]:
                canvas = reveal1
            else:
                canvas = reveal2
            frame = canvas.copy()
            if it["cs"] <= tt < it["ce"]:
                cfi = int((tt - it["cs"]) * fps)
                cfi = max(0, min(len(countdown_frames) - 1, cfi))
                frame.paste(countdown_frames[cfi], (px(50), px(540)), countdown_frames[cfi])
            p.stdin.write(np.array(frame, dtype=np.uint8).tobytes())
            if fi % 300 == 0:
                print(f"frame {fi}/{nframes}")
    finally:
        if p.stdin:
            p.stdin.close()
        stderr = p.stderr.read().decode("utf-8", errors="ignore") if p.stderr else ""
        rc = p.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed ({rc}):\n{stderr[-3000:]}")
    print("video saved:", out)
    print("frames:", nframes, "size:", f"{W}x{H}", "fps:", fps, "duration:", round(total, 3))


if __name__ == "__main__":
    main()
