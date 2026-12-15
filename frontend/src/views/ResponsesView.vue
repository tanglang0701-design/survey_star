<template>
  <div class="page-container responses-page">
    <div class="resp-top card">
      <div class="resp-top-left">
        <el-button text circle title="返回我的问卷" @click="router.push('/surveys')">
          <el-icon :size="18"><ArrowLeft /></el-icon>
        </el-button>
        <div>
          <div class="resp-title">{{ survey?.title || '答卷明细' }}</div>
          <div class="resp-tags">
            <el-tag v-if="survey" size="small" type="info" effect="plain">{{ SURVEY_TYPE_LABELS[survey.type] }}</el-tag>
            <span v-if="survey" class="muted small">共 {{ total }} 份答卷</span>
          </div>
        </div>
      </div>
      <div class="resp-actions">
        <el-button :loading="loading" @click="load">
          <el-icon><Refresh /></el-icon><span class="btn-text">刷新</span>
        </el-button>
        <el-button @click="router.push(`/surveys/${surveyId}/stats`)">
          <el-icon><DataAnalysis /></el-icon><span class="btn-text">数据统计</span>
        </el-button>
        <el-button :loading="exporting === 'xlsx'" @click="exportFile('xlsx')">
          <el-icon><Download /></el-icon><span class="btn-text">导出 Excel</span>
        </el-button>
        <el-button :loading="exporting === 'csv'" @click="exportFile('csv')">导出 CSV</el-button>
      </div>
    </div>

    <div v-if="isExam" class="filter-card card">
      <el-radio-group v-model="statusFilter" @change="onFilterChange">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="grading">待阅卷</el-radio-button>
        <el-radio-button value="graded">已阅卷</el-radio-button>
        <el-radio-button value="expired">超时未交</el-radio-button>
      </el-radio-group>
    </div>

    <div v-loading="loading" class="resp-list">
      <!-- 桌面端表格 -->
      <div v-if="!isMobile && list.length" class="card table-card">
        <el-table :data="list" style="width: 100%">
          <el-table-column label="编号" width="70" align="center">
            <template #default="{ row }">#{{ row.no }}</template>
          </el-table-column>
          <el-table-column label="提交时间" min-width="160">
            <template #default="{ row }">{{ fmtDate(row.submitted_at) }}</template>
          </el-table-column>
          <el-table-column label="作答耗时" width="110">
            <template #default="{ row }">{{ fmtDuration(row.duration_seconds) }}</template>
          </el-table-column>
          <template v-if="isExam">
            <el-table-column label="客观题" width="80" align="center">
              <template #default="{ row }">{{ fmtScoreOrDash(row.objective_score) }}</template>
            </el-table-column>
            <el-table-column label="主观题" width="80" align="center">
              <template #default="{ row }">{{ row.subjective_score === null ? '-' : fmtScore(row.subjective_score) }}</template>
            </el-table-column>
            <el-table-column label="总分" width="80" align="center">
              <template #default="{ row }"><strong>{{ fmtScoreOrDash(row.total_score) }}</strong></template>
            </el-table-column>
            <el-table-column label="结果" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.passed === true" type="success" size="small">及格</el-tag>
                <el-tag v-else-if="row.passed === false" type="danger" size="small">未及格</el-tag>
                <span v-else class="muted">-</span>
              </template>
            </el-table-column>
          </template>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="(RESPONSE_STATUS_TAG_TYPES[row.status] as any)" size="small" effect="light">
                {{ RESPONSE_STATUS_LABELS[row.status] || row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" @click="openDetail(row.id)">查看</el-button>
              <el-button link type="danger" @click="removeResponse(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 移动端卡片 -->
      <div v-else-if="isMobile && list.length" class="mobile-list">
        <div v-for="row in list" :key="row.id" class="mobile-card card">
          <div class="mc-head">
            <span class="mc-no">#{{ row.no }}</span>
            <el-tag :type="(RESPONSE_STATUS_TAG_TYPES[row.status] as any)" size="small">
              {{ RESPONSE_STATUS_LABELS[row.status] || row.status }}
            </el-tag>
            <span class="mc-time muted">{{ fmtDate(row.submitted_at) }}</span>
          </div>
          <div v-if="isExam" class="mc-scores">
            <span>总分 <strong>{{ fmtScoreOrDash(row.total_score) }}</strong></span>
            <span>客观 {{ fmtScoreOrDash(row.objective_score) }}</span>
            <span>主观 {{ row.subjective_score === null ? '-' : fmtScore(row.subjective_score) }}</span>
            <el-tag v-if="row.passed === true" type="success" size="small">及格</el-tag>
            <el-tag v-else-if="row.passed === false" type="danger" size="small">未及格</el-tag>
          </div>
          <div class="mc-foot">
            <span class="muted small">耗时 {{ fmtDuration(row.duration_seconds) }}</span>
            <div>
              <el-button size="small" type="primary" plain @click="openDetail(row.id)">查看</el-button>
              <el-button size="small" type="danger" plain @click="removeResponse(row)">删除</el-button>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="!loading" class="card empty-state">
        <div class="empty-emoji">📄</div>
        <div class="empty-title">暂无答卷</div>
        <div class="muted">{{ statusFilter ? '当前筛选条件下没有答卷' : '还没有收到答卷数据' }}</div>
      </div>

      <div v-if="total > pageSize" class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          background
          layout="prev, pager, next, total"
          @current-change="load"
        />
      </div>
    </div>

    <!-- 答卷详情 / 阅卷抽屉 -->
    <el-drawer v-model="detailVisible" direction="rtl" size="min(680px, 100%)" destroy-on-close :title="`答卷详情 #${detail?.id || ''}`">
      <div v-if="detailLoading" class="drawer-skeleton">
        <el-skeleton :rows="8" animated />
      </div>
      <div v-else-if="detail" class="detail-body">
        <!-- 概要 -->
        <div class="detail-summary">
          <div class="ds-item">
            <span class="muted">提交时间</span>
            <strong>{{ fmtDate(detail.submitted_at) }}</strong>
          </div>
          <div class="ds-item">
            <span class="muted">作答耗时</span>
            <strong>{{ fmtDuration(detail.duration_seconds) }}</strong>
          </div>
          <div class="ds-item">
            <span class="muted">状态</span>
            <el-tag :type="(RESPONSE_STATUS_TAG_TYPES[detail.status] as any)" size="small">
              {{ RESPONSE_STATUS_LABELS[detail.status] || detail.status }}
            </el-tag>
          </div>
          <template v-if="isExam">
            <div class="ds-item">
              <span class="muted">客观题</span>
              <strong>{{ fmtScoreOrDash(detail.objective_score) }}</strong>
            </div>
            <div class="ds-item">
              <span class="muted">主观题</span>
              <strong>{{ detail.subjective_score === null ? '-' : fmtScore(detail.subjective_score) }}</strong>
            </div>
            <div class="ds-item">
              <span class="muted">总分</span>
              <strong class="brand-text">{{ fmtScoreOrDash(detail.total_score) }}</strong>
            </div>
            <div class="ds-item">
              <span class="muted">是否及格</span>
              <el-tag v-if="detail.passed === true" type="success" size="small">及格</el-tag>
              <el-tag v-else-if="detail.passed === false" type="danger" size="small">未及格</el-tag>
              <span v-else class="muted">-</span>
            </div>
          </template>
        </div>

        <!-- 逐题 -->
        <div class="detail-questions">
          <div v-for="(q, idx) in answerableQuestions" :key="q.id" class="dq-card">
            <div class="dq-head">
              <span class="dq-num">{{ idx + 1 }}</span>
              <div class="dq-title">{{ q.title }}</div>
              <el-tag size="small" effect="plain" type="info">{{ TYPE_LABELS[q.type] || q.type }}</el-tag>
              <span v-if="isExam && scoreText(q)" class="dq-score">
                {{ scoreText(q) }}
              </span>
            </div>
            <div class="dq-body">
              <template v-if="ansOf(q.id)">
                <div class="answer-text">{{ formatAnswer(q, ansOf(q.id).answer) || '（空）' }}</div>
              </template>
              <div v-else class="muted no-answer">未作答</div>

              <!-- 阅卷：主观简答题 -->
              <div v-if="isExam && q.type === 'essay' && ansOf(q.id)" class="grade-box">
                <div class="grade-title">
                  <el-icon><EditPen /></el-icon>人工阅卷
                  <span v-if="ansOf(q.id).graded_at" class="muted small">已阅卷 · {{ fmtDate(ansOf(q.id).graded_at) }}</span>
                  <span v-else class="pending-tag">待阅卷</span>
                </div>
                <div class="grade-row">
                  <span class="grade-label">得分</span>
                  <el-input-number
                    v-model="gradeForm[q.id].score"
                    :min="0"
                    :max="Number(q.score || 0)"
                    :step="1"
                    controls-position="right"
                    style="width: 140px"
                  />
                  <span class="muted">/ {{ fmtScore(q.score) }} 分</span>
                </div>
                <div class="grade-row">
                  <span class="grade-label">评语</span>
                  <el-input
                    v-model="gradeForm[q.id].comment"
                    type="textarea"
                    :rows="2"
                    placeholder="可选，填写阅卷评语（考生可在结果页查看）"
                    maxlength="500"
                  />
                </div>
              </div>

              <!-- 考试题目参考答案与解析（创建者可见） -->
              <template v-if="isExam && q.type !== 'essay' && !isBasicExamQ(q)">
                <div v-if="formatCorrectAnswer(q)" class="ref-block">
                  <span class="ref-tag green">正确答案</span>{{ formatCorrectAnswer(q) }}
                </div>
                <div v-if="q.analysis" class="ref-block">
                  <span class="ref-tag">解析</span>{{ q.analysis }}
                </div>
              </template>
            </div>
          </div>
        </div>
      </div>

      <template v-if="detail && isExam && essayAnsweredCount > 0" #footer>
        <div class="drawer-footer">
          <el-button @click="detailVisible = false">关闭</el-button>
          <el-button type="primary" :loading="grading" @click="saveGrade">保存阅卷</el-button>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { surveyApi } from '@/api'
import {
  EXAM_BASIC_TYPES,
  NON_ANSWERABLE_TYPES,
  RESPONSE_STATUS_LABELS,
  RESPONSE_STATUS_TAG_TYPES,
  SURVEY_TYPE_LABELS,
  TYPE_LABELS,
  fmtDate,
  fmtDuration,
  fmtScore,
  formatAnswer,
  formatCorrectAnswer,
} from '@/utils/helpers'

const route = useRoute()
const router = useRouter()
const surveyId = Number(route.params.id)

const survey = ref<any>(null)
const isExam = computed(() => survey.value?.type === 'exam')
const loading = ref(false)
const list = ref<any[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 10
const statusFilter = ref<string>(typeof route.query.status === 'string' ? route.query.status : '')
const exporting = ref<'' | 'xlsx' | 'csv'>('')

const isMobile = ref(window.innerWidth <= 820)
function onResize() {
  isMobile.value = window.innerWidth <= 820
}

const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<any>(null)
const grading = ref(false)
const gradeForm = reactive<Record<number, { score: number; comment: string }>>({})

const answerableQuestions = computed(() => {
  if (!detail.value) return []
  return (detail.value.questions || []).filter((q: any) => !NON_ANSWERABLE_TYPES.has(q.type))
})
const essayAnsweredCount = computed(() => {
  if (!detail.value) return 0
  return answerableQuestions.value.filter((q: any) => q.type === 'essay' && ansOf(q.id)).length
})

onMounted(async () => {
  window.addEventListener('resize', onResize)
  try {
    survey.value = await surveyApi.get(surveyId)
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  }
  load()
})
onBeforeUnmount(() => window.removeEventListener('resize', onResize))

function fmtScoreOrDash(v: number | null | undefined) {
  if (v === null || v === undefined) return '-'
  return fmtScore(v)
}

async function load() {
  loading.value = true
  try {
    const data = await surveyApi.responses(surveyId, {
      page: page.value,
      page_size: pageSize,
      status: statusFilter.value || undefined,
    })
    list.value = data.items
    total.value = data.total
  } catch (e: any) {
    ElMessage.error(e.message || '加载失败')
  } finally {
    loading.value = false
  }
}

function onFilterChange() {
  page.value = 1
  load()
}

async function exportFile(fmt: 'xlsx' | 'csv') {
  exporting.value = fmt
  try {
    await surveyApi.exportFile(surveyId, fmt)
    ElMessage.success('导出成功')
  } catch (e: any) {
    ElMessage.error(e.message || '导出失败')
  } finally {
    exporting.value = ''
  }
}

function ansOf(qid: number) {
  if (!detail.value) return null
  return (detail.value.answers || []).find((a: any) => a.question_id === qid) || null
}

function isBasicExamQ(q: any): boolean {
  return isExam.value && EXAM_BASIC_TYPES.has(q.type)
}

function scoreText(q: any): string {
  if (isBasicExamQ(q)) return ''
  const ans = ansOf(q.id)
  if (q.type === 'essay') {
    if (!ans) return `0 / ${fmtScore(q.score)} 分`
    if (ans.score === null || ans.score === undefined) return `待阅卷 / ${fmtScore(q.score)} 分`
    return `${fmtScore(ans.score)} / ${fmtScore(q.score)} 分`
  }
  if (!ans) return `0 / ${fmtScore(q.score)} 分`
  return `${fmtScore(ans.score ?? 0)} / ${fmtScore(q.score)} 分`
}

async function openDetail(rid: number) {
  detailVisible.value = true
  detailLoading.value = true
  detail.value = null
  Object.keys(gradeForm).forEach((k) => delete gradeForm[Number(k)])
  try {
    const data = await surveyApi.responseDetail(surveyId, rid)
    detail.value = data
    for (const q of answerableQuestions.value) {
      if (q.type === 'essay') {
        const ans = ansOf(q.id)
        if (ans) {
          gradeForm[q.id] = {
            score: ans.score === null || ans.score === undefined ? 0 : Number(ans.score),
            comment: ans.comment || '',
          }
        }
      }
    }
  } catch (e: any) {
    ElMessage.error(e.message || '加载答卷失败')
    detailVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

async function saveGrade() {
  if (!detail.value) return
  const grades: any[] = []
  for (const q of answerableQuestions.value) {
    if (q.type !== 'essay') continue
    const ans = ansOf(q.id)
    if (!ans) continue
    const g = gradeForm[q.id]
    if (!g) continue
    grades.push({ question_id: q.id, score: Number(g.score || 0), comment: g.comment || null })
  }
  if (!grades.length) {
    ElMessage.warning('没有可保存的阅卷内容')
    return
  }
  grading.value = true
  try {
    const updated = await surveyApi.grade(surveyId, detail.value.id, grades)
    detail.value = updated
    for (const g of grades) {
      const ans = ansOf(g.question_id)
      if (ans) {
        gradeForm[g.question_id] = {
          score: ans.score === null || ans.score === undefined ? 0 : Number(ans.score),
          comment: ans.comment || '',
        }
      }
    }
    ElMessage.success(updated.status === 'graded' ? '阅卷完成，成绩已更新' : '已保存阅卷进度')
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '保存阅卷失败')
  } finally {
    grading.value = false
  }
}

async function removeResponse(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除答卷 #${row.no} 吗？删除后不可恢复，统计数据也会相应变化。`, '删除答卷', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
    })
  } catch {
    return
  }
  try {
    await surveyApi.deleteResponse(surveyId, row.id)
    ElMessage.success('已删除答卷')
    if (detail.value?.id === row.id) detailVisible.value = false
    if (list.value.length === 1 && page.value > 1) page.value -= 1
    load()
  } catch (e: any) {
    ElMessage.error(e.message || '删除失败')
  }
}
</script>

<style scoped>
.responses-page {
  padding-top: 24px;
}
.resp-top {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.resp-top-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.resp-title {
  font-size: 18px;
  font-weight: 700;
  line-height: 1.4;
  word-break: break-word;
}
.resp-tags {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 3px;
}
.resp-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.small {
  font-size: 12px;
}
.filter-card {
  padding: 10px 14px;
  margin-bottom: 14px;
  overflow-x: auto;
}
.table-card {
  overflow: hidden;
}
.empty-state {
  padding: 56px 20px;
  text-align: center;
}
.empty-emoji {
  font-size: 40px;
  margin-bottom: 8px;
}
.empty-title {
  font-size: 17px;
  font-weight: 600;
  margin-bottom: 6px;
}
.pager {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}
.mobile-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.mobile-card {
  padding: 14px;
}
.mc-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.mc-no {
  font-weight: 700;
  color: var(--brand-600);
}
.mc-time {
  margin-left: auto;
  font-size: 12px;
}
.mc-scores {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 13px;
  margin-bottom: 10px;
  background: #f8f9ff;
  padding: 8px 10px;
  border-radius: 8px;
}
.mc-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

/* 抽屉内容 */
.drawer-skeleton {
  padding: 8px;
}
.detail-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.detail-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
  background: #f7f8ff;
  border-radius: 12px;
  padding: 12px 14px;
  font-size: 13px;
}
.ds-item {
  display: flex;
  align-items: center;
  gap: 6px;
}
.detail-questions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.dq-card {
  border: 1px solid var(--border-color);
  border-radius: 12px;
  padding: 12px 14px;
  background: #fff;
}
.dq-head {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}
.dq-num {
  flex: none;
  min-width: 22px;
  height: 22px;
  border-radius: 6px;
  background: var(--brand-100);
  color: var(--brand-600);
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-top: 1px;
}
.dq-title {
  flex: 1;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.55;
  min-width: 160px;
  white-space: pre-wrap;
  word-break: break-word;
}
.dq-score {
  flex: none;
  font-size: 12px;
  font-weight: 600;
  color: #b45309;
  background: #fef3c7;
  border-radius: 6px;
  padding: 2px 8px;
  margin-top: 1px;
}
.dq-body {
  margin-left: 28px;
}
.answer-text {
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
  background: #fafbfc;
  border-radius: 8px;
  padding: 8px 10px;
}
.no-answer {
  font-size: 13px;
  padding: 4px 0;
}
.brand-text {
  color: var(--brand-600);
}
.grade-box {
  margin-top: 10px;
  border: 1px solid #ffe4b5;
  background: #fffaf0;
  border-radius: 10px;
  padding: 10px 12px;
}
.grade-title {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  font-weight: 600;
  color: #b45309;
  margin-bottom: 8px;
  flex-wrap: wrap;
}
.pending-tag {
  font-size: 11px;
  background: #fde68a;
  color: #92400e;
  border-radius: 5px;
  padding: 1px 6px;
  font-weight: 600;
}
.grade-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 13px;
}
.grade-label {
  flex: none;
  width: 36px;
  padding-top: 6px;
  color: #475069;
}
.grade-row .el-input,
.grade-row .el-textarea {
  flex: 1;
}
.ref-block {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.6;
  color: #475069;
  background: #f7f8ff;
  border-radius: 8px;
  padding: 7px 10px;
  white-space: pre-wrap;
  word-break: break-word;
}
.ref-tag {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  color: #5b6478;
  background: #e9ecf3;
  border-radius: 5px;
  padding: 1px 6px;
  margin-right: 6px;
}
.ref-tag.green {
  color: #047857;
  background: #d1fae5;
}
.drawer-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
@media (max-width: 640px) {
  .responses-page {
    padding-top: 12px;
  }
  .btn-text {
    display: none;
  }
  .dq-body {
    margin-left: 0;
  }
}
</style>
