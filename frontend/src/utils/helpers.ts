import DOMPurify from 'dompurify'
import type { Question } from '@/types'

export const TYPE_LABELS: Record<string, string> = {
  single_choice: '单选',
  multi_choice: '多选',
  dropdown: '下拉选择',
  fill_blank: '填空',
  textarea: '多行文本',
  ranking: '排序',
  nps: 'NPS量表',
  datetime: '日期时间',
  matrix_fill: '矩阵填空',
  matrix_single: '矩阵单选',
  matrix_multi: '矩阵多选',
  table_fill: '表格填空',
  table_dropdown: '表格下拉',
  page_break: '分页',
  paragraph: '段落说明',
  true_false: '判断',
  essay: '简答',
  text_input: '单行文本',
  heading: '标题',
  richtext: '富文本',
  image: '图片',
  button: '按钮',
  divider: '分割线',
}

export const SURVEY_TYPE_LABELS: Record<string, string> = {
  normal: '普通问卷',
  exam: '考试',
  webpage: '网页',
}

export const STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  published: '已发布',
  closed: '已关闭',
}

export const STATUS_TAG_TYPES: Record<string, string> = {
  draft: 'info',
  published: 'success',
  closed: 'warning',
}

export const RESPONSE_STATUS_LABELS: Record<string, string> = {
  in_progress: '作答中',
  submitted: '已提交',
  grading: '待阅卷',
  graded: '已阅卷',
  expired: '超时未交',
}

export const RESPONSE_STATUS_TAG_TYPES: Record<string, string> = {
  in_progress: 'info',
  submitted: 'success',
  grading: 'warning',
  graded: 'success',
  expired: 'danger',
}

export const STRUCTURAL_TYPES = new Set(['page_break', 'paragraph'])
export const BLOCK_TYPES = new Set(['heading', 'richtext', 'image', 'button', 'divider'])
export const NON_ANSWERABLE_TYPES = new Set([
  'page_break',
  'paragraph',
  'heading',
  'richtext',
  'image',
  'button',
  'divider',
])
export const CHOICE_TYPES = new Set(['single_choice', 'multi_choice', 'dropdown', 'ranking'])
export const EXAM_QUESTION_TYPES = new Set(['single_choice', 'multi_choice', 'true_false', 'fill_blank', 'essay'])
// 考试中的基础信息题型（不计分、无正确答案）
export const EXAM_BASIC_TYPES = new Set(['text_input', 'dropdown', 'textarea'])
// 考试中参与计分的题型
export const EXAM_GRADED_TYPES = new Set(['single_choice', 'multi_choice', 'true_false', 'fill_blank', 'essay'])

export function stripHtml(html: string | null | undefined): string {
  if (!html) return ''
  return html.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim()
}

export function sanitizeHtml(html: string | null | undefined): string {
  return DOMPurify.sanitize(html || '')
}

export function getQKey(q: Question): string {
  return q._key ? q._key : String(q.id)
}

