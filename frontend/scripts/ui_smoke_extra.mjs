// surveyStar 扩展浏览器测试：全部题型面板、预览、网页类型、移动端布局
import fs from 'node:fs'
import path from 'node:path'
import { chromium } from 'playwright-core'

const BASE = process.argv[2] || 'http://127.0.0.1:8000'
const SHOT_DIR = path.resolve('screenshots')
fs.mkdirSync(SHOT_DIR, { recursive: true })
const CHROME_PATHS = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
]
const executablePath = CHROME_PATHS.find((p) => fs.existsSync(p))
const errors = []
let step = 0
const ok = (m) => console.log(`[OK ${String(++step).padStart(2, '0')}] ${m}`)
const fail = (m) => {
  throw new Error(m)
}

const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-sandbox'] })
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-CN' })
const page = await context.newPage()
page.setDefaultTimeout(15000)
page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
page.on('console', (msg) => {
  if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(`console.error: ${msg.text()}`)
})
page.on('response', (r) => {
  if (r.status() >= 500) errors.push(`HTTP ${r.status()}: ${r.url()}`)
})

const stamp = Date.now().toString().slice(-8)
const username = `extra_${stamp}`

try {
  // 通过 API 注册并拿 token，写入 localStorage
  const reg = await context.request.post(`${BASE}/api/v1/auth/register`, {
    data: { username, password: 'pass123456', nickname: '扩展测试' },
  })
  if (!reg.ok()) fail(`API 注册失败: ${await reg.text()}`)
  const regData = await reg.json()
  const token = regData.access_token
  await context.addInitScript((t) => {
    try {
      if (window.top === window) localStorage.setItem('surveystar_token', t)
    } catch {
      /* 沙箱 iframe 中忽略 */
    }
  }, token)

  // ---------- 1. 普通问卷：全部 15 种题型/组件属性面板 + 预览 ----------
  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.create-btn')
  await page.locator('.create-btn').click()
  await page.waitForSelector('.type-cards')
  await page.getByRole('button', { name: '创建并开始设计' }).click()
  await page.waitForURL(/\/surveys\/\d+\/design/)
  const normalId = Number(page.url().match(/surveys\/(\d+)\/design/)[1])
  await page.waitForSelector('.palette')
  const allNormal = ['单选题', '多选题', '下拉选择', '填空题', '多行文本', '排序题', 'NPS量表', '日期时间', '矩阵填空', '矩阵单选', '矩阵多选', '表格填空', '表格下拉', '分页', '段落说明']
  for (const label of allNormal) {
    const btn = page.locator(`.palette-btn:has-text("${label}")`).first()
    await btn.click()
    await page.waitForTimeout(180)
    // 确认右侧属性面板出现
    const panelTitle = await page.locator('.props .panel-title').innerText()
    if (!panelTitle.trim()) fail(`添加 ${label} 后属性面板为空`)
  }
  const cardCount = await page.locator('.q-card').count()
  if (cardCount !== allNormal.length) fail(`题目卡片数量异常: ${cardCount}`)
  // 表格下拉的列内选项编辑渲染检查
  await page.locator('.q-card').filter({ hasText: 'Q13' }).click()
  await page.waitForTimeout(200)
  const colCards = await page.locator('.props .col-list .sub-card').count()
  if (colCards < 1) fail('表格下拉列配置未渲染')
  ok(`全部 ${cardCount} 种普通问卷题型/组件属性面板渲染正常（含表格下拉列内选项）`)

  // 预览
  await page.locator('.top-actions button:has-text("预览")').click()
  await page.waitForSelector('.preview-wrap')
  await page.waitForTimeout(400)
  const previewHasQuestion = await page.locator('.preview-wrap .q-wrap').count()
  if (previewHasQuestion < 1) fail('预览未渲染题目')
  await page.screenshot({ path: path.join(SHOT_DIR, '20-preview.png') })
  // 预览翻页到最后一页
  for (let i = 0; i < 3; i++) {
    const nextBtn = page.locator('.preview-wrap .page-actions button:has-text("下一页")')
    if ((await nextBtn.count()) === 0) break
    await nextBtn.click()
    await page.waitForTimeout(200)
  }
  ok('问卷预览弹窗渲染与翻页正常')
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)

  // ---------- 2. 网页（展示型）类型：整份 HTML 内容 ----------
  // 先通过 API 准备一个已发布的目标普通问卷，用于验证网页内链接点击跳转
  const authHeaders = { Authorization: `Bearer ${token}` }
  const targetCreate = await context.request.post(`${BASE}/api/v1/surveys`, {
    headers: authHeaders,
    data: { type: 'normal', title: '报名目标问卷' },
  })
  if (!targetCreate.ok()) fail('创建目标问卷失败: ' + (await targetCreate.text()))
  const targetId = (await targetCreate.json()).id
  const targetDesign = await context.request.put(`${BASE}/api/v1/surveys/${targetId}/design`, {
    headers: authHeaders,
    data: {
      questions: [
        {
          type: 'single_choice',
          title: '请选择报名场次',
          required: true,
          config: { options: [{ label: '上午场' }, { label: '下午场' }] },
        },
      ],
    },
  })
  if (!targetDesign.ok()) fail('保存目标问卷设计失败: ' + (await targetDesign.text()))
  const targetPublish = await context.request.post(`${BASE}/api/v1/surveys/${targetId}/publish`, { headers: authHeaders })
  if (!targetPublish.ok()) fail('发布目标问卷失败: ' + (await targetPublish.text()))
  const targetUrl = `${BASE}/f/${(await targetDesign.json()).slug}`

  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.create-btn')
  await page.locator('.create-btn').click()
  await page.waitForSelector('.type-cards')
  await page.locator('.type-card:has-text("网页")').click()
  await page.getByRole('button', { name: '创建并开始设计' }).click()
  await page.waitForURL(/\/surveys\/\d+\/design/)
  const webId = Number(page.url().match(/surveys\/(\d+)\/design/)[1])
  await page.waitForSelector('.html-editor')
  if ((await page.locator('.palette').count()) !== 0) fail('网页类型不应再显示区块题型面板')
  await page.locator('.title-input input').fill('surveyStar 产品介绍页')

  const pageHtml = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>surveyStar 产品介绍页</title>
