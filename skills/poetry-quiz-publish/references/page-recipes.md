# 视频号发布页 · DOM 选择器与 evaluate 片段

页面结构：整个发布表单在 `<wujie-app>` 的 shadow DOM 里；外层 `document` 几乎为空。所有读取/点击都在：

```js
var sr = document.querySelector('wujie-app').shadowRoot;
```

`tab.evaluate(source, {timeoutMs})` 的 source 要写成「顶层 `await` + 顶层 `return`」，不要包 IIFE。外层 REPL 变量用直接赋值，禁 `let/const/var`。

## §0 读取 shadow DOM 文本

`sr.body.innerText` 常为空，用 TreeWalker 并过滤 STYLE/SCRIPT：

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var tw=document.createTreeWalker(sr, NodeFilter.SHOW_TEXT, null);
var out=[]; var n;
while(n=tw.nextNode()){
  var pn=n.parentNode&&n.parentNode.nodeName;
  if(pn==='STYLE'||pn==='SCRIPT'||pn==='NOSCRIPT') continue;
  var s=(n.nodeValue||'').replace(/\s+/g,' ').trim();
  if(s) out.push(s);
}
var all=out.join(' | ');   // 全文；后续用 all.indexOf(...) / all.slice(...) 检查
```

页面渲染慢：`wujie-app` 的 shadowRoot 先出现、内容后到，通常要等 10–25 s，`all.length` 才 > 0。

wujie 未渲染 / 空白时的判据：`sr.innerHTML.length` 很小或 `all.length === 0`。

## §1 上传视频

前置：`scripts/serve_video.py <video> --port <port>` 已在后台运行（响应带 CORS `*`）。

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var inp=sr.querySelector('input[type=file]');
var r=await fetch('http://127.0.0.1:8765/video.mp4?t='+Date.now());
var blob=await r.blob();
var f=new File([blob],'1900.mp4',{type:'video/mp4'});
var dt=new DataTransfer();
dt.items.add(f);
inp.files=dt.files;
inp.dispatchEvent(new Event('input',{bubbles:true}));
inp.dispatchEvent(new Event('change',{bubbles:true}));
return {filesLen: inp.files.length, size: f.size, status: r.status};
```

- 文件名用 `<slot>.mp4`，端口与命令一致；`?t=` 时间戳绕过缓存。
- 期望返回：`{filesLen: 1, size: <队列 size_bytes>, status: 200}`。

### 上传状态判据（轮询用）

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var tw=document.createTreeWalker(sr, NodeFilter.SHOW_TEXT, null); var out=[]; var n;
while(n=tw.nextNode()){ var pn=n.parentNode&&n.parentNode.nodeName;
  if(pn==='STYLE'||pn==='SCRIPT'||pn==='NOSCRIPT') continue;
  var s=(n.nodeValue||'').replace(/\s+/g,' ').trim(); if(s) out.push(s); }
var all=out.join(' | ');
var pct=(all.match(/\d+%/)||[])[0]||null;      // .ant-progress-text 的 "0%" 之类
return {
  pct: pct,
  editBtns: sr.querySelectorAll('.edit-btn').length,      // 完成时应为 2
  mask: sr.querySelectorAll('.vertical-mask-layer').length,// 完成时应为 0
  hasCancel: all.indexOf('取消上传')>=0,
  hasUploading: all.indexOf('文件上传中')>=0,
  hasGenerating: all.indexOf('生成中')>=0,
  fail: all.indexOf('失败')>=0
};
```

上传完成 = `!hasCancel && !hasUploading && !hasGenerating && !fail && editBtns===2 && mask===0`。

上传期间文本形如：`0% | 取消上传 | 封面预览 | 文件上传中，请等待完成后再编辑 | 编辑 | 个人主页卡片 | 3:4 …`。
视频预览 `<video>` 的 `duration` 可提前读到（例如 152.02），不代表上传完成。

需要看网络时：`tab.getNetworkRequests()`（返回数组，元素 `{url, method, status}`），筛 `uploadpartdfs|applyuploaddfs`。
正常上传会先 `OPTIONS` 再 `PUT`（`finderassistancea/b/c/d/e.video.qq.com`），失败重试会出现 `ERR_ABORTED`。

## §2 封面重设（两种弹窗 UI，按现场判定）

入口：3:4 卡片 `.vertical-cover-wrap`、4:3 卡片 `.horizon-cover-wrap`。各自上方有一个 `.edit-btn`（「编辑」）。

### A. ant-slider 弹窗（「编辑个人主页卡片」/「编辑分享卡片」）

弹窗内时间轴就是一个 ant-slider：

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var sl=sr.querySelector('.ant-slider');
// 确认它在弹窗里（不是主页面的预览进度条）
var h=sl.querySelector('.ant-slider-handle');
var r=sl.getBoundingClientRect(), hr=h.getBoundingClientRect();
return {now: h.getAttribute('aria-valuenow'), max: h.getAttribute('aria-valuemax'),
        sl: [r.x, r.y, r.width, r.height], handle: [hr.x, hr.y, hr.width, hr.height],
        inDialog: !!sl.closest('[class*=modal], [class*=dialog]'),
        vt: (sr.querySelector('video')||{}).currentTime};
```

