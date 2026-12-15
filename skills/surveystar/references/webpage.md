# 网页生成规范

AI 生成的网页保存为 `webpage` 类型内容，在沙箱 iframe 中渲染展示。生成或修改网页前必须阅读本规范。

## 1. 产出形态

- 必须是**单个完整 HTML 文件**：包含 `<!DOCTYPE html>`、`<html>`、`<head>`、`<body>`。
- 必须可直接在浏览器运行，不依赖 npm、Vite、Webpack 等构建工具。
- 不引用本地文件；图片、样式、脚本使用外链（https）或内联。
- 必须包含移动端 viewport：

```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

- 链接与资源统一使用完整 URL；平台渲染时会注入链接桥接脚本：普通 `<a href="https://...">` 在顶层窗口打开，`target="_blank"` 在新窗口打开。
- HTML 总大小 ≤ 1 MB（后端硬限制），建议 ≤ 300 KB。

## 2. 外部资源：阿里云 CDN + 固定版本

**JS/CSS 优先使用阿里云 CDN `https://g.alicdn.com/...`，必须写死具体版本号。**

### 正确示例

```html
<!-- ECharts 5.6.0 -->
<script src="https://g.alicdn.com/code/lib/echarts/5.6.0/echarts.min.js"></script>
```

### 错误示例

```html
<!-- 禁止：没有版本号 -->
<script src="https://g.alicdn.com/code/lib/echarts/echarts.min.js"></script>

<!-- 禁止：http -->
<script src="http://g.alicdn.com/code/lib/echarts/5.6.0/echarts.min.js"></script>

<!-- 禁止：未知 CDN -->
<script src="https://unknown-cdn.example.com/echarts.min.js"></script>

<!-- 禁止：@latest -->
<script src="https://g.alicdn.com/code/lib/echarts/@latest/echarts.min.js"></script>
```

### 规则

| 项 | 要求 |
|---|---|
| CDN 域名 | 优先 `https://g.alicdn.com`；其他 CDN 必须经用户明确确认后才可使用 |
| 版本 | 固定到具体版本号，禁止 `@latest`、`latest`、无版本路径 |
| 协议 | 必须 `https://`，禁止 `http://` |
| 路径格式 | 参考 `https://g.alicdn.com/code/lib/<库名>/<版本>/<文件>` |
| 常见库 | ECharts、Lodash、Day.js 等；新增库需先告知用户并获确认 |
| 不确定版本时 | 不要猜，先询问用户或改用原生实现 |
| 内联 | 只内联小段 CSS/JS；组件库、图表库一律外链 |
| 外链脚本 | 不使用来源不明脚本、追踪/广告脚本；不要动态加载任意远程 JS |

外链资源不计入 HTML 1 MB 限制，但会影响加载速度。

**ECharts 追加要求**：

- 图表容器必须有明确高度（如 `style="height: 360px"`），否则不渲染；
- 脚本放在 `</body>` 前或使用 `DOMContentLoaded`；
- 数据直接内联在 `setOption`，不要请求未知接口或平台接口。

## 3. 沙箱运行限制

网页在沙箱 iframe 中渲染（不授予 `allow-same-origin`，渲染时注入链接桥接脚本），以下能力不可用：

| 禁止依赖 | 说明 |
|---|---|
| `document.cookie` | Cookie 不可用 |
| `localStorage` / `sessionStorage` / `IndexedDB` | 存储不可用 |
| 访问 `window.parent` / `window.top` 的 DOM | 跨源，会被拒绝 |
| 需要登录态的 SDK 或平台接口 | 沙箱内没有平台会话 |
| 表单提交到平台后端 | 网页类型没有答卷存储 |
| 依赖同源的接口请求 | 没有同源上下文 |

允许：展开/收起、轮播、Tab、动画、图表、跳转外部完整 https URL。

**需要收集数据时，改用普通问卷或考试，不要用网页。**

## 4. 安全红线（禁止事项）

**严禁生成、引用或嵌入以下内容：**

