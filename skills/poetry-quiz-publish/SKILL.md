---
name: poetry-quiz-publish
description: "把「每日诗词」每天产出的古诗词快问快答视频按 publish_queue.json 逐条发布到视频号助手：选下一条 ready、登录态检查与扫码请求（interaction_request_action/browserControl）、本地 CORS HTTP 服务 + wujie shadow DOM 上传、3:4 与 4:3 封面手动重设到 1 秒题目帧（ant-slider / 关键帧胶片条两种弹窗）、填固定标题与 #诗词 话题、不显示位置、声明原创、无需标注、只点一次发表、作品列表核验、回写队列。用于每日诗词发布、视频号发诗词快问快答、publish_queue.json、视频号封面重设等场景。"
---

# 每日诗词 · 视频号发布

每轮只发 1 条。固定标题、固定参数、封面必须手动重设、发表只点一次。

## 参数

| 项 | 值 |
|---|---|
| 工作目录 `<WS>` | 包内自带的 `workspace/`（`queue_tool.py` 自动识别；也可 `--root <目录>` 或环境变量 `POETRY_WORKSPACE` 指定） |
| 队列 | `<WS>/<今天日期 YYYY-MM-DD>/publish_queue.json`（字段：date / title / created_at / videos[]） |
| 视频 | 以条目 `file` 字段为准（通常 `<WS>/<date>/<slot>.mp4`） |
| 标题 | 队列顶层 `title`（默认 `古诗词快问快答，看看你能答对几道#诗词`；`#诗词` 作为话题标签）。想在产线里改标题，改 `<WS>/config_template.json -> publish_title` |
| 发布页 | `https://channels.weixin.qq.com/platform/post/create` |
| 作品列表 | `https://channels.weixin.qq.com/platform/post/list` |
| 账号 | 你自己登录的视频号助手（首次使用或登录态失效时按第 3 步扫码） |
| 每日档位 | 见 `<WS>/rules/reuse_rules.json` 的 `slots`（默认 `0500` / `0800` / `1600` / `1900` / `2100`，对应 05:00 / 08:00 / 16:00 / 19:00 / 21:00） |

用前先读 `browser-operator` 的 SKILL.md（内置浏览器 `browserId: 'bib'`，`omni_device_use` / `gcu`）。

## 自带工具

- `scripts/serve_video.py` — 把一条视频暴露为 `http://127.0.0.1:<port>/video.mp4`，响应带 `Access-Control-Allow-Origin: *`，供发布页内 fetch。
- `scripts/queue_tool.py` — `next` 选下一条 ready 并校验文件，`mark` 回写 published，`status` 看整个队列。
- `references/page-recipes.md` — 发布页的 DOM 选择器与 evaluate 片段（上传、两种封面弹窗、表单、列表核验）。
- `references/troubleshooting.md` — 已踩过的坑与处理办法。

## 流程

### 1. 选条目

```bash
python scripts/queue_tool.py next --date <今天 YYYY-MM-DD>
```

- 规则：当前时点对应的 slot 是 ready 就选它；该 slot 已发布或已过时，就取 `videos[]` 里第一条 `status == "ready"`。
- 确认返回的 `size`、`sha256` 与队列一致（脚本会校验并输出 `verified`）。不一致就停，不要发。
- 返回 `{"none": true}`（没有 ready）→ 直接汇报结束，不发布任何东西。

### 2. 起本地视频服务

```bash
python scripts/serve_video.py "<video 的绝对路径>" --port 8765
```

- 后台启动，记住 PID；上传完成后停掉。
- 8765 被别的进程占用时（本机常有别的预览服务占着），换 18765 等空闲端口，后面 fetch 的 URL 端口跟着改。

### 3. 打开发布页，确认登录

- `gcu.createBrowserTab('bib', 'https://channels.weixin.qq.com/platform/post/create')`。
- 等 wujie 渲染：10–25 s，直到 `document.querySelector('wujie-app').shadowRoot` 里能读出「视频描述」「封面预览」等文字（读取方法见 recipes §0：TreeWalker，别用 `sr.body.innerText`）。
- 若被重定向到 `login.html`：登录态失效，用 `interaction_request_action(type='browserControl')` 请用户扫码，等用户完成；未登录成功前不要往下做。登录页二维码加载失败时先点二维码区域刷新或 `tab.reload()` 再请求扫码。
- 登录态通常能维持约 24 小时；不要无故新开/关标签。登录失败 → 不上传、不改队列，汇报卡在扫码登录。

### 4. 上传视频

