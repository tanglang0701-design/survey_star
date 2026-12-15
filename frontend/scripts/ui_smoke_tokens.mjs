// surveyStar API Token 页面浏览器端冒烟测试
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

try {
  const stamp = Date.now().toString().slice(-8)
  const reg = await context.request.post(`${BASE}/api/v1/auth/register`, {
    data: { username: `ui_token_${stamp}`, password: 'pass123456' },
  })
  if (!reg.ok()) fail('注册测试账号失败')
  const token = (await reg.json()).access_token
  await context.addInitScript((t) => {
    if (!localStorage.getItem('surveystar_token')) localStorage.setItem('surveystar_token', t)
  }, token)

  // 1. 个人中心入口
  await page.goto(`${BASE}/account`)
  await page.waitForSelector('.account-page')
  const entry = page.locator('.profile-links button:has-text("API Token")')
  if ((await entry.count()) !== 1) fail('个人中心缺少 API Token 入口')
  await entry.click()
  await page.waitForURL('**/account/tokens')
  await page.waitForSelector('.tokens-page')
  ok('个人中心 API Token 入口跳转正常')

  // 2. 空状态与使用说明
  await page.waitForSelector('.empty-title')
  const usage = await page.locator('.usage-card').innerText()
  if (!usage.includes('claude mcp add') || !usage.includes('/mcp')) fail('接入说明缺少 claude mcp add 命令')
  if (!usage.includes('http://127.0.0.1:8200/mcp')) fail('本地联调说明未展示 8200 端口 MCP 地址')
  ok('API Token 页面展示空状态与 Claude Code 接入说明')
  await page.screenshot({ path: path.join(SHOT_DIR, '35-tokens-empty.png') })

  // 3. 新建 Token
  await page.locator('button:has-text("新建 Token")').click()
  await page.waitForSelector('.el-dialog')
  await page.locator('.el-dialog input').first().fill('Claude Code 测试')
  await page.locator('.el-dialog button:has-text("生成 Token")').click()
  await page.waitForSelector('.created-token')
  const created = await page.locator('.created-token code').innerText()
  if (!created.startsWith('svt_') || created.length < 20) fail(`生成的 Token 格式异常: ${created}`)
  const createdText = await page.locator('.el-dialog').last().innerText()
  if (!createdText.includes('只显示这一次')) fail('未提示 Token 只显示一次')
  if (!createdText.includes(created)) fail('创建弹窗未展示完整命令')
  ok('新建 Token 弹窗展示完整 Token 与只显示一次提示')
  await page.screenshot({ path: path.join(SHOT_DIR, '36-tokens-created.png') })
  await page.locator('.el-dialog button:has-text("我已保存")').click()
  await page.waitForTimeout(400)

  // 4. 列表状态
  await page.waitForSelector('.token-table tbody tr')
  const rowText = await page.locator('.token-table tbody tr').first().innerText()
  if (!rowText.includes('Claude Code 测试')) fail('Token 列表缺少新建条目')
  if (!rowText.includes('svt_')) fail('Token 列表未展示前缀')
  if (!rowText.includes('有效')) fail('Token 列表状态不是有效')
  if (rowText.includes(created)) fail('列表不应展示完整明文 Token')
  ok('Token 列表展示名称、前缀与有效状态，不泄露明文')
  await page.screenshot({ path: path.join(SHOT_DIR, '37-tokens-list.png') })

  // 5. 吊销
  await page.locator('.token-table tbody tr .el-button:has-text("吊销")').first().click()
  await page.waitForSelector('.el-message-box')
  await page.locator('.el-message-box button:has-text("确定吊销")').click()
  await page.waitForTimeout(600)
  const revokedText = await page.locator('.token-table tbody tr').first().innerText()
  if (!revokedText.includes('已吊销')) fail('吊销后状态未更新')
  const revokeBtnDisabled = await page
    .locator('.token-table tbody tr .el-button:has-text("吊销")')
    .first()
    .isDisabled()
  if (!revokeBtnDisabled) fail('已吊销 Token 的吊销按钮应禁用')
  ok('吊销 Token 后状态变为已吊销且按钮禁用')

  // 6. 顶部导航 Tab 与头像菜单入口
  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.nav-desktop')
  const navToken = page.locator('.nav-desktop .nav-item:has-text("API Token")')
  if ((await navToken.count()) !== 1) fail('顶部导航 Tab 缺少 API Token 入口')
  await navToken.click()
  await page.waitForURL('**/account/tokens')
  await page.waitForSelector('.tokens-page')
  ok('顶部导航 Tab 直接展示 API Token 入口并可跳转')

  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.user-chip')
  await page.locator('.user-chip').click()
  await page.waitForSelector('.el-dropdown-menu')
  const menuText = await page.locator('.el-dropdown-menu').innerText()
  if (!menuText.includes('API Token')) fail('头像下拉菜单缺少 API Token 入口')
  ok('顶部头像菜单仍保留 API Token 入口')
} catch (e) {
  console.error('\n[TOKEN UI TEST ERROR]', e.message)
  try {
    await page.screenshot({ path: path.join(SHOT_DIR, 'zz-tokens-error.png') })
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
  console.log(process.exitCode ? '\nTOKEN UI SMOKE FAILED' : '\nTOKEN UI SMOKE PASSED')
}
