<template>
  <div class="fill-page" :class="'mode-' + (survey?.type || 'loading')">
    <header v-if="!isWebpage" class="fill-top">
      <LogoBrand :size="17" />
      <router-link to="/login" class="top-link">创建我的问卷</router-link>
    </header>

    <main v-if="!isWebpage" class="fill-main">
      <!-- 加载中 -->
      <div v-if="loading" class="card fill-skeleton">
        <el-skeleton :rows="6" animated />
      </div>

      <!-- 加载失败 / 不可用 -->
      <div v-else-if="errorMsg" class="card state-card">
        <div class="state-icon warn"><el-icon :size="34"><Warning /></el-icon></div>
        <h2>无法访问</h2>
        <p class="muted">{{ errorMsg }}</p>
        <el-button type="primary" plain @click="load">重新加载</el-button>
      </div>

      <!-- 普通问卷提交成功 -->
      <div v-else-if="viewState === 'success'" class="card state-card">
        <div class="state-icon ok"><el-icon :size="36"><CircleCheck /></el-icon></div>
        <h2>提交成功</h2>
        <p class="success-text">{{ successText }}</p>
        <div class="muted small">你的答卷已成功提交，感谢参与！</div>
      </div>

      <!-- 普通问卷填写 -->
      <template v-else-if="survey && survey.type === 'normal' && viewState === 'form'">
        <div class="card fill-header">
          <h1>{{ survey.title }}</h1>
          <p v-if="survey.description" class="fill-desc">{{ survey.description }}</p>
        </div>
        <SurveyRenderer
          ref="rendererRef"
          v-model:answers="answers"
          :questions="survey.questions"
          survey-type="normal"
          :submitting="submitting"
          @submit="submitNormal"
        />
      </template>

      <!-- 考试：开始页 -->
      <template v-else-if="survey && survey.type === 'exam' && viewState === 'exam-intro'">
        <div class="card exam-intro">
          <div class="exam-badge">考试</div>
          <h1>{{ survey.title }}</h1>
          <p v-if="survey.description" class="fill-desc">{{ survey.description }}</p>
          <div class="exam-meta">
            <div class="meta-item">
              <div class="meta-val">{{ examQuestionCount }}</div>
              <div class="meta-label">题目数</div>
            </div>
            <div class="meta-item">
              <div class="meta-val">{{ fmtScore(examTotalScore) }}</div>
              <div class="meta-label">试卷总分</div>
            </div>
            <div class="meta-item">
              <div class="meta-val">{{ examDuration ? examDuration + ' 分钟' : '不限时' }}</div>
              <div class="meta-label">考试时长</div>
            </div>
            <div v-if="hasPassLine" class="meta-item">
              <div class="meta-val">{{ fmtScore(survey.settings?.pass_score || 0) }}</div>
              <div class="meta-label">及格线</div>
            </div>
          </div>
          <ul class="exam-rules">
            <li v-if="examDuration">本场考试限时 {{ examDuration }} 分钟，开始后开始倒计时，时间到将自动交卷。</li>
            <li v-if="survey.settings?.shuffle_questions">题目顺序将随机打乱。</li>
            <li v-if="survey.settings?.shuffle_options">选项顺序将随机打乱。</li>
            <li>交卷后不可修改；如含主观题，需等待阅卷后公布最终成绩。</li>
          </ul>
          <el-button type="primary" size="large" class="start-btn" :loading="starting" @click="startExam">
            开始考试
          </el-button>
        </div>
      </template>

      <!-- 考试：作答中 -->
      <template v-else-if="survey && survey.type === 'exam' && viewState === 'exam-taking'">
        <div class="card exam-bar">
          <div class="exam-bar-title">
            <span class="exam-flag">考试中</span>
            <span class="exam-name">{{ survey.title }}</span>
          </div>
          <div class="countdown" :class="{ unlimited: remaining === null, urgent: remaining !== null && remaining <= 60 }">
            <el-icon><Timer /></el-icon>
            <span v-if="remaining === null">不限时</span>
            <span v-else>剩余 {{ fmtCountdown(remaining) }}</span>
          </div>
        </div>
        <SurveyRenderer
          ref="rendererRef"
          v-model:answers="answers"
          :questions="attemptQuestions"
          survey-type="exam"
          :disabled="submitting"
          :submitting="submitting"
          @submit="manualSubmit"
        />
      </template>

      <!-- 考试异常 -->
      <div v-else-if="survey && survey.type === 'exam' && viewState === 'exam-error'" class="card state-card">
        <div class="state-icon warn"><el-icon :size="34"><Warning /></el-icon></div>
        <h2>考试已结束</h2>
        <p class="muted">{{ examError }}</p>
        <el-button type="primary" plain @click="resetExam">返回考试首页</el-button>
      </div>
    </main>

    <!-- 展示型网页：整份 HTML 直接渲染 -->
    <div v-else class="webpage-standalone">
      <div v-if="loading" class="webpage-loading">
        <el-icon class="is-loading" :size="28"><Loading /></el-icon>
        <span>加载中…</span>
      </div>
      <div v-else-if="errorMsg" class="webpage-error">
        <div class="card state-card">
          <div class="state-icon warn"><el-icon :size="34"><Warning /></el-icon></div>
          <h2>无法访问</h2>
          <p class="muted">{{ errorMsg }}</p>
          <el-button type="primary" plain @click="load">重新加载</el-button>
        </div>
      </div>
      <iframe
        v-else-if="webHtml.trim()"
        ref="webFrameRef"
        class="webpage-frame"
        :srcdoc="webSrcdoc"
        sandbox="allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox allow-modals allow-downloads allow-top-navigation-by-user-activation"
        title="网页内容"
      ></iframe>
      <div v-else class="webpage-error">
        <div class="card state-card">
          <h2>网页内容为空</h2>
          <p class="muted">该网页暂无内容。</p>
        </div>
      </div>
    </div>

    <footer v-if="!isWebpage" class="fill-footer muted">
      <span>由</span>
      <LogoBrand :size="11" /> <span>提供技术支持</span>
      <span class="footer-dot">·</span>
      <router-link to="/help" class="footer-help">帮助中心</router-link>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { publicApi } from '@/api'
