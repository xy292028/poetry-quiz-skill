# 故障模式与处理（来自 2026-12-23 ~ 12-24 实战）

## 登录态失效 / 扫码

- 现象：`post/create` 被重定向到 `https://channels.weixin.qq.com/login.html`。
- 处理：`interaction_request_action(type='browserControl', title=..., display_message=...)` 请用户扫码；等用户扫码完成后再继续。
- 登录页二维码可能加载失败（「加载失败，点击重试」/ spinner / `ERR_CONNECTION_CLOSED`）：点二维码区域刷新或 `tab.reload()`，直到二维码清晰显示，再发扫码请求。
- 每次 `interaction_request_action` 大约 30 分钟超时（`interaction_timeout`）。超时后先复查 URL 是否还在 login.html，再决定是否再请求。
- 扫码等待期间不要上传、不要改队列；未登录成功就汇报失败结束。
- 登录态一般约 24h（12-23 14:00 扫码 → 12-24 14:09 又失效；12-24 14:09 扫码后 14:18、15:58 两次都有效）。

## wujie 渲染慢 / 空白

- shadowRoot 存在但文本读不出：等 10–25 s 重读（TreeWalker 法）。
- 一直空白：关标签，新建标签重新打开发布页。
- `tab.screenshot` 偶发超时（`ScreenshotTimeout`）→ 改读 DOM / 文本即可，不必截图。

## 上传

### toast「视频截取封面失败，请使用H.264的MP4视频格式或使用新版本Chrome浏览器重试」

- 现象：上传后顶部红字 toast，3:4 / 4:3 封面一直「生成中」，没有 `.edit-btn`，等 25 s+ 不恢复。视频本身是 H.264 MP4（ffprobe 验证过）。
- 处理：关掉当前标签 → 新建标签重开发布页 → 重新 fetch 上传同一个文件。12-24 16:00 档这样重传后成功。
- 这只发生在上传阶段，没有产生任何投稿记录；重传不会重复投稿。

### 进度一直 0%，最后报「网络出错，请重新上传。」

- 现象：`pct` 一直 `0%`，`editBtns` 2 但按钮是禁用态、有遮罩；`tab.getNetworkRequests()` 里 `uploadpartdfs` 的 `PUT` 不断 `net::ERR_ABORTED` 并换 host 重试（`finderassistancea/b/c/d/e.video.qq.com`、`snsaispuploada..e.video.qq.com`）；拖上几分钟后页面出红字「网络出错，请重新上传。」（`div.msg-tip`），右侧有「删除」。
- 原因：到腾讯视频上传域的上传速度慢/抖动（12-24 19:00 档出现，当时测 res.wx.qq.com 下载只有约 200 KB/s）。
- 处理顺序：
  1. 耐心等 2–4 分钟（有 PUT ok 出现就还在推进）。
  2. 不行就关标签 → 新开标签 → 重传。
  3. 也可在页面里点「取消上传」后重新赋文件再传。
  4. 出现「网络出错，请重新上传。」：点「删除」（`div.tag-inner`）→ 确认弹窗里点「删除」按钮 → 回到空上传区 → 重新 fetch 上传。
  5. 始终不成功：不发表、不动队列，如实汇报卡在上传。
- 「取消上传」在 `div.tag-inner` 里（`div.finder-tag-wrap > div.media-opr > div.media-status-content`）。

### 上传期间的常见文本

- `0% | 取消上传 | 封面预览 | 文件上传中，请等待完成后再编辑 | 编辑 | 个人主页卡片 | 3:4 | 文件上传中… | 编辑 | 分享卡片 | 4:3 | 编辑封面 …`
- 上传完成后 `pct` 消失、`取消上传` 消失、`editBtns === 2`、遮罩 `.vertical-mask-layer` 消失、出现「封面预览」不再「生成中」。

## 封面重设

- **弹窗 UI 不固定**：有时是 ant-slider（`aria-valuenow`），有时是关键帧胶片条（`.cover-slider-wrap` / `.key-frames-slider` / `.current-key-frame`）。先读 DOM 判定再拖。
- **误拖主预览进度条**：胶片条 UI 下 `sr.querySelector('.ant-slider')` 是主页面预览进度条；曾误拖到 40.7 s。拖前确认 slider 在弹窗容器内（`closest('[class*=modal], [class*=dialog]')`）。
- **4:3 的 popover 点了没反应**：`.ant-popover` 里「直接编辑」按钮若尺寸 0 / opacity 0，用 DOM `.click()`（按 innerText 找 button）即可打开「编辑分享卡片」。
- **确认按钮**：弹窗底部按钮文本「确认」；DOM `.click()` 最稳。
- 确认成功的信号：提示「封面已更新」+ 卡片 `img` 的 key 变化（3:4 → 810×810；4:3 → 1440×1080）。
- 画布像素抽检：3:4 的话 `canvas.cr-image` 1920×1440 平均亮度约 82、亮像素占比约 0.32；4:3 为 1920×1080（平均约 24、亮占比约 0.08，深底+亮字）。全黑（平均≈0）说明还在 0 s 或没拖到。

## 原创徽标缺失（重要）

- 现象：发表成功、列表有记录，但 `.bandage-list` 里没有任何徽标（既没有「原创审核中」也没有「已声明原创」）。12-23 19:14、12-24 15:58 两条出现过；同一账号其它条正常显示「已声明原创」。
- 疑似原因：在「原创权益」弹窗里，「勾选同意」和「点『声明原创』按钮」在同一个 evaluate 里同步连点，按钮 enabled 状态还没刷新就被点了，弹窗关了但声明没生效（主表单复选框当时显示 checked）。
- 预防：分两步 —— 先勾选，确认「声明原创」按钮 enabled（或等 0.5–1 s）再点；点完确认主表单 `.declare-original-checkbox input.ant-checkbox-input` 的 `checked === true`。
- 事后：作品列表的操作项只有 置顶/分享/弹幕管理/评论管理/修改描述和封面/可见权限/删除，没有补「声明原创」的入口；列表没有徽标就如实记录 `note` 并汇报用户。
- 「修改描述和封面」弹窗（`.edit-info-dialog`）点开后可能是 height 0 / 在页面很下方，不提供改原创的入口。

## 其它

- 发布页 DOM 里常年带「将此次编辑保留? | 不保存 | 保存」文本（隐藏对话框），别被它干扰。
- 8765 端口可能被别的服务（如 serve_presets.py）占用 → 换 18765 等；`Get-NetTCPConnection -LocalPort <port> -State Listen` 查看。
- 关闭网页标签时若页面在编辑中，浏览器可能弹“将此次编辑保留?”确认，`tab.close()` 由浏览器层直接关闭，不受影响。
- 上传完成、发表之前可以先把本地 HTTP 服务停掉（页面已把文件读成 Blob 在内存里）——但重传需要重新起服务。
- 列表现场：「视频 (N)」里 N 是视频总数（12-24 16:00 时为 69），发表后 +1；当天条数按列表项里的日期字符串数。
- 队列写回时不要改其它条目的 `published_at` / `note`；`note` 里写清作品列表可见性（时间、是否置顶首条、封面、徽标情况）。