- 滑块初始 `aria-valuenow=0`；`aria-valuemax` ≈ 视频时长（如 151.25）。
- 拖法：`tab.drag([x1,y1],[x2,y2])`，坐标是 **0–1000 归一化**：`x = px/视口宽*1000`，`y = px/视口高*1000`。
  从 handle 中心往右拖约 3 px（例：视口 1280×960 时 `[242.6,683.3] → [244.9,683.3]`）→ `aria-valuenow` 变 1，弹窗内 video `currentTime≈1`。
- 拖完复核：`aria-valuenow` ∈ [1, 2]，画布 `canvas.cr-image`（3:4 为 1920×1440，4:3 为 1920×1080）不是黑的。
- 画布像素抽检：`canvas.toDataURL()` 存临时文件看，或简单算亮度（平均 > 20 且不是全黑）。
- 确认：弹窗里文本为「确认」的 button，用 DOM `.click()`（坐标点击有时被挡住）。

### B. 关键帧胶片条弹窗（`.cover-slider-wrap`）

有的会话里弹窗不是 ant-slider，而是胶片条：

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var wrap=sr.querySelector('.cover-slider-wrap');
var slider=sr.querySelector('.key-frames-slider');
var cur=sr.querySelector('.current-key-frame');
return {wrap: wrap&&wrap.getBoundingClientRect().toJSON(),
        slider: slider&&slider.getBoundingClientRect().toJSON(),
        frames: slider? slider.querySelectorAll('img.key-frames').length : 0,
        cur: cur? cur.getBoundingClientRect().toJSON() : null,
        left: cur? cur.style.left : null,
        vt: (sr.querySelector('video')||{}).currentTime};
```

- `.key-frames-slider` 里有约 9 张 `img.key-frames`（naturalWidth 1920）；`.current-key-frame`（约 39×65 px）是滑块，`style.left` 从 `0px` 起。
- 经验比例：拖 10 px → `video.currentTime` ≈ 5 s（约 0.5 s/px）。拖到 `left≈2px` → `currentTime≈1 s`。
- 拖法：`tab.drag` 从滑块中心起、向右约 2 px（例：995×907 视口下 `(187.5,632.5)px`）。
- 注意：这种 UI 下 `sr.querySelector('.ant-slider')` 命中的是**主页面预览进度条**，拖它会把主预览拖跑；判定弹窗里有 `.cover-slider-wrap` 时不要碰 `.ant-slider`。

### 4:3 入口的「使用此素材作为封面？」popover

点 4:3 的「编辑」后常弹 `.ant-popover`：

- 文案「使用此素材作为封面？」，两个按钮：「直接编辑」「使用素材」。
- 该 popover 可能动画卡住（`opacity:0`、尺寸 0），坐标点不到 → 在 shadow DOM 里找 `button` 文本为「直接编辑」的元素，DOM `.click()` 有效。
- 之后打开「编辑分享卡片」弹窗，同样拖到 1 s、确认（canvas 为 1920×1080）。

### 确认后的检查

- 弹窗「确认」后：出现「封面已更新」提示；卡片预览 `img` 的 src/key 变化（3:4 → 810×810；4:3 → 1440×1080）。
- 预览图可下载目检（`finder.video.qq.com` 的 stodownload 链接，token 有时效，需现取 `sr.querySelector('.vertical-cover-wrap img').src`）。
- 预览 key 示例：`3:4` 的 key 前缀 `KGDRibp2wkic…`，列表缩略图的 `encfilekey` 要与之相同。

## §3 表单

### 标题 / 话题

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var ed=sr.querySelector('.post-desc-box .input-editor');
ed.focus();
document.execCommand('insertText', false, '古诗词快问快答，看看你能答对几道#诗词');
ed.dispatchEvent(new InputEvent('input', {bubbles:true, inputType:'insertText'}));
return ed.innerText;
```

