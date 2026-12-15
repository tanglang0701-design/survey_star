export type SurveyType = 'normal' | 'exam' | 'webpage'
export type SurveyStatus = 'draft' | 'published' | 'closed'

export interface QItem {
  id: string
  label: string
  is_hidden?: boolean
}

export interface ColumnItem extends QItem {
  options?: QItem[]
}

export interface BlankItem {
  id: string
  placeholder?: string
  answer?: string
  match?: 'exact' | 'contains'
  ignore_case?: boolean
  score?: number
}

export interface Question {
  id: number | null
  survey_id?: number
  type: string
  title: string
  description: string
  required: boolean
  is_hidden: boolean
  position?: number
  config: Record<string, any>
  score: number
  correct_answer: Record<string, any> | null
  analysis: string
  _key?: string
}

export interface SurveySummary {
  id: number
  type: SurveyType
  title: string
  description: string
  status: SurveyStatus
  slug: string
  settings: Record<string, any>
  published_at: string | null
  closed_at: string | null
  created_at: string | null
  updated_at: string | null
  response_count: number
}

export interface SurveyDetail extends SurveySummary {
  questions: Question[]
  has_responses: boolean
  used_ids: string[]
  total_score: number
}

export interface UserInfo {
  id: number
  username: string
  nickname: string
  status: string
  created_at: string | null
}
