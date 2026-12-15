import type { Question, SurveyType } from '@/types'

export function newId(prefix = 'id'): string {
  if (typeof crypto !== 'undefined' && (crypto as any).randomUUID) {
    return `${prefix}_${(crypto as any).randomUUID().replace(/-/g, '').slice(0, 12)}`
  }
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36).slice(-4)}`
}

export interface PaletteItem {
  type: string
  label: string
  desc?: string
}

export interface PaletteGroup {
  group: string
  items: PaletteItem[]
}

export const PALETTE: Record<SurveyType, PaletteGroup[]> = {
  normal: [
    {
      group: '选择类',
      items: [
        { type: 'single_choice', label: '单选题' },
        { type: 'multi_choice', label: '多选题' },
        { type: 'dropdown', label: '下拉选择' },
      ],
    },
    {
      group: '文本类',
      items: [
        { type: 'fill_blank', label: '填空题' },
        { type: 'textarea', label: '多行文本' },
      ],
    },
    {
      group: '评分与时间',
      items: [
        { type: 'ranking', label: '排序题' },
        { type: 'nps', label: 'NPS量表' },
        { type: 'datetime', label: '日期时间' },
      ],
    },
    {
      group: '矩阵与表格',
      items: [
        { type: 'matrix_fill', label: '矩阵填空' },
        { type: 'matrix_single', label: '矩阵单选' },
        { type: 'matrix_multi', label: '矩阵多选' },
        { type: 'table_fill', label: '表格填空' },
        { type: 'table_dropdown', label: '表格下拉' },
      ],
    },
    {
      group: '结构组件',
      items: [
        { type: 'page_break', label: '分页' },
        { type: 'paragraph', label: '段落说明' },
      ],
    },
  ],
  exam: [
    {
      group: '客观题',
      items: [
        { type: 'single_choice', label: '单选题' },
        { type: 'multi_choice', label: '多选题' },
        { type: 'true_false', label: '判断题' },
      ],
    },
    {
      group: '填空题',
      items: [{ type: 'fill_blank', label: '填空题' }],
    },
    {
      group: '主观题',
      items: [{ type: 'essay', label: '简答题' }],
    },
    {
      group: '基础信息（不计分）',
      items: [
        { type: 'text_input', label: '单行文本' },
        { type: 'dropdown', label: '下拉选择' },
        { type: 'textarea', label: '多行文本' },
      ],
    },
  ],
  // 网页类型使用整份 HTML 编辑（见 SurveyDesignView 的 HTML 编辑器），不再使用区块拼装
  webpage: [],
}

function opt(label: string) {
  return { id: newId('o'), label, is_hidden: false }
}

export function createQuestion(type: string, surveyType: SurveyType): Question {
  const base: Question = {
    id: null,
    type,
    title: '',
    description: '',
    required: false,
    is_hidden: false,
    config: {},
    score: 0,
    correct_answer: null,
    analysis: '',
    _key: newId('q'),
  }
  switch (type) {
    case 'single_choice':
      base.title = '单选题'
      base.config = {
        options: surveyType === 'exam' ? ['A', 'B', 'C', 'D'].map((x) => opt(x)) : [opt('选项1'), opt('选项2')],
      }
      break
    case 'multi_choice':
      base.title = '多选题'
      base.config = {
        options:
          surveyType === 'exam' ? ['A', 'B', 'C', 'D'].map((x) => opt(x)) : [opt('选项1'), opt('选项2'), opt('选项3')],
      }
      break
    case 'dropdown':
      base.title = '下拉选择题'
      base.config = { options: [opt('选项1'), opt('选项2'), opt('选项3')] }
      break
    case 'true_false':
      base.title = '判断题'
      base.config = {
        options: [
          { id: 'true', label: '正确', is_hidden: false },
          { id: 'false', label: '错误', is_hidden: false },
        ],
      }
      base.score = 5
      break
    case 'fill_blank':
      if (surveyType === 'exam') {
        base.title = '填空题'
        base.config = {
          blanks: [{ id: newId('b'), placeholder: '第 1 空', answer: '', match: 'exact', ignore_case: false, score: 5 }],
        }
        base.score = 5
      } else {
        base.title = '填空题'
        base.config = { max_length: 500, placeholder: '' }
      }
      break
    case 'textarea':
      base.title = '多行文本题'
      base.config = { max_length: 2000, placeholder: '' }
      break
    case 'text_input':
      base.title = '单行文本'
      base.config = { max_length: 200, placeholder: '' }
      break
    case 'essay':
      base.title = '简答题'
      base.config = { max_length: 5000, placeholder: '请输入你的答案' }
      base.score = 10
      break
    case 'ranking':
      base.title = '排序题'
      base.config = { options: [opt('选项1'), opt('选项2'), opt('选项3')] }
      break
    case 'nps':
      base.title = '您向朋友推荐我们的可能性有多大？'
      base.config = { min_label: '完全不推荐', max_label: '非常推荐' }
      break
    case 'datetime':
      base.title = '日期时间'
      base.config = { mode: 'date', min: '', max: '' }
      break
    case 'matrix_fill':
      base.title = '矩阵填空题'
      base.config = {
        rows: [
          { id: newId('r'), label: '行1', is_hidden: false },
          { id: newId('r'), label: '行2', is_hidden: false },
        ],
        columns: [
          { id: newId('c'), label: '列1', is_hidden: false },
          { id: newId('c'), label: '列2', is_hidden: false },
        ],
      }
      break
    case 'matrix_single':
      base.title = '矩阵单选题'
      base.config = {
        rows: [
          { id: newId('r'), label: '行1', is_hidden: false },
          { id: newId('r'), label: '行2', is_hidden: false },
        ],
        options: [
          { id: newId('c'), label: '选项1', is_hidden: false },
          { id: newId('c'), label: '选项2', is_hidden: false },
        ],
      }
      break
    case 'matrix_multi':
      base.title = '矩阵多选题'
      base.config = {
        rows: [
          { id: newId('r'), label: '行1', is_hidden: false },
          { id: newId('r'), label: '行2', is_hidden: false },
        ],
        options: [
          { id: newId('c'), label: '选项1', is_hidden: false },
          { id: newId('c'), label: '选项2', is_hidden: false },
        ],
      }
      break
    case 'table_fill':
      base.title = '表格填空题'
      base.config = {
        rows: [{ id: newId('r'), label: '第一行', is_hidden: false }],
        columns: [
          { id: newId('c'), label: '列1', is_hidden: false },
          { id: newId('c'), label: '列2', is_hidden: false },
        ],
      }
      break
    case 'table_dropdown':
      base.title = '表格下拉题'
      base.config = {
        rows: [{ id: newId('r'), label: '第一行', is_hidden: false }],
        columns: [
          {
            id: newId('c'),
            label: '列1',
            is_hidden: false,
            options: [opt('选项1'), opt('选项2')],
          },
          {
            id: newId('c'),
            label: '列2',
            is_hidden: false,
            options: [opt('选项1'), opt('选项2')],
          },
        ],
      }
      break
    case 'page_break':
      base.title = ''
      base.config = {}
      break
    case 'paragraph':
      base.title = '<p>请输入说明文字</p>'
      base.config = {}
      break
    case 'heading':
      base.title = '标题文字'
      base.config = { level: 2 }
      break
    case 'richtext':
      base.title = '<p>请输入富文本内容</p>'
      base.config = {}
      break
    case 'image':
      base.title = ''
      base.config = { url: '', alt: '' }
      break
    case 'button':
      base.title = '按钮文字'
      base.config = { url: '', new_window: false }
      break
    case 'divider':
      base.title = ''
      base.config = {}
      break
  }
  return base
}

export function localizeQuestion(raw: any): Question {
  return {
    ...raw,
    title: raw.title || '',
    description: raw.description || '',
    required: !!raw.required,
    is_hidden: !!raw.is_hidden,
    config: JSON.parse(JSON.stringify(raw.config || {})),
    score: Number(raw.score || 0),
    correct_answer: raw.correct_answer ? JSON.parse(JSON.stringify(raw.correct_answer)) : null,
    analysis: raw.analysis || '',
    _key: newId('q'),
  }
}

/** 编辑器内复制题目：深拷贝并生成全新的选项/行列/填空 ID */
export function cloneQuestion(q: Question): Question {
  const copy: Question = JSON.parse(JSON.stringify(q))
  const mapping: Record<string, string> = {}
  const regen = (items: any[] | undefined, prefix: string, keep = false): any[] => {
    return (items || []).map((it) => {
      const n = { ...it }
      if (!keep) {
        const old = it.id
        n.id = newId(prefix)
        if (old) mapping[old] = n.id
      }
      return n
    })
  }
  const keep = q.type === 'true_false'
  if (['single_choice', 'multi_choice', 'dropdown', 'ranking', 'matrix_single', 'matrix_multi'].includes(q.type)) {
    copy.config.options = regen(copy.config.options, 'o', keep)
  }
  if (copy.config.rows) copy.config.rows = regen(copy.config.rows, 'r')
  if (copy.config.columns) {
    const rawCols = copy.config.columns
    copy.config.columns = regen(rawCols, 'c')
    if (q.type === 'table_dropdown') {
      copy.config.columns = copy.config.columns.map((col: any, i: number) => ({
        ...col,
        options: regen(rawCols[i]?.options, 'o'),
      }))
    }
  }
  if (Array.isArray(copy.config.blanks)) {
    copy.config.blanks = copy.config.blanks.map((b: any) => ({ ...b, id: newId('b') }))
  }
  if (copy.correct_answer && copy.correct_answer.answer !== undefined && !keep) {
    const ans = copy.correct_answer.answer
    if (Array.isArray(ans)) {
      copy.correct_answer.answer = ans.map((x: string) => mapping[x] || x)
    } else if (typeof ans === 'string') {
      copy.correct_answer.answer = mapping[ans] || ans
    }
  }
  copy.id = null
  copy._key = newId('q')
  return copy
}