import type { Question } from '@/types'
import { NON_ANSWERABLE_TYPES, fmtScore } from '@/utils/helpers'
import { injectWebpageBridge } from '@/utils/webpage'
import LogoBrand from '@/components/LogoBrand.vue'
import SurveyRenderer from '@/components/renderer/SurveyRenderer.vue'

const route = useRoute()
const router = useRouter()
const slug = String(route.params.slug)

const loading = ref(true)
const errorMsg = ref('')
const survey = ref<any>(null)
const webHtml = ref('')
const webFrameRef = ref<HTMLIFrameElement | null>(null)
const webSrcdoc = computed(() => injectWebpageBridge(webHtml.value))
const isWebpage = computed(() => survey.value?.type === 'webpage')
const viewState = ref<'form' | 'success' | 'exam-intro' | 'exam-taking' | 'exam-error'>('form')
const answers = ref<Record<string, any>>({})
const submitting = ref(false)
const successText = ref('感谢您的参与！')
const starting = ref(false)
const rendererRef = ref<any>(null)

const attemptQuestions = ref<Question[]>([])
const attemptToken = ref('')
const deadlineAt = ref<number | null>(null)
const timeOffset = ref(0)
const remaining = ref<number | null>(null)
let timer: number | null = null
let autoTriggered = false
const examError = ref('')

const examQuestionCount = computed(() =>
  (survey.value?.questions || []).filter((q: Question) => !NON_ANSWERABLE_TYPES.has(q.type)).length,
)
const examTotalScore = computed(() => {
  const sum = (survey.value?.questions || [])
    .filter((q: Question) => !NON_ANSWERABLE_TYPES.has(q.type))
    .reduce((s: number, q: Question) => s + Number(q.score || 0), 0)
  return Math.round(sum * 100) / 100
})
const examDuration = computed(() => Number(survey.value?.settings?.duration_minutes || 0))
const hasPassLine = computed(() => Number(survey.value?.settings?.pass_score || 0) > 0)

function fmtCountdown(sec: number): string {
  const s = Math.max(0, sec)
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const r = s % 60
  const pad = (n: number) => String(n).padStart(2, '0')
  return h > 0 ? `${pad(h)}:${pad(m)}:${pad(r)}` : `${pad(m)}:${pad(r)}`
}

async function load() {
  loading.value = true
  errorMsg.value = ''
  webHtml.value = ''
  try {
    const data = await publicApi.getSurvey(slug)
    survey.value = data
    answers.value = {}
    if (data.type === 'exam') viewState.value = 'exam-intro'
    else viewState.value = 'form'
    if (data.type === 'webpage') {
      webHtml.value = await publicApi.getPageHtml(slug)
    }
  } catch (e: any) {
    errorMsg.value = e.message || '问卷不存在或已关闭'
    survey.value = null
  } finally {
    loading.value = false
  }
}

onMounted(load)

function beforeUnloadHandler(e: BeforeUnloadEvent) {
  if (viewState.value === 'exam-taking' && !submitting.value) {
    e.preventDefault()
    e.returnValue = ''
  }
}

function onWebMessage(e: MessageEvent) {
  const frame = webFrameRef.value
  if (!frame || e.source !== frame.contentWindow) return
  const data = e.data
  if (!data || data.type !== 'surveystar:webpage-navigate' || typeof data.href !== 'string') return
  try {
    const url = new URL(data.href, window.location.href)
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return
    window.location.href = url.href
  } catch {
    /* 忽略非法地址 */
  }
}

