import axios, { AxiosError } from 'axios'

export const TOKEN_KEY = 'surveystar_token'

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 60000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (resp) => resp,
  (err: AxiosError<any>) => {
    const status = err.response?.status
    const detail = err.response?.data?.detail
    let message = '请求失败，请稍后重试'
    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail) && detail.length) {
      message = detail.map((d: any) => d.msg || String(d)).join('；')
    } else if (err.code === 'ECONNABORTED') {
      message = '请求超时，请检查网络后重试'
    } else if (!err.response) {
      message = '无法连接服务器，请确认后端服务已启动'
    }
    if (status === 401 && !location.pathname.startsWith('/login') && !location.pathname.startsWith('/register') && !location.pathname.startsWith('/f/')) {
      localStorage.removeItem(TOKEN_KEY)
      const redirect = encodeURIComponent(location.pathname + location.search)
      location.href = `/login?redirect=${redirect}`
    }
    return Promise.reject(new Error(message))
  },
)

export default http
