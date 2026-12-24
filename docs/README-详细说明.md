# 每日诗词 · 古诗词快问快答（生产 + 发布）Skill 包

一套交给你的 AI 助手（豆包工作 等支持 Skills 的 Agent）直接使用的「古诗词快问快答」生产线：
每天自动组 5 条题 → 配音、渲染 1920×1080 成片 → 按档位逐条发布到你的视频号。

---

## 1. 包内结构

```text
每日诗词-skill包/
├── README.md                      ← 本文件
├── skills/
│   ├── poetry-quiz-video/         ← Skill ①：10 题诗词答题成片（TTS + 混音 + 渲染）
│   │   ├── SKILL.md
│   │   ├── scripts/               build_all / generate_tts / build_audio / render_video / quiz_common
│   │   ├── references/            layout-spec / content-rules / audio-spec
│   │   └── assets/                红金宫顶背景图、Noto Sans SC Bold 字体、ding/tick 音效、示例配置
│   └── poetry-quiz-publish/       ← Skill ②：视频号发布（上传 + 封面重设 + 声明原创 + 核验 + 回写队列）
│       ├── SKILL.md
│       ├── scripts/               serve_video.py / queue_tool.py
│       └── references/            page-recipes.md（页面 DOM 操作配方）/ troubleshooting.md
└── workspace/                     ← 工作目录（题库、规则、台账、配置、成片都在这）
    ├── config_template.json       ← 你要改的配置文件
    ├── rules/                     reuse_rules.json（程序读）+ 选题与复用规则.md（人看）
    ├── bank/poem_bank.json        ← 起始题库 417 条（D1=69 / D2=243 / D3=105）
    ├── state/used.json            ← 已用台账（出厂为空）
    ├── 背景音乐/bgm.mp3           ← 示例 BGM（可换成你自己的）
    └── scripts/                   daily_build.py（每日组题+出片）/ supply_status.py / cleanup_works.py
```

出厂后每天会自动生成 `workspace/<日期>/`：`0500.mp4 … 2100.mp4`、`video_<slot>/`（工程）、`publish_queue.json`（发布队列）。

---

## 2. 它每天做什么

| 环节 | 做什么 |
|---|---|
| 组题 | 从题库按规则抽 5 组 × 10 题：难度 1,1,2,2,2,2,2,3,3,3 升序，首题必为国民级；45 天冷却、180 天最多 3 次、同诗篇 7 天软避让、同日 50 题零交叉、题集哈希永久唯一 |
| 出片 | 每题 4 选 1、3 秒圆环倒计时、答对红字绿勾、金色答案、底部三星；Edge 免费 TTS（默认 `zh-CN-XiaoxiaoNeural`，+2%），BGM 循环/裁剪并压低，成片 1920×1080 / 30 fps / H.264+AAC / 约 2 分 30 秒 |
| 入队 | 写 `workspace/<日期>/publish_queue.json`，5 条都是 `ready` |
| 发布 | 每个档位（默认 05:00 / 08:00 / 16:00 / 19:00 / 21:00）只发 1 条：上传 → 手动把 3:4 与 4:3 封面都重设到第 1 秒题目帧 → 填固定标题 → 不显示位置 / 声明原创 / 无需标注 → 只点一次「发表」→ 列表核验 → 回写队列 `published` |

---

## 3. 环境要求

- Windows / macOS / Linux，Python 3.10 及以上
- Python 包：`pip install edge-tts numpy pillow`
- **ffmpeg（带 ffprobe）**：装好并加入 PATH；或者在 `config_template.json` 的 `ffmpeg` / `ffprobe` 写绝对路径
- 发布环节需要 Agent 具备内置浏览器能力（`browser-operator` 技能）并能看到视频号助手页面
- 能访问外网（Edge TTS 是在线服务）

---

## 4. 安装

1. 把整个 zip 解压到任意目录，例如 `D:\每日诗词-skill包\`。
2. 把两个 skill 装进你的 Agent 的 user skills 目录（例如豆包工作：`…\agent_mode\workspace\.user_skills\`）：
   - `skills\poetry-quiz-video` → `.user_skills\poetry-quiz-video`
   - `skills\poetry-quiz-publish` → `.user_skills\poetry-quiz-publish`

   > 也可以不装，直接用包内路径：`daily_build.py` 会自动找同包的 `skills\poetry-quiz-video`（找不到时用 `--skill <目录>` 或环境变量 `POETRY_SKILL_DIR` 指定）；`queue_tool.py` 会自动识别同包的 `workspace\`，也可 `--root <目录>` 或环境变量 `POETRY_WORKSPACE` 指定。
3. 保持 `skills\` 与 `workspace\` 在同一级目录下（除非你用上面的参数手动指定）。

---

## 5. 首次配置：`workspace/config_template.json`

一般只需要看这几项（其余是版式/混音参数，别乱动）：

| 字段 | 出厂值 | 说明 |
|---|---|---|
| `publish_title` | `古诗词快问快答，看看你能答对几道#诗词` | 发布标题；`#诗词` 会作为话题标签。改成你自己的标题时保留话题写法 |
| `bgm_path` | `背景音乐/bgm.mp3` | 固定 BGM。可以换成你有权使用的音源（保持同一首），相对路径按 `workspace/` 解析，也可写绝对路径 |
| `voice` / `rate` | `zh-CN-XiaoxiaoNeural` / `+2%` | Edge TTS 音色与语速（`zh-CN-YunxiNeural`、`zh-CN-XiaoyiNeural` 等也可用） |
| `ffmpeg` / `ffprobe` | 空 | 留空 = 用 PATH 里的；找不到就填 ffmpeg 的绝对路径 |
| `font_path` / `background.path` | `assets/…` | 指向 `poetry-quiz-video` 自带的字体和背景图，不用改 |