onMounted(() => {
  window.addEventListener('beforeunload', beforeUnloadHandler)
  window.addEventListener('message', onWebMessage)
})
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', beforeUnloadHandler)
  window.removeEventListener('message', onWebMessage)
  clearTimer()
})

// ---------- 普通问卷提交 ----------
async function submitNormal() {
  if (submitting.value) return
  submitting.value = true
  try {
    const res = await publicApi.submit(slug, { answers: answers.value })
    successText.value = res.submit_text || '感谢您的参与！'
    viewState.value = 'success'
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e: any) {
    ElMessage.error(e.message || '提交失败，请重试')
  } finally {
    submitting.value = false
  }
}

// ---------- 考试 ----------
async function startExam() {
  starting.value = true
  try {
    const data = await publicApi.startAttempt(slug)
    attemptToken.value = data.token
    attemptQuestions.value = data.questions
    answers.value = {}
    autoTriggered = false
    const serverNow = new Date(data.server_now).getTime()
    timeOffset.value = serverNow - Date.now()
    if (data.deadline_at) {
      deadlineAt.value = new Date(data.deadline_at).getTime()
      remaining.value = Math.max(0, Math.floor((deadlineAt.value - serverNow) / 1000))
    } else {
      deadlineAt.value = null
      remaining.value = null
    }
    viewState.value = 'exam-taking'
    window.scrollTo({ top: 0 })
    startTimer()
  } catch (e: any) {
    ElMessage.error(e.message || '开始考试失败')
    if (String(e.message || '').includes('尚未发布') || String(e.message || '').includes('已关闭')) {
      errorMsg.value = e.message
      survey.value = null
    }
  } finally {
    starting.value = false
  }
}

function startTimer() {
  clearTimer()
  if (deadlineAt.value === null) return
  timer = window.setInterval(() => {
    if (deadlineAt.value === null) return
    const now = Date.now() + timeOffset.value
    const left = Math.max(0, Math.floor((deadlineAt.value - now) / 1000))
    remaining.value = left
    if (left <= 0 && !autoTriggered) {
      autoTriggered = true
      autoSubmit()
    }
  }, 300)
}

function clearTimer() {
  if (timer !== null) {
    clearInterval(timer)
    timer = null
  }
}

function manualSubmit() {
  ElMessageBox.confirm('确定要交卷吗？交卷后不可修改答案。', '交卷确认', {
    type: 'warning',
    confirmButtonText: '确定交卷',
    cancelButtonText: '再检查一下',
  })
    .then(() => submitExam(false))
    .catch(() => {})
}

function autoSubmit() {
  if (submitting.value) return
  ElMessage.warning('考试时间到，正在自动交卷…')
  submitExam(true)
}

async function submitExam(auto: boolean) {
  if (submitting.value) return
  submitting.value = true
  clearTimer()
  try {
    const res = await publicApi.submit(slug, {
      token: attemptToken.value,
      answers: answers.value,
      auto_submit: auto,
    })
    viewState.value = 'success'
    router.replace(`/f/${slug}/result/${res.token || attemptToken.value}`)
  } catch (e: any) {
    submitting.value = false
    if (auto) {
      examError.value = e.message || '交卷失败'
      viewState.value = 'exam-error'
    } else {
      ElMessage.error(e.message || '交卷失败，请重试')
      // 会话失效类错误直接进入异常页
      const msg = String(e.message || '')
      if (msg.includes('会话无效') || msg.includes('已超时')) {
        examError.value = msg
        viewState.value = 'exam-error'
      } else if (deadlineAt.value !== null) {
        startTimer()
      }
    }
  }
}

function resetExam() {
  clearTimer()
  answers.value = {}
  attemptQuestions.value = []
  attemptToken.value = ''
  deadlineAt.value = null
  remaining.value = null
  viewState.value = 'exam-intro'
  window.scrollTo({ top: 0 })
}
</script>

