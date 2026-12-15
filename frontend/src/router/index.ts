import { createRouter, createWebHistory } from 'vue-router'
import { TOKEN_KEY } from '@/api/http'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { public: true, guestOnly: true } },
    { path: '/register', name: 'register', component: () => import('@/views/RegisterView.vue'), meta: { public: true, guestOnly: true } },
    {
      path: '/',
      component: () => import('@/layouts/CreatorLayout.vue'),
      redirect: '/surveys',
      children: [
        { path: 'agent', name: 'agent', component: () => import('@/views/AgentView.vue'), meta: { title: 'AI 助手' } },
        { path: 'agent/:threadId', name: 'agent-thread', component: () => import('@/views/AgentView.vue'), meta: { title: 'AI 助手' } },
        { path: 'surveys', name: 'surveys', component: () => import('@/views/SurveysView.vue'), meta: { title: '我的问卷' } },
        { path: 'surveys/:id/design', name: 'design', component: () => import('@/views/SurveyDesignView.vue'), meta: { title: '问卷设计' } },
        { path: 'surveys/:id/stats', name: 'stats', component: () => import('@/views/StatsView.vue'), meta: { title: '数据统计' } },
        { path: 'surveys/:id/responses', name: 'responses', component: () => import('@/views/ResponsesView.vue'), meta: { title: '答卷明细' } },
        { path: 'account', name: 'account', component: () => import('@/views/AccountView.vue'), meta: { title: '个人中心' } },
        { path: 'account/ai-points', name: 'ai-points', component: () => import('@/views/AiPointsView.vue'), meta: { title: 'AI 点数' } },
        { path: 'account/tokens', name: 'api-tokens', component: () => import('@/views/ApiTokensView.vue'), meta: { title: 'API Token' } },
      ],
    },
    { path: '/help', name: 'help', component: () => import('@/views/HelpView.vue'), meta: { public: true, title: '帮助中心' } },
    { path: '/help/:slug', name: 'help-doc', component: () => import('@/views/HelpView.vue'), meta: { public: true, title: '帮助中心' } },
    { path: '/f/:slug', name: 'fill', component: () => import('@/views/FillView.vue'), meta: { public: true } },
    { path: '/f/:slug/result/:token', name: 'result', component: () => import('@/views/ResultView.vue'), meta: { public: true } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { public: true } },
  ],
})

router.beforeEach((to) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (to.meta.guestOnly && token) {
    return { path: '/surveys' }
  }
  if (!to.meta.public && !token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (to.meta.title) {
    document.title = `${to.meta.title} - surveyStar`
  }
  return true
})

export default router