改完可以先验证一遍组题（不写文件、不出片）：

```bash
python workspace/scripts/daily_build.py --dry-run --date 2026-12-25
```

---

## 6. 每天怎么用

### 6.1 生产（建议每天固定时间，例如 22:10，生产「明天」的 5 条）

```bash
python workspace/scripts/daily_build.py                 # 默认生产明天
python workspace/scripts/daily_build.py --date 2026-12-25   # 指定日期
python workspace/scripts/daily_build.py --dry-run       # 只组题校验，不写文件不出片
python workspace/scripts/daily_build.py --only 1900 --force   # 只重做某一档
python workspace/scripts/daily_build.py --only 1900 --force --skip-tts   # 不改题只重渲
```

让它每天自动跑：在豆包工作里建一个定时任务，内容写「运行 `python <包路径>/workspace/scripts/daily_build.py` 生成明天 5 条诗词视频并汇报结果」，时间设在你想要的时间（例如 22:10）。

> 首次跑会下载 Edge TTS 配音，单条出片约 3–6 分钟；5 条大约 20–30 分钟。

### 6.2 发布（每个档位到点时触发一次）

对 Agent 说一句即可（或做成每个档位的定时任务，例如 05:00 / 08:00 / 16:00 / 19:00 / 21:00）：

> 「按 poetry-quiz-publish 的流程，把今天队列里下一条 ready 视频发布到视频号。」

Agent 会依次做：`queue_tool.py next` 选条并校验 sha256 → 起本地 CORS 服务 → 打开发布页（未登录会请你扫码）→ 上传 → 手动重设 3:4 与 4:3 封面到第 1 秒题目帧 → 填标题 / 不显示位置 / 声明原创 / 无需标注 → 只点一次发表 → 列表核验 → 回写队列。

> 首次发布需要扫码登录视频号助手；登录态可能每天失效，失效时按提示扫码即可。

### 6.3 维护

```bash
python workspace/scripts/supply_status.py --days 3      # 看题库余量（够几天）
python workspace/scripts/cleanup_works.py               # 干跑：列出已发布满 72h 可清理的成片
python workspace/scripts/cleanup_works.py --apply       # 真删：清掉旧 mp4 与 video_<slot>/ 工程目录
```

---

## 7. 题库与补题

- 出厂题库 `workspace/bank/poem_bank.json` 共 417 条，每天 5 条 × 50 题，按当前可用量约可支撑 **6 天**；长期运行要持续补题（规则里的扩容目标是 2250 条）。
- 补题：往 `poem_bank.json` 数组里追加，格式：

```json
{"id": "t9001", "first": "床前明月光", "ans": "疑是地上霜", "source": "李白《静夜思》", "difficulty": 1}
```

  - `id` 不能与已有重复；`first` 不能与题库或台账重复（同一句只收一次）
  - `difficulty`：1 = 国民级/小学必背，2 = 初高中常见，3 = 较生僻或易混
  - 每天需求：D1 10 / D2 25 / D3 15
  - 补题前先备份 `poem_bank.json`；高置信、广为流传的句子才收
- 也可以直接让 Agent：「按 workspace/rules/选题与复用规则.md 的格式给 poem_bank.json 补 100 条 D1 题，补完跑 supply_status.py 校验」。

---

## 8. 注意事项

- **封面**：平台自动生成的首帧封面偶发纯黑，`poetry-quiz-publish` 已把「手动重设 3:4 与 4:3 封面到第 1 秒题目帧」写成必做步骤，不要跳过。
- **一档只发 1 条**：每轮只取队列里 1 条 ready；没有 ready 就什么都不发。
- **重复投稿**：如果作品列表里出现两条相同记录，只报告，不删除、不再发。
- **上传卡 0% / 网络出错**：先按 `skills/poetry-quiz-publish/references/troubleshooting.md` 处理；失败就不要改队列。
- **BGM 版权**：包内 `背景音乐/bgm.mp3` 仅为示例，对外发布请使用你有权使用的音乐。
- **磁盘占用**：每条成片约 15 MB + 工程目录，记得定期 `cleanup_works.py --apply`。
- 细则以两个 `SKILL.md` 和 `references/` 为准。