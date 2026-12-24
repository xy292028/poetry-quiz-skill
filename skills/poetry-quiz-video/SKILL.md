---
name: poetry-quiz-video
description: 制作古诗词/宋词名句接龙答题短视频，复刻“十题你能答对几道”参考片：10题四选一、3秒圆环倒计时、答对红字绿勾、金色答案、底部三星、红金宫顶16:9背景、Edge免费TTS配音、指定BGM按视频长度循环或裁剪。用于诗词接龙、古诗词答题、宋词名句、文学常识答题、诗词大会类视频，以及按参考片复刻同款版式。
---

# Poetry Quiz Video

Produce a 10-question poetry quiz video in the reference format: a single 16:9 red-gold palace ceiling background, gold title and question, four white options, a 3-second circular countdown, a red correct option with a green check, a gold answer line, and a gold three-star footer. All narration uses free Edge TTS; the fixed BGM is looped if short and trimmed if long.

## Output

- 1920×1080, 30 fps, H.264 + AAC, 16:9.
- One background image only. No author watermark, no logo, no extra title card.
- 10 questions by default; ordered easy → hard; each question is about 14–15 seconds.
- Voice: `zh-CN-XiaoxiaoNeural`, rate `+2%`, then `+13 dB` cumulative bus gain (configurable via `voice_gain_db`); limiter ceiling `0.85`.
- Timing: `intro_advance_seconds=0.6`; the first voice starts at `0.15 s` (0.6 s earlier than the previous `0.75 s`), and the visual/voice gaps stay unchanged.
- BGM: the configured fixed track, normalized to `-16 LUFS` (the “+7 dB” version relative to the original `-22` mix; `+3 dB` over the previous `-19` mix), ducked under the voice.

## Fixed upload title

Default upload title: `古诗词快问快答，看看你能答对几道#诗词` (`#诗词` is the topic tag; keep a trailing space if the platform needs it to commit the tag). In the full package this comes from `config_template.json -> publish_title`; change it there if you want a different fixed title. Do not change the wording per episode or add a theme prefix unless the user asks.

## Upload defaults

When publishing to 视频号助手: set 位置 to `不显示位置`; if the account has a `声明原创` control, tick it and accept the 原创权益 dialog, otherwise skip it without blocking the upload; set 视频标注 to `无需标注`. Leave 短标题, 合集, 链接, 活动 and 定时发表 at their defaults unless the user says otherwise.

Cover: do not rely on the platform's auto first-frame cover — it is occasionally pure black. After upload (once 封面预览 is no longer “生成中”), click `编辑` on the 3:4 card, drag the dialog time slider (ant-slider) to about 1 s so the canvas shows the Q1 question frame, click `确认`; then click `编辑` on the 4:3 card (choose `直接编辑` if a “使用此素材作为封面？” popover appears), drag to about 1 s the same way, click `确认`. Continue only after both previews show the question frame and “封面已更新” appears.

## Quick start

Run from this skill directory:

```bash
python scripts/build_all.py --project <project_dir>
```

Create a project directory with this shape:

```text
<project_dir>/
├── config.json
├── questions.json
├── work/          # generated
└── output/        # generated
```

Copy the examples first:

```bash
cp assets/examples/config.example.json <project_dir>/config.json
cp assets/examples/questions.example.json <project_dir>/questions.json
```

Then edit `questions.json`, confirm `config.json`, and run the command above. The final file is `output/poetry_quiz.mp4`.

## Step 1 — Write the questions

Use this schema; keep `n` sequential from 1:

```json
{
  "n": 1,
  "first": "床前明月光",
  "ans": "疑是地上霜",
  "letter": "B",
  "full": "床前明月光，疑是地上霜。",
  "difficulty": 1,
  "opts": ["轻舟已过万重山", "疑是地上霜", "一片冰心在玉壶", "花落知多少"]
}
```

Rules:

- Exactly 4 unique options. `ans` must be one of them, and `letter` must point at `ans`.
- `first` is the line shown and read; `ans` is the next line; `full` is the complete line used for the answer narration.
- Distractors should feel plausible: an adjacent line from the same poem, a famous line with a similar opening, or a deliberately colloquial fake line. Keep them clean and non-offensive.
- Balance correct letters across A/B/C/D (roughly 2–3 each). Do not put all answers on one letter.
- Order the 10 questions easy → hard: Q1–Q2 starter level, Q3–Q7 medium, Q8–Q10 harder. Q1 must be a household line that a casual viewer can answer immediately; never open with an obscure line such as `人闲桂花落`.
- Add `difficulty` 1/2/3 to every question and keep it non-decreasing. The first question must be `difficulty: 1`.
- Verify every line against an authoritative source. Do not invent poems or misattribute authors.
- Keep one episode to one theme (宋词名句, 唐诗接龙, 边塞诗, 婉约词, etc.). Do not reuse the same question across episodes.
- Read `references/content-rules.md` for the full editorial checklist.

## Step 2 — Confirm the config

`config.json` controls the fixed look and audio. The important fields:

| Field | Default | Meaning |
|---|---|---|
| `bgm_path` | your own BGM file (required) | Absolute path, or relative to the project dir (e.g. `bgm.mp3`). Must exist. Never silently substitute another track. |
| `bgm_lufs` | `-16.0` | BGM loudness. `-16` is the “+7 dB” version relative to the original `-22` mix, and `+3 dB` over the previous `-19` mix. |
| `intro_advance_seconds` | `0.6` | Advances the timeline so the first voice starts 0.6 s earlier; visual/voice gaps stay unchanged. |
| `voice` | `zh-CN-XiaoxiaoNeural` | Edge TTS voice. |
| `rate` | `+2%` | Edge TTS speaking rate. |
| `voice_gain_db` | `13.0` | Cumulative voice bus gain after per-stem normalization. Current setting is `+13 dB` (`+5` plus the later `+8`). |
| `background.path` | bundled red-gold palace ceiling | One 16:9 image. |
| `font_path` | bundled Noto Sans SC Bold | Used for every text layer. |
| `width` / `height` / `fps` | `1920` / `1080` / `30` | Keep 16:9. |

If the BGM file is missing, stop and ask the user for the correct path. Do not replace it with library music.

## Step 3 — Build

```bash
python scripts/generate_tts.py --project <project_dir>
python scripts/build_audio.py --project <project_dir>
python scripts/render_video.py --project <project_dir>
```

Or run everything, including mux and QA stills:

```bash
python scripts/build_all.py --project <project_dir>
```

Useful flags:

- `--skip-tts`: reuse existing `work/wav/` clips.
- `--skip-audio`: reuse `work/audio.wav`.
- `--skip-video`: reuse `work/video_noaudio.mp4`.
- `--force-tts`: regenerate all TTS clips even if cached; use after changing questions or voice settings.
- `--output <path>`: write the final MP4 elsewhere.

The pipeline writes:

- `work/tts/` and `work/wav/` — raw Edge TTS clips.
- `work/wav_norm/` — stems normalized to about `-13 LUFS`.
- `work/timeline.json` — question/countdown/answer timings.
- `work/bgm_fit.wav` — BGM looped or trimmed to the video length.
- `work/audio.wav` — final mix.
- `work/video_noaudio.mp4` — rendered picture.
- `output/poetry_quiz.mp4` — final deliverable.
- Mux applies `volume=-0.10 dB` and a `0.81` true-peak limiter before AAC encoding, so the delivered file stays below `-0.1 dBTP`.
- `work/check_question.png`, `work/check_countdown.png`, `work/check_answer.png` — QA stills.

## Step 4 — Quality check