<style scoped>
.fill-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #eef0ff 0%, #f4f6fb 260px, #f4f6fb 100%);
}
.fill-top {
  max-width: 860px;
  width: 100%;
  margin: 0 auto;
  padding: 18px 20px 6px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.top-link {
  font-size: 13px;
  color: var(--brand-600);
  padding: 5px 12px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid #dfe2f5;
}
.top-link:hover {
  background: #fff;
}
.fill-main {
  flex: 1;
  width: 100%;
  max-width: 780px;
  margin: 0 auto;
  padding: 14px 16px 40px;
}
.mode-webpage ~ .fill-main,
.fill-page.mode-webpage .fill-main {
  max-width: 880px;
}
.fill-skeleton {
  padding: 28px 24px;
}
.fill-header {
  padding: 24px 26px;
  margin-bottom: 16px;
  border-top: 4px solid var(--brand-500);
}
.fill-header h1 {
  margin: 0 0 8px;
  font-size: 24px;
  line-height: 1.4;
  word-break: break-word;
}
.fill-desc {
  margin: 0;
  color: var(--text-sub);
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
}
.webpage-card {
  padding: 28px 26px 32px;
  background: #fff;
}
.state-card {
  padding: 56px 24px;
  text-align: center;
}
.state-icon {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}
.state-icon.ok {
  background: #e8f8ef;
  color: #16a34a;
}
.state-icon.warn {
  background: #fff4e5;
  color: #d97706;
}
.state-card h2 {
  margin: 0 0 10px;
  font-size: 21px;
}
.state-card p {
  margin: 0 0 20px;
  font-size: 15px;
  line-height: 1.7;
}
.success-text {
  font-size: 16px !important;
  color: var(--text-main);
  white-space: pre-wrap;
}
.small {
  font-size: 13px;
}

/* 考试开始页 */
.exam-intro {
  padding: 34px 30px 32px;
  text-align: center;
}
.exam-badge {
  display: inline-block;
  font-size: 12px;
  font-weight: 700;
  color: #b45309;
  background: #fef3c7;
  padding: 3px 12px;
  border-radius: 999px;
  margin-bottom: 12px;
}
.exam-intro h1 {
  margin: 0 0 10px;
  font-size: 25px;
  line-height: 1.4;
}
.exam-meta {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 10px;
  margin: 24px 0 20px;
}
.meta-item {
  background: #f7f8ff;
  border: 1px solid #e8eaff;
  border-radius: 12px;
  padding: 14px 8px;
}
.meta-val {
  font-size: 20px;
  font-weight: 700;
  color: var(--brand-600);
  margin-bottom: 4px;
}
.meta-label {
  font-size: 12px;
  color: var(--text-sub);
}
.exam-rules {
  text-align: left;
  margin: 0 auto 24px;
  padding: 14px 16px 14px 32px;
  background: #fafbfc;
  border-radius: 12px;
  color: #4b5565;
  font-size: 13px;
  line-height: 1.9;
  max-width: 560px;
}
.start-btn {
  min-width: 200px;
  font-weight: 600;
  background: linear-gradient(120deg, #5452d6, #7c3aed);
  border: none;
  box-shadow: 0 6px 16px rgba(84, 82, 214, 0.28);
}

/* 考试顶部栏 */
.exam-bar {
  position: sticky;
  top: 8px;
  z-index: 20;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  margin-bottom: 16px;
  backdrop-filter: blur(8px);
  background: rgba(255, 255, 255, 0.94);
}
.exam-bar-title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.exam-flag {
  flex: none;
  font-size: 12px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(120deg, #f59e0b, #f97316);
  padding: 3px 9px;
  border-radius: 6px;
}
.exam-name {
  font-weight: 600;
  font-size: 15px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.countdown {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-weight: 700;
  font-size: 15px;
  color: var(--brand-600);
  background: var(--brand-100);
  padding: 6px 12px;
  border-radius: 999px;
  font-variant-numeric: tabular-nums;
}
.countdown.unlimited {
  color: #4b5565;
  background: #f1f3f8;
}
.countdown.urgent {
  color: #dc2626;
  background: #fee2e2;
  animation: pulse 1s infinite;
}
@keyframes pulse {
  0%,
  100% {
    opacity: 1;
  }
  50% {
    opacity: 0.65;
  }
}

.fill-footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 12px;
  padding: 18px 12px 26px;
}
/* 网页类型：整份 HTML 全屏渲染 */
.webpage-standalone {
  position: fixed;
  inset: 0;
  z-index: 100;
  background: #fff;
  overflow: auto;
}
.webpage-frame {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
  background: #fff;
}
.webpage-loading {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--text-sub);
  font-size: 14px;
}
.webpage-error {
  min-height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 16px;
  background: var(--bg-page);
}
.webpage-error .state-card {
  max-width: 480px;
  width: 100%;
}
.footer-help {
  color: var(--brand-600);
}
.footer-help:hover {
  text-decoration: underline;
}

@media (max-width: 640px) {
  .fill-main {
    padding: 8px 12px 32px;
  }
  .fill-header {
    padding: 18px 16px;
  }
  .fill-header h1 {
    font-size: 20px;
  }
  .exam-intro {
    padding: 24px 16px;
  }
  .exam-meta {
    grid-template-columns: repeat(2, 1fr);
    max-width: 520px;
    margin-left: auto;
    margin-right: auto;
  }
  .webpage-card {
    padding: 18px 14px 24px;
  }
  .exam-bar {
    top: 4px;
    padding: 10px 12px;
  }
  .countdown {
    font-size: 14px;
    padding: 5px 9px;
  }
}
</style>
