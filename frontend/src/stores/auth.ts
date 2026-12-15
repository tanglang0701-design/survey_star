import { defineStore } from 'pinia'
import { ref } from 'vue'
import { authApi, type LoginResult } from '@/api'
import { TOKEN_KEY } from '@/api/http'
import type { UserInfo } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem(TOKEN_KEY) || '')
  const user = ref<UserInfo | null>(null)

  function setAuth(res: LoginResult) {
    token.value = res.access_token
    user.value = res.user
    localStorage.setItem(TOKEN_KEY, res.access_token)
  }

  async function fetchMe() {
    if (!token.value) return null
    try {
      user.value = await authApi.me()
      return user.value
    } catch {
      logout()
      return null
    }
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem(TOKEN_KEY)
  }

  return { token, user, setAuth, fetchMe, logout }
})
