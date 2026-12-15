<template>
  <div class="result-page">
    <header class="result-top">
      <router-link to="/login" class="brand-link"><LogoBrand :size="17" /></router-link>
    </header>

    <main class="result-main">
      <div v-if="loading" class="card result-skeleton">
        <el-skeleton :rows="6" animated />
      </div>

      <div v-else-if="errorMsg" class="card state-card">
        <div class="state-icon warn"><el-icon :size="34"><Warning /></el-icon></div>
        <h2>无法查看结果</h2>
        <p class="muted">{{ errorMsg }}</p>
      </div>

      <!-- 普通问卷结果 -->
      <div v-else-if="data && data.type === 'normal'" class="card state-card">
        <div class="state-icon ok"><el-icon :size="36"><CircleCheck /></el-icon></div>
        <h2>提交成功</h2>
        <p class="success-text">{{ data.submit_text || '感谢您的参与！' }}</p>
      </div>

      <!-- 考试结果 -->
      <template v-else-if="data && data.type === 'exam'">
        <div v-if="data.expired" class="card state-card">
          <div class="state-icon warn"><el-icon :size="34"><Warning /></el-icon></div>
          <h2>{{ data.survey_title }}</h2>
          <p class="muted">本次考试已超时，未能成功交卷。</p>
          <el-button type="primary" plain @click="retry">再考一次</el-button>
        </div>

        <template v-else>
          <div class="card score-card">
            <div class="score-head">
              <div>
                <div class="score-survey">{{ data.survey_title }}</div>
                <div class="muted score-time">交卷时间：{{ fmtDate(data.submitted_at) }}</div>
              </div>
              <el-tag v-if="data.pending_grading" type="warning" size="large" effect="light" round>待阅卷</el-tag>
              <el-tag
                v-else-if="data.graded && data.pass_score > 0"
                :type="data.passed ? 'success' : 'danger'"
                size="large"
                effect="light"
                round
              >
                {{ data.passed ? '及格' : '未及格' }}
              </el-tag>
            </div>

            <div v-if="data.show_score" class="score-main">
              <div class="score-number">
                <span class="big">{{ fmtScore(data.total_score) }}</span>
                <span class="total">/ {{ fmtScore(data.total_full_score) }} 分</span>
              </div>
              <div class="score-breakdown">
                <div class="bd-item">
                  <span class="muted">客观题得分</span>
                  <strong>{{ fmtScore(data.objective_score) }}</strong>
                </div>
                <div class="bd-item">
                  <span class="muted">主观题得分</span>
                  <strong>{{ data.pending_grading ? '待阅卷' : fmtScore(data.subjective_score) }}</strong>
                </div>
                <div v-if="data.pass_score > 0" class="bd-item">
                  <span class="muted">及格线</span>
                  <strong>{{ fmtScore(data.pass_score) }}</strong>
                </div>
              </div>
            </div>
            <el-alert
              v-if="data.pending_grading"
              type="warning"
              :closable="false"
              show-icon
              class="pending-alert"
              title="主观题待阅卷，当前为客观题得分，最终成绩以阅卷完成后为准。"
            />
            <el-alert
              v-if="!data.show_score"
              type="info"
              :closable="false"
              show-icon
              title="本场考试不展示具体分数。"
            />
          </div>

          <div class="review-title">答题回顾</div>
          <div class="review-list">
            <div v-for="(q, idx) in data.questions" :key="q.id" class="card review-card">
              <div class="rv-head">
                <span class="rv-num">{{ idx + 1 }}</span>
                <div class="rv-title">{{ q.title }}</div>
                <el-tag v-if="data.show_answer && !q.basic_info && q.type !== 'essay'" :type="statusTag(q).type" size="small" effect="light">
                  {{ statusTag(q).text }}
                </el-tag>
                <span v-if="!q.basic_info && data.show_score" class="rv-earned">
                  {{ q.earned === null || q.earned === undefined ? '待阅卷' : fmtScore(q.earned) + ' / ' + fmtScore(q.score) + ' 分' }}
                </span>
                <span v-else-if="!q.basic_info" class="rv-earned muted">满分 {{ fmtScore(q.score) }} 分</span>
              </div>

              <div class="rv-body">
                <!-- 选择类题：选项高亮展示 -->
                <div v-if="isOptionType(q.type)" class="review-opts">
                  <div
                    v-for="o in visibleOpts(q)"
                    :key="o.id"
                    class="review-opt"
                    :class="{
                      selected: isSelected(q, o.id),
                      correct: data.show_answer && isCorrectOpt(q, o.id),
                      wrong: data.show_answer && isSelected(q, o.id) && !isCorrectOpt(q, o.id),
                    }"
                  >
                    <span class="opt-mark">
                      <el-icon v-if="data.show_answer && isCorrectOpt(q, o.id) && !isSelected(q, o.id)"><Check /></el-icon>
                      <el-icon v-else-if="isSelected(q, o.id)"><Check /></el-icon>
                    </span>
                    <span class="opt-label">{{ o.label }}</span>
                    <span v-if="isSelected(q, o.id)" class="opt-tag">我的选择</span>
                    <span v-if="data.show_answer && isCorrectOpt(q, o.id)" class="opt-tag correct-tag">正确答案</span>
                  </div>
                </div>
                <template v-else>
                  <div class="answer-block" :class="{ empty: isEmptyAnswer(q) }">
                    <span class="meta-tag">我的答案</span>
                    <div class="answer-text">{{ isEmptyAnswer(q) ? '未作答' : formatAnswer(q, q.answer) }}</div>
                  </div>
                </template>

                <!-- 正确答案 -->
                <template v-if="data.show_answer && !q.basic_info">
                  <div v-if="formatCorrectAnswer(q)" class="answer-block correct-block">
                    <span class="meta-tag green">正确答案</span>
                    <div class="answer-text">{{ formatCorrectAnswer(q) }}</div>
                  </div>
                  <div v-if="q.analysis" class="answer-block analysis-block">
                    <span class="meta-tag">{{ q.type === 'essay' ? '参考要点' : '解析' }}</span>
                    <div class="answer-text">{{ q.analysis }}</div>
                  </div>
                </template>
                <div v-if="q.comment" class="answer-block comment-block">
                  <span class="meta-tag">阅卷评语</span>
                  <div class="answer-text">{{ q.comment }}</div>
                </div>
              </div>
            </div>
          </div>

          <div class="result-actions">
            <el-button type="primary" plain @click="retry">再答一次</el-button>
          </div>
        </template>
      </template>
    </main>

    <footer class="result-footer muted">
      <span>由</span><LogoBrand :size="11" /><span>提供技术支持</span>
      <span>·</span>
      <router-link to="/help" class="footer-help">帮助中心</router-link>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { publicApi } from '@/api'