1. `ffprobe` reports 1920×1080, 30 fps, H.264/AAC, duration matching the timeline.
2. Open `work/check_question.png`: title, question and four options are inside the safe area; nothing overlaps.
3. Open `work/check_countdown.png`: the 3-second ring sits at the left edge and does not touch option A.
4. Open `work/check_answer.png`: correct option is red, green check is visible, gold answer is readable over the background.
5. Listen to the first and last 10 seconds: voice is clearly louder than BGM, no clipping, no abrupt BGM start/end.
6. Confirm no watermark, no logo, no extra title card, and only one background image.
7. Confirm the answer line does not sit on a bright book/page without the dark ellipse; if it does, raise `background.answer_panel_opacity`.

`work/audio_meta.json` records the BGM measurement, voice gain, final loudness and peak. With the current `voice_gain_db=13` and `bgm_lufs=-16`, the WAV mix is roughly `-8.8` to `-9.0 LUFS`; delivery AAC with a `0.81` limiter lands around `-9.1` to `-9.4 LUFS` and `TP ≤ -0.4 dBTP`. The mix is intentionally hot; if it sounds crushed, lower `voice_gain_db` to `8–10` before touching the limiter.

## Fixed rules

- Do not add the original author's watermark or any logo.
- Do not use more than one background image in a video.
- Do not stretch a 3:2 layout to 16:9. Render at 1920×1080 from the start.
- Do not change font, colors, or footer between episodes. Use the same `font_path`, gold, white, red and green check.
- Do not randomize question order. Every episode must run easy → hard, with a household-level first question.
- Do not shorten the countdown below 3 seconds or remove the three ticks.
- Do not let the countdown overlap the option column; it belongs at the left edge.
- BGM must be the same track every episode, looped when short and trimmed when long.
- Keep the voice bus at `+13 dB` by default; do not lower it without the user asking.
- Keep the answer line at the bottom; do not move it into the option area.

## Replacing the background

The fixed background is the bundled 16:9 red-gold palace ceiling image at `assets/backgrounds/newyear_study_16x9.png`. Do not replace it with another image unless the user explicitly asks. Keep the existing layout coordinates and the tuned darkness values.

If the user asks for a new background later, use a 16:9 image with a clean, dark central area that can hold text. Avoid text, watermarks, logos, and busy details behind the answer line. After replacing the image, render one still and tune only these values:

- `background.brightness`, `contrast`, `color`
- `background.text_panel_opacity` (behind title/question/options)
- `background.answer_panel_opacity` (behind the answer line)
- `background.top_gradient_opacity`, `bottom_gradient_opacity`

Do not change the layout coordinates unless the user explicitly asks for a new layout.

## Troubleshooting

- **`Missing edge-tts`**: `pip install edge-tts`.
- **TTS retries exhausted**: check network/proxy; Edge TTS is a free online service.
- **BGM not found**: fix `config.json -> bgm_path`; do not substitute.
- **No usable CJK font**: put `NotoSansSC-Bold.ttf` in `assets/fonts/` or set `font_path` to a system CJK bold font.
- **`ffmpeg not found`**: install ffmpeg or set `config.ffmpeg` / `config.ffprobe`.
- **Text overflows**: shorten the option or question text; do not shrink below the minimum sizes in `references/layout-spec.md`.
- **Answer unreadable**: raise `answer_panel_opacity` or darken the background; the gold emblem area is bright at `y≈300–700`.
- **Video too quiet**: keep voice at `-13 LUFS` then `voice_gain_db=13`; if the limiter pumps or the voice sounds crushed, lower `voice_gain_db` to `8–10` or lower `bgm_lufs` by 1–2 dB instead of raising the voice further. If the user asks for louder music, move `bgm_lufs` to `-15` or `-14`.

## References

- `references/layout-spec.md` — exact coordinates, font sizes, colors, reveal sequence.
- `references/content-rules.md` — question writing, distractor design, accuracy and title rules.
- `references/audio-spec.md` — TTS, normalization, BGM loop/trim, ducking and limiting.
