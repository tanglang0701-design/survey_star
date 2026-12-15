import http from './http'

export interface LoginResult {
  access_token: string
  token_type: string
  user: {
    id: number
    username: string
    nickname: string
    status: string
    created_at: string | null
  }
}

export const authApi = {
  register: (data: { username: string; password: string; nickname?: string }) =>
    http.post<LoginResult>('/auth/register', data).then((r) => r.data),
  login: (data: { username: string; password: string }) =>
    http.post<LoginResult>('/auth/login', data).then((r) => r.data),
  me: () => http.get('/auth/me').then((r) => r.data),
  changePassword: (data: { old_password: string; new_password: string }) =>
    http.put('/auth/password', data).then((r) => r.data),
}

export const tokensApi = {
  list: () => http.get('/auth/tokens').then((r) => r.data),
  create: (data: { name: string; expires_in_days: number }) =>
    http.post('/auth/tokens', data).then((r) => r.data),
  revoke: (id: number) => http.delete(`/auth/tokens/${id}`).then((r) => r.data),
}

export const surveyApi = {
  list: (params: Record<string, any>) => http.get('/surveys', { params }).then((r) => r.data),
  create: (data: { type: string; title?: string }) => http.post('/surveys', data).then((r) => r.data),
  get: (id: number) => http.get(`/surveys/${id}`).then((r) => r.data),
  update: (id: number, data: Record<string, any>) =>
    http.put(`/surveys/${id}`, data).then((r) => r.data),
  saveDesign: (id: number, questions: any[]) =>
    http.put(`/surveys/${id}/design`, { questions }).then((r) => r.data),
  getPage: (id: number) => http.get(`/surveys/${id}/page`).then((r) => r.data),
  updatePage: (id: number, html: string) =>
    http.put(`/surveys/${id}/page`, { html }).then((r) => r.data),
  publish: (id: number) => http.post(`/surveys/${id}/publish`).then((r) => r.data),
  close: (id: number) => http.post(`/surveys/${id}/close`).then((r) => r.data),
  reopen: (id: number) => http.post(`/surveys/${id}/reopen`).then((r) => r.data),
  duplicate: (id: number) => http.post(`/surveys/${id}/duplicate`).then((r) => r.data),
  remove: (id: number) => http.delete(`/surveys/${id}`).then((r) => r.data),
  stats: (id: number) => http.get(`/surveys/${id}/stats`).then((r) => r.data),
  responses: (id: number, params: Record<string, any>) =>
    http.get(`/surveys/${id}/responses`, { params }).then((r) => r.data),
  responseDetail: (id: number, rid: number) =>
    http.get(`/surveys/${id}/responses/${rid}`).then((r) => r.data),
  grade: (id: number, rid: number, grades: any[]) =>
    http.post(`/surveys/${id}/responses/${rid}/grade`, { grades }).then((r) => r.data),
  deleteResponse: (id: number, rid: number) =>
    http.delete(`/surveys/${id}/responses/${rid}`).then((r) => r.data),
  exportFile: async (id: number, format: 'xlsx' | 'csv') => {
    const resp = await http.get(`/surveys/${id}/export`, {
      params: { format },
      responseType: 'blob',
    })
    const blob = new Blob([resp.data])
    const disposition: string = resp.headers['content-disposition'] || ''
    let filename = `答卷.${format}`
    const m = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
    if (m) {
      try {
        filename = decodeURIComponent(m[1])
      } catch {
        /* ignore */
      }
    }
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 3000)
  },
}

export const publicApi = {
  getSurvey: (slug: string) => http.get(`/public/surveys/${slug}`).then((r) => r.data),
  getPageHtml: (slug: string) =>
    http.get(`/public/surveys/${slug}/html`, { responseType: 'text' }).then((r) => r.data as string),
  startAttempt: (slug: string) => http.post(`/public/surveys/${slug}/attempts`).then((r) => r.data),
  submit: (slug: string, data: Record<string, any>) =>
    http.post(`/public/surveys/${slug}/submit`, data).then((r) => r.data),
  result: (token: string) => http.get(`/public/responses/${token}/result`).then((r) => r.data),
}

export const aiPointsApi = {
  account: () => http.get('/ai-points/account').then((r) => r.data),
  transactions: (params: Record<string, any>) =>
    http.get('/ai-points/transactions', { params }).then((r) => r.data),
}

export const helpApi = {
  list: () => http.get('/help/docs').then((r) => r.data),
  get: (slug: string) => http.get(`/help/docs/${slug}`).then((r) => r.data),
}