import {
  fmtDate,
  fmtScore,
  formatAnswer,
  formatCorrectAnswer,
  isAnswerEmpty,
} from '@/utils/helpers'
import LogoBrand from '@/components/LogoBrand.vue'

const route = useRoute()
const router = useRouter()
const token = String(route.params.token)
const slug = String(route.params.slug)

const loading = ref(true)
const errorMsg = ref('')
const data = ref<any>(null)

onMounted(async () => {
  try {
    data.value = await publicApi.result(token)
  } catch (e: any) {
    errorMsg.value = e.message || '查询结果失败'
  } finally {
    loading.value = false
  }
})

function retry() {
  router.replace(`/f/${slug}`)
}

function isOptionType(type: string) {
  return ['single_choice', 'multi_choice', 'dropdown', 'true_false'].includes(type)
}

function visibleOpts(q: any) {
  return (q.config?.options || []).filter((o: any) => o && !o.is_hidden)
}

function selectedIds(q: any): string[] {
  const a = q.answer
  if (a === null || a === undefined || a === '') return []
  if (Array.isArray(a)) return a
  return [String(a)]
}

function correctIds(q: any): string[] {
  const a = q.correct_answer?.answer
  if (a === null || a === undefined) return []
  if (Array.isArray(a)) return a
  return [String(a)]
}

function isSelected(q: any, oid: string) {
  return selectedIds(q).includes(oid)
}

function isCorrectOpt(q: any, oid: string) {
  return correctIds(q).includes(oid)
}

function isEmptyAnswer(q: any) {
  return isAnswerEmpty({ type: q.type, config: q.config } as any, q.answer)
}

function statusTag(q: any): { type: 'success' | 'danger' | 'warning' | 'info'; text: string } {
  if (isEmptyAnswer(q)) return { type: 'info', text: '未作答' }
  if (q.is_correct === true) return { type: 'success', text: '回答正确' }
  if (q.is_correct === false) {
    if (data.value?.show_score && q.earned !== null && q.earned !== undefined && q.earned > 0 && q.earned < q.score) {
      return { type: 'warning', text: '部分得分' }
    }
    return { type: 'danger', text: '回答错误' }
  }
  return { type: 'info', text: '已作答' }
}
</script>

