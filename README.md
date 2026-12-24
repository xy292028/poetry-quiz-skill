<div align="center">

# 🎬 古诗词快问快答 · 全自动出片 + 视频号发布 Skill

**从「组题 → 配音 → 渲染成片 → 封面 → 定时发布视频号」的一站式 AI 短视频自动化 Skill**

[![Skill Type](https://img.shields.io/badge/AI_Agent-Skill-blue?style=flat-square)](#)
[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-lightgrey.svg?style=flat-square)](LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/xy292028/poetry-quiz-skill?style=flat-square)](https://github.com/xy292028/poetry-quiz-skill)
[![Track](https://img.shields.io/badge/赛道-古诗词_%7C_答题短视频-orange?style=flat-square)](#)
[![Format](https://img.shields.io/badge/成片-1920×1080_%7C_30fps_%7C_约2分25秒-success?style=flat-square)](#)
[![Cost](https://img.shields.io/badge/算力-本地渲染_%7C_免费TTS-purple?style=flat-square)](#)
[![Demo](https://img.shields.io/badge/配套-保姆级图文教程-ff69b4?style=flat-square)](https://xy292028.github.io/poetry-quiz-skill/)

<p align="center">
  <b>用自然语言提需求，让 AI Agent 帮你走完「每日诗词快问快答」的整条生产线。</b><br/>
  10 题四选一、3 秒圆环倒计时、答对红字绿勾、金色答案、底部三星；每天 5 条自动出片，按档位定时发到视频号。
</p>

[✨ 核心亮点](#-核心亮点) • [🛠️ 核心模块详解](#️-核心模块详解) • [🚀 快速开始](#-快速开始) • [🎛️ 灵活的工作流开关](#️-灵活的工作流开关) • [💬 常用提示词示例](#-常用提示词示例) • [📂 目录结构与交付产物](#-项目目录结构与交付产物) • [📦 依赖与隐私说明](#-依赖与隐私说明) • [📬 联系方式](#-联系方式-contact)

</div>

---

## 📖 项目简介

**古诗词快问快答（poetry-quiz-skill）** 是专为 AI Agent（如 Codex、豆包工作、DeepSeek V4.1 Flash 等支持 Skill 的智能体）打造的短视频自动化技能包。

做古诗词答题类短视频，往往要在**挑题、排难度、配音、卡倒计时、对齐答案、渲染 1080P 成片、做封面、按时间点发布到视频号**之间反复折腾。

**这套 Skill 把整条流水线装进两个 Skill 里：**

```mermaid
flowchart LR
    A[💡 每日组题 10 道] --> B[🎙️ Edge TTS 免费配音]
    B --> C[🖼️ 本地渲染 1920×1080 成片]
    C --> D[📦 入队 ready 待发布]
    D --> E[📤 视频号上传 + 封面临时重设]
    E --> F[✅ 原创声明 + 定时发布 + 回写队列]
```

- **不需要从头写脚本**：组题、难度递增、查重去重、音画对齐、成片渲染、发布核验都已封装好。
- **大模型只负责说 6 句话**：组题、配音、渲染全部本地完成，基本不花算力，轻量模型也能跑。

> ⚠️ **免责声明**：本文的收益、播放数据来自账号实拍截图，仅代表过去某段时间的表现，不代表未来收益；平台规则、分成门槛以微信官方最新页面为准。请遵守平台规则，不搬运、不刷量、不发布违规内容。

---

## ✨ 核心亮点

- 🧩 **10 题四选一 · 难度自动递增**：题库内置 417 条（D1=69 / D2=243 / D3=105），每题按 `1→2→3` 非递减排列，第一题必为国民级简单句；跨视频不重复，已用台账自动避重。
- 🎙️ **免费 TTS 配音 + 精确时间对齐**：基于 Edge TTS 中文音色（默认 `zh-CN-XiaoxiaoNeural`），音频响度约 -8.8 LUFS、峰值 ≤ -0.1 dBTP，字幕/倒计时按真实配音停顿时长对齐，不按字数估算。
- 🖼️ **本地 1080P 成片渲染**：1920×1080、30fps、H.264/AAC，约 2 分 25 秒 / 条；3 秒圆环倒计时、答对红字绿勾、金色答案、底部三星，全流程依赖 Pillow + NumPy + ffmpeg。
- 📤 **视频号全自动发布**：上传成片 → 封面重设（规避自动首帧黑屏）→ 声明原创 → 定时发布 → 核对作品列表 → 回写队列状态，一条一条不重复。
- 📚 **配套保姆级教程**：从注册视频号、装环境、换 AI 背景图、定时出片到 5 档定时发布，全部图文讲透 👉 [在线教程](https://xy292028.github.io/poetry-quiz-skill/) ｜ 仓库内 `docs/index.html`
- 🧹 **干净的工作区隔离**：所有产出写进你自己的 `workspace/`，不污染 Skill 源码；已发布记录只读不改，防止重复投稿。

---

## 🛠️ 核心模块详解

### 1️⃣ 成片模块：`skills/poetry-quiz-video`

负责「从题目到 MP4」的全部工序：

| 子环节 | 实现 | 说明 |
| :--- | :--- | :--- |
| **组题** | `workspace/scripts/daily_build.py` | 从题库按难度 1→2→3 抽 10 题，先读 `state/used.json` 避开已用，写出 `questions.json` |
| **配音** | `scripts/generate_tts.py` + `build_audio.py` | Edge TTS 合成题面/选项/答案，按实际停顿对齐倒计时与提示音，混音到目标响度 |
| **渲染** | `scripts/render_video.py` | 1920×1080@30fps，红金宫顶背景 + 题目区 + 圆环倒计时 + 答案高亮，libx264 + aac 合成 MP4 |
| **自检** | `scripts/quiz_common.py` | 校验时长、响度、峰值、题量、难度顺序，通过才入队为 `ready` |

- 版式、字体（Noto Sans SC Bold，OFL 协议）、音频规范全部写在 `references/layout-spec.md` 与 `references/audio-spec.md`。
- 背景图默认带一张演示用的红金宫顶图，**建议用 AI 换成你自己的**（教程第 7 节附提示词）。

### 2️⃣ 发布模块：`skills/poetry-quiz-publish`

负责「把队列里的 ready 视频发上视频号」：

- 读取 `workspace/state/queue.json`，**每次只取 1 条 `ready`**，绝不重复发布。
- 通过 Agent 的浏览器能力上传视频、单独重设 3:4 封面（避开系统自动截首帧黑屏）、勾选原创。
- 固定标题、位置选不显示位置，短标题/合集/链接/活动/定时保持默认。
- 发布后核对作品列表标题与状态，**只更新当前这一条**的 `status` 与 `published_at`。
- 登录失效立即停止并等待扫码；发现重复投稿不擅自删除，上报处理。

### 3️⃣ 工作区脚本：`workspace/scripts/`

| 脚本 | 作用 |
| :--- | :--- |
| `daily_build.py` | 每日组题 + 出片主入口，默认生成明天的 5 条（0500 / 0800 / 1600 / 1900 / 2100） |
| `supply_status.py` | 查题库余量、已用情况、还能撑几天 |
| `cleanup_works.py` | 清理中间文件，保留成片与队列 |

---

## 🚀 快速开始

### 方式 A：交给你的智能体「一键安装」（推荐）

直接复制下面这段话发给你的智能体（Codex / 豆包工作 / DeepSeek V4.1 Flash 等），让它自己拉取仓库、安装并自动配好全部环境：

```text
帮我从 GitHub 拉取并安装这个开源 Skill：https://github.com/xy292028/poetry-quiz-skill
1. 把仓库 clone 或下载到本地（例如 D:\poetry-quiz-skill）。
2. 把 skills/poetry-quiz-video 和 skills/poetry-quiz-publish 两个目录安装为你的 Skill。
3. 把 workspace 整个目录复制到你的工作目录，把 config_template.json 复制为 config.json，按 README / 教程填好可用配置。
4. 检查并自动装好缺少的运行环境：Python 3.10+、pip install edge-tts numpy pillow、ffmpeg（带 ffprobe，加到 PATH 或写进 config.json）。缺什么直接装，不要问我。
5. 运行 python workspace/scripts/daily_build.py --dry-run 自检，把报错全部修好；确认能正常组题后，再帮我跑一次出片测试。
6. 另外用 AI 给我生成一张 16:9 横版的古诗词答题背景图，替换掉包里自带的背景（教程第 7 节有提示词）。
7. 全程不要让我手动改文件；装完只告诉我：环境是否自检通过、还有哪一步需要我本人操作（比如微信扫码登录视频号）。
```

### 方式 B：手动安装

```bash
# 1) clone 仓库
git clone https://github.com/xy292028/poetry-quiz-skill.git

# 2) 安装依赖
pip install edge-tts numpy pillow
# 另需 ffmpeg（带 ffprobe），装好加入 PATH 或写进 config.json

# 3) 复制工作区并改配置
cp -r workspace my-workspace
cp my-workspace/config_template.json my-workspace/config.json
# 编辑 config.json：发布标题 / BGM / 音色 / ffmpeg 路径

# 4) 先验证组题（不出片）
python my-workspace/scripts/daily_build.py --dry-run --date 2026-12-25

# 5) 出片（默认生成明天的 5 条）
python my-workspace/scripts/daily_build.py
```

完整步骤、每一档定时任务写法、换背景图提示词、常见问题 👉 打开 **[在线教程](https://xy292028.github.io/poetry-quiz-skill/)** 或仓库内 [`docs/index.html`](docs/index.html)。

---

## 🎛️ 灵活的工作流开关

你不需要写配置文件，直接用自然语言指挥，或者显式声明要做到哪一步：

| 你的使用场景 | 组题 | 出片 | 发布 | 说明 |
| :--- | :---: | :---: | :---: | :--- |
| **只想看看明天出什么题** | ✅ 开 | ❌ 关 | ❌ 关 | `daily_build.py --dry-run`，只组题不渲染 |
| **已有题目，只配音渲染成片** | ❌ 关 | ✅ 开 | ❌ 关 | 读现成 `questions.json` 直接出 MP4 |
| **成片已就绪，只发布到视频号** | ❌ 关 | ❌ 关 | ✅ 开 | 从队列取 1 条 ready 发布并回写 |
| **每天 5 条全自动流水线** | ✅ 开 | ✅ 开 | ✅ 开 | 定时组题出片 + 定时逐条发布 |

---

## 💬 常用提示词示例

### 场景 1：一键自检 + 跑一条出片测试
```text
使用 $poetry-quiz-video，先跑 daily_build.py --dry-run 看今天能不能正常组题，
没问题就帮我出 1 条测试成片，检查时长、分辨率、音频响度是否达标。
```

### 场景 2：换一张自己的 AI 背景图
```text
用 AI 生成一张 16:9 横版红金宫顶古诗词答题背景图（不要出现任何徽章、国徽、水印），
替换 skills/poetry-quiz-video/assets/backgrounds 里的默认背景，再重新渲染 1 条成片给我看效果。
```

### 场景 3：发布队列里下一条 ready 视频到视频号
```text
使用 $poetry-quiz-publish，把队列里下一条 ready 的视频发布到视频号：
按要求上传、重设 3:4 封面、勾选原创，固定标题照配置。发布完核对作品列表，再把这条队列状态回写。
```

### 场景 4：查题库余量与已用情况
```text
运行 workspace/scripts/supply_status.py，告诉我题库还剩多少题、按每天 5 条还能撑几天、有没有重复风险。
```

---

## 📂 项目目录结构与交付产物

### 仓库结构一览

```text
poetry-quiz-skill/
├── README.md                         # 项目说明
├── LICENSE                           # CC BY-NC-SA 4.0
├── docs/
│   ├── index.html                    # 保姆级图文教程（从 0 到全自动发布）
│   ├── README-详细说明.md             # 原包详细说明书
│   └── tutorial-assets/              # 教程配图与封面
├── skills/
│   ├── poetry-quiz-video/            # 【成片模块】TTS + 混音 + 渲染
│   │   ├── SKILL.md
│   │   ├── assets/                   # 背景、字体(OFL)、音效、样例
│   │   ├── references/               # 版式/音频/选题规范
│   │   └── scripts/                  # generate_tts / build_audio / render_video ...
│   └── poetry-quiz-publish/          # 【发布模块】视频号上传 + 核验 + 回写
│       ├── SKILL.md
│       ├── references/               # 页面操作配方与排障
│       └── scripts/                  # queue_tool.py / serve_video.py
└── workspace/                        # 工作目录模板
    ├── config_template.json          # 配置（标题 / BGM / 音色 / ffmpeg 路径…）
    ├── rules/                        # 选题与复用规则
    ├── bank/poem_bank.json           # 起始题库 417 条
    ├── state/used.json               # 已用台账（出厂为空）
    ├── 背景音乐/bgm.mp3               # 示例 BGM（请换成你有权使用的音乐）
    └── scripts/                      # daily_build.py / supply_status.py / cleanup_works.py
```

### 运行后你会得到什么交付物？

所有产出写在你自己的 `workspace/` 里，不污染 Skill 源码：

| 阶段 | 交付文件与产物 |
| :--- | :--- |
| **📝 组题** | `questions.json`（10 题、难度递增）、已用台账增量 |
| **🎙️ 配音** | 各题音频片段、混音后的完整音轨、时长/响度校验记录 |
| **🖼️ 成片** | `0500 / 0800 / 1600 / 1900 / 2100` 5 条 1920×1080 MP4 |
| **📤 发布** | `queue.json` 状态回写（`ready → published` + 发布时间）、作品列表核验记录 |

---

## 📦 依赖与隐私说明

### 1. 运行环境
- **Python 3.10+**：`pip install edge-tts numpy pillow`
- **FFmpeg（带 ffprobe）**：加入 PATH，或在 `config.json` 写绝对路径
- **浏览器能力**：发布环节需要 Agent 具备内置浏览器能力（如豆包工作的 browser-operator、ego 浏览器等）
- **网络**：Edge TTS 是在线免费服务，合成时需要能访问外网

### 2. 账号安全与隐私保护边界
- **零私人信息残留**：本仓库源码、题库、示例均不包含个人电脑路径、账号信息或密钥。
- **登录由你本人操作**：视频号登录、扫码、平台内确认全部由你本人在浏览器完成，Skill 不保存你的账号密码或 Cookie。
- **不碰平台红线**：不搬运、不刷量、不发布违规内容；分成计划开通条件以微信官方最新页面为准。

---

## 🙏 致谢

- **[Microsoft Edge TTS](https://github.com/rany2/edge-tts)**：提供免费、自然的中文语音合成。
- **[FFmpeg](https://ffmpeg.org/)**、**[Pillow](https://python-pillow.github.io/)**、**[NumPy](https://numpy.org/)**：提供稳固的音视频与图像处理底座。
- **[Noto Sans SC](https://fonts.google.com/noto/specimen/Noto+Sans+SC)**（SIL Open Font License 1.1）：成片与封面字体。
- 以及所有关注、Star、提 Issue 的朋友。

---

## 📬 联系方式 (Contact)

欢迎自媒体创作者、独立开发者、AI 爱好者一起交流探索新玩法：

- **微信（AI交流、社群）：xy292028**
- **问题反馈**：欢迎在 [GitHub Issues](https://github.com/xy292028/poetry-quiz-skill/issues) 提交 Bug 反馈与新功能建议

---

## 📄 开源许可证与声明

- **代码与技能规范**：本项目基于 **[CC BY-NC-SA 4.0](LICENSE)**（知识共享 署名-非商业性使用-相同方式共享 4.0 国际许可协议）开源。**仅供个人学习交流与非商业创作使用，严禁任何形式的商业转售、付费二次打包、商业课程分发或作为商业付费工具提供服务**。
- **收益与数据声明**：本教程与说明中提到的收益、播放数据来自账号实拍截图，仅代表过去某段时间的表现，不代表未来收益；平台规则、分成门槛以微信官方最新页面为准。请遵守平台规则，不搬运、不刷量、不发布违规内容。
- **素材说明**：示例 BGM 仅作演示，发布前请替换成你自己有权使用的音乐；题目诗句与出处请以权威版本核对。
- **第三方生态**：第三方依赖（`edge-tts`、`Pillow`、`NumPy`、`FFmpeg` 等）均遵循各自的开源许可证分发，本仓库不内嵌或重新分发其源码。