<style>
  body { margin:0; font-family: 'Microsoft YaHei', sans-serif; background: linear-gradient(135deg,#0f172a,#312e81); color:#fff; min-height:100vh; display:flex; align-items:center; justify-content:center; padding:40px; box-sizing:border-box; }
  .card { max-width:680px; text-align:center; }
  h1 { font-size: 40px; margin: 0 0 16px; }
  p.lead { font-size: 17px; color:#c7d2fe; line-height:1.8; }
  .btn { display:inline-block; margin-top:24px; padding:12px 32px; border-radius:999px; background:linear-gradient(120deg,#6366f1,#a855f7); color:#fff; text-decoration:none; font-weight:700; }
  #script-check { margin-top:20px; font-size:13px; color:#34d399; }
</style>
</head>
<body>
  <div class="card">
    <h1 id="page-title">surveyStar 网页类型</h1>
    <p class="lead">这是存储为完整 HTML 的展示页面，支持自定义 CSS 与 JavaScript。</p>
    <a id="go-form" class="btn" href="${targetUrl}">填写问卷</a>
    <a id="go-blank" class="link" href="${targetUrl}" target="_blank" style="display:block;margin-top:16px;color:#c7d2fe;">在新窗口填写</a>
    <div id="script-check">脚本未执行</div>
  </div>
  <script>document.getElementById('script-check').textContent = '脚本执行成功:' + (6 * 7);</script>
</body>
</html>`
  const editor = page.locator('.html-editor')
  await editor.fill(pageHtml)
  const metrics = await page.locator('.html-metrics').innerText()
  if (!metrics.includes('字符') || !metrics.includes('KB') || !metrics.includes('上限 1.00 MB')) fail(`HTML 字数统计展示异常: ${metrics}`)
  await page.waitForTimeout(800) // 等待防抖实时预览刷新
  if ((await page.locator('.html-preview-frame').count()) !== 1) fail('HTML 实时预览 iframe 未渲染')
  const previewFrame = page.frameLocator('.html-preview-frame')
  await previewFrame.locator('#page-title').waitFor()
  if ((await previewFrame.locator('#script-check').innerText()) !== '脚本执行成功:42') fail('HTML 预览中脚本未执行')
  ok('网页类型 HTML 编辑器、字数/大小统计与实时预览（含脚本执行）正常')
  await page.screenshot({ path: path.join(SHOT_DIR, '21-design-webpage.png') })

  // 预览弹窗（全屏预览）
  await page.locator('.top-actions button:has-text("预览")').click()
  await page.waitForSelector('.web-preview-frame')
  await page.waitForTimeout(400)
  if ((await page.frameLocator('.web-preview-frame').locator('#page-title').innerText()) !== 'surveyStar 网页类型') fail('全屏预览渲染异常')
  await page.locator('.el-dialog__headerbtn').click()
  await page.waitForTimeout(300)
  ok('网页类型全屏预览弹窗正常')

  await page.locator('.top-actions button:has-text("保存")').click()
  await page.waitForSelector('.el-message--success:has-text("保存成功")')
  await page.waitForTimeout(300)
  await page.locator('.top-actions button:has-text("发布")').click()
  await page.waitForSelector('.el-message--success:has-text("发布成功")')
  await page.locator('.top-actions button:has-text("分享")').click()
  await page.waitForSelector('.qr-img')
  const webUrl = await page.locator('.share-link-row input').inputValue()
  await page.locator('.el-dialog__headerbtn').click()
  await page.waitForTimeout(300)
  ok('保存并发布网页（完整 HTML 内容）成功')

  // 访问分享链接：整份 HTML 直接展示（无平台头尾）
  await page.goto(webUrl)
  await page.waitForSelector('.webpage-frame')
  await page.waitForTimeout(400)
  if ((await page.locator('.fill-top').count()) !== 0 || (await page.locator('.fill-footer').count()) !== 0) fail('网页类型公开访问不应包裹平台头尾')
  const pubFrame = page.frameLocator('.webpage-frame')
  await pubFrame.locator('#page-title').waitFor()
  if ((await pubFrame.locator('#page-title').innerText()) !== 'surveyStar 网页类型') fail('展示页标题渲染异常')
  if ((await pubFrame.locator('#script-check').innerText()) !== '脚本执行成功:42') fail('展示页脚本未执行')
  const btnHref = await pubFrame.locator('#go-form').getAttribute('href')
  if (btnHref !== targetUrl) fail(`展示页按钮链接异常: ${btnHref}`)
  ok('访问分享链接直接渲染整份 HTML（样式/内容/脚本均生效）')
  await page.screenshot({ path: path.join(SHOT_DIR, '22-webpage-public.png') })

  // 点击网页内链接：应跳转到目标问卷填写页（而非沙箱 iframe 内空白页）
  await pubFrame.locator('#go-form').click()
  await page.waitForURL(targetUrl)
  await page.waitForSelector('.fill-header, .qr-item')
  const targetPageText = await page.locator('body').innerText()
  if (!targetPageText.includes('报名目标问卷') || !targetPageText.includes('请选择报名场次')) {
    fail(`点击网页内链接后未正确打开目标问卷，当前 URL=${page.url()}`)
  }
  ok('网页内链接点击后在顶层正确打开目标问卷填写页（无空白页）')
  await page.screenshot({ path: path.join(SHOT_DIR, '22b-webpage-link-target.png') })

  // target="_blank" 链接：新窗口正常打开（沙箱允许弹窗逃逸）
  await page.goto(webUrl)
  await page.waitForSelector('.webpage-frame')
  const pubFrame2 = page.frameLocator('.webpage-frame')
  await pubFrame2.locator('#page-title').waitFor()
  const [popup] = await Promise.all([page.waitForEvent('popup'), pubFrame2.locator('#go-blank').click()])
  await popup.waitForLoadState('domcontentloaded')
  await popup.waitForSelector('.fill-header, .qr-item')
  const popupText = await popup.locator('body').innerText()
  if (!popupText.includes('报名目标问卷')) fail('网页内 target=_blank 链接新窗口打开异常')
  await popup.close()
  ok('网页内 target="_blank" 链接在新窗口正常打开目标问卷')

  // ---------- 3. 移动端适配 ----------
  const mobileCtx = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
    locale: 'zh-CN',
  })
  await mobileCtx.addInitScript((t) => {
    try {
      if (window.top === window) localStorage.setItem('surveystar_token', t)
    } catch {
      /* 沙箱 iframe 中忽略 */
    }
  }, token)
  const m = await mobileCtx.newPage()
  m.setDefaultTimeout(15000)
  m.on('pageerror', (e) => errors.push(`mobile pageerror: ${e.message}`))
  m.on('console', (msg) => {
    if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(`mobile console.error: ${msg.text()}`)
  })

  await m.goto(`${BASE}/surveys`)
  await m.waitForSelector('.mobile-list, .empty-state')
  await m.waitForTimeout(500)
  await m.screenshot({ path: path.join(SHOT_DIR, '23-mobile-surveys.png') })
  let overflow = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 2) fail(`移动端「我的问卷」出现横向滚动溢出 ${overflow}px`)
  ok('移动端「我的问卷」卡片布局正常，无横向溢出')

  await m.goto(webUrl)
  await m.waitForSelector('.webpage-frame')
  await m.frameLocator('.webpage-frame').locator('#page-title').waitFor()
  await m.waitForTimeout(400)
  await m.screenshot({ path: path.join(SHOT_DIR, '24-mobile-webpage.png') })
  overflow = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 2) fail(`移动端展示页出现横向滚动溢出 ${overflow}px`)
  ok('移动端网页类型公开访问渲染正常，无横向溢出')

  await m.goto(`${BASE}/surveys/${webId}/design`)
  await m.waitForSelector('.html-editor')
  await m.waitForTimeout(500)
  await m.screenshot({ path: path.join(SHOT_DIR, '25-mobile-design.png') })
  overflow = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 2) fail(`移动端网页编辑器出现横向溢出 ${overflow}px`)
  ok('移动端网页 HTML 编辑器可正常打开，无横向溢出')

  await mobileCtx.close()
} catch (e) {
  console.error('\n[EXTRA UI TEST ERROR]', e.message)
  try {
    await page.screenshot({ path: path.join(SHOT_DIR, 'zz-extra-error.png') })
  } catch {}
  process.exitCode = 1
} finally {
  if (errors.length) {
    console.log('\n浏览器错误汇总:')
    for (const err of [...new Set(errors)].slice(0, 20)) console.log('  -', err)
    process.exitCode = 1
  } else {
    console.log('\n无浏览器控制台/页面错误')
  }
  await browser.close()
  console.log(process.exitCode ? '\nEXTRA UI SMOKE FAILED' : '\nEXTRA UI SMOKE PASSED')
}
