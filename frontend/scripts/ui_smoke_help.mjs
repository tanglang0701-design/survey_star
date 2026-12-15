// surveyStar 帮助中心浏览器端测试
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
let expectingNotFound = false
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
  if (msg.type() === 'error' && !msg.text().includes('favicon')) {
    if (expectingNotFound && msg.text().includes('404')) return
    errors.push(`console.error: ${msg.text()}`)
  }
})
page.on('response', (r) => {
  if (r.status() >= 500) errors.push(`HTTP ${r.status()}: ${r.url()}`)
})

try {
  // 1. 未登录访问帮助首页
  await page.goto(`${BASE}/help`)
  await page.waitForSelector('.doc-cards .doc-card')
  const cardCount = await page.locator('.doc-card').count()
  if (cardCount !== 11) fail(`帮助首页文档卡片数量应为 11，实际 ${cardCount}`)
  const sideCount = await page.locator('.side-item').count()
  if (sideCount !== 11) fail(`侧边目录数量应为 11，实际 ${sideCount}`)
  ok('帮助首页展示 11 篇文档卡片与侧边目录')
  await page.screenshot({ path: path.join(SHOT_DIR, '30-help-home.png') })

  // 2. 搜索过滤
  await page.locator('.hero-search input').fill('阅卷')
  await page.waitForTimeout(300)
  const filteredCount = await page.locator('.doc-card').count()
  if (filteredCount < 1 || filteredCount >= 11) fail(`搜索「阅卷」过滤异常: ${filteredCount}`)
  ok(`帮助搜索「阅卷」过滤出 ${filteredCount} 篇文档`)
  await page.locator('.hero-search input').fill('')
  await page.waitForTimeout(200)

  // 3. 打开考试指南文档（含流程图、表格、站内链接）
  await page.locator('.doc-card:has-text("考试功能指南")').click()
  await page.waitForURL('**/help/exam-guide')
  await page.waitForSelector('.markdown-body')
  await page.waitForTimeout(600)
  const title = await page.locator('.article-title-text h1').innerText()
  if (title !== '考试功能指南') fail(`文档标题异常: ${title}`)
  const imgOk = await page.locator('.markdown-body img').first().evaluate((img) => img.complete && img.naturalWidth > 0)
  if (!imgOk) fail('帮助文档配图未成功加载')
  const tableCount = await page.locator('.markdown-body table').count()
  if (tableCount < 1) fail('Markdown 表格未渲染')
  ok(`文档详情渲染正常（表格 ${tableCount} 个、配图加载成功、标题来自 frontmatter）`)
  await page.screenshot({ path: path.join(SHOT_DIR, '31-help-exam-guide.png') })

  // 4. 文档内站内链接跳转（.md → /help/{slug}）
  const mdLink = page.locator('.markdown-body a[href="/help/faq"], .markdown-body a[href="/help/stats-export"]').first()
  const linkHref = await mdLink.getAttribute('href')
  await mdLink.click()
  await page.waitForURL(`**${linkHref}`)
  await page.waitForSelector('.markdown-body')
  await page.waitForTimeout(300)
  ok(`文档内 Markdown 链接跳转正常 (${linkHref})`)

  // 5. 上一篇 / 下一篇
  const nextBtn = page.locator('.article-nav button').filter({ hasText: '下一篇' }).first()
  const nextText = await nextBtn.innerText()
  await nextBtn.click()
  await page.waitForTimeout(500)
  const newTitle = await page.locator('.article-title-text h1').innerText()
  if (!nextText.includes(newTitle)) fail('下一篇按钮跳转结果不符')
  ok(`上一篇/下一篇导航正常（下一篇：${newTitle}）`)

  // 6. 编辑器界面图所在文档
  await page.goto(`${BASE}/help/survey-design`)
  await page.waitForSelector('.markdown-body')
  await page.waitForTimeout(600)
  const imgCount = await page.locator('.markdown-body img').count()
  const allLoaded = await page.locator('.markdown-body img').evaluateAll((imgs) => imgs.every((i) => i.complete && i.naturalWidth > 0))
  if (imgCount < 1 || !allLoaded) fail(`问卷设计文档配图加载失败 (img=${imgCount})`)
  // PNG 配图应映射到 /api/v1/help/assets/
  const src = await page.locator('.markdown-body img').first().getAttribute('src')
  if (!src.startsWith('/api/v1/help/assets/')) fail(`配图地址未映射到帮助资源接口: ${src}`)
  ok('普通问卷设计文档及编辑器界面图加载正常')
  await page.screenshot({ path: path.join(SHOT_DIR, '32-help-survey-design.png') })

  // 7. 不存在的文档
  expectingNotFound = true
  await page.goto(`${BASE}/help/not-exist-doc`)
  await page.waitForSelector('.state-card')

  const stateText = await page.locator('.state-card').innerText()
  if (!stateText.includes('帮助文档不存在')) fail(`不存在的文档提示异常: ${stateText}`)
  ok('不存在的文档展示友好错误提示')
  await page.screenshot({ path: path.join(SHOT_DIR, '33-help-404.png') })
  expectingNotFound = false

  // 8. 登录页帮助入口 + 登录后顶部导航「帮助」
  await page.goto(`${BASE}/login`)
  await page.waitForSelector('.auth-card')
  const helpLink = page.locator('.help-entry a')
  if ((await helpLink.count()) !== 1) fail('登录页缺少帮助中心入口')
  await page.evaluate(() => localStorage.clear())
  const stamp = Date.now().toString().slice(-8)
  const reg = await context.request.post(`${BASE}/api/v1/auth/register`, {
    data: { username: `help_${stamp}`, password: 'pass123456' },
  })
  if (!reg.ok()) fail('注册测试账号失败')
  const token = (await reg.json()).access_token
  await context.addInitScript((t) => {
    if (!localStorage.getItem('surveystar_token')) localStorage.setItem('surveystar_token', t)
  }, token)
  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.nav-desktop')
  const navHelp = page.locator('.nav-desktop .nav-item:has-text("帮助")')
  if ((await navHelp.count()) !== 1) fail('登录后顶部导航缺少帮助入口')
  await navHelp.click()
  await page.waitForURL('**/help')
  await page.waitForSelector('.doc-card')
  const backBtn = page.locator('.help-top-right button:has-text("返回工作台")')
  if ((await backBtn.count()) !== 1) fail('已登录用户访问帮助页应显示返回工作台按钮')
  ok('登录页帮助入口、登录后顶部导航「帮助」及返回工作台按钮正常')

  // 9. 移动端适配
  const mobileCtx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2, locale: 'zh-CN' })
  const m = await mobileCtx.newPage()
  m.setDefaultTimeout(15000)
  m.on('pageerror', (e) => errors.push(`mobile pageerror: ${e.message}`))
  m.on('console', (msg) => {
    if (msg.type() === 'error' && !msg.text().includes('favicon')) errors.push(`mobile console.error: ${msg.text()}`)
  })
  await m.goto(`${BASE}/help/exam-guide`)
  await m.waitForSelector('.markdown-body')
  await m.waitForTimeout(700)
  await m.screenshot({ path: path.join(SHOT_DIR, '34-help-mobile.png') })
  const overflow = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 2) fail(`移动端帮助文档页横向溢出 ${overflow}px`)
  await m.goto(`${BASE}/help`)
  await m.waitForSelector('.doc-card')
  await m.waitForTimeout(400)
  const overflow2 = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow2 > 2) fail(`移动端帮助首页横向溢出 ${overflow2}px`)
  ok('移动端帮助首页与文档页布局正常，无横向溢出')
  await mobileCtx.close()
} catch (e) {
  console.error('\n[HELP UI TEST ERROR]', e.message)
  try {
    await page.screenshot({ path: path.join(SHOT_DIR, 'zz-help-error.png') })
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
  console.log(process.exitCode ? '\nHELP UI SMOKE FAILED' : '\nHELP UI SMOKE PASSED')
}