- 页面内 `fetch('http://127.0.0.1:<port>/video.mp4?t=' + Date.now())` → `blob()` → `new File([blob], '<slot>.mp4', {type:'video/mp4'})` → `DataTransfer` → 赋给 shadow DOM 里唯一的 `input[type=file]` → dispatch `input` 和 `change`（完整代码见 recipes §1）。
- 上传完成判据（四条同时满足）：文本里没有「取消上传」「文件上传中」「生成中」；没有失败 toast；`sr.querySelectorAll('.edit-btn').length === 2`；没有 `.vertical-mask-layer` 遮罩。
- 上传花了 1–3 分钟属正常；卡住/报错按 troubleshooting 处理（常见：toast「视频截取封面失败…」→ 关标签新开重传；进度一直是 0% 且上传请求反复 `ERR_ABORTED` → 等几分钟或关标签重开重传）。
- 上传完成后即可停本地服务。

### 5. 封面手动重设（必做）

> 平台自动生成的首帧封面偶发纯黑，会导致作品封面/首帧黑屏，所以必须手动重设。

等「封面预览」不再显示「生成中」：

1. 点 3:4 卡片（`.vertical-cover-wrap`）下的「编辑」→ 弹「编辑个人主页卡片」。
2. 弹窗时间轴拖到约 1 秒（两种弹窗 UI 都见过：ant-slider 或关键帧胶片条，操作见 recipes §2）→ 确认画布显示「第一题 请问…的下一句是？」题目帧，绝不能是纯黑。
3. 点弹窗「确认」→ 预览更新、提示「封面已更新」。
4. 点 4:3 卡片（`.horizon-cover-wrap`）下的「编辑」→ 若先弹「使用此素材作为封面？」就点「直接编辑」→「编辑分享卡片」弹窗里同样拖到 1 秒 → 确认。
5. 两张预览都更新为题目帧（可下载预览图目检，像素不是黑的）后才继续填标题。

### 6. 标题与参数

- 描述框 `.post-desc-box .input-editor`：插入队列里的标题（默认 `古诗词快问快答，看看你能答对几道#诗词`），等约 2 秒确认出现 `span.hl.topic[data-type=topic]`（#诗词 变成话题标签）。
- 位置：「不显示位置」。
- 声明原创：点主表单复选框 → 「原创权益」弹窗 → 勾选「我已阅读并同意…」→ **分两步**：先勾选、等「声明原创」按钮可点，再点它 → 确认主表单复选框为已勾选（`checked === true`）。
- 视频标注：「无需标注」。
- 短标题留空；合集/链接默认；活动「不参与活动」；定时「不定时」。

### 7. 发表（只点一次）并核验

- DOM click 那个可见且可用的「发表」按钮（`weui-desktop-btn weui-desktop-btn_primary`），只点一次。
- 等跳到 `post/list`，按 recipes §4 核验：出现标题一致、状态「原创审核中 / 已发表」或至少时间正确的新记录；首条缩略图 key 与 3:4 封面 key 一致；「视频 (N)」比之前 +1；当天条数无重复。
- 若同一标题出现两条相同记录：说明重复投稿，**不要再发表、不要删除**，原样汇报让用户处理。
- 若列表里没有「已声明原创 / 原创审核中」徽标：如实记录并汇报（见 troubleshooting「原创徽标缺失」），不要擅自补救。

### 8. 回写队列

```bash
python scripts/queue_tool.py mark --date <今天 YYYY-MM-DD> --slot <slot> --note "作品列表可见：<日期 时间>（置顶首条，封面为题目帧）"
```

- 只改这一条：`status = published`、`published_at = 当前时间 +08:00`、`note`（可选）。其它条目一字不动（脚本保证）。
- 写文件用 UTF-8 无 BOM、`indent=1`、`\n` 换行、临时文件 + `os.replace`。

### 9. 汇报

- 发布了哪个 slot、文件（大小 / sha256）、结果（发表时间、列表首条、视频总数、封面是否题目帧）。
- 失败时：卡在哪一步、队列未标记发布（或标记了什么）。
- 收尾：关标签、停服务、清理临时文件。

## 红线

- 每轮只发 1 条，绝不重复发布。
- 「发表」只点一次。
- 封面必须手动重设：两张（3:4 与 4:3）都是题目帧、提示「封面已更新」才可发表。首帧纯黑是用户明令禁止的。
- 不改队列里其它条目；没有 ready 就不发。
- 定时触发时不创建/不修改定时任务。
- 列表出现重复记录：只报告，不删除、不再发。

## 文件

- `references/page-recipes.md` — DOM 选择器与 evaluate 片段。
- `references/troubleshooting.md` — 故障模式与处理。
- `scripts/serve_video.py`、`scripts/queue_tool.py`。