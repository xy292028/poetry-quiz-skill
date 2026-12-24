# Audio Specification

## Voice

- Engine: Edge TTS (free), voice `zh-CN-XiaoxiaoNeural`.
- Rate `+2%`, volume `+0%`, pitch `+0Hz`.
- Three clips per question:
  - `q`: `第{n}题，请问，{first}的下一句是？`
  - `a1`: `正确答案{letter}。`
  - `a2`: `full` (the complete answer line)
- Output format: 48 kHz mono WAV.
- Retries: 4 attempts with linear backoff (2 s, 4 s, 6 s). Edge TTS is an online service; transient failures are normal.

## Timeline

```
s   = previous end (first question starts at -0.25 s; first voice at 0.15 s)
qa  = s + 0.40
cs  = qa + duration(q) + 0.30
ce  = cs + 3.0
a1  = ce + 0.18
a2  = a1 + duration(a1) + 0.15
e   = a2 + duration(a2) + 1.25
total = last e + 1.20
```

`intro_advance_seconds=0.6` is subtracted from `lead_in=0.35`, so the whole
timeline starts at `-0.25 s`; the video's first frame is still the first
question, the first voice starts at `0.15 s`, and all question gaps stay the
same.

## Voice normalization

- Each stem is normalized independently to about `-13 LUFS`, true peak `-1.0 dBTP`, LRA 7.
- This keeps every question at the same perceived level; do not normalize the assembled voice track as a whole.
- After assembly, apply `voice_gain_db` to the voice bus (`+13.0 dB` current: the original `+5` plus a later `+8`). The duck envelope is computed from the pre-gain voice, so the boost does not change duck timing or depth.
- The voice gain in the final mix is `10^(voice_gain_db/20)` (`4.467x` at `+13 dB`).

## BGM

- Use the exact file in `config.json -> bgm_path`. Do not substitute another track.
- Fit to the video length with:
  - `-stream_loop -1` for short tracks (loop);
  - `-t <total>` for long tracks (trim).
- Normalize to `-16 LUFS`, TP `-2.0 dBTP`, LRA 7.
  - `-16 LUFS` is the “+7 dB” version relative to the original `-22 LUFS` mix, and `+3 dB` over the previous `-19 LUFS` mix.
  - If the user asks for louder music, move to `-15` or `-14`; if the user asks for louder voice, use `voice_gain_db` and verify the limiter is not crushing the attack.
- Fade in `0.8 s`, fade out `2.5 s`.
- Duck under the voice: envelope from `abs(voice)`, 60 ms smoothing, normalized at `0.35`, 300 ms smoothing, gain `1 - 0.45 * env`.
- BGM source measurement is printed and stored in `work/audio_meta.json`.

## SFX

- Tick: `assets/sfx/tick.wav`, placed at `cs`, `cs+1`, `cs+2`, gain `0.30`.
- Ding: `assets/sfx/ding.wav`, placed at `ce`, gain `0.38`.
- SFX bus gain `0.80`.

## Mix and limiting

- Mix: `voice * voice_gain + sfx * 0.80 + bgm`.
- Write float32 interleaved stereo, then apply `alimiter=limit=0.85:level=false` (about `-1.4 dBFS` sample peak).
- At mux, apply `volume=-0.10 dB`, upsample to 192 kHz, apply `alimiter=limit=0.81:level=false`, then return to 48 kHz before AAC. Encode with `aac_mf` at 192 kbps: the native `aac` encoder can overshoot true peak by 3+ dB on this hot mix.
- Do not normalize the final mix with a simple peak scale; that would pull the voice down when the BGM peaks.
- Expected final loudness: the WAV mix is about `-8.8` to `-9.0 LUFS` with `voice_gain_db=+13` and `bgm_lufs=-16`; delivery AAC with `aac_mf` and the `0.81` limiter lands around `-8.8` to `-9.0 LUFS`, true peak about `-1.4` to `-1.6 dBTP`. The voice bus is intentionally hot, so the limiter is doing real gain reduction; check for a crushed attack before raising it further.

## Verification

```bash
ffmpeg -hide_banner -i work/audio.wav -af loudnorm=I=-14:TP=-1:LRA=11:print_format=json -f null -
```

Check:

- Voice is clearly louder than BGM in the countdown sections.
- No clipping or pumping.
- BGM starts and ends smoothly.
- Total audio duration equals video duration within ~0.05 s.

## Copyright note

The BGM is user-provided and may be copyrighted. Keep it outside the repository; reference it by path in `config.json`. Do not redistribute the track with the skill or repo.
