// surveyStar 前端浏览器端冒烟测试（使用本机 Chrome，headless）
// 用法：node scripts/ui_smoke.mjs [baseURL]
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
if (!executablePath) {
  console.error('未找到 Chrome/Edge 浏览器')
  process.exit(1)
}

const errors = []
let step = 0
function ok(msg) {
  step += 1
  console.log(`[OK ${String(step).padStart(2, '0')}] ${msg}`)
}
function fail(msg) {
  console.log(`[FAIL] ${msg}`)
  process.exitCode = 1
  throw new Error(msg)
}

async function shot(page, name) {
  await page.screenshot({ path: path.join(SHOT_DIR, `${name}.png`), fullPage: false })
}

const browser = await chromium.launch({ executablePath, headless: true, args: ['--no-sandbox'] })
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-CN' })
const page = await context.newPage()
page.setDefaultTimeout(15000)

page.on('pageerror', (err) => {
  errors.push(`pageerror: ${err.message}`)
})
page.on('console', (msg) => {
  if (msg.type() === 'error') {
    const text = msg.text()
    // 忽略资源 404 噪音（例如浏览器自动请求 favicon）
    if (text.includes('favicon')) return
    errors.push(`console.error: ${text}`)
  }
})
page.on('response', (resp) => {
  if (resp.status() >= 500) errors.push(`HTTP ${resp.status()}: ${resp.url()}`)
})

async function fillNumber(locator, value) {
  await locator.click()
  await locator.fill(String(value))
  await locator.press('Tab')
  await page.waitForTimeout(150)
}

const stamp = Date.now().toString().slice(-8)
const username = `ui_${stamp}`