- 等约 2 秒后确认：`sr.querySelector('span.hl.topic[data-type=topic]')` 存在且文本为「#诗词」，描述文本 = 固定标题。
- 若话题没生成：检查末尾 `#诗词` 后是否带空格（必要时补空格）；不要重复插入整段文字。

### 位置

1. 点 `.post-location-wrap .place`（展开位置下拉）。
2. 在 `.location-filter-wrap` 里找文本为「不显示位置」的 `.name` 元素，DOM `.click()`。
3. 复核：`.post-location-wrap` 文本为「不显示位置」。

### 声明原创

1. 点 `.declare-original-checkbox input.ant-checkbox-input`（触发「原创权益」弹窗）。
2. 弹窗内：先勾选 `input[type=checkbox]`（同意《原创声明须知》和《使用条款》）。**等按钮变为可点**（检查 `disabled` 属性 / 等 500–1000 ms）。
3. 另起一次 evaluate，点弹窗里文本为「声明原创」的 button。
4. 复核：主表单 `.declare-original-checkbox input.ant-checkbox-input` 的 `.checked === true`。

> 曾因为「勾选」和「点声明原创」在同一个 evaluate 里同步连点，按钮还没启用就点了：主表单虽然显示 checked，发表后列表却没有「已声明原创」徽标。务必分两步、确认按钮可用后再点。

### 视频标注

```js
sr.querySelector('.mark-tag-select .select-display').click();
// 然后在 .mark-tag-option 里找 .option-main 文本为「无需标注」的元素 click
// 复核：sr.querySelector('.mark-tag-select .select-value').innerText === '无需标注'
```

### 其它保持默认

- 定时发表：`input[type=radio][value="0"]`（不定时）保持选中。
- 短标题：空。
- 活动：文本「不参与活动」保持 2 处。
- 合集 / 链接：默认不动。

### 发表

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var btns=Array.from(sr.querySelectorAll('button.weui-desktop-btn_primary')).filter(function(b){
  var r=b.getBoundingClientRect();
  return (b.innerText||'').trim()==='发表' && r.width>0 && r.height>0 && !b.disabled;
});
if(btns.length===1){ btns[0].click(); return 'clicked'; }
return {n: btns.length};
```

只点一次。之后等 8–15 s 看 URL 是否变 `post/list`。

## §4 作品列表核验（post/list）

同样在 wujie shadow DOM：

```js
var sr=document.querySelector('wujie-app').shadowRoot;
var items=Array.from(sr.querySelectorAll('.post-feed-item'));
var first=items[0];
var im=first.querySelector('img.thumb');
return {
  n: items.length,
  txt: (first.innerText||'').replace(/\s+/g,' ').trim().slice(0,160),
  key: im? (im.src.match(/encfilekey=([^&]+)/)||[])[1].slice(0,26) : null,
  todayCount: items.filter(function(it){return (it.innerText||'').indexOf('2026年12月24日')>=0;}).length,
  badges: Array.from(first.querySelectorAll('.bandage-list .bandage')).map(function(b){return b.innerText.trim();})
};
```

- 首条 `innerText` 应含固定标题 + 「2026年12月24日 HH:MM」+ 数据（示例：`古诗词快问快答，看看你能答对几道#诗词 2026年12月24日 15:58 0 0 0 0 0 置顶 分享 弹幕管理 评论管理 修改描述和封面 可见权限 删除`）。
- 首条 `img.thumb` 的 encfilekey 前缀 == 3:4 封面 key 前缀（说明封面已用我们的题目帧）。缩略图 720×720，字节数过小（约 1.8 KB）多半是纯黑。
- 「视频 (N)」总数：TreeWalker 收集文本后 `all.match(/视频\s*\((\d+)\)/)`，发表后应 +1。
- 徽标：`.bandage-list .bandage` 内「已声明原创」或「原创审核中」；没有就如实记录。
- 当天条数用日期字符串数（`2026年12月24日`）：正常等于当天已发条数；若同一标题出现两条 → 重复投稿，报告，不删不再发。