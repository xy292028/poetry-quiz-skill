# Content Rules

## Format

- 10 questions per episode, numbered 1–10 in order, arranged easy → hard.
- One `first` line, one correct next line (`ans`), four options, one correct letter.
- `full` is the complete line/couplet used for the answer narration. Include punctuation; keep it consistent with `ans`.
- Keep each option under ~14 Chinese characters when possible. Long options force the font down and look weak.

## Difficulty curve

- The whole episode must ramp up: Q1–Q2 easy, Q3–Q7 medium, Q8–Q10 harder. Do not randomize the order after writing.
- Q1 must be the easiest question in the set and use a household line from a 国民级/小学必背 poem. A casual viewer should be able to answer it without knowing the author or title.
- Q1–Q2 (tier 1): starter level. Use lines such as `床前明月光`, `春眠不觉晓`, `白日依山尽`, `锄禾日当午`, `红豆生南国`, `空山不见人`, `千山鸟飞绝`, `清明时节雨纷纷`, `墙角数枝梅`.
- Q3–Q7 (tier 2): common 初中/高中 anthology lines; recognizable but not automatic.
- Q8–Q10 (tier 3): less familiar, easily confused, or requiring exact memory.
- Never open with an obscure line or a deep cut from a long 宋词, for example `人闲桂花落`. If the `first` line is less famous than the `ans`, replace the question.
- Add `difficulty` 1/2/3 to every question and every bank entry. The sequence must be non-decreasing from Q1 to Q10.

## Question sources

- Use well-known 唐诗、宋词、元曲 lines with a clear, unambiguous next line.
- Verify against an authoritative source (《全唐诗》《全宋词》, a reliable dictionary, or a published anthology). Do not rely on memory alone.
- Do not use a line whose “next line” is disputed across editions.
- Do not mix two different poems in one question.
- Do not use a line that is already the answer to another question in the same episode.

## Distractors

Build four options with this mix:

1. The correct next line.
2. A famous line from a different poem with a similar opening or rhythm.
3. Another line from the same era with matching character count.
4. A clean, slightly colloquial fake line for humor.

Rules:

- All four must be unique.
- Never use a line from the same poem as the question; it raises confusion and can leak another answer.
- Never use a line that is the correct answer to another question in the same episode.
- Do not use offensive, discriminatory, or sensitive content as a joke option.
- Do not make the correct answer obviously longer or shorter than the others.
- Do not use the same distractor pattern for every question; vary the order.

## Correct-letter balance

- Aim for 2–3 correct answers on each of A/B/C/D across 10 questions.
- Do not put more than 3 correct answers on one letter.
- Shuffle the correct position so the viewer cannot guess a pattern.

## Theme and title

- One episode = one theme: 宋词名句, 唐诗接龙, 边塞诗, 婉约词, 豪放词, 苏轼专场, 李清照专场, etc.
- Fixed upload title: `古诗词快问快答，看看你能答对几道#诗词`. Keep `#诗词` as a topic tag; a trailing space is fine when the platform needs to commit the tag.
- Use this title on every episode unless the user explicitly gives a new one; do not add a theme prefix or invent a new title.
- Do not reuse the same question set across episodes.
- Do not promise “全部答对” or use misleading clickbait.

## Accuracy checklist

- [ ] Every `first`/`ans` pair is a real consecutive pair.
- [ ] Every `full` line is correctly punctuated.
- [ ] The author/poem attribution is correct if mentioned.
- [ ] The correct letter points at `ans`.
- [ ] Four unique options; no duplicate across questions.
- [ ] Correct letters balanced.
- [ ] Difficulty is non-decreasing from Q1 to Q10; Q1 is starter-level and uses a household line.
- [ ] No sensitive, political, or offensive content.
- [ ] No exact question is reused within 45 days; poem reuse follows `rules/reuse_rules.json` (entry/poem cooldown, same-day zero overlap, same-video source uniqueness).

## Example

`assets/examples/questions.example.json` contains a complete 10-question 宋词 set. Use it as a structural example, not as content to republish unchanged.