export function isAnswerEmpty(q: Question, val: any): boolean {
  if (val === undefined || val === null) return true
  switch (q.type) {
    case 'single_choice':
    case 'dropdown':
    case 'true_false':
      return val === ''
    case 'multi_choice':
    case 'ranking':
      return !Array.isArray(val) || val.length === 0
    case 'fill_blank':
    case 'textarea':
    case 'essay':
    case 'text_input':
    case 'datetime':
      if (typeof val === 'string') return val.trim() === ''
      if (typeof val === 'object') return Object.values(val).every((v) => !String(v || '').trim())
      return false
    case 'nps':
      return val === ''
    case 'matrix_fill':
    case 'matrix_single':
    case 'matrix_multi':
    case 'table_fill':
    case 'table_dropdown':
      return typeof val !== 'object' || Object.keys(val).length === 0
    default:
      return false
  }
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return '-'
  const d = new Date(iso)
  if (isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function fmtDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '-'
  const s = Math.max(0, Math.round(seconds))
  const m = Math.floor(s / 60)
  const r = s % 60
  if (m >= 60) {
    const h = Math.floor(m / 60)
    return `${h}小时${m % 60}分${r}秒`
  }
  return m > 0 ? `${m}分${r}秒` : `${r}秒`
}

export function fmtScore(v: number | null | undefined): string {
  if (v === null || v === undefined) return '-'
  return Number.isInteger(v) ? String(v) : String(Math.round(v * 100) / 100)
}

/** 将作答内容格式化为可读文本（用于统计文本、答卷详情、结果页） */
export function formatAnswer(q: Question, answer: any, opts?: { includeBlankLabels?: boolean }): string {
  if (answer === null || answer === undefined || answer === '') return ''
  const cfg = q.config || {}
  const optLabel = (id: string) => (cfg.options || []).find((o: any) => o.id === id)?.label ?? id
  switch (q.type) {
    case 'single_choice':
    case 'dropdown':
    case 'true_false':
      return String(optLabel(answer))
    case 'multi_choice':
      return Array.isArray(answer) ? answer.map((x: string) => optLabel(x)).join('、') : String(answer)
    case 'ranking':
      return Array.isArray(answer) ? answer.map((x: string) => optLabel(x)).join(' > ') : String(answer)
    case 'fill_blank':
      if (Array.isArray(cfg.blanks)) {
        if (typeof answer !== 'object' || answer === null) return String(answer)
        return (cfg.blanks as any[])
          .map((b, i) => `空${i + 1}：${answer[b.id] ?? ''}`)
          .join('；')
      }
      return String(answer)
    case 'nps':
      return `${answer} 分`
    case 'datetime':
      return String(answer)
    case 'matrix_fill':
    case 'table_fill': {
      if (typeof answer !== 'object' || !answer) return ''
      const rows = cfg.rows || []
      const cols = cfg.columns || []
      const parts: string[] = []
      for (const r of rows) {
        const rv = answer[r.id]
        if (!rv) continue
        for (const c of cols) {
          if (rv[c.id]) parts.push(`${r.label}-${c.label}：${rv[c.id]}`)
        }
      }
      return parts.join('；')
    }
    case 'matrix_single':
    case 'matrix_multi': {
      if (typeof answer !== 'object' || !answer) return ''
      const rows = cfg.rows || []
      const parts: string[] = []
      for (const r of rows) {
        const rv = answer[r.id]
        if (rv === undefined || rv === null) continue
        if (Array.isArray(rv)) {
          if (rv.length) parts.push(`${r.label}：${rv.map((x: string) => optLabel(x)).join('、')}`)
        } else {
          parts.push(`${r.label}：${optLabel(rv)}`)
        }
      }
      return parts.join('；')
    }
    case 'table_dropdown': {
      if (typeof answer !== 'object' || !answer) return ''
      const rows = cfg.rows || []
      const cols = cfg.columns || []
      const parts: string[] = []
      for (const r of rows) {
        const rv = answer[r.id]
        if (!rv) continue
        for (const c of cols) {
          const val = rv[c.id]
          if (!val) continue
          const ol = (c.options || []).find((o: any) => o.id === val)?.label ?? val
          parts.push(`${r.label}-${c.label}：${ol}`)
        }
      }
      return parts.join('；')
    }
    case 'essay':
    case 'textarea':
    case 'text_input':
      return String(answer)
    default:
      return typeof answer === 'string' ? answer : JSON.stringify(answer)
  }
}

/** 考试题的正确答案可读文本 */
export function formatCorrectAnswer(q: Question): string {
  const ca = q.correct_answer
  const cfg = q.config || {}
  if (q.type === 'fill_blank') {
    if (ca && Array.isArray(ca.blanks)) {
      return (ca.blanks as any[])
        .map((b, i) => {
          const rule = b.match === 'contains' ? '包含匹配' : '精确匹配'
          const ic = b.ignore_case ? '，忽略大小写' : ''
          return `空${i + 1}：${b.answer}（${rule}${ic}）`
        })
        .join('；')
    }
    return ''
  }
  if (!ca || ca.answer === undefined || ca.answer === null) return ''
  const optLabel = (id: string) => (cfg.options || []).find((o: any) => o.id === id)?.label ?? id
  if (q.type === 'multi_choice') {
    return Array.isArray(ca.answer) ? ca.answer.map((x: string) => optLabel(x)).join('、') : String(ca.answer)
  }
  if (q.type === 'single_choice' || q.type === 'true_false') {
    return String(optLabel(ca.answer))
  }
  return String(ca.answer)
}

export function copyText(text: string): Promise<void> {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text)
  }
  return new Promise((resolve, reject) => {
    try {
      const ta = document.createElement('textarea')
      ta.value = text
      ta.style.position = 'fixed'
      ta.style.opacity = '0'
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      ta.remove()
      resolve()
    } catch (e) {
      reject(e)
    }
  })
}
