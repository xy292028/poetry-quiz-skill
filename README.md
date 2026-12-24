# 古诗词快问快答 · 全自动出片 + 视频号发布 Skill

![古诗词快问快答：从 0 到全自动发布](docs/tutorial-assets/cover-16x9.png)

一套交给 AI 助手（豆包工作、Codex 等支持 Skills 的 Agent）直接使用的「古诗词快问快答」生产线：
**每天自动组 5 条题 → 免费 TTS 配音 → 本地渲染 1920×1080 成片 → 按档位定时发布到视频号。**

- 10 题四选一、3 秒圆环倒计时、答对红字绿勾、金色答案、底部三星；约 2 分 25 秒 / 条
- 组题、配音、渲染、发布全部本地完成，**大模型只负责说 6 句话，基本不花算力**
- Codex / 豆包工作 / DeepSeek V4.1 Flash 等轻量模型都能跑
- 配套**保姆级教程**（从注册视频号 → 装环境 → 换 AI 背景图 → 定时出片 → 5 档定时发布）：
  [`docs/index.html`](docs/index.html)（下载后用浏览器打开）

> 收益与播放数据来自作者账号实拍截图，仅代表过去某段时间的表现，不构成收益承诺。请遵守平台规则，不搬运、不刷量。

**微信（AI交流、社群）：xy292028**

---

## 包里有什么

```text
.
├── docs/                          教程网页 + 图片素材
│   ├── index.html                 ← 保姆级教程（从 0 到全自动发布）
│   └── README-详细说明.md          ← 原包详细说明书
├── skills/
│   ├── poetry-quiz-video/         ← Skill ①：10 题诗词答题成片（TTS + 混音 + 渲染）
│   └── poetry-quiz-publish/       ← Skill ②：视频号发布（上传 + 封面重设 + 声明原创 + 核验 + 回写队列）
└── workspace/                     ← 工作目录
    ├── config_template.json       ← 配置（发布标题 / BGM / 音色 / ffmpeg 路径…）
    ├── rules/                     ← 选题与复用规则（程序读 + 人看）
    ├── bank/poem_bank.json        ← 起始题库 417 条（D1=69 / D2=243 / D3=105）
    ├── state/used.json            ← 已用台账（出厂为空）
    ├── 背景音乐/bgm.mp3            ← 示例 BGM（请换成你有权使用的音乐）
    └── scripts/                   ← daily_build.py（每日组题+出片）/ supply_status.py / cleanup_works.py
```

## 环境要求

- Windows / macOS / Linux，Python 3.10+
- `pip install edge-tts numpy pillow`
- **ffmpeg（带 ffprobe）**：装好并加入 PATH，或在 `workspace/config_template.json` 里写绝对路径
- 发布环节需要 Agent 具备内置浏览器能力（如豆包工作的 browser-operator）
- 能访问外网（Edge TTS 是在线免费服务）

## 三分钟上手

**最省事：直接把下面这段话发给你的智能体（Codex / 豆包工作 / DeepSeek V4.1 Flash 等），让它自己拉取、安装并配好全部环境：**

```text
帮我从 GitHub 拉取并安装这个开源 Skill：https://github.com/AXY1029/poetry-quiz-skill
1. 把仓库 clone 或下载到本地（例如 D:\poetry-quiz-skill）。
2. 把 skills/poetry-quiz-video 和 skills/poetry-quiz-publish 两个目录安装为你的 Skill。
3. 把 workspace 整个目录复制到你的工作目录，把 config_template.json 复制为 config.json，按 README / 教程填好可用配置。
4. 检查并自动装好缺少的运行环境：Python 3.10+、pip install edge-tts numpy pillow、ffmpeg（带 ffprobe，加到 PATH 或写进 config.json）。缺什么直接装，不要问我。
5. 运行 python workspace/scripts/daily_build.py --dry-run 自检，把报错全部修好；确认能正常组题后，再帮我跑一次出片测试。
6. 另外用 AI 给我生成一张 16:9 横版的古诗词答题背景图，替换掉包里自带的背景（教程第 7 节有提示词）。
7. 全程不要让我手动改文件；装完只告诉我：环境是否自检通过、还有哪一步需要我本人操作（比如微信扫码登录视频号）。
```

也可以手动来：

```bash
# 1) 解压 / clone 后进入目录
# 2) 按教程改好 workspace/config_template.json（标题、BGM、ffmpeg 路径）
# 3) 先验证组题（不出片）
python workspace/scripts/daily_build.py --dry-run --date 2026-12-25
# 4) 出片（默认生成明天的 5 条：0500/0800/1600/1900/2100）
python workspace/scripts/daily_build.py
# 5) 发布（对 Agent 说：按 poetry-quiz-publish 的流程，把今天队列里下一条 ready 视频发布到视频号）
```

完整步骤、每一档定时任务的写法、换背景图提示词、常见问题 → 打开 **[`docs/index.html`](docs/index.html)**。

## 这个仓库不会做的事

- 不会替你注册视频号、不会绕过平台规则；分成计划开通条件以微信官方为准
- 不会保证收益；数据因账号、内容、平台政策而异
- 不会自动加字幕/水印/片头，成片版式固定（见 `skills/poetry-quiz-video/SKILL.md`）

## 许可与素材说明

- 代码：MIT License（见 `LICENSE`）
- 字体：`Noto Sans SC Bold`，SIL Open Font License 1.1（见 `skills/poetry-quiz-video/assets/fonts/OFL.txt`）
- 背景图、示例 BGM：仅作演示，**发布前请替换成你自己有权使用的素材**，避免版权与同质化问题
- 题库：仅供学习与个人创作使用，诗句与出处请以权威版本核对

## 致谢

如果这套 Skill 帮到了你，欢迎 Star、Issue 反馈问题，也欢迎把你换的新背景图效果发出来。

**微信（AI交流、社群）：xy292028**