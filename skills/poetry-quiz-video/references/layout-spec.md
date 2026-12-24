# Layout Specification

Reference canvas: **1920×1080, 30 fps, 16:9**. All coordinates below are for that canvas. The renderer scales them by `S = min(W/1920, H/1080)`, so 1280×720 works without changing the design.

## Canvas and safe area

- Full-bleed background, one image only.
- Keep all text inside x `130–1790`, y `70–1010`.
- Title and question are centered on `x=960`.
- Options start at `x=480`; the countdown occupies the left edge and must not touch the options.

## Text layers

| Layer | Font size | Position | Anchor | Color | Max width |
|---|---:|---|---|---|---:|
| 第X题 | 86 | `(960, 105)` | `mm` | gold `#FFC400` | — |
| 题干 | 94 (shrink to 62) | `(960, 245)` | `mm` | gold `#FFC400` | 1700 |
| 选项 A–D | 92 (shrink to 58) | `(480, 405/545/685/825)` | `lm` | white `#FFFFFF` | 1320 |
| 正确选项 | 92 (shrink to 56) | `(480, cy)` | `lm` | red `#D40000` | 1300 |
| 正确答案X | 58 | `(960, 955)` | `mm` | gold `#FFC400` | — |
| 完整答句 | 58 (shrink to 44) | `(960, 955)` | `mm` | gold `#FFC400` | 1600 |

- Stroke: black, 6–7 px for title/question/options; 6 px for the answer line.
- Add a 3 px black drop shadow at 37% opacity for title/question/options. The answer line uses no shadow (the dark ellipse provides contrast).
- Font: `NotoSansSC-Bold.ttf`. Do not mix fonts within a video.

## Green check

When the answer is revealed, replace the correct option's letter area with a green rounded square:

- Rect: `[380, cy-38, 455, cy+38]`, radius 10.
- Fill `#00E214`, white outline 3 px.
- White check polyline: `(396, cy-2) → (421, cy+20) → (449, cy-26)`, width 10, round joints.

## Countdown

- 360×360 RGBA patch, pasted at `(50, 540)`.
- Outer circle radius 150, black 12% fill, white 92% outline 4 px.
- Inner circle radius 124, white 63% outline 3 px.
- Crosshair lines at radius 176, white 55%/47%, 3 px.
- Progress arc radius 137, starts at `-90°`, sweeps clockwise for the remaining fraction, white, 12 px.
- Number: 160 px bold, white with dark stroke; values 3 → 2 → 1.
- Duration: exactly 3.0 s at 30 fps (90 frames). Three tick sounds at `cs`, `cs+1`, `cs+2`.

## Footer

- Two gold gradient lines at `y=1036–1039`, from `x=210–821` and `x=1100–1711`; alpha ramps from the outer ends toward the center.
- Three five-point stars at `x=870/960/1050`, `y=1035`, radius 30.
- Star fill `#FFC94C`, outline `#5C2800`.

## Reveal sequence

For each question:

1. `s` — question block appears (title, question, options, footer).
2. `qa = s + 0.40` — question narration starts.
3. `cs = qa + dq + 0.30` — 3-second countdown starts.
4. `ce = cs + 3.0` — countdown ends; correct option turns red, green check appears, gold `正确答案X` appears at `y=955`.
5. `a1 = ce + 0.18` — “正确答案X” narration.
6. `a2 = a1 + d1 + 0.15` — gold full answer replaces the label; full-answer narration.
7. `e = a2 + d2 + 1.25` — hold, then next question.
8. After the last question, hold `1.20 s` and end.

`dq`, `d1`, `d2` are the durations of the question, answer-label, and full-answer TTS clips.

## Background treatment

Default background: New Year study, 2047×1152, resized to 1920×1080.

- Brightness `0.82`, contrast `1.05`, color `1.06`.
- Red channel ×`1.04`, blue channel ×`0.95`.
- Radial vignette: `1.08 - 0.34 * clip(r-0.32,0,1)/0.68`, floor `0.62`.
- Text panel: rect `[130:1790, 240:985]`, Gaussian blur 110, opacity `0.36`.
- Answer ellipse: `[440,880,1480,1030]`, blur 80, opacity `0.62`.
- Top gradient: `exp(-(y/270)^2) * 0.28`.
- Bottom gradient: `clip((y-860)/220,0,1)^1.2 * 0.50`.

The open book in the default background is bright at `y≈955`; the answer ellipse is required. If a new background is darker, reduce `answer_panel_opacity`; if it is brighter, raise it.

## Encoding

- `libx264`, CRF 18, preset `medium`, `yuv420p`.
- 30 fps, 1920×1080.
- Audio AAC 192 kbps, 48 kHz stereo.
- `-movflags +faststart`.

## Common layout failures

- Countdown overlaps option A → keep countdown at `x=50`, options at `x=480`.
- Question wraps into the options → shrink font to 62 px or shorten the line.
- Answer line sits on the book → raise answer ellipse opacity or move the answer line up slightly; do not move it into the options.
- Correct option text overflows the right edge → shorten the option; minimum 56 px.
- Footer collides with answer line → answer line is `y=955`, footer `y=1035`; keep at least 40 px gap.