- 恶意攻击代码：XSS、CSRF、命令/脚本注入、恶意重定向、点击劫持、键盘记录、窃取浏览器信息、扫描/攻击第三方服务；
- 钓鱼与欺诈：伪造 surveyStar 平台界面/登录框/支付页，诱导输入账号密码、验证码、银行卡等敏感信息；
- 挖矿脚本、混淆脚本（如 `eval(atob(...))`、动态加载远端可疑代码）、后门、病毒/木马；
- 收集访问者输入的数据并发送到第三方（收集数据改用普通问卷/考试）；
- 自动播放音频/视频、自动弹窗、强制跳转、全屏遮挡广告、强制下载、诱导分享；
- 嵌入未知/不可信的 iframe、第三方统计/追踪 SDK；
- 违反法律法规或平台规则的内容（色情、暴力、诈骗、赌博、侵权等）；
- `http://` 资源、`@latest`/无版本路径、未知 CDN。

## 5. 内容与可用性

- 标题、说明与页面内容一致，不夸大、不误导。
- 使用语义化标签：`header`、`main`、`section`、`footer`。
- 图片必须有 `alt`，正文对比度足够。
- 响应式布局，手机和桌面都能正常显示。
- 图表容器有明确高度。
- 发布前让用户预览或确认效果。

## 6. 工具使用与 warnings 检查

- 创建：`create_webpage(title, html, description?)`；
- 修改：先 `get_webpage_html(survey_id)`，再 `save_webpage_html(survey_id, html)`；
- 发布：用户确认后 `publish_survey(survey_id)`（返回 `public_url`）；
- `create_webpage` / `save_webpage_html` 返回 `warnings`（只提示不阻塞），如：
  - `http://` 资源、`@latest`/无版本路径、非 `g.alicdn.com` 外链 JS/CSS；
  - `localStorage` / `sessionStorage` / `document.cookie` / `window.parent` / `window.top`；
  - `<form>` 表单；
  - 疑似混淆/动态执行代码模式。
  有 warnings 时应先修正，或向用户解释并让用户确认后再发布。

## 7. ECharts 图表示例

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>满意度分布</title>
  <style>
    body { margin: 0; font-family: system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; background: #f7f8fa; color: #1f2430; }
    .wrap { max-width: 720px; margin: 0 auto; padding: 24px 16px; }
    h1 { font-size: 22px; margin: 0 0 16px; }
    #chart { width: 100%; height: 360px; background: #fff; border-radius: 12px; padding: 8px; box-sizing: border-box; }
  </style>
</head>
<body>
  <main class="wrap">
    <h1>满意度分布</h1>
    <div id="chart" role="img" aria-label="满意度分布柱状图"></div>
  </main>

  <script src="https://g.alicdn.com/code/lib/echarts/5.6.0/echarts.min.js"></script>
  <script>
    (function () {
      var chart = echarts.init(document.getElementById('chart'));
      chart.setOption({
        tooltip: { trigger: 'axis' },
        grid: { left: 40, right: 16, top: 24, bottom: 32 },
        xAxis: { type: 'category', data: ['1 分', '2 分', '3 分', '4 分', '5 分'] },
        yAxis: { type: 'value' },
        series: [{ type: 'bar', data: [2, 5, 12, 40, 60], itemStyle: { color: '#5452d6' } }]
      });
      window.addEventListener('resize', function () { chart.resize(); });
    })();
  </script>
</body>
</html>
```

## 8. 发布前检查清单

- [ ] 单个完整 HTML，可直接打开
- [ ] 有 viewport meta
- [ ] 外链 JS/CSS 都是 https、`g.alicdn.com`、带具体版本号
- [ ] 没有 `http://`、`@latest`、未知 CDN
- [ ] 没有 `localStorage`、`sessionStorage`、`document.cookie`、`window.parent`
- [ ] 没有向平台提交数据的表单
- [ ] 没有恶意/钓鱼/挖矿/混淆/自动弹窗跳转代码
- [ ] HTML ≤ 1MB（建议 ≤ 300KB）
- [ ] 手机宽度下显示正常
- [ ] 用户已经预览或确认

模板：`templates/landing.html`（落地页/介绍页）、`templates/report-page.html`（报告展示页），均符合本规范，可直接改写。