<style scoped>
.result-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #eef0ff 0%, #f4f6fb 260px, #f4f6fb 100%);
}
.result-top {
  max-width: 820px;
  width: 100%;
  margin: 0 auto;
  padding: 18px 20px 6px;
}
.brand-link {
  display: inline-flex;
}
.result-main {
  flex: 1;
  width: 100%;
  max-width: 820px;
  margin: 0 auto;
  padding: 14px 16px 40px;
}
.result-skeleton {
  padding: 28px 24px;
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
}
.success-text {
  font-size: 16px !important;
  color: var(--text-main);
  white-space: pre-wrap;
}
.score-card {
  padding: 24px 26px;
  border-top: 4px solid var(--brand-500);
}
.score-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 18px;
}
.score-survey {
  font-size: 19px;
  font-weight: 700;
  margin-bottom: 4px;
  word-break: break-word;
}
.score-time {
  font-size: 13px;
}
.score-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  background: linear-gradient(120deg, #f5f6ff, #f2f0ff);
  border-radius: 14px;
  padding: 18px 20px;
}
.score-number .big {
  font-size: 44px;
  font-weight: 800;
  color: var(--brand-600);
  line-height: 1;
}
.score-number .total {
  margin-left: 6px;
  color: var(--text-sub);
  font-size: 15px;
}
.score-breakdown {
  display: flex;
  gap: 22px;
  flex-wrap: wrap;
}
.bd-item {
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 13px;
}
.bd-item strong {
  font-size: 17px;
  color: var(--text-main);
}
.pending-alert {
  margin-top: 14px;
  border-radius: 10px;
}
.review-title {
  font-size: 17px;
  font-weight: 700;
  margin: 24px 4px 12px;
}
.review-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.review-card {
  padding: 18px 20px;
}
.rv-head {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 12px;
}
.rv-num {
  flex: none;
  min-width: 24px;
  height: 24px;
  border-radius: 7px;
  background: var(--brand-100);
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 1px;
}
.rv-title {
  flex: 1;
  font-size: 15px;
  font-weight: 600;
  line-height: 1.6;
  min-width: 160px;
  white-space: pre-wrap;
  word-break: break-word;
}
.rv-earned {
  flex: none;
  font-size: 13px;
  font-weight: 700;
  color: #b45309;
  background: #fef3c7;
  border-radius: 6px;
  padding: 2px 9px;
  margin-top: 1px;
}
.rv-earned.muted {
  color: var(--text-sub);
  background: #f1f3f8;
  font-weight: 500;
}
.rv-body {
  margin-left: 32px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.review-opts {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.review-opt {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 12px;
  border: 1px solid var(--border-color);
  border-radius: 10px;
  font-size: 14px;
  background: #fff;
}
.review-opt .opt-mark {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  border: 1.5px solid #cbd2e1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  flex: none;
  color: #fff;
}
.review-opt.selected {
  border-color: var(--brand-500);
  background: var(--brand-50);
}
.review-opt.selected .opt-mark {
  background: var(--brand-500);
  border-color: var(--brand-500);
}
.review-opt.correct {
  border-color: #34d399;
  background: #f0fdf7;
}
.review-opt.correct .opt-mark {
  background: #10b981;
  border-color: #10b981;
}
.review-opt.wrong {
  border-color: #f87171;
  background: #fef2f2;
}
.review-opt.wrong .opt-mark {
  background: #ef4444;
  border-color: #ef4444;
}
.review-opt.wrong .opt-label {
  text-decoration: line-through;
  color: #b91c1c;
}
.opt-label {
  flex: 1;
  word-break: break-word;
}
.opt-tag {
  flex: none;
  font-size: 11px;
  color: var(--brand-600);
  background: var(--brand-100);
  border-radius: 5px;
  padding: 1px 6px;
}
.opt-tag.correct-tag {
  color: #047857;
  background: #d1fae5;
}
.answer-block {
  background: #fafbfc;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 14px;
}
.answer-block.empty {
  color: #98a2b3;
}
.correct-block {
  background: #f0fdf7;
}
.analysis-block {
  background: #f7f8ff;
}
.comment-block {
  background: #fffaf0;
}
.meta-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  color: #5b6478;
  background: #e9ecf3;
  border-radius: 5px;
  padding: 1px 7px;
  margin-bottom: 5px;
}
.meta-tag.green {
  color: #047857;
  background: #d1fae5;
}
.answer-text {
  white-space: pre-wrap;
  word-break: break-word;
  line-height: 1.7;
}
.result-actions {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}
.result-footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 12px;
  padding: 18px 12px 26px;
}
.footer-help {
  color: var(--brand-600);
}
.footer-help:hover {
  text-decoration: underline;
}
@media (max-width: 640px) {
  .result-main {
    padding: 8px 12px 32px;
  }
  .score-card {
    padding: 18px 16px;
  }
  .review-card {
    padding: 14px 14px;
  }
  .rv-body {
    margin-left: 0;
  }
  .score-number .big {
    font-size: 36px;
  }
}
</style>
