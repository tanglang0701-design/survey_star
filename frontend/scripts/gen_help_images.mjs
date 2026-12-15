// 生成帮助中心配图（SVG → PNG），输出到项目根目录 help/images/
// 用法：cd frontend && node scripts/gen_help_images.mjs
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { Resvg } from '@resvg/resvg-js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const OUT_DIR = path.resolve(__dirname, '../../help/images')
fs.mkdirSync(OUT_DIR, { recursive: true })

const FONT = "'Microsoft YaHei', 'PingFang SC', 'Noto Sans CJK SC', sans-serif"

const defs = `
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#5452d6"/><stop offset="1" stop-color="#8b5cf6"/>
    </linearGradient>
    <linearGradient id="g2" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#f59e0b"/><stop offset="1" stop-color="#f97316"/>
    </linearGradient>
    <filter id="shadow" x="-10%" y="-10%" width="120%" height="130%">
      <feDropShadow dx="0" dy="4" stdDeviation="8" flood-color="#4f46e5" flood-opacity="0.10"/>
    </filter>
  </defs>`

function render(name, width, height, body) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">${defs}${body}</svg>`
  const resvg = new Resvg(svg, {
    font: { loadSystemFonts: true, defaultFontFamily: 'Microsoft YaHei' },
    fitTo: { mode: 'width', value: width },
  })
  const png = resvg.render().asPng()
  fs.writeFileSync(path.join(OUT_DIR, name), png)
  console.log('generated help/images/' + name, png.length, 'bytes')
}

function flowImage(title, subtitle, nodes, accent = 'url(#g1)', outName = 'flow.png', height = 360) {
  const W = 1200
  const cardW = 196
  const gap = 26
  const totalW = nodes.length * cardW + (nodes.length - 1) * gap
  const startX = (W - totalW) / 2
  let body = `
    <rect width="${W}" height="${height}" rx="24" fill="#F6F7FE"/>
    <text x="48" y="58" font-family="${FONT}" font-size="26" font-weight="700" fill="#1f2430">${title}</text>
    <text x="48" y="88" font-family="${FONT}" font-size="14" fill="#667085">${subtitle}</text>`
  nodes.forEach((n, i) => {
    const x = startX + i * (cardW + gap)
    const y = 118
    const cx = x + cardW / 2
    const lines = Array.isArray(n.desc) ? n.desc : [n.desc]
    body += `
      <rect x="${x}" y="${y}" width="${cardW}" height="196" rx="18" fill="#ffffff" stroke="#E6E8F5" stroke-width="1.5" filter="url(#shadow)"/>
      <circle cx="${cx}" cy="${y + 40}" r="23" fill="${accent}"/>
      <text x="${cx}" y="${y + 47}" text-anchor="middle" font-family="${FONT}" font-size="20" font-weight="700" fill="#ffffff">${i + 1}</text>
      <text x="${cx}" y="${y + 96}" text-anchor="middle" font-family="${FONT}" font-size="18" font-weight="700" fill="#1f2430">${n.title}</text>
      ${lines
        .map(
          (ln, li) =>
            `<text x="${cx}" y="${y + 128 + li * 24}" text-anchor="middle" font-family="${FONT}" font-size="13.5" fill="#667085">${ln}</text>`,
        )
        .join('')}`
    if (i < nodes.length - 1) {
      const ax = x + cardW + gap / 2
      body += `<path d="M${ax - 7} ${y + 92} L${ax + 5} ${y + 102} L${ax - 7} ${y + 112}" fill="none" stroke="#A5AEE8" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>`
    }
  })
  render(outName, W, height, body)
}

// 1. 使用流程
flowImage(
  'surveyStar 使用流程',
  '从注册账号到收集数据，只需五个步骤',
  [
    { title: '注册登录', desc: ['创建 surveyStar 账号'] },
    { title: '新建问卷', desc: ['选择普通问卷、', '考试或网页'] },
    { title: '设计内容', desc: ['添加题型、配置属性', '并支持实时预览'] },
    { title: '发布分享', desc: ['复制链接或二维码', '分享给填写者'] },
    { title: '收集统计', desc: ['查看统计图表、阅卷', '并导出答卷'] },
  ],
  'url(#g1)',
  'workflow.png',
  360,
)