try {
  // ---------- 注册 ----------
  await page.goto(`${BASE}/register`)
  await page.waitForSelector('.auth-card')
  await shot(page, '01-register')
  await page.getByPlaceholder('3–30 位字母、数字、下划线或中文').fill(username)
  await page.getByPlaceholder('展示用的昵称').fill('UI测试员')
  await page.getByPlaceholder('至少 6 位密码').fill('pass123456')
  await page.getByPlaceholder('请再次输入密码').fill('pass123456')
  await page.locator('.submit-btn').click()
  await page.waitForURL('**/surveys')
  await page.waitForSelector('.page-title')
  ok('注册并跳转到「我的问卷」')
  await shot(page, '02-surveys-empty')

  // ---------- 新建普通问卷 ----------
  await page.locator('.create-btn').click()
  await page.waitForSelector('.type-cards')
  await shot(page, '03-create-dialog')
  await page.getByRole('button', { name: '创建并开始设计' }).click()
  await page.waitForURL(/\/surveys\/\d+\/design/)
  const normalId = Number(page.url().match(/surveys\/(\d+)\/design/)[1])
  await page.waitForSelector('.palette')
  ok(`创建普通问卷并进入编辑器 (id=${normalId})`)

  // 添加多种题目/组件
  const addTypes = ['单选题', '多选题', '填空题', '排序题', 'NPS量表', '段落说明', '分页']
  for (const label of addTypes) {
    await page.locator(`.palette-btn:has-text("${label}")`).first().click()
    await page.waitForTimeout(150)
  }
  const qCount = await page.locator('.q-card').count()
  if (qCount !== addTypes.length) fail(`题目数量不符: ${qCount}`)
  ok(`通过左侧面板添加 ${qCount} 个题目/组件（含富文本段落与分页）`)
  await shot(page, '04-design-normal')

  // 修改标题
  const titleInput = page.locator('.title-input input')
  await titleInput.fill('UI 冒烟测试问卷')
  // 让第一题必答
  await page.locator('.q-card').first().click()
  await page.locator('.props .field-inline .el-switch').first().click()
  // 保存
  await page.locator('.top-actions button:has-text("保存")').click()
  await page.waitForSelector('.el-message--success:has-text("保存成功")')
  ok('保存问卷设计成功')

  // 发布
  await page.locator('.top-actions button:has-text("发布")').click()
  await page.waitForSelector('.el-message--success:has-text("发布成功")')
  ok('发布问卷成功')

  // 分享弹窗获取链接
  await page.locator('.top-actions button:has-text("分享")').click()
  await page.waitForSelector('.qr-img')
  const shareUrl = await page.locator('.share-link-row input').inputValue()
  if (!shareUrl.includes('/f/')) fail(`分享链接异常: ${shareUrl}`)
  ok(`分享弹窗展示二维码与链接: ${shareUrl}`)
  await shot(page, '05-share-dialog')
  await page.locator('.el-dialog__headerbtn').click()
  await page.waitForTimeout(300)

  // ---------- 公开填写 ----------
  await page.goto(shareUrl)
  await page.waitForSelector('.qr-item')
  await shot(page, '06-fill-normal')
  // 第一题单选（必答）
  await page.locator('.q-wrap').nth(0).locator('.el-radio').first().click()
  // 第二题多选
  await page.locator('.q-wrap').nth(1).locator('.el-checkbox').first().click()
  // 第三题填空
  await page.locator('.q-wrap').nth(2).locator('input').first().fill('测试答案')
  // NPS 选择 9
  await page.locator('.nps-btn:has-text("9")').click()
  // 排序题默认已初始化
  // 提交
  await page.locator('.page-actions .submit-btn').click()
  await page.waitForSelector('.state-card:has-text("提交成功")')
  ok('匿名填写并提交普通问卷成功')
  await shot(page, '07-fill-success')

  // ---------- 统计页 ----------
  await page.goto(`${BASE}/surveys/${normalId}/stats`)
  await page.waitForSelector('.stat-card')
  await page.waitForTimeout(700)
  const canvasCount = await page.locator('.stat-card canvas').count()
  if (canvasCount < 2) fail(`统计图表 canvas 数量异常: ${canvasCount}`)
  ok(`统计页渲染正常，共 ${await page.locator('.stat-card').count()} 个题目统计、${canvasCount} 个图表`)
  await page.waitForTimeout(600)
  await shot(page, '08-stats')

  // ---------- 答卷明细 ----------
  await page.goto(`${BASE}/surveys/${normalId}/responses`)
  await page.waitForSelector('.el-table__row')
  ok('答卷明细列表显示 1 条答卷')
  await page.locator('.el-table__row').first().getByRole('button', { name: '查看' }).click()
  await page.waitForSelector('.detail-body')
  await page.waitForTimeout(400)
  ok('答卷详情抽屉打开并显示作答内容')
  await shot(page, '09-response-detail')
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)

  // ---------- 已有答卷限制 ----------
  await page.goto(`${BASE}/surveys/${normalId}/design`)
  await page.waitForSelector('.resp-alert')
  await page.locator('.q-card').first().click()
  await page.waitForTimeout(200)
  const deleteDisabled = await page.locator('.props-footer button:has-text("删除题目")').isDisabled()
  if (!deleteDisabled) fail('已有答卷时删除题目按钮应禁用')
  ok('已有答卷后编辑器提示限制且删除题目按钮禁用')
  // 隐藏第一题并保存
  await page.locator('.q-card').first().locator('.q-card-actions button').nth(1).click()
  await page.locator('.top-actions button:has-text("保存")').click()
  await page.waitForSelector('.el-message--success:has-text("保存成功")')
  await page.waitForTimeout(300)
  ok('已有答卷时隐藏题目并保存成功')
  await shot(page, '10-design-has-responses')

  // ---------- 删除有答卷的问卷始终可用 ----------
  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.el-table__row')
  const surveyRow = page.locator('.el-table__row').filter({ hasText: 'UI 冒烟测试问卷' }).first()
  await surveyRow.getByRole('button', { name: '更多' }).click()
  await page.waitForSelector('.el-dropdown-menu:visible')
  const delItem = page.locator('.el-dropdown-menu:visible .el-dropdown-menu__item:has-text("删除问卷")')
  const delDisabled = await delItem.evaluate(
    (el) => el.classList.contains('is-disabled') || el.getAttribute('aria-disabled') === 'true',
  )
  if (delDisabled) fail('有答卷时「删除问卷」菜单项不应被禁用')
  await delItem.click()
  await page.waitForSelector('.el-message-box')
  const confirmText = await page.locator('.el-message-box__message').innerText()
  if (!confirmText.includes('答卷')) fail(`删除已有答卷问卷时应提示会同时删除答卷: ${confirmText}`)
  await page.locator('.el-message-box__btns button:has-text("删除")').click()
  await page.waitForSelector('.el-message--success:has-text("已删除")')
  await page.waitForTimeout(500)
  const remainCount = await page.locator('.el-table__row').filter({ hasText: 'UI 冒烟测试问卷' }).count()
  if (remainCount !== 0) fail('删除后问卷仍出现在列表中')
  ok('已有答卷的问卷始终可以删除（二次确认提示同时删除答卷，列表已刷新）')

  // ---------- AI 点数、个人中心 ----------
  await page.goto(`${BASE}/account/ai-points`)
  await page.waitForSelector('.balance-value')
  await page.waitForTimeout(400)
  const balanceText = (await page.locator('.balance-value').innerText()).trim()
  if (balanceText !== '0') fail(`初始 AI 点数应为 0，实际 ${balanceText}`)
  ok('AI 点数页展示余额为 0 与空流水')
  await shot(page, '11-ai-points')
  await page.goto(`${BASE}/account`)
  await page.waitForSelector('.profile-card')
  ok('个人中心页面正常')
  await shot(page, '12-account')

  // ---------- 考试流程 ----------
  await page.goto(`${BASE}/surveys`)
  await page.waitForSelector('.create-btn')
  await page.locator('.create-btn').click()
  await page.waitForSelector('.type-cards')
  await page.locator('.type-card:has-text("考试")').click()
  await page.getByRole('button', { name: '创建并开始设计' }).click()
  await page.waitForURL(/\/surveys\/\d+\/design/)
  const examId = Number(page.url().match(/surveys\/(\d+)\/design/)[1])
  await page.waitForSelector('.palette')
  await page.locator('.title-input input').fill('UI 冒烟测试考试')
  ok(`创建考试并进入编辑器 (id=${examId})`)

  // 逐个添加考试题型并配置
  const examLabels = ['单选题', '多选题', '判断题', '填空题', '简答题']
  for (const label of examLabels) {
    await page.locator(`.palette-btn:has-text("${label}")`).first().click()
    await page.waitForTimeout(200)
    if (label === '单选题') {
      // 设置分值 10，选择第一个正确选项
      await fillNumber(page.locator('.props .field:has(label:has-text("分值")) .el-input-number input'), 10)
      await page.locator('.props .correct-list .el-radio').first().click()
      await page.locator('.props textarea[placeholder="提交后展示给考生"]').fill('基础题解析')
    } else if (label === '多选题') {
      await fillNumber(page.locator('.props .field:has(label:has-text("分值")) .el-input-number input'), 10)
      await page.locator('.props .correct-list .el-checkbox').first().click()
    } else if (label === '判断题') {
      await page.locator('.props .correct-list .el-radio').first().click()
    } else if (label === '填空题') {
      await page.locator('.props input[placeholder="标准答案"]').fill('北京')
    } else if (label === '简答题') {
      // 默认满分 10
    }
  }
  // 基础信息题（不计分）：单行文本（姓名，必答）、下拉选择（所属部门）、多行文本（备注）
  await page.locator('.palette-btn:has-text("单行文本")').first().click()
  await page.waitForTimeout(200)
  await page.locator('.props textarea[placeholder="请输入题干"]').fill('姓名')
  await page.locator('.props .field-inline .el-switch').first().click()
  await page.locator('.palette-btn:has-text("下拉选择")').first().click()
  await page.waitForTimeout(200)
  await page.locator('.props textarea[placeholder="请输入题干"]').fill('所属部门')
  await page.locator('.props .items-editor input[placeholder="选项1"]').fill('研发部')
  await page.locator('.props .items-editor input[placeholder="选项2"]').fill('市场部')
  await page.locator('.palette-btn:has-text("多行文本")').first().click()
  await page.waitForTimeout(200)
  await page.locator('.props textarea[placeholder="请输入题干"]').fill('备注')
  ok('考试支持添加基础信息题型（单行文本/下拉选择/多行文本）')
  await shot(page, '13-design-exam')

  // 设置：及格线为可选项（默认 0 不设及格线），这里设置及格线 20、限时 30 分钟
  await page.locator('.top-actions button:has-text("设置")').click()
  await page.waitForSelector('.settings-body')
  const passField = page.locator('.settings-body .field:has(label:has-text("及格线"))')
  const passLabel = await passField.locator('label').innerText()
  if (!passLabel.includes('可选')) fail(`及格线应标记为可选，实际标签: ${passLabel}`)
  const passInput = passField.locator('.el-input-number input')
  const passDefault = await passInput.inputValue()
  if (passDefault !== '0') fail(`新考试默认及格线应为 0（不设及格线），实际 ${passDefault}`)
  await fillNumber(page.locator('.settings-body .field:has(label:has-text("考试时长")) .el-input-number input'), 30)
  await fillNumber(passInput, 20)
  await page.getByRole('button', { name: '保存设置' }).click()
  await page.waitForSelector('.el-message--success:has-text("设置已保存")')
  await page.waitForTimeout(300)
  ok('考试设置保存成功')

  await page.locator('.top-actions button:has-text("保存")').click()
  await page.waitForSelector('.el-message--success:has-text("保存成功")')
  await page.waitForTimeout(300)
  await page.locator('.top-actions button:has-text("发布")').click()
  await page.waitForSelector('.el-message--success:has-text("发布成功")')
  await page.locator('.top-actions button:has-text("分享")').click()
  await page.waitForSelector('.qr-img')
  const examUrl = await page.locator('.share-link-row input').inputValue()
  await page.locator('.el-dialog__headerbtn').click()
  await page.waitForTimeout(300)
  ok('考试发布成功')

  // 考生作答
  await page.goto(examUrl)
  await page.waitForSelector('.exam-intro')
  await shot(page, '14-exam-intro')
  await page.getByRole('button', { name: '开始考试' }).click()
  await page.waitForSelector('.exam-bar')
  await page.waitForSelector('.qr-item')
  await shot(page, '15-exam-taking')
  // 作答：单选第一个、多选第一个、判断第一个、填空“北京”、简答
  const wraps = page.locator('.q-wrap')
  await wraps.nth(0).locator('.el-radio').first().click()
  await wraps.nth(1).locator('.el-checkbox').first().click()
  await wraps.nth(2).locator('.el-radio').first().click()
  await wraps.nth(3).locator('.blank-row input').first().fill('北京')
  await wraps.nth(4).locator('textarea').fill('这是简答题的回答内容')
  // 基础信息题：姓名（必答）、所属部门（下拉）、备注
  await wraps.nth(5).locator('input').first().fill('李四')
  await wraps.nth(6).locator('.el-select').click()
  await page.locator('.el-select-dropdown__item:visible').filter({ hasText: '研发部' }).first().click()
  await wraps.nth(7).locator('textarea').fill('备注信息')
  await page.locator('.page-actions .submit-btn').click()
  await page.waitForSelector('.el-message-box')
  await page.locator('.el-message-box__btns button:has-text("确定交卷")').click()
  await page.waitForURL(/\/result\//)
  const resultUrl = page.url()
  await page.waitForSelector('.score-card')
  await page.waitForTimeout(400)
  const resultText = await page.locator('body').innerText()
  if (!resultText.includes('待阅卷')) fail('结果页应显示待阅卷状态')
  if (!resultText.includes('答案回顾') && !resultText.includes('答题回顾')) fail('结果页缺少答题回顾')
  if (!resultText.includes('李四') || !resultText.includes('研发部') || !resultText.includes('备注信息')) fail('结果页未展示基础信息题作答')
  ok('考试作答（含基础信息题：姓名/部门/备注）、倒计时展示、交卷并跳转结果页（待阅卷）')
  await shot(page, '16-exam-result-pending')

  // 创建者阅卷
  await page.goto(`${BASE}/surveys/${examId}/responses`)
  await page.waitForSelector('.el-table__row')
  await page.locator('.el-table__row').first().getByRole('button', { name: '查看' }).click()
  await page.waitForSelector('.detail-body')
  await page.waitForSelector('.grade-box')
  await fillNumber(page.locator('.grade-box .el-input-number input'), 8)
  await page.locator('.grade-box textarea').fill('回答思路清晰')
  await shot(page, '17-grading-drawer')
  await page.getByRole('button', { name: '保存阅卷' }).click()
  await page.waitForSelector('.el-message--success:has-text("阅卷完成")')
  await page.waitForTimeout(400)
  ok('主观题阅卷保存成功')

  // 再次查看考生结果页（阅卷后应显示最终成绩）
  await page.goto(resultUrl)
  await page.waitForSelector('.score-card')
  await page.waitForTimeout(500)
  const finalText = await page.locator('.score-card').innerText()
  if (finalText.includes('待阅卷')) fail(`阅卷后结果页仍显示待阅卷: ${finalText}`)
  if (!finalText.includes('及格') && !finalText.includes('未及格')) fail(`阅卷后结果页缺少及格状态: ${finalText}`)
  ok('阅卷后考生结果页展示最终成绩与及格状态')
  await shot(page, '19-exam-result-graded')

  await page.goto(`${BASE}/surveys/${examId}/stats`)
  await page.waitForSelector('.stat-card')
  await page.waitForTimeout(900)
  const examCanvas = await page.locator('canvas').count()
  if (examCanvas < 2) fail('考试统计图表未渲染')
  ok('考试统计页渲染（概览、分数分布、各题统计）')
  await shot(page, '18-exam-stats')
} catch (e) {
  console.error('\n[UI TEST ERROR]', e.message)
  try {
    await page.screenshot({ path: path.join(SHOT_DIR, 'zz-error.png'), fullPage: false })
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
  console.log(process.exitCode ? '\nUI SMOKE FAILED' : '\nUI SMOKE PASSED')
}