// 2. 考试与阅卷流程
flowImage(
  '考试与阅卷流程',
  '客观题自动判分，主观题由创建者人工阅卷',
  [
    { title: '开始考试', desc: ['服务端记录计时', '支持题目/选项乱序'] },
    { title: '限时作答', desc: ['倒计时结束后', '自动交卷'] },
    { title: '客观题判分', desc: ['提交后即时自动判分', '多选全对得满分'] },
    { title: '主观题阅卷', desc: ['创建者逐题打分', '并可填写评语'] },
    { title: '查看结果', desc: ['展示得分与及格状态', '可配置是否展示解析'] },
  ],
  'url(#g2)',
  'exam-flow.png',
  360,
)

// 3. 编辑器界面示意
function editorLayoutImage() {
  const W = 1200
  const H = 590
  const font = FONT
  let b = `
    <rect width="${W}" height="${H}" rx="24" fill="#F6F7FE"/>
    <text x="48" y="56" font-family="${font}" font-size="26" font-weight="700" fill="#1f2430">问卷编辑器界面</text>
    <text x="48" y="86" font-family="${font}" font-size="14" fill="#667085">左侧添加内容，中间拖拽排序，右侧配置当前题目的属性</text>

    <!-- 左侧 -->
    <rect x="44" y="112" width="260" height="436" rx="18" fill="#ffffff" stroke="#E6E8F5" stroke-width="1.5" filter="url(#shadow)"/>
    <circle cx="74" cy="146" r="14" fill="url(#g1)"/>
    <text x="74" y="151" text-anchor="middle" font-family="${font}" font-size="13" font-weight="700" fill="#fff">1</text>
    <text x="98" y="152" font-family="${font}" font-size="16" font-weight="700" fill="#1f2430">题型面板</text>`

  const leftGroups = [
    ['选择类', ['单选题', '多选题', '下拉选择']],
    ['文本类', ['填空题', '多行文本']],
    ['评分与时间', ['排序题', 'NPS量表', '日期时间']],
    ['矩阵与表格', ['矩阵填空', '矩阵单选', '表格填空']],
    ['结构组件', ['分页', '段落说明']],
  ]
  let ly = 180
  leftGroups.forEach(([g, items]) => {
    b += `<text x="64" y="${ly}" font-family="${font}" font-size="12" fill="#667085">${g}</text>`
    let lx = 64
    let rowY = ly + 14
    items.forEach((it) => {
      const w = 22 + it.length * 12.5
      if (lx + w > 288) {
        lx = 64
        rowY += 38
      }
      b += `<rect x="${lx}" y="${rowY}" width="${w}" height="28" rx="8" fill="#F7F8FF" stroke="#DDE0F5"/>`
      b += `<text x="${lx + w / 2}" y="${rowY + 19}" text-anchor="middle" font-family="${font}" font-size="12.5" fill="#475069">+ ${it}</text>`
      lx += w + 7
    })
    ly = rowY + 46
  })

  // 中间画布
  b += `
    <rect x="328" y="112" width="520" height="436" rx="18" fill="none" stroke="#E4E7F4" stroke-dasharray="6 6"/>
    <circle cx="364" cy="146" r="14" fill="url(#g1)"/>
    <text x="364" y="151" text-anchor="middle" font-family="${font}" font-size="13" font-weight="700" fill="#fff">2</text>
    <text x="388" y="152" font-family="${font}" font-size="16" font-weight="700" fill="#1f2430">题目画布（拖拽排序）</text>`

  const cards = [
    ['Q1 · 单选', '您的性别', '必答', ['男', '女', '保密'], true],
    ['Q2 · 多选', '您感兴趣的内容', '', ['阅读', '运动', '音乐'], false],
    ['Q3 · 填空', '您的建议', '', [], false],
  ]
  let cy = 180
  cards.forEach(([tag, title, req, opts, active]) => {
    b += `<rect x="352" y="${cy}" width="472" height="${opts.length ? 118 : 82}" rx="14" fill="#ffffff" stroke="${active ? '#6366f1' : '#E6E8F5'}" stroke-width="${active ? 2 : 1.5}"/>`
    b += `<text x="372" y="${cy + 28}" font-family="${font}" font-size="12" font-weight="700" fill="#5452d6">${tag}</text>`
    if (req) {
      b += `<rect x="${372 + tag.length * 12 + 22}" y="${cy + 14}" width="38" height="20" rx="6" fill="#FEE2E2"/><text x="${372 + tag.length * 12 + 41}" y="${cy + 28}" text-anchor="middle" font-family="${font}" font-size="11" fill="#DC2626">必答</text>`
    }
    b += `<text x="372" y="${cy + 54}" font-family="${font}" font-size="15.5" font-weight="600" fill="#1f2430">${title}</text>`
    let ox = 372
    opts.forEach((o) => {
      const w = 22 + o.length * 15
      b += `<rect x="${ox}" y="${cy + 72}" width="${w}" height="26" rx="7" fill="#F4F5FA"/><text x="${ox + w / 2}" y="${cy + 89}" text-anchor="middle" font-family="${font}" font-size="12" fill="#667085">${o}</text>`
      ox += w + 8
    })
    cy += (opts.length ? 118 : 82) + 14
  })

  // 右侧属性
  b += `
    <rect x="872" y="112" width="284" height="436" rx="18" fill="#ffffff" stroke="#E6E8F5" stroke-width="1.5" filter="url(#shadow)"/>
    <circle cx="902" cy="146" r="14" fill="url(#g1)"/>
    <text x="902" y="151" text-anchor="middle" font-family="${font}" font-size="13" font-weight="700" fill="#fff">3</text>
    <text x="926" y="152" font-family="${font}" font-size="16" font-weight="700" fill="#1f2430">属性面板</text>

    <text x="896" y="196" font-family="${font}" font-size="12.5" font-weight="600" fill="#475069">题干 *</text>
    <rect x="896" y="206" width="236" height="52" rx="9" fill="#F7F8FB" stroke="#E4E7F0"/>
    <text x="908" y="228" font-family="${font}" font-size="13.5" fill="#1f2430">您的性别</text>
    <text x="908" y="247" font-family="${font}" font-size="13.5" fill="#1f2430"></text>

    <text x="896" y="286" font-family="${font}" font-size="12.5" font-weight="600" fill="#475069">选项</text>
    ${['男', '女', '保密']
      .map(
        (o, i) =>
          `<rect x="896" y="${298 + i * 42}" width="236" height="34" rx="8" fill="#F7F8FB" stroke="#E4E7F0"/>
           <circle cx="912" cy="${315 + i * 42}" r="7" fill="#E6E8F5"/>
           <text x="928" y="${320 + i * 42}" font-family="${font}" font-size="13" fill="#1f2430">${o}</text>`,
      )
      .join('')}

    <rect x="896" y="440" width="236" height="42" rx="10" fill="#EEF0FF"/>
    <circle cx="918" cy="461" r="9" fill="#6366f1"/>
    <circle cx="918" cy="461" r="3.5" fill="#fff"/>
    <text x="936" y="466" font-family="${font}" font-size="13.5" font-weight="600" fill="#475069">设为必答题</text>

    <rect x="896" y="494" width="236" height="34" rx="9" fill="#ffffff" stroke="#E4E7F0"/>
    <text x="1014" y="516" text-anchor="middle" font-family="${font}" font-size="12.5" fill="#475069">隐藏题目 · 复制 · 删除</text>`

  render('editor-layout.png', W, H, b)
}
editorLayoutImage()
